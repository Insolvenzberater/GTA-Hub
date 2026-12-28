"""ViGEm: virtueller Xbox-360-Controller (über ViGEmClient.dll + ViGEmBus-Treiber).

Controller-Eingaben kommen in GTA auch an, wenn das Fenster im Hintergrund ist
(Steam Input muss für GTA an sein). Gleiches Prinzip wie das Python-AFK-Skript (vgamepad).
"""
import ctypes
import os
import threading
import time

from . import clock, padguard


class XUSB_REPORT(ctypes.Structure):
    _fields_ = [("wButtons", ctypes.c_ushort), ("bLeftTrigger", ctypes.c_ubyte), ("bRightTrigger", ctypes.c_ubyte),
                ("sThumbLX", ctypes.c_short), ("sThumbLY", ctypes.c_short),
                ("sThumbRX", ctypes.c_short), ("sThumbRY", ctypes.c_short)]


OK = 0x20000000
NICHT_EINGESTECKT = 0xE0000007

BTN = {"Up": 0x0001, "Down": 0x0002, "Left": 0x0004, "Right": 0x0008, "Start": 0x0010, "Back": 0x0020,
       "LB": 0x0100, "RB": 0x0200, "A": 0x1000, "B": 0x2000, "X": 0x4000, "Y": 0x8000}

FEHLER = {
    0xE0000001: "ViGEmBus-Treiber nicht gefunden (nicht installiert?)",
    0xE0000002: "Kein freier Controller-Slot mehr",
    0xE0000007: "Virtueller Controller ist (noch) nicht eingesteckt",
    0xE0000008: "ViGEmBus-Treiber und DLL passen nicht zusammen",
    0xE0000009: "Kein Zugriff auf den ViGEmBus-Treiber",
}


def text(err: int) -> str:
    return FEHLER.get(err, f"ViGEm-Fehler 0x{err:08X}")


class PadFehler(Exception):
    pass


_dll = None


def _laden(pfad: str):
    global _dll
    if _dll:
        return _dll
    if not os.path.exists(pfad):
        raise PadFehler(f"ViGEmClient.dll fehlt:\n{pfad}")
    try:
        d = ctypes.CDLL(pfad)
    except OSError:
        raise PadFehler("ViGEmClient.dll konnte nicht geladen werden.")
    vp = ctypes.c_void_p
    for name, args, res in [("vigem_alloc", [], vp), ("vigem_free", [vp], None),
                            ("vigem_connect", [vp], ctypes.c_uint), ("vigem_disconnect", [vp], None),
                            ("vigem_target_x360_alloc", [], vp), ("vigem_target_free", [vp], None),
                            ("vigem_target_add", [vp, vp], ctypes.c_uint),
                            ("vigem_target_remove", [vp, vp], ctypes.c_uint),
                            ("vigem_target_x360_update", [vp, vp, XUSB_REPORT], ctypes.c_uint)]:
        try:
            f = getattr(d, name)
        except AttributeError:
            raise PadFehler(f"Funktion fehlt in ViGEmClient.dll: {name}")
        f.argtypes, f.restype = args, res
    _dll = d
    return d


class Pad:
    """Ein eingesteckter virtueller Controller."""

    def __init__(self, dll_pfad: str):
        self.d = _laden(dll_pfad)
        self.lock = threading.RLock()
        self.report = XUSB_REPORT()
        self.client = self.target = None
        self.plugged = False
        self.wartezeit = 0                     # ms, bis Windows den Controller angenommen hat

        self.client = self.d.vigem_alloc()
        err = self.d.vigem_connect(self.client)
        if err != OK:
            self.d.vigem_free(self.client)
            self.client = None
            raise PadFehler(text(err))
        self.target = self.d.vigem_target_x360_alloc()
        self.rein()

    def rein(self) -> None:
        err = self.d.vigem_target_add(self.client, self.target)
        if err != OK:
            self.close()
            raise PadFehler(text(err))
        self.plugged = True
        # Beim Einstecken richtet Windows den Xbox-Treiber noch ein -> warten, solange
        # "nicht eingesteckt" gemeldet wird (bis 20 s, wie im alten Hub)
        beginn = clock.jetzt()
        while True:
            err = self._senden()
            if err == OK:
                self.wartezeit = clock.jetzt() - beginn
                break
            if err != NICHT_EINGESTECKT or clock.jetzt() - beginn > 20000:
                self.close()
                raise PadFehler(text(err))
            time.sleep(0.2)

    def raus(self) -> None:
        """Nur ausstecken; rein() steckt denselben Controller wieder ein."""
        with self.lock:
            if self.plugged:
                self.reset()
                self.d.vigem_target_remove(self.client, self.target)
                self.plugged = False

    def _senden(self) -> int:
        return self.d.vigem_target_x360_update(self.client, self.target, self.report)

    def update(self) -> None:
        with self.lock:
            err = self._senden()
            if err == NICHT_EINGESTECKT:            # kurz nicht bereit -> einmal nachfassen
                time.sleep(0.2)
                err = self._senden()
            if err != OK:
                raise PadFehler(text(err))

    def reset(self) -> None:
        """Alles loslassen."""
        with self.lock:
            ctypes.memset(ctypes.addressof(self.report), 0, ctypes.sizeof(self.report))
            self.update()

    def tap(self, name: str, halten: float = 100) -> None:
        """Knopf kurz drücken. name = Knopf aus BTN oder 'Stick_Vor'. halten = ms."""
        padguard.frei_machen()                          # nie in ein Windows-Menü drücken
        with self.lock:
            if name == "Stick_Vor":
                self.report.sThumbLY = 32767
            else:
                self.report.wButtons = BTN[name]
            self.update()
        clock.schlafen(halten)
        self.reset()

    def stick(self, x: int, y: int, halten: float) -> None:
        """Linken Stick halten (x/y: -32768..32767, y positiv = nach vorne). Kommt dabei ein Windows-Menü nach vorne,
        loslassen, ihm den Fokus wegnehmen und weiter."""
        rest = halten
        while rest > 0:
            padguard.frei_machen()
            with self.lock:
                self.report.sThumbLX = x
                self.report.sThumbLY = y
                self.update()
            beginn = clock.jetzt()
            while clock.jetzt() - beginn < rest and not padguard.stoert():
                clock.schlafen(min(50, max(1, rest - (clock.jetzt() - beginn))))
            self.reset()
            rest -= clock.jetzt() - beginn

    def close(self) -> None:
        with self.lock:
            if self.target:
                if self.plugged:
                    try:
                        self.reset()
                    except PadFehler:
                        pass
                    self.d.vigem_target_remove(self.client, self.target)
                    self.plugged = False
                self.d.vigem_target_free(self.target)
                self.target = None
            if self.client:
                self.d.vigem_disconnect(self.client)
                self.d.vigem_free(self.client)
                self.client = None
