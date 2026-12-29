// Shape each line of stdin with HarfRust (Chromium's shaper): "gid:dx,dy,advance ..." per line.
use std::io::BufRead;
fn main() {
    let data = std::fs::read(std::env::args().nth(1).unwrap()).unwrap();
    let font = harfrust::Font::new(&*Box::leak(data.into_boxed_slice()), 0).unwrap();
    let sf = harfrust::ShaperFont::new(&font);
    for line in std::io::stdin().lock().lines() {
        let mut b = harfrust::Buffer::new();
        b.push_str(&line.unwrap());
        b.guess_segment_properties();
        let t = std::time::Instant::now();
        let _ = harfrust::shape(&sf, &mut b, harfrust::ShapeOptions::new());
        if std::env::args().nth(2).is_some() { eprintln!("{:.1} ms", t.elapsed().as_secs_f64() * 1e3); }
        let v: Vec<String> = b.glyph_infos().iter().zip(b.glyph_positions())
            .map(|(i, p)| format!("{}:{},{},{}", i.glyph_id, p.x_offset, p.y_offset, p.x_advance)).collect();
        println!("{}", v.join(" "));
    }
}
