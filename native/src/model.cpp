#include "model.h"
#include <algorithm>
#include <cmath>

json CFG;
static string CFG_BAD;

void loadCfg() {
    CFG = json::object();
    string p = BASE + "\\config.json", t = readFile(p);
    if (starts(t, "\xEF\xBB\xBF")) t = t.substr(3);
    if (t.empty()) return;
    auto odd = [](const json& j) {     // « \n », « \t » pris pour des caractères de contrôle au milieu d'un chemin
        for (auto k : {"folders", "video_folders"}) if (j.contains(k) && j[k].is_array()) for (auto& f : j[k]) if (f.is_string()) for (unsigned char c : f.get<string>()) if (c < 32) return true;
        return false;
    };
    json j = json::parse(t, nullptr, false);
    if (j.is_discarded() || !j.is_object() || odd(j)) {   // chemins Windows écrits avec un seul « \ »
        string r;
        for (size_t i = 0; i < t.size(); i++) { if (t[i] == '\\') { r += '/'; if (i + 1 < t.size() && t[i + 1] == '\\') i++; } else r += t[i]; }
        j = json::parse(r, nullptr, false);
    }
    if (j.is_discarded() || !j.is_object()) { logLine("config.json est illisible : réglages par défaut."); CFG_BAD = p; return; }
    CFG = j;
}
bool saveCfg() {
    string p = BASE + "\\config.json";
    if (!CFG_BAD.empty()) { MoveFileExW(wide(p).c_str(), wide(p + ".bak").c_str(), MOVEFILE_REPLACE_EXISTING); CFG_BAD.clear(); }
    return writeFile(p, CFG.dump(2));
}

void initDb() {
    Db d;
    d.exec("PRAGMA journal_mode=WAL");
    d.exec(R"(CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, kind TEXT, title TEXT, year INTEGER, overview TEXT, poster TEXT, backdrop TEXT, genres TEXT, vote REAL, tmdb_id INTEGER, locked INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, path TEXT UNIQUE, key TEXT, season INTEGER, episode INTEGER);
        CREATE TABLE IF NOT EXISTS episodes(key TEXT, season INTEGER, episode INTEGER, name TEXT, overview TEXT, still TEXT, PRIMARY KEY(key, season, episode));
        CREATE TABLE IF NOT EXISTS progress(item_id INTEGER PRIMARY KEY, pos REAL, dur REAL, seen INTEGER DEFAULT 0, updated TEXT);
        CREATE TABLE IF NOT EXISTS profiles(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, pin TEXT);
        CREATE TABLE IF NOT EXISTS watch(profile_id INTEGER, item_id INTEGER, pos REAL, dur REAL, seen INTEGER DEFAULT 0, updated TEXT, PRIMARY KEY(profile_id, item_id));
        CREATE TABLE IF NOT EXISTS item_probe(item_id INTEGER PRIMARY KEY, mtime REAL, size INTEGER, data TEXT);
        CREATE TABLE IF NOT EXISTS overrides(path TEXT PRIMARY KEY, kind TEXT);
        CREATE TABLE IF NOT EXISTS badges(id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS badge_items(badge_id INTEGER, key TEXT, PRIMARY KEY(badge_id, key));
        CREATE TABLE IF NOT EXISTS intros(key TEXT PRIMARY KEY, start REAL, end REAL);
        CREATE TABLE IF NOT EXISTS custom_art(key TEXT, kind TEXT, season INTEGER, episode INTEGER, file TEXT, PRIMARY KEY(key, kind, season, episode));
        CREATE TABLE IF NOT EXISTS video_cats(name TEXT PRIMARY KEY COLLATE NOCASE);
        CREATE TABLE IF NOT EXISTS video_cat(key TEXT PRIMARY KEY, category TEXT);
        CREATE TABLE IF NOT EXISTS dropped(profile_id INTEGER, key TEXT, at TEXT, PRIMARY KEY(profile_id, key));
        CREATE INDEX IF NOT EXISTS ix_items_key ON items(key, season, episode);
        CREATE INDEX IF NOT EXISTS ix_watch_item ON watch(item_id);
        CREATE INDEX IF NOT EXISTS ix_badge_items_key ON badge_items(key);
        CREATE INDEX IF NOT EXISTS ix_meta_kind ON meta(kind))");
    auto col = [&](const string& t, const string& def) {
        string name = def.substr(0, def.find(' '));
        Q q(d, "SELECT 1 FROM pragma_table_info(?) WHERE name=?");
        if (!q.bind(t).bind(name).next()) d.exec("ALTER TABLE " + t + " ADD COLUMN " + def);
    };
    for (auto x : {"orig TEXT", "collection TEXT", "actors TEXT", "director TEXT", "runtime INTEGER", "similar TEXT", "age INTEGER", "age_manual INTEGER"}) col("meta", x);
    for (auto x : {"size INTEGER", "mtime REAL"}) col("items", x);
    for (auto x : {"lang TEXT DEFAULT 'fre'", "role TEXT DEFAULT 'user'", "max_age INTEGER DEFAULT 10", "avatar TEXT", "color TEXT"}) col("profiles", x);
    d.exec("UPDATE items SET size=(SELECT size FROM item_probe p WHERE p.item_id=items.id), mtime=(SELECT mtime FROM item_probe p WHERE p.item_id=items.id) WHERE size IS NULL");
    d.exec("UPDATE profiles SET role='admin' WHERE id=(SELECT MIN(id) FROM profiles) AND NOT EXISTS (SELECT 1 FROM profiles WHERE role='admin')");
}

void backupDb() {
    string dir = BASE + "\\backups";
    CreateDirectoryW(wide(dir).c_str(), nullptr);
    SYSTEMTIME t; GetLocalTime(&t); char b[40];
    snprintf(b, 40, "homereel-%04d%02d%02d.db", t.wYear, t.wMonth, t.wDay);
    string dst = dir + "\\" + b;
    if (fileExists(dst)) return;
    Db s; sqlite3* o = nullptr;
    if (sqlite3_open(dst.c_str(), &o) == SQLITE_OK) if (auto k = sqlite3_backup_init(o, "main", s.h, "main")) { sqlite3_backup_step(k, -1); sqlite3_backup_finish(k); }
    sqlite3_close(o);
    vector<string> all;
    for (auto& e : listDir(dir)) if (starts(e.name, "homereel-2") && ends(e.name, ".db")) all.push_back(e.name);
    std::sort(all.begin(), all.end());
    int keep = std::max(1, CFG.value("backups_keep", 5));
    for (int i = 0; i + keep < (int)all.size(); i++) DeleteFileW(wide(dir + "\\" + all[i]).c_str());
}

int Title::pct() const {
    if (tv) return left && left < (int)eps.size() ? (int)std::lround(100.0 * (eps.size() - left) / eps.size()) : 0;
    const Version* b = nullptr;
    for (auto& x : v) if (!b || x.at > b->at) b = &x;
    return b && b->pos > 30 && !b->seen && b->dur > 0 ? std::min(100, (int)std::lround(b->pos / b->dur * 100)) : 0;
}

static string ageFilter(const Profile& p) { return p.role == "child" ? "COALESCE(m.age_manual, m.age, -1) BETWEEN 0 AND " + std::to_string(p.maxAge) : "1"; }

void Model::load() {
    Db d;
    string where = "m.kind IN ('movie','tv') AND " + ageFilter(me);
    std::unordered_map<string, TitleP> all;
    std::unordered_map<string, string> art;
    { Q q(d, "SELECT key, kind, season, episode, file FROM custom_art"); while (q.next()) art[q.str(0) + "|" + q.str(1) + "|" + q.str(2) + "|" + q.str(3)] = "custom\\" + q.str(4); }
    auto mine = [&](const string& k, const string& kind, int s, int e, const string& other) {
        auto it = art.find(k + "|" + kind + "|" + std::to_string(s) + "|" + std::to_string(e));
        return it != art.end() ? it->second : other.empty() ? "" : "cache\\" + other;
    };
    {
        Q q(d, "SELECT m.key,kind,title,year,overview,poster,backdrop,genres,vote,tmdb_id,orig,collection,actors,director,runtime,similar,age,age_manual FROM meta m WHERE " + where);
        while (q.next()) {
            auto t = std::make_shared<Title>();
            t->key = q.str(0); t->tv = q.str(1) == "tv"; t->title = q.str(2); t->year = (int)q.num(3); t->overview = q.str(4);
            t->poster = mine(t->key, "poster", 0, 0, q.str(5)); t->backdrop = mine(t->key, "backdrop", 0, 0, q.str(6));
            t->genres = q.str(7); t->vote = q.real(8); t->tmdb = q.num(9); t->orig = q.str(10); t->collection = q.str(11);
            t->actors = q.str(12); t->director = q.str(13); t->runtime = (int)q.num(14); t->similar = q.str(15);
            t->age = !q.null(17) ? (int)q.num(17) : q.null(16) ? -1 : (int)q.num(16);
            all[t->key] = t;
        }
    }
    { Q q(d, "SELECT b.name, i.key FROM badges b JOIN badge_items i ON i.badge_id=b.id ORDER BY b.name"); while (q.next()) if (auto it = all.find(q.str(1)); it != all.end()) it->second->badges.push_back(q.str(0)); }
    { Q q(d, "SELECT key,start,end FROM intros"); while (q.next()) if (auto it = all.find(q.str(0)); it != all.end()) { it->second->introA = q.real(1); it->second->introB = q.real(2); } }
    std::unordered_map<string, std::array<string, 3>> names;
    { Q q(d, "SELECT key,season,episode,name,overview,still FROM episodes"); while (q.next()) if (all.count(q.str(0))) names[q.str(0) + "|" + q.str(1) + "|" + q.str(2)] = {q.str(3), q.str(4), q.str(5)}; }
    std::unordered_map<string, string> files;
    {
        Q q(d, "SELECT i.id,i.path,i.key,i.season,i.episode,w.pos,w.dur,w.seen,w.updated,p.data FROM items i JOIN meta m ON m.key=i.key LEFT JOIN watch w ON w.item_id=i.id AND w.profile_id=? LEFT JOIN item_probe p ON p.item_id=i.id WHERE " + where + " ORDER BY i.season, i.episode, i.path");
        q.bind(me.id);
        while (q.next()) {
            auto it = all.find(q.str(2));
            if (it == all.end()) continue;
            Title& t = *it->second; Version v;
            v.id = q.num(0); v.path = q.str(1); v.pos = q.real(5); v.dur = q.real(6); v.seen = q.num(7) != 0; v.at = q.str(8);
            string low = lower(v.path), b = baseName(v.path);
            v.extOnly = ends(low, ".iso") || ends(low, "video_ts");
            v.label = lower(b) == "video_ts" ? baseName(parentDir(v.path)) : b;
            files[t.key] += " " + v.label;
            t.added = std::max(t.added, v.id);
            string pr = q.str(9);      // pistes déjà analysées par la version Python : langues disponibles
            if (!pr.empty()) { json j = json::parse(pr, nullptr, false); if (j.is_object() && j.contains("audio")) { if (v.dur <= 0) v.dur = j.value("dur", 0.0); for (auto& a : j["audio"]) { string c = a.value("code", ""); if (!c.empty() && std::find(t.langs.begin(), t.langs.end(), c) == t.langs.end()) t.langs.push_back(c); } } }
            if (!t.tv) { t.v.push_back(v); continue; }
            int s = (int)q.num(3), e = (int)q.num(4);
            if (!t.eps.empty() && t.eps.back().season == s && t.eps.back().number == e) { t.eps.back().v.push_back(v); continue; }
            Episode x; x.season = s; x.number = e; x.v.push_back(v);
            string still;
            if (auto n = names.find(t.key + "|" + std::to_string(s) + "|" + std::to_string(e)); n != names.end()) { x.name = n->second[0]; x.overview = n->second[1]; still = n->second[2]; }
            x.still = mine(t.key, "still", s, e, still);
            t.eps.push_back(std::move(x));
        }
    }
    std::unordered_map<string, string> dropped;
    { Q q(d, "SELECT key, at FROM dropped WHERE profile_id=?"); q.bind(me.id); while (q.next()) dropped[q.str(0)] = q.str(1); }
    movies.clear(); shows.clear(); cont.clear();
    for (auto& [k, t] : all) {
        if (t->v.empty() && t->eps.empty()) continue;
        t->hay = norm(t->title + " " + t->orig + " " + t->collection + " " + join(t->badges, " ") + " " + t->actors + " " + t->director + files[k]);
        Resume r; r.t = t;
        if (!t->tv) {
            const Version* b = &t->v[0];
            for (auto& v : t->v) { t->seen |= v.seen; if (v.at > b->at) b = &v; }
            if (b->pos > 30 && !b->seen) { r.id = b->id; r.pos = b->pos; r.dur = b->dur; r.at = b->at; }
            movies.push_back(t);
        } else {
            int last = -1; string at;
            for (int i = 0; i < (int)t->eps.size(); i++) { auto& e = t->eps[i]; for (auto& v : e.v) { e.seen |= v.seen; if (v.at > at) { at = v.at; last = i; } } t->left += !e.seen; }
            t->seen = !t->left;
            if (last >= 0) {
                auto& e = t->eps[last];
                const Version* b = &e.v[0];
                for (auto& v : e.v) if (v.at > b->at) b = &v;
                r.at = at;
                if (b->pos > 30 && !b->seen) { r.ep = last; r.id = b->id; r.pos = b->pos; r.dur = b->dur; }
                else if (e.seen) for (int i = last + 1; i < (int)t->eps.size(); i++) if (!t->eps[i].seen) { r.ep = i; r.id = t->eps[i].v[0].id; r.next = true; break; }
                if (!r.id && !e.seen) { r.ep = last; r.id = b->id; r.next = true; }   // à peine commencé : il reste l'épisode à suivre
            }
            shows.push_back(t);
        }
        if (r.id && r.at > dropped[k]) cont.push_back(r);
    }
    auto byName = [](const TitleP& a, const TitleP& b) { return compareNoCase(a->title, b->title) < 0; };
    std::sort(movies.begin(), movies.end(), byName); std::sort(shows.begin(), shows.end(), byName);
    std::sort(cont.begin(), cont.end(), [](auto& a, auto& b) { return a.at > b.at; });
    if (cont.size() > 20) cont.resize(20);
}
TitleP Model::find(const string& key) const { for (auto* l : {&movies, &shows}) for (auto& t : *l) if (t->key == key) return t; return nullptr; }

vector<Profile> Model::profiles() {
    vector<Profile> v; Db d;
    Q q(d, "SELECT id,name,pin,lang,role,max_age,color,avatar FROM profiles ORDER BY id");
    while (q.next()) { Profile p; p.id = q.num(0); p.name = q.str(1); p.pin = q.str(2); if (!q.null(3)) p.lang = q.str(3); if (!q.null(4)) p.role = q.str(4); p.maxAge = (int)q.num(5); p.color = q.str(6); p.avatar = q.str(7); v.push_back(p); }
    return v;
}
bool Model::login(const Profile& p, const string& pin) {
    if (!p.pin.empty() && pbkdf2(pin, p.pin.substr(0, p.pin.find('$'))) != p.pin) return false;
    me = p; load();
    return true;
}
string Model::createProfile(const string& n, const string& pin) {
    string name = trim(n);
    if (name.empty()) return "Il faut un nom.";
    Db d; bool first;
    { Q q(d, "SELECT 1 FROM profiles"); first = !q.next(); }
    { Q q(d, "SELECT 1 FROM profiles WHERE name=?"); if (q.bind(name).next()) return "Ce nom existe déjà."; }
    if (pin.empty()) d.run("INSERT INTO profiles(name,pin,role,lang) VALUES(?,NULL,?,'fre')", name, first ? "admin" : "user");
    else d.run("INSERT INTO profiles(name,pin,role,lang) VALUES(?,?,?,'fre')", name, pbkdf2(pin, randomHex(8)), first ? "admin" : "user");
    if (first) d.run("INSERT OR IGNORE INTO watch SELECT ?, item_id, pos, dur, seen, updated FROM progress", sqlite3_last_insert_rowid(d.h));
    return "";
}
void Model::saveProgress(long long id, double pos, double dur, bool seen) {
    seen = seen || (dur > 0 && pos / dur > .92);
    Db d;
    d.run("INSERT INTO watch VALUES(?,?,?,?,?,datetime('now')) ON CONFLICT(profile_id, item_id) DO UPDATE SET pos=excluded.pos, dur=excluded.dur, seen=MAX(watch.seen, excluded.seen), updated=excluded.updated", me.id, id, seen ? 0.0 : pos, dur, (int)seen);
}
void Model::setSeen(const vector<long long>& ids, bool seen) {
    Db d; Tx t(d);
    for (auto i : ids) d.run("INSERT INTO watch VALUES(?,?,0,0,?,datetime('now')) ON CONFLICT(profile_id, item_id) DO UPDATE SET seen=excluded.seen, pos=0, updated=excluded.updated", me.id, i, (int)seen);
    t.commit();
}
void Model::drop(const string& key) { Db d; d.run("INSERT OR REPLACE INTO dropped VALUES(?,?,datetime('now'))", me.id, key); }
void Model::setLang(const string& l) { me.lang = l; Db d; d.run("UPDATE profiles SET lang=? WHERE id=?", l, me.id); }
void Model::setIntro(const string& key, double a, double b) { Db d; if (b > a) d.run("INSERT OR REPLACE INTO intros VALUES(?,?,?)", key, a, b); else d.run("DELETE FROM intros WHERE key=?", key); }
void Model::addBadge(const string& key, const string& name) {
    Db d; d.run("INSERT OR IGNORE INTO badges(name) VALUES(?)", name);
    d.run("INSERT OR IGNORE INTO badge_items SELECT id, ? FROM badges WHERE name=?", key, name);
}
void Model::removeBadge(const string& key, const string& name) {
    Db d; d.run("DELETE FROM badge_items WHERE key=? AND badge_id=(SELECT id FROM badges WHERE name=?)", key, name);
    d.exec("DELETE FROM badges WHERE id NOT IN (SELECT badge_id FROM badge_items)");
}
