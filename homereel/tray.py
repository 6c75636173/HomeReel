"""Icône près de l'horloge, faite directement avec l'API de Windows : aucune bibliothèque, presque aucune mémoire."""
import ctypes
import traceback
from ctypes import wintypes as w

from .core import STATIC

WM_DESTROY, WM_COMMAND, WM_APP, WM_LBUTTONUP, WM_RBUTTONUP, WM_CONTEXTMENU = 0x02, 0x111, 0x8000, 0x202, 0x205, 0x7B
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
LRESULT = ctypes.c_ssize_t
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", w.HINSTANCE), ("hIcon", w.HICON), ("hCursor", w.HANDLE), ("hbrBackground", w.HBRUSH),
                ("lpszMenuName", w.LPCWSTR), ("lpszClassName", w.LPCWSTR)]


class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT), ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                ("hIcon", w.HICON), ("szTip", w.WCHAR * 128), ("dwState", w.DWORD), ("dwStateMask", w.DWORD), ("szInfo", w.WCHAR * 256),
                ("uVersion", w.UINT), ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD), ("guidItem", ctypes.c_byte * 16),
                ("hBalloonIcon", w.HICON)]


_icon = {"data": None, "keep": None}


def api():
    u, s, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("shell32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = w.HMODULE, [w.LPCWSTR]
    u.RegisterClassW.restype, u.RegisterClassW.argtypes = w.ATOM, [ctypes.POINTER(WNDCLASS)]
    u.CreateWindowExW.restype = w.HWND
    u.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD] + [ctypes.c_int] * 4 + [w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID]
    u.DefWindowProcW.restype, u.DefWindowProcW.argtypes = LRESULT, [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.LoadImageW.restype, u.LoadImageW.argtypes = w.HANDLE, [w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT]
    u.CreatePopupMenu.restype = w.HMENU
    u.AppendMenuW.argtypes = [w.HMENU, w.UINT, ctypes.c_size_t, w.LPCWSTR]
    u.TrackPopupMenu.argtypes = [w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID]
    u.DestroyMenu.argtypes = [w.HMENU]
    u.SetForegroundWindow.argtypes = [w.HWND]
    u.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
    u.RegisterWindowMessageW.argtypes = [w.LPCWSTR]
    u.GetMessageW.argtypes = [ctypes.POINTER(w.MSG), w.HWND, w.UINT, w.UINT]
    u.TranslateMessage.argtypes = u.DispatchMessageW.argtypes = [ctypes.POINTER(w.MSG)]
    s.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATA)]
    return u, s, k


def run(on_open, on_scan, on_quit, busy):
    """Affiche l'icône et traite ses clics (ne rend la main qu'à la fin). Un échec n'empêche pas HomeReel de marcher."""
    try:
        _run(on_open, on_scan, on_quit, busy)
    except Exception:
        traceback.print_exc()


def _run(on_open, on_scan, on_quit, busy):
    u, s, k = api()
    hinst = k.GetModuleHandleW(None)
    again = u.RegisterWindowMessageW("TaskbarCreated")   # l'Explorateur a redémarré : il faut remettre l'icône
    data = NOTIFYICONDATA()

    def menu(hwnd):
        m = u.CreatePopupMenu()
        msg = busy()
        if msg:
            u.AppendMenuW(m, 0x1, 0, msg[:60])            # MF_GRAYED
            u.AppendMenuW(m, 0x800, 0, None)              # MF_SEPARATOR
        u.AppendMenuW(m, 0x1000, 1, "Ouvrir HomeReel")    # MFS_DEFAULT
        u.AppendMenuW(m, 0, 2, "Actualiser la bibliothèque")
        u.AppendMenuW(m, 0x800, 0, None)
        u.AppendMenuW(m, 0, 3, "Quitter")
        pt = w.POINT()
        u.GetCursorPos(ctypes.byref(pt))
        u.SetForegroundWindow(hwnd)                       # sinon le menu ne se ferme pas quand on clique ailleurs
        choice = u.TrackPopupMenu(m, 0x100 | 0x2, pt.x, pt.y, 0, hwnd, None)   # TPM_RETURNCMD | TPM_RIGHTBUTTON
        u.PostMessageW(hwnd, 0, 0, 0)
        u.DestroyMenu(m)
        action = {1: on_open, 2: on_scan, 3: on_quit}.get(choice)
        if action:
            action()

    def proc(hwnd, msg, wp, lp):
        try:
            if msg == WM_APP + 1:
                if lp == WM_LBUTTONUP:
                    on_open()
                elif lp == WM_RBUTTONUP:
                    menu(hwnd)
                return 0
            if msg == again:
                s.Shell_NotifyIconW(NIM_ADD, ctypes.byref(data))
                return 0
        except Exception:
            traceback.print_exc()
            return 0
        return u.DefWindowProcW(hwnd, msg, wp, lp)

    cb = WNDPROC(proc)
    cls = WNDCLASS(lpfnWndProc=cb, hInstance=hinst, lpszClassName="HomeReelTray")
    if not u.RegisterClassW(ctypes.byref(cls)):
        raise ctypes.WinError(ctypes.get_last_error())
    hwnd = u.CreateWindowExW(0, "HomeReelTray", "HomeReel", 0, 0, 0, 0, 0, None, None, hinst, None)
    if not hwnd:
        raise ctypes.WinError(ctypes.get_last_error())
    hicon = u.LoadImageW(None, str(STATIC / "icon.ico"), 1, u.GetSystemMetrics(49), u.GetSystemMetrics(50), 0x10)   # petite taille, depuis un fichier
    data.cbSize, data.hWnd, data.uID = ctypes.sizeof(data), hwnd, 1
    data.uFlags, data.uCallbackMessage, data.hIcon, data.szTip = NIF_MESSAGE | NIF_ICON | NIF_TIP, WM_APP + 1, hicon, "HomeReel"
    _icon.update(data=data, keep=(cb, cls, s))
    if not s.Shell_NotifyIconW(NIM_ADD, ctypes.byref(data)):
        print("L'icône n'a pas pu être ajoutée près de l'horloge.")
    msg = w.MSG()
    while u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
        u.TranslateMessage(ctypes.byref(msg))
        u.DispatchMessageW(ctypes.byref(msg))


def remove():
    if _icon["data"]:
        _icon["keep"][2].Shell_NotifyIconW(NIM_DELETE, ctypes.byref(_icon["data"]))
        _icon["data"] = None
