// Bibliothèque : lecture de la base partagée avec la version Python, analyse des dossiers, fiches TMDB.
#pragma once
#include "base.h"

struct Version { long long id = 0; string path, label, at; double pos = 0, dur = 0; bool seen = false, extOnly = false; };
struct Episode { int season = 1, number = 0; string name, overview, still; vector<Version> v; bool seen = false; };
struct Title {
    string key, title, overview, poster, backdrop, genres, orig, collection, actors, director, similar, hay;
    bool tv = false, seen = false;
    int year = 0, runtime = 0, age = -1, left = 0;
    double vote = 0; long long tmdb = 0, added = 0;
    vector<string> badges, langs;
    vector<Version> v;                 // film
    vector<Episode> eps;               // série, dans l'ordre
    double introA = 0, introB = 0;
    int pct() const;                   // avancement, pour la barre sous l'affiche
};
struct Resume { std::shared_ptr<Title> t; int ep = -1; long long id = 0; double pos = 0, dur = 0; bool next = false; string at; };
struct Profile { long long id = 0; string name, pin, lang = "fre", role = "user", color, avatar; int maxAge = 10; };
using TitleP = std::shared_ptr<Title>;

struct Model {
    vector<TitleP> movies, shows;
    vector<Resume> cont;
    Profile me;
    void load();
    TitleP find(const string& key) const;
    vector<Profile> profiles();
    bool login(const Profile& p, const string& pin);
    string createProfile(const string& name, const string& pin);   // message d'erreur, ou vide
    void saveProgress(long long id, double pos, double dur, bool seen);
    void setSeen(const vector<long long>& ids, bool seen);
    void drop(const string& key);
    void setLang(const string& lang);
    void setIntro(const string& key, double a, double b);
    void addBadge(const string& key, const string& name);
    void removeBadge(const string& key, const string& name);
    bool admin() const { return me.role == "admin"; }
};

extern json CFG;
void loadCfg();
bool saveCfg();
void initDb();
void backupDb();

struct Parsed { string key, kind, title; int year = 0, season = 0, episode = 0; };
Parsed identify(const string& rel, const string& root, const string& forced = "");

struct ScanStatus { std::mutex m; string msg; bool running = false; std::atomic<int> version{0}; string get() { std::lock_guard<std::mutex> g(m); return msg; } void set(const string& s) { std::lock_guard<std::mutex> g(m); msg = s; } };
extern ScanStatus SCAN;
void startScan(std::function<void()> changed);     // en arrière-plan ; `changed` : la bibliothèque a bougé
void stopScan();
struct Found { long long id; string title, year, poster; };
vector<Found> tmdbSearch(const string& q, bool tv, string& err);
bool tmdbFix(const string& key, bool tv, long long id, string& err);
string tmdbTest(const string& key);                // vide : la clé marche
