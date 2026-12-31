// Fenêtre Windows : messages, plein écran, commandes du lecteur posées sur la vidéo.
#include "ui.h"
#include <dwmapi.h>
#include <shellscalingapi.h>
#include <shobjidl.h>
#include <windowsx.h>
#include <cmath>

static ID2D1HwndRenderTarget* RT = nullptr;
static ID2D1DCRenderTarget* PRT = nullptr;
static HWND OVER = nullptr;                        // commandes du lecteur, avec transparence
static HDC MEM = nullptr; static HBITMAP DIB = nullptr; static int DW = 0, DH = 0;
static bool DIRTY = true, PDIRTY = false, HIDDEN = false; static LARGE_INTEGER FREQ, LAST, PLAST;
static WINDOWPLACEMENT PLACE{sizeof(WINDOWPLACEMENT)};

static float dpi(HWND h) { UINT d = GetDpiForWindow(h); return (d ? d : 96) / 96.f; }
static void styleFrame(HWND h) {
    BOOL dark = !APP.T().light; DwmSetWindowAttribute(h, 20, &dark, sizeof dark);
    Col c = APP.T().bg; COLORREF bg = RGB((int)(c.r * 255), (int)(c.g * 255), (int)(c.b * 255)); DwmSetWindowAttribute(h, 35, &bg, sizeof bg);   // barre de titre à la couleur du thème (Windows 11)
}
static void lostDevice() { IMG.setTarget(nullptr); APP.s.g.detach(); drop(RT); }
static bool device(HWND h) {
    if (RT) return true;
    RECT r; GetClientRect(h, &r);
    auto p = D2D1::RenderTargetProperties(); float d = dpi(h) * 96; p.dpiX = p.dpiY = d;
    if (FAILED(GS.d2d->CreateHwndRenderTarget(p, D2D1::HwndRenderTargetProperties(h, D2D1::SizeU(std::max(1L, r.right), std::max(1L, r.bottom))), &RT))) return false;
    APP.s.g.attach(RT); IMG.setTarget(RT);
    return true;
}
static float delta(LARGE_INTEGER& last, bool moving) { LARGE_INTEGER n; QueryPerformanceCounter(&n); float d = (float)(n.QuadPart - last.QuadPart) / FREQ.QuadPart; last = n; return moving ? std::min(d, .05f) : 1 / 60.f; }
static void paint(HWND h) {
    if (!device(h)) return;
    auto z = RT->GetSize(); APP.s.W = z.width; APP.s.H = z.height; APP.s.scale = dpi(h);
    static bool moving = false; APP.s.dt = delta(LAST, moving);
    RT->BeginDraw(); RT->SetTransform(D2D1::Matrix3x2F::Identity()); APP.draw();
    if (RT->EndDraw() == (HRESULT)D2DERR_RECREATE_TARGET) { lostDevice(); DIRTY = true; return; }
    moving = APP.s.moving; DIRTY = moving;
}
static void dropDib() { if (MEM) { DeleteDC(MEM); MEM = nullptr; } if (DIB) { DeleteObject(DIB); DIB = nullptr; } DW = DH = 0; }
static void paintPlayer() {                        // image avec transparence, posée au-dessus de la vidéo
    if (!APP.playing() || !OVER) return;
    RECT r; GetClientRect(APP.win, &r); POINT o{0, 0}; ClientToScreen(APP.win, &o); int w = r.right, h = r.bottom; if (w < 1 || h < 1) return;
    HDC scr = GetDC(nullptr);
    if (w != DW || h != DH || !DIB) { dropDib(); MEM = CreateCompatibleDC(scr); BITMAPINFO b{}; b.bmiHeader = {sizeof(BITMAPINFOHEADER), w, -h, 1, 32, BI_RGB}; void* bits; DIB = CreateDIBSection(scr, &b, DIB_RGB_COLORS, &bits, nullptr, 0); SelectObject(MEM, DIB); DW = w; DH = h; }
    if (!PRT) { auto p = D2D1::RenderTargetProperties(D2D1_RENDER_TARGET_TYPE_DEFAULT, D2D1::PixelFormat(DXGI_FORMAT_B8G8R8A8_UNORM, D2D1_ALPHA_MODE_PREMULTIPLIED)); if (FAILED(GS.d2d->CreateDCRenderTarget(&p, &PRT))) { ReleaseDC(nullptr, scr); return; } APP.p.g.attach(PRT); }
    float s = dpi(APP.win); PRT->SetDpi(s * 96, s * 96); PRT->BindDC(MEM, &r);
    APP.p.W = w / s; APP.p.H = h / s; APP.p.scale = s; static bool moving = false; APP.p.dt = delta(PLAST, moving);
    PRT->BeginDraw(); PRT->SetTransform(D2D1::Matrix3x2F::Identity()); PRT->Clear(D2D1::ColorF(0, 0, 0, 1 / 255.f)); APP.drawPlayer();   // presque transparent : la souris reste captée
    if (PRT->EndDraw() == (HRESULT)D2DERR_RECREATE_TARGET) { APP.p.g.detach(); drop(PRT); }
    else { POINT z{0, 0}; SIZE sz{w, h}; BLENDFUNCTION bf{AC_SRC_OVER, 0, 255, AC_SRC_ALPHA}; UpdateLayeredWindow(OVER, scr, &o, &sz, MEM, &z, 0, &bf, ULW_ALPHA); }
    ReleaseDC(nullptr, scr); moving = APP.p.moving; PDIRTY = moving;
    bool show = GetTickCount64() < APP.play.wake || MPV.paused || APP.play.panel || APP.play.count; static bool cur = true; if (show != cur) { cur = show; SetCursor(show ? LoadCursorW(nullptr, IDC_ARROW) : nullptr); }
}
static void layoutPlayer() {
    bool on = APP.playing();
    RECT r; GetClientRect(APP.win, &r);
    if (on) { SetWindowPos(APP.video, HWND_TOP, 0, 0, r.right, r.bottom, SWP_SHOWWINDOW | SWP_NOACTIVATE); if (!HIDDEN) ShowWindow(OVER, SW_SHOWNOACTIVATE); SetTimer(APP.win, 1, 250, nullptr); PDIRTY = true; }
    else { ShowWindow(OVER, SW_HIDE); ShowWindow(APP.video, SW_HIDE); KillTimer(APP.win, 1); APP.p.g.detach(); drop(PRT); dropDib(); SetFocus(APP.win); DIRTY = true; }
}
static void toggleFull() {
    HWND h = APP.win; DWORD st = GetWindowLongW(h, GWL_STYLE);
    if (!APP.full) { MONITORINFO mi{sizeof mi}; GetWindowPlacement(h, &PLACE); GetMonitorInfoW(MonitorFromWindow(h, MONITOR_DEFAULTTONEAREST), &mi); APP.full = true; SetWindowLongW(h, GWL_STYLE, st & ~WS_OVERLAPPEDWINDOW); auto& q = mi.rcMonitor; SetWindowPos(h, HWND_TOP, q.left, q.top, q.right - q.left, q.bottom - q.top, SWP_NOOWNERZORDER | SWP_FRAMECHANGED); }
    else { APP.full = false; SetWindowLongW(h, GWL_STYLE, st | WS_OVERLAPPEDWINDOW); SetWindowPlacement(h, &PLACE); SetWindowPos(h, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOOWNERZORDER | SWP_FRAMECHANGED); }
    if (APP.playing()) layoutPlayer();
}
static string chooseFolder() {
    string r; IFileOpenDialog* d = nullptr;
    if (FAILED(CoCreateInstance(CLSID_FileOpenDialog, nullptr, CLSCTX_ALL, IID_PPV_ARGS(&d)))) return r;
    DWORD o; d->GetOptions(&o); d->SetOptions(o | FOS_PICKFOLDERS | FOS_FORCEFILESYSTEM); d->SetTitle(L"Choisir un dossier de films ou de séries");
    IShellItem* i = nullptr; PWSTR p = nullptr;
    if (SUCCEEDED(d->Show(APP.win)) && SUCCEEDED(d->GetResult(&i))) { if (SUCCEEDED(i->GetDisplayName(SIGDN_FILESYSPATH, &p))) { r = utf8(p); CoTaskMemFree(p); } i->Release(); }
    d->Release(); return r;
}
static void savePlace(HWND h) { if (APP.full) { APP.full = false; } else GetWindowPlacement(h, &PLACE); auto& r = PLACE.rcNormalPosition; CFG["natif_fenetre"] = {r.left, r.top, r.right - r.left, r.bottom - r.top, PLACE.showCmd == SW_SHOWMAXIMIZED ? 1 : 0}; saveCfg(); }

static LRESULT CALLBACK proc(HWND h, UINT m, WPARAM w, LPARAM l) {
    Stage& st = h == OVER ? APP.p : APP.s; bool main = h == APP.win;
    switch (m) {
        case WM_MOUSEMOVE: { TRACKMOUSEEVENT t{sizeof t, TME_LEAVE, h, 0}; TrackMouseEvent(&t); float s = dpi(APP.win); APP.mouse(st, GET_X_LPARAM(l) / s, GET_Y_LPARAM(l) / s); return 0; }
        case WM_MOUSELEAVE: st.mx = st.my = -1; st.hover.clear(); (h == OVER ? PDIRTY : DIRTY) = true; return 0;
        case WM_LBUTTONDOWN: case WM_LBUTTONDBLCLK: SetCapture(h); if (h == OVER) SetFocus(APP.win); APP.press(st, false); return 0;
        case WM_LBUTTONUP: ReleaseCapture(); APP.release(st); return 0;
        case WM_RBUTTONDOWN: APP.press(st, true); return 0;
        case WM_RBUTTONUP: if (auto z = st.at(st.mx, st.my); z && z->right) { auto f = z->right; f(); DIRTY = true; } return 0;
        case WM_XBUTTONUP: if (GET_XBUTTON_WPARAM(w) == XBUTTON1) { if (APP.playing()) APP.stop(); else APP.back(); } return TRUE;
        case WM_SETCURSOR: if (LOWORD(l) == HTCLIENT) { if (h == OVER && !(GetTickCount64() < APP.play.wake || MPV.paused || APP.play.panel || APP.play.count)) { SetCursor(nullptr); return TRUE; } auto z = st.byId(st.hover); SetCursor(LoadCursorW(nullptr, z && (z->id == "q" || z->id == "key" || z->id == "dlgf" || z->id == "pin") ? IDC_IBEAM : z && z->click && z->id != "screen" && z->id != "veil" ? IDC_HAND : IDC_ARROW)); return TRUE; } break;
        case WM_MOUSEWHEEL: APP.wheel(GET_WHEEL_DELTA_WPARAM(w) * 1.0f, GetKeyState(VK_SHIFT) < 0); return 0;
        case WM_MOUSEHWHEEL: APP.wheel((float)GET_WHEEL_DELTA_WPARAM(w), true); return 0;
        case WM_MOUSEACTIVATE: if (h == OVER) { SetForegroundWindow(APP.win); return MA_NOACTIVATE; } break;
    }
    if (h == OVER && (m == WM_KEYDOWN || m == WM_SYSKEYDOWN || m == WM_CHAR)) return SendMessageW(APP.win, m, w, l);   // le clavier va toujours à la fenêtre principale
    if (!main) return DefWindowProcW(h, m, w, l);
    switch (m) {
        case WM_PAINT: { PAINTSTRUCT p; BeginPaint(h, &p); EndPaint(h, &p); DIRTY = true; return 0; }
        case WM_ERASEBKGND: return 1;
        case WM_SIZE: HIDDEN = w == SIZE_MINIMIZED;
            if (HIDDEN) { IMG.clear(); if (APP.playing()) ShowWindow(OVER, SW_HIDE); return 0; }   // fenêtre réduite : les images quittent la mémoire
            if (RT) RT->Resize(D2D1::SizeU(std::max(1, (int)LOWORD(l)), std::max(1, (int)HIWORD(l)))); if (APP.playing()) layoutPlayer(); DIRTY = true; return 0;
        case WM_MOVE: if (APP.playing()) PDIRTY = true; return 0;
        case WM_DPICHANGED: { auto r = (RECT*)l; lostDevice(); SetWindowPos(h, nullptr, r->left, r->top, r->right - r->left, r->bottom - r->top, SWP_NOZORDER | SWP_NOACTIVATE); DIRTY = true; return 0; }
        case WM_GETMINMAXINFO: { float s = dpi(h); auto i = (MINMAXINFO*)l; i->ptMinTrackSize = {(LONG)(680 * s), (LONG)(480 * s)}; return 0; }
        case WM_KEYDOWN: case WM_SYSKEYDOWN: if (m == WM_SYSKEYDOWN && w != VK_F10 && w != VK_RETURN) break; if (m == WM_SYSKEYDOWN && w == VK_RETURN) { toggleFull(); return 0; } if (APP.key((int)w, GetKeyState(VK_CONTROL) < 0, GetKeyState(VK_SHIFT) < 0, l & (1 << 30))) { MSG q; if (w == VK_OEM_2 || w == VK_DIVIDE) PeekMessageW(&q, h, WM_CHAR, WM_CHAR, PM_REMOVE); return 0; } break;
        case WM_CHAR: APP.chr((wchar_t)w); return 0;
        case WM_TIMER: if (w == 2) KillTimer(h, 2); APP.tick(); return 0;
        case WM_APP + 1: APP.runQueue(); return 0;
        case WM_APP + 2: APP.onMpv(); return 0;
        case WM_APP + 3: DIRTY = true; return 0;
        case WM_APP + 9: styleFrame(h); DIRTY = true; return 0;
        case WM_POWERBROADCAST: if (w == PBT_APMSUSPEND && APP.playing()) APP.save(); return TRUE;
        case WM_QUERYENDSESSION: APP.closing(); return TRUE;
        case WM_CLOSE: APP.closing(); APP.play.on = false; savePlace(h); ShowWindow(OVER, SW_HIDE); DestroyWindow(h); return 0;
        case WM_DESTROY: PostQuitMessage(0); return 0;
    }
    return DefWindowProcW(h, m, w, l);
}

static void findBase() {
    wchar_t b[MAX_PATH]; DWORD n = GetEnvironmentVariableW(L"HOMEREEL_HOME", b, MAX_PATH);
    if (n && n < MAX_PATH) { BASE = normPath(utf8(b)); return; }
    GetModuleFileNameW(nullptr, b, MAX_PATH); string d = parentDir(utf8(b)), q = d;
    for (int i = 0; i < 3 && !q.empty(); i++, q = parentDir(q)) if (fileExists(q + "\\homereel.db") || fileExists(q + "\\config.json")) { BASE = q; return; }   // à côté du projet existant : même bibliothèque
    BASE = d;
    if (!writeFile(d + "\\.essai", "x")) { GetEnvironmentVariableW(L"LOCALAPPDATA", b, MAX_PATH); BASE = utf8(b) + "\\HomeReel"; } else DeleteFileW(wide(d + "\\.essai").c_str());
}
int WINAPI wWinMain(HINSTANCE inst, HINSTANCE, PWSTR, int show) {
    findBase();
    size_t hash = std::hash<string>()(lower(BASE)); HANDLE mx = CreateMutexW(nullptr, FALSE, (L"HomeReelNatif" + std::to_wstring(hash)).c_str());
    if (GetLastError() == ERROR_ALREADY_EXISTS) { if (HWND o = FindWindowW(L"HomeReelNatif", nullptr)) { if (IsIconic(o)) ShowWindow(o, SW_RESTORE); SetForegroundWindow(o); } return 0; }   // déjà ouvert : on le remet devant
    for (auto s : {"", "\\cache", "\\custom"}) CreateDirectoryW(wide(BASE + s).c_str(), nullptr);
    (void)CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED); QueryPerformanceFrequency(&FREQ); QueryPerformanceCounter(&LAST); PLAST = LAST;
    loadCfg(); initDb();
    if (!GS.init()) { MessageBoxW(nullptr, L"Direct2D n’est pas disponible sur ce PC.", L"HomeReel", MB_ICONERROR); return 1; }
    HICON ico = LoadIconW(inst, MAKEINTRESOURCEW(1)); WNDCLASSEXW c{sizeof c}; c.lpfnWndProc = proc; c.hInstance = inst; c.hIcon = c.hIconSm = ico; c.lpszClassName = L"HomeReelNatif"; RegisterClassExW(&c); c.style = 0; c.hbrBackground = (HBRUSH)GetStockObject(BLACK_BRUSH); c.lpfnWndProc = DefWindowProcW; c.lpszClassName = L"HomeReelVideo"; RegisterClassExW(&c); c.lpfnWndProc = proc; c.lpszClassName = L"HomeReelCommandes"; c.hbrBackground = nullptr; RegisterClassExW(&c);
    float sc = GetDpiForSystem() / 96.f; int x = CW_USEDEFAULT, y = CW_USEDEFAULT, w = (int)(1280 * sc), h = (int)(820 * sc); bool maxi = false;
    if (auto f = CFG.value("natif_fenetre", json::array()); f.is_array() && f.size() == 5) { RECT r{f[0].get<int>(), f[1].get<int>(), f[0].get<int>() + f[2].get<int>(), f[1].get<int>() + f[3].get<int>()}; if (MonitorFromRect(&r, MONITOR_DEFAULTTONULL) && f[2].get<int>() > 300) { x = r.left; y = r.top; w = r.right - r.left; h = r.bottom - r.top; maxi = f[4].get<int>() == 1; } }
    APP.redraw = [] { DIRTY = true; }; APP.redrawPlayer = [] { PDIRTY = true; }; APP.layoutPlayer = layoutPlayer; APP.toggleFull = toggleFull; APP.chooseFolder = chooseFolder;
    APP.win = CreateWindowExW(0, L"HomeReelNatif", L"HomeReel", WS_OVERLAPPEDWINDOW | WS_CLIPCHILDREN, x, y, w, h, nullptr, nullptr, inst, nullptr);
    APP.video = CreateWindowExW(0, L"HomeReelVideo", L"", WS_CHILD | WS_CLIPSIBLINGS, 0, 0, 10, 10, APP.win, nullptr, inst, nullptr);
    OVER = CreateWindowExW(WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW, L"HomeReelCommandes", L"", WS_POPUP, 0, 0, 10, 10, APP.win, nullptr, inst, nullptr);
    APP.start(); styleFrame(APP.win); IMG.start([] { PostMessageW(APP.win, WM_APP + 3, 0, 0); });
    ShowWindow(APP.win, maxi ? SW_SHOWMAXIMIZED : show); UpdateWindow(APP.win);
    MSG m; bool run = true; ULONGLONG toast = 0;
    while (run) {
        while (PeekMessageW(&m, nullptr, 0, 0, PM_REMOVE)) { if (m.message == WM_QUIT) { run = false; break; } TranslateMessage(&m); DispatchMessageW(&m); }
        if (!run) break;
        if (APP.toastEnd != toast) { toast = APP.toastEnd; if (toast && !APP.playing()) SetTimer(APP.win, 2, 3650, nullptr); }
        bool d = DIRTY && !HIDDEN && !APP.playing(), p = PDIRTY && !HIDDEN && APP.playing();
        if (d) paint(APP.win); if (p) { paintPlayer(); DwmFlush(); }
        if (!(DIRTY && !HIDDEN && !APP.playing()) && !(PDIRTY && !HIDDEN && APP.playing())) WaitMessage();   // rien ne bouge : aucun travail
    }
    stopScan(); IMG.stop(); lostDevice(); CloseHandle(mx); CoUninitialize();
    ExitProcess(0);
}
