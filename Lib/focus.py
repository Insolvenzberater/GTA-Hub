"""1.2.12 (24.12.: beim Bruder verlor GTA mitten im Spiel den Fokus): Wächter über den Vordergrund.

Windows meldet jeden Wechsel sofort. Drängelt sich einer der unsichtbaren Browser des Hubs (Chat, Karte) vor, bekommt das
Fenster davor den Fokus gleich zurück – egal, was der Browser gerade tut. Außerdem steht im Protokoll, wer GTA den Fokus
genommen hat (nur der Programmname)."""
import ctypes
import os
import threading
from ctypes import wintypes

from . import padguard, winapi
from .log import protokoll

_VORNE = 0x0003                          # EVENT_SYSTEM_FOREGROUND
_PROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG, wintypes.LONG,
                           wintypes.DWORD, wintypes.DWORD)
gta_weg = []                             # wird gerufen, wenn GTA den Vordergrund verliert (eigener Thread)
unsichtbar = []                          # Prüfungen: gehört dieses Fenster zu einem Browser, den man gerade nicht sieht?
_vorher = 0                              # zuletzt vorne, ohne unsichtbare Browser
_vorher_exe = ""                         # … und welches Programm das war
_proc = None                             # muss am Leben bleiben, solange Windows ihn aufruft


def _ist_unsichtbar(h) -> bool:
    for p in unsichtbar:
        try:
            if p(h):
                return True
        except Exception as e:
            protokoll(f"Fokus: Prüfung ging nicht: {e!r}")
    return False


def _von_windows() -> bool:
    """1.4.9: Geht das vorderste Fenster zu oder wird es minimiert, gibt Windows den Fokus selbst an das nächste – auch an ein
    geparktes GTA. Klick auf die Taskleiste und Alt+Tab laufen dagegen immer über den Explorer."""
    v = _vorher
    return bool(v) and _vorher_exe not in ("", "explorer.exe") and (
        not winapi.existiert(v) or winapi.minimiert(v) or not winapi.sichtbar(v))


def wechsel(h) -> None:
    """Fenster h ist gerade nach vorne gekommen."""
    global _vorher, _vorher_exe
    if h and winapi.geparkt(h) and _von_windows():       # niemand hat GTA angeklickt: bleibt unsichtbar, Fokus weitergeben
        winapi.gta_passiv(0)
        protokoll("Fokus: Fenster davor ist zu – Windows gab dem unsichtbaren GTA den Fokus, gleich wieder weg")
        _vorher, _vorher_exe = winapi.vordergrund(), ""
        return
    if h and winapi.geparkt(h):                          # GTA stand neben dem Bildschirm und wurde angeklickt: sofort zurück
        winapi.entparken(h)
        protokoll("GTA-Fenster: angeklickt – aus dem Hintergrund zurück an seinen Platz")
    if not h or h == _vorher:
        return
    vorher = _vorher
    war_gta = bool(vorher) and winapi.prozess_name(winapi.fenster_pid(vorher)) in winapi.GTA_EXE
    if winapi.gewollt != h and _ist_unsichtbar(h):
        if vorher and winapi.existiert(vorher):
            winapi.aktivieren(vorher)
            protokoll("Fokus: Der unsichtbare Browser wollte nach vorne – " + ("GTA" if war_gta else "das Fenster davor")
                      + " hat den Fokus gleich zurück")
        return
    _vorher, _vorher_exe = h, winapi.prozess_name(winapi.fenster_pid(h)).lower()
    if war_gta:
        pid = winapi.fenster_pid(h)
        if pid != os.getpid():                           # die T-Eingabe und der Hub selbst sind gewollt
            protokoll(f"Fokus: GTA nicht mehr vorne, jetzt {winapi.prozess_name(pid) or 'unbekannt'}")
        for f in gta_weg:                                # sofort, nicht erst beim nächsten 5-s-Takt
            threading.Thread(target=f, name="GTA nicht mehr vorne", daemon=True).start()


def _lauf() -> None:
    global _proc, _vorher, _vorher_exe
    u = ctypes.WinDLL("user32")
    u.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, _PROC, wintypes.DWORD, wintypes.DWORD,
                                  wintypes.DWORD]
    u.SetWinEventHook.restype = wintypes.HANDLE

    def ruf(_hook, _ereignis, h, _obj, _kind, _thread, _zeit):
        try:
            wechsel(h or 0)
        except Exception as e:
            protokoll(f"Fokus: Fehler {e!r}")
    padguard.fenster_anlegen()
    _vorher = winapi.vordergrund()
    _vorher_exe = winapi.prozess_name(winapi.fenster_pid(_vorher)).lower()
    _proc = _PROC(ruf)
    if not u.SetWinEventHook(_VORNE, _VORNE, None, _proc, 0, 0, 0):
        protokoll("Fokus: Wächter ließ sich nicht starten")
        return
    sperre = wintypes.DWORD()
    if u.SystemParametersInfoW(0x2000, 0, ctypes.byref(sperre), 0) and sperre.value < 1000:   # SPI_GETFOREGROUNDLOCKTIMEOUT
        protokoll(f"Fokus: Windows lässt hier jedes Programm nach vorne (ForegroundLockTimeout {sperre.value} ms)")
    m = wintypes.MSG()
    while u.GetMessageW(ctypes.byref(m), None, 0, 0) > 0:
        u.DispatchMessageW(ctypes.byref(m))


def starten() -> None:
    from Module import webmap, webchannel
    unsichtbar[:] = [webchannel.unsichtbar_vorne, webmap.unsichtbar_vorne]
    threading.Thread(target=_lauf, daemon=True, name="Fokus-Wächter").start()
