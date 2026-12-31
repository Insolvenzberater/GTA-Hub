"""1.1.57: Wächter – hängt die Oberfläche (nichts kann gezeichnet werden), steht im Protokoll wann und wie lange. Für PCs, auf
denen Animationen stocken, die hier flüssig laufen. 1.1.104: dazu, woran: was die Oberfläche und die anderen Threads gerade
taten und wie voll der Prozessor war."""
import ctypes
import os
import sys
import threading
import time

from .log import protokoll

TAKT = 100                               # ms: so oft ruft die Oberfläche takt() auf
HAENGT = 300                             # ms darüber: das steht im Protokoll …
PAUSE = 10                               # s: … höchstens so oft


def _last() -> tuple:
    """(Leerlauf, alles) des Prozessors seit dem Start von Windows"""
    z = [ctypes.c_ulonglong() for _ in range(3)]
    ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(x) for x in z))
    return z[0].value, z[1].value + z[2].value


def _ort(f, tief: int) -> str:
    """Wo ein Thread gerade steht: „Datei:Zeile Funktion < Aufrufer < …“"""
    erg = []
    while f and len(erg) < tief:
        erg.append(f"{os.path.basename(f.f_code.co_filename)}:{f.f_lineno} {f.f_code.co_name}")
        f = f.f_back
    return " < ".join(erg)


class Waechter:
    """Im Thread der Oberfläche anlegen und dort alle TAKT ms takt() aufrufen."""

    def __init__(self):
        self._haupt = threading.get_ident()
        self._zuletzt, self._gemeldet, self._grund = time.perf_counter(), 0.0, ""

    def starten(self) -> None:
        threading.Thread(target=self._lauf, daemon=True, name="Wächter").start()

    def takt(self) -> None:
        jetzt = time.perf_counter()
        luecke = (jetzt - self._zuletzt) * 1000 - TAKT
        self._zuletzt = jetzt
        if luecke >= HAENGT and jetzt - self._gemeldet >= PAUSE:
            self._gemeldet = jetzt
            protokoll(f"Oberfläche hing {luecke:.0f} ms" + (f" – {self._grund}" if self._grund else ""))
        self._grund = ""

    def _lauf(self) -> None:
        vor, gesehen = _last(), 0.0
        while True:
            time.sleep(0.15)
            seit, neu = self._zuletzt, _last()
            if time.perf_counter() - seit > 0.4 and seit != gesehen:
                gesehen = seit
                self._grund = self._warum(100 - 100 * (neu[0] - vor[0]) / max(1, neu[1] - vor[1]))
            vor = neu

    def _warum(self, voll: float) -> str:
        namen = {t.ident: t.name for t in threading.enumerate()}
        bilder = sys._current_frames()
        andere = [f"{namen.get(i, i)}: {_ort(f, 1)}" for i, f in bilder.items()
                  if i not in (self._haupt, threading.get_ident()) and f.f_code.co_name not in ("wait", "_wait_for_tstate_lock")]
        return f"Prozessor {voll:.0f} % | {_ort(bilder.get(self._haupt), 5)} | daneben: {'; '.join(andere[:8])}"
