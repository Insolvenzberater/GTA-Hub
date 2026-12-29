"""Bilder für die Seite Autos (Wunsch 29.12.): Klick auf ein Auto -> freigestelltes Bild aus der öffentlichen Fahrzeugliste der
FiveM-Doku. Geladen wird nur, was man anklickt; danach liegt es in data/Cars und kommt von dort (nicht in der Cloud-Sicherung).
Die Modellnamen („m“) stehen in Lib/vehicles.json, dort fehlt „m“, wenn es kein Bild gibt."""
import os
import re
import threading
import time
import urllib.request

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage

from . import files, paths
from .log import protokoll

URL = "https://docs.fivem.net/vehicles/{}.webp"
GROESSTE, NOCHMAL = 4_000_000, 60.0          # Bytes · nach einem Fehlschlag so lange nicht wieder versuchen (s)
BREIT, HOCH = 900, 520                       # größer zeigt es der Hub nie


class _Melder(QObject):
    da = Signal(str, QImage)                 # Modell, Bild (leer = gerade nicht zu bekommen)


melder = _Melder()
_fertig: dict = {}                           # Modell -> QImage, die zuletzt gezeigten
_fehl: dict = {}
_laeuft: set = set()
_lock = threading.Lock()


def _pfad(modell: str) -> str:
    return paths.daten(os.path.join("Cars", f"car-{modell}.webp"))


def _lesen(roh: bytes) -> QImage:
    b = QImage.fromData(roh, "webp") if roh[:4] == b"RIFF" and roh[8:12] == b"WEBP" else QImage()
    if b.isNull() or b.width() <= BREIT and b.height() <= HOCH:
        return b
    return b.scaled(BREIT, HOCH, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _holen(modell: str) -> None:
    bild = QImage()
    try:
        ziel = _pfad(modell)
        if os.path.isfile(ziel):
            with open(ziel, "rb") as f:
                bild = _lesen(f.read())
        if bild.isNull():
            with urllib.request.urlopen(urllib.request.Request(URL.format(modell), headers={"User-Agent": "GTA-Hub"}), timeout=10) as r:
                roh = r.read(GROESSTE)
            bild = _lesen(roh)
            if not bild.isNull():
                os.makedirs(os.path.dirname(ziel), exist_ok=True)
                with open(ziel + ".tmp", "wb") as f:
                    f.write(roh)
                files.tauschen(ziel + ".tmp", ziel)
    except Exception as f:
        protokoll(f"Autos: Bild {modell} nicht geladen ({type(f).__name__})")
    with _lock:
        _laeuft.discard(modell)
        if bild.isNull():
            _fehl[modell] = time.monotonic()
        else:
            _fertig[modell] = bild
            while len(_fertig) > 40:
                _fertig.pop(next(iter(_fertig)))
    melder.da.emit(modell, bild)


def fertig(modell: str):
    """Bild, wenn es schon im Speicher ist, sonst None"""
    return _fertig.get(modell)


def geht(modell: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9_]+", modell or "")) and time.monotonic() - _fehl.get(modell, -NOCHMAL) >= NOCHMAL


def holen(modell: str) -> None:
    """Von der Platte oder aus dem Netz, im Hintergrund -> melder.da"""
    with _lock:
        if modell in _laeuft or not geht(modell):
            return
        _laeuft.add(modell)
    threading.Thread(target=_holen, args=(modell,), daemon=True, name="Auto-Bild").start()
