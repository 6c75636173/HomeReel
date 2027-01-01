// Vérifie le cœur sans interface. tests.exe noms <fichier> : devine chaque ligne « racine|chemin » ; sans argument : scénario complet.
#include "../src/model.h"
#include <cstdio>
#include <cmath>
static int bad = 0;
#define CHECK(x) do { if (!(x)) { printf("ECHEC ligne %d : %s\n", __LINE__, #x); bad++; } } while (0)
static void put(const string& p, int n) { string d = parentDir(p); for (size_t i = 3; i <= d.size(); i++) if (i == d.size() || d[i] == '\\') CreateDirectoryW(wide(d.substr(0, i)).c_str(), nullptr); writeFile(p, string(n, 'x')); }
static void scan() { startScan([] {}); while (true) { Sleep(20); std::lock_guard<std::mutex> g(SCAN.m); if (!SCAN.running) break; } }
int main(int c, char** v) {
    if (c > 2 && string(v[1]) == "noms") {
        BASE = ".";
        for (auto& l : split(readFile(v[2]), "\n")) { auto p = split(trim(l), "|"); auto r = identify(p[1], p[0]); printf("%s|%s|%d|%d|%d\n", r.kind.c_str(), r.title.c_str(), r.year, r.season, r.episode); }
        return 0;
    }
    char t[300]; GetTempPathA(300, t); BASE = normPath(string(t) + "hrtest" + randomHex(4)); CreateDirectoryA(BASE.c_str(), nullptr); CreateDirectoryA((BASE + "\\cache").c_str(), nullptr);
    string F = BASE + "\\Films", S = BASE + "\\Series";
    CHECK(norm("L’Été, à Œuvre N°2!") == "l ete a oeuvre n 2");
    CHECK(lower("ÉTÉ") == "été"); CHECK(under("D:\\Films\\a.mkv", "D:/Films")); CHECK(!under("D:\\Films2\\a.mkv", "D:/Films"));
    CHECK(normPath("D:/Films/") == "D:\\Films"); CHECK(normPath("D:/") == "D:\\"); CHECK(normPath("//nas/films/") == "\\\\nas\\films");
    CHECK(pbkdf2("1234", "abcd") == "abcd$588ac30a53ebfa1e367bdd9a017ef3a83539ba77292cec6925ab8e816711953c");   // valeur calculée par Python
    put(F + "\\Gladiator (2000).mkv", 101); put(F + "\\Été 85 (2020).mkv", 102); put(F + "\\Matrix (1999)\\VIDEO_TS\\VTS_01_1.VOB", 50); put(F + "\\old.vob", 5);
    for (int i = 1; i < 4; i++) put(S + "\\Breaking Bad\\Saison 01\\Breaking.Bad.S01E0" + std::to_string(i) + ".mkv", 200 + i);
    writeFile(BASE + "\\config.json", "{\"folders\": [\"" + BASE + "\\Films\", \"" + BASE + "\\Series\"], \"autre\": 7}");   // un seul « \\ » : JSON invalide, à réparer
    loadCfg(); CHECK(CFG["folders"].size() == 2); CHECK(CFG.value("autre", 0) == 7);
    initDb(); initDb(); scan();
    Model m; CHECK(m.createProfile("Luc", "42").empty()); CHECK(!m.createProfile("Luc", "").empty()); CHECK(m.createProfile("Tom", "").empty());
    auto ps = m.profiles(); CHECK(ps.size() == 2 && ps[0].role == "admin" && ps[1].role == "user"); CHECK(!m.login(ps[0], "41")); CHECK(m.login(ps[0], "42"));
    if (m.movies.size() != 3) for (auto& x : m.movies) printf("  %s [%s]\n", x->key.c_str(), x->v[0].path.c_str());
    CHECK(m.movies.size() == 3); CHECK(m.shows.size() == 1 && m.shows[0]->eps.size() == 3); if (m.movies.size() == 3) CHECK(m.movies[0]->title == "Été 85");
    auto g = m.find("movie:gladiator:2000"); CHECK(g); long long id = g->v[0].id;
    m.saveProgress(id, 100, 1000, false); m.addBadge(g->key, "Péplum"); m.load(); CHECK(m.cont.size() == 1 && m.cont[0].pos == 100);
    CreateDirectoryW(wide(F + "\\Antiquité").c_str(), nullptr); MoveFileW(wide(F + "\\Gladiator (2000).mkv").c_str(), wide(F + "\\Antiquité\\Gladiateur (2000).mkv").c_str());
    scan(); m.load(); auto g2 = m.find("movie:gladiateur:2000"); CHECK(g2 && g2->v[0].id == id && g2->v[0].pos == 100 && g2->badges.size() == 1); CHECK(m.movies.size() == 3);
    Sleep(1100); m.saveProgress(m.shows[0]->eps[0].v[0].id, 980, 1000, false); m.load(); CHECK(m.cont[0].next && m.cont[0].ep == 1); CHECK(m.shows[0]->left == 2);
    Sleep(1100); m.saveProgress(m.shows[0]->eps[1].v[0].id, 8, 1000, false); m.load(); CHECK(m.cont[0].next && m.cont[0].ep == 1);   // à peine commencé
    m.drop(m.shows[0]->key); m.load(); CHECK(m.cont.size() == 1);
    MoveFileW(wide(F).c_str(), wide(F + "_off").c_str()); scan(); m.load(); CHECK(m.movies.size() == 3); MoveFileW(wide(F + "_off").c_str(), wide(F).c_str());   // disque débranché
    { Db d; d.run("UPDATE meta SET age=0 WHERE key=?", "movie:gladiateur:2000"); } Profile kid = ps[1]; kid.role = "child"; CHECK(m.login(kid, "")); CHECK(m.movies.size() == 1 && m.shows.empty());
    m.login(ps[0], "42"); CHECK(!listDir(BASE + "\\backups").empty()); CFG["port"] = 1; CHECK(saveCfg()); loadCfg(); CHECK(CFG["port"] == 1 && CFG["autre"] == 7);
    // dossier de vidéos rangé par erreur dans les films, puis réservé aux vidéos (il reste dans les deux listes), puis rendu aux films
    string V = BASE + "\\Videos"; put(V + "\\Gladiateur (2000).mp4", 301); put(V + "\\Minecraft\\Base_secrète.mp4", 302);
    auto kinds = [&](const string& w) { Db d; Q q(d, ("SELECT COUNT(*) FROM items i JOIN meta m ON m.key=i.key WHERE " + w).c_str()); q.next(); return (int)q.num(0); };
    CFG["folders"].push_back(V); scan(); m.load(); auto two = m.find("movie:gladiateur:2000"); CHECK(two && two->v.size() == 2 && m.movies.size() == 4);
    long long clip = 0; { Db d; Q q(d, "SELECT id FROM items WHERE path LIKE '%Videos%Gladiateur%'"); q.next(); clip = q.num(0); } m.saveProgress(clip, 60, 300, false);
    CFG["video_folders"] = json::array({V}); scan(); m.load(); two = m.find("movie:gladiateur:2000"); CHECK(two && two->v.size() == 1 && m.movies.size() == 3); CHECK(kinds("m.kind='video'") == 2 && kinds("m.kind='video' AND m.collection='Minecraft' AND m.title='Base secrète'") == 1);
    { Db d; Q q(d, "SELECT i.key, w.pos FROM items i JOIN watch w ON w.item_id=i.id WHERE i.id=?"); q.bind(clip); CHECK(q.next() && starts(q.str(0), "video:") && q.str(0).size() == 22 && q.real(1) == 60); } CHECK(sha1("abc") == "a9993e364706816aba3e25717850c26c9cd0d89d");
    scan(); CHECK(kinds("m.kind='video'") == 2);
    CFG["video_folders"] = json::array(); scan(); m.load(); CHECK(kinds("m.kind='video'") == 0 && m.movies.size() == 4); CFG["video_folders"] = json::array({V}); scan(); m.load(); CHECK(m.movies.size() == 3);
    if (c > 1) {   // fausse adresse TMDB
        CFG["tmdb_url"] = string(v[1]) + "/3"; CFG["tmdb_images"] = string(v[1]) + "/img/"; CFG["tmdb_api_key"] = "bonne";
        scan(); m.load(); auto x = m.find("movie:gladiateur:2000"); CHECK(x && x->title == "Fiche 7" && x->runtime == 121 && x->actors == "Ada, Alan" && x->director == "Grace" && x->age == 12 && !x->poster.empty() && fileExists(BASE + "\\" + x->poster));
        CHECK(m.shows[0]->eps[0].name == "Épisode un"); CHECK(tmdbTest("mauvaise") == "Clé refusée par TMDB."); CHECK(tmdbTest("bonne").empty()); string e; CHECK(tmdbSearch("x", false, e).size() == 1);
        auto wipe = [] { int n = 0; WIN32_FIND_DATAA f; HANDLE h = FindFirstFileA((BASE + "\\cache\\*.jpg").c_str(), &f); if (h != INVALID_HANDLE_VALUE) { do n += DeleteFileA((BASE + "\\cache\\" + f.cFileName).c_str()); while (FindNextFileA(h, &f)); FindClose(h); } return n; };
        int had = wipe(); CHECK(had >= 3); CFG["tmdb_url"] = "http://127.0.0.1:9/3"; scan(); m.load(); CHECK(m.shows[0]->eps[0].name == "Épisode un" && m.shows[0]->eps[0].still.empty() && m.find("movie:gladiateur:2000")->poster.empty());   // cache vidé, sans réseau : les textes restent
        CFG["tmdb_url"] = string(v[1]) + "/3"; scan(); m.load(); CHECK(wipe() == had && !m.find("movie:gladiateur:2000")->poster.empty());   // puis les images reviennent
        printf("état : %s\n", SCAN.get().c_str());
    }
    stopScan(); printf(bad ? "%d echec(s)\n" : "coeur : tout est bon\n", bad); return bad;
}
