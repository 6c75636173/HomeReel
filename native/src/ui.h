// Interface : tout est redessiné à la demande, rien ne tourne quand rien ne bouge.
#pragma once
#include "gfx.h"
#include "model.h"
#include "player.h"
#include <optional>

struct Theme { const char* id; const char* name; Col bg, panel, raised, line, ink, dim, accent, accentInk; float rad; const wchar_t* title; bool light; };
extern const vector<Theme> THEMES;

struct Zone { string id; Rect r; std::function<void()> click, right; std::function<void(float, float, bool)> drag; bool focus = true; };
struct Stage {                         // une surface de dessin et ce qui y est cliquable
    Gfx g; float W = 0, H = 0, scale = 1, mx = -1, my = -1, dt = 0;
    vector<Zone> zones; string hover, pressed, focus; bool keys = false, down = false;
    std::unordered_map<string, float> anims; bool moving = false;
    float anim(const string& id, float to, float speed = 12);
    bool hot(const string& id) const { return hover == id || (keys && focus == id); }
    void zone(const string& id, const Rect& r, std::function<void()> click, std::function<void()> right = nullptr, bool focusable = true);
    const Zone* at(float x, float y) const;
    const Zone* byId(const string& id) const;
    bool moveFocus(int dx, int dy);    // déplacement aux flèches
};
struct Field { string id; wstring text; size_t caret = 0; bool all = false, secret = false; string hint; std::function<void()> enter, change; string get() const { return utf8(text); } void set(const string& s) { text = wide(s); caret = text.size(); all = false; } };
struct Scroll { float cur = 0, to = 0, max = 0; };
struct MenuItem { string label; std::function<void()> run; bool on = false; };

struct App {
    Model m;
    Stage s, p;                        // fenêtre principale, commandes du lecteur
    HWND win = nullptr, video = nullptr;
    enum View { LOGIN, HOME, DETAIL, SETTINGS } view = LOGIN;
    int theme = 0; bool full = false;
    std::function<void()> redraw, redrawPlayer, layoutPlayer, toggleFull;   // fournis par la fenêtre
    std::function<string()> chooseFolder;

    void start(); void draw(); void drawPlayer(); void reload();
    void mouse(Stage& st, float x, float y); void press(Stage& st, bool right); void release(Stage& st);
    void wheel(float d, bool side); bool key(int vk, bool ctrl, bool shift, bool repeat); void chr(wchar_t c);
    bool playerKey(int vk, bool ctrl, bool repeat); void tick(); void back(); void onMpv(); void closing();
    const Theme& T() const { return THEMES[theme]; }
    bool playing() const { return play.on; }
    string toastText; ULONGLONG toastEnd = 0;
    void toast(const string& t);
    void ui(std::function<void()> f);  // à exécuter dans le fil de l'interface (depuis un autre fil)
    std::mutex qm; vector<std::function<void()>> queue; void runQueue();

    // état de l'accueil
    bool shows = false, unseen = false, mine = false; int sort = 0; string genre, badge; Field query, *field = nullptr;
    Scroll sc[4]; std::unordered_map<string, Scroll> rails;
    vector<TitleP> list; bool dirty = true;
    struct Saga { string name; int n; TitleP cover; }; vector<Saga> sagas; float sagaFrom = 0; void openSaga(const string& name); void closeSaga();
    void rebuild(); void setTab(bool tv); void setSort(int n);
    // fiche
    TitleP cur; int season = -1; long long ver = 0; bool more = false;
    void open(const TitleP& t); void go(View v);
    // lecture
    struct Play { bool on = false; TitleP t; int ep = -1; long long id = 0; ULONGLONG wake = 0, saved = 0, count = 0; double target = -1; ULONGLONG targetAt = 0; int panel = 0; string flash; ULONGLONG flashEnd = 0; double markA = -1; bool hideCount = false, dragging = false; } play;
    void start(const TitleP& t, int ep, long long id, bool fromZero = false); void stop(); void save(bool done = false); void nudge(double d); void flash(const string& t); void playNext(); void showControls();
    const Version* version(const TitleP& t, int ep, long long id) const;
    // fenêtres posées par-dessus
    vector<MenuItem> menu; float menuX = 0, menuY = 0; void popup(float x, float y, vector<MenuItem> items);
    struct Dialog { bool on = false; string title, text, ok; Field f; bool input = false; std::function<void(string)> done; vector<Found> found; bool busy = false; std::function<void(Found)> pick; string err; } dlg;
    void ask(const string& title, const string& text, const string& ok, std::function<void(string)> done, bool input = false, bool secret = false);
    void fix(const TitleP& t);
    vector<Profile> people; Field setKey, pinField; long long pinFor = 0; string note; vector<string> folders, clips; void openSettings(); void addFolder(bool clip); void saveFolders();
private:
    void header(); void home(); void detail(); void settings(); void login(); void overlay(); void bars();
    float button(Stage& st, const string& id, const string& label, const string& ic, float x, float y, int kind, std::function<void()> f, float h = 40);
    float chip(const string& id, const string& label, float x, float y, bool on, std::function<void()> f);
    void round(Stage& st, const string& id, const string& ic, float x, float y, float d, std::function<void()> f, Col c, bool bg = true);
    void card(const string& id, const TitleP& t, const Rect& r); void wide(const string& id, const string& img, const string& name, const string& sub, int pct, const Rect& r, std::function<void()> f, std::function<void()> right);
    void input(Field& f, const Rect& r, const string& ic = "", bool pill = false); void focusField(Field* f);
    void titleMenu(const TitleP& t, float x, float y); vector<MenuItem> cardActions(const TitleP& t);
    void apply(Scroll& c); void scrollBar(Scroll& c, float top);
    string dlgField;
};
extern App APP;
