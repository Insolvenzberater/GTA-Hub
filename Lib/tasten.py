"""Globale Tastenkürzel und die Eingabe-Sperre – über eigene Low-Level-Hooks.

Tastenkürzel (wie AutoHotkeys #UseHook):
- Ein Kürzel greift nur ohne zusätzliche Umschalt-/Strg-/Alt-/Win-Taste (wie "F1::").
- Mit Bedingung (wie #HotIf): ist sie nicht erfüllt, geht die Taste ganz normal weiter.
- Eigene, vom Hub gesendete Tasten werden übergangen.
- GTA (BattlEye) hängt einen eigenen Hook ein, der die F-Tasten schluckt. Windows fragt
  den zuletzt eingehängten Hook zuerst – deshalb hängt sich der Hub neu ein, sobald GTA
  aktiv wird (neu_einhaengen, aufgerufen von der Hook-Wache) und sobald gesperrt wird.

Eingabe-Sperre (solange Cashflow im Tastatur-Modus, ein GTA-Start oder Arena-Grind läuft):
- Jede echte Taste und jede Mausbewegung/-taste wird geschluckt – nichts kommt irgendwo an.
  Nur was der Hub selbst schickt (markiert mit winapi.MARKE), geht durch.
- Esc 1 Sekunde gedrückt halten = Abbruch (ruft die Abbruch-Funktion des Skripts auf).
- Kürzel mit auch_gesperrt=True gehen trotzdem (F2-Notaus bei Arena-Grind).
- Der Maus-Hook hängt nur während der Sperre und solange GTA vorne ist (für M4, die seitliche
  Maustaste 4 – bis 1.0.25 war es M3, die mittlere) – sonst läuft die Maus nie über Python. Außerhalb
  von GTA bleibt M4 normal („zurück“); in GTA gehört M4 dem Hub.
- Zusätzlich sperrt das Skript selbst per BlockInput, während es Tasten schickt
  (Windows-eigene Sperre; die Hooks sehen die Tasten trotzdem). Strg+Alt+Entf geht immer.
"""
import ctypes
import threading
import time
from ctypes import wintypes

from . import winapi
from .protokoll import protokoll

user32 = winapi.user32
LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
winapi.kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
winapi.kernel32.GetModuleHandleW.restype = wintypes.HMODULE


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


WM_APP_NEU = 0x8000 + 1
WM_APP_MAUS_AN = 0x8000 + 2
WM_APP_MAUS_AUS = 0x8000 + 3
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_XBUTTONDOWN, WM_XBUTTONUP = 0x020B, 0x020C
XBUTTON1 = 1                        # Maustaste 4 (seitlich, „zurück“); 2 wäre Maustaste 5
WM_MOUSEWHEEL = 0x020A
ESC = 0x1B
ABBRUCH_HALTEN = 1.0          # s – Esc so lange halten = Skript abbrechen
VK = {f"F{i}": 0x6F + i for i in range(1, 25)}
VK.update({c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})   # Buchstaben (z. B. T = Crew-Chat)


def _modifikatoren() -> frozenset:
    g = winapi.taste_gedrueckt
    m = set()
    if g(0x10):
        m.add("shift")
    if g(0x11):
        m.add("ctrl")
    if g(0x12):
        m.add("alt")
    if g(0x5B) or g(0x5C):
        m.add("win")
    return frozenset(m)


class Kuerzel:
    def __init__(self):
        self.liste = []            # [(vk, mods, aktion, bedingung, auch_gesperrt)]
        self.geschluckt = set()    # vk, deren Loslassen auch geschluckt wird
        self.hook = None
        self.maus_hook = None
        self.thread_id = 0
        self._proc = HOOKPROC(self._rueckruf)          # Referenzen halten!
        self._maus_proc = HOOKPROC(self._maus_rueckruf)
        self._bereit = threading.Event()
        self._sperr_lock = threading.Lock()
        self.sperren_wegen = {}    # Grund -> Abbruch-Funktion
        self.gesperrt = False
        self._esc_seit = 0.0
        self._abbruch_lief = False
        self.m3 = None             # (aktion, gehoert_uns, bedingung) – Maustaste 4
        self.gta_vorne = False     # von der Hook-Wache gesetzt (Maus-Hook nur dann)
        self._m3_unten = False
        self.rad = None            # aktion(delta) – Mausrad, solange rad_an (Crew-Eingabe offen)
        self.rad_an = False
        self.rad_frei = None       # rad_frei(x, y) -> True: Rad NICHT abfangen (z. B. Maus über der Karte bei T)

    def neu(self, taste: str, aktion, bedingung=None, mods=(), auch_gesperrt=False) -> None:
        """taste z. B. "F1" oder "T", mods z. B. ("shift",). aktion läuft in einem eigenen Thread.
        Nur genau diese Modifikatoren: „T“ ohne Umschalt/Strg/Alt (Umschalt+T geht normal durch)."""
        self.liste.append((VK[taste], frozenset(mods), aktion, bedingung, auch_gesperrt))

    def maus_m3(self, aktion, gehoert_uns, bedingung=None) -> None:
        """Maustaste 4 (seitlich; Name von früher, als es M3 war): gehoert_uns() (z. B. GTA vorne) -> M4 wird
        geschluckt und aktion läuft, wenn bedingung() stimmt. Sonst geht der Klick ganz normal weiter."""
        self.m3 = (aktion, gehoert_uns, bedingung)

    def maus_rad(self, aktion) -> None:
        """Mausrad: solange rad_setzen(True) gilt, wird es geschluckt und aktion(delta) bekommt es (120 = eine Raste).
        Für die Crew-Eingabe – GTA hält den Mauszeiger in der Bildmitte, sonst bekäme GTA das Rad."""
        self.rad = aktion

    def rad_setzen(self, an: bool) -> None:
        if an != self.rad_an:
            self.rad_an = an
            self._posten(WM_APP_MAUS_AN)

    def gta_vorne_setzen(self, an: bool) -> None:
        """Hook-Wache: GTA ist vorne bzw. nicht mehr -> Maus-Hook (für M4) ein- bzw. aushängen."""
        if an != self.gta_vorne:
            self.gta_vorne = an
            self._posten(WM_APP_MAUS_AN)

    def _maus_noetig(self) -> bool:
        return self.gesperrt or (self.gta_vorne and self.m3 is not None) or (self.rad_an and self.rad is not None)

    def starten(self) -> None:
        threading.Thread(target=self._schleife, name="Tastatur-Hook", daemon=True).start()
        self._bereit.wait(3)

    def neu_einhaengen(self) -> None:
        self._posten(WM_APP_NEU)

    def beenden(self) -> None:
        self._posten(0x0012)                                       # WM_QUIT

    def _posten(self, msg: int) -> None:
        if self.thread_id:
            user32.PostThreadMessageW(self.thread_id, msg, 0, 0)

    # --- Sperre -------------------------------------------------------------------------
    def sperren(self, grund: str, abbruch, leise: bool = False) -> None:
        """Ab jetzt kommt keine echte Eingabe mehr an (bis alle Gründe entsperrt sind)."""
        with self._sperr_lock:
            neu = not self.sperren_wegen
            self.sperren_wegen[grund] = abbruch
            if neu:
                self._esc_seit, self._abbruch_lief = 0.0, False
                self.gesperrt = True
        if neu:
            if not leise:                                          # Cashflow: bei jedem Run/Anti-AFK
                protokoll(f"Eingaben gesperrt ({grund}) – Esc 1 s halten = Abbruch")
            self._posten(WM_APP_MAUS_AN)
            self._posten(WM_APP_NEU)                               # als Erster in der Kette

    def entsperren(self, grund: str, leise: bool = False) -> None:
        with self._sperr_lock:
            if grund not in self.sperren_wegen:
                return
            del self.sperren_wegen[grund]
            frei = not self.sperren_wegen
            if frei:
                self.gesperrt = False
        if frei:
            if not leise:
                protokoll(f"Eingaben wieder frei ({grund})")
            self._posten(WM_APP_MAUS_AUS)

    def _abbruch_ausloesen(self) -> None:
        if self._abbruch_lief:
            return
        self._abbruch_lief = True
        with self._sperr_lock:
            fns = list(self.sperren_wegen.items())
        protokoll("Esc gehalten -> Abbruch: " + ", ".join(g for g, _ in fns))
        for grund, fn in fns:
            threading.Thread(target=self._ausfuehren, args=(fn,), name="Abbruch " + grund, daemon=True).start()

    # --- Hook-Thread --------------------------------------------------------------------
    def _einhaengen(self) -> None:
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
        self.hook = user32.SetWindowsHookExW(13, self._proc, winapi.kernel32.GetModuleHandleW(None), 0)

    def _maus(self, an: bool) -> None:
        if self.maus_hook:
            user32.UnhookWindowsHookEx(self.maus_hook)
            self.maus_hook = None
        if an:
            self.maus_hook = user32.SetWindowsHookExW(14, self._maus_proc,
                                                      winapi.kernel32.GetModuleHandleW(None), 0)

    def _schleife(self) -> None:
        self.thread_id = winapi.kernel32.GetCurrentThreadId()
        self._einhaengen()
        self._bereit.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_APP_NEU:
                self._einhaengen()
                if self._maus_noetig():
                    self._maus(True)                            # auch die Maus wieder zuerst dran
            elif msg.message in (WM_APP_MAUS_AN, WM_APP_MAUS_AUS):
                self._maus(self._maus_noetig())
        self._maus(False)
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
            self.hook = None

    def _rueckruf(self, code, wparam, lparam):
        try:
            if code == 0:
                kb = _KBDLLHOOKSTRUCT.from_address(lparam)
                if kb.dwExtraInfo != winapi.MARKE:
                    vk = kb.vkCode
                    unten = wparam in (0x0100, 0x0104)          # WM_KEYDOWN, WM_SYSKEYDOWN
                    if self.gesperrt:
                        return self._gesperrt(vk, unten)
                    if not unten:
                        if vk in self.geschluckt:
                            self.geschluckt.discard(vk)
                            return 1
                    else:
                        mods = None
                        for t_vk, t_mods, aktion, bedingung, _ in self.liste:
                            if t_vk != vk:
                                continue
                            if mods is None:
                                mods = _modifikatoren()
                            if mods != t_mods:
                                continue
                            if bedingung is not None and not bedingung():
                                continue
                            self.geschluckt.add(vk)
                            threading.Thread(target=self._ausfuehren, args=(aktion,), daemon=True).start()
                            return 1
        except Exception as e:                                   # der Hook darf nie hängen
            protokoll(f"Tastatur-Hook: Fehler {e!r}")
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _gesperrt(self, vk: int, unten: bool) -> int:
        """Gesperrt: alles schlucken. Esc halten = Abbruch, Notaus-Kürzel gehen durch."""
        if vk == ESC:
            jetzt = time.monotonic()
            if unten:
                if not self._esc_seit:
                    self._esc_seit = jetzt
                elif jetzt - self._esc_seit >= ABBRUCH_HALTEN:
                    self._abbruch_ausloesen()
            else:
                if self._esc_seit and jetzt - self._esc_seit >= ABBRUCH_HALTEN:
                    self._abbruch_ausloesen()
                self._esc_seit = 0.0
            return 1
        if unten:
            for t_vk, _m, aktion, bedingung, auch_gesperrt in self.liste:
                if auch_gesperrt and t_vk == vk and (bedingung is None or bedingung()):
                    threading.Thread(target=self._ausfuehren, args=(aktion,), daemon=True).start()
                    break
        return 1

    def _maus_rueckruf(self, code, wparam, lparam):
        try:
            info = _MSLLHOOKSTRUCT.from_address(lparam) if code == 0 else None
            if info is not None and info.dwExtraInfo != winapi.MARKE:
                if self.gesperrt:
                    return 1
                if wparam == WM_MOUSEWHEEL and self.rad_an and self.rad is not None and not (
                        self.rad_frei is not None and self.rad_frei(info.pt.x, info.pt.y)):
                    self.rad(ctypes.c_short((info.mouseData >> 16) & 0xFFFF).value)
                    return 1
                # Wunsch 20.12.: Instant Stop liegt auf Maustaste 4 (seitlich, „zurück“ = XBUTTON1) – M3 ist frei
                # (die mittlere Taste nimmst du in GTA selbst fürs Handy)
                x1 = wparam in (WM_XBUTTONDOWN, WM_XBUTTONUP) and (info.mouseData >> 16) & 0xFFFF == XBUTTON1
                if x1 and wparam == WM_XBUTTONDOWN and self.m3 and self.m3[1]():
                    aktion, _g, bedingung = self.m3
                    self._m3_unten = True
                    if bedingung is None or bedingung():
                        threading.Thread(target=self._ausfuehren, args=(aktion,), name="M4", daemon=True).start()
                    else:
                        threading.Thread(target=protokoll, args=("M4: übersprungen – ein Skript läuft gerade",),
                                         daemon=True).start()
                    return 1
                if x1 and wparam == WM_XBUTTONUP and self._m3_unten:   # zum geschluckten Drücken
                    self._m3_unten = False
                    return 1
        except Exception as e:
            protokoll(f"Maus-Hook: Fehler {e!r}")
        return user32.CallNextHookEx(None, code, wparam, lparam)

    @staticmethod
    def _ausfuehren(aktion) -> None:
        try:
            aktion()
        except Exception as e:
            protokoll(f"Tastenkürzel: Fehler {e!r}")


kuerzel = Kuerzel()
