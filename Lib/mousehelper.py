"""Eingabe-Helfer: M3 (Instant Stop) und die Tastenkürzel in einem eigenen, winzigen Prozess.

1.1.34 (Wunsch 22.12.: „die App ist ruckelig“): Der Maus-Hook hing im Hub. Solange GTA vorne war, ging JEDE
Mausbewegung (bei Gaming-Mäusen bis zu 1000 pro Sekunde) durch Python im Hub – und wartete, sobald ein anderer
Hub-Teil gerade rechnete (Kanal-Spiegel, Texterkennung, Bilder). Gemessen: im Mittel 1,5 ms, aber jede 20. Bewegung
12–23 ms verspätet. In GTA fühlt sich das wie Ruckeln an.
1.1.35: genauso die Tastatur – bisher lief JEDER Tastendruck (überall, nicht nur in GTA) durch Python im Hub, und bei
F-Tasten prüfte der Hook sogar Fenster und INI-Dateien. Jetzt entscheidet der Helfer sofort anhand einer Tabelle,
die der Hub ihm schickt; der Hub erfährt nur noch die Kürzel, die wirklich gedrückt wurden.

Hier läuft nur der Hook, sonst nichts: kein Qt, kein numpy, ~10 MB. Ein Ereignis wartet nie auf anderes.
- Maus: hängt sich nur ein, solange GTA vorne ist UND der Hub M3 haben will („an 1“). M3 drücken: geschluckt (GTA öffnet
  sonst das Handy), Meldung „m3“; M3 loslassen: auch geschluckt.
- Tastatur: Tabelle „tasten nr,vk,mods,gta,frei,melden;…“ (mods: 1 Umschalt, 2 Strg, 4 Alt, 8 Win; gta = nur mit GTA
  vorne). Trifft ein Kürzel (genau diese Zusatztasten) und ist frei: geschluckt (auch das Loslassen), Meldung
  „taste nr“. Ist es gerade nicht frei: geht durch, bei melden=1 Meldung „vorbei nr“ (Protokoll im Hub).
- „sperre 1“: der Hub sperrt alle Eingaben selbst (Cashflow, GTA-Start …) – dann hängt der Helfer sich ganz aus.
- Was der Hub selbst schickt (Markierung im dwExtraInfo), geht immer durch.
- Hub -> Helfer (stdin): „an 1/0“, „sperre 1/0“, „tasten …“. Ende der Eingabe (Hub weg) -> Helfer beendet sich.
- Helfer -> Hub (stdout): „bereit“, „m3“, „taste nr“, „vorbei nr“, „hookfehler“.
Nur ctypes – startet in ~50 ms und braucht kaum Speicher."""
import ctypes
import os
import queue
import sys
import threading
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG,
                                  wintypes.LONG, wintypes.DWORD, wintypes.DWORD)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
user32.SetWinEventHook.restype = wintypes.HANDLE
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


GTA_EXE = ("gta5_enhanced.exe", "gta5.exe")        # wie Lib/winapi.py GTA_EXE
WM_KEYDOWN, WM_SYSKEYDOWN = 0x0100, 0x0104
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_TIMER, WM_QUIT = 0x0113, 0x0012
WM_APP_ZUSTAND = 0x8000 + 11
EVENT_SYSTEM_FOREGROUND = 0x0003
NEU_EINHAENGEN_MS = 10000          # solange GTA vorne ist: so oft neu einhängen (Windows hängt langsame Hooks still aus,
                                   # GTA/BattlEye hängt eigene ein – der zuletzt eingehängte kommt zuerst dran)
VORNE_MS = 2000                    # 1.1.36: so oft selbst nachsehen, ob GTA vorne ist (Windows meldet nicht jeden Wechsel)


def tabelle_lesen(text: str) -> dict:
    """„0,113,1,0,1,0;…“ -> {vk: ((nr, mods, gta, frei, melden), …)} in der Reihenfolge des Hubs."""
    tab = {}
    for teil in text.split(";"):
        try:
            nr, vk, mods, gta, frei, melden = (int(x) for x in teil.split(","))
        except ValueError:
            continue
        tab.setdefault(vk, []).append((nr, mods, bool(gta), bool(frei), bool(melden)))
    return {vk: tuple(e) for vk, e in tab.items()}


class Helfer:
    def __init__(self, marke: int):
        self.marke = marke
        self.an = False            # Hub will M3 (Makros an)
        self.sperre = False        # Hub sperrt selbst alle Eingaben -> Helfer aus dem Weg
        self.gta_vorne = False
        self.tabelle = {}          # vk -> ((nr, mods, gta, frei, melden), …)
        self.hook = None           # Maus
        self.kb_hook = None        # Tastatur
        self.unten = False         # M3 wurde geschluckt -> Loslassen auch schlucken
        self.geschluckt = set()    # vk, deren Loslassen auch geschluckt wird
        self.thread_id = 0
        self._fg, self._fg_gta = None, False         # 1.1.36: zuletzt geprüftes Vordergrundfenster -> GTA?
        self._takte = 0
        self._proc = HOOKPROC(self._maus)            # Referenzen halten!
        self._kb_proc = HOOKPROC(self._tasten)
        self._vorne_proc = WINEVENTPROC(self._vorne_geaendert)
        self._aus = sys.stdout.buffer if sys.stdout else None
        self._post = queue.SimpleQueue()             # Meldungen an den Hub: der Hook wartet nie auf die Pipe
        self._fehler_gemeldet = False

    def senden(self, text: str) -> None:
        self._post.put(text)

    def _schreiben(self) -> None:
        while True:
            text = self._post.get()
            try:
                self._aus.write((text + "\n").encode("utf-8"))
                self._aus.flush()
            except Exception:
                pass

    # --- Maus ------------------------------------------------------------------------------------------------
    def _maus(self, code, wparam, lparam):
        if code == 0 and (wparam == WM_MBUTTONDOWN or wparam == WM_MBUTTONUP):
            info = _MSLLHOOKSTRUCT.from_address(lparam)
            if info.dwExtraInfo != self.marke:
                if wparam == WM_MBUTTONDOWN:
                    self.unten = True
                    self.senden("m3")
                    return 1
                if self.unten:
                    self.unten = False
                    return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    # --- Tastatur --------------------------------------------------------------------------------------------
    @staticmethod
    def _mods() -> int:
        g = user32.GetAsyncKeyState
        return ((1 if g(0x10) & 0x8000 else 0) | (2 if g(0x11) & 0x8000 else 0) | (4 if g(0x12) & 0x8000 else 0)
                | (8 if (g(0x5B) & 0x8000 or g(0x5C) & 0x8000) else 0))

    def _tasten(self, code, wparam, lparam):
        if code == 0:
            kb = _KBDLLHOOKSTRUCT.from_address(lparam)
            vk = kb.vkCode
            eintraege = self.tabelle.get(vk)
            if (eintraege or vk in self.geschluckt) and kb.dwExtraInfo != self.marke:
                if wparam != WM_KEYDOWN and wparam != WM_SYSKEYDOWN:
                    if vk in self.geschluckt:                 # Loslassen zum geschluckten Drücken
                        self.geschluckt.discard(vk)
                        return 1
                else:
                    mods = self._mods()
                    for nr, m, gta, frei, melden in eintraege or ():
                        if m != mods or (gta and not self._gta_jetzt()):
                            continue
                        if not frei:
                            if melden:
                                self.senden(f"vorbei {nr}")
                            continue
                        self.geschluckt.add(vk)
                        self.senden(f"taste {nr}")
                        return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    # --- Einhängen -------------------------------------------------------------------------------------------
    @staticmethod
    def _hook(alt, art: int, proc, soll: bool, neu: bool):
        """Neu einhängen: erst den neuen Hook, dann den alten weg – so gibt es keinen Augenblick ohne Hook."""
        if not soll:
            if alt:
                user32.UnhookWindowsHookEx(alt)
            return None
        if alt and not neu:
            return alt
        h = user32.SetWindowsHookExW(art, proc, kernel32.GetModuleHandleW(None), 0)
        if alt:
            user32.UnhookWindowsHookEx(alt)
        return h

    def _einhaengen(self, neu: bool = False) -> None:
        soll = self.an and self.gta_vorne and not self.sperre
        soll_kb = bool(self.tabelle) and not self.sperre
        self.hook = self._hook(self.hook, 14, self._proc, soll, neu)
        self.kb_hook = self._hook(self.kb_hook, 13, self._kb_proc, soll_kb, neu)
        if not soll_kb:
            self.geschluckt.clear()
        if ((soll and not self.hook) or (soll_kb and not self.kb_hook)) and not self._fehler_gemeldet:
            self._fehler_gemeldet = True
            self.senden("hookfehler")                 # Hub übernimmt dann wieder selbst

    # --- GTA vorne? ------------------------------------------------------------------------------------------
    @staticmethod
    def _exe(hwnd) -> str:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            puffer = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            if kernel32.QueryFullProcessImageNameW(h, 0, puffer, ctypes.byref(n)):
                return os.path.basename(puffer.value).lower()
            return ""
        finally:
            kernel32.CloseHandle(h)

    def _gta_jetzt(self) -> bool:
        """1.1.36: Beim Kürzel selbst nachsehen, ob GTA vorne ist – die Windows-Meldung zum Fensterwechsel kommt nicht
        in jedem Fall (z. B. Wiederherstellen aus der Taskleiste). Je Fenster gemerkt: meist nur ein Vergleich."""
        fg = user32.GetForegroundWindow()
        if fg != self._fg:
            self._fg, self._fg_gta = fg, bool(fg) and self._exe(fg) in GTA_EXE
        return self._fg_gta

    def _vorne_pruefen(self) -> None:
        vorne = self._gta_jetzt()
        neu = vorne and not self.gta_vorne
        self.gta_vorne = vorne
        self._einhaengen(neu=neu)                  # GTA gerade nach vorne: neu einhängen, damit wir zuerst drankommen

    def _vorne_geaendert(self, _h, _ev, _hwnd, _obj, _kind, _thread, _zeit) -> None:
        self._vorne_pruefen()

    # --- Befehle vom Hub (eigener Thread, liest stdin) ---------------------------------------------------------
    def _lesen(self) -> None:
        try:
            for zeile in sys.stdin.buffer:
                t = zeile.decode("utf-8", "replace").strip()
                if t.startswith("an "):
                    self.an = t.endswith("1")
                elif t.startswith("sperre "):
                    self.sperre = t.endswith("1")
                elif t.startswith("tasten"):
                    self.tabelle = tabelle_lesen(t[6:].strip())     # ein Rutsch: der Hook sieht alt oder neu
                elif t == "ende":
                    break
                else:
                    continue
                user32.PostThreadMessageW(self.thread_id, WM_APP_ZUSTAND, 0, 0)
        except Exception:
            pass
        user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)  # Hub weg -> Helfer auch

    def laufen(self) -> None:
        self.thread_id = kernel32.GetCurrentThreadId()
        try:
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x8000)   # ABOVE_NORMAL: Eingaben zuerst
        except Exception:
            pass
        user32.SetWinEventHook(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, None, self._vorne_proc, 0, 0, 0)
        user32.SetTimer(None, 0, VORNE_MS, None)
        threading.Thread(target=self._schreiben, daemon=True, name="An den Hub").start()
        threading.Thread(target=self._lesen, daemon=True, name="Hub-Befehle").start()
        self._vorne_pruefen()
        self.senden("bereit")
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_APP_ZUSTAND:
                self._einhaengen()
            elif msg.message == WM_TIMER:
                self._vorne_pruefen()
                self._takte += 1
                if self.gta_vorne and self._takte * VORNE_MS >= NEU_EINHAENGEN_MS:
                    self._takte = 0
                    self._einhaengen(neu=True)
            else:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        for h in (self.hook, self.kb_hook):
            if h:
                user32.UnhookWindowsHookEx(h)


def main() -> int:
    marke = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x47544148
    Helfer(marke).laufen()
    return 0


if __name__ == "__main__":
    sys.exit(main())
