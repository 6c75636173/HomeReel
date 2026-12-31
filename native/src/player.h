// Lecture : libmpv, chargé seulement au premier film.
#pragma once
#include "base.h"

struct Track { int id = 0; char type = 'a'; string lang, title, codec; bool sel = false, ext = false, forced = false, def = false; string label() const; };
struct Chapter { double t = 0; string name; };

struct Player {
    bool active = false, loaded = false, paused = false, busy = true, eof = false, muted = false;
    double pos = 0, dur = 0, speed = 1, volume = 100;
    vector<Track> tracks; vector<Chapter> chapters;
    string error, hw;
    bool open(HWND host, const string& path, double start, const string& lang, const vector<string>& extraSubs, std::function<void()> wake);
    void close();
    bool poll();                       // lit les nouvelles de mpv ; vrai si l'affichage doit changer
    void toggle(); void seek(double t); void setVolume(double v); void setMute(bool m); void setSpeed(double s);
    void select(char type, int id);    // 0 : aucun
    void option(const char* name, const string& value);
    void liftSubs(int pos);            // remonte les sous-titres au-dessus des commandes (100 : en bas)
private:
    void* h = nullptr; string want; double startAt = 0; bool picked = false; unsigned long long loadedAt = 0; int subPos = 100;
    void readTracks(void* node); void pick(); void choose(char type, int id);
};
extern Player MPV;
string langName(const string& code);
string normLang(const string& code);
string CFG_mpv(const string& key);        // réglage facultatif « mpv_xxx » de config.json
