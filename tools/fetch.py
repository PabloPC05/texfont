"""Download a sample of recent arXiv sources, politely (one request every 3 s)."""
import gzip, io, os, re, sys, tarfile, time, urllib.request
CATS = "cs.CL cs.LG cs.CV math.PR math.AG math.CO stat.ML hep-th hep-ph astro-ph.GA cond-mat.str-el quant-ph econ.EM eess.SP q-bio.NC physics.optics".split()
N = int(sys.argv[1])
OUT = sys.argv[2] if len(sys.argv) > 2 else "corpus"


def get(u):
    time.sleep(3)
    r = urllib.request.Request(u, headers={"User-Agent": "texfont-coverage/0.1 (small sample of sources)"})
    return urllib.request.urlopen(r, timeout=60).read()


for cat in CATS:
    ids = re.findall(r"<id>http://arxiv.org/abs/([^<]+)</id>", get(f"https://export.arxiv.org/api/query?search_query=cat:{cat}&sortBy=submittedDate&sortOrder=descending&max_results={N}").decode())
    for a in ids:
        d = f"{OUT}/{cat}_{a.replace('/', '_')}"
        if os.path.exists(d):
            continue
        try:
            raw = get(f"https://export.arxiv.org/e-print/{a}")
            if raw[:4] == b"%PDF":
                continue
            os.makedirs(d)
            data = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
            try:
                t = tarfile.open(fileobj=io.BytesIO(data))
                for m in t.getmembers():
                    if m.isfile() and m.name.lower().endswith((".tex", ".sty", ".bbl", ".ltx")) and ".." not in m.name and m.size < 5e6:
                        m.name = m.name.lstrip("/")
                        t.extract(m, d, filter="data")
            except tarfile.ReadError:
                open(d + "/main.tex", "wb").write(data)
        except Exception as x:
            print(a, x, flush=True)
    print(cat, len(ids), flush=True)
