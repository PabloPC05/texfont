"""The macro machine alone, in a small font: what it leaves on the line must
be what a plain macro expander in Python gives."""
import io, random, sys, time
import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
import macros
from engine import Engine

ASCII = list(range(0x20, 0x7F))
CHARS = ASCII + [0xE9, 0x2026]
OTHERS = [0x211D, 0x3B1]
PHASES = 6


def build():
    e = Engine()
    t = lambda cp: f"t_{cp:04X}"
    e.base("nul", *[t(c) for c in CHARS + OTHERS])
    t0 = time.time()
    macros.install(e, CHARS, OTHERS, t, phases=PHASES)
    e.order.sort(key=lambda g: (g != ".notdef", e.kind[g] == 3))
    fb = FontBuilder(1000, isTTF=False)
    fb.setupGlyphOrder(e.order)
    fb.setupCharacterMap({c: t(c) for c in CHARS + OTHERS})
    cs = T2CharStringPen(500, None).getCharString()
    fb.setupCFF("M", {}, dict.fromkeys(e.order, cs), {})
    fb.setupHorizontalMetrics(dict.fromkeys(e.order, (500, 0)))
    fb.setupHorizontalHeader()
    fb.setupOS2()
    fb.setupPost()
    fb.font["GSUB"], fb.font["GDEF"] = e.build(["ccmp"])
    f = io.BytesIO()
    fb.save(f)
    print(f"{len(e.order)} glyphs, {len(e.main)} lookups ({len({id(x) for x in e.main if x[0] != 'same'})} distinct), {len(f.getvalue())} bytes, {time.time()-t0:.1f}s", flush=True)
    return f.getvalue()


# --- the reference
def group(s, i):
    """End of the brace group that opens at s[i]."""
    n, j = 0, i
    while j < len(s):
        if s[j] == "\\":
            j += 2
            continue
        n += (s[j] == "{") - (s[j] == "}")
        j += 1
        if n == 0:
            return j
    return None


def control(s, i):
    j = i + 1
    while j < len(s) and s[j] in macros.LET:
        j += 1
    return max(j, i + 2) if j == i + 1 else j


def argument(s, i):
    while i < len(s) and s[i] in " \0":
        i += 1
    if i >= len(s) or s[i] == "}":
        return None
    if s[i] == "{":
        j = group(s, i)
        return j and (s[i + 1:j - 1], j)
    if s[i] == "\\":
        j = control(s, i)
        return (s[i:j], j) if j <= len(s) else None
    return s[i], i + 1


beyond = [False]  # an argument longer than the font copies, or a macro as its own bare argument


def use(s, name, n, body, start):
    """Expand every use of one macro after `start`, uses inside arguments too."""
    out, i, last = [s[:start]], start, False
    while i < len(s):
        if s[i] != "\\":
            out.append(s[i])
            i += 1
            continue
        j = control(s, i)
        if s[i + 1:j] != name:
            out.append(s[i:j])
            i = j
            continue
        args, k = [], j
        for _ in range(n):
            a = argument(s, k)
            if a is None:
                break
            args.append(a[0])
            beyond[0] |= len(a[0]) > 44 or a[0] == "\\" + name
            k = a[1]
        if len(args) < n:
            out.append(s[i:j])
            i = j
            continue
        r = body
        for q, a in enumerate(args, 1):
            r = r.replace(f"#{q}", f"\1{q}")
        for q, a in enumerate(args, 1):
            r = r.replace(f"\1{q}", "\0" + use(a, name, n, body, 0) + "\0")
        out.append(r + "\0")
        i = k
    return "".join(out)


def clean(s):
    return s.replace("\0", "")


def main():
    data = build()
    open("dist/macros.otf", "wb").write(data)
    font = hb.Font(hb.Face(data))
    slow = [0]

    def shape(s):
        b = hb.Buffer()
        b.add_str(s)
        b.guess_segment_properties()
        t = time.perf_counter()
        hb.shape(font, b, {})
        slow[0] = max(slow[0], time.perf_counter() - t)
        gs = [font.glyph_to_string(i.codepoint) for i in b.glyph_infos]
        return "".join(chr(int(g[2:], 16)) if g.startswith("t_") else "" if g == "nul" else f"<{g}>" for g in gs)
    nc = lambda name, n, body: rf"\newcommand{{\{name}}}" + (f"[{n}]" if n else "") + f"{{{body}}}"
    fixed = [
        ("plain text", "plain text"),
        (r"\default \newcommands", r"\default \newcommands"),
        (nc("R", 0, r"\mathbb{R}") + r"$x\in\R^n$ and \Re \R", r"$x\in\mathbb{R}^n$ and \Re \mathbb{R}"),
        (nc("R", 0, r"\mathbb{R}") + r" text", "text"),
        (nc("R", 0, r"\mathbb{R}"), nc("R", 0, r"\mathbb{R}")),
        (r"\newcommand{\R}{\mathbb{R", r"\newcommand{\R}{\mathbb{R"),
        (r"\def\eps{\varepsilon}$\eps+\epsilon$", r"$\varepsilon+\epsilon$"),
        (r"\def\ip#1#2{\langle #1,#2\rangle}\ip{a}{b_{c}}", r"\langle a,b_{c}\rangle"),
        (nc("norm", 1, r"\|#1\|") + r"\norm x\norm{y}\norm\alpha b", r"\|x\|\|y\|\|\alpha\| b"),
        (nc("norm", 1, r"\|#1\|") + r"\norm{a\norm{b\norm{c}}}+\norm", r"\|a\|b\|c\|\|\|+\norm"),
        (nc("f", 2, r"\frac{#1}{#2}") + r"\f12 \f ab \f{x}y \f{x", r"\frac{1}{2} \frac{a}{b} \frac{x}{y} \f{x"),
        (nc("s", 1, r"\{#1\}") + r"\s{\{a\}}", r"\{\{a\}\}"),
        (nc("a", 0, "A") + nc("b", 1, r"\a #1\a") + r"\b{\a}z", r"A AAz"),
        (r"\DeclareMathOperator{\tr}{tr}$\tr A$", r"$\operatorname{tr} A$"),
        (r"\DeclareMathOperator*{\am}{arg\,min}$\am_x$", r"$\operatorname*{arg\,min}_x$"),
        (nc("dot", 1, r"\cdot#1") + r"\dot x", r"\cdotx"),
        (nc("e", 0, "") + r"a\e b", "a b"),
        (r"é" + nc("x", 0, "éé") + r"ℝ\x α", "éℝéé α"),
        (nc("d", 1, r"#1#1#1") + r"\d{\d{ab}}", "ab" * 9),
    ]
    bad = 0
    for s, want in fixed:
        got = shape(s)
        if got != want:
            bad += 1
            print(f"FAIL {s}\n  want {want}\n  got  {got}")
    print(f"fixed cases: {len(fixed)-bad}/{len(fixed)}")
    rnd = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 0)
    names = ["a", "ab", "abc", "R", "norm", "E", "vec", "bm"]

    def text(depth, macs, hashes=0):
        out = ""
        for _ in range(rnd.randint(0, 4)):
            r = rnd.random()
            if r < .35 and macs:
                nm, n = rnd.choice(macs)
                out += "\\" + nm
                for _ in range(n):
                    q = rnd.random()
                    out += rnd.choice([" ", ""]) + (rnd.choice("xyz1+") if q < .3 and not out[-1].isalpha() else rf"\{rnd.choice('uvw,;')}" if q < .4 else "{" + text(depth - 1, macs, hashes) + "}") \
                        if depth > 0 else "{x}"
                out += rnd.choice([" ", "+", "", "{}"]) if out[-1].isalpha() is False else rnd.choice([" ", "+"])
            elif r < .5 and depth > 0:
                out += "{" + text(depth - 1, macs, hashes) + "}"
            elif r < .6 and hashes:
                out += f"#{rnd.randint(1, hashes)}"
            else:
                out += rnd.choice(["x", "y+", " ", r"\alpha ", r"\frac12", r"\{", r"\\", "é", "p q"])
        return out
    good = total = skipped = 0
    N = int(sys.argv[2]) if len(sys.argv) > 2 else 400
    while total < N:
        macs, defs = [], []
        for nm in rnd.sample(names, rnd.randint(1, 4)):
            n = rnd.choice([0, 0, 1, 1, 2, 3])
            # a macro may use the ones defined after it
            defs.append([nm, n, None])
        for i in range(len(defs) - 1, -1, -1):
            later = [(a, b) for a, b, _ in defs[i + 1:]]
            defs[i][2] = text(1, later, defs[i][1])
        s = "".join(nc(*d) for d in defs)
        rest = "." + text(2, [(a, b) for a, b, _ in defs])
        w = rest
        beyond[0] = long = False
        # definitions run in order, each on the later bodies as well
        bodies = [d[2] for d in defs]
        for i, (nm, n, _) in enumerate(defs):
            long |= len(bodies[i]) > 80
            for j in range(i + 1, len(defs)):
                bodies[j] = use(bodies[j], nm, n, bodies[i], 0)
            w = use(w, nm, n, bodies[i], 0)
        if long or beyond[0] or len(w) > 600:
            skipped += 1
            continue
        total += 1
        got = shape(s + rest)
        if got == clean(w):
            good += 1
        elif total - good <= 4:
            print(f"FAIL {s+rest}\n  want {clean(w)}\n  got  {got}")
    print(f"random: {good}/{total} (skipped {skipped}), slowest {slow[0]*1000:.0f} ms")
    s = "plain words and a formula $x^2$ " * 100
    shape(s); slow[0] = 0; shape(s)
    print(f"{len(s)} characters without macros: {slow[0]*1000:.2f} ms")
    return bad or good < total


if __name__ == "__main__":
    sys.exit(bool(main()))
