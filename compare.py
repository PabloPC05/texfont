"""compare.py old.otf new.otf old.txt new.txt lines.txt : the same glyphs, by name, at the same places?"""
import json, re, sys
sys.stdout.reconfigure(encoding="utf8")
from fontTools.ttLib import TTFont
def order(p):
    J = json.load(open(p[:-4] + ".json"))
    return [J.get(g, g) for g in TTFont(p, lazy=True).getGlyphOrder()]
o, n = map(order, sys.argv[1:3])
A, B = (open(p).read().split("\n")[:-1] for p in sys.argv[3:5])
L = open(sys.argv[5], encoding="utf8", newline="\n").read().split("\n")[:-1]
def names(s, order):
    out, mine = [], True
    for x in s.split(" "):
        if x[:1] == "R": mine = x[1] == "1"
        if x[:1].isdigit() and mine:
            g, r = x.split(":", 1); x = order[int(g)] + ":" + r
        out.append(x)
    return out
cmap = {g for g in TTFont(sys.argv[1], lazy=True).getBestCmap().values()}
def source(x):
    """Did the shaper give up, and show the text as it was typed?"""
    return all(g.split(':')[0] in cmap | {'.notdef', 'nul'} for g in x if ':' in g)
gave_up = worse = bad = err = typeset = 0
for i, (a, b) in enumerate(zip(A, B)):
    x, y = names(a, o), names(b, n)
    err += " E" in a or bool(re.search(r"I\d+,(?!0{8})", a))
    typeset += any(g.split(":")[0].split("_")[0] not in ("t",) and ":" in g and not g.startswith("space") for g in x)
    if x != y and source(x):
        gave_up += 1
    elif x != y:
        worse += source(y)
        bad += 1
        if bad < 9:
            k = next((k for k, (p, q) in enumerate(zip(x, y)) if p != q), min(len(x), len(y)))
            print("DIFF line", i, repr(L[i][:160]), "at", k, "of", len(x), len(y), x[k:k+4], y[k:k+4])
print(f"{len(A)} and {len(B)} of {len(L)} lines: {bad} differ ({worse} given up only by the new font), {gave_up} given up only by the old font, {err} with an error in the original, {typeset} have glyphs that rules made")
sys.exit(bad > 0 or len(A) != len(B) or len(A) != len(L))
