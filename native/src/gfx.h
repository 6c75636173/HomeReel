// Dessin : Direct2D et DirectWrite, sans aucun moteur web.
#pragma once
#include "base.h"
#include <d2d1.h>
#include <dwrite.h>

struct Rect {
    float x = 0, y = 0, w = 0, h = 0;
    float r() const { return x + w; } float b() const { return y + h; }
    bool has(float px, float py) const { return px >= x && py >= y && px < x + w && py < y + h; }
    Rect in(float d) const { return {x + d, y + d, w - 2 * d, h - 2 * d}; }
    Rect move(float dx, float dy) const { return {x + dx, y + dy, w, h}; }
    bool hits(const Rect& o) const { return x < o.r() && o.x < r() && y < o.b() && o.y < b(); }
};
struct Col { float r = 0, g = 0, b = 0, a = 1; Col() {} Col(unsigned rgb, float al = 1) : r((rgb >> 16 & 255) / 255.f), g((rgb >> 8 & 255) / 255.f), b((rgb & 255) / 255.f), a(al) {} Col op(float k) const { Col c = *this; c.a *= k; return c; } };
Col mix(Col a, Col b, float t);
Col parseCol(const string& hex, Col other);

struct Font { float size = 15; int weight = 400; bool title = false; int lines = 1; int align = 0; float lineH = 0; };   // align : 0 gauche, 1 centre, 2 droite

template <class T> void drop(T*& p) { if (p) { p->Release(); p = nullptr; } }

struct GfxShared {                     // objets indépendants de la carte graphique
    ID2D1Factory* d2d = nullptr; IDWriteFactory* dw = nullptr;
    wstring titleFont = L"Segoe UI";
    std::unordered_map<string, ID2D1PathGeometry*> icons;
    bool init();
    ID2D1PathGeometry* icon(const string& name);
};
extern GfxShared GS;

struct Gfx {
    ID2D1RenderTarget* rt = nullptr;
    ID2D1SolidColorBrush* brush = nullptr;
    void attach(ID2D1RenderTarget* t);
    void detach();
    void fill(const Rect& r, Col c, float rad = 0);
    void stroke(const Rect& r, Col c, float rad = 0, float w = 1);
    void circle(float x, float y, float r, Col c);
    void ring(float x, float y, float r, Col c, float w, float from, float sweep);   // arc, en degrés
    void grad(const Rect& r, Col a, Col b, bool vertical = true, float rad = 0);
    void image(ID2D1Bitmap* b, const Rect& r, float rad = 0, float op = 1, float focusY = .5f);   // remplit r, sans déformer
    void icon(const string& name, const Rect& r, Col c, float w = 2);
    float text(const string& s, const Rect& r, const Font& f, Col c);   // renvoie la hauteur occupée
    struct Size { float w, h; int lines; };
    Size measure(const string& s, const Font& f, float maxW = 10000);
    void clip(const Rect& r); void unclip();
private:
    IDWriteTextLayout* layout(const string& s, const Font& f, float w, float h);
    struct Cached { IDWriteTextLayout* l; unsigned used; };
    std::unordered_map<string, Cached> cache; unsigned tick = 0;
};

// Images : décodées en arrière-plan à la taille affichée, avec un plafond de mémoire.
struct Images {
    void start(std::function<void()> ready);
    void stop();
    void setTarget(ID2D1RenderTarget* rt);     // la carte graphique a changé : tout est à refaire
    ID2D1Bitmap* get(const string& path, float w, float scale);   // nullptr tant que l'image n'est pas prête
    bool failed(const string& path, float w, float scale);
    void clear();
    void trim();
    size_t bytes = 0, limit = 72u << 20;
private:
    struct Img { ID2D1Bitmap* bmp = nullptr; vector<unsigned char> px; int w = 0, h = 0; int state = 0; unsigned long long used = 0; };   // 0 demandée, 1 décodée, 2 prête, 3 illisible
    std::unordered_map<string, std::shared_ptr<Img>> all;
    std::mutex m; std::condition_variable cv; vector<string> todo; vector<std::thread> pool; bool end = false;
    ID2D1RenderTarget* rt = nullptr; unsigned long long clock = 0; std::function<void()> onReady;
    void work();
    static string keyOf(const string& p, float w, float scale);
};
extern Images IMG;
