#include "ui.h"
#include <cmath>
#include <psapi.h>

App APP;
const vector<Theme> THEMES = {
    {"cinema", "Nuit de cinéma", 0x0d0d10, 0x15151a, 0x1e1e25, 0x2b2b33, 0xe8e6e1, 0x9a98a1, 0xe5484d, 0xffffff, 6, L"Segoe UI", false},
    {"salle", "Salle de projection", 0x1a1016, 0x25171f, 0x31202a, 0x4a3340, 0xf1e6d2, 0xb9a591, 0xd9a441, 0x2b1a08, 12, L"Georgia", false},
    {"verre", "Bleu nuit", 0x14161a, 0x1b1f27, 0x262b35, 0x363d4a, 0xeceff4, 0x98a2b3, 0x7aa2ff, 0x0b1020, 16, L"Segoe UI", false},
    {"jour", "Grand jour", 0xeef1f0, 0xffffff, 0xffffff, 0xcdd6d3, 0x16211f, 0x57655f, 0x0f7a6c, 0xffffff, 8, L"Segoe UI", true},
};
static const float HEAD = 64;
static float clampf(float v, float a, float b) { return std::max(a, std::min(b, v)); }

// ---------- surface ----------
float Stage::anim(const string& id, float to, float speed) {
    auto it = anims.find(id);
    if (it == anims.end()) { if (to == 0) return 0; it = anims.emplace(id, 0.f).first; }
    float& v = it->second;
    v += (to - v) * (1 - std::exp(-speed * dt));
    if (std::fabs(to - v) < .006f) { v = to; if (to == 0) { anims.erase(it); return 0; } } else moving = true;
    return v;
}
void Stage::zone(const string& id, const Rect& r, std::function<void()> c, std::function<void()> rt, bool f) { zones.push_back({id, r, std::move(c), std::move(rt), nullptr, f}); }
const Zone* Stage::at(float x, float y) const { for (auto i = zones.rbegin(); i != zones.rend(); ++i) if (i->r.has(x, y)) return &*i; return nullptr; }
const Zone* Stage::byId(const string& id) const { if (!id.empty()) for (auto i = zones.rbegin(); i != zones.rend(); ++i) if (i->id == id) return &*i; return nullptr; }
bool Stage::moveFocus(int dx, int dy) {
    const Zone* c = byId(focus); if (!keys || !c) c = byId(hover);
    bool first = !c || !c->focus;
    keys = true;
    if (first) { for (auto& z : zones) if (z.focus && z.click && z.r.y >= 0 && (z.id == "hero-play" || starts(z.id, "g:") || starts(z.id, "r:") || z.id == "play" || starts(z.id, "who"))) { focus = z.id; return true; } for (auto& z : zones) if (z.focus && z.click) { focus = z.id; return true; } return false; }
    const Rect a = c->r; float best = 1e9; const Zone* b = nullptr;
    for (auto& z : zones) {
        if (!z.focus || !z.click || z.id == c->id) continue;
        const Rect& r = z.r;
        float along = dx < 0 ? a.x - r.r() : dx > 0 ? r.x - a.r() : dy < 0 ? a.y - r.b() : r.y - a.b();
        if (along < -10) continue;
        bool over = dx ? r.y < a.b() && r.b() > a.y : r.x < a.r() && r.r() > a.x;
        if (dx && !over) continue;     // gauche / droite : on reste sur la même rangée
        float off = dx ? std::fabs(r.y + r.h / 2 - a.y - a.h / 2) : std::fabs(r.x + r.w / 2 - a.x - a.w / 2);
        float sc = std::max(0.f, along) + (over ? .15f : 2.f) * off;
        if (sc < best) { best = sc; b = &z; }
    }
    if (!b) return false;
    focus = b->id;
    return true;
}

// ---------- éléments ----------
float App::button(Stage& st, const string& id, const string& label, const string& ic, float x, float y, int kind, std::function<void()> f, float h) {   // kind : 0 normal, 1 principal, 2 discret
    Font ft{14.5f, kind == 1 ? 700 : 500};
    float tw = label.empty() ? 0 : st.g.measure(label, ft).w, w = (label.empty() ? h : tw + 32 + (ic.empty() ? 0 : 25)); Rect r{x, y, w, h};
    float a = st.anim("b:" + id, st.hot(id) ? 1.f : 0.f);
    Col bg = kind == 1 ? mix(T().accent, Col(0xffffff), a * .12f) : kind == 2 ? T().raised.op(a) : mix(T().raised, T().line, a * .6f);
    st.g.fill(r, bg, T().rad);
    if (kind != 1) st.g.stroke(r, mix(T().line, T().accent, a), T().rad);
    Col c = kind == 1 ? T().accentInk : T().ink; float tx = x + 16;
    if (!ic.empty()) { st.g.icon(ic, {label.empty() ? x + (w - 19) / 2 : x + 13, y + (h - 19) / 2, 19, 19}, c); tx += 25 - 3; }
    if (!label.empty()) st.g.text(label, {tx, y + (h - 20.6f) / 2, tw + 4, 21}, ft, c);
    st.zone(id, r, std::move(f));
    return w;
}
float App::chip(const string& id, const string& label, float x, float y, bool on, std::function<void()> f) {
    Font ft{13.5f}; float w = s.g.measure(label, ft).w + 26; Rect r{x, y, w, 30};
    float a = s.anim("b:" + id, s.hot(id) || on ? 1.f : 0.f);
    s.g.fill(r, on ? T().accent.op(.16f) : T().raised, 15); s.g.stroke(r, mix(T().line, T().accent, a), 15);
    s.g.text(label, {x + 13, y + 5.5f, w, 20}, ft, mix(T().ink, T().accent, on ? 1.f : 0.f));
    if (f) s.zone(id, r, std::move(f));
    return w;
}
void App::round(Stage& st, const string& id, const string& ic, float x, float y, float d, std::function<void()> f, Col c, bool bg) {
    float a = st.anim("b:" + id, st.hot(id) ? 1.f : 0.f);
    if (bg) st.g.circle(x + d / 2, y + d / 2, d / 2, Col(0x000000, .45f + .3f * a)); else if (a > 0) st.g.circle(x + d / 2, y + d / 2, d / 2, c.op(.14f * a));
    float k = d * .5f; st.g.icon(ic, {x + (d - k) / 2, y + (d - k) / 2, k, k}, c);
    st.zone(id, {x, y, d, d}, std::move(f));
}
static void bar(Gfx& g, const Rect& r, int pct, Col c) { if (pct <= 0) return; g.fill(r, Col(0x000000, .55f)); g.fill({r.x, r.y, r.w * pct / 100, r.h}, c); }

vector<MenuItem> App::cardActions(const TitleP& t) {
    vector<MenuItem> v; const Resume* c = nullptr;
    for (auto& r : m.cont) if (r.t->key == t->key) c = &r;
    if (c) { auto r = *c; v.push_back({r.next ? "Épisode suivant" : "Reprendre à " + fmtTime(r.pos), [=, this] { start(r.t, r.ep, r.id); }}); }
    else v.push_back({"Lire", [=, this] { int e = 0; if (t->tv) while (e + 1 < (int)t->eps.size() && t->eps[e].seen) e++; start(t, t->tv ? e : -1, t->tv ? t->eps[e].v[0].id : t->v[0].id); }});
    v.push_back({"Voir la fiche", [=, this] { open(t); }});
    v.push_back({t->seen ? "Marquer non vu" : "Marquer vu", [=, this] { vector<long long> ids; for (auto& x : t->v) ids.push_back(x.id); for (auto& e : t->eps) for (auto& x : e.v) ids.push_back(x.id); m.setSeen(ids, !t->seen); reload(); }});
    if (c) v.push_back({"Retirer de « Reprendre »", [=, this] { m.drop(t->key); reload(); toast("« " + t->title + " » reviendra ici à la prochaine lecture."); }});
    return v;
}
void App::titleMenu(const TitleP& t, float x, float y) { popup(x, y, cardActions(t)); }
void App::card(const string& id, const TitleP& t, const Rect& r0) {
    float a = s.anim("c:" + id, s.hot(id) ? 1.f : 0.f); Rect r = r0.move(0, -4 * a);
    if (r.b() > -60 && r.y < s.H + 60) {
        auto b = IMG.get(t->poster, r.w, s.scale);
        if (a > 0) s.g.fill(r.in(-3 * a), Col(0x000000, .28f * a), T().rad + 3);
        if (b) { float in = s.anim("i:" + id, 1, 9); s.g.fill(r, T().panel, T().rad); s.g.image(b, r, T().rad, in); }
        else { s.g.grad(r, T().raised, T().light ? Col(0xc7d3cf) : T().panel, true, T().rad); s.g.text(t->title, {r.x + 12, r.y + r.h * .34f, r.w - 24, r.h}, {16, 700, true, 4, 1}, T().ink); }
        if (b && a > 0) {
            s.g.grad({r.x, r.y + r.h * .5f, r.w, r.h * .5f}, Col(0x000000, 0), Col(0x000000, .88f * a), true, T().rad);
            Font f{13.5f, 700, true, 3}; float th = s.g.measure(t->title, f, r.w - 20).h; s.g.text(t->title, {r.x + 10, r.b() - th - (t->year ? 30 : 12), r.w - 20, 80}, f, Col(0xffffff, a));
            if (t->year) s.g.text(std::to_string(t->year), {r.x + 10, r.b() - 27, r.w - 20, 20}, {12}, Col(0xffffff, .8f * a));
        }
        if (t->seen) { s.g.circle(r.r() - 17, r.y + 17, 11, T().accent); s.g.icon("check", {r.r() - 24, r.y + 10, 14, 14}, T().accentInk, 2.2f); }
        else if (t->tv && t->left < (int)t->eps.size()) { string n = std::to_string(t->left); float w = std::max(23.f, s.g.measure(n, {12, 700}).w + 13); s.g.fill({r.r() - w - 6, r.y + 6, w, 22}, Col(0x000000, .78f), 11); s.g.text(n, {r.r() - w - 6, r.y + 8.5f, w, 20}, {12, 700, false, 1, 1}, Col(0xffffff)); }
        if (a < .5f && std::find(t->langs.begin(), t->langs.end(), m.me.lang) != t->langs.end()) { string l = m.me.lang == "fre" ? "VF" : m.me.lang; for (auto& c : l) c = (char)toupper(c); float w = s.g.measure(l, {11, 700}).w + 12; s.g.fill({r.x + 6, r.b() - 28, w, 20}, Col(0x000000, .72f), 4); s.g.text(l, {r.x + 12, r.b() - 26, w, 18}, {11, 700}, Col(0xffffff)); }
        bar(s.g, {r.x + 1, r.b() - 5, r.w - 2, 4}, t->pct(), T().accent);
        if (a > 0) s.g.stroke(r, T().accent.op(a), T().rad, s.keys ? 3.f : 1.5f);
    }
    s.zone(id, r0, [=, this] { open(t); }, [=, this] { auto z = s.byId(id); titleMenu(t, s.keys && z ? z->r.x + 30 : s.mx, s.keys && z ? z->r.y + 60 : s.my); });
}
void App::wide(const string& id, const string& img, const string& name, const string& sub, int pct, const Rect& r0, std::function<void()> f, std::function<void()> right) {
    float a = s.anim("c:" + id, s.hot(id) ? 1.f : 0.f); Rect r = r0.move(0, -3 * a);
    if (r.b() > -40 && r.y < s.H + 40) {
        s.g.fill(r, T().panel, T().rad);
        if (auto b = IMG.get(img, r.w, s.scale)) s.g.image(b, r, T().rad, s.anim("i:" + id, 1, 9), .3f);
        s.g.grad({r.x, r.y + r.h * .35f, r.w, r.h * .65f}, Col(0x000000, 0), Col(0x000000, .88f), true, T().rad);
        s.g.text(name, {r.x + 13, r.b() - (sub.empty() ? 31 : 49), r.w - 26, 24}, {15, 700, true}, Col(0xffffff));
        s.g.text(sub, {r.x + 13, r.b() - 28, r.w - 26, 20}, {12.5f}, Col(0xffffff, .82f));
        bar(s.g, {r.x + 1, r.b() - 5, r.w - 2, 4}, pct, T().accent);
        if (a > 0) s.g.stroke(r, T().accent.op(a), T().rad, s.keys ? 3.f : 1.5f);
    }
    s.zone(id, r0, std::move(f), std::move(right));
}
void App::focusField(Field* f) { field = f; if (f) f->caret = f->text.size(); if (redraw) redraw(); }
void App::input(Field& f, const Rect& r, const string& ic, bool pill) {
    bool on = field == &f; float rad = pill ? r.h / 2 : T().rad, x = r.x + (ic.empty() ? 14 : 40); Font ft{15};
    s.g.fill(r, T().raised, rad); s.g.stroke(r, on ? T().accent : mix(T().line, T().accent, s.anim("b:" + f.id, s.hot(f.id) ? .6f : 0.f)), rad, on ? 1.8f : 1);
    if (!ic.empty()) s.g.icon(ic, {r.x + 14, r.y + (r.h - 17) / 2, 17, 17}, T().dim);
    string t = f.secret ? "" : f.get(); if (f.secret) for (size_t i = 0; i < f.text.size(); i++) t += "•";
    Rect tr{x, r.y + (r.h - 21) / 2, r.r() - x - (pill && !f.text.empty() ? 36 : 12), 22};
    if (t.empty()) s.g.text(f.hint, tr, ft, T().dim);
    string head = f.secret ? t.substr(0, f.caret * 3) : utf8(f.text.substr(0, f.caret)); float cx = head.empty() ? 0 : s.g.measure(head, ft).w, off = std::max(0.f, cx - tr.w + 4);
    s.g.clip({tr.x - 2, r.y, tr.w + 4, r.h});
    if (on && f.all && !t.empty()) s.g.fill({tr.x, tr.y, s.g.measure(t, ft).w, 21}, T().accent.op(.35f), 2);
    if (!t.empty()) s.g.text(t, {tr.x - off, tr.y, 6000, 22}, ft, T().ink);
    if (on) s.g.fill({tr.x + cx - off, tr.y + 1, 1.6f, 19}, T().accent);
    s.g.unclip();
    s.zone(f.id, r, [this, &f] { focusField(&f); });
    if (pill && !f.text.empty()) round(s, f.id + "x", "close", r.r() - 33, r.y + (r.h - 28) / 2, 28, [this, &f] { f.set(""); if (f.change) f.change(); }, T().dim, false);
}
void App::apply(Scroll& c) {
    c.to = clampf(c.to, 0, c.max); float d = c.to - c.cur;
    if (std::fabs(d) < .5f) c.cur = c.to; else { c.cur += d * (1 - std::exp(-16 * s.dt)); s.moving = true; }
}
void App::scrollBar(Scroll& c, float top) {
    if (c.max < 4) return;
    float vis = s.H - top, h = std::max(40.f, vis * vis / (vis + c.max)), y = top + (vis - h) * (c.cur / c.max), a = s.anim("scroll", s.mx > s.W - 26 || s.pressed == "sbar" ? 1.f : 0.f);
    s.g.fill({s.W - 9 - 3 * a, y + 3, 5 + 3 * a, h - 6}, T().ink.op(.2f + .25f * a), 4);
    Zone z{"sbar", {s.W - 16, top, 16, vis}, nullptr, nullptr, [this, &c, vis, h, top](float, float py, bool) { c.to = c.cur = clampf((py - top - h / 2) / (vis - h), 0, 1) * c.max; }, false};
    s.zones.push_back(z);
}

// ---------- accueil ----------
static bool has(const vector<string>& v, const string& s) { return std::find(v.begin(), v.end(), s) != v.end(); }
static vector<string> groups(const Title& t) { auto v = t.badges; if (!t.collection.empty() && !has(v, t.collection)) v.push_back(t.collection); return v; }
void App::setTab(bool tv) { shows = tv; query.set(""); field = nullptr; badge.clear(); genre.clear(); sc[HOME] = {}; dirty = true; }
void App::setSort(int n) { sort = n; CFG["natif_tri"] = n; saveCfg(); dirty = true; }
void App::rebuild() {
    dirty = false; list.clear(); sagas.clear();
    string q = norm(query.get()); auto all = shows ? m.shows : m.movies; auto words = split(q, " ");
    if (!q.empty()) { auto& o = shows ? m.movies : m.shows; all.insert(all.end(), o.begin(), o.end()); }   // la recherche regarde les films et les séries
    for (auto& t : all) {
        bool ok = true;
        for (auto& w : words) ok &= t->hay.find(w) != string::npos;
        if (!badge.empty()) ok &= has(groups(*t), badge);
        if (!genre.empty()) ok &= has(split(t->genres, ", "), genre);
        if (unseen) ok &= !t->seen;
        if (mine) ok &= has(t->langs, m.me.lang);
        if (ok) list.push_back(t);
    }
    if (sort == 1) std::stable_sort(list.begin(), list.end(), [](auto& a, auto& b) { return a->added > b->added; });
    if (sort == 2) std::stable_sort(list.begin(), list.end(), [](auto& a, auto& b) { return a->year > b->year; });
    if (sort == 3) std::stable_sort(list.begin(), list.end(), [](auto& a, auto& b) { return a->vote > b->vote; });
    auto older = [](auto& a, auto& b) { return (a->year ? a->year : 9999) < (b->year ? b->year : 9999); };
    if (!sort && !badge.empty()) std::stable_sort(list.begin(), list.end(), older);   // une saga se lit dans l'ordre de sortie
    if (!badge.empty() || !genre.empty() || unseen || mine) return;
    std::map<string, vector<TitleP>> g; std::set<string> own;
    for (auto& t : all) { for (auto& x : groups(*t)) g[x].push_back(t); own.insert(t->badges.begin(), t->badges.end()); }
    for (auto& [k, l] : g) {   // toutes les sagas, sous la grille ; leurs titres restent aussi un par un parmi les autres
        bool ok = l.size() > 1 || own.count(k); string n = norm(k);
        for (auto& w : words) ok &= n.find(w) != string::npos;
        if (!ok) continue;
        std::stable_sort(l.begin(), l.end(), older); TitleP c = l[0]; for (auto& t : l) if (!t->backdrop.empty()) { c = t; break; }
        sagas.push_back({k, (int)l.size(), c});
    }
    std::sort(sagas.begin(), sagas.end(), [](auto& a, auto& b) { return compareNoCase(a.name, b.name) < 0; });
}
void App::openSaga(const string& name) { sagaFrom = sc[HOME].cur; badge = name; sc[HOME] = {}; dirty = true; }
void App::closeSaga() { badge.clear(); dirty = true; sc[HOME] = {sagaFrom, sagaFrom, sagaFrom}; }   // retour à la même place
static string epLine(const Episode& e) { return "Saison " + std::to_string(e.season) + " · Épisode " + std::to_string(e.number) + (e.name.empty() ? "" : " — " + e.name); }
void App::home() {
    if (dirty) rebuild();
    auto& c = sc[HOME]; apply(c);
    float pad = clampf(s.W * .028f, 20, 40), y = HEAD - c.cur, full = s.W - 2 * pad;
    bool calm = query.text.empty() && badge.empty() && genre.empty() && !unseen && !mine;
    if (calm && !m.cont.empty()) {
        auto r = m.cont[0]; float h = clampf(s.W * .25f, 230, 340); Rect a{0, y, s.W, h};
        if (a.b() > 0) {
            string img = !r.t->backdrop.empty() ? r.t->backdrop : r.ep >= 0 ? r.t->eps[r.ep].still : "";
            if (auto b = IMG.get(img, std::min(s.W, 1280.f), s.scale > 1 ? 1.2f : 1)) s.g.image(b, a, 0, s.anim("hero:" + r.t->key, 1, 6), .25f);
            s.g.grad({0, y, s.W * .8f, h}, T().bg, T().bg.op(0), false); s.g.grad({0, y + h * .45f, s.W, h * .55f + 1}, T().bg.op(0), T().bg);
            float ty = y + h - 178;
            s.g.text(r.next ? "À SUIVRE" : "REPRENDRE", {pad, ty, 300, 20}, {12.5f, 700}, T().accent);
            s.g.text(r.t->title, {pad, ty + 20, s.W * .62f, 60}, {clampf(s.W * .032f, 26, 42), 800, true}, T().ink);
            s.g.text(r.ep >= 0 ? epLine(r.t->eps[r.ep]) : join({r.t->year ? std::to_string(r.t->year) : "", r.t->genres}, " · "), {pad, ty + 72, s.W * .6f, 24}, {15}, T().dim);
            float x = pad; x += button(s, "hero-play", r.next ? "Épisode suivant" : "Reprendre à " + fmtTime(r.pos), "play", x, ty + 104, 1, [=, this] { start(r.t, r.ep, r.id); }, 42) + 10;
            x += button(s, "hero-info", "Détails", "", x, ty + 104, 0, [=, this] { open(r.t); }, 42) + 10;
            button(s, "hero-more", "", "more", x, ty + 104, 0, [=, this] { auto z = s.byId("hero-more"); titleMenu(r.t, z->r.x, z->r.b() + 6); }, 42);
            if (!r.next && r.dur > 0) { s.g.fill({pad, ty + 158, 320, 4}, T().ink.op(.2f), 2); s.g.fill({pad, ty + 158, 320 * (float)clampf((float)(r.pos / r.dur), 0, 1), 4}, T().accent, 2); }
        }
        y += h + 6;
    } else y += 14;
    if (calm && m.cont.size() > 1) {
        float w = clampf(s.W * .22f, 220, 320), h = w * 9 / 16, gap = 14; size_t n = m.cont.size() - 1;
        Rect zone{0, y + 40, s.W, h + 20};
        if (zone.b() > -200 && y < s.H + 200) {
            s.g.text("Aussi en cours", {pad, y + 8, full, 28}, {18, 700, true}, T().ink);
            auto& k = rails["cont"]; k.max = std::max(0.f, n * (w + gap) - gap - full); apply(k);
            for (size_t i = 0; i < n; i++) {
                Rect q{pad + i * (w + gap) - k.cur, y + 44, w, h};
                if (q.r() < -w || q.x > s.W + w) continue;
                auto x = m.cont[i + 1]; const Episode* e = x.ep >= 0 ? &x.t->eps[x.ep] : nullptr; string img = e && !e->still.empty() ? e->still : !x.t->backdrop.empty() ? x.t->backdrop : x.t->poster;
                wide("r:cont:" + std::to_string(i), img, x.t->title, e ? (x.next ? "À suivre · " : "") + epLine(*e) : "", x.next || x.dur <= 0 ? 0 : (int)(x.pos / x.dur * 100), q, [=, this] { start(x.t, x.ep, x.id); }, [=, this] { titleMenu(x.t, s.mx, s.my); });
            }
            if (zone.has(s.mx, s.my) && !s.keys) {
                auto step = [this, full](float d) { rails["cont"].to += d * full * .8f; };
                if (k.to > 1) round(s, "a:l", "back", 6, y + 44 + h / 2 - 22, 44, [=] { step(-1); }, Col(0xffffff));
                if (k.to < k.max - 1) round(s, "a:r", "fwd", s.W - 60, y + 44 + h / 2 - 22, 44, [=] { step(1); }, Col(0xffffff));
            }
        }
        y += h + 74;
    }
    bool any = !(m.movies.empty() && m.shows.empty());
    if (any) {
        float x = pad;
        if (!badge.empty()) x += button(s, "saga-back", shows ? "Toutes les séries" : "Tous les films", "back", x, y + 3, 0, [this] { closeSaga(); }) + 16;
        string t = !badge.empty() ? badge : !query.text.empty() ? "Résultats" : !genre.empty() ? genre : shows ? "Toutes les séries" : "Tous les films"; Font f{20, 700, true}; float w = s.g.measure(t, f).w;
        float ty = badge.empty() ? 8 : 11;   // centré sur le bouton de retour
        s.g.text(t, {x, y + ty, full, 30}, f, T().ink); s.g.text(std::to_string(list.size()), {x + w + 10, y + ty + 5, 90, 22}, {14}, T().dim);
        x += w + 60;
        if (!genre.empty()) x += chip("clr-g", genre + "  ×", x, y + 7, true, [this] { genre.clear(); dirty = true; }) + 8;
        if (unseen) x += chip("clr-u", "Non vus  ×", x, y + 7, true, [this] { unseen = false; dirty = true; }) + 8;
        if (mine) x += chip("clr-m", "Dans ma langue  ×", x, y + 7, true, [this] { mine = false; dirty = true; }) + 8;
        y += badge.empty() ? 52 : 62;
    }
    if (list.empty()) {
        if (any) { s.g.text(shows && m.shows.empty() ? "Aucune série pour l’instant." : !shows && m.movies.empty() ? "Aucun film pour l’instant." : "Aucun résultat.", {pad, y + 10, full, 30}, {16}, T().dim); y += 60; }
        else {
            s.g.text(m.me.role == "child" ? "Aucun titre pour ton âge" : "Ta bibliothèque est vide", {pad, y + 40, full, 40}, {28, 800, true}, T().ink);
            s.g.text(m.me.role == "child" ? "Un administrateur peut fixer l’âge conseillé des titres." : "Indique où sont tes films et tes séries : HomeReel s’occupe du reste.", {pad, y + 80, full, 30}, {16}, T().dim);
            if (m.admin()) button(s, "go-set", "Choisir mes dossiers", "folder", pad, y + 124, 1, [this] { openSettings(); }, 44);
            y += 200;
        }
    }
    float gap = clampf(s.W * .014f, 12, 22), want = clampf(s.W * .125f, 128, 178); int n = std::max(2, (int)((full + gap) / (want + gap))); float w = (full - gap * (n - 1)) / n, h = w * 1.5f;
    int total = ((int)list.size() + n - 1) / n;
    int a = std::max(0, (int)((-y - 300) / (h + gap))), b = std::min(total, (int)((s.H + 300 - y) / (h + gap)) + 1);   // seules les lignes visibles sont dessinées
    for (int row = a; row < b; row++) for (int i = 0; i < n && row * n + i < (int)list.size(); i++) card("g:" + list[row * n + i]->key, list[row * n + i], {pad + i * (w + gap), y + row * (h + gap), w, h});
    y += total * (h + gap) + 14;
    if (!sagas.empty()) {   // une séparation discrète, puis toutes les sagas
        Font f{14, 600}; string num = std::to_string(sagas.size()); float a1 = s.g.measure("Sagas", f).w + 8, a2 = s.g.measure(num, {13}).w + 14;
        s.g.text("Sagas", {pad, y, 200, 20}, f, T().dim); s.g.text(num, {pad + a1, y + 1, 60, 20}, {13}, T().dim.op(.8f)); s.g.fill({pad + a1 + a2, y + 10, std::max(0.f, full - a1 - a2), 1}, T().line);
        y += 34;
        int k = std::max(1, (int)((full + gap) / (clampf(s.W * .22f, 210, 300) + gap))); float sw = (full - gap * (k - 1)) / k, sh = sw * 9 / 16; int lines = ((int)sagas.size() + k - 1) / k;
        for (int i = std::max(0, (int)((-y - 300) / (sh + gap))) * k; i < (int)sagas.size(); i++) {
            float top = y + i / k * (sh + gap); if (top > s.H + 300) break;
            auto& q = sagas[i]; string name = q.name;
            wide("s:" + name, q.cover->backdrop.empty() ? q.cover->poster : q.cover->backdrop, name, plural(q.n, !query.text.empty() ? "titre" : shows ? "série" : "film"), 0, {pad + i % k * (sw + gap), top, sw, sh}, [=, this] { openSaga(name); }, nullptr);
        }
        y += lines * (sh + gap) + 14;
    }
    y += 16;
    c.max = std::max(0.f, y + c.cur - s.H);
    scrollBar(c, HEAD);
}
void App::header() {
    float a = clampf(sc[view].cur / 60, 0, 1), pad = clampf(s.W * .028f, 20, 40);
    if (view != HOME) a = 1;
    s.g.grad({0, 0, s.W, HEAD + 14}, T().bg.op(.94f), T().bg.op(0)); s.g.fill({0, 0, s.W, HEAD}, T().bg.op(.55f + .42f * a));
    s.zone("head", {0, 0, s.W, HEAD}, nullptr, nullptr, false);
    Font lf{21, 800, true}; bool caps = theme == 0; string A = caps ? "HOME" : "Home", B = caps ? "REEL" : "Reel"; float x = pad, lw = s.g.measure(A, lf).w;
    s.g.text(A, {x, 19, 120, 30}, lf, T().ink); s.g.text(B, {x + lw, 19, 120, 30}, lf, T().accent);
    s.zone("logo", {x, 14, lw + 60, 36}, [this] { query.set(""); badge.clear(); genre.clear(); unseen = mine = false; dirty = true; if (view != HOME) go(HOME); sc[HOME].to = 0; }, nullptr, false);
    x += lw + s.g.measure(B, lf).w + 22;
    for (int i = 0; i < 2; i++) {
        string t = i ? "Séries" : "Films", id = "tab" + t; bool on = (view == HOME || view == DETAIL) && shows == (bool)i; float w = s.g.measure(t, {15, 600}).w + 32, k = s.anim("b:" + id, s.hot(id) ? 1.f : 0.f); Rect r{x, 14, w, 36};
        if (on) s.g.fill(r, T().ink, 18); else if (k > 0) s.g.fill(r, T().ink.op(.1f * k), 18);
        s.g.text(t, {x, 21.5f, w, 22}, {15, 600, false, 1, 1}, on ? T().bg : mix(T().dim, T().ink, k));
        s.zone(id, r, [=, this] { if (shows != (bool)i || !query.text.empty()) setTab(i); if (view != HOME) go(HOME); else sc[HOME].to = 0; }); x += w + 4;
    }
    float r = s.W - pad - 38; Rect av{r, 13, 38, 38}; float k = s.anim("b:avatar", s.hot("avatar") ? 1.f : 0.f); Col ac = parseCol(m.me.color, T().accent);
    s.g.circle(av.x + 19, av.y + 19, 19 + k, ac); if (auto b = IMG.get(m.me.avatar.empty() ? "" : "custom\\" + m.me.avatar, 38, s.scale)) s.g.image(b, av, 19);
    else { string ini = utf8(::wide(m.me.name).substr(0, 1)); for (auto& c : ini) c = (char)toupper(c); s.g.text(ini, {av.x, av.y + 7, 38, 24}, {17, 800, false, 1, 1}, m.me.color.empty() ? T().accentInk : Col(0xffffff)); }
    s.zone("avatar", av, [=, this] {
        vector<MenuItem> v; if (m.admin()) { v.push_back({"Réglages", [this] { openSettings(); }}); v.push_back({"Actualiser la bibliothèque", [this] { startScan([this] { ui([this] { reload(); }); }); toast("Analyse des dossiers en cours."); }}); }
        else v.push_back({"Thème et langue", [this] { openSettings(); }});
        v.push_back({"Changer de profil", [this] { people = m.profiles(); pinFor = 0; go(LOGIN); }}); v.push_back({"Quitter", [this] { PostMessageW(win, WM_CLOSE, 0, 0); }});
        popup(av.r() - 230, av.b() + 8, v);
    });
    r -= 10;
    if (view == HOME) {
        float fw = s.g.measure("Filtres", {14.5f, 500}).w + 57; r -= fw; bool on = !genre.empty() || unseen || mine || sort;
        button(s, "filt", "Filtres", "filter", r, 12, 0, [=, this] {
            auto z = s.byId("filt"); vector<MenuItem> v; const char* so[] = {"Trier de A à Z", "Trier par ajout récent", "Trier par année", "Trier par note"};
            for (int i = 0; i < 4; i++) v.push_back({so[i], [=, this] { setSort(i); }, sort == i});
            v.push_back({"-", nullptr}); v.push_back({"Seulement les non vus", [this] { unseen = !unseen; dirty = true; }, unseen}); v.push_back({"Seulement dans ma langue", [this] { mine = !mine; dirty = true; }, mine});
            v.push_back({"-", nullptr}); v.push_back({"Genre…", [=, this] { std::set<string> g; for (auto& t : shows ? m.shows : m.movies) for (auto& x : split(t->genres, ", ")) g.insert(x); vector<MenuItem> w{{"Tous les genres", [this] { genre.clear(); dirty = true; }, genre.empty()}}; for (auto& x : g) w.push_back({x, [=, this] { genre = x; sc[HOME] = {}; dirty = true; }, genre == x}); popup(menuX, menuY, w); }});
            popup(z->r.r() - 250, z->r.b() + 8, v);
        });
        if (on) s.g.circle(r + fw - 5, 17, 4.5f, T().accent);
        r -= 12; float w = clampf(r - x - 16, 60, 420); query.hint = "Rechercher un titre, un acteur, une saga…"; input(query, {r - w, 12, w, 40}, "search", true);
    }
    string st = SCAN.get();
    if (!st.empty() && m.admin()) { bool run; { std::lock_guard<std::mutex> g(SCAN.m); run = SCAN.running; } Font f{13, 600}; float w = std::min(s.W - 40, s.g.measure(st, f).w + (run ? 52 : 32)); Rect q{(s.W - w) / 2, s.H - 46, w, 32}; s.g.fill(q, T().ink, 16); if (run) { float t = (float)(GetTickCount64() % 1000) / 1000 * 360; s.g.ring(q.x + 20, q.y + 16, 7, T().bg, 2, t, 260); s.moving = true; } s.g.text(st, {q.x + (run ? 36 : 16), q.y + 7, w - (run ? 46 : 30), 20}, f, T().bg); }
}

// ---------- fiche ----------
const Version* App::version(const TitleP& t, int ep, long long id) const { auto& v = ep >= 0 ? t->eps[ep].v : t->v; for (auto& x : v) if (x.id == id) return &x; return v.empty() ? nullptr : &v[0]; }
void App::open(const TitleP& t) {
    if (shows != t->tv) dirty = true;
    shows = t->tv; cur = t; season = -1; more = false; ver = 0; sc[DETAIL] = {}; s.focus = "play";
    if (t->tv) { int e = 0; for (auto& r : m.cont) if (r.t == t) { e = r.ep; goto ok; } while (e < (int)t->eps.size() && t->eps[e].seen) e++; if (e == (int)t->eps.size()) e = 0; ok: season = t->eps[e].season; }
    else { const Version* b = &t->v[0]; for (auto& v : t->v) if (v.at > b->at) b = &v; ver = b->id; }
    go(DETAIL);
}
void App::go(View v) { view = v; focusField(nullptr); s.anims.erase("page"); if (redraw) redraw(); }
void App::detail() {
    if (!cur) { go(HOME); return; }
    auto t = cur; auto& c = sc[DETAIL]; apply(c); float pad = clampf(s.W * .04f, 24, 64), y = HEAD - c.cur, in = s.anim("page", 1, 10);
    float bh = clampf(s.W * .3f, 220, 420); bool img = !t->backdrop.empty();
    if (img && y + bh > 0) { if (auto b = IMG.get(t->backdrop, std::min(s.W, 1280.f), s.scale > 1 ? 1.2f : 1)) s.g.image(b, {0, y, s.W, bh}, 0, in * .9f, .22f); s.g.grad({0, y + bh * .3f, s.W, bh * .7f + 1}, T().bg.op(0), T().bg); s.g.fill({0, y, s.W, bh}, T().bg.op(.12f)); }
    float pw = clampf(s.W * .17f, 150, 230), ph = pw * 1.5f, top = img ? y + bh - ph * .52f : y + 24, x0 = pad + pw + 34, w = s.W - x0 - pad;
    if (s.W < 760) { x0 = pad; w = s.W - 2 * pad; } else { Rect r{pad, top, pw, ph}; s.g.fill(r.in(-2), Col(0x000000, .35f), T().rad + 2); if (auto b = IMG.get(t->poster, pw, s.scale)) s.g.image(b, r, T().rad); else { s.g.fill(r, T().raised, T().rad); s.g.text(t->title, {r.x + 14, r.y + r.h * .38f, r.w - 28, 200}, {18, 700, true, 5, 1}, T().ink); } }
    float ty = img ? y + bh - 112 : y + 34; Font tf{clampf(s.W * .034f, 27, 44), 800, true, 2}; auto sz = s.g.measure(t->title, tf, w); if (img && sz.lines > 1) ty -= sz.h / 2;
    ty += s.g.text(t->title, {x0, ty, w, 200}, tf, T().ink) + 6;
    string age = t->age < 0 ? "" : t->age == 0 ? "Tous publics" : "Dès " + std::to_string(t->age) + " ans", meta = join({t->year ? std::to_string(t->year) : "", fmtRuntime(t->runtime), t->genres, age}, " · ");
    s.g.text(meta, {x0, ty, w - 60, 24}, {15}, T().dim); if (t->vote > 0) { float mw = std::min(w - 60, s.g.measure(meta, {15}).w) + 12; s.g.icon("star", {x0 + mw, ty + 1, 17, 17}, T().accent); char b[8]; snprintf(b, 8, "%.1f", t->vote); s.g.text(b, {x0 + mw + 22, ty, 50, 24}, {15, 700}, T().ink); }
    ty += 40; float x = x0;
    vector<MenuItem> extra; bool inCont = false; for (auto& r : m.cont) inCont |= r.t == t;
    if (inCont) extra.push_back({"Retirer de « Reprendre »", [=, this] { m.drop(t->key); reload(); }});
    if (m.admin()) { extra.push_back({"Ajouter un badge…", [=, this] { ask("Ajouter un badge", "Un badge regroupe des titres d’un même univers.", "Ajouter", [=, this](string n) { m.addBadge(t->key, n); reload(); }, true); }}); extra.push_back({"Corriger la fiche…", [=, this] { fix(t); }}); }
    if (!t->tv) {
        auto v = *version(t, -1, ver); bool res = v.pos > 30 && !v.seen;
        x += button(s, "play", res ? "Reprendre à " + fmtTime(v.pos) : "Lecture", "play", x, ty, 1, [=, this] { start(t, -1, v.id); }, 44) + 10;
        if (res) x += button(s, "zero", "Depuis le début", "", x, ty, 0, [=, this] { start(t, -1, v.id, true); }, 44) + 10;
        x += button(s, "seen", t->seen ? "Vu" : "Marquer vu", "check", x, ty, 0, [=, this] { vector<long long> i; for (auto& q : t->v) i.push_back(q.id); m.setSeen(i, !t->seen); reload(); }, 44) + 10;
        extra.push_back({"Afficher dans l’Explorateur", [=] { ShellExecuteW(nullptr, L"open", L"explorer.exe", (L"/select,\"" + ::wide(v.path) + L"\"").c_str(), nullptr, SW_SHOW); }});
    } else {
        int e = -1; bool res = false; long long id = 0;
        for (auto& r : m.cont) if (r.t == t) { e = r.ep; id = r.id; res = !r.next; }
        if (e < 0) { for (int i = 0; i < (int)t->eps.size() && e < 0; i++) if (!t->eps[i].seen) e = i; if (e < 0) e = 0; id = t->eps[e].v[0].id; }
        string l = (!t->left ? "Revoir" : res ? "Reprendre" : t->left == (int)t->eps.size() ? "Commencer" : "Continuer") + string(" · S") + std::to_string(t->eps[e].season) + " É" + std::to_string(t->eps[e].number);
        x += button(s, "play", l, "play", x, ty, 1, [=, this] { start(t, e, id); }, 44) + 10;
        extra.push_back({t->left ? "Marquer toute la série vue" : "Marquer toute la série non vue", [=, this] { vector<long long> i; for (auto& q : t->eps) for (auto& z : q.v) i.push_back(z.id); m.setSeen(i, t->left > 0); reload(); }});
    }
    x += button(s, "dmore", "", "more", x, ty, 0, [=, this] { auto z = s.byId("dmore"); popup(z->r.x, z->r.b() + 6, extra); }, 44) + 14;
    if (t->tv) s.g.text(t->left ? plural(t->left, "épisode") + " à voir sur " + std::to_string(t->eps.size()) : "Série terminée", {x, ty + 12, 300, 22}, {14}, T().dim);
    ty += 60;
    if (t->v.size() > 1) { x = x0; for (auto& v : t->v) { float cw = s.g.measure(v.label, {13.5f}).w + 26; if (x > x0 && x + cw > x0 + w) { x = x0; ty += 38; } x += chip("v" + std::to_string(v.id), v.label, x, ty, v.id == ver, [=, this] { ver = v.id; }) + 8; } ty += 44; }
    Font of{16, 400, false, more ? 60 : 4}; float ow = std::min(w, 760.f); string ov = t->overview.empty() ? "Pas de résumé." : t->overview; Font all = of; all.lines = 200;
    float oh = s.g.text(ov, {x0, ty, ow, 2000}, of, T().ink.op(.92f)); if (!more && s.g.measure(ov, all, ow).lines > 4) { s.zone("more", {x0, ty, ow, oh + 24}, [this] { more = true; }); s.g.text("Lire la suite", {x0, ty + oh + 2, 200, 22}, {14, 600}, T().accent); oh += 24; }
    ty += oh + 14;
    if (!t->director.empty()) { s.g.text((t->tv ? "Créée par " : "De ") + t->director, {x0, ty, w, 24}, {15}, T().dim); ty += 32; }
    auto flow = [&](vector<string> names, const string& pre, std::function<void(string)> f, bool on) { float fx = x0; for (auto& n : names) { float cw = s.g.measure(n, {13.5f}).w + 26; if (fx > x0 && fx + cw > x0 + w) { fx = x0; ty += 38; } fx += chip(pre + n, n, fx, ty, on, [=] { f(n); }) + 8; } if (!names.empty()) ty += 44; };
    auto act = split(t->actors, ", "); if (act.size() > 10) act.resize(10);
    flow(act, "act:", [this](string n) { shows = cur->tv; badge.clear(); genre.clear(); unseen = mine = false; query.set(n); sc[HOME] = {}; dirty = true; go(HOME); }, false);
    { float fx = x0; for (auto& n : groups(*t)) { bool own = has(t->badges, n); fx += chip("bdg:" + n, n, fx, ty, own, [=, this] { vector<MenuItem> v{{"Voir les titres", [=, this] { shows = cur->tv; query.set(""); genre.clear(); unseen = mine = false; openSaga(n); go(HOME); }}}; if (own && m.admin()) v.push_back({"Retirer ce badge", [=, this] { m.removeBadge(t->key, n); reload(); }}); popup(s.mx, s.my, v); }) + 8; } if (fx > x0) ty += 44; }
    y = std::max(ty, s.W < 760 ? 0.f : top + ph + 20); float L = pad, FW = s.W - 2 * pad;
    if (t->tv) {
        vector<int> ss; for (auto& e : t->eps) if (ss.empty() || ss.back() != e.season) ss.push_back(e.season);
        x = L; y += 8; for (int q : ss) x += chip("s" + std::to_string(q), q ? "Saison " + std::to_string(q) : "Bonus", x, y, q == season, [=, this] { season = q; }) + 8;
        vector<long long> ids; int left = 0; for (auto& e : t->eps) if (e.season == season) { left += !e.seen; for (auto& v : e.v) ids.push_back(v.id); }
        button(s, "sseen", left ? "Marquer la saison vue" : "Marquer la saison non vue", "", s.W - pad - s.g.measure(left ? "Marquer la saison vue" : "Marquer la saison non vue", {14.5f, 500}).w - 32, y - 2, 2, [=, this] { m.setSeen(ids, left > 0); reload(); }, 34);
        y += 46;
        for (int i = 0; i < (int)t->eps.size(); i++) {
            auto& e = t->eps[i]; if (e.season != season) continue;
            Rect r{L, y, FW, 100}; string id = "ep" + std::to_string(i);
            if (r.b() > -200 && r.y < s.H + 200) {
                float a = s.anim("b:" + id, s.hot(id) ? 1.f : 0.f); if (a > 0) s.g.fill(r, T().ink.op(.06f * a), T().rad);
                Rect pr{L + 8, y + 8, 149, 84}; s.g.fill(pr, T().raised, 6); if (auto b = IMG.get(e.still, 149, s.scale)) s.g.image(b, pr, 6, e.seen ? .5f : 1);
                if (a > 0) { s.g.circle(pr.x + pr.w / 2, pr.y + pr.h / 2, 19, Col(0x000000, .6f * a)); s.g.icon("play", {pr.x + pr.w / 2 - 9, pr.y + pr.h / 2 - 10, 20, 20}, Col(0xffffff, a)); }
                if (e.seen) { s.g.circle(pr.r() - 14, pr.y + 14, 10, T().accent); s.g.icon("check", {pr.r() - 20, pr.y + 8, 12, 12}, T().accentInk, 2.2f); }
                else if (auto& v = e.v[0]; v.pos > 30 && v.dur > 0) bar(s.g, {pr.x, pr.b() - 4, pr.w, 4}, (int)(v.pos / v.dur * 100), T().accent);
                float ex = pr.r() + 18, ew = FW - 149 - 90; bool ovv = !e.overview.empty(); s.g.text(std::to_string(e.number) + ". " + (e.name.empty() ? "Épisode " + std::to_string(e.number) : e.name), {ex, y + (ovv ? 14 : 38), ew, 24}, {15.5f, 600}, e.seen ? T().dim : T().ink);
                s.g.text(e.overview, {ex, y + 38, std::min(ew, 780.f), 50}, {13.5f, 400, false, 2}, T().dim);
            }
            auto menuOf = [=, this] { auto& q = t->eps[i]; vector<MenuItem> v{{q.seen ? "Marquer non vu" : "Marquer vu", [=, this] { vector<long long> d; for (auto& z : t->eps[i].v) d.push_back(z.id); m.setSeen(d, !t->eps[i].seen); reload(); }}, {"Depuis le début", [=, this] { start(t, i, t->eps[i].v[0].id, true); }}}; if (q.v.size() > 1) for (auto& z : q.v) v.push_back({"Lire : " + z.label, [=, this] { start(t, i, z.id); }}); auto z = s.byId("ep" + std::to_string(i)); popup(s.keys && z ? z->r.r() - 260 : s.mx, s.keys && z ? z->r.y + 50 : s.my, v); };
            s.zone(id, r, [=, this] { start(t, i, t->eps[i].v[0].id); }, menuOf); if (r.b() > 0 && r.y < s.H) round(s, id + "m", "more", r.r() - 48, y + 30, 40, menuOf, T().dim, false);
            y += 104;
        }
    } else { s.g.text(version(t, -1, ver)->path, {x0, ty, w, 20}, {12.5f}, T().dim.op(.8f)); y = std::max(y, ty + 34); }
    auto sim = split(t->similar, ","); vector<TitleP> like; for (auto& q : t->tv ? m.shows : m.movies) if (q != t && q->tmdb && has(sim, std::to_string(q->tmdb))) like.push_back(q);
    if (!like.empty()) { s.g.text("Dans ta bibliothèque aussi", {L, y + 14, FW, 28}, {18, 700, true}, T().ink); y += 52; float cw = clampf(s.W * .09f, 104, 140); for (size_t i = 0; i < like.size() && (i + 1) * (cw + 12) < FW; i++) card("l:" + std::to_string(i), like[i], {L + i * (cw + 12), y, cw, cw * 1.5f}); y += cw * 1.5f + 20; }
    c.max = std::max(0.f, y + 30 + c.cur - s.H);
    round(s, "dback", "back", 5, std::max(HEAD + 14, HEAD - c.cur + 18), 38, [this] { back(); }, Col(0xffffff)); scrollBar(c, HEAD);
}
void App::fix(const TitleP& t) {
    dlg = {}; dlg.on = dlg.input = true; dlg.title = "Corriger la fiche"; dlg.text = "Cherche le bon titre sur TMDB, puis choisis-le."; dlg.ok = "Chercher"; dlg.f.id = "dlgf"; dlg.f.set(t->title); focusField(&dlg.f);
    dlg.done = [=, this](string q) { dlg.busy = true; dlg.err.clear(); dlg.found.clear(); std::thread([=, this] { string e; auto f = tmdbSearch(q, t->tv, e); ui([=, this] { dlg.busy = false; dlg.found = f; dlg.err = e; }); }).detach(); };
    dlg.pick = [=, this](Found f) { dlg.on = false; field = nullptr; toast("Mise à jour de la fiche…"); std::thread([=, this] { string e; bool ok = tmdbFix(t->key, t->tv, f.id, e); ui([=, this] { toast(ok ? "Fiche corrigée." : e); IMG.clear(); reload(); if (ok) startScan([this] { ui([this] { reload(); }); }); }); }).detach(); };
}

// ---------- réglages ----------
void App::openSettings() {
    auto read = [](const char* k) { vector<string> v; for (auto& f : CFG.value(k, json::array())) if (f.is_string()) v.push_back(f.get<string>()); return v; };
    clips = read("video_folders"); folders.clear();
    for (auto& f : read("folders")) { bool clip = false; for (auto& q : clips) clip |= under(f, q); if (!clip) folders.push_back(f); }
    setKey.id = "key"; setKey.secret = true; setKey.set(""); string k = CFG.value("tmdb_api_key", ""); setKey.hint = k.empty() || starts(k, "COLLE") ? "Colle ta clé ici" : "Clé enregistrée. Colle-en une autre pour la changer.";
    note.clear(); sc[SETTINGS] = {}; go(SETTINGS);
}
void App::saveFolders() { CFG["folders"] = folders; CFG["video_folders"] = clips; saveCfg(); startScan([this] { ui([this] { reload(); }); }); }
void App::addFolder(bool clip) {   // un dossier de vidéos n'est jamais aussi un dossier de films : le mettre dans une liste le retire de l'autre
    string f = chooseFolder ? chooseFolder() : ""; if (f.empty()) return;
    f = normPath(f);
    for (auto& q : clips) if (under(f, q)) { toast(clip ? "Ce dossier est déjà dans la liste." : "Ce dossier est réservé aux vidéos : retire-le d’abord de cette liste."); return; }
    if (!clip) for (auto& q : folders) if (lower(normPath(q)) == lower(f)) { toast("Ce dossier est déjà dans la liste."); return; }
    size_t n = folders.size();
    if (clip) folders.erase(std::remove_if(folders.begin(), folders.end(), [&](auto& q) { return under(q, f); }), folders.end());
    toast(folders.size() < n ? "Ce dossier n’apparaîtra plus dans Films ni dans Séries." : "Analyse du dossier en cours.");
    for (auto& ch : f) if (ch == '\\') ch = '/';
    (clip ? clips : folders).push_back(f); saveFolders();
}
void App::settings() {
    auto& c = sc[SETTINGS]; apply(c); float w = std::min(820.f, s.W - 48), x = (s.W - w) / 2, y = HEAD + 24 - c.cur;
    s.g.text("Réglages", {x, y, w, 50}, {34, 800, true}, T().ink); y += 62;
    auto sec = [&](const string& t, const string& d) { s.g.text(t, {x, y, w, 28}, {19, 700, true}, T().ink); y += 28; if (!d.empty()) y += s.g.text(d, {x, y, w, 60}, {14, 400, false, 3}, T().dim); y += 12; };
    if (m.admin()) {
        sec("Films et séries", "HomeReel reconnaît les films et les séries d’après les noms de fichiers.");
        auto rows = [&](bool clip) {
            auto& l = clip ? clips : folders; string id = clip ? "vdel" : "fdel";
            for (size_t i = 0; i < l.size(); i++) {
                Rect r{x, y, w, 46}; s.g.fill(r, T().panel, T().rad); s.g.icon("folder", {x + 14, y + 13, 20, 20}, T().dim); s.g.text(l[i], {x + 46, y + 12.5f, w - 200, 24}, {15}, T().ink); if (!dirExists(normPath(l[i]))) s.g.text("introuvable", {r.r() - 160, y + 13, 100, 22}, {13, 400, false, 1, 2}, T().accent);
                round(s, id + std::to_string(i), "close", r.r() - 44, y + 5, 36, [=, this] { auto& v = clip ? clips : folders; v.erase(v.begin() + i); saveFolders(); }, T().dim, false); y += 52;
            }
        };
        rows(false); button(s, "fadd", "Ajouter un dossier", "plus", x, y, folders.empty() ? 1 : 0, [this] { addFolder(false); }); y += 74;
        sec("Vidéos personnelles", "Ces dossiers n’apparaissent ni dans Films ni dans Séries. Leurs vidéos se regardent dans la version Python.");
        rows(true); button(s, "vadd", "Ajouter un dossier", "plus", x, y, 0, [this] { addFolder(true); }); y += 74;
        sec("Affiches et résumés", "Clé gratuite sur themoviedb.org : Paramètres, puis API.");
        input(setKey, {x, y, w - 130, 42}); setKey.enter = [this] { string k = trim(setKey.get()); note = "Essai de la clé…"; std::thread([=, this] { string e = tmdbTest(k); ui([=, this] { note = e.empty() ? "La clé fonctionne : elle est enregistrée." : e; if (e.empty()) { CFG["tmdb_api_key"] = k; saveCfg(); setKey.set(""); setKey.hint = "Clé enregistrée. Colle-en une autre pour la changer."; startScan([this] { ui([this] { reload(); }); }); } }); }).detach(); };
        button(s, "ktest", "Enregistrer", "", x + w - 118, y + 1, 0, [this] { setKey.enter(); }); y += 50; s.g.text(note, {x, y, w, 24}, {14}, T().accent); y += 40;
    }
    sec("Langue audio préférée", "Le lecteur choisit cette langue, sinon des sous-titres dans cette langue.");
    { float cx = x; for (auto l : {"fre", "eng", "spa", "ger", "ita", "jpn", "por"}) cx += chip(string("lang") + l, langName(l), cx, y, m.me.lang == l, [=, this] { m.setLang(l); }) + 8; } y += 58;
    sec("Thème", "");
    for (size_t i = 0; i < THEMES.size(); i++) { float bw = (w - 36) / 4; Rect r{x + i * (bw + 12), y, bw, 92}; auto& q = THEMES[i]; string id = "th" + std::to_string(i); float a = s.anim("b:" + id, s.hot(id) || theme == (int)i ? 1.f : 0.f); s.g.fill(r, q.bg, q.rad); s.g.fill({r.x + 14, r.y + 14, 30, 38}, q.accent, 4); s.g.fill({r.x + 50, r.y + 14, 30, 38}, q.raised, 4); s.g.stroke(r, mix(T().line, T().accent, a), q.rad, theme == (int)i ? 2.5f : 1); s.g.text(q.name, {r.x + 14, r.y + 61, bw - 20, 22}, {13.5f, 600}, q.ink); s.zone(id, r, [=, this] { theme = (int)i; GS.titleFont = T().title; CFG["natif_theme"] = T().id; saveCfg(); s.g.attach(s.g.rt); PostMessageW(win, WM_APP + 9, 0, 0); }); } y += 116;
    PROCESS_MEMORY_COUNTERS_EX pm{}; GetProcessMemoryInfo(GetCurrentProcess(), (PROCESS_MEMORY_COUNTERS*)&pm, sizeof pm); char b[160]; snprintf(b, 160, "HomeReel 4.2 · mémoire utilisée : %d Mo, dont %d Mo d’images", (int)((pm.PrivateUsage ? pm.PrivateUsage : pm.WorkingSetSize) >> 20), (int)(IMG.bytes >> 20)); s.g.text(b, {x, y, w, 22}, {13}, T().dim); y += 24;
    s.g.text("Données : " + BASE, {x, y, w, 22}, {13}, T().dim); y += 50;
    c.max = std::max(0.f, y + c.cur - s.H); scrollBar(c, HEAD);
}

// ---------- profils ----------
void App::login() {
    float cy = s.H * .5f, n = (float)people.size() + 1, bw = 118, gap = 26, tot = n * bw + (n - 1) * gap, x = (s.W - tot) / 2; Font lf{40, 800, true}; float a = s.g.measure("Home", lf).w, b = s.g.measure("Reel", lf).w;
    s.g.text("Home", {(s.W - a - b) / 2, cy - 190, 300, 60}, lf, T().ink); s.g.text("Reel", {(s.W - a - b) / 2 + a, cy - 190, 300, 60}, lf, T().accent);
    s.g.text(people.empty() ? "Crée ton profil pour commencer" : "Qui regarde ?", {0, cy - 128, s.W, 34}, {21, 400, false, 1, 1}, T().dim);
    for (size_t i = 0; i <= people.size(); i++) {
        bool add = i == people.size(); string id = "who" + std::to_string(i); float k = s.anim("b:" + id, s.hot(id) ? 1.f : 0.f); Rect r{x + i * (bw + gap), cy - 70 - 4 * k, bw, bw};
        if (add) { s.g.fill(r, T().raised, T().rad + 6); s.g.icon("plus", {r.x + 40, r.y + 40, 38, 38}, T().ink); } else { auto& q = people[i]; s.g.fill(r, parseCol(q.color, T().raised), T().rad + 6); if (auto im = IMG.get(q.avatar.empty() ? "" : "custom\\" + q.avatar, bw, s.scale)) s.g.image(im, r, T().rad + 6); else { string ini = utf8(::wide(q.name).substr(0, 1)); for (auto& ch : ini) ch = (char)toupper(ch); s.g.text(ini, {r.x, r.y + 30, bw, 60}, {44, 800, true, 1, 1}, q.color.empty() ? T().ink : Col(0xffffff)); } }
        if (k > 0 || (!add && pinFor == people[i].id)) s.g.stroke(r, T().accent.op(std::max(k, !add && pinFor == people[i].id ? 1.f : 0.f)), T().rad + 6, 2.5f);
        string name = add ? "Ajouter" : people[i].name; float nw = s.g.measure(name, {15}).w; bool lk = !add && !people[i].pin.empty(); s.g.text(name, {r.x - 10, cy + 60, bw + 20 - (lk ? 0 : 0), 24}, {15, 400, false, 1, 1}, T().ink); if (lk) s.g.icon("lock", {r.x + bw / 2 + nw / 2 + 5, cy + 61, 15, 15}, T().dim);
        s.zone(id, r, [=, this] {
            if (add) { ask("Nouveau profil", "Comment s’appelle ce profil ?", "Continuer", [this](string nm) { ask("Code de " + nm, "Un code est facultatif : laisse vide pour t’en passer.", "Créer", [=, this](string pin) { string e = m.createProfile(nm, pin); if (!e.empty()) { toast(e); return; } people = m.profiles(); if (people.size() == 1 && m.login(people[0], pin)) { dirty = true; go(HOME); if (CFG.value("folders", json::array()).empty()) openSettings(); else startScan([this] { ui([this] { reload(); }); }); } }, true, true); }, true); return; }
            auto q = people[i]; if (q.pin.empty()) { m.login(q, ""); dirty = true; shows = false; sc[HOME] = {}; go(HOME); return; }
            pinFor = q.id; pinField = {}; pinField.id = "pin"; pinField.secret = true; pinField.hint = "Code de " + q.name; note.clear(); focusField(&pinField);
            pinField.enter = [=, this] { static ULONGLONG until = 0; static int fails = 0; if (GetTickCount64() < until) { note = "Trop d’essais : attends quelques secondes."; return; } if (m.login(q, pinField.get())) { fails = 0; dirty = true; shows = false; pinFor = 0; sc[HOME] = {}; go(HOME); } else { note = "Code incorrect."; pinField.set(""); if (++fails >= 5) { fails = 0; until = GetTickCount64() + 30000; } } };
        });
    }
    if (pinFor) { input(pinField, {s.W / 2 - 130, cy + 104, 260, 44}); s.g.text(note, {0, cy + 158, s.W, 24}, {14, 400, false, 1, 1}, T().accent); }
}

// ---------- par-dessus ----------
void App::popup(float x, float y, vector<MenuItem> v) { menu = std::move(v); menuX = x; menuY = y; s.anims.erase("menu"); s.focus.clear(); for (size_t i = 0; i < menu.size(); i++) if (menu[i].run) { s.focus = "m" + std::to_string(i); break; } if (redraw) redraw(); }
void App::ask(const string& t, const string& x, const string& ok, std::function<void(string)> f, bool in, bool secret) { dlg = {}; dlg.on = true; dlg.title = t; dlg.text = x; dlg.ok = ok; dlg.done = std::move(f); dlg.input = in; dlg.f.id = "dlgf"; dlg.f.secret = secret; s.focus = "dok"; focusField(in ? &dlg.f : nullptr); }
void App::toast(const string& t) { toastText = t; toastEnd = GetTickCount64() + 3600; if (redraw) redraw(); }
void App::overlay() {
    if (dlg.on) {
        s.zones.clear(); s.g.fill({0, 0, s.W, s.H}, Col(0x000000, .62f)); s.zone("veil", {0, 0, s.W, s.H}, [this] { dlg.on = false; field = nullptr; }, nullptr, false);
        float w = std::min(480.f, s.W - 40), th = s.g.measure(dlg.text, {15, 400, false, 4}, w - 52).h, h = 140 + th + (dlg.input ? 58 : 0) + (dlg.found.empty() ? 0 : dlg.found.size() * 40 + 8) + (dlg.err.empty() && !dlg.busy ? 0 : 28); Rect r{(s.W - w) / 2, std::max(20.f, (s.H - h) / 2.4f), w, h};
        s.g.fill(r, T().panel, T().rad + 6); s.g.stroke(r, T().line, T().rad + 6); s.zone("dpanel", r, nullptr, nullptr, false); float x = r.x + 26, y = r.y + 24;
        s.g.text(dlg.title, {x, y, w - 52, 30}, {21, 700, true}, T().ink); y += 34; y += s.g.text(dlg.text, {x, y, w - 52, 100}, {15, 400, false, 4}, T().dim) + 14;
        auto go = [this] { string v = dlg.input ? trim(dlg.f.get()) : ""; if (dlg.input && v.empty() && !dlg.f.secret) return; if (dlg.pick) { dlg.done(v); return; } auto f = dlg.done; dlg.on = false; field = nullptr; if (f) f(v); };
        if (dlg.input) { dlg.f.enter = go; input(dlg.f, {x, y, w - 52, 42}); y += 56; }
        if (dlg.busy || !dlg.err.empty()) { s.g.text(dlg.busy ? "Recherche…" : dlg.err, {x, y, w - 52, 22}, {14}, T().accent); y += 28; }
        for (size_t i = 0; i < dlg.found.size(); i++) { Rect q{x - 8, y, w - 36, 38}; string id = "fd" + std::to_string(i); float a = s.anim("b:" + id, s.hot(id) ? 1.f : 0.f); s.g.fill(q, T().raised.op(a), T().rad); auto f = dlg.found[i]; s.g.text(f.title + (f.year.empty() ? "" : "  (" + f.year + ")"), {x, y + 8, w - 60, 24}, {15}, T().ink); s.zone(id, q, [=, this] { dlg.pick(f); }); y += 40; }
        y += 6; float bx = x; bx += button(s, "dok", dlg.ok, "", bx, y, 1, go) + 10; button(s, "dno", "Annuler", "", bx, y, 0, [this] { dlg.on = false; field = nullptr; });
    }
    if (!menu.empty()) {
        s.zones.clear(); s.zone("veil", {0, 0, s.W, s.H}, [this] { menu.clear(); }, [this] { menu.clear(); }, false);
        float w = 170, h = 12; for (auto& i : menu) { w = std::max(w, s.g.measure(i.label, {14.5f}).w + 58); h += i.run ? 36 : 11; } float vis = std::min(h, s.H - 24); auto& k = rails["menu"]; k.max = h - vis; apply(k);
        Rect r{clampf(menuX, 8, s.W - w - 8), clampf(menuY, 8, s.H - vis - 8), w, vis}; float a = s.anim("menu", 1, 22); s.g.fill(r.in(-1).move(0, 5), Col(0x000000, .3f * a), T().rad + 5); s.g.fill(r, T().panel.op(a), T().rad + 4); s.g.stroke(r, T().line.op(a), T().rad + 4); float y = r.y + 6 - k.cur; s.g.clip(r.in(2));
        for (size_t i = 0; i < menu.size(); i++) { if (!menu[i].run) { s.g.fill({r.x + 12, y + 5, w - 24, 1}, T().line); y += 11; continue; } string id = "m" + std::to_string(i); Rect q{r.x + 6, y, w - 12, 36}; if (s.hot(id)) s.g.fill(q, T().accent.op(.18f), T().rad); s.g.text(menu[i].label, {q.x + 30, y + 7.5f, w - 44, 22}, {14.5f}, T().ink.op(a)); if (menu[i].on) s.g.icon("check", {q.x + 8, y + 10, 16, 16}, T().accent); if (q.y > r.y - 20 && q.b() < r.b() + 20) s.zone(id, q, [=, this] { auto f = menu[i].run; menu.clear(); f(); }); y += 36; }
        s.g.unclip();
    }
    ULONGLONG now = GetTickCount64(); float ta = s.anim("toast", now < toastEnd ? 1.f : 0.f, 14); if (ta > 0) { Font f{14.5f, 600}; float w = std::min(s.W - 40, s.g.measure(toastText, f).w + 40); Rect r{(s.W - w) / 2, s.H - 94 + 12 * (1 - ta), w, 42}; s.g.fill(r, T().ink.op(ta), 21); s.g.text(toastText, {r.x + 20, r.y + 11, w - 38, 22}, f, T().bg.op(ta)); }
}
void App::draw() {
    s.zones.clear(); s.moving = false; s.g.fill({0, 0, s.W, s.H}, T().bg);
    if (play.on) return;
    if (view == LOGIN) login(); else { if (view == HOME) home(); else if (view == DETAIL) detail(); else settings(); header(); }
    overlay(); IMG.trim();
    if (s.keys && s.byId(s.focus) == nullptr) s.focus.clear();
    if (auto z = s.at(s.mx, s.my); !s.keys) { string h = z ? z->id : ""; if (h != s.hover) { s.hover = h; s.moving = true; } }
}
void App::reload() {
    if (view == LOGIN) { people = m.profiles(); if (redraw) redraw(); return; }
    { bool run; { std::lock_guard<std::mutex> g(SCAN.m); run = SCAN.running; } if (string t = SCAN.get(); !run && !t.empty()) { SCAN.set(""); if (m.admin()) toast(t); } }
    m.load(); dirty = true; if (cur) { auto k = m.find(cur->key); if (k) { cur = k; if (!k->tv && !version(k, -1, ver)) ver = k->v[0].id; } else { cur = nullptr; if (view == DETAIL) view = HOME; } }
    if (redraw) redraw();
}
void App::ui(std::function<void()> f) { { std::lock_guard<std::mutex> g(qm); queue.push_back(std::move(f)); } PostMessageW(win, WM_APP + 1, 0, 0); }
void App::runQueue() { vector<std::function<void()>> q; { std::lock_guard<std::mutex> g(qm); q.swap(queue); } for (auto& f : q) f(); if (redraw) redraw(); }
void App::start() {
    string t = CFG.value("natif_theme", "cinema"); for (size_t i = 0; i < THEMES.size(); i++) if (t == THEMES[i].id) theme = (int)i;
    GS.titleFont = T().title; sort = CFG.value("natif_tri", 0); MPV.volume = CFG.value("natif_volume", 100.0); query.id = "q"; query.change = [this] { sc[HOME] = {}; dirty = true; };
    people = m.profiles(); if (people.size() == 1 && people[0].pin.empty()) { m.login(people[0], ""); view = HOME; }
    if (!people.empty()) startScan([this] { ui([this] { reload(); }); });
}

// ---------- souris et clavier ----------
void App::mouse(Stage& st, float x, float y) {
    if (std::fabs(x - st.mx) + std::fabs(y - st.my) > 2) { if (st.keys) st.keys = false; if (&st == &p) showControls(); }
    st.mx = x; st.my = y;
    if (st.down) if (auto z = st.byId(st.pressed); z && z->drag) z->drag(x, y, false);
    auto z = st.at(x, y); string h = z ? z->id : ""; if (h != st.hover) st.hover = h;
    (&st == &p ? redrawPlayer : redraw)();
}
void App::press(Stage& st, bool right) {
    st.keys = false; auto z = st.at(st.mx, st.my); st.pressed = z ? z->id : ""; if (right) return;
    st.down = true; if (field && &st == &s && (!z || z->id != field->id)) { field = nullptr; }
    if (z && z->drag) { auto d = z->drag; d(st.mx, st.my, false); }
    (&st == &p ? redrawPlayer : redraw)();
}
void App::release(Stage& st) {
    st.down = false; auto z = st.at(st.mx, st.my); string pr = st.pressed; st.pressed.clear();
    if (auto d = st.byId(pr); d && d->drag) { auto f = d->drag; f(st.mx, st.my, true); } else if (z && z->id == pr && z->click) { auto f = z->click; f(); }
    if (&st == &p && !play.on) return;
    (&st == &p ? redrawPlayer : redraw)();
}
void App::wheel(float d, bool side) {
    if (play.on) { if (!side) { MPV.setVolume(MPV.volume + (d > 0 ? 5 : -5)); flash("Volume " + std::to_string((int)MPV.volume) + " %"); } return; }
    if (!menu.empty()) rails["menu"].to -= d; else if (side && view == HOME) { auto z = s.at(s.mx, s.my); if (z && starts(z->id, "r:")) { auto v = split(z->id, ":"); if (v.size() > 2) rails[v[1]].to += d; } } else if (!dlg.on) sc[view].to -= d;
    redraw();
}
void App::back() {
    if (!menu.empty()) menu.clear(); else if (dlg.on) { dlg.on = false; field = nullptr; } else if (field && field == &query && !query.text.empty()) { query.set(""); query.change(); } else if (field) field = nullptr;
    else if (view == DETAIL || (view == SETTINGS)) go(HOME); else if (view == HOME && !badge.empty()) closeSaga(); else if (view == HOME && (!genre.empty() || !query.text.empty())) { genre.clear(); query.set(""); dirty = true; }
    redraw();
}
void App::chr(wchar_t c) {
    if (play.on || !field) return;
    if (c < 32 || c == 127) return;
    auto& f = *field; if (f.all) { f.text.clear(); f.caret = 0; f.all = false; } f.text.insert(f.text.begin() + f.caret++, c); if (f.change) f.change(); redraw();
}
bool App::key(int vk, bool ctrl, bool shift, bool rep) {
    if (play.on) return playerKey(vk, ctrl, rep);
    if (field && menu.empty()) {
        auto& f = *field; bool ch = false;
        auto wipe = [&] { if (f.all) { f.text.clear(); f.caret = 0; f.all = false; ch = true; return true; } return false; };
        if (ctrl && vk == 'A') f.all = true;
        else if (ctrl && (vk == 'V' || vk == 'C' || vk == 'X')) {
            if (OpenClipboard(win)) {
                if (vk == 'V') { if (HANDLE h = GetClipboardData(CF_UNICODETEXT)) if (auto t = (const wchar_t*)GlobalLock(h)) { wipe(); wstring w; for (auto q = t; *q && w.size() < 400; q++) if (*q >= 32) w += *q; f.text.insert(f.caret, w); f.caret += w.size(); ch = true; GlobalUnlock(h); } }
                else if (!f.secret && f.all) { EmptyClipboard(); if (HGLOBAL h = GlobalAlloc(GMEM_MOVEABLE, (f.text.size() + 1) * 2)) { memcpy(GlobalLock(h), f.text.c_str(), (f.text.size() + 1) * 2); GlobalUnlock(h); SetClipboardData(CF_UNICODETEXT, h); } if (vk == 'X') wipe(); }
                CloseClipboard();
            }
        }
        else if (vk == VK_BACK) { if (!wipe() && f.caret) { f.text.erase(--f.caret, 1); ch = true; } }
        else if (vk == VK_DELETE) { if (!wipe() && f.caret < f.text.size()) { f.text.erase(f.caret, 1); ch = true; } }
        else if (vk == VK_LEFT) { f.all = false; if (f.caret) f.caret--; } else if (vk == VK_RIGHT) { f.all = false; if (f.caret < f.text.size()) f.caret++; }
        else if (vk == VK_HOME) { f.all = false; f.caret = 0; } else if (vk == VK_END) { f.all = false; f.caret = f.text.size(); }
        else if (vk == VK_RETURN) { if (f.enter) { auto e = f.enter; e(); } else { field = nullptr; s.keys = true; s.focus.clear(); s.hover.clear(); s.moveFocus(0, 1); } }
        else if (vk == VK_DOWN || vk == VK_TAB) { field = nullptr; s.moveFocus(0, 1); }
        else if (vk == VK_ESCAPE) back(); else return false;
        if (ch && f.change) f.change();
        redraw(); return true;
    }
    int dx = vk == VK_LEFT ? -1 : vk == VK_RIGHT ? 1 : 0, dy = vk == VK_UP ? -1 : vk == VK_DOWN ? 1 : 0;
    if (dx || dy || vk == VK_TAB) {
        if (vk == VK_TAB) { dx = 0; dy = shift ? -1 : 1; }
        bool ok = s.moveFocus(dx, dy);
        if (auto z = s.byId(s.focus); ok && z && menu.empty() && !dlg.on && view != LOGIN) {   // l'élément choisi reste visible
            float top = HEAD + 50, bot = s.H - 40; bool fixed = z->r.y < HEAD && z->r.b() <= HEAD; auto& c = sc[view];
            if (!fixed) { if (z->r.y < top) c.to = c.cur - (top - z->r.y); else if (z->r.b() > bot) c.to = c.cur + std::min(z->r.b() - bot, z->r.y - top); }
            if (starts(z->id, "r:")) { auto& k = rails[split(z->id, ":")[1]]; if (z->r.x < 30) k.to = k.cur - (40 - z->r.x); else if (z->r.r() > s.W - 30) k.to = k.cur + z->r.r() - s.W + 40; }
        } else if (!ok && dy && view != LOGIN) sc[view].to += dy * 160;
        redraw(); return true;
    }
    if (vk == VK_RETURN || vk == VK_SPACE) { if (dlg.on && vk == VK_RETURN && !s.byId(s.focus)) s.focus = "dok"; if (auto z = s.byId(s.keys || dlg.on || !menu.empty() ? s.focus : s.hover); z && z->click) { auto f = z->click; f(); } redraw(); return true; }
    if (vk == VK_APPS || (vk == VK_F10 && shift)) { if (auto z = s.byId(s.keys ? s.focus : s.hover); z && z->right) { auto f = z->right; f(); } return true; }
    if (vk == VK_ESCAPE || vk == VK_BACK || vk == VK_BROWSER_BACK) { back(); return true; }
    if (dlg.on || view == LOGIN) return false;
    if (vk == VK_F5 && m.admin()) { startScan([this] { ui([this] { reload(); }); }); toast("Analyse des dossiers en cours."); return true; }
    if ((ctrl && vk == 'F') || vk == VK_OEM_2 || vk == VK_DIVIDE) { if (view != HOME) go(HOME); focusField(&query); query.all = true; return true; }
    if (ctrl && (vk == '1' || vk == '2')) { setTab(vk == '2'); go(HOME); return true; }
    if (ctrl && vk == VK_OEM_COMMA) { openSettings(); return true; }
    if (vk == VK_PRIOR || vk == VK_NEXT) { sc[view].to += (vk == VK_NEXT ? 1 : -1) * (s.H - 140); redraw(); return true; }
    if (vk == VK_HOME) { sc[view].to = 0; redraw(); return true; } if (vk == VK_END) { sc[view].to = sc[view].max; redraw(); return true; }
    if (vk == VK_F11) { toggleFull(); return true; }
    return false;
}

// ---------- lecteur ----------
void App::start(const TitleP& t, int ep, long long id, bool zero) {
    auto v = version(t, ep, id); if (!v) return;
    if (!fileExists(v->path) && !dirExists(v->path)) { toast("Fichier introuvable : le disque est-il branché ?"); return; }
    Version ve = *v; Play n; n.t = t; n.ep = ep; n.id = ve.id; bool chain = play.on; if (!chain && view != DETAIL) { cur = t; season = ep >= 0 ? t->eps[ep].season : -1; ver = ve.id; }
    vector<string> subs; for (auto& e : listDir(BASE + "\\subs")) if (starts(e.name, std::to_string(ve.id) + "_")) subs.push_back(BASE + "\\subs\\" + e.name);
    MPV.close(); play = n; play.on = true; IMG.clear(); s.zones.clear(); p.zones.clear(); p.hover.clear(); p.focus = "pp"; layoutPlayer();
    double from = zero || ve.pos <= 20 ? 0 : ve.pos;
    if (!MPV.open(video, ve.path, from, m.me.lang, subs, [this] { PostMessageW(win, WM_APP + 2, 0, 0); })) { string e = MPV.error; stop(); toast(e); return; }
    SetThreadExecutionState(ES_CONTINUOUS | ES_DISPLAY_REQUIRED | ES_SYSTEM_REQUIRED); showControls(); redraw();
}
void App::save(bool done) { if (!play.on || !MPV.loaded || MPV.dur <= 0) return; if (!done && MPV.pos < 5) return; m.saveProgress(play.id, done ? MPV.dur : MPV.pos, MPV.dur, done); play.saved = GetTickCount64(); }
void App::stop() {
    if (!play.on) return;
    if (!MPV.eof) save();
    CFG["natif_volume"] = MPV.volume; MPV.close(); play.on = false; play.count = 0; SetThreadExecutionState(ES_CONTINUOUS); layoutPlayer(); if (full) toggleFull(); s.keys = false; reload(); saveCfg();
}
void App::showControls() { play.wake = GetTickCount64() + 2800; if (redrawPlayer) redrawPlayer(); }
void App::flash(const string& t) { play.flash = t; play.flashEnd = GetTickCount64() + 900; if (redrawPlayer) redrawPlayer(); }
void App::nudge(double d) {            // plusieurs appuis s'additionnent, puis un seul saut a lieu
    play.target = std::max(0.0, std::min((play.target >= 0 ? play.target : MPV.pos) + d, MPV.dur > 0 ? MPV.dur - 1 : 1e9)); play.targetAt = GetTickCount64() + 260; flash((d > 0 ? "+ " : "− ") + fmtTime(play.target)); showControls();
}
void App::playNext() { if (play.ep < 0 || play.ep + 1 >= (int)play.t->eps.size()) return; save(MPV.dur > 0 && MPV.pos / MPV.dur > .85); double sp = MPV.speed; start(play.t, play.ep + 1, play.t->eps[play.ep + 1].v[0].id); MPV.setSpeed(sp); }
void App::onMpv() {
    if (!play.on) return;
    bool was = MPV.eof;
    if (!MPV.poll()) return;
    if (!MPV.error.empty() && !MPV.loaded) { string e = MPV.error; stop(); toast(e); return; }
    if (MPV.eof && !was) { save(true); showControls(); if (play.ep >= 0 && play.ep + 1 < (int)play.t->eps.size()) play.count = GetTickCount64() + 8000; else if (!play.t->tv) play.wake = ~0ull; }
    redrawPlayer();
}
void App::tick() {                     // quatre fois par seconde pendant un film, sinon seulement si besoin
    ULONGLONG now = GetTickCount64();
    if (play.on) {
        if (play.target >= 0 && now >= play.targetAt) { MPV.seek(play.target); play.target = -1; play.count = 0; }
        if (!MPV.paused && !MPV.eof && now - play.saved > 5000) save();
        if (play.count && now >= play.count) { play.count = 0; playNext(); return; }
        redrawPlayer();
    } else if (toastEnd && now >= toastEnd) { toastEnd = 0; redraw(); }
}
void App::closing() { if (play.on) { if (!MPV.eof) save(); CFG["natif_volume"] = MPV.volume; MPV.close(); saveCfg(); } }
bool App::playerKey(int vk, bool ctrl, bool rep) {
    auto spd = [&](int d) { static const vector<double> S = {.5, .75, 1, 1.25, 1.5, 2}; int i = 0; while (i + 1 < (int)S.size() && S[i] < MPV.speed - .01) i++; i = std::max(0, std::min((int)S.size() - 1, i + d)); MPV.setSpeed(S[i]); char b[32]; snprintf(b, 32, "Vitesse %g×", S[i]); flash(b); };
    if (vk == VK_ESCAPE || vk == VK_BACK || vk == VK_BROWSER_BACK) { if (play.panel) play.panel = 0; else if (play.count) play.count = 0; else if (full && vk == VK_ESCAPE) toggleFull(); else stop(); }
    else if ((vk == VK_RETURN || (vk == VK_SPACE && p.keys)) && p.keys && p.byId(p.focus)) { auto f = p.byId(p.focus)->click; showControls(); if (f) f(); if (!play.on) return true; }
    else if (vk == VK_RETURN && play.count) { play.count = 0; playNext(); }
    else if (vk == VK_SPACE || vk == 'K' || vk == VK_MEDIA_PLAY_PAUSE || vk == VK_RETURN) { if (!rep) MPV.toggle(); showControls(); }
    else if (vk == VK_TAB) { p.keys = true; if (!p.byId(p.focus)) p.focus = "pp"; else p.moveFocus(1, 0); showControls(); }
    else if (p.keys && (vk == VK_LEFT || vk == VK_RIGHT || vk == VK_UP || vk == VK_DOWN)) { if (!p.moveFocus(vk == VK_LEFT ? -1 : vk == VK_RIGHT ? 1 : 0, vk == VK_UP ? -1 : vk == VK_DOWN ? 1 : 0) && vk == VK_DOWN) p.keys = false; showControls(); }
    else if (vk == VK_RIGHT || vk == VK_LEFT) nudge((vk == VK_RIGHT ? 1 : -1) * (ctrl ? 60 : 10));
    else if (vk == VK_UP || vk == VK_DOWN) { MPV.setVolume(MPV.volume + (vk == VK_UP ? 5 : -5)); flash("Volume " + std::to_string((int)MPV.volume) + " %"); }
    else if (vk == 'M') { MPV.setMute(!MPV.muted); flash(MPV.muted ? "Son coupé" : "Son rétabli"); } else if (vk == 'F' || vk == VK_F11) toggleFull(); else if (vk == 'N') playNext();
    else if (vk == VK_OEM_6 || vk == VK_ADD) spd(1); else if (vk == VK_OEM_4 || vk == VK_SUBTRACT) spd(-1);
    else if (vk == 'S' || vk == 'A') { play.panel = play.panel == (vk == 'S' ? 2 : 1) ? 0 : vk == 'S' ? 2 : 1; showControls(); }
    else return false;
    redrawPlayer(); return true;
}
void App::drawPlayer() {
    auto& st = p; auto& g = st.g; st.zones.clear(); st.moving = false; ULONGLONG now = GetTickCount64(); Col W(0xffffff); const Theme& th = T();
    bool show = now < play.wake || MPV.paused || play.panel || play.dragging || st.keys || play.count; float a = st.anim("ctl", show ? 1.f : 0.f, 14), pad = clampf(st.W * .024f, 16, 36);
    MPV.liftSubs(show ? (int)std::max(70.f, 100 - 5600 / std::max(st.H, 1.f)) : 100);
    static ULONGLONG lastUp = 0;
    st.zone("screen", {0, 0, st.W, st.H}, [this] { ULONGLONG t = GetTickCount64(); if (play.panel) { play.panel = 0; return; } if (t - lastUp < 320) { lastUp = 0; toggleFull(); MPV.toggle(); return; } lastUp = t; MPV.toggle(); }, nullptr, false);
    if (MPV.busy && MPV.error.empty()) { float t = (float)(now % 900) / 900 * 360; g.ring(st.W / 2, st.H / 2, 27, W.op(.2f), 4, 0, 359.9f); g.ring(st.W / 2, st.H / 2, 27, W, 4, t, 90); st.moving = true; }
    double dur = MPV.dur, pos = play.target >= 0 ? play.target : MPV.pos;
    const Episode* e = play.ep >= 0 ? &play.t->eps[play.ep] : nullptr;
    double ia = play.t->introA, ib = play.t->introB; if (ib <= ia) for (size_t i = 0; i < MPV.chapters.size(); i++) { string n = norm(MPV.chapters[i].name); if (n.find("intro") != string::npos || n.find("opening") != string::npos || n == "op" || n.find("generique") != string::npos) { if (i + 1 < MPV.chapters.size() && MPV.chapters[i].t < 900) { ia = MPV.chapters[i].t; ib = MPV.chapters[i + 1].t; } break; } }
    bool nextEp = e && play.ep + 1 < (int)play.t->eps.size(); float by = st.H - 134;
    if (e && ib > ia && pos >= ia - .5 && pos < ib - 1) { float w = g.measure("Passer l’intro", {14.5f, 700}).w + 57; button(st, "skip", "Passer l’intro", "ff", st.W - pad - w, by, 1, [=, this] { MPV.seek(ib); }, 42); }
    else if (nextEp && !play.count && dur > 300 && dur - pos < 40) { float w = g.measure("Épisode suivant", {14.5f, 700}).w + 57; button(st, "upn", "Épisode suivant", "next", st.W - pad - w, by, 1, [this] { playNext(); }, 42); }
    if (a > 0) {
        g.grad({0, 0, st.W, 110}, Col(0x000000, .72f * a), Col(0x000000, 0)); g.grad({0, st.H - 170, st.W, 170}, Col(0x000000, 0), Col(0x000000, .86f * a));
        if (a > .5f) {
            round(st, "pback", "back", pad - 8, 14, 44, [this] { stop(); }, W, false); g.text(play.t->title, {pad + 46, e ? 15.f : 24.f, st.W - 200, 26}, {18, 700, true}, W.op(a)); if (e) g.text(epLine(*e), {pad + 46, 39, st.W - 200, 20}, {13.5f}, W.op(.75f * a));
            float y = st.H - 82, x0 = pad, x1 = st.W - pad, w = x1 - x0; float f = dur > 0 ? clampf((float)(pos / dur), 0, 1) : 0; bool over = st.hot("seek") || play.dragging; float k = st.anim("seekh", over ? 1.f : 0.f); float hh = 4 + 3 * k;
            g.fill({x0, y - hh / 2, w, hh}, W.op(.28f), hh / 2); g.fill({x0, y - hh / 2, w * f, hh}, th.accent, hh / 2); for (auto& c : MPV.chapters) if (c.t > 1 && dur > 0) g.fill({x0 + w * (float)(c.t / dur) - 1, y - hh / 2, 2, hh}, Col(0x000000, .8f)); g.circle(x0 + w * f, y, 6 + 2 * k, W);
            Zone z{"seek", {x0 - 6, y - 14, w + 12, 28}, nullptr, nullptr, [=, this](float px, float, bool end) { if (MPV.dur <= 0) return; double t = clampf((px - x0) / w, 0, 1) * MPV.dur; play.target = t; play.targetAt = end ? 0 : ~0ull; play.dragging = !end; play.count = 0; if (end) { MPV.seek(t); play.target = -1; } }, false}; st.zones.push_back(z);
            if (over && dur > 0) { double t = clampf((st.mx - x0) / w, 0, 1) * dur; string l = fmtTime(t); for (size_t i = 0; i < MPV.chapters.size(); i++) if (t >= MPV.chapters[i].t && (i + 1 == MPV.chapters.size() || t < MPV.chapters[i + 1].t) && !MPV.chapters[i].name.empty()) { l += " · " + MPV.chapters[i].name; break; } Font tf{13, 700}; float tw = g.measure(l, tf).w + 20, tx = clampf(st.mx - tw / 2, x0, x1 - tw); g.fill({tx, y - 46, tw, 26}, Col(0x000000, .82f), 6); g.text(l, {tx + 10, y - 42, tw, 20}, tf, W); }
            float x = x0 - 8, cy = st.H - 62; auto ic = [&](const string& id, const string& n, std::function<void()> fn) { round(st, id, n, x, cy, 46, std::move(fn), W, false); x += 48; };
            ic("pp", MPV.paused || MPV.eof ? "play" : "pause", [this] { MPV.toggle(); play.count = 0; }); ic("rw", "rew", [this] { nudge(-10); }); ic("ff", "ff", [this] { nudge(10); }); if (nextEp) ic("nx", "next", [this] { playNext(); }); ic("mu", MPV.muted || MPV.volume < 1 ? "mute" : "vol", [this] { MPV.setMute(!MPV.muted); });
            { float vw = 86, v = MPV.muted ? 0 : (float)MPV.volume / 100, vy = cy + 23; g.fill({x, vy - 2, vw, 4}, W.op(.28f), 2); g.fill({x, vy - 2, vw * v, 4}, W, 2); g.circle(x + vw * v, vy, 5.5f, W); float vx = x; Zone vz{"vol", {x - 6, vy - 14, vw + 12, 28}, nullptr, nullptr, [=, this](float px, float, bool) { MPV.setVolume(clampf((px - vx) / vw, 0, 1) * 100); showControls(); }, false}; st.zones.push_back(vz); x += vw + 18; }
            g.text(fmtTime(pos) + " / " + fmtTime(dur), {x, cy + 12.5f, 220, 22}, {14.5f}, W); x = x1 - 40; auto rc = [&](const string& id, const string& n, std::function<void()> fn) { round(st, id, n, x, cy, 46, std::move(fn), W, false); x -= 48; };
            rc("fs", "full", [this] { toggleFull(); }); rc("st", "gear", [this] { play.panel = play.panel == 3 ? 0 : 3; }); rc("sb", "subs", [this] { play.panel = play.panel == 2 ? 0 : 2; }); rc("au", "audio", [this] { play.panel = play.panel == 1 ? 0 : 1; });
        }
    }
    if (play.panel) {                  // pistes audio, sous-titres, réglages
        vector<MenuItem> v; string title;
        if (play.panel == 1) { title = "Langue audio"; for (auto& t : MPV.tracks) if (t.type == 'a') v.push_back({t.label(), [id = t.id] { MPV.select('a', id); }, t.sel}); if (v.empty()) v.push_back({"Aucune piste audio", [] {}}); }
        if (play.panel == 2) { title = "Sous-titres"; bool any = false; for (auto& t : MPV.tracks) if (t.type == 's') any |= t.sel; v.push_back({"Sans sous-titres", [] { MPV.select('s', 0); }, !any}); for (auto& t : MPV.tracks) if (t.type == 's') v.push_back({t.label(), [id = t.id] { MPV.select('s', id); }, t.sel}); string z = CFG_mpv("sub-scale"); if (z.empty()) z = "1"; for (auto [n, k] : std::initializer_list<std::pair<const char*, const char*>>{{"Texte petit", "0.75"}, {"Texte normal", "1"}, {"Texte grand", "1.4"}}) v.push_back({n, [k = string(k)] { CFG["mpv_sub-scale"] = k; MPV.option("sub-scale", k); }, z == k}); }
        if (play.panel == 3) { title = "Vitesse"; for (double q : {.75, 1., 1.25, 1.5, 2.}) { char b[16]; snprintf(b, 16, "%g×", q); v.push_back({q == 1 ? "Normale" : b, [q] { MPV.setSpeed(q); }, std::fabs(MPV.speed - q) < .01}); } if (e && m.me.role != "child") { v.push_back({"Intro : commence ici", [this] { play.markA = MPV.pos; flash("Début noté"); }}); v.push_back({"Intro : finit ici", [this] { double x = std::max(0.0, play.markA); if (MPV.pos > x) { m.setIntro(play.t->key, x, MPV.pos); play.t->introA = x; play.t->introB = MPV.pos; flash("Intro enregistrée"); } }}); if (play.t->introB > 0) v.push_back({"Effacer l’intro", [this] { m.setIntro(play.t->key, 0, 0); play.t->introA = play.t->introB = 0; flash("Intro effacée"); }}); } }
        float w = 220, h = 50 + v.size() * 36.f; for (auto& i : v) w = std::max(w, g.measure(i.label, {14.5f}).w + 62); w = std::min(w, st.W - 2 * pad); h = std::min(h, st.H - 170); Rect r{st.W - pad - w, st.H - 104 - h, w, h}; g.fill(r, Col(0x16161b, .97f), 10); g.stroke(r, W.op(.14f), 10); st.zone("pnl", r, nullptr, nullptr, false); g.text(title, {r.x + 18, r.y + 13, w - 30, 22}, {13.5f, 700}, W.op(.7f)); float y = r.y + 42; g.clip(r);
        for (size_t i = 0; i < v.size() && y < r.b(); i++) { string id = "t" + std::to_string(i); Rect q{r.x + 6, y, w - 12, 36}; if (st.hot(id)) g.fill(q, W.op(.12f), 6); g.text(v[i].label, {q.x + 34, y + 7.5f, w - 52, 22}, {14.5f}, W); if (v[i].on) g.icon("check", {q.x + 10, y + 10, 16, 16}, th.accent); st.zone(id, q, v[i].run); y += 36; } g.unclip();
    }
    if (play.count && nextEp) {
        auto& n = play.t->eps[play.ep + 1]; float w = 360; Rect r{st.W - pad - w, st.H - 270, w, 150}; g.fill(r, Col(0x16161b, .97f), 12); st.zone("cnt", r, nullptr, nullptr, false); int sec = (int)((play.count - std::min(play.count, now) + 999) / 1000);
        g.text("Épisode suivant dans " + std::to_string(sec) + " s", {r.x + 20, r.y + 18, w, 20}, {13.5f, 700}, th.accent); g.text(std::to_string(n.number) + ". " + (n.name.empty() ? "Épisode " + std::to_string(n.number) : n.name), {r.x + 20, r.y + 42, w - 40, 28}, {19, 700, true}, W);
        float x = r.x + 20; x += button(st, "cnow", "Lire maintenant", "play", x, r.y + 90, 1, [this] { play.count = 0; playNext(); }) + 10; float cw = g.measure("Annuler", {14.5f, 500}).w + 32; g.stroke({x, r.y + 90, cw, 40}, W.op(st.hot("cno") ? .8f : .35f), th.rad); g.text("Annuler", {x + 16, r.y + 100, cw, 22}, {14.5f, 500}, W); st.zone("cno", {x, r.y + 90, cw, 40}, [this] { play.count = 0; });
    }
    if (now < play.flashEnd) { Font f{20, 700}; float w = g.measure(play.flash, f).w + 44; Rect r{(st.W - w) / 2, st.H * .4f, w, 48}; g.fill(r, Col(0x000000, .76f), 24); g.text(play.flash, {r.x, r.y + 10, w, 30}, {20, 700, false, 1, 1}, W); }
    if (auto z = st.at(st.mx, st.my); !st.keys) st.hover = z ? z->id : "";
}
string CFG_mpv(const string& k) { string n = "mpv_" + k; return CFG.contains(n) && CFG[n].is_string() ? CFG[n].get<string>() : ""; }
