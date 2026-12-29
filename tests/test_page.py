"""Open papers on the page like a reader would, and take pictures of them.
test_page.py <paper folder or .tex> ... writes dist/shots/paper_<name>_<n>.png"""
import io, os, sys, tarfile
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.environ.get("CHROMIUM") or None, args=["--allow-file-access-from-files"])
    pg = b.new_page(viewport={"width": 1000, "height": 1300})
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(f"file://{os.getcwd()}/_site/index.html")
    for path in sys.argv[1:]:
        name = os.path.basename(path.rstrip("/"))
        if os.path.isdir(path):
            buf = io.BytesIO()
            with tarfile.open(fileobj=buf, mode="w:gz") as t:
                t.add(path, arcname="")
            pg.set_input_files("#file", {"name": name + ".tar.gz", "mimeType": "application/gzip", "buffer": buf.getvalue()})
        else:
            pg.set_input_files("#file", path)
        pg.wait_for_selector("#paper:not([hidden])", timeout=60000)
        pg.evaluate("document.fonts.ready")
        ms = pg.evaluate("() => { const t = performance.now(); document.body.offsetHeight; return performance.now() - t }")
        r = pg.evaluate("""() => { const a = document.getElementById('paper'), w = a.clientWidth; return {blocks: a.children.length, height: a.scrollHeight,
            wide: [...a.querySelectorAll('.math,.table')].filter(d => d.scrollWidth > d.clientWidth + 1).length, inlineWide: [...a.querySelectorAll('span')].filter(s => s.getBoundingClientRect().width > w).length} }""")
        print(name, r, f"layout {ms:.0f} ms", flush=True)
        for i in range(3):
            pg.evaluate("y => scrollTo(0, y)", [0, r["height"] * .35, r["height"] * .75][i])
            pg.wait_for_timeout(300)
            pg.screenshot(path=f"dist/shots/paper_{name[:12]}_{i}.png")
        pg.click("#back")
    print("page errors:", errors)
    b.close()
    raise SystemExit(bool(errors))
