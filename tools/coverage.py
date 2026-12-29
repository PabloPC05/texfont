"""Flatten every paper of the arXiv sample and check what the font does with it.
coverage.py [commands to list] [folder]"""
import collections, glob, json, multiprocessing as mp, re, signal, subprocess, sys
from shape import shape

FORMULA = re.compile(r"\$\$.*?\$\$|(?<!\\)\$(?:\\.|[^$\\])*\$")


def glyphs(s):
    return [g for g, *_ in shape(s)[0]]


def one(d):
    signal.alarm(170)
    r = {"paper": d, "formulas": [0, 0], "displays": [0, 0], "lines": [0, 0], "bad": [], "badlines": [], "dropped": {}, "notdef": collections.Counter()}
    try:
        p = subprocess.run(["bun", "site/flatten.js", "--json", d], capture_output=True, text=True, timeout=60)
        if p.returncode:
            return {**r, "error": p.stderr[-300:]}
        doc = json.loads(p.stdout)
        r["dropped"] = doc["dropped"]
        for b in doc["blocks"]:
            s = b["text"]
            if not s.strip():
                continue
            clean = True
            for f in FORMULA.findall(s):
                g = glyphs(f)
                ok = not any(x.startswith("t_") or x == ".notdef" or re.match(r"g\d_rm5C$", x) for x in g)
                k = "displays" if f.startswith("$$") else "formulas"
                r[k][0] += 1
                r[k][1] += ok
                clean &= ok
                if not ok:
                    r["bad"].append(f)
            g = glyphs(s)
            for c in set(s):
                if ord(c) > 0x7F and ".notdef" in g and ".notdef" in glyphs(c):
                    r["notdef"][c] += 1
            left = "t_005C" in g and b["kind"] != "code" or "t_0024" in g and "\\$" not in s
            clean &= not left and ".notdef" not in g
            r["lines"][0] += 1
            r["lines"][1] += clean
            if not clean and all(f not in s for f in r["bad"]):
                r["badlines"].append(" ".join(re.findall(r"\S{0,60}(?:\\[$]|\\[A-Za-z@]+)\S{0,60}", FORMULA.sub("$", s))[:4]) if left else "notdef: " + s[:80])
    except TimeoutError:
        r["error"] = "timed out"
    except Exception as x:
        r["error"] = repr(x)[:300]
    finally:
        signal.alarm(0)
    return r


def late(*_):
    raise TimeoutError


signal.signal(signal.SIGALRM, late)

if __name__ == "__main__":
    top = int(sys.argv[1]) if len(sys.argv) > 1 else 40
    with mp.Pool(20) as p:
        rs = list(p.imap_unordered(one, sorted(glob.glob((sys.argv[2] if len(sys.argv) > 2 else "corpus") + "/*")), chunksize=1))
    print(len(rs), "papers;", "errors:", *[(r["paper"][7:], r["error"]) for r in rs if "error" in r])
    for k in ("formulas", "displays", "lines"):
        n, a = (sum(r[k][i] for r in rs) for i in (0, 1))
        per = sorted(r[k][1] / r[k][0] for r in rs if r[k][0])
        print(f"{k}: {a}/{n} = {a/n:.2%}; median paper {per[len(per)//2]:.1%}; papers all: {sum(x == 1 for x in per)}, >=99%: {sum(x >= .99 for x in per)}, >=95%: {sum(x >= .95 for x in per)} of {len(per)}")
    print("worst:", *[f"{r['paper'][7:]} {r['lines'][1]}/{r['lines'][0]}" for r in sorted(rs, key=lambda r: r["lines"][1] / max(1, r["lines"][0]))[:10]], sep="\n  ")
    cmds, docs = collections.Counter(), collections.Counter()
    for r in rs:
        seen = {c for f in r["bad"] for c in re.findall(r"\\[A-Za-z@]+|\\[^A-Za-z]", f)}
        good = set()
        cmds.update(c for f in r["bad"] for c in set(re.findall(r"\\[A-Za-z@]+", f)))
        docs.update(seen - good)
    print("commands in failing formulas:", "  ".join(f"{c} {v}/{docs[c]}" for c, v in cmds.most_common(top)))
    dropped = collections.Counter(c for r in rs for c in r["dropped"])
    print("unknown text commands (papers):", "  ".join(f"{c} {v}" for c, v in dropped.most_common(top)))
    nd = collections.Counter()
    for r in rs:
        nd.update(r["notdef"])
    print("missing characters:", " ".join(f"{c}{v}" for c, v in nd.most_common(60)))
    json.dump(rs, open("shots/coverage.json", "w"))
    for r in rs:
        for f in sorted(r["bad"], key=len)[:3]:
            print("  F", r["paper"][7:27], f[:170])
        for f in sorted(r["badlines"], key=len)[:1]:
            print("  L", r["paper"][7:27], f[:170])
