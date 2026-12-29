"""Show the line after every pass of the macro machine that changes it."""
import sys
import uharfbuzz as hb
font = hb.Font(hb.Face(hb.Blob.from_file_path("dist/macros.otf")))
b = hb.Buffer()
b.add_str(sys.argv[1])
b.guess_segment_properties()
last = [None]


def show(g):
    n = font.glyph_to_string(g)
    for p, q in (("t_", ""), ("zm_", ""), ("zs_", "s"), ("zb_", "b"), ("zV_", "V^")):
        if n.startswith(p):
            x = n[len(p):]
            return q + (chr(int(x, 16)) if len(x) > 1 else {"o": "{", "c": "}", "p": "~"}[x])
    return f"<{n[1:]}>"


def msg(m):
    if m.startswith("end lookup"):
        s = " ".join(show(i.codepoint) for i in b.glyph_infos)
        if s != last[0]:
            print(m.split()[2], s)
            last[0] = s
    return True


b.set_message_func(msg)
hb.shape(font, b, {})
