// Analyse des dossiers et fiches TMDB. Écrit dans la même base et avec les mêmes règles que la version Python.
#include "model.h"
#include <algorithm>
#include <cmath>
#include <regex>

ScanStatus SCAN;
static std::atomic<bool> STOP{false}, AGAIN{false};
static std::thread WORKER;

static const std::set<string> EXT = {".mkv", ".mp4", ".avi", ".m4v", ".mov", ".webm", ".wmv", ".iso", ".mpg", ".mpeg", ".ts", ".m2ts", ".mts", ".flv", ".divx", ".ogv", ".3gp"};
using std::regex; using std::smatch;
static const auto IC = regex::icase | regex::optimize;

// ---------- noms de fichiers ----------
static string clean(string s) {        // points et tirets bas → espaces, crochets retirés
    s = std::regex_replace(s, regex(R"(\[[^\]]*\]|\{[^}]*\})"), " ");
    if (s.find(' ') == string::npos || s.find('.') < s.find(' ')) for (auto& c : s) if (c == '.') c = ' ';
    for (auto& c : s) if (c == '_') c = ' ';
    s = std::regex_replace(s, regex(R"(\s+)"), " ");
    size_t a = s.find_first_not_of(" -.,("), b = s.find_last_not_of(" -.,([");
    return a == string::npos ? "" : s.substr(a, b - a + 1);
}
static const regex TAGS(R"((^|[ ._\-\[(])(2160p|1080[pi]|720p|576p|480p|4k|uhd|hdr10?|dolby|blu-?ray|b[dr]rip|dvd-?rip|dvdscr|dvd ?[59r]?|hd-?rip|hdtv|hdlight|web-?dl|web-?rip|web|remux|x26[45]|h\.?26[45]|hevc|avc|xvid|divx|10bit|aac|ac3|e-?ac3|dts|truehd|atmos|multi|vostfr|vost|truefrench|french|vff|vfq|vf2?|vo|subfrench|fastsub|proper|repack|extended|unrated|uncut|director'?s cut|version longue|remastered|cd[12]|integrale?)(?=$|[ ._\-\])]))", IC);
static string cutTags(const string& s) { smatch m; return std::regex_search(s, m, TAGS) && m.position(0) > 0 ? s.substr(0, m.position(0)) : s; }
static string yearOut(string s, int& year) {   // « Titre (1999) » → Titre, 1999
    static const regex Y(R"([ ._\-(\[](19[2-9]\d|20[0-4]\d)(?=$|[ ._\-)\]]))");
    std::sregex_iterator it(s.begin(), s.end(), Y), end; size_t at = string::npos;
    for (; it != end; ++it) { bool par = s[it->position(0)] == '(' || s[it->position(0)] == '['; if (it->position(0) > 0 && (at == string::npos || par || true)) { at = it->position(0); year = std::stoi((*it)[1]); if (par) break; } }
    return at == string::npos ? s : s.substr(0, at);
}
static const regex SDIR(R"(^(saison|season|s|série|serie|livre|partie)[ ._\-]*(\d{1,2})\b.*$)", IC), SPEC(R"(^(specials?|bonus|hors[ -]?s[ée]rie|oav|ova)s?$)", IC);
Parsed identify(const string& rel, const string& root, const string& forced) {
    vector<string> dirs;
    { string r = rel; for (auto& c : r) if (c == '/') c = '\\'; dirs = split(r, "\\"); }
    string file = dirs.back(); dirs.pop_back();
    if (size_t i = file.rfind('.'); i != string::npos && EXT.count(lower(file.substr(i)))) file = file.substr(0, i);
    static const regex SE(R"((^|[^a-z0-9])s(\d{1,2})[ ._\-]*e(?:p)?[ ._\-]?(\d{1,4}))", IC), X(R"((^|[^a-z0-9])(\d{1,2})x(\d{2,3})(?![0-9a-z]))", IC),
        SEW(R"((saison|season)[ ._\-]*(\d{1,2}).*?(?:épisode|episode|ep|e)[ ._\-]*(\d{1,4}))", IC), EP(R"((^|[ ._\-\[(])(?:épisode|episode|ep|e)[ ._\-]*(\d{1,4})(?![0-9a-z]))", IC),
        LEAD(R"(^[ ._\-]*(\d{1,3})(?=$|[ ._\-]))"), TAIL(R"([ ._]-[ ._]*(\d{1,3})(?=$|[ ._\-\[(v]))", IC), HINT(R"((s[eé]ries?|saisons?|seasons?|\btv\b))", IC), NUM(R"((\d{1,3})\s*$)");
    int season = -1, ep = -1, year = 0; string before; smatch m; bool strong = false;
    for (auto& d : dirs) { if (std::regex_match(d, m, SDIR)) season = std::stoi(m[2]); else if (std::regex_match(d, SPEC)) season = 0; }
    int dirSeason = season;
    string hintText = root; for (auto& d : dirs) hintText += "/" + d;
    bool hinted = std::regex_search(hintText, HINT) || dirSeason >= 0;
    if (std::regex_search(file, m, SE) || std::regex_search(file, m, X)) { season = std::stoi(m[2]); ep = std::stoi(m[3]); before = m.prefix(); strong = true; }
    else if (std::regex_search(file, m, SEW)) { season = std::stoi(m[2]); ep = std::stoi(m[3]); before = m.prefix(); strong = true; }
    else if ((hinted || forced == "tv") && forced != "movie") {
        if (std::regex_search(file, m, EP)) { ep = std::stoi(m[2]); before = m.prefix(); }
        else if (std::regex_search(file, m, TAIL)) { ep = std::stoi(m[1]); before = m.prefix(); }
        else if (std::regex_search(file, m, LEAD)) { ep = std::stoi(m[1]); }
        else if (dirSeason >= 0) { string c = clean(cutTags(file)); if (std::regex_search(c, m, NUM)) { ep = std::stoi(m[1]); before = m.prefix(); } }
    }
    bool tv = forced == "tv" || (forced != "movie" && ep >= 0 && (strong || hinted));
    Parsed p;
    if (tv) {
        string t = clean(yearOut(cutTags(before), year));
        // nom de fichier sans titre (« 01.mkv », « S01E01.mkv ») : on prend le dossier de la série
        if (t.empty() || std::regex_match(t, SDIR)) for (int i = (int)dirs.size() - 1; i >= 0; i--) if (!std::regex_match(dirs[i], SDIR) && !std::regex_match(dirs[i], SPEC)) { t = clean(yearOut(cutTags(std::regex_replace(dirs[i], regex(R"([ ._\-]+(saison|season|s)[ ._\-]*\d{1,2}\b.*$)", IC), "")), year)); break; }
        if (t.empty()) t = clean(file);
        p.kind = "tv"; p.title = t; p.season = season >= 0 ? season : 1; p.episode = ep >= 0 ? ep : 1; p.year = 0;
        p.key = "tv:" + lower(t) + ":";
        return p;
    }
    string s = file, t = clean(cutTags(yearOut(s, year)));
    static const regex POOR(R"(^(film|movie|video|vts[ _]\d.*|cd ?\d|disc ?\d|\d{1,2})?$)", IC);
    if (std::regex_match(t, POOR) && !dirs.empty()) { int y2 = 0; string u = clean(cutTags(yearOut(dirs.back(), y2))); if (!u.empty()) { t = u; if (y2) year = y2; } }
    if (!year && !dirs.empty()) { int y2 = 0; string u = clean(cutTags(yearOut(dirs.back(), y2))); if (y2 && norm(u) == norm(t)) year = y2; }
    if (t.empty()) t = file;
    p.kind = "movie"; p.title = t; p.year = year;
    p.key = "movie:" + lower(t) + ":" + (year ? std::to_string(year) : "");
    return p;
}

// ---------- dossiers ----------
struct File { string rel, root; long long size = 0; double mtime = 0; };
static void walk(const string& root, const string& dir, const string& rel, const string& rootName, const vector<string>& vids, std::map<string, File>& out, int depth = 0) {
    if (STOP || depth > 24) return;
    for (auto& e : listDir(dir)) {
        string p = dir + (dir.back() == '\\' ? "" : "\\") + e.name, r = rel.empty() ? e.name : rel + "\\" + e.name;
        if (e.dir) {
            bool skip = false;
            for (auto& v : vids) skip |= under(p, v);
            if (skip) continue;
            if (lower(e.name) == "video_ts") { File f; f.rel = rel.empty() ? baseName(dir) : rel; f.root = rootName; statFile(p, f.size, f.mtime); out[p] = f; continue; }   // DVD non converti
            walk(root, p, r, rootName, vids, out, depth + 1);
        } else {
            string x = extOf(e.name);
            if (!EXT.count(x)) continue;
            File f; f.rel = r; f.root = rootName;
            if (!statFile(p, f.size, f.mtime)) continue;
            if ((x == ".ts" || x == ".mts") && f.size < 50 << 20) continue;   // souvent du code TypeScript
            out[p] = f;
        }
    }
}
struct Row { long long id; string path, key; long long size; double mtime; bool sized; };

static bool scanFiles() {
    vector<string> roots, vids, gone;
    for (auto& f : CFG.value("folders", json::array())) if (f.is_string()) roots.push_back(normPath(f.get<string>()));
    for (auto& f : CFG.value("video_folders", json::array())) if (f.is_string()) vids.push_back(normPath(f.get<string>()));
    std::map<string, File> found;
    auto clipRoot = [&](const string& p) -> const string* { for (auto& v : vids) if (under(p, v)) return &v; return nullptr; };   // dossier de l'onglet Vidéos : jamais des films, même s'il est dans les deux listes
    for (auto& r : roots) { if (clipRoot(r)) continue; if (dirExists(r)) walk(r, r, "", baseName(r), vids, found); else gone.push_back(r); }
    if (STOP) return false;
    Db d; Tx tx(d); bool changed = false;
    std::map<string, Row> rows; std::map<string, string> over;
    { Q q(d, "SELECT i.id,i.path,i.key,i.size,i.mtime FROM items i LEFT JOIN meta m ON m.key=i.key WHERE COALESCE(m.kind,'')!='video'"); while (q.next()) rows[q.str(1)] = {q.num(0), q.str(1), q.str(2), q.num(3), q.real(4), !q.null(3)}; }
    std::map<string, long long> videos;
    { Q q(d, "SELECT i.path, i.id FROM items i JOIN meta m ON m.key=i.key WHERE m.kind='video'"); while (q.next()) videos[q.str(0)] = q.num(1); }
    for (auto it = rows.begin(); it != rows.end();) {   // pris pour des films avant que leur dossier soit réservé aux vidéos : ils changent d'onglet et gardent leur progression
        const string* v = clipRoot(it->first);
        if (!v) { ++it; continue; }
        const string& p = it->first; string rel = p.substr(std::min(p.size(), v->size() + (v->back() != '\\'))), t = baseName(p), key = "video:" + sha1(p).substr(0, 16);
        if (size_t i = t.rfind('.'); i != string::npos && i) t.resize(i);
        for (auto& c : t) if (c == '_') c = ' ';
        d.run("INSERT OR IGNORE INTO meta(key,kind,title,collection) VALUES(?,'video',?,?)", key, trim(t), rel.find('\\') == string::npos ? string() : rel.substr(0, rel.find('\\')));
        d.run("UPDATE items SET key=?, season=NULL, episode=NULL WHERE id=?", key, it->second.id);
        it = rows.erase(it); changed = true;
    }
    { Q q(d, "SELECT path,kind FROM overrides"); while (q.next()) over[q.str(0)] = q.str(1); }
    vector<Row> lost; vector<string> fresh;
    for (auto& [p, r] : rows) if (!found.count(p)) { bool keep = false; for (auto& g : gone) keep |= under(p, g); if (!keep) lost.push_back(r); }
    for (auto& [p, f] : found) if (!rows.count(p) && !videos.count(p)) fresh.push_back(p);
    auto forced = [&](const string& p) { auto it = over.find(p); return it == over.end() ? string() : it->second; };
    auto add = [&](const Parsed& x) { if (x.year) d.run("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,?)", x.key, x.kind, x.title, x.year); else d.run("INSERT OR IGNORE INTO meta(key,kind,title,year) VALUES(?,?,?,NULL)", x.key, x.kind, x.title); };
    // fichiers renommés ou déplacés : même taille, puis même nom ou même date, et sans ambiguïté
    for (bool sameName : {true, false}) {
        std::map<long long, vector<string>> want; std::map<string, int> claims;
        for (auto& r : lost) if (r.sized && r.size > 0) for (auto& p : fresh) { auto& f = found[p]; if (f.size == r.size && (sameName ? lower(baseName(p)) == lower(baseName(r.path)) : std::fabs(f.mtime - r.mtime) < 2.5)) { want[r.id].push_back(p); claims[p]++; } }
        for (auto it = lost.begin(); it != lost.end();) {
            auto& w = want[it->id];
            if (w.size() != 1 || claims[w[0]] != 1) { ++it; continue; }
            string p = w[0]; auto& f = found[p]; Parsed x = identify(f.rel, f.root, forced(it->path));
            if (x.key != it->key) {
                bool alone; { Q q(d, "SELECT 1 FROM items WHERE key=? AND id!=?"); alone = !q.bind(it->key).bind(it->id).next(); }
                bool locked = false, exists; string kind;
                { Q q(d, "SELECT locked, kind FROM meta WHERE key=?"); if (q.bind(it->key).next()) { locked = q.num(0); kind = q.str(1); } }
                { Q q(d, "SELECT 1 FROM meta WHERE key=?"); exists = q.bind(x.key).next(); }
                if (alone && locked && !exists && kind == x.kind) { d.run("UPDATE meta SET key=? WHERE key=?", x.key, it->key); d.run("UPDATE episodes SET key=? WHERE key=?", x.key, it->key); }
                else add(x);
                if (alone) { for (auto t : {"badge_items", "custom_art", "intros"}) d.run(string("UPDATE OR IGNORE ") + t + " SET key=? WHERE key=?", x.key, it->key); d.run("UPDATE meta SET age_manual=COALESCE(age_manual,(SELECT age_manual FROM meta WHERE key=?)) WHERE key=?", it->key, x.key); }
            }
            if (x.kind == "tv") d.run("UPDATE items SET path=?,key=?,season=?,episode=?,size=?,mtime=? WHERE id=?", p, x.key, x.season, x.episode, f.size, f.mtime, it->id);
            else d.run("UPDATE items SET path=?,key=?,season=NULL,episode=NULL,size=?,mtime=? WHERE id=?", p, x.key, f.size, f.mtime, it->id);
            d.run("UPDATE OR REPLACE overrides SET path=? WHERE path=?", p, it->path);
            fresh.erase(std::find(fresh.begin(), fresh.end(), p)); it = lost.erase(it); changed = true;
        }
    }
    for (auto& r : lost) { d.run("DELETE FROM items WHERE id=?", r.id); changed = true; }
    for (auto& [p, r] : rows) if (auto it = found.find(p); it != found.end() && (!r.sized || r.size != it->second.size || std::fabs(r.mtime - it->second.mtime) > .01)) d.run("UPDATE items SET size=?, mtime=? WHERE id=?", it->second.size, it->second.mtime, r.id);
    for (auto& [p, id] : videos) if (auto it = found.find(p); it != found.end()) {   // et dans l'autre sens : ce dossier n'est plus réservé aux vidéos
        Parsed x = identify(it->second.rel, it->second.root, forced(p));
        add(x); changed = true;
        if (x.kind == "tv") d.run("UPDATE items SET key=?,season=?,episode=? WHERE id=?", x.key, x.season, x.episode, id); else d.run("UPDATE items SET key=? WHERE id=?", x.key, id);
    }
    for (auto& p : fresh) {
        auto& f = found[p]; Parsed x = identify(f.rel, f.root, forced(p));
        add(x); changed = true;
        if (x.kind == "tv") d.run("INSERT INTO items(path,key,season,episode,size,mtime) VALUES(?,?,?,?,?,?)", p, x.key, x.season, x.episode, f.size, f.mtime);
        else d.run("INSERT INTO items(path,key,season,episode,size,mtime) VALUES(?,?,NULL,NULL,?,?)", p, x.key, f.size, f.mtime);
    }
    if (changed) for (auto s : {"DELETE FROM meta WHERE key NOT IN (SELECT key FROM items)", "DELETE FROM episodes WHERE key NOT IN (SELECT key FROM meta)", "DELETE FROM watch WHERE item_id NOT IN (SELECT id FROM items)",
        "DELETE FROM item_probe WHERE item_id NOT IN (SELECT id FROM items)", "DELETE FROM badge_items WHERE key NOT IN (SELECT key FROM meta)", "DELETE FROM intros WHERE key NOT IN (SELECT key FROM meta)", "DELETE FROM badges WHERE id NOT IN (SELECT badge_id FROM badge_items)"}) d.exec(s);
    tx.commit();
    return changed;
}

// ---------- TMDB ----------
struct Refused {};
static string apiKey() { string k = CFG.value("tmdb_api_key", ""); return starts(k, "COLLE") ? "" : k; }
static json tmdb(const string& path, const string& params = "", string key = "") {
    if (key.empty()) key = apiKey();
    string base = CFG.value("tmdb_url", "https://api.themoviedb.org/3"), url = base + path + "?language=fr-FR" + (params.empty() ? "" : "&" + params);
    bool v4 = key.size() > 40;
    if (!v4) url += "&api_key=" + urlEncode(key);
    Http r;
    for (int i = 0; i < 3 && !STOP; i++) { r = httpGet(url, v4 ? key : ""); if (r.status != 429) break; Sleep((DWORD)(1000 * std::min(10.0, std::max(1.0, r.retryAfter)))); }
    if (r.status == 401) throw Refused();
    if (r.status != 200) throw std::runtime_error("TMDB " + std::to_string(r.status));
    return json::parse(r.body);
}
static string S(const json& j, const char* k) { return j.contains(k) && j[k].is_string() ? j[k].get<string>() : ""; }
static json A(const json& j, const char* k) { return j.contains(k) && !j[k].is_null() ? j[k] : json(); }
static bool isImage(const string& d) { return starts(d, "\xFF\xD8\xFF") || starts(d, "\x89PNG"); }
static bool grab(const string& path, const string& name, const string& size, string& out) {   // false : échec, à retenter plus tard
    out = "";
    if (path.empty()) return true;
    string f = BASE + "\\cache\\" + name;
    if (!fileExists(f)) {
        Http r = httpGet(CFG.value("tmdb_images", "https://image.tmdb.org/t/p/") + size + path);
        if (r.status != 200 || !isImage(r.body)) return false;
        static std::mutex one; std::lock_guard<std::mutex> g(one);   // deux films peuvent demander la même image au même instant
        if (!fileExists(f) && !writeFile(f, r.body)) return false;
    }
    out = name;
    return true;
}
static int ageOf(const json& d) {
    static const std::map<string, int> C = {{"U", 0}, {"TP", 0}, {"TOUS PUBLICS", 0}, {"G", 0}, {"TV-Y", 0}, {"TV-G", 0}, {"TV-Y7", 10}, {"PG", 10}, {"TV-PG", 10}, {"PG-13", 12}, {"TV-14", 12}, {"R", 16}, {"TV-MA", 16}, {"NC-17", 18}};
    std::map<string, string> f;
    if (json r = A(A(d, "release_dates"), "results"); r.is_array()) for (auto& x : r) for (auto& y : x.value("release_dates", json::array())) if (string c = S(y, "certification"); !c.empty()) { f.emplace(S(x, "iso_3166_1"), c); break; }
    if (json r = A(A(d, "content_ratings"), "results"); r.is_array()) for (auto& x : r) f[S(x, "iso_3166_1")] = S(x, "rating");
    for (auto k : {"FR", "US"}) {
        string v = trim(f[k]); for (auto& c : v) c = (char)toupper(c); while (!v.empty() && v[0] == '-') v = v.substr(1);
        if (auto it = C.find(v); it != C.end()) return it->second;
        if (!v.empty() && v.size() < 3 && v.find_first_not_of("0123456789") == string::npos) { int n = std::stoi(v); for (int a : {0, 10, 12, 16, 18}) if (a >= n) return a; }
    }
    return -1;
}
static void applyTmdb(const string& key, bool tv, long long id, bool lock) {
    string kind = tv ? "tv" : "movie";
    json d = tmdb("/" + kind + "/" + std::to_string(id), string("append_to_response=credits,similar,") + (tv ? "content_ratings" : "release_dates"));
    string date = S(d, tv ? "first_air_date" : "release_date"), poster, back;
    bool p1 = grab(S(d, "poster_path"), kind + "_" + std::to_string(id) + ".jpg", "w500", poster), p2 = grab(S(d, "backdrop_path"), kind + "_" + std::to_string(id) + "_bg.jpg", "w780", back);
    vector<string> actors, dirs, genres, sim;
    json cr = A(d, "credits");
    if (json c = A(cr, "cast"); c.is_array()) for (auto& x : c) if (actors.size() < 12) actors.push_back(S(x, "name"));
    if (tv) { if (json c = A(d, "created_by"); c.is_array()) for (auto& x : c) dirs.push_back(S(x, "name")); }
    else if (json c = A(cr, "crew"); c.is_array()) for (auto& x : c) if (S(x, "job") == "Director") dirs.push_back(S(x, "name"));
    if (json c = A(d, "genres"); c.is_array()) for (auto& x : c) genres.push_back(S(x, "name"));
    if (json c = A(A(d, "similar"), "results"); c.is_array()) for (auto& x : c) if (sim.size() < 20 && x.contains("id")) sim.push_back(std::to_string(x["id"].get<long long>()));
    int run = 0;
    if (json r = A(d, "runtime"); r.is_number()) run = r.get<int>(); else if (json e = A(d, "episode_run_time"); e.is_array() && !e.empty()) run = e[0].get<int>();
    json v = A(d, "vote_average");
    Db db; Tx tx(db);
    db.run("UPDATE meta SET title=?, overview=?, genres=?, vote=?, tmdb_id=?, locked=?, orig=?, collection=?, actors=?, director=?, similar=?, age=? WHERE key=?", S(d, tv ? "name" : "title"), S(d, "overview"), join(genres, ", "), v.is_number() ? v.get<double>() : 0.0, id, (int)lock,
           S(d, tv ? "original_name" : "original_title"), S(A(d, "belongs_to_collection"), "name"), join(actors, ", "), join(dirs, ", "), join(sim, ","), ageOf(d), key);
    if (date.size() >= 4) db.run("UPDATE meta SET year=? WHERE key=?", std::stoi(date.substr(0, 4)), key);
    if (run) db.run("UPDATE meta SET runtime=? WHERE key=?", run, key);
    if (p1) db.run("UPDATE meta SET poster=? WHERE key=?", poster, key); else db.run("UPDATE meta SET poster=NULL WHERE key=?", key);
    if (p2) db.run("UPDATE meta SET backdrop=? WHERE key=?", back, key); else db.run("UPDATE meta SET backdrop=NULL WHERE key=?", key);
    tx.commit();
}
struct Job { string key, title; bool tv; int year; long long id; bool lock; int season; };
template <class F> static bool parallel(vector<Job>& jobs, const string& label, const std::function<void()>& changed, F fn) {   // 4 à la fois ; s'arrête si la clé est refusée
    std::atomic<size_t> n{0}; std::atomic<bool> refused{false};
    auto work = [&] {
        for (size_t i; !STOP && !refused && (i = n++) < jobs.size();) {
            SCAN.set(label + " " + std::to_string(i + 1) + " / " + std::to_string(jobs.size()));
            try { fn(jobs[i]); } catch (Refused&) { refused = true; } catch (std::exception& e) { logLine(jobs[i].title + " : " + e.what()); }
            if (i % 24 == 23) changed();
        }
    };
    vector<std::thread> t;
    for (int i = 0; i < std::min<int>(4, (int)jobs.size()); i++) t.emplace_back(work);
    for (auto& x : t) x.join();
    if (refused) SCAN.set("Clé TMDB refusée : vérifie-la dans les réglages.");
    return !refused;
}
static void checkImages() {   // image effacée du cache : on l’oublie, elle sera redemandée
    Db d; Tx t(d);
    auto gone = [](const string& f) { return !fileExists(BASE + "\\cache\\" + f); };
    for (string col : {"poster", "backdrop"}) {
        vector<string> lost;
        { Q q(d, "SELECT key," + col + " FROM meta WHERE " + col + ">''"); while (q.next()) if (gone(q.str(1))) lost.push_back(q.str(0)); }
        for (auto& k : lost) d.run("UPDATE meta SET " + col + "=NULL WHERE key=?", k);
    }
    vector<std::pair<string, std::pair<int, int>>> lost;
    { Q q(d, "SELECT key,season,episode,still FROM episodes WHERE still>''"); while (q.next()) if (gone(q.str(3))) lost.push_back({q.str(0), {(int)q.num(1), (int)q.num(2)}}); }
    for (auto& [k, n] : lost) d.run("UPDATE episodes SET still=NULL WHERE key=? AND season=? AND episode=?", k, n.first, n.second);
    t.commit();
}
static bool fetchAll(const std::function<void()>& changed) {
    if (apiKey().empty()) { SCAN.set("Clé TMDB manquante dans les réglages : pas d’affiches."); return false; }
    checkImages();
    vector<Job> j;
    { Db d; Q q(d, "SELECT key,kind,title,year FROM meta WHERE tmdb_id IS NULL AND locked=0 AND kind IN ('movie','tv')"); while (q.next()) j.push_back({q.str(0), q.str(2), q.str(1) == "tv", (int)q.num(3), 0, false, 0}); }
    if (!parallel(j, "Affiches", changed, [](Job& x) {
        string kind = x.tv ? "tv" : "movie", p = "query=" + urlEncode(x.title);
        string y = x.year ? (x.tv ? "&first_air_date_year=" : "&year=") + std::to_string(x.year) : "";
        json r = tmdb("/search/" + kind, p + y)["results"];
        if (r.empty() && x.year) r = tmdb("/search/" + kind, p)["results"];
        if (size_t i = x.title.find(" - "); r.empty() && i != string::npos) {   // « Saga 1 - Sous-titre » : on essaie le sous-titre, puis la saga
            r = tmdb("/search/" + kind, "query=" + urlEncode(x.title.substr(i + 3)) + y)["results"];
            if (r.empty()) r = tmdb("/search/" + kind, "query=" + urlEncode(x.title.substr(0, i)) + y)["results"];
        }
        if (!r.empty()) applyTmdb(x.key, x.tv, r[0]["id"].get<long long>(), false);
    })) return false;
    j.clear();
    { Db d; Q q(d, "SELECT key,kind,title,tmdb_id,locked FROM meta WHERE tmdb_id IS NOT NULL AND kind IN ('movie','tv') AND (orig IS NULL OR actors IS NULL OR age IS NULL OR poster IS NULL OR backdrop IS NULL)"); while (q.next()) j.push_back({q.str(0), q.str(2), q.str(1) == "tv", 0, q.num(3), q.num(4) != 0, 0}); }
    if (!parallel(j, "Mise à jour des fiches", changed, [](Job& x) { applyTmdb(x.key, x.tv, x.id, x.lock); })) return false;
    j.clear();
    { Db d; Q q(d, "SELECT DISTINCT m.key,m.title,m.tmdb_id,i.season FROM meta m JOIN items i ON i.key=m.key WHERE m.kind='tv' AND m.tmdb_id IS NOT NULL AND (NOT EXISTS (SELECT 1 FROM episodes e WHERE e.key=m.key AND e.season=i.season) OR EXISTS (SELECT 1 FROM episodes e WHERE e.key=m.key AND e.season=i.season AND e.still IS NULL))"); while (q.next()) j.push_back({q.str(0), q.str(1), true, 0, q.num(2), false, (int)q.num(3)}); }
    return parallel(j, "Épisodes, saison", changed, [](Job& x) {
        json r = A(tmdb("/tv/" + std::to_string(x.id) + "/season/" + std::to_string(x.season)), "episodes");
        if (!r.is_array()) return;
        vector<std::array<string, 4>> out;
        for (auto& e : r) { string still, n = std::to_string(e.value("episode_number", 0)); if (!grab(S(e, "still_path"), "ep_" + std::to_string(x.id) + "_" + std::to_string(x.season) + "_" + n + ".jpg", "w300", still)) still = "?"; out.push_back({n, S(e, "name"), S(e, "overview"), still}); }
        Db d; Tx t(d);
        for (auto& e : out) d.run("INSERT OR REPLACE INTO episodes VALUES(?,?,?,?,?,NULLIF(?,'?'))", x.key, x.season, std::stoi(e[0]), e[1], e[2], e[3]);
        t.commit();
    });
}

void startScan(std::function<void()> changed) {
    { std::lock_guard<std::mutex> g(SCAN.m); if (SCAN.running) { AGAIN = true; return; } SCAN.running = true; }
    if (WORKER.joinable()) WORKER.join();
    WORKER = std::thread([changed] {
        SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL);
        try {
            do {
                AGAIN = false;
                SCAN.set("Analyse des dossiers…");
                if (scanFiles()) changed();
                if (!STOP && fetchAll(changed)) SCAN.set("");
                if (!STOP) backupDb();
            } while (AGAIN && !STOP);
        } catch (std::exception& e) { logLine(string("Analyse : ") + e.what()); SCAN.set("L’analyse a échoué : voir homereel-natif.log."); }
        { std::lock_guard<std::mutex> g(SCAN.m); SCAN.running = false; }
        changed();
    });
}
void stopScan() { STOP = true; if (WORKER.joinable()) WORKER.join(); }

vector<Found> tmdbSearch(const string& q, bool tv, string& err) {
    vector<Found> v;
    if (apiKey().empty()) { err = "Ajoute d’abord ta clé TMDB dans les réglages."; return v; }
    try {
        json r = tmdb(string("/search/") + (tv ? "tv" : "movie"), "query=" + urlEncode(q))["results"];
        for (auto& x : r) if (v.size() < 10) v.push_back({x["id"].get<long long>(), S(x, tv ? "name" : "title"), S(x, tv ? "first_air_date" : "release_date").substr(0, 4), S(x, "poster_path")});
        if (v.empty()) err = "Aucun titre trouvé.";
    } catch (Refused&) { err = "Clé TMDB refusée."; } catch (std::exception&) { err = "TMDB est injoignable."; }
    return v;
}
bool tmdbFix(const string& key, bool tv, long long id, string& err) {
    try { applyTmdb(key, tv, id, true); Db d; d.run("DELETE FROM episodes WHERE key=?", key); return true; }
    catch (Refused&) { err = "Clé TMDB refusée."; } catch (std::exception&) { err = "TMDB est injoignable."; }
    return false;
}
string tmdbTest(const string& key) {
    if (trim(key).empty()) return "Colle d’abord ta clé.";
    try { tmdb("/configuration", "", trim(key)); return ""; } catch (Refused&) { return "Clé refusée par TMDB."; } catch (std::exception&) { return "TMDB est injoignable."; }
}
