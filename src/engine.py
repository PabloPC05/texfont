"""Tiny assembler for OpenType layout programs.

Marks are used as invisible machine state: every contextual lookup names the
glyphs it wants to see and a mark filtering set hides everything else, so
"the previous glyph" can mean "the enclosing brace" or "the last digit of the
running sum", however far away it is.
"""
import struct

from fontTools.otlLib import builder as ob
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.DefaultTable import DefaultTable


def fs(x):
    return frozenset([x]) if isinstance(x, str) else frozenset(x)


def group_rules(rules):
    """Split rules into runs whose glyph sets are pairwise equal or disjoint,
    so each run fits one class-based subtable without changing its meaning."""
    out, owner = [], [{}, {}, {}]
    for rule in rules:
        back, mapping, ahead = rule
        want = [(0, x) for x in back] + [(1, fs(mapping))] + [(2, x) for x in ahead]
        for attempt in range(2):
            trial = [dict(o) for o in owner] if attempt == 0 else [{}, {}, {}]
            known = [set(o.values()) for o in trial]
            fits = True
            for w, x in want:
                if x not in known[w]:
                    if any(g in trial[w] for g in x):
                        fits = False
                        break
                    known[w].add(x)
                    trial[w].update(dict.fromkeys(x, x))
            if fits and (attempt or out and len(out[-1]) < 1000):  # offsets are 16 bits
                break
        if attempt or not out:
            out.append([])
        out[-1].append(rule)
        if not fits:  # clashes with itself: it needs coverages, so keep it alone
            out.append([])
            trial = [{}, {}, {}]
        owner = trial
    return [g for g in out if g]


class Engine:
    def __init__(self):
        self.kind = {}  # glyph -> 1 base / 3 mark
        self.order = [".notdef"]
        self.kind[".notdef"] = 1
        self.main = []  # (kind, payload, filter)
        self.pools, self.placed = [], {}

    def mark(self, *names):
        for n in names:
            if n not in self.kind:
                self.kind[n] = 3
                self.order.append(n)
        return names[0]

    def base(self, *names):
        for n in names:
            if n not in self.kind:
                self.kind[n] = 1
                self.order.append(n)
        return names[0]

    # --- lookups, applied in the order these are called ---
    def simple(self, mapping, tag=""):
        if mapping:
            self.main.append(("simple", dict(mapping), None, tag))

    def liga(self, mapping, tag=""):
        self.main.append(("liga", dict(mapping), None, tag))

    def ctx(self, rules, see=(), base=False, tag=""):
        """rules: (back, mapping, ahead); first match wins.

        Only marks mentioned by a rule or listed in `see` are visible. With
        base=True ordinary (base) glyphs are visible as well.
        """
        out = []
        seen = set(see)
        for back, mapping, ahead in rules:
            if not mapping:
                continue
            back = [fs(b) for b in back]
            ahead = [fs(a) for a in ahead]
            if any(not x for x in back + ahead):
                continue
            out.append((back, dict(mapping), ahead))
            seen.update(mapping)
            for x in back + ahead:
                seen |= x
        if out:
            marks = frozenset(g for g in seen if self.kind[g] == 3)
            self.main.append(("base" if base else "ctx", out, marks, tag))

    def reverse(self, rules, base=False, tag=""):
        """Right-to-left single substitution: (mapping, ahead) with what follows already done."""
        out, marks = [], set()
        for mapping, ahead in rules:
            ahead = [fs(a) for a in ahead]
            out.append(([], dict(mapping), ahead))
            marks |= set(mapping).union(*ahead)
        self.main.append(("reverse_base" if base else "reverse", out, frozenset(g for g in marks if self.kind[g] == 3), tag))

    def again(self, i):
        """Run lookup i once more here. All copies share the same data."""
        self.main.append(("same", i, None, "again"))

    # --- output ---
    def _place(self, mapping):
        """Index of a nested lookup containing `mapping`.

        The calling rule already restricts which glyph is replaced, so maps
        that never disagree share one lookup.
        """
        single = all(isinstance(v, str) for v in mapping.values())
        items = [(k, v if single else ((v,) if isinstance(v, str) else tuple(v))) for k, v in mapping.items()]
        key = (single, frozenset(items))
        if key in self.placed:
            return self.placed[key]
        for i, (kind, pool) in enumerate(self.pools):
            if kind == single and all(pool.get(k, v) == v for k, v in items):
                break
        else:
            i, pool = len(self.pools), {}
            self.pools.append((single, pool))
        pool.update(items)
        self.placed[key] = i
        return i

    def check(self):
        for kind, payload, _, tag in self.main:
            if kind == "same":
                continue
            for m in [payload] if kind in ("simple", "liga") else [r[1] for r in payload]:
                for k, v in m.items():
                    used = list(k) if kind == "liga" else [k]
                    used += [v] if isinstance(v, str) else list(v)
                    for g in used:
                        if g not in self.kind:
                            raise KeyError(f"{tag}: unknown glyph {g!r}")

    def _coverage(self, glyphs, ids):
        key = frozenset(glyphs)
        if key not in self._cov:
            self._cov[key] = ob.buildCoverage(key, ids)
        return self._cov[key]

    def _record(self, mapping, n_main):
        r = ot.SubstLookupRecord()
        r.SequenceIndex, r.LookupListIndex = 0, n_main + self._place(mapping)
        return r

    def _subtable(self, group, n_main, ids):
        st = ot.ChainContextSubst()
        if len(group) == 1:
            back, mapping, ahead = group[0]
            st.Format = 3
            st.BacktrackCoverage = [self._coverage(x, ids) for x in reversed(back)]
            st.BacktrackGlyphCount = len(back)
            st.InputCoverage = [self._coverage(mapping, ids)]
            st.InputGlyphCount = 1
            st.LookAheadCoverage = [self._coverage(x, ids) for x in ahead]
            st.LookAheadGlyphCount = len(ahead)
            st.SubstLookupRecord = [self._record(mapping, n_main)]
            st.SubstCount = 1
            return st
        st.Format = 2
        classes = [{}, {}, {}]

        def cls(which, glyphs):
            return classes[which].setdefault(fs(glyphs), len(classes[which]) + 1)
        by_input = {}
        for back, mapping, ahead in group:
            r = ot.ChainSubClassRule()
            r.Backtrack = [cls(0, x) for x in reversed(back)]
            r.LookAhead = [cls(2, x) for x in ahead]
            r.Input = []
            r.BacktrackGlyphCount, r.LookAheadGlyphCount, r.InputGlyphCount = len(back), len(ahead), 1
            r.SubstLookupRecord = [self._record(mapping, n_main)]
            r.SubstCount = 1
            by_input.setdefault(cls(1, mapping), []).append(r)
        st.Coverage = self._coverage(frozenset().union(*classes[1]), ids)
        for attr, kind, cl in zip(("BacktrackClassDef", "InputClassDef", "LookAheadClassDef"),
                                  (ot.BacktrackClassDef, ot.InputClassDef, ot.LookAheadClassDef), classes):
            c = kind()
            c.classDefs = {g: n for gs, n in cl.items() for g in gs}
            setattr(st, attr, c)
        st.ChainSubClassSet = [None] * (len(classes[1]) + 1)
        for n, rules in by_input.items():
            cs = ot.ChainSubClassSet()
            cs.ChainSubClassRule, cs.ChainSubClassRuleCount = rules, len(rules)
            st.ChainSubClassSet[n] = cs
        st.ChainSubClassSetCount = len(st.ChainSubClassSet)
        return st

    def _replace(self, items, single, font):
        """A lookup replacing one glyph by one or by several, split so that offsets fit."""
        lk = None
        step = 20000 if single else 3000
        for i in range(0, max(1, len(items)), step):
            b = (ob.SingleSubstBuilder if single else ob.MultipleSubstBuilder)(font, None)
            b.mapping = {k: v if single else tuple(v) for k, v in items[i:i + step]}
            part = b.build()
            if lk:
                lk.SubTable += part.SubTable
                lk.SubTableCount = len(lk.SubTable)
            else:
                lk = part
        return lk

    def build(self, features):
        """Return (GSUB table, GDEF table). All lookups go under each feature."""
        self.check()
        font = TTFont()
        font.setGlyphOrder(self.order)
        ids = font.getReverseGlyphMap()
        self._cov = {}
        sets, set_ids = [], {}
        lookups = []
        n_main = len(self.main)
        at = []  # main lookup -> which compiled lookup it is

        for i, (kind, payload, marks, tag) in enumerate(self.main):
            if kind == "same":
                at.append(at[payload])
                continue
            at.append(len(lookups))
            if kind == "simple":
                single = all(isinstance(v, str) for v in payload.values())
                items = [(k, v if single or not isinstance(v, str) else (v,)) for k, v in payload.items()]
                lookups.append(self._replace(items, single, font))
                continue
            if kind == "liga":
                # split so that offsets fit; longer ligatures of a glyph come first
                keys = sorted(payload, key=lambda k: (ids[k[0]], -len(k)))
                lk = None
                for i in range(0, max(1, len(keys)), 3000):
                    b = ob.LigatureSubstBuilder(font, None)
                    b.ligatures = {k: payload[k] for k in keys[i:i + 3000]}
                    part = b.build()
                    if lk:
                        lk.SubTable += part.SubTable
                        lk.SubTableCount = len(lk.SubTable)
                    else:
                        lk = part
                lookups.append(lk)
                continue
            if marks not in set_ids:
                set_ids[marks] = len(sets)
                sets.append(marks)
            lk = ot.Lookup()
            if kind.startswith("reverse"):
                lk.LookupType, lk.LookupFlag, lk.MarkFilteringSet = 8, 0x10 if kind == "reverse_base" else 0x16, set_ids[marks]
                lk.SubTable = []
                for _, mapping, ahead in payload:
                    st = ot.ReverseChainSingleSubst()
                    st.Format = 1
                    st.Coverage = self._coverage(mapping, ids)
                    st.BacktrackCoverage, st.BacktrackGlyphCount = [], 0
                    st.LookAheadCoverage = [self._coverage(x, ids) for x in ahead]
                    st.LookAheadGlyphCount = len(ahead)
                    st.Substitute = [mapping[g] for g in sorted(mapping, key=ids.get)]
                    st.GlyphCount = len(mapping)
                    lk.SubTable.append(st)
                lk.SubTableCount = len(lk.SubTable)
                lookups.append(lk)
                continue
            lk.LookupType = 6
            # IgnoreBase|IgnoreLigature unless bases matter; always filter marks
            lk.LookupFlag = 0x10 | (0 if kind == "base" else 0x06)
            lk.MarkFilteringSet = set_ids[marks]
            lk.SubTable = []
            for group in group_rules(payload):
                lk.SubTable.append(self._subtable(group, n_main, ids))
            lk.SubTableCount = len(lk.SubTable)
            lookups.append(lk)
        at += range(len(lookups), len(lookups) + len(self.pools))
        for single, pool in self.pools:
            lookups.append(self._replace(list(pool.items()), single, font))
        for lk in lookups:  # 32-bit offsets everywhere, so nothing can overflow
            ext = []
            for st in lk.SubTable:
                x = ot.ExtensionSubst()
                x.Format = 1
                x.ExtSubTable = st
                ext.append(x)
            lk.SubTable, lk.LookupType = ext, 7

        gsub = newTable("GSUB")
        gsub.table = layout_table(ot.GSUB(), lookups, {t: range(n_main) for t in features})
        gsub = repeat_lookups(gsub, at, font)
        gdef = newTable("GDEF")
        t = gdef.table = ot.GDEF()
        t.Version = 0x00010002
        t.GlyphClassDef = ot.GlyphClassDef()
        t.GlyphClassDef.classDefs = dict(self.kind)
        t.AttachList = t.LigCaretList = t.MarkAttachClassDef = None
        t.MarkGlyphSetsDef = ob.buildMarkGlyphSetsDef(sets, ids)
        # HarfBuzz ignores a table with more subtables than this
        assert sum(len(lookups[i].SubTable) for i in at) < 0x4000 - 500, sum(len(lookups[i].SubTable) for i in at)
        return gsub, gdef


def repeat_lookups(table, at, font):
    """List lookup at[i] as lookup i. A lookup list is only offsets, so a repeated
    lookup costs two bytes, but fontTools would compile it again each time."""
    data = table.compile(font)
    start = struct.unpack_from(">H", data, 8)[0]
    n, = struct.unpack_from(">H", data, start)
    offsets = struct.unpack_from(f">{n}H", data, start + 2)
    grow = 2 * (len(at) - n)
    # scripts and features on their own, so that nothing of theirs is in between
    table.table.LookupList.Lookup, table.table.LookupList.LookupCount = [], 0
    head = bytearray(table.compile(font))
    struct.pack_into(">H", head, 8, len(head))
    raw = DefaultTable(table.tableTag)
    raw.data = bytes(head) + struct.pack(f">{len(at) + 1}H", len(at), *(offsets[i] + grow for i in at)) + data[start + 2 + 2 * n:]
    return raw


def layout_table(t, lookups, features):
    t.Version = 0x00010000
    t.LookupList = ot.LookupList()
    t.LookupList.Lookup = lookups
    t.LookupList.LookupCount = len(lookups)
    t.FeatureList = ot.FeatureList()
    t.FeatureList.FeatureRecord = []
    for tag in sorted(features):
        r = ot.FeatureRecord()
        r.FeatureTag = tag
        r.Feature = ot.Feature()
        r.Feature.FeatureParams = None
        r.Feature.LookupListIndex = list(features[tag])
        r.Feature.LookupCount = len(r.Feature.LookupListIndex)
        t.FeatureList.FeatureRecord.append(r)
    t.FeatureList.FeatureCount = len(t.FeatureList.FeatureRecord)
    t.ScriptList = ot.ScriptList()
    t.ScriptList.ScriptRecord = []
    for tag in ("DFLT", "cyrl", "grek", "latn", "math"):
        s = ot.ScriptRecord()
        s.ScriptTag = tag
        s.Script = ot.Script()
        s.Script.LangSysRecord = []
        s.Script.LangSysCount = 0
        d = s.Script.DefaultLangSys = ot.DefaultLangSys()
        d.LookupOrder = None
        d.ReqFeatureIndex = 0xFFFF
        d.FeatureIndex = list(range(t.FeatureList.FeatureCount))
        d.FeatureCount = len(d.FeatureIndex)
        t.ScriptList.ScriptRecord.append(s)
    t.ScriptList.ScriptCount = len(t.ScriptList.ScriptRecord)
    return t
