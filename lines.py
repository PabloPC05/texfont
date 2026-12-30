"""lines.py dw|usp 0|1 : the lines for one job, by kind"""
import sys
api, part = sys.argv[1], int(sys.argv[2])
L = open("lines.txt", encoding="utf8", newline="\n").read().split("\n")[:-1]
K = {"a": [x for x in L if "$" in x and len(x) < 120], "b": [x for x in L if 120 <= len(x) < 400], "c": [x for x in L if len(x) >= 400],
     "d": ["The quick brown fox jumps over the lazy dog, and it costs nothing."] * 40, "e": [r"\newcommand{\n}[1]{\left\|#1\right\|}\def\R{\mathbb{R}}For $x\in\R$, $\n{x}\le\n{\frac{x}{2}}$."] * 40}
for k, v in K.items():
    n = {"dw": 60, "usp": 6}[api] if k in "abc" else 40 if api == "dw" else 4
    v = v[part::2]; v = v[::max(1, len(v) // n)][:n]
    open(f"{api}.{k}.part", "w", encoding="utf8", newline="\n").write("".join(x + "\n" for x in v))
