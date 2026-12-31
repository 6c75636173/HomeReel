#include "gfx.h"
#include <algorithm>
#include <cmath>
#define STB_IMAGE_IMPLEMENTATION
#define STBI_ONLY_JPEG
#define STBI_ONLY_PNG
#define STBI_NO_STDIO
#include "../vendor/stb_image.h"

GfxShared GS;
Images IMG;

Col mix(Col a, Col b, float t) { Col c; c.r = a.r + (b.r - a.r) * t; c.g = a.g + (b.g - a.g) * t; c.b = a.b + (b.b - a.b) * t; c.a = a.a + (b.a - a.a) * t; return c; }
Col parseCol(const string& s, Col o) { return s.size() == 7 && s[0] == '#' ? Col((unsigned)strtoul(s.c_str() + 1, nullptr, 16)) : o; }
static D2D1_RECT_F R(const Rect& r) { return D2D1::RectF(r.x, r.y, r.r(), r.b()); }
static D2D1_COLOR_F C(Col c) { return D2D1::ColorF(c.r, c.g, c.b, c.a); }

bool GfxShared::init() {
    return SUCCEEDED(D2D1CreateFactory(D2D1_FACTORY_TYPE_SINGLE_THREADED, &d2d)) &&
           SUCCEEDED(DWriteCreateFactory(DWRITE_FACTORY_TYPE_SHARED, __uuidof(IDWriteFactory), (IUnknown**)&dw));
}
// Icônes : tracés simples dans un carré de 24 (M, L, C, Z absolus ; « O cx cy r » : cercle).
static const std::map<string, const char*> ICONS = {
    {"play", "M7 4.5 L19 12 L7 19.5 Z"}, {"pause", "M7 5 L10.2 5 L10.2 19 L7 19 Z M13.8 5 L17 5 L17 19 L13.8 19 Z"},
    {"back", "M15 5 L8 12 L15 19"}, {"fwd", "M9 5 L16 12 L9 19"}, {"close", "M6 6 L18 18 M18 6 L6 18"}, {"check", "M5 12.5 L9.5 17 L19 7.5"},
    {"more", "O5 12 1.4 O12 12 1.4 O19 12 1.4"}, {"search", "O11 11 6.5 M20 20 L15.7 15.7"}, {"filter", "M4 7 L20 7 M7 12 L17 12 M10 17 L14 17"},
    {"next", "M6 5 L15 12 L6 19 Z M18.5 5 L18.5 19"}, {"rew", "M12 6 L4.5 12 L12 18 Z M19.5 6 L12 12 L19.5 18 Z"}, {"ff", "M12 6 L19.5 12 L12 18 Z M4.5 6 L12 12 L4.5 18 Z"},
    {"vol", "M4 9.5 L4 14.5 L7.5 14.5 L12 19 L12 5 L7.5 9.5 Z M15.5 9 C17.3 10.6 17.3 13.4 15.5 15 M18 6.5 C21.2 9.4 21.2 14.6 18 17.5"},
    {"mute", "M4 9.5 L4 14.5 L7.5 14.5 L12 19 L12 5 L7.5 9.5 Z M16 9.5 L21 14.5 M21 9.5 L16 14.5"},
    {"gear", "M4 7 L13.2 7 M18.8 7 L20 7 M4 17 L5.2 17 M10.8 17 L20 17 O16 7 2.8 O8 17 2.8"}, {"full", "M4 9 L4 4 L9 4 M15 4 L20 4 L20 9 M20 15 L20 20 L15 20 M9 20 L4 20 L4 15"},
    {"subs", "M4 6 L20 6 L20 18 L4 18 Z M7 14.5 L11 14.5 M13.5 14.5 L17 14.5 M7 11 L9 11 M11.5 11 L17 11"}, {"audio", "M9 18 L9 6 L19 4 L19 16 O6.5 18 2.5 O16.5 16 2.5"},
    {"folder", "M3.5 5 L10 5 L12 7.5 L20.5 7.5 L20.5 18.5 L3.5 18.5 Z"}, {"plus", "M12 5 L12 19 M5 12 L19 12"}, {"lock", "M6 11 L18 11 L18 20 L6 20 Z M9 11 L9 8 C9 4 15 4 15 8 L15 11"},
    {"star", "M12 4 L14.5 9.2 L20.2 10 L16.1 14 L17.1 19.7 L12 17 L6.9 19.7 L7.9 14 L3.8 10 L9.5 9.2 Z"}, {"user", "O12 8.5 4 M4.5 20 C5.5 13.5 18.5 13.5 19.5 20"}, {"refresh", "M19 12 C19 7 14.5 4.500 10.500 5.200 C4 6.500 3.500 15 9 18 C13 20 17.500 18 18.700 14.500 M19.500 7.500 L19 12 L14.700 11"},
};
ID2D1PathGeometry* GfxShared::icon(const string& name) {
    auto it = icons.find(name);
    if (it != icons.end()) return it->second;
    ID2D1PathGeometry* g = nullptr; ID2D1GeometrySink* s = nullptr;
    auto d = ICONS.find(name);
    if (d != ICONS.end() && SUCCEEDED(d2d->CreatePathGeometry(&g)) && SUCCEEDED(g->Open(&s))) {
        const char* p = d->second; bool open = false;
        auto num = [&] { while (*p == ' ' || *p == ',') p++; char* e; float v = strtof(p, &e); p = e; return v; };
        auto pt = [&] { float x = num(), y = num(); return D2D1::Point2F(x, y); };
        auto end = [&](bool close) { if (open) s->EndFigure(close ? D2D1_FIGURE_END_CLOSED : D2D1_FIGURE_END_OPEN); open = false; };
        while (*p) {
            char c = *p++;
            if (c == 'M') { end(false); s->BeginFigure(pt(), D2D1_FIGURE_BEGIN_FILLED); open = true; }
            else if (c == 'L') s->AddLine(pt());
            else if (c == 'C') { D2D1_BEZIER_SEGMENT b; b.point1 = pt(); b.point2 = pt(); b.point3 = pt(); s->AddBezier(b); }
            else if (c == 'Z') end(true);
            else if (c == 'O') { end(false); float x = num(), y = num(), r = num(); float k = r * .5523f; s->BeginFigure({x - r, y}, D2D1_FIGURE_BEGIN_FILLED); s->AddBezier({{x - r, y - k}, {x - k, y - r}, {x, y - r}}); s->AddBezier({{x + k, y - r}, {x + r, y - k}, {x + r, y}}); s->AddBezier({{x + r, y + k}, {x + k, y + r}, {x, y + r}}); s->AddBezier({{x - k, y + r}, {x - r, y + k}, {x - r, y}}); s->EndFigure(D2D1_FIGURE_END_CLOSED); }
        }
        end(false); s->Close(); s->Release();
    }
    return icons[name] = g;
}

void Gfx::attach(ID2D1RenderTarget* t) { detach(); rt = t; if (rt) { rt->CreateSolidColorBrush(D2D1::ColorF(0), &brush); rt->SetTextAntialiasMode(D2D1_TEXT_ANTIALIAS_MODE_GRAYSCALE); } }
void Gfx::detach() { drop(brush); rt = nullptr; for (auto& [k, c] : cache) c.l->Release(); cache.clear(); }
void Gfx::fill(const Rect& r, Col c, float rad) { if (c.a <= 0 || r.w <= 0 || r.h <= 0) return; brush->SetColor(C(c)); if (rad > 0) rt->FillRoundedRectangle(D2D1::RoundedRect(R(r), std::min(rad, r.h / 2), std::min(rad, r.h / 2)), brush); else rt->FillRectangle(R(r), brush); }
void Gfx::stroke(const Rect& r, Col c, float rad, float w) { brush->SetColor(C(c)); Rect k = r.in(w / 2); if (rad > 0) rt->DrawRoundedRectangle(D2D1::RoundedRect(R(k), std::min(rad, r.h / 2), std::min(rad, r.h / 2)), brush, w); else rt->DrawRectangle(R(k), brush, w); }
void Gfx::circle(float x, float y, float r, Col c) { brush->SetColor(C(c)); rt->FillEllipse(D2D1::Ellipse({x, y}, r, r), brush); }
void Gfx::ring(float x, float y, float r, Col c, float w, float from, float sweep) {
    ID2D1PathGeometry* g = nullptr; ID2D1GeometrySink* s = nullptr;
    if (FAILED(GS.d2d->CreatePathGeometry(&g))) return;
    if (SUCCEEDED(g->Open(&s))) {
        auto at = [&](float d) { float a = d * 3.14159265f / 180; return D2D1::Point2F(x + r * cosf(a), y + r * sinf(a)); };
        s->BeginFigure(at(from), D2D1_FIGURE_BEGIN_HOLLOW);
        int n = std::max(3, (int)(sweep / 8)); for (int i = 1; i <= n; i++) s->AddLine(at(from + sweep * i / n));
        s->EndFigure(D2D1_FIGURE_END_OPEN); s->Close(); s->Release();
        brush->SetColor(C(c)); rt->DrawGeometry(g, brush, w);
    }
    g->Release();
}
void Gfx::grad(const Rect& r, Col a, Col b, bool v, float rad) {
    static const bool wine = GetProcAddress(GetModuleHandleW(L"ntdll.dll"), "wine_get_version") != nullptr;   // Wine (tests) attend des couleurs déjà multipliées
    if (wine) for (Col* c : {&a, &b}) { c->r *= c->a; c->g *= c->a; c->b *= c->a; }
    D2D1_GRADIENT_STOP st[2] = {{0, C(a)}, {1, C(b)}};
    ID2D1GradientStopCollection* c = nullptr; ID2D1LinearGradientBrush* g = nullptr;
    if (SUCCEEDED(rt->CreateGradientStopCollection(st, 2, &c))) {
        if (SUCCEEDED(rt->CreateLinearGradientBrush(D2D1::LinearGradientBrushProperties({r.x, r.y}, v ? D2D1::Point2F(r.x, r.b()) : D2D1::Point2F(r.r(), r.y)), c, &g))) {
            if (rad > 0) rt->FillRoundedRectangle(D2D1::RoundedRect(R(r), rad, rad), g); else rt->FillRectangle(R(r), g);
            g->Release();
        }
        c->Release();
    }
}
void Gfx::image(ID2D1Bitmap* b, const Rect& r, float rad, float op, float fy) {
    if (!b || op <= 0) return;
    auto s = b->GetSize(); float k = std::max(r.w / s.width, r.h / s.height), sw = r.w / k, sh = r.h / k, sx = (s.width - sw) / 2, sy = (s.height - sh) * fy;
    if (rad <= 0) { rt->DrawBitmap(b, R(r), op, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR, D2D1::RectF(sx, sy, sx + sw, sy + sh)); return; }
    ID2D1BitmapBrush* br = nullptr;
    if (FAILED(rt->CreateBitmapBrush(b, D2D1::BitmapBrushProperties(D2D1_EXTEND_MODE_CLAMP, D2D1_EXTEND_MODE_CLAMP, D2D1_BITMAP_INTERPOLATION_MODE_LINEAR), D2D1::BrushProperties(op), &br))) return;
    br->SetTransform(D2D1::Matrix3x2F::Translation(-sx, -sy) * D2D1::Matrix3x2F::Scale(k, k) * D2D1::Matrix3x2F::Translation(r.x, r.y));
    rt->FillRoundedRectangle(D2D1::RoundedRect(R(r), rad, rad), br);
    br->Release();
}
void Gfx::icon(const string& name, const Rect& r, Col c, float w) {
    auto g = GS.icon(name);
    if (!g) return;
    D2D1_MATRIX_3X2_F old; rt->GetTransform(&old);
    float k = r.w / 24;
    rt->SetTransform(D2D1::Matrix3x2F::Scale(k, k) * D2D1::Matrix3x2F::Translation(r.x, r.y) * *D2D1::Matrix3x2F::ReinterpretBaseType(&old));
    brush->SetColor(C(c));
    static const std::set<string> solid = {"play", "pause", "more", "star", "rew", "ff"};
    if (solid.count(name)) rt->FillGeometry(g, brush); else rt->DrawGeometry(g, brush, w / k);
    rt->SetTransform(old);
}
IDWriteTextLayout* Gfx::layout(const string& s, const Font& f, float w, float h) {
    char k[96]; snprintf(k, 96, "%.1f|%d|%d|%d|%d|%.0f|%.0f|", f.size, f.weight, f.title, f.lines, f.align, w, h);
    string key = k + s;
    tick++;
    if (auto it = cache.find(key); it != cache.end()) { it->second.used = tick; return it->second.l; }
    if (cache.size() > 500) for (auto it = cache.begin(); it != cache.end();) if (tick - it->second.used > 400) { it->second.l->Release(); it = cache.erase(it); } else ++it;
    IDWriteTextFormat* t = nullptr; IDWriteTextLayout* l = nullptr; wstring x = wide(s);
    if (FAILED(GS.dw->CreateTextFormat(f.title ? GS.titleFont.c_str() : L"Segoe UI", nullptr, (DWRITE_FONT_WEIGHT)f.weight, DWRITE_FONT_STYLE_NORMAL, DWRITE_FONT_STRETCH_NORMAL, f.size, L"fr-fr", &t))) return nullptr;
    if (f.lines == 1) t->SetWordWrapping(DWRITE_WORD_WRAPPING_NO_WRAP);
    t->SetTextAlignment(f.align == 1 ? DWRITE_TEXT_ALIGNMENT_CENTER : f.align == 2 ? DWRITE_TEXT_ALIGNMENT_TRAILING : DWRITE_TEXT_ALIGNMENT_LEADING);
    float lh = f.lineH > 0 ? f.lineH : f.size * (f.title ? 1.16f : 1.42f);
    t->SetLineSpacing(DWRITE_LINE_SPACING_METHOD_UNIFORM, lh, lh * .77f);
    IDWriteInlineObject* dots = nullptr; DWRITE_TRIMMING tr{DWRITE_TRIMMING_GRANULARITY_CHARACTER, 0, 0};
    if (SUCCEEDED(GS.dw->CreateEllipsisTrimmingSign(t, &dots))) { t->SetTrimming(&tr, dots); dots->Release(); }
    GS.dw->CreateTextLayout(x.c_str(), (UINT32)x.size(), t, std::max(0.f, w), f.lines > 0 && f.lines < 100 ? std::min(h, lh * f.lines + 1) : h, &l);
    t->Release();
    if (l) cache[key] = {l, tick};
    return l;
}
float Gfx::text(const string& s, const Rect& r, const Font& f, Col c) {
    if (s.empty() || r.w <= 0) return 0;
    auto l = layout(s, f, r.w, 100000);
    if (!l) return 0;
    brush->SetColor(C(c));
    rt->DrawTextLayout({r.x, r.y}, l, brush, D2D1_DRAW_TEXT_OPTIONS_CLIP);
    DWRITE_TEXT_METRICS m; l->GetMetrics(&m);
    float lh = f.lineH > 0 ? f.lineH : f.size * (f.title ? 1.16f : 1.42f);
    return f.lines > 0 && f.lines < 100 ? std::min(m.height, lh * f.lines) : m.height;
}
Gfx::Size Gfx::measure(const string& s, const Font& f, float maxW) {
    Font g = f; g.align = 0;
    auto l = layout(s, g, maxW, 100000);
    if (!l) return {0, 0, 0};
    DWRITE_TEXT_METRICS m; l->GetMetrics(&m);
    float lh = f.lineH > 0 ? f.lineH : f.size * (f.title ? 1.16f : 1.42f);
    return {m.widthIncludingTrailingWhitespace, f.lines > 0 && f.lines < 100 ? std::min(m.height, lh * f.lines) : m.height, (int)m.lineCount};
}
void Gfx::clip(const Rect& r) { rt->PushAxisAlignedClip(R(r), D2D1_ANTIALIAS_MODE_ALIASED); }
void Gfx::unclip() { rt->PopAxisAlignedClip(); }

// ---------- images ----------
string Images::keyOf(const string& p, float w, float s) { int px = (int)std::ceil(w * s / 40) * 40; return std::to_string(px) + "|" + p; }   // paliers : la même image sert à plusieurs tailles proches
void Images::start(std::function<void()> r) { onReady = r; for (int i = 0; i < 2; i++) pool.emplace_back([this] { SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL); work(); }); }
void Images::stop() { { std::lock_guard<std::mutex> g(m); end = true; } cv.notify_all(); for (auto& t : pool) t.join(); pool.clear(); clear(); }
void Images::setTarget(ID2D1RenderTarget* t) { clear(); rt = t; }
void Images::clear() { std::lock_guard<std::mutex> g(m); for (auto& [k, i] : all) drop(i->bmp); all.clear(); todo.clear(); bytes = 0; }
void Images::trim() {                  // les images les moins récemment montrées partent d'abord
    std::lock_guard<std::mutex> g(m);
    if (bytes <= limit) return;
    vector<std::pair<unsigned long long, string>> v;
    for (auto& [k, i] : all) if (i->state == 2 && i->used + 4 < clock) v.push_back({i->used, k});
    std::sort(v.begin(), v.end());
    for (auto& [u, k] : v) { if (bytes <= limit * 3 / 4) break; auto& i = all[k]; bytes -= (size_t)i->w * i->h * 4; drop(i->bmp); all.erase(k); }
}
bool Images::failed(const string& p, float w, float s) { std::lock_guard<std::mutex> g(m); auto it = all.find(keyOf(p, w, s)); return it != all.end() && it->second->state == 3; }
ID2D1Bitmap* Images::get(const string& p, float w, float s) {
    if (p.empty() || !rt) return nullptr;
    string k = keyOf(p, w, s); std::shared_ptr<Img> i;
    {
        std::lock_guard<std::mutex> g(m);
        auto it = all.find(k);
        if (it == all.end()) { i = all[k] = std::make_shared<Img>(); todo.push_back(k); cv.notify_one(); } else i = it->second;
        i->used = ++clock;
        if (i->state == 1) {
            D2D1_BITMAP_PROPERTIES bp = D2D1::BitmapProperties(D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_IGNORE));
            i->state = SUCCEEDED(rt->CreateBitmap(D2D1::SizeU(i->w, i->h), i->px.data(), i->w * 4, bp, &i->bmp)) ? 2 : 3;
            vector<unsigned char>().swap(i->px);
            if (i->state == 2) bytes += (size_t)i->w * i->h * 4;
        }
    }
    return i->bmp;
}
static void shrink(const unsigned char* s, int sw, int sh, vector<unsigned char>& d, int dw, int dh) {   // moyenne des pixels couverts, RVB → BVRA
    d.resize((size_t)dw * dh * 4);
    float kx = (float)sw / dw, ky = (float)sh / dh;
    for (int y = 0; y < dh; y++) {
        int y0 = (int)(y * ky), y1 = std::max(y0 + 1, std::min(sh, (int)std::ceil((y + 1) * ky)));
        for (int x = 0; x < dw; x++) {
            int x0 = (int)(x * kx), x1 = std::max(x0 + 1, std::min(sw, (int)std::ceil((x + 1) * kx))); unsigned r = 0, g = 0, b = 0, n = 0;
            for (int j = y0; j < y1; j++) for (int i = x0; i < x1; i++) { auto p = s + ((size_t)j * sw + i) * 3; r += p[0]; g += p[1]; b += p[2]; n++; }
            auto o = &d[((size_t)y * dw + x) * 4]; o[0] = b / n; o[1] = g / n; o[2] = r / n; o[3] = 255;
        }
    }
}
void Images::work() {
    for (;;) {
        string k; std::shared_ptr<Img> i;
        {
            std::unique_lock<std::mutex> g(m);
            cv.wait(g, [&] { return end || !todo.empty(); });
            if (end) return;
            k = todo.back(); todo.pop_back();   // la dernière demandée est celle qu'on regarde
            auto it = all.find(k);
            if (it == all.end()) continue;
            i = it->second;
        }
        size_t bar = k.find('|'); int want = std::stoi(k.substr(0, bar)), w = 0, h = 0, n;
        string data = readFile(BASE + "\\" + k.substr(bar + 1));
        auto px = data.empty() ? nullptr : stbi_load_from_memory((const stbi_uc*)data.data(), (int)data.size(), &w, &h, &n, 3);
        vector<unsigned char> out; int dw = 0, dh = 0;
        if (px) { dw = std::min(w, want); dh = std::max(1, (int)std::lround((double)h * dw / w)); shrink(px, w, h, out, dw, dh); stbi_image_free(px); }
        { std::lock_guard<std::mutex> g(m); i->px = std::move(out); i->w = dw; i->h = dh; i->state = px ? 1 : 3; }
        if (onReady) onReady();
    }
}
