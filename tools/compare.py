"""Compare what the font draws with what LuaLaTeX draws, glyph by glyph.
compare.py formulas N [seed]   collect formulas from the corpus and typeset them with TeX
compare.py [text to grep]      measure the font against that"""
import collections, glob, json, os, random, re, subprocess, sys
from fontTools.ttLib import TTFont

SRC = "sources/"
FILES = {"math": "newcm/NewCMMath-Regular.otf", "rm": "lm/lmroman10-regular.otf", "rm8": "newcm/NewCM08-Regular.otf", "tbf": "newcm/NewCM10-Bold.otf", "tit": "newcm/NewCM10-Italic.otf", "tt": "newcm/NewCMMono10-Regular.otf", "sf": "newcm/NewCMSans10-Regular.otf", "sc": "lm/lmromancaps10-regular.otf"}
PRE = r"""\documentclass[10pt]{article}
\usepackage[OT1]{fontenc}
\renewcommand\rmdefault{cmr}\renewcommand\sfdefault{cmss}\renewcommand\ttdefault{cmtt}
\usepackage{amsmath,amsthm,amssymb,bm,mathrsfs}
\directlua{dofile("tools/texdump.lua")}
\newcommand\norm[1]{\left\lVert#1\right\rVert}\newcommand\abs[1]{\left\lvert#1\right\rvert}
\DeclareMathOperator*{\argmax}{arg\,max}\DeclareMathOperator*{\argmin}{arg\,min}
\begin{document}\scrollmode\hfuzz=\maxdimen
"""


def collect(n, seed):
    from coverage import FORMULA, glyphs
    rnd = random.Random(seed)
    import multiprocessing as mp
    dirs = sorted(glob.glob("corpus*/*"))
    with mp.Pool(20) as p:
        docs = p.map(flat, dirs)
    pool = {}
    for d in docs:
        for f in {f for s in d for f in FORMULA.findall(s)}:
            f = re.sub(r"\\tag\{[^}]*\}|\\q?quad\s*\(\d+\)", "", f)
            if 3 < len(f) < 400 and not re.search(r"\{substack\}|\\(norm|abs)\b", f):
                pool.setdefault(f, 0)
                pool[f] += 1
    inline = [f for f in pool if not f.startswith("$$")]
    disp = [f for f in pool if f.startswith("$$")]
    pick = rnd.sample(inline, min(len(inline), n // 2)) + rnd.sample(disp, min(len(disp), n - n // 2))
    with open("cmp.tex", "w") as o:
        o.write(PRE)
        for i, f in enumerate(pick):
            body = "\\displaystyle " + f[2:-2] if f.startswith("$$") else f[1:-1]
            o.write(f"\\normalsize\\setbox0=\\hbox{{${body}$}}\\directlua{{dump({i})}}\\setbox1=\\vbox{{x\\par}}\n")
        o.write("\\end{document}\n")
    json.dump(pick, open("cmp.json", "w"))
    r = subprocess.run(["lualatex", "-interaction=nonstopmode", "cmp.tex"], capture_output=True, text=True)
    print(r.stdout[-600:])


def flat(d):
    try:
        p = subprocess.run(["bun", "site/flatten.js", "--json", d], capture_output=True, text=True, timeout=60)
        return [b["text"] for b in json.loads(p.stdout)["blocks"]]
    except Exception:
        return []


# --- the old 8-bit Computer Modern fonts, as characters
GREEK = "ΓΔΘΛΞΠΣΥΦΨΩ"
IT = {**{i: 0x1D6E2 + ord(c) - 0x391 - (ord(c) > 0x3A2) + (ord(c) > 0x3A2) for i, c in enumerate(GREEK)},
      **{11 + i: x for i, x in enumerate([0x1D6FC, 0x1D6FD, 0x1D6FE, 0x1D6FF, 0x1D716, 0x1D701, 0x1D702, 0x1D703, 0x1D704, 0x1D705, 0x1D706, 0x1D707, 0x1D708, 0x1D709, 0x1D70B, 0x1D70C,
                                          0x1D70E, 0x1D70F, 0x1D710, 0x1D719, 0x1D712, 0x1D713, 0x1D714, 0x1D700, 0x1D717, 0x1D71B, 0x1D71A, 0x1D70D, 0x1D711])},
      40: "↼", 41: "↽", 42: "⇀", 43: "⇁", 46: "▷", 47: "◁", 58: ".", 59: ",", 60: "<", 61: "/", 62: ">", 63: "⋆", 64: 0x1D715, 91: "♭", 92: "♮", 93: "♯", 94: "⌣", 95: "⌢", 96: "ℓ",
      123: 0x1D6A4, 124: 0x1D6A5, 125: "℘", 126: 0x20D7,
      **{ord("A") + i: 0x1D434 + i for i in range(26)}, **{ord("a") + i: 0x1D44E + i if i != 7 else 0x210E for i in range(26)}}
OMS = "−⋅×∗÷⋄±∓⊕⊖⊗⊘⊙◯∘∙≍≡⊆⊇≤≥⪯⪰∼≈⊂⊃≪≫≺≻←→↑↓↔↗↘≃⇐⇒⇑⇓⇔↖↙∝′∞∈∋△▽̸↦∀∃¬∅ℜℑ⊤⊥ℵ" + "." * 26 + "∪∩⊎∧∨⊢⊣⌊⌋⌈⌉{}⟨⟩|‖↕⇕\\≀√⨿∇∫⊔⊓⊑⊒§†‡¶♣♢♡♠"
CAL = {i: 0x1D49C + i for i in range(26)} | {1: 0x212C, 4: 0x2130, 5: 0x2131, 7: 0x210B, 8: 0x2110, 11: 0x2112, 12: 0x2133, 17: 0x211B}
BB = {i: 0x1D538 + i for i in range(26)} | {2: 0x2102, 7: 0x210D, 13: 0x2115, 15: 0x2119, 16: 0x211A, 17: 0x211D, 25: 0x2124}
FRAK = {i: 0x1D504 + i for i in range(26)} | {2: 0x212D, 7: 0x210C, 8: 0x2111, 17: 0x211C, 25: 0x2128}
OT1 = {**dict(enumerate(GREEK)), 11: "ﬀ", 12: "ﬁ", 13: "ﬂ", 14: "ﬃ", 15: "ﬄ", 16: 0x131, 17: 0x237, 18: 0x300, 19: 0x301, 20: 0x30C, 21: 0x306, 22: 0x304, 23: 0x30A, 94: 0x302, 95: 0x307, 126: 0x303, 127: 0x308,
       34: "”", 92: "“", 39: "’", 96: "‘", 123: "–", 124: "—"}
OMX = {**{i: c for i, c in enumerate("()[]⌊⌋⌈⌉{}⟨⟩|‖/\\()()[]⌊⌋⌈⌉{}⟨⟩/\\()[]⌊⌋⌈⌉{}⟨⟩/\\/\\")}, 68: "⟨", 69: "⟩", **{104 + i: c for i, c in enumerate("[]⌊⌋⌈⌉{}")},
       **{70 + i: "⨆⨆∮∮⨀⨀⨁⨁⨂⨂"[i] for i in range(10)}, **{80 + i: "∑∏∫⋃⋂⨄⋀⋁"[i % 8] for i in range(16)}, 96: "∐", 97: "∐", **{98 + i: 0x302 for i in range(3)}, **{101 + i: 0x303 for i in range(3)},
       **{112 + i: "√" for i in range(4)}}
AMSA = {i: c for i, c in enumerate('⊡⊞⊠□■⋅◊⧫↻↺⇌⇋⊟⊩⊪⊨↠↞⇇⇉⇈⇊↾⇂↿⇃↣↢⇆⇄↰↱⇝↭↫↬≗≿≳⪆⊸∴∵≑≜≾≲⪅⪕⪖⋞⋟≼≦⩽≶‵.≓≒≽≧⩾≷⊏⊐⊳⊲⊵⊴★≬▼▶◀..▵▴▿≖⋚⋛⪋⪌¥⇛⇚✓⊻⊼⩞∠∡∢...⋐⋑⋓⋒⋏⋎⋋⋌⫅⫆≏≎⋘⋙⌜⌝®Ⓢ⋔∔∽⋍⌞⌟✠∁⊺⊚⊛⊝') if c != "."}
AMSB = {2: '≰', 3: '≱', 4: '≮', 5: '≯', 6: '⊀', 7: '⊁', 8: '≨', 9: '≩', 12: '⪇', 13: '⪈', 18: '⋦', 19: '⋧', 28: '≁', 29: '≇', 30: '╱', 40: '⊊', 41: '⊋', 42: '⊈', 43: '⊉', 44: '∦', 45: '∤', 48: '⊬', 50: '⊭', 56: '↚', 57: '↛', 58: '⇍', 59: '⇏', 60: '⇎', 62: '⋇', 63: '∅', 64: '∄', 96: 'Ⅎ', 102: '℧', 103: 'ð', 105: 'ℶ', 106: 'ℷ', 107: 'ℸ', 110: '⋉', 111: '⋊', 115: '∼', 116: '≈', 117: '≊', 120: '↶', 121: '↷', 122: 'ϝ', 123: '𝜘', 125: 'ħ', 126: 'ħ'}


def character(font, c):
    """(source font, code point) of a character in an old TeX font."""
    f = re.sub(r"\d+$", "", font)
    text = OT1.get(c, c)
    x = {"cmr": lambda: ("rm", text), "cmbx": lambda: ("tbf", text), "cmti": lambda: ("tit", text), "cmss": lambda: ("sf", text), "cmtt": lambda: ("tt", c),
         "cmmi": lambda: ("math", IT[c]), "cmsy": lambda: ("math", CAL[c - 65] if 65 <= c <= 90 else OMS[c]), "cmex": lambda: ("math", OMX[c]),
         "cmmib": lambda: ("math", IT[c] + 58 if isinstance(IT[c], int) and IT[c] > 0x1D6DA else IT[c] + 52 if isinstance(IT[c], int) and 0x1D400 < IT[c] < 0x1D6A0 else 0x1D489 if c == 104 else IT[c]),
         "msbm": lambda: ("math", BB[c - 65] if 65 <= c <= 90 else AMSB[c]), "msam": lambda: ("math", AMSA[c]), "eufm": lambda: ("math", FRAK[c - 65] if c <= 90 else {}[c] if c < 97 else 0x1D51E + c - 97),
         "rsfs": lambda: ("math", CAL[c - 65])}
    try:
        k, u = x[f]()
        return k, u if not isinstance(u, str) else ord(u)
    except (KeyError, IndexError):
        return None


ACCENTS = {0x300, 0x301, 0x302, 0x303, 0x304, 0x306, 0x307, 0x308, 0x30A, 0x30C, 0x20D7}


class Fonts:
    def __init__(self):
        from fontTools.pens.boundsPen import BoundsPen
        self.f = {k: TTFont(SRC + f) for k, f in FILES.items()}
        self.cmap = {k: f.getBestCmap() for k, f in self.f.items()}
        self.gs = {k: f.getGlyphSet() for k, f in self.f.items()}
        self.pen, self.memo = BoundsPen, {}
        self.back = {k: {} for k in FILES}  # glyph -> code point, sized and script forms too
        for k, m in self.cmap.items():
            for u, g in m.items():
                self.back[k].setdefault(g, u)

    def ink(self, k, g):
        if (k, g) not in self.memo:
            p = self.pen(self.gs[k])
            if g in self.gs[k]:
                self.gs[k][g].draw(p)
            self.memo[k, g] = p.bounds or (0, 0, 0, 0)
        return self.memo[k, g]

    def char(self, k, g):
        """Code point a source glyph stands for."""
        if g in self.back[k]:
            return self.back[k][g]
        return self.back[k].get(re.sub(r"\.(sts?|v\d+|h\d+|chancery|sc|display|cv\d+|ss\d+)$", "", g)) or self.back[k].get(re.sub(r"\..*", "", g))


BIG = {ord(c) for c in "()[]⌊⌋⌈⌉{}⟨⟩|‖/\\⨆∮⨀⨁⨂∑∏∫⋃⋂⨄⋀⋁∐√"} | {0x302, 0x303}
SAME = {0x2032: 0x27, 0x2236: 0x3A, 0x2217: 0x2A, 0x2223: 0x7C, 0x2225: 0x2016, 0x2215: 0x2F, 0x2212: 0x2D, 0x22C5: 0xB7, 0x27E8: 0x2329, 0x27E9: 0x232A, 0x1D6A4: 0x131, 0x1D6A5: 0x237, 0x2016: 0x2016, 0x2B9: 0x27, 0x2206: 0x394, 0x2C6: 0x302, 0x2DC: 0x303, 0x2D9: 0x307, 0xA8: 0x308, 0xAF: 0x304, 0x2C7: 0x30C, 0x2D8: 0x306, 0xB4: 0x301, 0x60: 0x300, 0x2DA: 0x30A, 0x2126: 0x3A9, 0x27C2: 0x22A5, 0x2A7D: 0x2A7D, 0x2216: 0x5C, 0x210F: 0x127, 0x1D6A8: 0}


CM = json.load(open("src/cm.json"))["chars"] if os.path.exists("src/cm.json") else {}


BASE = {0x302: 540, 0x303: 575, 0x20D7: 516, 0x307: 563, 0x308: 569, 0x304: 559, 0x30C: 516, 0x306: 522, 0x301: 510, 0x300: 510, 0x30A: 541}  # where the ink of CM's accents starts


WIDEY = {f"acc_{a}_{i}_{z}": y for a, ys in (("widehat", (562, 575, 575)), ("widetilde", (608, 624, 623))) for i, y in enumerate(ys) for z in range(3)}


def plain(k, u):
    """Bold, sans and typewriter letters are fonts of their own in TeX."""
    if u and 0x1D7CE <= u <= 0x1D7D7:
        k, u = "tbf", u - 0x1D7CE + 48
    for a, f_ in ((0x1D5A0, "sf"), (0x1D670, "tt")):
        if u and a <= u < a + 52:
            k, u = f_, (u - a) % 26 + (65 if u < a + 26 else 97)
    if u and 0x1D6A8 <= u <= 0x1D6C0:
        k, u = "tbf", u - 0x1D6A8 + 0x391
    if u and 0x1D400 <= u < 0x1D434:
        k, u = "tbf", (u - 0x1D400) % 26 + (65 if u < 0x1D41A else 97)
    return k, u


def edge(k, u, size):
    """Where the ink starts and ends in Computer Modern."""
    k, u = plain(k, SAME.get(u, u))
    for f_, v in [(k, u)] + [(k, x) for x, y in SAME.items() if y == u] + [("rm", u)] * (k == "math"):
        if r := CM.get(f_, {}).get(f"{v:04X}"):
            break
    else:
        return None
    r = r.get({1.0: "10", 0.7: "7", 0.5: "5"}.get(round(size, 1)))
    return r[2:4] if r else None


def key(k, u, size):
    """What must agree for two glyphs to count as the same."""
    u = SAME.get(u, u)
    k, u = plain(k, u)
    return (chr(u) if u else "?", "" if k in ("math", "rm", "rm8") else k, "~" if u in ACCENTS else round(size, 1))


FONTS = Fonts()


LONG = {("-", "→"): "⟶", ("←", "-"): "⟵", ("←", "→"): "⟷", ("=", "⇒"): "⟹", ("⇐", "="): "⟸", ("⇐", "⇒"): "⟺", ("=", "∼"): "≅", ("∼", "="): "≅"}


def tidy(gs):
    """Characters that TeX puts together from several."""
    out = []
    for g in gs:
        c = g[0][0]
        last = out[-1] if out else None
        if last and last[0][0] == "̸" and c == "=":
            out[-1] = (("≠", "", g[0][2]), g[1] - 56 * g[0][2], *g[2:])
        elif last and last[0][0] == "∈" and c == "/":  # \\notin, \\cong and long arrows, by their first part
            out[-1] = (("∉", "", g[0][2]), *last[1:])
        elif last and (last[0][0], c) in LONG:
            out[-1] = ((LONG[last[0][0], c], "", g[0][2]), last[1] - (83 if last[0][0] == "-" else 56) * g[0][2], *last[2:])
        elif last and last[0][0] == "↦" and c == "→":
            out[-1] = (("↦", "", g[0][2]), *g[1:])
        elif last and last[0][0] == "=" and c == "̸":
            out[-1] = (("≠", "", g[0][2]), *last[1:])
        elif c in "…⋯" and g[3] != "done":
            n, y = (".", 0) if c == "…" else (chr(0xB7), 0)
            out += [((n, "", g[0][2]), g[1] + i * 445 * g[0][2], g[2] + y, 0) for i in range(3)]
        else:
            out.append(g)
    return out


def load():
    res, cur = {}, None
    def stack():  # | and ‖ are built from short pieces
        out = {}
        for g in cur["g"]:
            if g[0] in (("|", "", 1), ("‖", "", 1)) and g[3]:
                out.setdefault((g[0], round(g[1])), []).append(g)
        for (k, _), gs in out.items():
            cur["g"] = [g for g in cur["g"] if g not in gs] + [(k, gs[0][1], (min(g[2] - g[3] / 2 for g in gs) + max(g[2] + g[3] / 2 for g in gs)) / 2, sum(g[3] for g in gs))]
    for line in [*open("dump.txt"), "F 0 bad 0 0 0"]:
        if line[0] == "F":
            if cur:
                stack()
            _, i, ok, w, h, d = line.split()
            cur = {"g": [], "r": [], "w": float(w)}
            if ok == "ok":
                res[int(i)] = cur
        elif line[0] == "G":
            f, ch, x, y, size, w, h, d = line[2:].strip().split("|")
            ch, x, y, size, w, h, d = int(ch), *map(float, (x, y, size, w, h, d))
            if f.startswith("cmex") and (48 <= ch <= 67 or 116 <= ch <= 127):
                cur["g"].append((("piece", "", 1), x, y, 0))
                continue
            c = character(f, ch)
            if not c:
                cur["g"].append(((f"{f}:{ch}", "", size), x, y, 0))
                continue
            u = c[1]
            if f.startswith("cmex") or u == 0x221A:  # these hang from the baseline: go by their middle
                cur["g"].append((key("math", u, 1), x + w / 2, y, w) if u in ACCENTS else (key("math", u, 1), x, y + (h - d) / 2, h + d))
            else:
                e_ = edge(c[0], u, size) or (0, w)
                cur["g"].append((key(c[0], u, size), x + (sum(e_) / 2 if u in ACCENTS else e_[0]), y, 0))
        else:
            cur["r"].append(tuple(map(float, line[2:].split("|"))))
    return res


META = json.load(open("dist/glyphs.json")) if os.path.exists("dist/glyphs.json") else {}


def ours(f):
    from shape import shape
    out, x, y, _, _ = shape(f)
    gs, rs = [], []
    for g, gx, gy in out:
        if g.startswith("t_"):
            return None
        for p in META.get(g, []):
            if p[0] == "rect":
                rs.append((gx + p[1], gy + p[2], gx + p[3], gy + p[4]))
                continue
            k, src, size, dx, dy, sx = p
            u = FONTS.char(k, src)
            ACC = u in ACCENTS or SAME.get(u) in ACCENTS and g.startswith("acc_")
            if u == 32:
                continue
            b = FONTS.ink(k, src)
            if u is None or re.search(r"\.(ex|bt|tp|md|lt|rt)$|uni23[9AB]|uni23D", src):
                gs.append((("piece" if u or src.startswith("uni23") else src, "", 1), gx + dx, gy + dy, 0))
            elif re.search(r"\.[vh]\d+$", src) or u in BIG and chr(u) in "⨆∮⨀⨁⨂∑∏∫⋃⋂⨄⋀⋁∐√":
                wide = ACC
                gs.append((key("math", u, 1), gx + dx + (sx * (b[0] + b[2]) / 2 if wide else 0), gy + dy + ((b[1] - WIDEY.get(g, b[1])) * size if wide else size * (b[1] + b[3]) / 2), sx * (b[2] - b[0]) if wide else size * (b[3] - b[1])))
            else:
                gs.append((key(k, u, size), gx + dx + (sx * (b[0] + b[2]) / 2 if ACC else sx * b[0] if edge("rm" if k == "rm8" else k, u, size) or edge("rm", u, size) and k == "math" else 0), gy + dy + (b[1] - BASE.get(SAME.get(u, u), b[1]) * 1 if ACC else 0) * size, 0))
    return {"g": gs, "r": rs, "w": x}


def match(a, b):
    """Pair up equal glyphs, nearest first."""
    pa, pb = collections.defaultdict(list), collections.defaultdict(list)
    for g in a:
        pa[g[0]].append(g)
    for g in b:
        pb[g[0]].append(g)
    pairs, only_a, only_b = [], [], []
    for k in {*pa, *pb}:
        x, y = pa[k], pb[k]
        for _, i, j in sorted((abs(p[1] - q[1]) + abs(p[2] - q[2]), i, j) for i, p in enumerate(x) for j, q in enumerate(y)):
            if x[i] and y[j]:
                pairs.append((x[i], y[j]))
                x[i] = y[j] = None
        only_a += filter(None, x)
        only_b += filter(None, y)
    return sorted(pairs, key=lambda p: p[1][1]), only_a, only_b


def rules(rs):
    """Rules that touch are one."""
    out = []
    for r in sorted(rs, key=lambda r: (round(r[1]), round(r[3]), r[0])):
        if r[3] - r[1] > 100:
            continue
        if out and abs(out[-1][1] - r[1]) < 2 and abs(out[-1][3] - r[3]) < 2 and r[0] - out[-1][2] < 12:
            out[-1] = (*out[-1][:2], max(out[-1][2], r[2]), r[3])
        else:
            out.append(tuple(r))
    return sorted((r for r in out if r[2] - r[0] > 60), key=lambda r: (round(r[0], -2), r[1]))


def name(k): return k[0] + (f"/{k[1]}" if k[1] else "") + ("" if k[2] in (1, 1.0) else f"@{k[2]}")


N = int(os.environ.get("TOP", 20))


def main(pat=""):
    pick, tex = json.load(open("cmp.json")), load()
    n = same = 0
    missing = collections.Counter()
    steps, ys, sizes, ex = collections.defaultdict(list), collections.defaultdict(list), collections.defaultdict(list), {}
    worst, allx, ally = [], [], []
    nrule, odd, bars = 0, "", []
    for i, t in tex.items():
        f = pick[i]
        if pat and pat not in f or r"\begin" in f and not pat:
            continue
        o = ours(f)
        if o is None or not t["g"]:
            continue
        o["g"] = [g for g in o["g"] if g[0][0] != "piece"]
        t["g"] = [g for g in t["g"] if g[0][0] != "piece"]
        o["g"], t["g"] = tidy(o["g"]), tidy(t["g"])
        n += 1
        pairs, a, b = match(o["g"], t["g"])
        if a or b:
            k = (" ".join(sorted({name(g[0]) for g in a})), " ".join(sorted({name(g[0]) for g in b})))
            missing[k] += 1
            if len(f) < len(ex.get(k, f + " ")):
                ex[k] = f
            continue
        if not pairs:
            continue
        same += 1
        x0 = pairs[0][0][1] - pairs[0][1][1]
        e_ = [(p[1] - q[1] - x0, p[2] - q[2]) for p, q in pairs]
        worst.append((max(max(abs(x), abs(y)) for x, y in e_), f))
        allx += [abs(x) for x, _ in e_]
        ally += [abs(y) for _, y in e_]

        ro, rt = rules(o["r"]), rules(t["r"])
        if len(ro) != len(rt):
            nrule += 1
            if len(ro) + len(rt) < 6:
                odd = min(odd, f, key=lambda s: len(s) or 999)
        else:
            for a_, b_ in zip(ro, rt):
                bars.append((abs(a_[0] - x0 - b_[0]), abs(a_[2] - a_[0] - b_[2] + b_[0]), abs(a_[1] + a_[3] - b_[1] - b_[3]) / 2, a_[3] - a_[1] - b_[3] + b_[1], f))

        def note(d, k, v):
            d[k].append(v)
            if len(f) < len(ex.get(k, f + " ")):
                ex[k] = f
        if worst[-1][0] > 700:
            continue
        for (p, q), dx, dy in zip(zip(pairs, pairs[1:]), e_, e_[1:]):
            if abs(dy[0] - dx[0]) > 8:
                rise = q[1][2] - p[1][2]
                note(steps, ("x", name(p[1][0]), name(q[1][0]), "up" if rise > 30 else "down" if rise < -30 else ""), dy[0] - dx[0])
        for p, (dx, dy) in zip(pairs, e_):
            if abs(dy) > 22:
                note(ys, ("y", name(p[1][0])), dy)
            if p[1][3] and p[0][3] and abs(p[0][3] - p[1][3]) > 120:
                note(sizes, ("s", name(p[1][0]), round(p[1][3], -2)), p[0][3] - p[1][3])
    print(f"{n} formulas, same glyphs in {same} ({same/max(n,1):.1%})")
    q = lambda v, p: sorted(v)[min(len(v) - 1, int(len(v) * p))]
    if allx:
        print("glyph error x: median %.0f, 90%% %.0f, 99%% %.0f;  y: median %.0f, 90%% %.0f, 99%% %.0f" % (*[q(allx, p) for p in (.5, .9, .99)], *[q(ally, p) for p in (.5, .9, .99)]))
        w = sorted(x for x, _ in worst)
        print("worst glyph per formula: median %.0f, 90%% %.0f;  within 30 units: %.1f%%, within 100: %.1f%%" % (q(w, .5), q(w, .9), 100 * sum(x <= 30 for x in w) / len(w), 100 * sum(x <= 100 for x in w) / len(w)))
    if bars:
        print(f"{len(bars)} rules; different number in {nrule} formulas ({odd[:80]})")
        for i, what in enumerate(("start", "length", "height", "thickness")):
            w = max(bars, key=lambda b: abs(b[i]))
            print("  %s: median %.0f, 90%% %.0f, 99%% %.0f, worst %.0f  %s" % (what, *[q([abs(b[i]) for b in bars], p) for p in (.5, .9, .99)], w[i], w[4][:90]))
    print("different glyphs (ours | TeX):")
    for k, c in missing.most_common(N):
        print(f"  {c:4} {k[0][:60]} | {k[1][:60]}   {ex[k][:90]}")
    for title, d, m in (("horizontal steps off:", steps, N * 3 // 2), ("vertical:", ys, N), ("sizes:", sizes, N // 2)):
        print(title)
        for k, v in sorted(d.items(), key=lambda kv: -abs(sorted(kv[1])[len(kv[1]) // 2]) * len(kv[1]))[:m]:
            print(f"  {len(v):4} x {sorted(v)[len(v)//2]:+5.0f} ({min(v):+.0f}..{max(v):+.0f})  {' '.join(map(str, k[1:]))}   {ex[k][:80]}")
    print("worst:")
    for x, f in sorted(worst, reverse=True)[:N // 2]:
        print(f"  {x:.0f}  {f[:110]}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["formulas"]:
        collect(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0)
    else:
        main(*sys.argv[1:])
