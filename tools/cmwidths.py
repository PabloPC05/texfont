"""Read the metrics of Computer Modern from TeX: widths, italic corrections and
kerns of every character we know, and the layout parameters. Writes src/cm.json. Needs a TeX Live with luatex on the PATH."""
import json, subprocess
from compare import character

FONTS = {"cmr": (10, 7, 5), "cmmi": (10, 7, 5), "cmsy": (10, 7, 5), "cmbx": (10, 7, 5), "cmmib": (10, 7, 5), "msam": (10, 7, 5), "msbm": (10, 7, 5), "eufm": (10, 7, 5), "cmss": (10, 8, 8), "cmtt": (10, 8, 8),
         "cmex": (10, 10, 10), "rsfs": (10, 7, 5), "cmti": (10, 7, 7)}
lua = r'''
local o = io.open("cm.txt", "w")
for _, spec in ipairs{%s} do
  local id = font.define(font.read_tfm(spec[1], spec[3] * 65536))
  local f = font.getfont(id)
  for c, m in pairs(f.characters) do
    o:write(string.format("C %%s %%d %%d %%.2f %%.2f %%.2f %%.2f\n", spec[2], spec[3], c, m.width / 655.36, (m.italic or 0) / 655.36, m.height / 655.36, m.depth / 655.36))
    for d, k in pairs(m.kerns or {}) do if type(d) == "number" and spec[3] == 10 then o:write(string.format("K %%s %%d %%d %%.2f\n", spec[2], c, d, k / 655.36)) end end
  end
  local p = {}
  for i = 1, 22 do p[i] = string.format("%%.2f", (f.parameters[i] or 0) / 655.36) end
  o:write("P " .. spec[2] .. " " .. spec[3] .. " " .. table.concat(p, " ") .. "\n")
end
o:close()
'''
specs = []
for f, sizes in FONTS.items():
    for want, have in zip((10, 7, 5), sizes):
        specs.append('{"%s%d","%s",%d}' % (f, have, f, want))
open("cm.lua", "w").write(lua % ",".join(specs))
open("cmx.tex", "w").write("\\directlua{dofile('cm.lua')}\\bye\n")
print(subprocess.run(["luatex", "-interaction=batchmode", "cmx.tex"], capture_output=True, text=True).stdout[-500:])
open("cp.lua", "w").write("""kpse.set_program_name("luatex") local p = kpse.find_file(arg[1] .. ".pfb", "type1 fonts") local a = io.open(p, "rb"):read("*a") io.open("cm.pfb", "wb"):write(a)""")


def ink(font):
    """Horizontal extent of every character, from the Type 1 outlines."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.t1Lib import T1Font
    subprocess.run(["texlua", "cp.lua", font], check=True)
    t = T1Font("cm.pfb")
    t.parse()
    gs, out = t.getGlyphSet(), {}
    for c, g in enumerate(t["Encoding"]):
        if g in gs and g != ".notdef":
            p = BoundsPen(gs)
            gs[g].draw(p)
            out[c] = p.bounds
    return out


inks = {(f, str(want)): (ink(f"{f}{have}"), want) for f, sizes in FONTS.items() for want, have in zip((10, 7, 5), sizes) if f != "cmex"}
chars, kerns, params, skew = {}, {}, {}, {}
for line in open("cm.txt"):
    k, f, *r = line.split()
    if k == "P":
        params[f + r[0]] = [float(x) for x in r[1:]]
        continue
    if k == "C":
        c = character(f + "10", int(r[1]))
        if c and f == "rsfs":
            c = "scr", c[1]
        if c and f == "msbm" and int(r[1]) == 63:  # \\varnothing
            c = "var", c[1]
        if c and f != "cmex" and not (f not in ("cmmi", "cmmib", "cmsy", "msam", "msbm") and int(r[1]) == 32) and not (f == "cmmi" and 48 <= int(r[1]) <= 57) and not (f == "cmr" and int(r[1]) in (60, 62, 92, 123, 124, 125)):
            chars.setdefault(c[0], {}).setdefault(f"{c[1]:04X}", {}).setdefault(r[0], [float(x) for x in r[2:4]] + [round(x * inks[f, r[0]][1] / 10, 1) for x in (inks[f, r[0]][0].get(int(r[1])) or (0, 0, 0, 0))[::2]] + [round(float(x)) for x in r[4:6]])
    elif (f, int(r[1])) in (("cmmi", 127), ("cmsy", 48), ("cmmib", 127)):
        c = character(f + "10", int(r[0]))
        if c:
            skew[f"{c[1]:04X}"] = float(r[2])
    elif f in ("cmr", "cmmi", "cmbx", "cmss"):
        a, b = character(f + "10", int(r[0])), character(f + "10", int(r[1]))
        if a and b and a[0] == b[0] and abs(float(r[2])) > 9 and not (f == "cmmi" and int(r[1]) == 127):
            kerns.setdefault(a[0], []).append([f"{a[1]:04X}", f"{b[1]:04X}", float(r[2])])
json.dump({"chars": chars, "kerns": kerns, "skew": skew, "params": {k: v for k, v in params.items() if k.startswith(("cmsy", "cmex"))}}, open("src/cm.json", "w"), indent=0, sort_keys=True)
print({k: len(v) for k, v in chars.items()}, {k: len(v) for k, v in kerns.items()})
for k, v in params.items():
    if k.startswith(("cmsy", "cmex")):
        print(k, v)
