"""Windows-Funktionen (ctypes): Fenster, Prozesse, Tastatur/Maus senden, BlockInput.

Alles, was AutoHotkey eingebaut hatte (WinExist, WinActivate, Send, BlockInput …), hier
direkt über die Windows-API – ohne Zusatzpakete.
"""
import ctypes
import os
import threading
import time
import winreg
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")
shell32 = ctypes.WinDLL("shell32")

HWND = wintypes.HWND
LPARAM = wintypes.LPARAM
WPARAM = wintypes.WPARAM
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, HWND, LPARAM)

# --- Signaturen (Zeiger-Rückgaben MÜSSEN gesetzt sein, sonst 64-Bit-Fehler) ---
user32.EnumWindows.argtypes = [WNDENUMPROC, LPARAM]
user32.GetForegroundWindow.restype = HWND
user32.GetShellWindow.restype = HWND
user32.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.IsWindowVisible.argtypes = [HWND]
user32.IsWindow.argtypes = [HWND]
user32.IsIconic.argtypes = [HWND]
user32.ShowWindow.argtypes = [HWND, ctypes.c_int]
user32.ShowWindowAsync.argtypes = [HWND, ctypes.c_int]
user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR, ctypes.c_void_p]
user32.MonitorFromWindow.argtypes = [HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HMONITOR
user32.SetForegroundWindow.argtypes = [HWND]
user32.BringWindowToTop.argtypes = [HWND]
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextLengthW.argtypes = [HWND]
user32.GetClassNameW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowLongPtrW.argtypes = [HWND, ctypes.c_int]
user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowLongPtrW.argtypes = [HWND, ctypes.c_int, ctypes.c_ssize_t]
user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
user32.SetWindowPlacement.argtypes = [HWND, ctypes.c_void_p]
user32.GetWindowPlacement.argtypes = [HWND, ctypes.c_void_p]
user32.PostMessageW.argtypes = [HWND, wintypes.UINT, wintypes.WPARAM, LPARAM]
user32.EnumChildWindows.argtypes = [HWND, WNDENUMPROC, LPARAM]
user32.ScreenToClient.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
user32.SetWindowPos.argtypes = [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetClientRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.BlockInput.argtypes = [wintypes.BOOL]
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.VkKeyScanW.argtypes = [wintypes.WCHAR]
user32.VkKeyScanW.restype = ctypes.c_short
user32.GetLastInputInfo.argtypes = [ctypes.c_void_p]
kernel32.GetTickCount.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.GetCurrentThread.restype = wintypes.HANDLE
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.SetThreadPriority.argtypes = [wintypes.HANDLE, ctypes.c_int]
dwmapi.DwmGetWindowAttribute.argtypes = [HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
dwmapi.DwmSetWindowAttribute.argtypes = [HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]

GTA_EXE = ("gta5_enhanced.exe", "gta5.exe")
GTA_ENHANCED = ("gta5_enhanced.exe",)

# Eigene Tastendrücke tragen diese Markierung (der eigene Tastatur-Hook übergeht sie)
MARKE = 0x47544148          # "GTAH"


# ==============================================================================
# PROZESSE
# ==============================================================================

_namen_cache: dict = {}
_namen_lock = threading.Lock()


def prozess_pfad(pid: int) -> str:
    h = kernel32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(1024)
        n = wintypes.DWORD(1024)
        if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)):
            return buf.value
        return ""
    finally:
        kernel32.CloseHandle(h)


def prozess_name(pid: int) -> str:
    """Name der .exe (klein geschrieben). Kurz gecacht – Fenster-Suche läuft oft."""
    jetzt = time.monotonic()
    with _namen_lock:
        e = _namen_cache.get(pid)
        if e and jetzt - e[1] < 2.0:
            return e[0]
    name = os.path.basename(prozess_pfad(pid)).lower()
    with _namen_lock:
        if len(_namen_cache) > 500:
            _namen_cache.clear()
        _namen_cache[pid] = (name, jetzt)
    return name


def fenster_pid(hwnd) -> int:
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


# ==============================================================================
# FENSTER
# ==============================================================================

def fenster_liste(nur_sichtbare: bool = True) -> list:
    """Alle Hauptfenster in Z-Reihenfolge (oberstes zuerst), wie WinGetList."""
    erg = []

    def cb(hwnd, _):
        if not nur_sichtbare or user32.IsWindowVisible(hwnd):
            erg.append(hwnd)
        return True
    user32.EnumWindows(WNDENUMPROC(cb), 0)
    return erg


def finde_fenster(exe_namen=GTA_EXE, klasse: str = "") -> int:
    """Erstes sichtbares Fenster eines dieser Programme (wie WinExist('ahk_exe …'))."""
    for hwnd in fenster_liste():
        if klasse and fenster_klasse(hwnd) != klasse:
            continue
        if not exe_namen or prozess_name(fenster_pid(hwnd)) in exe_namen:
            return hwnd
    return 0


def gta_fenster() -> int:
    return finde_fenster(GTA_EXE)


def vordergrund() -> int:
    return user32.GetForegroundWindow() or 0


def ist_aktiv(hwnd) -> bool:
    return bool(hwnd) and vordergrund() == hwnd


def gta_aktiv() -> bool:
    fg = vordergrund()
    return bool(fg) and prozess_name(fenster_pid(fg)) in GTA_EXE


def existiert(hwnd) -> bool:
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def sichtbar(hwnd) -> bool:
    return bool(hwnd) and bool(user32.IsWindowVisible(hwnd))


def minimiert(hwnd) -> bool:
    return bool(user32.IsIconic(hwnd))


def hat_besitzer(hwnd) -> bool:
    """Gehört zu einem anderen Fenster (Menü, Popup) – kein eigenständiges Hauptfenster."""
    return bool(user32.GetWindow(HWND(hwnd), 4))                    # GW_OWNER


def bedienbar(hwnd) -> bool:
    """Nimmt das Fenster Klicks und Tasten an? Nicht, solange ein eigener Dialog davor offen ist."""
    return bool(user32.IsWindowEnabled(HWND(hwnd)))


def fenster_titel(hwnd) -> str:
    n = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def fenster_klasse(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def ex_style(hwnd) -> int:
    return user32.GetWindowLongPtrW(hwnd, -20)          # GWL_EXSTYLE


def verborgen_uwp(hwnd) -> bool:
    cloaked = wintypes.DWORD(0)
    dwmapi.DwmGetWindowAttribute(hwnd, 14, ctypes.byref(cloaked), 4)   # DWMWA_CLOAKED
    return bool(cloaked.value)


user32.GetWindow.argtypes = [HWND, wintypes.UINT]
user32.GetWindow.restype = HWND


def verdeckt(hwnd, rechteck, ausser=()) -> bool:
    """Wunsch 20.12.: Liegt ein anderes sichtbares Fenster über hwnd und überlappt rechteck (x, y, b, h)?
    Geht die Z-Reihenfolge von hwnd nach oben durch. Nicht mit: unsichtbare, minimierte, „verhüllte“ (UWP)
    und durchklickbare Fenster (WS_EX_TRANSPARENT – Overlays von Discord, Steam, NVIDIA …) sowie ausser."""
    x, y, b, h = rechteck
    w = user32.GetWindow(hwnd, 3)                         # GW_HWNDPREV: das nächste Fenster darüber
    n = 0
    while w and n < 400:
        n += 1
        if w not in ausser and user32.IsWindowVisible(w) and not user32.IsIconic(w) \
                and not (ex_style(w) & 0x20) and not verborgen_uwp(w):
            r = fenster_rechteck(w)
            if r and r[2] > 1 and r[3] > 1 and r[0] < x + b and x < r[0] + r[2] and r[1] < y + h and y < r[1] + r[3]:
                return True
        w = user32.GetWindow(w, 3)
    return False


def innen_rechteck(hwnd):
    """Innenbereich (ohne Rahmen) in Bildschirm-Koordinaten -> (x, y, b, h) oder None."""
    r = wintypes.RECT()
    if not user32.GetClientRect(hwnd, ctypes.byref(r)):
        return None
    p = wintypes.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(p))
    return p.x, p.y, r.right - r.left, r.bottom - r.top


def fenster_rechteck(hwnd):
    r = wintypes.RECT()
    if not user32.GetWindowRect(hwnd, ctypes.byref(r)):
        return None
    return r.left, r.top, r.right - r.left, r.bottom - r.top


gewollt = 0                      # 1.2.12: Fenster, das der Hub zuletzt mit Absicht nach vorne geholt hat (Lib/focus.py)


_alt_um = 0                              # wann aktivieren() zuletzt selbst Alt getippt hat (GetTickCount)


def aktivieren(hwnd) -> bool:
    """Wie WinActivate: Fenster sicher nach vorne holen."""
    global gewollt
    if not existiert(hwnd):
        return False
    gewollt = hwnd
    entparken(hwnd)
    if minimiert(hwnd):
        user32.ShowWindow(hwnd, 9)                      # SW_RESTORE
    if vordergrund() == hwnd:
        return True
    eigen = kernel32.GetCurrentThreadId()
    fg = vordergrund()
    threads = {user32.GetWindowThreadProcessId(fg, None) if fg else 0,
               user32.GetWindowThreadProcessId(hwnd, None)}
    verbunden = [t for t in threads if t and t != eigen and user32.AttachThreadInput(eigen, t, True)]
    try:
        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)
    finally:
        for t in verbunden:
            user32.AttachThreadInput(eigen, t, False)
    if vordergrund() != hwnd:
        # Letzter Versuch wie bei AutoHotkey: kurz Alt tippen, dann nochmal
        global _alt_um
        user32.keybd_event(0x12, 0, 0, MARKE)
        user32.keybd_event(0x12, 0, 2, MARKE)
        _alt_um = kernel32.GetTickCount()
        user32.SetForegroundWindow(hwnd)
    return vordergrund() == hwnd


def zurueckgeben(hwnd, ms: int = 400, gilt=lambda: True) -> bool:
    """1.1.104: Nach dem Chatten GTA wieder nach vorne. Der Hub war gerade selbst vorne und darf das direkt – ohne sich wie
    in aktivieren() an die Eingabe von GTA zu koppeln: das dauerte 1,5–3 s, wenn GTA gerade träge antwortet.
    gilt() -> False: hat sich erledigt (Chat schon wieder offen), dann nichts mehr nach vorne holen."""
    import time as _t
    global gewollt
    if not existiert(hwnd) or not gilt():
        return False
    gewollt = hwnd
    entparken(hwnd)
    if not minimiert(hwnd):
        ende = _t.monotonic() + ms / 1000
        if vordergrund() != hwnd:
            user32.SetForegroundWindow(hwnd)
        while _t.monotonic() < ende:
            if vordergrund() == hwnd:
                return True
            if not gilt():
                return False
            _t.sleep(0.005)
    return aktivieren(hwnd)


_vorrang = False


def vorrang(an: bool) -> None:
    """1.1.104: Solange man chattet, kommt der Hub vor GTA an die Reihe. Lastet GTA den Prozessor aus, stand die
    Oberfläche sonst bis zu 2 s still (Video vom 24.12.). Danach wieder normal."""
    global _vorrang
    if an != _vorrang:
        _vorrang = an
        kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x8000 if an else 0x20)   # ABOVE_NORMAL / NORMAL


def vordergrund_sperren(an: bool) -> bool:
    """Solange der Hub vorne ist: andere Programme dürfen sich nicht nach vorne holen (Windows hebt das bei Alt oder
    einem Klick woanders selbst wieder auf)."""
    return bool(user32.LockSetForegroundWindow(1 if an else 2))


def gta_passiv(zurueck: int = 0) -> bool:
    """GTA nicht mehr vorne – wie Raustabben (Wunsch 12.12.): Fokus an zurueck (das Fenster von vorher,
    wenn es das noch sichtbar gibt), sonst an den Desktop. Kein Minimieren: GTA bleibt sichtbar
    (Bilderkennung von Arena War) und läuft weiter (Pause im Hintergrund ist aus), nur stumm."""
    g = gta_fenster()
    if not g or vordergrund() != g:
        return False
    ok = zurueck and zurueck != g and existiert(zurueck) and user32.IsWindowVisible(zurueck) and not minimiert(zurueck)
    ziel = zurueck if ok else user32.GetShellWindow()
    if not ziel:
        return False
    eigen = kernel32.GetCurrentThreadId()
    threads = {user32.GetWindowThreadProcessId(g, None), user32.GetWindowThreadProcessId(ziel, None)}
    verbunden = [t for t in threads if t and t != eigen and user32.AttachThreadInput(eigen, t, True)]
    try:
        user32.SetForegroundWindow(ziel)                  # ohne Alt-Tipp: der ginge an GTA
    finally:
        for t in verbunden:
            user32.AttachThreadInput(eigen, t, False)
    return vordergrund() != g


def gta_wegpacken(zurueck: int = 0) -> bool:
    """Cashflow zwischen den Eingaben (12.12.: nur den Fokus wegnehmen reichte nicht – randlos im Vollbild
    blieb GTA einfach sichtbar): erst den Fokus ans Fenster von vorher (sonst Desktop), dann GTA minimieren.
    Async, damit ein beschäftigtes GTA den Hub nicht aufhält. aktivieren() holt es wieder zurück."""
    g = gta_fenster()
    if not g or minimiert(g):
        return False
    if geparkt(g) and vordergrund() != g:
        return True                                     # steht schon unsichtbar neben dem Bildschirm
    if vordergrund() == g:
        gta_passiv(zurueck)
    # Noch vorne: SW_MINIMIZE (Windows gibt den Fokus ans nächste Fenster), sonst ohne Fokuswechsel
    user32.ShowWindowAsync(g, 6 if vordergrund() == g else 7)   # SW_MINIMIZE / SW_SHOWMINNOACTIVE
    return True


def warte_aktiv(hwnd, sekunden: float) -> bool:
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if vordergrund() == hwnd:
            return True
        time.sleep(0.05)
    return vordergrund() == hwnd


def minimieren(hwnd) -> None:
    if existiert(hwnd):
        user32.PostMessageW(hwnd, 0x0112, 0xF020, 0)    # WM_SYSCOMMAND, SC_MINIMIZE


def ohne_fokus_zeigen(hwnd) -> None:
    user32.ShowWindow(hwnd, 4)                          # SW_SHOWNOACTIVATE


def ganz_hinten(hwnd) -> None:
    """Ohne Fokus hinter alle anderen Fenster (aus dem Minimieren geholt) – so liefert GTA ein Bild, ohne zu stören."""
    user32.ShowWindowAsync(HWND(int(hwnd)), 4)
    user32.SetWindowPos(HWND(int(hwnd)), HWND(1), 0, 0, 0, 0, 0x4013)   # HWND_BOTTOM; NOSIZE|NOMOVE|NOACTIVATE|ASYNC


def ohne_aktivierung(hwnd, an: bool) -> None:
    """1.1.67: Fenster darf sich nicht nach vorne holen (WS_EX_NOACTIVATE). Chromium holt sich sonst beim Drücken über
    die Bedienungshilfe den Fokus – mit diesem Stil nicht (gemessen). Immer wieder ausschalten."""
    if existiert(hwnd):
        st = user32.GetWindowLongW(HWND(int(hwnd)), -20)
        neu = st | 0x08000000 if an else st & ~0x08000000
        if neu != st:
            user32.SetWindowLongW(HWND(int(hwnd)), -20, neu)


_unsichtbar = {}                     # hwnd -> ursprünglicher erweiterter Stil


def unsichtbar(hwnd, an: bool) -> None:
    """Wunsch 18.12.: Fenster durchsichtig (Alpha 0) und durchklickbar – es kann vorne sein, ohne dass man es sieht
    oder hineinklickt. PrintWindow und Klicks per Nachricht gehen weiter. an=False stellt den alten Stil wieder her."""
    if not existiert(hwnd):
        _unsichtbar.pop(int(hwnd), None)
        return
    h = int(hwnd)
    if an:
        if h in _unsichtbar:
            return
        alt = user32.GetWindowLongW(HWND(h), -20)                   # GWL_EXSTYLE
        _unsichtbar[h] = alt
        user32.SetWindowLongW(HWND(h), -20, alt | 0x80000 | 0x20)   # WS_EX_LAYERED | WS_EX_TRANSPARENT
        user32.SetLayeredWindowAttributes(HWND(h), 0, 0, 2)        # LWA_ALPHA = 0
    elif h in _unsichtbar:
        alt = _unsichtbar.pop(h)
        if alt & 0x80000:
            user32.SetLayeredWindowAttributes(HWND(h), 0, 255, 2)
        user32.SetWindowLongW(HWND(h), -20, alt)


def wieder_sichtbar(hwnd) -> bool:
    """1.1.69: Ist der Hub abgestürzt, während er ein Fenster verdeckt hielt, blieb es unsichtbar und durchklickbar.
    Nur wenn genau das der Fall ist (Alpha 0 + durchklickbar, nicht gerade von uns), zurück auf normal. -> etwas getan"""
    h = int(hwnd or 0)
    if not h or h in _unsichtbar or not existiert(h):
        return False
    st = user32.GetWindowLongW(HWND(h), -20)
    neu = st & ~0x08000000
    if st & 0x80000 and st & 0x20:
        alpha, art = ctypes.c_ubyte(255), wintypes.DWORD(0)
        if user32.GetLayeredWindowAttributes(HWND(h), None, ctypes.byref(alpha), ctypes.byref(art)) and art.value & 2 and not alpha.value:
            user32.SetLayeredWindowAttributes(HWND(h), 0, 255, 2)
            neu &= ~(0x80000 | 0x20)
    if neu == st:
        return False
    user32.SetWindowLongW(HWND(h), -20, neu)
    return True


def darueber(hwnd) -> int:
    """Das Fenster direkt über hwnd (Z-Reihenfolge), 0 = hwnd ist ganz oben."""
    return int(user32.GetWindow(HWND(hwnd), 3) or 0)                    # GW_HWNDPREV


def unter_setzen(hwnd, ueber) -> None:
    """hwnd direkt unter ueber einreihen (ohne Fokus, ohne Größe/Lage zu ändern)."""
    if existiert(hwnd) and existiert(ueber):
        user32.SetWindowPos(hwnd, HWND(ueber), 0, 0, 0, 0, 0x13)        # NOSIZE|NOMOVE|NOACTIVATE


def lage_setzen(hwnd, x: int, y: int, b: int, h: int, ueber=0) -> None:
    """Lage + Größe in Bildpunkten, eingereiht direkt unter ueber (0 = ganz oben), ohne Fokus."""
    user32.SetWindowPos(hwnd, HWND(ueber or 0), int(x), int(y), int(b), int(h), 0x10)      # NOACTIVATE


def ecken_eckig(hwnd) -> None:
    """Windows 11 rundet Fensterecken – hier nicht."""
    v = ctypes.c_int(1)                                                 # DWMWCP_DONOTROUND
    ctypes.windll.dwmapi.DwmSetWindowAttribute(HWND(int(hwnd)), 33, ctypes.byref(v), 4)


def verschieben(hwnd, x: int, y: int) -> None:
    """Nur die Lage ändern – Größe, Ebene und Fokus bleiben."""
    user32.SetWindowPos(hwnd, None, int(x), int(y), 0, 0, 0x15)         # NOSIZE|NOZORDER|NOACTIVATE


def nach_hinten(hwnd) -> None:
    user32.SetWindowPos(hwnd, HWND(1), 0, 0, 0, 0, 0x13)   # HWND_BOTTOM, NOSIZE|NOMOVE|NOACTIVATE


def immer_oben(hwnd, an: bool) -> None:
    user32.SetWindowPos(hwnd, HWND(-1 if an else -2), 0, 0, 0, 0, 0x13)


def ist_immer_oben(hwnd) -> bool:
    return bool(ex_style(hwnd) & 0x8)                   # WS_EX_TOPMOST


class _WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [("length", wintypes.UINT), ("flags", wintypes.UINT), ("showCmd", wintypes.UINT),
                ("ptMinPosition", wintypes.POINT), ("ptMaxPosition", wintypes.POINT), ("rcNormalPosition", wintypes.RECT)]


def platzieren(hwnd, x: int, y: int, b: int, h: int, zeigen: int = 4, flags: int = 0) -> bool:
    """Normale Lage + Zustand setzen (SetWindowPlacement) – geht auch aus minimiert/versteckt heraus.
    zeigen: 4 = SW_SHOWNOACTIVATE (ohne Fokus), 1 = SW_SHOWNORMAL. flags 4 = nicht auf das Fenster warten."""
    wp = _WINDOWPLACEMENT()
    wp.length = ctypes.sizeof(_WINDOWPLACEMENT)
    wp.showCmd = zeigen
    wp.flags = flags
    wp.rcNormalPosition = wintypes.RECT(int(x), int(y), int(x + b), int(y + h))
    return bool(user32.SetWindowPlacement(hwnd, ctypes.byref(wp)))


# --- GTA parken (1.4.6, Idee 26.12.) -----------------------------------------------------------------------------------
# GTA wirft nach 120 s am Stück minimiert raus (27.12. gemessen: 117 s drin, 123 s raus), Bewegungen zählen dann nicht. Im Hintergrundmodus steht ein minimiertes
# GTA deshalb offen, aber komplett neben allen Bildschirmen: Es zeichnet weiter, und man sieht es nicht.
_park = {}                           # hwnd -> (x, y, b, h): sein Platz davor
_park_offen = set()                  # 1.4.9: diese standen offen da, als ein Skript sie weggeräumt hat -> danach wieder offen


def _park_datei() -> str:
    from . import paths
    return paths.daten("gta-parked.json")


def _park_merken() -> None:
    """Auf der Platte, damit GTA auch nach einem Absturz des Hubs nicht draußen stehen bleibt (park_start)."""
    import json
    import os
    try:
        if _park:
            with open(_park_datei(), "w", encoding="utf-8") as f:
                json.dump({str(k): v for k, v in _park.items()}, f)
        elif os.path.exists(_park_datei()):
            os.remove(_park_datei())
    except OSError:
        pass


def _daneben(r) -> bool:
    """Liegt das Rechteck ganz neben allen Bildschirmen?"""
    x, y, b, h = bildschirm()
    return r[0] >= x + b or r[1] >= y + h or r[0] + r[2] <= x or r[1] + r[3] <= y


def geparkt(hwnd) -> bool:
    return bool(hwnd) and int(hwnd) in _park


def geparkt_da() -> bool:
    return bool(_park)


def weg(hwnd) -> bool:
    """Für den Nutzer nicht zu sehen: minimiert oder geparkt."""
    return minimiert(hwnd) or geparkt(hwnd)


def platz(hwnd):
    """Wie fenster_rechteck, bei einem geparkten Fenster aber sein eigentlicher Platz (mit der jetzigen Größe)."""
    r = fenster_rechteck(hwnd)
    if geparkt(hwnd) and minimiert(hwnd):               # minimiert meldet Windows 160 × 28 – so klein ging GTA danach auf (1.4.7)
        return _park[int(hwnd)]
    if r and geparkt(hwnd) and _daneben(r):
        p = _park[int(hwnd)]
        return p[0], p[1], r[2], r[3]
    return r


def platz_setzen(hwnd, x: int, y: int) -> bool:
    """Geparkt: nur den gemerkten Platz ändern. False = nicht geparkt."""
    if not geparkt(hwnd):
        return False
    r = platz(hwnd) or _park[int(hwnd)]
    _park[int(hwnd)] = (int(x), int(y), r[2], r[3])
    _park_merken()
    return True


def parken(hwnd, offen: bool = False) -> bool:
    """Ohne Fokus neben alle Bildschirme, auch direkt aus dem Minimieren (nichts blitzt auf). Nie, wenn es gerade vorne ist.
    offen: steht nach den Skripten wieder an seinem Platz, statt minimiert zu sein."""
    if not existiert(hwnd) or vordergrund() == hwnd:
        return False
    klein = minimiert(hwnd)
    if klein:
        wp = _WINDOWPLACEMENT()
        wp.length = ctypes.sizeof(_WINDOWPLACEMENT)
        user32.GetWindowPlacement(HWND(int(hwnd)), ctypes.byref(wp))
        n = wp.rcNormalPosition
        r = (n.left, n.top, n.right - n.left, n.bottom - n.top)
    else:
        r = fenster_rechteck(hwnd)
    if not r or r[2] < 200 or r[3] < 150:
        return False
    if _daneben(r):
        if geparkt(hwnd) and not klein:
            return True
        r = (*(_park.get(int(hwnd)) or (0, 0))[:2], r[2], r[3])   # der Hauptbildschirm fängt immer bei 0, 0 an
    for alt in [k for k in _park if not existiert(k)]:
        del _park[alt]
    _park[int(hwnd)] = r
    if offen and not klein:
        _park_offen.add(int(hwnd))
    _park_merken()
    x, y, b, h = bildschirm()
    if klein:
        platzieren(hwnd, x + b + 50, y + h + 50, r[2], r[3], 4, 4)
    user32.SetWindowPos(HWND(int(hwnd)), HWND(1), x + b + 50, y + h + 50, 0, 0, 0x4011)   # BOTTOM; NOSIZE|NOACTIVATE|ASYNC
    return True


def entparken(hwnd, klein: bool = False) -> bool:
    """Zurück an seinen Platz – offen oder (klein) gleich minimiert."""
    if not geparkt(hwnd):
        return False
    r = platz(hwnd)
    p = _park.pop(int(hwnd))
    _park_offen.discard(int(hwnd))
    _park_merken()
    if not existiert(hwnd):
        return False
    r = r or p
    if klein:
        platzieren(hwnd, *r, 7, 4)
    elif minimiert(hwnd):
        platzieren(hwnd, *p, 7, 4)                      # selbst minimiert worden: nur den Platz richtigstellen
    else:
        user32.SetWindowPos(HWND(int(hwnd)), None, r[0], r[1], 0, 0, 0x4015)   # ASYNC|NOACTIVATE|NOZORDER|NOSIZE
    return True


def park_ende() -> None:
    """Kein Skript braucht GTA mehr im Hintergrund: wieder wie vorher, also minimiert – oder offen, wenn es das war."""
    for h in list(_park):
        entparken(h, klein=vordergrund() != h and h not in _park_offen)


def park_start() -> None:
    """Hub-Start: Hat ein abgestürzter Hub GTA draußen stehen lassen?"""
    import json
    try:
        with open(_park_datei(), encoding="utf-8") as f:
            alt = {int(k): tuple(v) for k, v in json.load(f).items()}
    except (OSError, ValueError):
        return
    g = gta_fenster()
    if g and int(g) in alt and len(alt[int(g)]) == 4:
        _park[int(g)] = alt[int(g)]
    park_ende()
    _park_merken()


def ausblenden(hwnd) -> None:
    user32.ShowWindow(hwnd, 0)                          # SW_HIDE


def ex_style_setzen(hwnd, wert: int) -> None:
    user32.SetWindowLongPtrW(hwnd, -20, int(wert))      # GWL_EXSTYLE


def schliessen(hwnd) -> None:
    if existiert(hwnd):
        user32.PostMessageW(hwnd, 0x0010, 0, 0)         # WM_CLOSE


def schliessen_klasse(klasse: str, exe: str = "") -> None:
    """Wie WinClose('ahk_class …'): erstes sichtbares Fenster dieser Klasse schließen."""
    for hwnd in fenster_liste():
        if fenster_klasse(hwnd) == klasse and (not exe or prozess_name(fenster_pid(hwnd)) == exe.lower()):
            schliessen(hwnd)
            return


def dunkle_titelleiste(hwnd, rund: bool = False) -> None:
    an = ctypes.c_int(1)
    dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(an), 4)        # DWMWA_USE_IMMERSIVE_DARK_MODE
    if rund:
        pref = ctypes.c_int(2)                                          # DWMWCP_ROUND
        dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), 4)
    rahmen = ctypes.c_int(0x46_3F_3F)                                   # COLORREF (BGR) 3F3F46
    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(rahmen), 4)


# ==============================================================================
# BILDSCHIRM / LEERLAUF / ADMIN
# ==============================================================================

class _MONITORINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def monitor_von(hwnd):
    """Monitor, auf dem das Fenster (größtenteils) liegt: x, y, b, h – None, wenn es keins gibt."""
    if not hwnd:
        return None
    hm = user32.MonitorFromWindow(hwnd, 2)                              # MONITOR_DEFAULTTONEAREST
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if not hm or not user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
        return None
    r = mi.rcMonitor
    return r.left, r.top, r.right - r.left, r.bottom - r.top


def bildschirm() -> tuple:
    """Virtueller Bildschirm (alle Monitore): x, y, b, h"""
    return (user32.GetSystemMetrics(76), user32.GetSystemMetrics(77),
            user32.GetSystemMetrics(78), user32.GetSystemMetrics(79))


def hauptbildschirm() -> tuple:
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


class _LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.UINT), ("dwTime", wintypes.DWORD)]


def leerlauf_ms() -> int:
    """Seit wann keine Eingabe mehr (wie A_TimeIdle)."""
    li = _LASTINPUTINFO(ctypes.sizeof(_LASTINPUTINFO), 0)
    if not user32.GetLastInputInfo(ctypes.byref(li)):
        return 0
    return (kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF


def eingabe_seit(ms: int) -> bool:
    """Kam in den letzten ms eine Taste oder Mausbewegung von dir? Das eigene Alt aus aktivieren() zählt nicht."""
    li = _LASTINPUTINFO(ctypes.sizeof(_LASTINPUTINFO), 0)
    if not user32.GetLastInputInfo(ctypes.byref(li)) or ((kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) > ms:
        return False
    return not _alt_um or ((_alt_um - li.dwTime) & 0xFFFFFFFF) > 60


def ist_admin() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except OSError:
        return False


def eingaben_sperren(an: bool) -> None:
    """BlockInput (braucht Adminrechte)."""
    user32.BlockInput(bool(an))


def wach_halten(an: bool) -> None:
    """PC nicht in den Energiesparmodus gehen lassen (Bildschirme dürfen ausgehen).
    Gilt pro Thread – immer aus demselben Thread (Oberfläche) aufrufen."""
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if an else 0))


# ==============================================================================
# TASTATUR / MAUS SENDEN (SendInput)
# ==============================================================================

class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD), ("wParamH", wintypes.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int]

# Tastennamen wie im alten Hub -> (vk, scancode)
_NAMEN = {
    "enter": (0x0D, 0x1C), "esc": (0x1B, 0x01), "backspace": (0x08, 0x0E), "space": (0x20, 0x39),
    "up": (0x26, 0x148), "down": (0x28, 0x150), "left": (0x25, 0x14B), "right": (0x27, 0x14D),
    "home": (0x24, 0x147), "tab": (0x09, 0x0F),
    "shift": (0xA0, 0x2A), "ctrl": (0xA2, 0x1D), "alt": (0xA4, 0x38), "lwin": (0x5B, 0x15B), "rwin": (0x5C, 0x15C),
}
_MAUS = {"lbutton": (0x0002, 0x0004), "rbutton": (0x0008, 0x0010), "mbutton": (0x0020, 0x0040),
         "xbutton1": (0x0080, 0x0100), "xbutton2": (0x0080, 0x0100)}     # Maustaste 4 / 5 (Daumentasten)
_MAUS_DATEN = {"xbutton1": 1, "xbutton2": 2}                           # XBUTTON1 / XBUTTON2


def taste_code(name: str):
    """'vk0Dsc01C' / 'Enter' / 'w' -> (vk, sc) – wie AutoHotkeys Tastennamen."""
    n = name.strip()
    low = n.lower()
    if low.startswith("vk"):
        teile = low[2:].split("sc")
        vk = int(teile[0], 16)
        sc = int(teile[1], 16) if len(teile) > 1 and teile[1] else user32.MapVirtualKeyW(vk, 0)
        return vk, sc
    if low in _NAMEN:
        return _NAMEN[low]
    if len(n) == 1:
        r = user32.VkKeyScanW(n)
        vk = r & 0xFF
        return vk, user32.MapVirtualKeyW(vk, 0)
    raise ValueError(f"Unbekannte Taste: {name}")


def _taste_input(vk: int, sc: int, hoch: bool) -> _INPUT:
    flags = 0x0002 if hoch else 0                       # KEYEVENTF_KEYUP
    if sc & 0x100:
        flags |= 0x0001                                 # KEYEVENTF_EXTENDEDKEY
    i = _INPUT(type=1)
    i.u.ki = _KEYBDINPUT(vk, sc & 0xFF, flags, 0, MARKE)
    return i


def _senden(inputs) -> None:
    arr = (_INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), arr, ctypes.sizeof(_INPUT))


def taste(name: str, hoch: bool) -> None:
    """Eine Taste bzw. Maustaste drücken (hoch=False) oder loslassen (hoch=True)."""
    low = name.lower()
    if low in _MAUS:
        flags = _MAUS[low][1 if hoch else 0]
        i = _INPUT(type=0)
        i.u.mi = _MOUSEINPUT(0, 0, _MAUS_DATEN.get(low, 0), flags, 0, MARKE)
        _senden([i])
        return
    vk, sc = taste_code(name)
    _senden([_taste_input(vk, sc, hoch)])


def text_tippen(zeichen: str) -> None:
    """Ein Zeichen als Unicode senden (wie SendEvent bei Buchstaben)."""
    for ch in zeichen:
        r = user32.VkKeyScanW(ch)
        if r != -1 and (r & 0xFF) != 0xFF:
            vk = r & 0xFF
            shift = bool(r & 0x100)
            sc = user32.MapVirtualKeyW(vk, 0)
            seq = []
            if shift:
                seq.append(_taste_input(0xA0, 0x2A, False))
            seq += [_taste_input(vk, sc, False), _taste_input(vk, sc, True)]
            if shift:
                seq.append(_taste_input(0xA0, 0x2A, True))
            _senden(seq)
        else:
            dn = _INPUT(type=1)
            dn.u.ki = _KEYBDINPUT(0, ord(ch), 0x0004, 0, MARKE)               # KEYEVENTF_UNICODE
            up = _INPUT(type=1)
            up.u.ki = _KEYBDINPUT(0, ord(ch), 0x0004 | 0x0002, 0, MARKE)
            _senden([dn, up])


def text_unicode(text: str, je: int = 16) -> None:
    """Ganzen Text als Unicode-Zeichen senden (unabhängig vom Tastaturlayout, auch Emojis als Ersatzpaar).
    In Stücken zu je Zeichen, damit das Zielfenster (Discord) nichts verschluckt."""
    einheiten = []
    for ch in text:
        b = ch.encode("utf-16-le")
        einheiten += [int.from_bytes(b[i:i + 2], "little") for i in range(0, len(b), 2)]
    for i in range(0, len(einheiten), je):
        seq = []
        for e in einheiten[i:i + je]:
            dn = _INPUT(type=1)
            dn.u.ki = _KEYBDINPUT(0, e, 0x0004, 0, MARKE)                     # KEYEVENTF_UNICODE
            up = _INPUT(type=1)
            up.u.ki = _KEYBDINPUT(0, e, 0x0004 | 0x0002, 0, MARKE)
            seq += [dn, up]
        _senden(seq)
        time.sleep(0.01)


def maus_ruck(dx: int, dy: int) -> None:
    """Maus relativ bewegen (wie eine echte Mausbewegung – GTA dreht damit die Kamera)."""
    i = _INPUT(type=0)
    i.u.mi = _MOUSEINPUT(dx, dy, 0, 0x0001, 0, MARKE)                     # MOVE (relativ)
    _senden([i])


def maus_bewegen(x: int, y: int) -> None:
    """Maus sofort an (x, y) – Bildschirm-Koordinaten (wie MouseMove mit SendInput)."""
    vx, vy, vb, vh = bildschirm()
    nx = int(((x - vx) * 65535) / max(1, vb - 1))
    ny = int(((y - vy) * 65535) / max(1, vh - 1))
    i = _INPUT(type=0)
    i.u.mi = _MOUSEINPUT(nx, ny, 0, 0x0001 | 0x8000 | 0x4000, 0, MARKE)    # MOVE|ABSOLUTE|VIRTUALDESK
    _senden([i])


# --- Eingaben direkt an ein Fenster schicken (ohne es nach vorne zu holen, Maus bleibt, wo sie ist) ----------
# Für Crew/Discord (12.12.). Ob ein Programm das im Hintergrund annimmt, entscheidet das Programm selbst.

def bedienhilfe_wecken(hwnd) -> None:
    """Chromium-Fenster (Steam) baut seinen Baum für die Bedienungshilfen erst, wenn jemand danach fragt – und zwar beim Fenster
    Chrome_WidgetWin_1, nicht beim inneren (01.01.: nach einem Neustart von Steam blieb es sonst leer)."""
    erg = ctypes.c_size_t()
    for art in (1, -25, -4):                             # UIA-Kennung, OBJID_NATIVEOM, OBJID_CLIENT
        user32.SendMessageTimeoutW(HWND(int(hwnd)), 0x3D, 0, art, 2, 500, ctypes.byref(erg))   # WM_GETOBJECT


def klick_nachricht(hwnd, x: int, y: int, rechts: bool = False) -> None:
    """Klick auf eine Bildschirm-Stelle per Fensternachricht – ohne Maus und ohne Fokus."""
    p = wintypes.POINT(int(x), int(y))
    user32.ScreenToClient(HWND(int(hwnd)), ctypes.byref(p))
    lage = (p.y & 0xFFFF) << 16 | (p.x & 0xFFFF)
    for art, wert, ms in ((0x200, 0, 80), (0x204, 2, 50), (0x205, 0, 0)) if rechts else ((0x200, 0, 80), (0x201, 1, 50), (0x202, 0, 0)):
        user32.PostMessageW(HWND(int(hwnd)), art, wert, lage)
        time.sleep(ms / 1000)


def kind_fenster(hwnd, klasse: str) -> int:
    """Erstes Unterfenster mit dieser Klasse (z. B. Chrome_RenderWidgetHostHWND bei Discord) oder 0."""
    gefunden = []

    def cb(h, _):
        if fenster_klasse(h) == klasse:
            gefunden.append(h)
            return False
        return True
    user32.EnumChildWindows(hwnd, WNDENUMPROC(cb), 0)
    return gefunden[0] if gefunden else 0


def kinder_text(hwnd) -> str:
    """Texte aller Unterfenster (z. B. die Meldung in einem Fehlerfenster eines anderen Programms)."""
    teile = []

    def cb(h, _):
        puffer = ctypes.create_unicode_buffer(1024)
        erg = ctypes.c_size_t()
        # WM_GETTEXT mit Zeitlimit (SMTO_ABORTIFHUNG): das Programm ist gerade abgestürzt und antwortet evtl. nicht
        if user32.SendMessageTimeoutW(HWND(h), 0x000D, ctypes.c_size_t(1024), puffer, 2, 200, ctypes.byref(erg)) and puffer.value:
            teile.append(puffer.value)
        return True
    user32.EnumChildWindows(hwnd, WNDENUMPROC(cb), 0)
    return " · ".join(teile)


def _lparam_xy(x: int, y: int) -> int:
    return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)


def zeiger_setzen(idc: int) -> None:
    """Mauszeiger auf einen Windows-Zeiger setzen (32512 = Pfeil, 32649 = Hand …)."""
    laden, setzen = user32.LoadCursorW, user32.SetCursor
    laden.restype, laden.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p]
    setzen.restype, setzen.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
    setzen(laden(None, idc))


def bildschirm_zu_fenster(hwnd, x: int, y: int) -> tuple:
    p = wintypes.POINT(int(x), int(y))
    user32.ScreenToClient(hwnd, ctypes.byref(p))
    return p.x, p.y


def klick_senden(hwnd, x: int, y: int, langsam: bool = False) -> None:
    """Linksklick an Bildschirmpunkt (x, y) als Nachricht an das Fenster – echte Maus bleibt, wo sie ist.
    langsam=True: erst drüberfahren und kurz warten (Hover), dann drücken und gedrückt halten wie ein Mensch."""
    import time
    cx, cy = bildschirm_zu_fenster(hwnd, x, y)
    lp = _lparam_xy(cx, cy)
    if langsam:
        user32.PostMessageW(hwnd, 0x0200, 0, _lparam_xy(cx - 3, cy - 2))
        time.sleep(0.06)
    user32.PostMessageW(hwnd, 0x0200, 0, lp)             # WM_MOUSEMOVE
    if langsam:
        time.sleep(0.12)
    user32.PostMessageW(hwnd, 0x0201, 0x0001, lp)        # WM_LBUTTONDOWN (MK_LBUTTON)
    if langsam:
        time.sleep(0.07)
    user32.PostMessageW(hwnd, 0x0202, 0, lp)             # WM_LBUTTONUP


def rechtsklick_senden(hwnd, x: int, y: int) -> None:
    """Rechtsklick an Bildschirmpunkt (x, y) als Nachricht an das Fenster – echte Maus bleibt, wo sie ist."""
    lp = _lparam_xy(*bildschirm_zu_fenster(hwnd, x, y))
    user32.PostMessageW(hwnd, 0x0200, 0, lp)             # WM_MOUSEMOVE
    user32.PostMessageW(hwnd, 0x0204, 0x0002, lp)        # WM_RBUTTONDOWN (MK_RBUTTON)
    user32.PostMessageW(hwnd, 0x0205, 0, lp)             # WM_RBUTTONUP


def rad_senden(hwnd, x: int, y: int, rasten: int) -> None:
    """Mausrad an Bildschirmpunkt (x, y): rasten > 0 = hoch, < 0 = runter (je Raste 120)."""
    delta = (int(rasten) * 120) & 0xFFFF
    user32.PostMessageW(hwnd, 0x020A, delta << 16, _lparam_xy(x, y))   # WM_MOUSEWHEEL (lParam: Bildschirm)


def taste_senden(hwnd, vk: int, alt: bool = False, erweitert: bool = False) -> None:
    """Taste als Nachricht an das Fenster (runter + hoch). alt=True: als Alt+Taste (WM_SYSKEYDOWN)."""
    sc = user32.MapVirtualKeyW(vk, 0)
    lp = 1 | (sc << 16) | (0x01000000 if erweitert else 0) | (0x20000000 if alt else 0)
    user32.PostMessageW(hwnd, 0x0104 if alt else 0x0100, vk, lp)                     # (SYS)KEYDOWN
    user32.PostMessageW(hwnd, 0x0105 if alt else 0x0101, vk, lp | 0xC0000000)        # (SYS)KEYUP


def strg_v_senden(hwnd) -> None:
    """Strg + V an ein Fenster, das nicht vorne ist: Ob Strg gedrückt ist, liest es nicht aus der Nachricht, sondern aus dem
    Tastenzustand seines Threads. Der wird dafür kurz gesetzt – die echte Tastatur bleibt unberührt."""
    faden, ich = user32.GetWindowThreadProcessId(hwnd, None), ctypes.windll.kernel32.GetCurrentThreadId()
    msg = wintypes.MSG()
    user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)          # legt die Warteschlange dieses Threads an
    if not user32.AttachThreadInput(ich, faden, True):
        raise OSError("Strg + V ging nicht")
    try:
        z = (ctypes.c_ubyte * 256)()
        user32.GetKeyboardState(z)
        vorher = (ctypes.c_ubyte * 256)(*z)
        z[0x11] = z[0xA2] = 0x80
        user32.SetKeyboardState(z)
        user32.PostMessageW(hwnd, 0x0100, 0x11, 1 | (0x1D << 16))
        user32.PostMessageW(hwnd, 0x0100, 0x56, 1 | (0x2F << 16))
        user32.PostMessageW(hwnd, 0x0101, 0x56, 1 | (0x2F << 16) | 0xC0000000)
        time.sleep(0.12)
        user32.PostMessageW(hwnd, 0x0101, 0x11, 1 | (0x1D << 16) | 0xC0000000)
        user32.SetKeyboardState(vorher)
    finally:
        user32.AttachThreadInput(ich, faden, False)


def vollbild_exklusiv() -> bool:
    """Läuft gerade ein Spiel im exklusiven Direct3D-Vollbild? Darüber zeigt Windows keine anderen Fenster an."""
    st = ctypes.c_int(0)
    try:
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(st)) != 0:
            return False
    except (OSError, AttributeError):
        return False
    return st.value == 3                                  # QUNS_RUNNING_D3D_FULL_SCREEN


def zeichen_senden(hwnd, text: str, pause_ms: int = 25) -> None:
    """Text als WM_CHAR-Nachrichten ans Fenster – tippt im Hintergrund, ohne Fokus (Chromium nimmt das an)."""
    import time as _t
    roh = text.encode("utf-16-le")
    for i in range(0, len(roh), 2):
        user32.PostMessageW(hwnd, 0x0102, int.from_bytes(roh[i:i + 2], "little"), 1)
        _t.sleep(pause_ms / 1000)


def maus_position() -> tuple:
    p = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(p))
    return p.x, p.y


def taste_gedrueckt(vk: int) -> bool:
    return bool(user32.GetAsyncKeyState(vk) & 0x8000)


# ==============================================================================
# REGISTRY
# ==============================================================================

def reg_lesen(wurzel, pfad: str, name: str, standard=None):
    try:
        with winreg.OpenKey(wurzel, pfad) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return standard


# --- Logo in der Taskleiste (Wunsch 14.12.) ------------------------------------------------------------------------
_ICONS = {}


def logo_setzen(hwnd, ico: str) -> bool:
    """Setzt das .ico direkt am Fenster (groß + klein). Qt allein reicht nicht immer: auf frischen PCs zeigte die
    Taskleiste weiter das Python-Symbol (Tray war richtig)."""
    try:
        if ico not in _ICONS:
            lade = user32.LoadImageW
            lade.restype = ctypes.c_void_p
            lade.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
            gross = lade(None, ico, 1, user32.GetSystemMetrics(11), user32.GetSystemMetrics(12), 0x10)   # IMAGE_ICON, LR_LOADFROMFILE
            klein = lade(None, ico, 1, user32.GetSystemMetrics(49), user32.GetSystemMetrics(50), 0x10)
            _ICONS[ico] = (gross, klein)
        gross, klein = _ICONS[ico]
        if not gross:
            return False
        senden = user32.SendMessageW
        senden.argtypes = [HWND, ctypes.c_uint, WPARAM, LPARAM]
        senden(hwnd, 0x80, 1, gross)            # WM_SETICON, ICON_BIG
        senden(hwnd, 0x80, 0, klein or gross)   # ICON_SMALL
        return True
    except Exception:
        return False


def fenster_animation(hwnd: int, an: bool) -> None:
    """Windows' eigene Animation beim Zeigen, Maximieren und Schließen dieses Fensters"""
    aus = ctypes.c_int(0 if an else 1)
    ctypes.windll.dwmapi.DwmSetWindowAttribute(wintypes.HWND(hwnd), 3, ctypes.byref(aus), 4)      # DWMWA_TRANSITIONS_FORCEDISABLED
