"""Läuft GTA? – Prozesse und Fenster (kurz gecacht, die Anzeige fragt oft)."""
import threading
import time

import psutil

from . import winapi

_lock = threading.Lock()
_stand = 0.0
_namen: dict = {}            # name (klein) -> [pid, …]
_SPIEL = ("gta5_enhanced.exe", "gta5.exe")
_spiel_um = 0.0              # time.time(), wann der Spiel-Prozess zuletzt da war
START_MAX = 900.0            # s: so lange darf der Rockstar-Launcher brauchen (auch mit GTA-Update), bis das Spiel da ist
REST_NACH = 15.0             # s: so lange nach dem Spiel darf PlayGTAV.exe noch da sein, dann ist es nur ein Rest


def _aktualisieren() -> None:
    global _stand, _namen, _spiel_um
    with _lock:
        if time.monotonic() - _stand < 0.4:
            return
        namen = {}
        for p in psutil.process_iter(["name"]):
            n = (p.info.get("name") or "").lower()
            if n:
                namen.setdefault(n, []).append(p.pid)
        _namen, _stand = namen, time.monotonic()
        if any(n in namen for n in _SPIEL):
            _spiel_um = time.time()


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
    return bool(winapi.gta_fenster()) or laeuft("GTA5_Enhanced.exe", "GTA5.exe") or _startet()


def _startet() -> bool:
    """PlayGTAV.exe da, das Spiel (noch) nicht. 25.12.: Nach einem Absturz bleibt PlayGTAV.exe mit dem Rockstar-Launcher
    oft stehen – der Hub hielt GTA dann für offen: Der Chat pausierte nicht, deine Grafik kam nicht zurück und GTA ließ
    sich nicht starten. War das Spiel seit dem Start von PlayGTAV.exe schon da und ist weg, ist es nur ein Rest."""
    p = pid("PlayGTAV.exe")
    if not p:
        return False
    try:
        seit = psutil.Process(p).create_time()
    except (psutil.Error, OSError):
        return True
    if _spiel_um < seit:                         # Spiel noch nie gesehen: startet – oder der Hub kam erst nach dem Absturz
        return time.time() - seit < START_MAX
    return time.time() - _spiel_um < REST_NACH


def frisch() -> None:
    """Cache verwerfen (z. B. direkt nach dem Schließen von GTA)."""
    global _stand
    _stand = 0.0
