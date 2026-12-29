"""Shape strings and print what the font draws: glyph @ x,y. For debugging."""
import sys, time
import uharfbuzz as hb

face = hb.Face(hb.Blob.from_file_path("dist/texfont.otf"))
font = hb.Font(face)


def shape(s):
    b = hb.Buffer()
    b.add_str(s)
    b.guess_segment_properties()
    t = time.perf_counter()
    hb.shape(font, b, {})
    dt = time.perf_counter() - t
    x, out = 0, []
    for i, p in zip(b.glyph_infos, b.glyph_positions):
        n = font.glyph_to_string(i.codepoint)
        if n.startswith(("g", "t_", "dl_", "rad", "acc", "bar", "h", ".")) or n[:4] in ("tbf_", "tit_"):
            out.append((n, x + p.x_offset, p.y_offset))
        x += p.x_advance
    # where the pen is left: a trailing vertical move only shows in what follows
    last = font.glyph_to_string(b.glyph_infos[-1].codepoint)
    end = b.glyph_positions[-1].y_offset + (int(last[2:]) if last.startswith("v_") else 0)
    return out, x, end, len(b.glyph_infos), dt


if __name__ == "__main__":
    for s in sys.argv[1:]:
        out, x, end, n, dt = shape(s)
        print(f"{s}\n  width {x}, final y {end}, {n} glyphs, {dt*1000:.1f} ms")
        print("  " + " ".join(f"{g}@{a},{b}" for g, a, b in out))
