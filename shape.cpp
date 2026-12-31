// shape FONT.otf LINES.txt OUT.txt dw|usp|room|least|outlines : shapes every line with DirectWrite or Uniscribe and writes the glyphs and positions
#define NOMINMAX
#include <windows.h>
#include <d2d1.h>
#include <dwrite_3.h>
#include <usp10.h>
#include <wrl/client.h>
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <string>
#include <vector>
using Microsoft::WRL::ComPtr;
#define CK(x) do { HRESULT h_ = (x); if (FAILED(h_)) { fprintf(stderr, "%s failed: %08lx\n", #x, h_); exit(2); } } while (0)

static std::wstring wide(const std::string& s) {
  std::wstring w(MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0), 0);
  MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), (int)w.size());
  return w;
}

struct Sink : IDWriteTextRenderer {
  std::string out; UINT16 count = 0;
  HRESULT __stdcall QueryInterface(REFIID i, void** p) override {
    if (i == __uuidof(IDWriteTextRenderer) || i == __uuidof(IDWritePixelSnapping) || i == __uuidof(IUnknown)) { *p = this; return S_OK; }
    *p = nullptr; return E_NOINTERFACE;
  }
  ULONG __stdcall AddRef() override { return 1; }
  ULONG __stdcall Release() override { return 1; }
  HRESULT __stdcall IsPixelSnappingDisabled(void*, BOOL* b) override { *b = TRUE; return S_OK; }
  HRESULT __stdcall GetCurrentTransform(void*, DWRITE_MATRIX* m) override { *m = {1, 0, 0, 1, 0, 0}; return S_OK; }
  HRESULT __stdcall GetPixelsPerDip(void*, FLOAT* p) override { *p = 1; return S_OK; }
  HRESULT __stdcall DrawGlyphRun(void*, FLOAT x, FLOAT y, DWRITE_MEASURING_MODE, const DWRITE_GLYPH_RUN* r, const DWRITE_GLYPH_RUN_DESCRIPTION* d, IUnknown*) override {
    char b[160];
    snprintf(b, sizeof b, " R%d,%u,%.2f,%.2f", r->fontFace->GetGlyphCount() == count, d->textPosition, x, y); out += b;
    for (UINT32 i = 0; i < r->glyphCount; i++) {
      snprintf(b, sizeof b, " %u:%.2f:%.2f:%.2f", r->glyphIndices[i], r->glyphAdvances ? r->glyphAdvances[i] : 0.f,
               r->glyphOffsets ? r->glyphOffsets[i].advanceOffset : 0.f, r->glyphOffsets ? r->glyphOffsets[i].ascenderOffset : 0.f);
      out += b;
    }
    out += " C";
    for (UINT32 i = 0; i < d->stringLength; i++) { snprintf(b, sizeof b, ",%u", d->clusterMap[i]); out += b; }
    return S_OK;
  }
  HRESULT __stdcall DrawUnderline(void*, FLOAT, FLOAT, const DWRITE_UNDERLINE*, IUnknown*) override { return S_OK; }
  HRESULT __stdcall DrawStrikethrough(void*, FLOAT, FLOAT, const DWRITE_STRIKETHROUGH*, IUnknown*) override { return S_OK; }
  HRESULT __stdcall DrawInlineObject(void*, FLOAT, FLOAT, IDWriteInlineObject*, BOOL, BOOL, IUnknown*) override { return S_OK; }
};

// One line of text for the analyzer, and the script runs it finds
struct Text : IDWriteTextAnalysisSource, IDWriteTextAnalysisSink {
  const std::wstring& w; struct Run { UINT32 at, n; DWRITE_SCRIPT_ANALYSIS a; }; std::vector<Run> runs;
  Text(const std::wstring& t) : w(t) {}
  HRESULT __stdcall QueryInterface(REFIID, void** p) override { *p = nullptr; return E_NOINTERFACE; }
  ULONG __stdcall AddRef() override { return 1; }
  ULONG __stdcall Release() override { return 1; }
  HRESULT __stdcall GetTextAtPosition(UINT32 p, WCHAR const** t, UINT32* n) override { *t = p < w.size() ? w.data() + p : nullptr; *n = p < w.size() ? (UINT32)w.size() - p : 0; return S_OK; }
  HRESULT __stdcall GetTextBeforePosition(UINT32 p, WCHAR const** t, UINT32* n) override { *t = p ? w.data() : nullptr; *n = p; return S_OK; }
  DWRITE_READING_DIRECTION __stdcall GetParagraphReadingDirection() override { return DWRITE_READING_DIRECTION_LEFT_TO_RIGHT; }
  HRESULT __stdcall GetLocaleName(UINT32 p, UINT32* n, WCHAR const** l) override { *l = L"en-us"; *n = (UINT32)w.size() - p; return S_OK; }
  HRESULT __stdcall GetNumberSubstitution(UINT32 p, UINT32* n, IDWriteNumberSubstitution** s) override { *s = nullptr; *n = (UINT32)w.size() - p; return S_OK; }
  HRESULT __stdcall SetScriptAnalysis(UINT32 p, UINT32 n, DWRITE_SCRIPT_ANALYSIS const* a) override { runs.push_back({p, n, *a}); return S_OK; }
  HRESULT __stdcall SetLineBreakpoints(UINT32, UINT32, DWRITE_LINE_BREAKPOINT const*) override { return S_OK; }
  HRESULT __stdcall SetBidiLevel(UINT32, UINT32, UINT8, UINT8) override { return S_OK; }
  HRESULT __stdcall SetNumberSubstitution(UINT32, UINT32, IDWriteNumberSubstitution*) override { return S_OK; }
};

// The outline of a glyph as DirectWrite draws it
struct Outline : IDWriteGeometrySink {
  unsigned long long h = 14695981039346656037ull; int n = 0;
  void add(int v) { h = (h ^ (unsigned)v) * 1099511628211ull; n++; }
  void pt(D2D1_POINT_2F p) { add((int)floor(p.x * 8 + .5)); add((int)floor(p.y * 8 + .5)); }
  HRESULT __stdcall QueryInterface(REFIID, void** p) override { *p = this; return S_OK; }
  ULONG __stdcall AddRef() override { return 1; }
  ULONG __stdcall Release() override { return 1; }
  void __stdcall SetFillMode(D2D1_FILL_MODE) override {}
  void __stdcall SetSegmentFlags(D2D1_PATH_SEGMENT) override {}
  void __stdcall BeginFigure(D2D1_POINT_2F p, D2D1_FIGURE_BEGIN) override { add(1); pt(p); }
  void __stdcall AddLines(const D2D1_POINT_2F* p, UINT32 c) override { for (UINT32 i = 0; i < c; i++) { add(2); pt(p[i]); } }
  void __stdcall AddBeziers(const D2D1_BEZIER_SEGMENT* p, UINT32 c) override { for (UINT32 i = 0; i < c; i++) { add(3); pt(p[i].point1); pt(p[i].point2); pt(p[i].point3); } }
  void __stdcall EndFigure(D2D1_FIGURE_END) override { add(4); }
  HRESULT __stdcall Close() override { return S_OK; }
};

int wmain(int, wchar_t** a) {
  std::ifstream in(a[2], std::ios::binary); std::ofstream out(a[3], std::ios::binary);
  bool dw = !wcscmp(a[4], L"dw"); std::string line; double ms = 0; int n = 0;
  ComPtr<IDWriteFactory5> f; ComPtr<IDWriteFontCollection1> col; ComPtr<IDWriteTextFormat> fmt; Sink sink;
  HDC dc = CreateCompatibleDC(nullptr);
  if (dw) {
    CK(DWriteCreateFactory(DWRITE_FACTORY_TYPE_ISOLATED, __uuidof(IDWriteFactory5), (IUnknown**)f.GetAddressOf()));
    ComPtr<IDWriteFontFile> file; ComPtr<IDWriteFontSetBuilder1> b; ComPtr<IDWriteFontSet> set;
    wchar_t full[MAX_PATH]; GetFullPathNameW(a[1], MAX_PATH, full, nullptr);
    CK(f->CreateFontFileReference(full, nullptr, &file)); CK(f->CreateFontSetBuilder(&b)); CK(b->AddFontFile(file.Get())); CK(b->CreateFontSet(&set));
    CK(f->CreateFontCollectionFromFontSet(set.Get(), &col));
    ComPtr<IDWriteFontFamily1> fam; ComPtr<IDWriteFont3> font; ComPtr<IDWriteFontFace3> face; ComPtr<IDWriteLocalizedStrings> names; wchar_t name[100];
    CK(col->GetFontFamily(0, &fam)); CK(fam->GetFont(0, &font)); CK(font->CreateFontFace(&face)); sink.count = face->GetGlyphCount();
    CK(fam->GetFamilyNames(&names)); CK(names->GetString(0, name, 100));
    CK(f->CreateTextFormat(name, col.Get(), DWRITE_FONT_WEIGHT_NORMAL, DWRITE_FONT_STYLE_NORMAL, DWRITE_FONT_STRETCH_NORMAL, 100, L"en-us", &fmt));
    CK(fmt->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP));
  } else {
    if (!AddFontResourceExW(a[1], FR_PRIVATE, nullptr)) { fprintf(stderr, "font not added\n"); return 2; }
    HFONT h = CreateFontW(-100, 0, 0, 0, 400, 0, 0, 0, DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, 0, 0, 0, L"TexFont");
    SelectObject(dc, h); wchar_t name[100]; GetTextFaceW(dc, 100, name); fwprintf(stderr, L"face %s\n", name);
  }
  if (!wcscmp(a[4], L"outlines")) {
    ComPtr<IDWriteFontFile> file; ComPtr<IDWriteFontFace> face; ComPtr<IDWriteFactory> g; wchar_t full[MAX_PATH]; GetFullPathNameW(a[1], MAX_PATH, full, nullptr);
    CK(DWriteCreateFactory(DWRITE_FACTORY_TYPE_ISOLATED, __uuidof(IDWriteFactory), (IUnknown**)g.GetAddressOf()));
    CK(g->CreateFontFileReference(full, nullptr, &file)); IDWriteFontFile* fs[] = {file.Get()}; CK(g->CreateFontFace(DWRITE_FONT_FACE_TYPE_CFF, 1, fs, 0, DWRITE_FONT_SIMULATIONS_NONE, &face));
    for (int i = 0; i < face->GetGlyphCount(); i++) {
      UINT16 id = (UINT16)i; Outline o; DWRITE_GLYPH_METRICS m; CK(face->GetDesignGlyphMetrics(&id, 1, &m)); CK(face->GetGlyphRunOutline(1000, &id, nullptr, nullptr, 1, FALSE, FALSE, &o));
      out << m.advanceWidth << " " << m.leftSideBearing << " " << m.rightSideBearing << " " << o.n << " " << o.h << "\n";
    }
    return 0;
  }
  if (!wcscmp(a[4], L"room") || !wcscmp(a[4], L"least")) {  // the analyzer, with plenty of room for glyphs, or the least room that works
    bool least = a[4][0] == L'l';
    ComPtr<IDWriteFontFile> file; ComPtr<IDWriteFontFace> face; ComPtr<IDWriteFactory> g; ComPtr<IDWriteTextAnalyzer> an; wchar_t full[MAX_PATH]; GetFullPathNameW(a[1], MAX_PATH, full, nullptr);
    CK(DWriteCreateFactory(DWRITE_FACTORY_TYPE_ISOLATED, __uuidof(IDWriteFactory), (IUnknown**)g.GetAddressOf())); CK(g->CreateTextAnalyzer(&an));
    CK(g->CreateFontFileReference(full, nullptr, &file)); IDWriteFontFile* fs[] = {file.Get()}; CK(g->CreateFontFace(DWRITE_FONT_FACE_TYPE_CFF, 1, fs, 0, DWRITE_FONT_SIMULATIONS_NONE, &face));
    while (std::getline(in, line)) {
      std::wstring w = wide(line); std::string s; char b[160]; Text t(w); UINT32 n = (UINT32)w.size();
      if (n) CK(an->AnalyzeScript(&t, 0, n, &t));
      double x = 0;
      for (auto& r : t.runs) {
        std::vector<UINT16> cl(r.n), id; std::vector<DWRITE_SHAPING_TEXT_PROPERTIES> tp(r.n); std::vector<DWRITE_SHAPING_GLYPH_PROPERTIES> gp; UINT32 got = 0;
        auto go = [&](UINT32 cap) { id.assign(cap, 0); gp.assign(cap, {}); return an->GetGlyphs(w.data() + r.at, r.n, face.Get(), FALSE, FALSE, &r.a, L"en-us", nullptr, nullptr, nullptr, 0, cap, cl.data(), tp.data(), id.data(), gp.data(), &got); };
        if (least) {
          UINT32 lo = 0, hi = std::min(65000u, r.n * 60 + 3000);
          HRESULT h = go(hi); if (FAILED(h)) { snprintf(b, sizeof b, " E%08lx", h); s += b; continue; }
          UINT32 out_ = got; while (hi - lo > 1) { UINT32 m = (lo + hi) / 2; if (SUCCEEDED(go(m))) hi = m; else lo = m; }
          snprintf(b, sizeof b, " %u,%u,%u", r.n, out_, hi); s += b; continue;
        }
        HRESULT h = go(std::min(65000u, r.n * 60 + 3000));
        if (FAILED(h)) { snprintf(b, sizeof b, " E%08lx", h); s += b; continue; }
        std::vector<FLOAT> adv(got); std::vector<DWRITE_GLYPH_OFFSET> off(got);
        CK(an->GetGlyphPlacements(w.data() + r.at, cl.data(), tp.data(), r.n, id.data(), gp.data(), got, face.Get(), 100, FALSE, FALSE, &r.a, L"en-us", nullptr, nullptr, 0, adv.data(), off.data()));
        snprintf(b, sizeof b, " R1,%u,%.2f,0", r.at, x); s += b;
        for (UINT32 i = 0; i < got; i++) { snprintf(b, sizeof b, " %u:%.2f:%.2f:%.2f", id[i], adv[i], off[i].advanceOffset, off[i].ascenderOffset); s += b; x += adv[i]; }
        s += " C";
      }
      out << s << "\n" << std::flush;
    }
    return 0;
  }
  while (std::getline(in, line)) {
    std::wstring w = wide(line); auto t = std::chrono::steady_clock::now(); std::string s;
    if (dw) {
      sink.out.clear(); ComPtr<IDWriteTextLayout> l;
      HRESULT h = f->CreateTextLayout(w.data(), (UINT32)w.size(), fmt.Get(), 1e7f, 1e6f, &l);
      if (SUCCEEDED(h)) h = l->Draw(nullptr, &sink, 0, 0);
      s = SUCCEEDED(h) ? sink.out : " E" + std::to_string((unsigned)h);
    } else {
      SCRIPT_CONTROL sc{}; SCRIPT_STATE ss{}; std::vector<SCRIPT_ITEM> it(w.size() + 2); int ni = 0; char b[160];
      std::vector<OPENTYPE_TAG> tags(w.size() + 2);
      HRESULT h = w.empty() ? S_OK : ScriptItemizeOpenType(w.data(), (int)w.size(), (int)w.size() + 1, &sc, &ss, it.data(), tags.data(), &ni);
      if (FAILED(h)) s = " E" + std::to_string((unsigned)h);
      for (int i = 0; i < ni; i++) {
        int from = it[i].iCharPos, len = it[i + 1].iCharPos - from, cap = std::min(65000, len * 4 + 4000), got = 0; SCRIPT_CACHE c = nullptr;
        std::vector<WORD> g(cap), cl(len); std::vector<SCRIPT_GLYPHPROP> gp(cap); std::vector<SCRIPT_CHARPROP> cp(len);
        h = ScriptShapeOpenType(dc, &c, &it[i].a, tags[i], 0, nullptr, nullptr, 0, w.data() + from, len, cap, cl.data(), cp.data(), g.data(), gp.data(), &got);
        snprintf(b, sizeof b, " I%d,%08lx", from, h); s += b;
        if (SUCCEEDED(h)) {
          std::vector<int> adv(got); std::vector<GOFFSET> off(got);
          h = ScriptPlaceOpenType(dc, &c, &it[i].a, tags[i], 0, nullptr, nullptr, 0, w.data() + from, cl.data(), cp.data(), len, g.data(), gp.data(), got, adv.data(), off.data(), nullptr);
          for (int k = 0; k < got; k++) { snprintf(b, sizeof b, " %u:%d:%ld:%ld", g[k], adv[k], off[k].du, off[k].dv); s += b; }
          s += " C"; for (WORD x : cl) { s += ","; s += std::to_string(x); }
        }
        ScriptFreeCache(&c);
      }
    }
    ms += std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t).count(); n++;
    out << s << "\n" << std::flush;
  }
  printf("%d lines, %.0f ms\n", n, ms);
}
