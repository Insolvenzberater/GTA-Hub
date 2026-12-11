"""Läuft GTA? – Prozesse und Fenster (kurz gecacht, die Anzeige fragt oft)."""
import threading
import time

import psutil

from . import winapi

_lock = threading.Lock()
_stand = 0.0
_namen: dict = {}            # name (klein) -> [pid, …]


def _aktualisieren() -> None:
    global _stand, _namen
    with _lock:
        if time.monotonic() - _stand < 0.4:
            return
        namen = {}
        for p in psutil.process_iter(["name"]):
            n = (p.info.get("name") or "").lower()
            if n:
                namen.setdefault(n, []).append(p.pid)
        _namen, _stand = namen, time.monotonic()


def pid(name: str) -> int:
    """Wie ProcessExist(name): erste PID oder 0."""
    _aktualisieren()
    p = _namen.get(name.lower())
    return p[0] if p else 0


def pids(name: str) -> list:
    _aktualisieren()
    return list(_namen.get(name.lower(), []))


def laeuft(*namen) -> bool:
    return any(pid(n) for n in namen)


def gta_laeuft() -> bool:
    """GTA-Prozess da (Enhanced oder alt)."""
    return laeuft("GTA5_Enhanced.exe", "GTA5.exe")


def gta_da() -> bool:
    """Läuft GTA schon (Fenster ODER Prozess)? Dann ist der GTA-Start gesperrt."""
    return bool(winapi.gta_fenster()) or laeuft("GTA5_Enhanced.exe", "GTA5.exe", "PlayGTAV.exe")


def frisch() -> None:
    """Cache verwerfen (z. B. direkt nach dem Schließen von GTA)."""
    global _stand
    _stand = 0.0
