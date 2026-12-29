"""Bilder für die Seite Autos (Wunsch 29.12.): Klick auf ein Auto -> freigestelltes Bild aus der öffentlichen Fahrzeugliste der
FiveM-Doku, für die neuesten Autos ein Foto von gtabase.com, das der Hub mit der Schablone aus Lib/carmasks freistellt. Geladen wird nur, was man anklickt; danach liegt es in data/Cars
und kommt von dort (nicht in der Cloud-Sicherung). In Lib/vehicles.json steht der Modellname („m“) oder das Foto („f“)."""
import os
import re
import threading
import time
import urllib.request

import numpy as np
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QImage

from . import files, paths
from .log import protokoll

URL = "https://docs.fivem.net/vehicles/{}.webp"
FOTO_URL = "https://www.gtabase.com/{}"
FREI_URL = "https://raw.githubusercontent.com/{}"      # freigestellte Spielbilder aus Sammlungen auf GitHub, fester Stand
GROESSTE, NOCHMAL = 4_000_000, 60.0          # Bytes · nach einem Fehlschlag so lange nicht wieder versuchen (s)
MASKEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "carmasks")
BREIT, HOCH = 900, 520                       # größer zeigt es der Hub nie
_ERLAUBT = re.compile(r"[a-z0-9_]+|(?:[A-Za-z0-9_-]+/)+[A-Za-z0-9_-]+\.(?:jpg|png)")


class _Melder(QObject):
    da = Signal(str, QImage)                 # Kennung, Bild (leer = gerade nicht zu bekommen)


melder = _Melder()
_fertig: dict = {}                           # Kennung (Modell oder Foto) -> QImage, die zuletzt gezeigten
_fehl: dict = {}
_laeuft: set = set()
_lock = threading.Lock()


def kennung(e) -> str:
    """Eintrag aus Lib/vehicles.json -> was zu holen ist, "" = kein Bild"""
    return (e or {}).get("m") or (e or {}).get("f") or ""


def ist_foto(k: str) -> bool:
    """Foto von gtabase.com statt eines schon freigestellten Autos"""
    return k.endswith(".jpg")


def adresse(k: str) -> str:
    return (FOTO_URL if ist_foto(k) else FREI_URL if "/" in k else URL).format(k)


def _pfad(k: str) -> str:
    return paths.daten(os.path.join("Cars", "car-" + (k.rsplit("/", 1)[1] if "/" in k else k + ".webp")))


def _lesen(roh: bytes) -> QImage:
    art = "png" if roh[:4] == b"\x89PNG" else "webp" if roh[:4] == b"RIFF" and roh[8:12] == b"WEBP" else "jpg" if roh[:3] == b"\xff\xd8\xff" else ""
    b = QImage.fromData(roh, art) if art else QImage()
    if b.isNull() or b.width() <= BREIT and b.height() <= HOCH:
        return b
    return b.scaled(BREIT, HOCH, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)


def abdruck(b: QImage) -> bytes:
    """8 × 8 Graustufen: gleich, solange es dasselbe Foto ist, auch neu komprimiert"""
    k = b.scaled(8, 8, Qt.AspectRatioMode.IgnoreAspectRatio,
                 Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_Grayscale8)
    return b"".join(bytes(k.constScanLine(y))[:8] for y in range(8))


def _freistellen(b: QImage, k: str) -> QImage:
    """Auto aus dem Foto schneiden. Ohne passende Schablone (auch: Foto wurde ausgetauscht) bleibt das Foto, wie es ist."""
    m = QImage(os.path.join(MASKEN, os.path.basename(k)[:-4] + ".png"))
    if b.isNull() or m.isNull():
        return b
    soll, ist = bytes.fromhex(m.text("photo")), abdruck(b)
    if len(soll) != len(ist) or sum(abs(x - y) for x, y in zip(soll, ist)) > 6 * len(ist):
        protokoll(f"Autos: Foto {k} hat sich geändert, Schablone passt nicht mehr")
        return b
    x, y, w, h = (int(v) for v in m.text("car").split())        # wo das Auto im Foto steht, in Schablonen-Pixeln
    f, g = b.width() / m.width(), b.height() / m.height()
    b = b.convertToFormat(QImage.Format.Format_ARGB32)
    b.setAlphaChannel(m.convertToFormat(QImage.Format.Format_Grayscale8).scaled(
        b.size(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))
    return b.copy(int(x * f), int(y * g), int(w * f), int(h * g)).convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)


def _ohne_rand(b: QImage) -> QImage:
    """Leeren Rand wegschneiden, damit das Auto so groß im Feld steht wie die anderen"""
    b = b.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
    if b.isNull():
        return b
    deckt = np.frombuffer(b.constBits(), np.uint8).reshape(b.height(), b.bytesPerLine())[:, 3:b.width() * 4:4] > 8
    y, x = np.flatnonzero(deckt.any(1)), np.flatnonzero(deckt.any(0))
    return b.copy(int(x[0]), int(y[0]), int(x[-1] - x[0]) + 1, int(y[-1] - y[0]) + 1) if len(x) else QImage()


def _holen(modell: str) -> None:
    bild = QImage()
    try:
        ziel = _pfad(modell)
        if os.path.isfile(ziel):
            with open(ziel, "rb") as f:
                bild = _lesen(f.read())
        if bild.isNull():
            with urllib.request.urlopen(urllib.request.Request(adresse(modell), headers={"User-Agent": "GTA-Hub"}), timeout=10) as r:
                roh = r.read(GROESSTE)
            bild = _lesen(roh)
            if not bild.isNull():
                os.makedirs(os.path.dirname(ziel), exist_ok=True)
                with open(ziel + ".tmp", "wb") as f:
                    f.write(roh)
                files.tauschen(ziel + ".tmp", ziel)
        bild = _freistellen(bild, modell) if ist_foto(modell) else _ohne_rand(bild) if "/" in modell else bild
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
    return bool(_ERLAUBT.fullmatch(modell or "")) and time.monotonic() - _fehl.get(modell, -NOCHMAL) >= NOCHMAL


def holen(modell: str) -> None:
    """Von der Platte oder aus dem Netz, im Hintergrund -> melder.da"""
    with _lock:
        if modell in _laeuft or not geht(modell):
            return
        _laeuft.add(modell)
    threading.Thread(target=_holen, args=(modell,), daemon=True, name="Auto-Bild").start()
