// HomeReel natif — outils communs : texte, fichiers, réseau, SQLite.
#pragma once
#define NOMINMAX
#define UNICODE
#define _UNICODE
#include <windows.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <condition_variable>
#include <functional>
#include <map>
#include <memory>
#include <mutex>
#include <set>
#include <string>
#include <thread>
#include <unordered_map>
#include <vector>
#include "../vendor/json.hpp"
#include "../vendor/sqlite3.h"

using std::string; using std::wstring; using std::vector;
using json = nlohmann::ordered_json;

wstring wide(const string& s);
string utf8(const wchar_t* s, int n = -1);
inline string utf8(const wstring& s) { return utf8(s.c_str(), (int)s.size()); }
string lower(const string& s);                     // minuscules, accents compris
string norm(const string& s);                      // sans accents ni ponctuation, pour la recherche
string trim(const string& s);
vector<string> split(const string& s, const string& sep);
string join(const vector<string>& v, const string& sep);
bool starts(const string& s, const string& p);
bool ends(const string& s, const string& p);
int compareNoCase(const string& a, const string& b);  // ordre alphabétique de Windows
string fmtTime(double s);                          // 1:02:03
string fmtRuntime(int minutes);                    // 1 h 47
string plural(int n, const string& word);

bool fileExists(const string& p);
bool dirExists(const string& p);
string readFile(const string& p);
bool writeFile(const string& p, const string& data);   // écrit à côté puis remplace
string parentDir(const string& p);
string baseName(const string& p);
string stemOf(const string& p);
string extOf(const string& p);                     // « .mkv », en minuscules
string normPath(string p);                         // même écriture que la version Python : « D:\Films »
bool under(const string& path, const string& folder);
bool statFile(const string& p, long long& size, double& mtime);
struct Entry { string name; bool dir; };
vector<Entry> listDir(const string& p);

string sha1(const string& s);
string pbkdf2(const string& pin, const string& salt);  // codes de profil, compatibles avec la version Python
string randomHex(int bytes);

struct Http { int status = 0; string body; double retryAfter = 0; };
Http httpGet(const string& url, const string& bearer = "");
string urlEncode(const string& s);

void logLine(const string& s);
extern string BASE;                                // dossier des données (config.json, homereel.db, cache…)

// ---------- SQLite ----------
struct Db {
    sqlite3* h = nullptr;
    Db();
    ~Db();
    Db(const Db&) = delete;
    void exec(const string& sql);                  // ignore les erreurs (ALTER TABLE déjà fait…)
    template <class... A> void run(const string& sql, A&&... a);
};
struct Q {
    sqlite3_stmt* s = nullptr; int n = 1; bool ok = false;
    Q(Db& d, const string& sql);
    ~Q();
    Q(const Q&) = delete;
    Q& bind(const string& v); Q& bind(const char* v) { return bind(string(v)); }
    Q& bind(long long v); Q& bind(int v) { return bind((long long)v); }
    Q& bind(double v); Q& bind(std::nullptr_t);
    bool next();
    string str(int i); long long num(int i); double real(int i); bool null(int i);
};
template <class... A> void Db::run(const string& sql, A&&... a) { Q q(*this, sql); (q.bind(a), ...); q.next(); }
struct Tx {                                        // transaction : tout ou rien
    Db& d; bool done = false;
    explicit Tx(Db& x) : d(x) { d.exec("BEGIN IMMEDIATE"); }
    void commit() { d.exec("COMMIT"); done = true; }
    ~Tx() { if (!done) d.exec("ROLLBACK"); }
};
