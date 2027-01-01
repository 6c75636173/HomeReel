#include "base.h"
#include <bcrypt.h>
#include <winhttp.h>
#include <cmath>

string BASE;

wstring wide(const string& s) {
    if (s.empty()) return {};
    int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), nullptr, 0);
    wstring w(n, 0);
    MultiByteToWideChar(CP_UTF8, 0, s.data(), (int)s.size(), w.data(), n);
    return w;
}
string utf8(const wchar_t* s, int n) {
    if (!s) return {};
    if (n < 0) n = (int)wcslen(s);
    if (!n) return {};
    int k = WideCharToMultiByte(CP_UTF8, 0, s, n, nullptr, 0, nullptr, nullptr);
    string r(k, 0);
    WideCharToMultiByte(CP_UTF8, 0, s, n, r.data(), k, nullptr, nullptr);
    return r;
}
string lower(const string& s) {
    wstring w = wide(s);
    if (!w.empty()) CharLowerBuffW(w.data(), (DWORD)w.size());
    return utf8(w);
}
string norm(const string& s) {
    wstring w = wide(s), d;
    if (w.empty()) return {};
    int n = FoldStringW(MAP_COMPOSITE, w.data(), (int)w.size(), nullptr, 0);
    if (n > 0) { d.resize(n); FoldStringW(MAP_COMPOSITE, w.data(), (int)w.size(), d.data(), n); } else d = w;
    CharLowerBuffW(d.data(), (DWORD)d.size());
    string r;
    bool gap = false;
    for (size_t i = 0; i < d.size(); i++) {
        wchar_t c = d[i];
        if (c >= 0x300 && c < 0x370) continue;     // accents détachés
        string add;
        if (c == 0x153) add = "oe"; else if (c == 0xE6) add = "ae";
        else if ((c >= 'a' && c <= 'z') || (c >= '0' && c <= '9')) add = string(1, (char)c);
        else if (c > 0x24F && !(c >= 0x2000 && c < 0x2C00) && !(c >= 0x3000 && c < 0x3040)) add = utf8(&c, 1);     // autres alphabets : gardés tels quels
        else {                                     // lettres accentuées non décomposées
            static const std::map<wchar_t, char> m = [] { std::map<wchar_t, char> x; const wchar_t* a = L"àáâãäåçèéêëìíîïñòóôõöùúûüýÿ"; const char* b = "aaaaaaceeeeiiiinooooouuuuyy"; for (int k = 0; a[k]; k++) x[a[k]] = b[k]; return x; }();
            auto it = m.find(c);
            if (it != m.end()) add = string(1, it->second);
        }
        if (add.empty()) { gap = !r.empty(); continue; }
        if (gap) { r += ' '; gap = false; }
        r += add;
    }
    return r;
}
string trim(const string& s) {
    size_t a = s.find_first_not_of(" \t\r\n"), b = s.find_last_not_of(" \t\r\n");
    return a == string::npos ? "" : s.substr(a, b - a + 1);
}
vector<string> split(const string& s, const string& sep) {
    vector<string> v;
    for (size_t a = 0; a <= s.size();) {
        size_t b = s.find(sep, a);
        if (b == string::npos) b = s.size();
        if (b > a) v.push_back(s.substr(a, b - a));
        a = b + sep.size();
    }
    return v;
}
string join(const vector<string>& v, const string& sep) { string r; for (auto& x : v) if (!x.empty()) r += (r.empty() ? "" : sep) + x; return r; }
bool starts(const string& s, const string& p) { return s.compare(0, p.size(), p) == 0; }
bool ends(const string& s, const string& p) { return s.size() >= p.size() && s.compare(s.size() - p.size(), p.size(), p) == 0; }
int compareNoCase(const string& a, const string& b) {
    wstring x = wide(a), y = wide(b);
    return CompareStringW(LOCALE_USER_DEFAULT, NORM_IGNORECASE | SORT_DIGITSASNUMBERS, x.c_str(), -1, y.c_str(), -1) - CSTR_EQUAL;
}
string fmtTime(double t) {
    int s = std::max(0, (int)t); char b[32];
    if (s >= 3600) snprintf(b, 32, "%d:%02d:%02d", s / 3600, s / 60 % 60, s % 60); else snprintf(b, 32, "%d:%02d", s / 60, s % 60);
    return b;
}
string fmtRuntime(int m) {
    if (m <= 0) return "";
    char b[32];
    if (m < 60) snprintf(b, 32, "%d min", m); else snprintf(b, 32, "%d h %02d", m / 60, m % 60);
    return b;
}
string plural(int n, const string& w) { return std::to_string(n) + " " + w + (n > 1 ? "s" : ""); }

// ---------- fichiers ----------
static wstring lp(const string& p) {               // chemins de plus de 260 caractères
    wstring w = wide(p);
    if (w.size() < 240 || w.compare(0, 4, L"\\\\?\\") == 0) return w;
    for (auto& c : w) if (c == '/') c = '\\';
    return w.compare(0, 2, L"\\\\") == 0 ? L"\\\\?\\UNC\\" + w.substr(2) : L"\\\\?\\" + w;
}
bool fileExists(const string& p) { DWORD a = GetFileAttributesW(lp(p).c_str()); return a != INVALID_FILE_ATTRIBUTES && !(a & FILE_ATTRIBUTE_DIRECTORY); }
bool dirExists(const string& p) { DWORD a = GetFileAttributesW(lp(p).c_str()); return a != INVALID_FILE_ATTRIBUTES && (a & FILE_ATTRIBUTE_DIRECTORY); }
string readFile(const string& p) {
    string r;
    HANDLE f = CreateFileW(lp(p).c_str(), GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE, nullptr, OPEN_EXISTING, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return r;
    LARGE_INTEGER n{};
    GetFileSizeEx(f, &n);
    if (n.QuadPart > 0 && n.QuadPart < 64 << 20) { r.resize((size_t)n.QuadPart); DWORD got = 0; if (!ReadFile(f, r.data(), (DWORD)r.size(), &got, nullptr)) got = 0; r.resize(got); }
    CloseHandle(f);
    return r;
}
bool writeFile(const string& p, const string& data) {
    string t = p + ".tmp" + std::to_string(GetCurrentThreadId());
    HANDLE f = CreateFileW(lp(t).c_str(), GENERIC_WRITE, 0, nullptr, CREATE_ALWAYS, 0, nullptr);
    if (f == INVALID_HANDLE_VALUE) return false;
    DWORD n = 0;
    bool ok = WriteFile(f, data.data(), (DWORD)data.size(), &n, nullptr) && n == data.size();
    CloseHandle(f);
    ok = ok && MoveFileExW(lp(t).c_str(), lp(p).c_str(), MOVEFILE_REPLACE_EXISTING);
    if (!ok) DeleteFileW(lp(t).c_str());
    return ok;
}
static size_t cut(const string& p) { size_t i = p.find_last_of("\\/"); return i; }
string parentDir(const string& p) { size_t i = cut(p); return i == string::npos ? "" : i == 2 && p[1] == ':' ? p.substr(0, 3) : p.substr(0, i); }
string baseName(const string& p) { size_t i = cut(p); return i == string::npos ? p : p.substr(i + 1); }
string stemOf(const string& p) { string b = baseName(p); size_t i = b.rfind('.'); return i == string::npos || i == 0 ? b : b.substr(0, i); }
string extOf(const string& p) { string b = baseName(p); size_t i = b.rfind('.'); return i == string::npos || i == 0 ? "" : lower(b.substr(i)); }
string normPath(string p) {
    for (auto& c : p) if (c == '/') c = '\\';
    string r;
    for (size_t i = 0; i < p.size(); i++) if (!(p[i] == '\\' && i > 1 && p[i - 1] == '\\')) r += p[i];
    while (r.size() > 3 && r.back() == '\\') r.pop_back();
    if (r.size() == 2 && r[1] == ':') r += '\\';
    return r;
}
bool under(const string& path, const string& folder) {
    string a = lower(normPath(path)), b = lower(normPath(folder));
    if (b.empty()) return false;
    if (b.back() != '\\') b += '\\';
    return starts(a, b) || a + "\\" == b;
}
bool statFile(const string& p, long long& size, double& mtime) {
    WIN32_FILE_ATTRIBUTE_DATA d;
    if (!GetFileAttributesExW(lp(p).c_str(), GetFileExInfoStandard, &d)) return false;
    size = ((long long)d.nFileSizeHigh << 32) | d.nFileSizeLow;
    long long t = ((long long)d.ftLastWriteTime.dwHighDateTime << 32) | d.ftLastWriteTime.dwLowDateTime;
    mtime = (t - 116444736000000000LL) / 1e7;
    return true;
}
vector<Entry> listDir(const string& p) {
    vector<Entry> v;
    WIN32_FIND_DATAW d;
    string q = p;
    if (!q.empty() && q.back() != '\\') q += '\\';
    HANDLE h = FindFirstFileExW(lp(q + "*").c_str(), FindExInfoBasic, &d, FindExSearchNameMatch, nullptr, FIND_FIRST_EX_LARGE_FETCH);
    if (h == INVALID_HANDLE_VALUE) return v;
    do {
        if (!wcscmp(d.cFileName, L".") || !wcscmp(d.cFileName, L"..")) continue;
        bool dir = d.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY;
        if (dir && (d.dwFileAttributes & FILE_ATTRIBUTE_REPARSE_POINT)) continue;   // liens : évite les boucles
        v.push_back({utf8(d.cFileName), dir});
    } while (FindNextFileW(h, &d));
    FindClose(h);
    return v;
}

// ---------- codes ----------
static string hex(const unsigned char* b, int n) { string r; char t[3]; for (int i = 0; i < n; i++) { snprintf(t, 3, "%02x", b[i]); r += t; } return r; }
string sha1(const string& s) {
    BCRYPT_ALG_HANDLE a; BCRYPT_HASH_HANDLE h; unsigned char out[20]{};
    if (BCryptOpenAlgorithmProvider(&a, BCRYPT_SHA1_ALGORITHM, nullptr, 0)) return "";
    if (!BCryptCreateHash(a, &h, nullptr, 0, nullptr, 0, 0)) { BCryptHashData(h, (PUCHAR)s.data(), (ULONG)s.size(), 0); BCryptFinishHash(h, out, 20, 0); BCryptDestroyHash(h); }
    BCryptCloseAlgorithmProvider(a, 0);
    return hex(out, 20);
}
string pbkdf2(const string& pin, const string& salt) {
    BCRYPT_ALG_HANDLE a; unsigned char out[32]{};
    if (BCryptOpenAlgorithmProvider(&a, BCRYPT_SHA256_ALGORITHM, nullptr, BCRYPT_ALG_HANDLE_HMAC_FLAG)) return "";
    BCryptDeriveKeyPBKDF2(a, (PUCHAR)pin.data(), (ULONG)pin.size(), (PUCHAR)salt.data(), (ULONG)salt.size(), 100000, out, 32, 0);
    BCryptCloseAlgorithmProvider(a, 0);
    return salt + "$" + hex(out, 32);
}
string randomHex(int n) { vector<unsigned char> b(n); BCryptGenRandom(nullptr, b.data(), n, BCRYPT_USE_SYSTEM_PREFERRED_RNG); return hex(b.data(), n); }

// ---------- réseau ----------
string urlEncode(const string& s) { string r; char t[4]; for (unsigned char c : s) if (isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') r += (char)c; else { snprintf(t, 4, "%%%02X", c); r += t; } return r; }
Http httpGet(const string& url, const string& bearer) {
    Http r;
    static HINTERNET ses = WinHttpOpen(L"HomeReel", WINHTTP_ACCESS_TYPE_AUTOMATIC_PROXY, nullptr, nullptr, 0);
    wstring w = wide(url);
    URL_COMPONENTS u{}; u.dwStructSize = sizeof u;
    wchar_t host[256]; u.lpszHostName = host; u.dwHostNameLength = 256; u.dwUrlPathLength = (DWORD)-1; u.dwExtraInfoLength = (DWORD)-1;
    if (!ses || !WinHttpCrackUrl(w.c_str(), 0, 0, &u)) return r;
    WinHttpSetTimeouts(ses, 8000, 8000, 12000, 15000);
    HINTERNET c = WinHttpConnect(ses, host, u.nPort, 0);
    HINTERNET q = c ? WinHttpOpenRequest(c, L"GET", u.lpszUrlPath, nullptr, nullptr, nullptr, u.nScheme == INTERNET_SCHEME_HTTPS ? WINHTTP_FLAG_SECURE : 0) : nullptr;
    if (q) {
        wstring h = L"Accept: application/json, image/*\r\n";
        if (!bearer.empty()) h += L"Authorization: Bearer " + wide(bearer) + L"\r\n";
        if (WinHttpSendRequest(q, h.c_str(), (DWORD)-1, nullptr, 0, 0, 0) && WinHttpReceiveResponse(q, nullptr)) {
            DWORD v = 0, n = sizeof v;
            WinHttpQueryHeaders(q, WINHTTP_QUERY_STATUS_CODE | WINHTTP_QUERY_FLAG_NUMBER, nullptr, &v, &n, nullptr);
            r.status = (int)v;
            v = 0; n = sizeof v;
            if (WinHttpQueryHeaders(q, WINHTTP_QUERY_RETRY_AFTER | WINHTTP_QUERY_FLAG_NUMBER, nullptr, &v, &n, nullptr)) r.retryAfter = v;
            char buf[16384];
            while (WinHttpReadData(q, buf, sizeof buf, &n) && n && r.body.size() < 32u << 20) r.body.append(buf, n);
        }
        WinHttpCloseHandle(q);
    }
    if (c) WinHttpCloseHandle(c);
    return r;
}

void logLine(const string& s) {
    static std::mutex m; std::lock_guard<std::mutex> g(m);
    static bool first = true;
    HANDLE f = CreateFileW(wide(BASE + "\\homereel-natif.log").c_str(), first ? GENERIC_WRITE : FILE_APPEND_DATA, FILE_SHARE_READ, nullptr, first ? CREATE_ALWAYS : OPEN_ALWAYS, 0, nullptr);
    first = false;
    if (f == INVALID_HANDLE_VALUE) return;
    SYSTEMTIME t; GetLocalTime(&t); char b[32]; snprintf(b, 32, "%02d:%02d:%02d  ", t.wHour, t.wMinute, t.wSecond);
    string l = b + s + "\r\n"; DWORD n;
    WriteFile(f, l.data(), (DWORD)l.size(), &n, nullptr);
    CloseHandle(f);
}

// ---------- SQLite ----------
Db::Db() {
    if (sqlite3_open((BASE + "\\homereel.db").c_str(), &h) != SQLITE_OK) logLine(string("Base illisible : ") + sqlite3_errmsg(h));
    sqlite3_busy_timeout(h, 20000);
    sqlite3_exec(h, "PRAGMA cache_size=-1500; PRAGMA synchronous=NORMAL", nullptr, nullptr, nullptr);
}
Db::~Db() { sqlite3_close(h); }
void Db::exec(const string& sql) {
    char* e = nullptr;
    sqlite3_exec(h, sql.c_str(), nullptr, nullptr, &e);
    if (e) { if (!strstr(e, "duplicate column")) logLine(string("SQL : ") + e + " — " + sql.substr(0, 80)); sqlite3_free(e); }
}
Q::Q(Db& d, const string& sql) { ok = sqlite3_prepare_v2(d.h, sql.c_str(), -1, &s, nullptr) == SQLITE_OK; if (!ok) logLine(string("SQL : ") + sqlite3_errmsg(d.h) + " — " + sql.substr(0, 80)); }
Q::~Q() { sqlite3_finalize(s); }
Q& Q::bind(const string& v) { if (ok) sqlite3_bind_text(s, n++, v.data(), (int)v.size(), SQLITE_TRANSIENT); return *this; }
Q& Q::bind(long long v) { if (ok) sqlite3_bind_int64(s, n++, v); return *this; }
Q& Q::bind(double v) { if (ok) sqlite3_bind_double(s, n++, v); return *this; }
Q& Q::bind(std::nullptr_t) { if (ok) sqlite3_bind_null(s, n++); return *this; }
bool Q::next() { if (!ok) return false; int r = sqlite3_step(s); if (r != SQLITE_ROW && r != SQLITE_DONE) logLine(string("SQL : ") + sqlite3_errmsg(sqlite3_db_handle(s))); return r == SQLITE_ROW; }
string Q::str(int i) { auto p = (const char*)sqlite3_column_text(s, i); return p ? string(p, sqlite3_column_bytes(s, i)) : ""; }
long long Q::num(int i) { return sqlite3_column_int64(s, i); }
double Q::real(int i) { return sqlite3_column_double(s, i); }
bool Q::null(int i) { return sqlite3_column_type(s, i) == SQLITE_NULL; }
