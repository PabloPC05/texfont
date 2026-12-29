"""trace.py [regex] < in.txt: the glyph buffer after every lookup that changes it."""
import re, sys
import uharfbuzz as hb
face = hb.Face(hb.Blob.from_file_path("dist/texfont.otf")); font = hb.Font(face)
b = hb.Buffer(); b.add_str(open("in.txt").read()); b.guess_segment_properties()
last, pat = [None], re.compile(sys.argv[1] if len(sys.argv) > 1 else ".")


def msg(m):
    if m.startswith("end lookup"):
        s = " ".join(n for n in (font.glyph_to_string(i.codepoint) for i in b.glyph_infos) if n != "nul" and pat.search(n))
        if s != last[0]:
            print(m.split()[2], s)
        last[0] = s
    return True


b.set_message_func(msg)
hb.shape(font, b, {})
