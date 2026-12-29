"""1.5.15 (28.12.): Der Controller vom Hub bleibt drin, solange GTA läuft, und reicht deinen durch.

Wunsch: Während AFK darf dein Controller nichts an GTA schicken (nebenbei läuft ein anderes Spiel), sonst schon. Getrennt
oder ausgeschaltet wird er dafür nie.

GEMESSEN (27./28.12.2026, GTA Online und Hauptmenü)
  GTA hört nur auf EINEN Controller: auf den, der sich als Erster meldet, Stick oder Knopf. Nach dem Einstecken braucht es rund
  2 s, bis es ihn überhaupt hört. Danach bleibt jeder andere stumm, auch wenn der gewählte wieder geht (erst neu eingesteckt
  hat er wieder eine Chance). Der Platz bei Steam spielt keine Rolle.
  Hub steckt still, deiner drückt zuerst     GTA hört auf deinen
  deiner steckt still, Hub drückt zuerst     GTA hört auf den Hub
  Hub bewegt sich gleich nach dem Einstecken GTA hört auf den Hub, deiner kommt nicht an
  500 von 32767 am Stick bewegen die Kamera nicht, reichen beim GTA-Start aber nicht, wenn deiner gleichzeitig drückt.
  Darum beim Laden kräftig, danach winzig (28.12.: 20000 mitten im Spiel wackelte sichtbar). Trigger 1 zählt gar nicht
  solange der gewählte an ist               übernimmt niemand mehr, auch nicht frisch eingesteckt (0 von 8, 28.12.). Darum bleibt
                                             der vom Hub drin, bis GTA zu ist, auch bei Hub-Neustart und Update
  Hub reicht deinen durch                    GTA hört auf dich, Verzögerung 1 ms
  GTA hört schon auf deinen                  Umschalten oder eine leere Belegung in Steam ändern daran nichts. Geht deiner einmal
                                             aus und der Hub steckt sich neu ein, übernimmt der Hub
  Tastatur in GTA benutzt, dann geht deiner  GTA wechselt auf deinen und bleibt dabei, der Hub ist stumm (29.12., nachgestellt:
  an und drückt                              0 von 4, vorher 4 von 4). Kein anderes Spiel und kein Steam ist dafür nötig.
                                             Meldet sich der Hub sofort, wenn deiner dazukommt, behält er GTA. War deiner an und
                                             ist jetzt aus, steckt sich der Hub zur Sicherheit neu ein, sobald ein Skript startet

DARUM EIN EIGENER PROZESS
  Ginge der Hub-Controller mit dem Hub weg, wäre deiner in GTA stumm. Der Helfer lebt, bis GTA zu ist, und ein neu gestarteter
  Hub hängt sich wieder an. Außerdem wartet kein Tastendruck, wenn der Hub gerade rechnet (wie bei mousehelper.py).
  Der Hub schreibt in einen gemeinsamen Speicher (Aufbau: _FELDER), der Helfer liest ihn alle 2 ms.

GRENZE
  Durchreichen geht nur mit Xbox-Controllern (XInput). Bei anderen steckt der vom Hub wie früher nur während der Skripte."""
import ctypes
import mmap
import os
import struct
import subprocess
import sys
import time
from ctypes import wintypes

from . import clock, controller, paths, vigem
from .log import protokoll

NAME = os.environ.get("HUB_PAD_NAME", "GTA-Hub-Pad-1")          # neue Zahl, wenn sich der Aufbau ändert
_FELDER = {"hub": (0, "I"), "gta": (4, "I"), "art": (8, "I"), "ende": (12, "I"), "nr": (20, "I"),
           "bericht": (24, "12s"), "helfer": (36, "I"), "stand": (40, "I"), "fehler": (44, "I"), "dauer": (48, "I"),
           "erster": (52, "I"), "faellig": (56, "I")}
NICHTS, DURCH, SKRIPT = range(3)                                # art: dein Controller kommt nicht an | kommt an | Skript steuert
PRODUKT = 0x028E                                                # als solcher meldet sich der vom Hub (Xbox-360-Controller)
STARTET, STECKT, KAPUTT = range(3)                              # stand
TAKT = 0.002                                                    # s
MELDEN = 20.0                                                   # s: so lange meldet er sich nach dem Einstecken. Mit 3,5 hat GTA ihn manchmal verpasst
KRAEFTIG, WINZIG = 20000, 1000                                  # von 32767: beim Laden sieht man nichts, danach darf die Kamera nicht wackeln
LADEN = 90.0                                                    # s: beim GTA-Start so lange durchgehend, dann ist das Hauptmenü da
SUCHEN = 0.2                                                    # s: so schnell merkt er, dass deiner dazukommt, und meldet sich vor ihm
HOEREN = 2500                                                   # ms: so lange braucht GTA nach dem Umstecken, bis es ihn hört

_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.OpenProcess.argtypes, _k.OpenProcess.restype = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD], wintypes.HANDLE
_k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
_k.CloseHandle.argtypes = [wintypes.HANDLE]
_k.GetCurrentProcess.restype = wintypes.HANDLE
_k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class _Speicher:
    def __init__(self):
        self.m = mmap.mmap(-1, 64, NAME)

    def __getitem__(self, n):
        ab, art = _FELDER[n]
        return struct.unpack_from("<" + art, self.m, ab)[0]

    def __setitem__(self, n, wert):
        ab, art = _FELDER[n]
        struct.pack_into("<" + art, self.m, ab, wert)


def _lebt(pid: int) -> bool:
    h = _k.OpenProcess(0x100000, False, pid) if pid else None    # SYNCHRONIZE
    if not h:
        return False
    try:
        return _k.WaitForSingleObject(h, 0) == 0x102             # WAIT_TIMEOUT = läuft noch
    finally:
        _k.CloseHandle(h)


# --- im Hub ---------------------------------------------------------------------------------------------------------
_s = None


def _speicher() -> _Speicher:
    global _s
    _s = _s or _Speicher()
    return _s


def laeuft() -> bool:
    return _lebt(_speicher()["helfer"])


def starten(gta_pid: int) -> int:
    """Steckt den Controller ein. Gibt zurück, wie lange Windows dafür brauchte (ms), 0 = er steckte schon."""
    s = _speicher()
    if laeuft():
        s["hub"], s["ende"] = os.getpid(), 0
        if gta_pid:
            s["gta"] = gta_pid
        return 0
    s["helfer"] = s["stand"] = s["fehler"] = s["ende"] = s["dauer"] = s["erster"] = s["faellig"] = 0
    s["art"], s["hub"], s["gta"] = NICHTS, os.getpid(), gta_pid
    p = subprocess.Popen([sys.executable, "-m", "Lib.padbridge"], cwd=os.path.dirname(paths.LIB), close_fds=True,
                         creationflags=0x00000008)                # DETACHED_PROCESS: überlebt den Hub
    ende = clock.jetzt() + 25000
    while s["stand"] == STARTET and clock.jetzt() < ende and (p.poll() is None or laeuft()):
        time.sleep(.05)
    if s["stand"] != STECKT:
        s["ende"] = 1
        raise vigem.PadFehler(vigem.text(s["fehler"]) if s["fehler"] else "Der Controller-Helfer startet nicht.")
    return max(1, s["dauer"])


def takt(gta_pid: int, durch: bool) -> None:
    """durch = dein Controller soll gerade in GTA ankommen. Läuft ein Skript, bleibt es dabei, dass er nicht ankommt."""
    s = _speicher()
    if not laeuft():
        return
    s["hub"] = os.getpid()
    if gta_pid:
        s["gta"] = gta_pid
    if s["art"] != SKRIPT:
        s["art"] = DURCH if durch else NICHTS


def erster() -> bool:
    """GTA hört auf den Hub-Controller. Nein = ungewiss: GTA lief schon, als er dazukam, und deiner war an. Geht deiner einmal
    aus, steckt sich der vom Hub von selbst um, dann ist es sicher."""
    return bool(_speicher()["erster"])


def loslassen() -> None:
    """Der Hub geht zu. Ohne GTA geht der Helfer gleich mit, sonst reicht er deinen weiter durch, bis GTA zu ist."""
    s = _speicher()
    if s["hub"] == os.getpid():                                  # beim Neustart gehört er schon dem neuen Hub
        s["art"], s["hub"] = NICHTS, 0


def beenden() -> None:
    s = _speicher()
    pid = s["helfer"]
    s["ende"] = 1
    ende = clock.jetzt() + 3000
    while _lebt(pid) and clock.jetzt() < ende:
        time.sleep(.02)


class Pad(vigem.Pad):
    """Für die Skripte: benimmt sich wie vigem.Pad, die Eingaben gehen über den Helfer. Solange es ihn gibt, kommt dein
    eigener Controller nicht in GTA an."""
    umstecken = False

    def __init__(self, gta_pid: int):
        import threading
        self.lock = threading.RLock()
        self.report = vigem.XUSB_REPORT()
        self.s = _speicher()
        self.wartezeit = starten(gta_pid)
        self.plugged = True
        self.reset()
        self.umstecken = bool(self.s["faellig"])                 # deiner war an: GTA hört vielleicht noch auf ihn
        self.s["art"] = SKRIPT

    def _warten(self) -> None:
        """Vor der ersten Eingabe: Der Helfer steckt sich gerade um, GTA braucht danach kurz. Wartet im Skript, nie in der Oberfläche."""
        self.umstecken = False
        ende = clock.jetzt() + 3000
        while self.s["faellig"] and laeuft() and clock.jetzt() < ende:
            time.sleep(.02)
        if not self.s["faellig"]:
            time.sleep(HOEREN / 1000)

    def _senden(self) -> int:
        if self.umstecken and any(bytes(self.report)):
            self._warten()
        if not _lebt(self.s["helfer"]):
            raise vigem.PadFehler("Der Controller-Helfer läuft nicht mehr.")
        self.s["bericht"] = bytes(self.report)
        self.s["nr"] = (self.s["nr"] + 1) & 0xFFFFFFFF
        return vigem.OK

    def close(self) -> None:
        self.plugged = False
        self.s["art"] = NICHTS


# --- im Helfer ------------------------------------------------------------------------------------------------------
class _Zustand(ctypes.Structure):
    _fields_ = [("nr", wintypes.DWORD), ("r", vigem.XUSB_REPORT)]


_RUETTELN = ctypes.WINFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_ubyte, ctypes.c_ubyte, ctypes.c_ubyte,
                               ctypes.c_void_p)


class _Helfer:
    def __init__(self, s):
        self.s, self.pad, self.x = s, vigem.Pad(paths.DLL), ctypes.WinDLL("xinput1_4")
        self.z, self.nr, self.platz, self.zuletzt = _Zustand(), {}, -1, 0.0
        self.geraete = []
        self.motor = _RUETTELN(self._ruetteln)
        d = self.pad.d
        try:
            f = d.vigem_target_x360_register_notification
            f.argtypes, f.restype = [ctypes.c_void_p, ctypes.c_void_p, _RUETTELN, ctypes.c_void_p], ctypes.c_uint
            f(self.pad.client, self.pad.target, self.motor, None)
        except AttributeError:
            pass

    def _eigener(self) -> int:
        """Eigener Platz, damit er nie sich selbst durchreicht (nur ohne HidHide sieht er ihn überhaupt). Die Nummer allein reicht
        nicht: Ein Bluetooth-Controller kann dieselbe haben, weil der vom Hub versteckt ist (28.12.: deiner kam nie in GTA an)."""
        try:
            f, n = self.pad.d.vigem_target_x360_get_user_index, wintypes.ULONG(9)
            f.argtypes, f.restype = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_uint
            if f(self.pad.client, self.pad.target, ctypes.byref(n)) != vigem.OK:
                return 9
            c = controller._Faehigkeiten()
            return n.value if self.x[108](1, n.value, 0, ctypes.byref(c)) == 0 and c.pid == PRODUKT else 9
        except AttributeError:
            return 9

    def _ruetteln(self, _c, _t, gross, klein, _led, _u) -> None:
        """GTA lässt den Hub-Controller vibrieren -> weiter an deinen."""
        if self.platz >= 0:
            v = (wintypes.WORD * 2)(gross * 257, klein * 257)
            self.x.XInputSetState(self.platz, ctypes.byref(v))

    def suchen(self) -> None:
        """Leere Plätze abzufragen dauert, darum nicht bei jedem Durchgang."""
        eigen = self._eigener()
        self.nr.pop(eigen, None)
        for i in range(4):
            if i not in self.nr and i != eigen and self.x.XInputGetState(i, ctypes.byref(self.z)) == 0:
                self.nr[i] = self.z.nr
                self.platz = i
                self.geraete = [g for g, _ in controller.alle()]
                protokoll(f"Controller-Helfer: deiner ist da (Platz {i + 1}) und kommt in GTA an, solange kein Skript läuft")

    def lesen(self):
        """Neuer Stand von dem Controller, der sich gerade gemeldet hat, sonst None."""
        neu = None
        for i in list(self.nr):
            if self.x.XInputGetState(i, ctypes.byref(self.z)):
                del self.nr[i]
                stand = controller.akku(self.geraete)
                protokoll("Controller-Helfer: deiner ist weg" + (f" – Akku zuletzt {stand}" if stand else ""))
                if i == self.platz:
                    self.platz = next(iter(self.nr), -1)
                    neu = bytes(12)                              # weg: nichts gedrückt lassen
            elif self.z.nr != self.nr[i]:
                self.nr[i], self.platz = self.z.nr, i
                neu = bytes(self.z.r)
        return neu

    def senden(self, bericht: bytes) -> None:
        ctypes.memmove(ctypes.byref(self.pad.report), bericht, 12)
        self.pad._senden()


def _alter(pid: int) -> float:
    """Sekunden seit dem Start des Programms."""
    h = _k.OpenProcess(0x1000, False, pid)                       # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return 0.0
    try:
        t = [wintypes.FILETIME() for _ in range(4)]
        _k.GetProcessTimes(wintypes.HANDLE(h), *map(ctypes.byref, t))
        return time.time() - ((t[0].dwHighDateTime << 32 | t[0].dwLowDateTime) / 1e7 - 11644473600)
    finally:
        _k.CloseHandle(h)


def _vorne(pid: int) -> bool:
    n = wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(ctypes.windll.user32.GetForegroundWindow()), ctypes.byref(n))
    return bool(pid) and n.value == pid


def _lauf() -> None:
    s = _Speicher()
    s["helfer"] = os.getpid()
    try:
        h = _Helfer(s)
    except vigem.PadFehler as ex:
        s["fehler"], s["stand"] = next((n for n, x in vigem.FEHLER.items() if x == str(ex)), vigem.NICHT_EINGESTECKT), KAPUTT
        return
    s["dauer"], s["stand"] = int(h.pad.wartezeit), STECKT
    ctypes.WinDLL("winmm").timeBeginPeriod(1)
    _k.SetPriorityClass(_k.GetCurrentProcess(), 0x8000)          # etwas über normal
    h.suchen()
    gta = nr = 0
    war, letzter, hub, geboren, skript = None, bytes(12), True, 0.0, False
    langsam = suchen = melden = 0.0
    while not s["ende"]:
        t = time.monotonic()
        da = bool(h.nr)
        if t >= suchen:
            suchen = t + SUCHEN
            h.suchen()
            if h.nr and not da:                                  # deiner ist gerade dazugekommen: GTA hört ihn erst in 2 s
                melden, s["faellig"] = max(melden, t + MELDEN), 0
        if t >= langsam:                                         # zweimal je Sekunde: Wer ist noch da?
            langsam, hub = t + .5, _lebt(s["hub"])
            if s["gta"] and not _lebt(s["gta"]):
                s["gta"] = gta = 0
            if not hub and not s["gta"]:
                break
            if s["gta"] != gta:                                  # neues GTA
                gta, alter = s["gta"], _alter(s["gta"])
                geboren = t - alter
                melden = t + max(MELDEN, LADEN - alter)
                s["erster"], s["faellig"] = int(alter < 30 or not h.nr), 0
        da = bool(h.nr)
        stand = h.lesen()
        if da and not h.nr:
            s["faellig"] = 1
        # deiner ist aus: neu hinein, dann nimmt GTA den vom Hub. Mitten im Skript nur, wenn GTA ihn sicher noch nicht hört
        laeuft_eins = s["art"] == SKRIPT                         # nur einmal lesen: der Hub kann es jederzeit ändern
        beginnt, skript = laeuft_eins and not skript, laeuft_eins
        if s["faellig"] and not h.nr and (beginnt or not s["erster"]):
            h.pad.raus()
            time.sleep(.4)
            h.pad.rein()
            s["erster"], s["faellig"], war, melden = 1, 0, None, time.monotonic() + MELDEN
        letzter = letzter if stand is None else stand
        art = s["art"]
        if not hub:
            art = DURCH if _vorne(gta) else NICHTS               # ohne Hub hält Steam nichts fest
        if gta and t < melden:                                   # rechter Stick hin und her, ohne dass man etwas davon sieht
            r = vigem.XUSB_REPORT.from_buffer_copy(s["bericht"] if art == SKRIPT else letzter if art == DURCH else bytes(12))
            x = KRAEFTIG if t - geboren < LADEN else WINZIG
            r.sThumbRX = r.sThumbRX or (x if int(t * 10) % 2 else -x)
            h.senden(bytes(r))
            war = None                                           # danach wieder den echten Stand
            time.sleep(.004)
            continue
        bericht = None
        if art == SKRIPT:
            if s["nr"] != nr or war != art:
                nr, bericht = s["nr"], s["bericht"]
        elif art == DURCH:
            bericht = letzter if war != art else stand
        elif war != art:
            bericht = bytes(12)
        if bericht is not None:
            h.senden(bericht)
        war = art
        time.sleep(TAKT if art == SKRIPT or h.nr else .02)
    s["helfer"] = 0                                              # ab hier zählt er nicht mehr, ein neuer darf schon starten
    h.pad.close()
    if not hub:                                                  # der Hub ist zu und räumt nicht mehr auf
        from . import hidhide
        hidhide.aufraeumen()


if __name__ == "__main__":
    try:
        _lauf()
    except Exception:
        import traceback
        protokoll("Controller-Helfer abgestürzt: " + traceback.format_exc().replace("\n", " | "))
        raise
