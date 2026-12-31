#include "player.h"
#include "../vendor/mpv/client.h"
#include <cmath>

Player MPV;
#define FNS(X) X(create) X(initialize) X(terminate_destroy) X(set_option_string) X(set_property_async) X(command_async) X(observe_property) X(wait_event) X(set_wakeup_callback) X(error_string) X(request_log_messages)
static struct { HMODULE dll = nullptr;
#define X(n) decltype(&mpv_##n) n = nullptr;
    FNS(X)
#undef X
} F;
static bool loadLib() {
    if (F.dll) return true;
    wchar_t p[MAX_PATH]; GetModuleFileNameW(nullptr, p, MAX_PATH);
    wstring d = wide(parentDir(utf8(p)) + "\\libmpv-2.dll");
    HMODULE m = LoadLibraryExW(d.c_str(), nullptr, LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR | LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!m) { logLine("libmpv-2.dll : erreur " + std::to_string(GetLastError())); return false; }
    bool ok = true;
#define X(n) F.n = (decltype(F.n))(void*)GetProcAddress(m, "mpv_" #n); ok &= F.n != nullptr;
    FNS(X)
#undef X
    if (ok) F.dll = m;
    return ok;
}

string normLang(const string& c) {
    static const std::map<string, string> A = {{"fr", "fre"}, {"fra", "fre"}, {"en", "eng"}, {"de", "ger"}, {"deu", "ger"}, {"es", "spa"}, {"it", "ita"}, {"ja", "jpn"}, {"pt", "por"}, {"ru", "rus"}, {"ko", "kor"}, {"zh", "chi"}, {"zho", "chi"}, {"ar", "ara"}, {"nl", "dut"}, {"nld", "dut"}};
    string s = lower(c); if (size_t i = s.find('-'); i != string::npos) s = s.substr(0, i);
    if (s == "und") return "";
    static const std::set<string> WORDS = {"french", "vf", "vff", "vfq", "francais"};
    if (WORDS.count(s)) return "fre";
    auto it = A.find(s); return it == A.end() ? s : it->second;
}
string langName(const string& c) {
    static const std::map<string, string> N = {{"fre", "Français"}, {"eng", "Anglais"}, {"spa", "Espagnol"}, {"ger", "Allemand"}, {"ita", "Italien"}, {"jpn", "Japonais"}, {"por", "Portugais"}, {"rus", "Russe"}, {"kor", "Coréen"}, {"chi", "Chinois"}, {"ara", "Arabe"}, {"dut", "Néerlandais"}};
    auto it = N.find(c); return it == N.end() ? c : it->second;
}
string Track::label() const {
    string n = langName(lang); if (n.empty()) n = type == 's' ? "Sous-titres " + std::to_string(id) : "Piste " + std::to_string(id);
    if (!title.empty() && norm(title) != norm(n)) n += " · " + title;
    if (forced) n += " (forcé)";
    if (type == 'a' && !codec.empty()) { string c = codec; for (auto& x : c) x = (char)toupper(x); n += " · " + c; }
    return n;
}

bool Player::open(HWND host, const string& path, double start, const string& lang, const vector<string>& subs, std::function<void()> wake) {
    subPos = 100;
    close();
    error.clear(); tracks.clear(); chapters.clear();
    if (!loadLib()) { error = "Le lecteur (libmpv-2.dll) manque à côté de HomeReel.exe."; return false; }
    auto m = F.create(); if (!m) { error = "Le lecteur n’a pas pu démarrer."; return false; }
    h = m;
    auto o = [&](const char* k, const string& v) { int e = F.set_option_string(m, k, v.c_str()); if (e < 0) logLine(string("mpv ") + k + " : " + F.error_string(e)); };
    o("wid", std::to_string((long long)(intptr_t)host));
    for (auto [k, v] : std::initializer_list<std::pair<const char*, const char*>>{{"config", "no"}, {"osc", "no"}, {"osd-level", "0"}, {"input-default-bindings", "no"}, {"input-vo-keyboard", "no"}, {"input-cursor", "no"}, {"load-scripts", "no"},
        {"ytdl", "no"}, {"keep-open", "yes"}, {"idle", "yes"}, {"hwdec", "auto-safe"}, {"demuxer-max-bytes", "48MiB"}, {"demuxer-max-back-bytes", "16MiB"}, {"demuxer-readahead-secs", "20"}, {"sub-auto", "exact"}, {"sub-codepage", "cp1252"},
        {"screenshot-directory", ""}, {"audio-client-name", "HomeReel"}, {"cursor-autohide", "no"}, {"sub-font", "Segoe UI"}, {"sub-margin-y", "40"}, {"sub-border-size", "2.4"}}) o(k, v);
    if (string v = CFG_mpv("vo"); !v.empty()) o("vo", v);
    if (string v = CFG_mpv("ao"); !v.empty()) o("ao", v);
    if (string v = CFG_mpv("sub-fonts-dir"); !v.empty()) o("sub-fonts-dir", v);
    o("sub-scale", CFG_mpv("sub-scale").empty() ? "1" : CFG_mpv("sub-scale"));
    { char b[32]; snprintf(b, 32, "%.0f", volume); o("volume", b); snprintf(b, 32, "%.2f", speed); o("speed", b); }
    if (muted) o("mute", "yes");
    if (start > 0) { char b[32]; snprintf(b, 32, "%.2f", start); o("start", b); }
    F.request_log_messages(m, CFG_mpv("log").empty() ? "error" : CFG_mpv("log").c_str());
    if (int e = F.initialize(m); e < 0) { error = string("Le lecteur n’a pas pu démarrer : ") + F.error_string(e); F.terminate_destroy(m); h = nullptr; return false; }
    for (auto [i, n, f] : std::initializer_list<std::tuple<int, const char*, mpv_format>>{{1, "time-pos", MPV_FORMAT_DOUBLE}, {2, "duration", MPV_FORMAT_DOUBLE}, {3, "pause", MPV_FORMAT_FLAG}, {4, "eof-reached", MPV_FORMAT_FLAG}, {5, "core-idle", MPV_FORMAT_FLAG},
        {6, "volume", MPV_FORMAT_DOUBLE}, {7, "mute", MPV_FORMAT_FLAG}, {8, "speed", MPV_FORMAT_DOUBLE}, {9, "track-list", MPV_FORMAT_NODE}, {12, "chapter-list", MPV_FORMAT_NODE}, {10, "seeking", MPV_FORMAT_FLAG}, {11, "hwdec-current", MPV_FORMAT_STRING}}) F.observe_property(m, i, n, f);
    static std::function<void()> cb; cb = wake;
    F.set_wakeup_callback(m, [](void*) { if (cb) cb(); }, nullptr);
    want = lang; startAt = start; pos = start; dur = 0; picked = false; loaded = eof = paused = false; busy = true; active = true;
    string low = lower(path), url = path;
    if (ends(low, "video_ts") || ends(low, ".iso")) { F.set_option_string(m, "dvd-device", path.c_str()); url = "dvd://"; }
    const char* cmd[] = {"loadfile", url.c_str(), nullptr};
    F.command_async(m, 0, cmd);
    for (auto& s : subs) { const char* c[] = {"sub-add", s.c_str(), "auto", nullptr}; F.command_async(m, 0, c); }
    return true;
}
void Player::close() {                 // mpv ferme sa fenêtre, enfant de la nôtre : il faut continuer à répondre à Windows pendant ce temps
    if (h) {
        auto m = (mpv_handle*)h; h = nullptr;
        F.set_wakeup_callback(m, nullptr, nullptr);
        HANDLE w = CreateEventW(nullptr, TRUE, FALSE, nullptr); std::thread t([m, w] { F.terminate_destroy(m); SetEvent(w); });
        for (ULONGLONG end = GetTickCount64() + 8000; GetTickCount64() < end;) {
            if (MsgWaitForMultipleObjects(1, &w, FALSE, 200, QS_SENDMESSAGE) == WAIT_OBJECT_0) break;
            MSG q; PeekMessageW(&q, nullptr, 0, 0, PM_NOREMOVE | PM_QS_SENDMESSAGE);
        }
        t.detach();
    }
    active = loaded = false;
}

static mpv_node* field(mpv_node& n, const char* k) { if (n.format == MPV_FORMAT_NODE_MAP) for (int i = 0; i < n.u.list->num; i++) if (!strcmp(n.u.list->keys[i], k)) return &n.u.list->values[i]; return nullptr; }
static string fs(mpv_node& n, const char* k) { auto f = field(n, k); return f && f->format == MPV_FORMAT_STRING ? f->u.string : ""; }
static bool fb(mpv_node& n, const char* k) { auto f = field(n, k); return f && f->format == MPV_FORMAT_FLAG && f->u.flag; }
void Player::readTracks(void* data) {
    auto& n = *(mpv_node*)data; tracks.clear();
    if (n.format == MPV_FORMAT_NODE_ARRAY) for (int i = 0; i < n.u.list->num; i++) {
        auto& x = n.u.list->values[i]; Track t; string ty = fs(x, "type");
        if (ty == "video") continue;
        t.type = ty == "sub" ? 's' : 'a'; if (auto f = field(x, "id")) t.id = (int)f->u.int64;
        t.lang = normLang(fs(x, "lang")); t.title = fs(x, "title"); t.codec = fs(x, "codec"); t.sel = fb(x, "selected"); t.ext = fb(x, "external"); t.forced = fb(x, "forced"); t.def = fb(x, "default");
        if (t.ext) { string f = stemOf(fs(x, "external-filename")); if (size_t k = f.rfind('.'); t.lang.empty() && k != string::npos) t.lang = normLang(f.substr(k + 1)); if (t.title.find('.') != string::npos || t.title == t.lang || normLang(t.title) == t.lang) t.title.clear(); }
        tracks.push_back(t);
    }
}
void Player::pick() {                  // piste dans la langue du profil, sinon sous-titres dans cette langue
    if (picked || GetTickCount64() > loadedAt + 1200) { picked = true; return; }   // les sous-titres externes arrivent un peu après le film ; ensuite, le choix est à l'utilisateur
    const Track *a = nullptr, *s = nullptr, *forced = nullptr; bool any = false;
    for (auto& t : tracks) { if (t.type == 'a') { any = true; if (!a && t.lang == want) a = &t; } else if (t.lang == want) { if (t.forced) { if (!forced) forced = &t; } else if (!s || (s->title.size() > t.title.size() && !t.ext)) s = &t; } }
    if (a && !a->sel) choose('a', a->id);
    const Track* sub = a ? forced : any ? s : nullptr;
    bool now = false; for (auto& t : tracks) now |= t.type == 's' && t.sel;
    if (sub ? !sub->sel : now) choose('s', sub ? sub->id : 0);
}
bool Player::poll() {
    bool draw = false;
    while (h) {
        mpv_event* e = F.wait_event((mpv_handle*)h, 0);
        if (e->event_id == MPV_EVENT_NONE) break;
        if (e->event_id == MPV_EVENT_FILE_LOADED) { loaded = true; loadedAt = GetTickCount64(); pick(); draw = true; }
        else if (e->event_id == MPV_EVENT_END_FILE) { auto x = (mpv_event_end_file*)e->data; if (x->reason == MPV_END_FILE_REASON_ERROR) { error = "Ce fichier ne peut pas être lu (" + string(F.error_string(x->error)) + ")."; busy = false; logLine(error); draw = true; } }
        else if (e->event_id == MPV_EVENT_LOG_MESSAGE) { auto x = (mpv_event_log_message*)e->data; static int n = 0; if (n++ < 4000) logLine(string("mpv [") + x->prefix + "] " + trim(x->text)); }
        else if (e->event_id == MPV_EVENT_PROPERTY_CHANGE) {
            auto p = (mpv_event_property*)e->data; draw = true;
            auto D = [&](double& v) { if (p->format == MPV_FORMAT_DOUBLE) v = *(double*)p->data; };
            auto B = [&](bool& v) { if (p->format == MPV_FORMAT_FLAG) v = *(int*)p->data; };
            switch (e->reply_userdata) {
                case 1: if (loaded) D(pos); break; case 2: D(dur); break; case 3: B(paused); break; case 4: { bool x = false; B(x); eof = x; break; }
                case 5: { bool idle = false; B(idle); busy = idle && !paused && !eof; break; } case 6: D(volume); break; case 7: B(muted); break; case 8: D(speed); break;
                case 9: if (p->format == MPV_FORMAT_NODE) { readTracks(p->data); if (loaded) pick(); } break;
                case 11: if (p->format == MPV_FORMAT_STRING) hw = *(char**)p->data; break;
                case 12: if (p->format == MPV_FORMAT_NODE) { auto& n = *(mpv_node*)p->data; chapters.clear(); if (n.format == MPV_FORMAT_NODE_ARRAY) for (int i = 0; i < n.u.list->num; i++) { Chapter c; c.name = fs(n.u.list->values[i], "title"); if (auto f = field(n.u.list->values[i], "time")) c.t = f->format == MPV_FORMAT_DOUBLE ? f->u.double_ : 0; chapters.push_back(c); } } break;
            }
        }
    }
    return draw;
}
void Player::option(const char* k, const string& v) { if (h) { const char* c = v.c_str(); F.set_property_async((mpv_handle*)h, 0, k, MPV_FORMAT_STRING, &c); } }   // jamais d'attente dans le fil de l'interface
void Player::liftSubs(int v) { if (v != subPos) { subPos = v; option("sub-pos", std::to_string(v)); } }
void Player::toggle() { if (eof) { seek(0); eof = false; option("pause", "no"); return; } option("pause", paused ? "no" : "yes"); }
void Player::seek(double t) { if (!h) return; pos = std::max(0.0, dur > 0 ? std::min(t, dur - .5) : t); char b[32]; snprintf(b, 32, "%.2f", pos); const char* c[] = {"seek", b, "absolute", nullptr}; F.command_async((mpv_handle*)h, 0, c); }
void Player::setVolume(double v) { volume = std::max(0.0, std::min(100.0, v)); char b[16]; snprintf(b, 16, "%.0f", volume); option("volume", b); if (muted && v > 0) setMute(false); }
void Player::setMute(bool m) { muted = m; option("mute", m ? "yes" : "no"); }
void Player::setSpeed(double s) { speed = s; char b[16]; snprintf(b, 16, "%.2f", s); option("speed", b); }
void Player::select(char t, int id) { picked = true; choose(t, id); }
void Player::choose(char t, int id) { option(t == 'a' ? "aid" : "sid", id ? std::to_string(id) : "no"); for (auto& x : tracks) if (x.type == t) x.sel = x.id == id; }
