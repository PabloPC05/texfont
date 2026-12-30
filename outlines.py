"""Glyphs with the same name in both fonts have the same outline and metrics"""
import json, sys
from fontTools.ttLib import TTFont
def load(f):
    J = json.load(open(f + ".json"))  # the marks that v2 uses again as pieces of the formula
    return {("piece", J[g]) if g in J else g: x for g, x in zip(TTFont(f + ".otf", lazy=True).getGlyphOrder(), open(f + ".out").read().split("\n"))}
a, b = load("old"), load("new")
c = [g for g in a if g in b]; bad = [g for g in c if a[g] != b[g]]
print("outlines:", len(c), "common glyphs,", sum(a[g].split()[3] != "0" for g in c), "with ink,", len(bad), "differ", bad[:5])
sys.exit(bool(bad))
