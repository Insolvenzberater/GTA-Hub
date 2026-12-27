"""1.5.12 (27.12.): Der virtuelle Controller drückt nur für GTA, nie in Windows.

Windows 11 lässt sich selbst mit dem Controller bedienen: Ist die Taskleiste, das Tray, das Startmenü oder eine Windows-App
(Einstellungen, Store …) vorne, wandert dort die Markierung mit, A klickt und öffnet in Textfeldern die Bildschirmtastatur.
Das geht an Steam vorbei, steamhold hilft hier also nicht. Betroffen ist nur, was gerade den Fokus hat. Darum fragt
vigem.Pad vor jedem Druck hier nach:

  so ein Fenster ist vorne   ->  warten, der Controller bleibt losgelassen
  5 s keine Maus/Taste       ->  den Fokus an ein unsichtbares eigenes Fenster geben, das auf nichts reagiert
  spätestens nach 30 s       ->  auch so (nach 120 s ohne Bewegung wirft GTA einen raus)

Apps bekommen den Fokus danach zurück, Tray und Startmenü nicht: Die sind dann ohnehin zu."""
import ctypes
import threading
from ctypes import wintypes

from . import clock, winapi
from .log import protokoll

RUHE = 5000                              # ms ohne Maus und Tastatur
LAENGSTENS = 30000                       # ms, alle Wartezeiten kurz hintereinander zusammen
ZUSAMMEN = 20000                         # ms: was näher beieinander liegt, zählt zusammen
ZURUECK = 3000                           # ms nach dem letzten Druck bekommt die App den Fokus wieder

LEISTE = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "TopLevelWindowForOverflowXamlIsland", "XamlExplorerHostIslandWindow",
          "ControlCenterWindow"}
LEISTE_EXE = {"startmenuexperiencehost.exe", "searchhost.exe", "shellexperiencehost.exe", "shellhost.exe",
              "textinputhost.exe", "tabtip.exe", "lockapp.exe"}
APP = {"ApplicationFrameWindow", "Windows.UI.Core.CoreWindow", "WinUIDesktopWin32WindowClass"}
FELD = ("InputSite", "DesktopChildSiteBridge", "DesktopWindowContentBridge", "CoreWindow")


class _Gui(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("flags", wintypes.DWORD), ("aktiv", wintypes.HWND), ("fokus", wintypes.HWND),
                ("maus", wintypes.HWND), ("menue", wintypes.HWND), ("zieh", wintypes.HWND), ("cursor", wintypes.HWND),
                ("feld", wintypes.RECT)]


_u = ctypes.WinDLL("user32")             # eigene Kopie: die Typen hier gelten nur für diese Datei
_u.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(_Gui)]
_u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                               ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]
_u.CreateWindowExW.restype = wintypes.HWND
_u.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]

_lock = threading.Lock()
_neutral = 0                             # unsichtbares eigenes Fenster
_gewartet, _zuletzt = 0.0, -ZUSAMMEN     # ms zusammen, Ende der letzten Wartezeit
_app, _app_um = 0, 0.0                   # bekommt den Fokus zurück; wann zuletzt gedrückt wurde


def fenster_anlegen() -> None:
    """Aus dem Fokus-Wächter: Das Fenster gehört dem Thread, der seine Nachrichten abholt."""
    global _neutral
    links, oben = _u.GetSystemMetrics(76), _u.GetSystemMetrics(77)          # linke obere Ecke aller Bildschirme
    _neutral = _u.CreateWindowExW(0x80, "STATIC", "GTA Hub", 0x80000000, links - 50, oben - 50, 1, 1, None, None, None, None) or 0
    if _neutral:
        _u.ShowWindow(_neutral, 4)       # SW_SHOWNOACTIVATE – gleich sichtbar angelegt nähme es sich den Fokus
    else:
        protokoll("Controller: Das neutrale Fenster ließ sich nicht anlegen")


def art(h) -> str:
    """Würde Fenster h auf den Controller reagieren? "leiste" = Taskleiste, Tray, Startmenü …, "app" = Windows-App, "" = nein."""
    if not h or h == _neutral:
        return ""
    k = winapi.fenster_klasse(h)
    if k in LEISTE or winapi.prozess_name(winapi.fenster_pid(h)) in LEISTE_EXE:
        return "leiste"
    if k in APP:
        return "app"
    g = _Gui(cbSize=ctypes.sizeof(_Gui))
    if _u.GetGUIThreadInfo(0, ctypes.byref(g)) and g.fokus and any(x in winapi.fenster_klasse(g.fokus) for x in FELD):
        return "app"
    return ""


def stoert() -> bool:
    return bool(art(winapi.vordergrund()))


def warten() -> None:
    """Vor jedem Druck: kehrt zurück, sobald kein Windows-Fenster mehr mithört."""
    global _gewartet, _zuletzt, _app_um
    _app_um = clock.jetzt()
    if not stoert():
        return
    with _lock:
        beginn = clock.jetzt()
        if beginn - _zuletzt >= ZUSAMMEN:
            _gewartet = 0.0
            protokoll("Controller: Ein Windows-Menü oder eine Windows-App ist vorne – warte, damit nichts darin landet")
        while stoert():
            if winapi.leerlauf_ms() >= RUHE or _gewartet + clock.jetzt() - beginn >= LAENGSTENS:
                _ausweichen()
                break
            clock.schlafen(50)
        _zuletzt = clock.jetzt()
        _gewartet += _zuletzt - beginn
        _app_um = _zuletzt


def _ausweichen() -> None:
    global _app
    h = winapi.vordergrund()
    was = art(h)
    if not was:
        return
    if not _neutral or not winapi.aktivieren(_neutral):
        protokoll("Controller: Das Windows-Fenster gab den Fokus nicht ab")
        return
    if was == "app":
        if not _app:
            threading.Thread(target=_zurueckgeben, name="Fokus zurück", daemon=True).start()
        _app = h


def _zurueckgeben() -> None:
    """Kurz nach dem letzten Druck – außer du hast inzwischen selbst etwas angeklickt."""
    global _app
    clock.schlafen(200)
    while clock.jetzt() - _app_um < ZURUECK:
        if winapi.vordergrund() != _neutral:
            break
        clock.schlafen(100)
    h, _app = _app, 0
    if winapi.vordergrund() == _neutral and winapi.existiert(h):
        winapi.aktivieren(h)
