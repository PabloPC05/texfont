"""Glyphs with the same name in both fonts have the same outline and metrics"""
import sys
from fontTools.ttLib import TTFont
a, b = (dict(zip(TTFont(f + ".otf", lazy=True).getGlyphOrder(), open(f + ".out").read().split("\n"))) for f in ("old", "new"))
c = [g for g in a if g in b]; bad = [g for g in c if a[g] != b[g]]
print("outlines:", len(c), "common glyphs,", sum(a[g].split()[3] != "0" for g in c), "with ink,", len(bad), "differ", bad[:5])
sys.exit(bool(bad))
