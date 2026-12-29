"""\\newcommand inside the font: a small machine made of substitution passes.

A pass sweeps the line once, left to right, and each glyph can see the nearest
marks before it. So a cursor mark in a macro's definition can be read from any
distance: every step moves the cursor on by one letter, and every place that
uses the macro appends the letter the cursor is on. There are no loops, so the
same few passes are listed many times over; the copies share their data.

The line is kept in families of glyphs, one glyph per character in each:
    zm_ text    zb_ a definition's text, unread    zV_ under the cursor    zs_ read
    za1_ .. an argument, unread    zV1_ .. under that argument's cursor
Structural braces are the characters "o" and "c", and "p" keeps a \\\\cdot apart
from a letter that is pasted after it.
"""
import string

KEYWORDS = {"newcommand": "nc", "renewcommand": "nc", "providecommand": "nc", "DeclareRobustCommand": "nc", "def": "df", "gdef": "df",
            "DeclareMathOperator": "mo"}
LET = string.ascii_letters


def install(e, chars, others, t, phases=10, name=14, body=96, nargs=4, arg=48, depth=12):
    """chars: code points macros can contain; others: code points that only pass
    by. t(cp) is the glyph of a code point."""
    mark, base = e.mark, e.base
    N = range(1, nargs + 1)
    X = {f"{cp:X}": t(cp) for cp in chars}
    XS = [*X, "o", "c", "p"]
    LX = [f"{ord(c):X}" for c in LET]
    fam = {}

    def family(f, xs, m):
        fam[f] = {x: (mark if m else base)(f"z{f}_{x}") for x in xs}
        return fam[f]
    m = family("m", [x for x in XS if x not in "oc"], False)
    m["o"], m["c"] = mark("zm_o"), mark("zm_c")
    Y = {f"{cp:X}": base(f"zm_{cp:X}") for cp in others}
    b, V, s = family("b", XS, False), family("V", XS, True), family("s", XS, False)
    Nn, G, Gq, g, d, k, K = (family(f, LX, mk) for f, mk in (("N", 1), ("G", 1), ("Gq", 0), ("g", 0), ("d", 0), ("k", 0), ("K", 0)))
    a = {j: family(f"a{j}", XS, False) for j in N}
    Va = {j: family(f"V{j}", XS, True) for j in N}
    A, E, VEj, H, Hq = ({j: mark(f"z{f}{j}") for j in N} for f in ("A", "E", "VE", "H", "Hq"))
    P = {f: {j: (mark if f == "Vp" else base)(f"z{f}_{j}") for j in N} for f in ("bp", "Vp", "sp")}
    nd, na = {j: mark(f"znd_{j}") for j in N}, {j: mark(f"zna_{j}") for j in N}
    site, R = {j: mark(f"zsite_{j}") for j in range(nargs + 1)}, {j: mark(f"zR_{j}") for j in N}
    lo, lc = {j: mark(f"zlo_{j}") for j in range(1, depth + 2)}, {j: mark(f"zlc_{j}") for j in range(1, depth + 2)}
    hs1, hs2, hbo, hbc, hq, hqc, hh, nend, c1, c2, wb, zz, spent, zh, zn = \
        (base("z" + n) for n in "hs1 hs2 hbo hbc hq hqc hh nend c1 c2 wb zz as zh zn".split())
    NB, NBa, BO, BOa, BOs, BC, BCh, VE, S, Sq, SITE, Rq, SX, SXk, RX, ao, acl, spd, SG, zx, bh = \
        (mark("z" + n) for n in "NB NBa BO BOa BOs BC BCh VE S Sq SITE Rq SX SXk RX ao acl spd SG zx bh".split())
    kws = [w + st for w, ty in KEYWORDS.items() for st in ([""] if ty == "df" else ["*", ""])]
    Kw = {f: {w: mark(f"zK{f}_{i}") for i, w in enumerate(kws)} for f in "tbvardh"}
    type_ = {w: KEYWORDS[w.rstrip("*")] for w in kws}
    Kall = {x for f in "tvardh" for x in Kw[f].values()}
    kst = lambda f: set(Kw[f].values())
    sp, bs, hash_, lbr, rbr = m["20"], m["5C"], m["23"], m["5B"], m["5D"]
    mL = {m[x] for x in LX}
    vals = lambda f: set(f.values())
    lit = lambda w: [t(ord(c)) for c in w]
    ml = lambda w: [m[f"{ord(c):X}"] for c in w]

    def ctx(rules, see=(), base=False):
        # braces and definitions are never invisible to a pass over ordinary text
        e.ctx(rules, {*see, m["o"], m["c"], BC, *Kall} if base else see, base, "macros")

    def rev(mapping):
        return {v: k_ for k_, v in mapping.items()}

    # --- set up: only a line with a definition ever leaves its ordinary glyphs
    e.liga({tuple(lit("\\" + w)): Kw["t"][w] for w in kws}, "macros")
    tL = {t(ord(c)) for c in LET}
    ctx([([], {Kw["t"][w]: Kw["b"][w] for w in kws}, [tL])], base=True)
    e.simple({Kw["b"][w]: lit("\\" + w) for w in kws}, "macros")
    allm = vals(m) | vals(Y)
    plain = {X[x]: m[x] for x in X if x not in ("7B", "7D")}
    plain |= {t(0x7B): m["o"], t(0x7D): m["c"]} | {t(int(x, 16)): y for x, y in Y.items()}
    ctx([([kst("t") | allm], plain, [])], base=True)
    # \{ and \} are ordinary characters
    ctx([([c1], {bs: c2, m["o"]: m["7B"], m["c"]: m["7D"]}, []), ([], {bs: c1}, [])], base=True)
    e.simple({c1: bs, c2: bs}, "macros")
    digits = {m[str(30 + j)]: j for j in N}
    ctx([([kst("t")], {sp: hs1, m["o"]: hbo, bs: NB}, []), ([hs1], {m["o"]: hbo, bs: NB}, []), ([hbo], {bs: NB}, []),
         ([{NB}], {m[x]: b[x] for x in LX}, []),
         ([{b[x] for x in LX}], {**{m[x]: b[x] for x in LX}, m["c"]: [nend, hbc], m["o"]: [nend, BO], sp: [nend, hs2], lbr: [nend, hq], hash_: [nend, hh]}, []),
         ([{hbc, hs2, hqc}], {sp: hs2, m["o"]: BO}, []), ([{hbc, hs2}], {lbr: hq}, []),
         ([{hq, hh}], {x: nd[j] for x, j in digits.items()}, []), ([vals(nd)], {rbr: hqc, hash_: hh, m["o"]: BO}, [])], base=True, see={BO})
    state = lambda first: {1: {first, lo[1], lc[1]}, **{j: {lo[j], lc[j]} for j in range(2, depth + 1)}}

    def braces(first, close, also=()):
        """Number braces from `first` until the one that closes it."""
        st = state(first)
        rules = []
        for j, q in st.items():
            up = {m["o"]: lo[j + 1]}
            if also:
                up |= {ao: lo[j + 1]}
            rules.append(([q], {**up, m["c"]: close if j == 1 else lc[j - 1], **dict(also)}, []))
        ctx(rules, see={close} | Kall)
    braces(BO, BC)
    unlabel = {x: m["o"] for x in vals(lo)} | {x: m["c"] for x in vals(lc)}
    e.simple(unlabel, "macros")
    for star in ("*", ""):
        ks = {Kw["t"][w] for w in kws if type_[w] == "mo" and w.endswith("*") == bool(star)}
        ctx([([ks], {BO: [BO, *ml("\\operatorname" + star), m["o"]]}, [])], see=kst("t"))
    ks = {Kw["t"][w] for w in kws if type_[w] == "mo"}
    ctx([([ks], {BC: [m["c"], BC]}, [])], see=kst("t"))
    ctx([([], {Kw["t"][w]: Kw["v"][w] for w in kws}, [BC])], see=kst("t"))

    # --- one definition per phase; later copies of a phase share its lookups
    prog = []

    def step(fn, *q, **kw):
        fn(*q, **kw)
        prog.append(len(e.main) - 1)
        return prog[-1]

    def loop(ids, n):
        for _ in range(n - 1):
            for i in ids:
                e.again(i)
                prog.append(i)

    step(ctx, [([kst("v") | kst("a")], {x: x for x in kst("v")}, []), ([], {Kw["v"][w]: Kw["a"][w] for w in kws}, [])])
    step(ctx, [([kst("a")], {NB: NBa}, []), ([{NBa} | vals(na)], {**{nd[j]: na[j] for j in N}, BO: BOa}, [])], see=Kall | {NB, BO} | vals(nd))
    inbody = {BOa} | vals(b) | vals(P["bp"])
    step(ctx, [([bh], {**{x: P["bp"][j] for x, j in digits.items()}, hash_: b["23"]}, []), ([inbody], {hash_: bh}, []), ([inbody], {m[x]: b[x] for x in XS if x != "23"}, []),
               ([c1], {bs: c2}, []), ([], {bs: c1}, [])], base=True, see={BC})
    read = vals(s) | vals(P["sp"])
    adv = step(ctx, [([], {**{V[x]: s[x] for x in XS}, **{P["Vp"][j]: P["sp"][j] for j in N}, Sq: S}, []),
                     ([read | {NBa, BOs}], {**{b[x]: V[x] for x in XS}, **{P["bp"][j]: P["Vp"][j] for j in N}, nend: VE, BC: [VE, BC]}, []),
                     ([], {Gq[x]: g[x] for x in LX}, [mL]), ([], {Gq[x]: G[x] for x in LX}, []),
                     ([{c1} | vals(g)], {m[x]: Nn[x] for x in LX}, [])], base=True, see={VE} | vals(Nn) | vals(G))
    cur = {V[x] for x in LX}
    cmp_ = step(ctx, [*[([V[x]], {Nn[x]: Gq[x]}, []) for x in LX], ([cur | {VE}], {Nn[x]: d[x] for x in LX}, []),
                      ([VE], {G[x]: K[x] for x in LX}, []), ([cur], {G[x]: d[x] for x in LX}, [])])
    loop([adv, cmp_], name)
    found = vals(k) | vals(K)
    step(lambda: e.reverse([({g[x]: k[x] for x in LX} | {c1: SITE}, [found])], base=True, tag="macros"))
    letters = {f[x]: m[x] for f in (Nn, G, Gq, g, d) for x in LX}
    step(e.simple, {**letters, c1: bs, c2: bs}, "macros")
    step(ctx, [([na[j]], {SITE: site[j]}, []) for j in N] + [([NBa], {SITE: site[0]}, [])])
    step(e.simple, {K[x]: [K[x], Rq] for x in LX}, "macros")
    step(ctx, [([site[0]], {Rq: S}, [])] + [([site[j]], {Rq: R[j]}, []) for j in N])
    anyR = vals(R)
    word = {wb} | vals(d)
    for j in N:
        # an argument that is a single character or command gets braces
        step(ctx, [([anyR], {sp: spd, m["p"]: spd, m["o"]: ao, bs: [ao, wb], **{m[x]: [ao, m[x], m["c"]] for x in XS if x not in ("20", "p", "o", "c", "5C")}}, []),
                   ([word], {m[x]: d[x] for x in LX}, [mL]), ([word], {m[x]: [d[x], m["c"]] for x in LX}, []),
                   ([wb], {m[x]: [m[x], m["c"]] for x in XS if x not in LX and x not in ("o", "c", "p")}, [])], base=True, see={ao, S, *vals(E)})
        step(braces, ao, acl, {**{x: SX for x in vals(site)}, **{x: RX for x in anyR | {S}}})
        ina = {A[j]} | vals(a[j])
        step(ctx, [([ina], {**{m[x]: a[j][x] for x in XS}, **{x: a[j]["o"] for x in vals(lo)}, **{x: a[j]["c"] for x in vals(lc)}, SX: [a[j]["5C"], SXk], wb: a[j]["5C"], acl: E[j],
                            **{f[x]: a[j][x] for f in (k, K, d) for x in LX},
                            # a use in here may already have some of its own arguments
                            **{A[i]: a[j]["o"] for i in range(1, j)}, **{E[i]: a[j]["c"] for i in range(1, j)}, **{a[i][x]: a[j][x] for i in range(1, j) for x in XS}}, []), ([], {ao: A[j]}, [])], base=True, see={E[j]})
        step(ctx, [([R[i]], {E[j]: [E[j], R[i - 1] if i > 1 else S]}, []) for i in N])
    step(ctx, [([], {Kw["a"][w]: Kw["r"][w] for w in kws}, [SXk])])  # nested uses are left for another phase
    step(ctx, [([], {x: SG for x in vals(site)}, [S])])
    step(ctx, [([{SG, zz}], {x: zz for x in found}, []),
               ([vals(site) | vals(m)], {**{f[x]: m[x] for f in (k, K) for x in LX}, spd: sp, **{A[j]: m["o"] for j in N}, **{E[j]: m["c"] for j in N},
                                         **{a[j][x]: m[x] for j in N for x in XS}}, [])], base=True)
    step(e.simple, {BOa: BOs}, "macros")
    adv2 = step(lambda: e.again(adv))
    prog[-1] = adv
    copy = step(ctx, [([V[x]], {S: [m[x], Sq]}, []) for x in XS] + [([P["Vp"][j]], {S: [m["p"], H[j], Sq]}, []) for j in N] + [([VE], {S: m["p"]}, [])])
    loop([adv, copy], body)
    adva = step(ctx, [([], {**{Va[j][x]: spent for j in N for x in XS}, **{Hq[j]: H[j] for j in N}}, []),
                      ([{spent} | vals(A)], {**{a[j][x]: Va[j][x] for j in N for x in XS}, **{E[j]: VEj[j] for j in N}}, [])], base=True)
    copies = [step(ctx, [([Va[j][x]], {H[j]: [m[x], Hq[j]]}, []) for x in XS] + [([VEj[j]], {H[j]: m["p"]}, [])]) for j in N]
    loop([adva, *copies], arg)
    # put the definition back together, and forget the rest
    step(ctx, [([], {NBa: NB, BOs: BO, **{na[j]: nd[j] for j in N}}, []),
               ([{NB} | {b[x] for x in LX}], {**{s[x]: b[x] for x in LX}, **{V[x]: b[x] for x in LX}, VE: nend}, []),
               ([{BO} | vals(m)], {**{f[x]: m[x] for f in (s, V, b) for x in XS}, **{P[f][j]: [m["23"], m[f"3{j}"]] for f in P for j in N}, VE: zx}, [])], base=True)
    step(e.simple, {**{x: zx for x in [SG, zz, bh, spent, SXk, RX, spd, *vals(A), *vals(VEj), *vals(E), *anyR]}, **{x: m["2026"] for x in [S, Sq, *vals(H), *vals(Hq)]},
                    **{x: bs for x in vals(site)}, **{f[x]: m[x] for f in (k, K, d) for x in LX}, wb: bs, **{x: zx for j in N for x in [*vals(a[j]), *vals(Va[j])]},
                    **{Kw["r"][w]: Kw["v"][w] for w in kws}, **{Kw["a"][w]: Kw["d"][w] for w in kws}, **unlabel, ao: m["o"], acl: m["c"]}, "macros")
    for _ in range(phases - 1):
        for i in prog:
            e.again(i)

    # --- definitions vanish once something follows them, everything else is text again
    seen = (allm - {sp}) | Kall
    ctx([([], {BC: BCh}, [seen]), ([], {BC: BCh}, [sp, seen])], base=True)
    ctx([([], {Kw["d"][w]: Kw["h"][w] for w in kws}, [BCh])], see=Kall | {BC})
    head = {hs1: sp, hs2: sp, hbo: m["o"], hbc: m["c"], hq: lbr, hqc: rbr, hh: hash_, NB: bs, BO: m["o"], BC: m["c"], **{nd[j]: m[f"3{j}"] for j in N}, **{b[x]: m[x] for x in XS}}
    ctx([([kst("h") | {zh}], {x: zh for x in [*(set(head) - {BC}), nend, *allm]}, []), ([BCh], {sp: zx}, [])], base=True)
    e.simple({**head, nend: zn, BCh: m["c"], **{x: zh for x in kst("h")}}, "macros")
    ctx([([zh], {m["c"]: zh}, [])], base=True)
    back = {m[x]: g_ for x, g_ in X.items()} | {y: t(int(x, 16)) for x, y in Y.items()} | {m["o"]: t(0x7B), m["c"]: t(0x7D), zh: zn, zx: zn, m["p"]: zn}
    e.simple({**back, **{Kw[f][w]: lit("\\" + w) for f in "tvd" for w in kws}}, "macros")
    for _ in range(2):
        e.liga({(zn,) * n: zn for n in range(2, 33)}, "macros")
    e.liga({(zn, x): x for x in {*back.values()} - {zn}}, "macros")
    e.simple({zn: "nul"}, "macros")
