"""Pausenmenü schnell lesen (1.8.5, für den Teleporter): welche Zeile weiß hinterlegt ist, nur an der Helligkeit erkannt. Das dauert
unter einer Millisekunde, die Texterkennung bräuchte 150. Alle Lagen sind Anteile des Bildes, gemessen an 16:9."""
import difflib
import re

import cv2
import numpy as np

from . import ocr

ERSTE, ABSTAND, ZEILEN = .2400, .03744, 16               # Mitte der ersten Zeile, Abstand, so viele sind auf einmal zu sehen
LINKS, MITTE = (.345, .378), (.555, .585)                # Stück jeder Spalte, in dem weder Text noch Symbol steht
WERTE = (.600, .630)                                     # in den Einstellungen: zwischen dem Namen und seinem Wert
REITER, REITER_B = .1628, .1131                          # linke Kante des ersten der sechs Reiter, Breite
KARTE, ONLINE = 0, 1


def rand(b: int, h: int) -> int:
    """Breiter als 16:9 (Ultrawide, gezogenes Fenster) rückt GTA seine Menüs zur Mitte: So viele Pixel bleiben links und rechts frei."""
    return max(0, round((b - h * 16 / 9) / 2))


def saum(b: int, h: int) -> int:
    """Der Abstand der Menüs und des Handys zum Bildrand wächst mit der Breite (1/64), ihre Größe mit der Höhe. So viele Pixel liegen sie
    weiter innen als bei 16:9; im schmalen Bild (4:3) weiter außen, also negativ."""
    return rand(b, h) + round(min(b, h * 16 / 9) / 64 - h / 36)


def kern(bild):
    """Nur der 16:9-Teil des Bildes, in dem GTAs Menüs liegen"""
    r = rand(bild.shape[1], bild.shape[0])
    return bild[:, r:bild.shape[1] - r] if r else bild


def breit(bild):
    """Dasselbe fürs Pausenmenü. Das steht immer in der Mitte und wächst mit der Höhe; ein schmales Bild (1024×768) bekommt dafür
    schwarze Ränder, damit auch dort alle Anteile stimmen."""
    h, b = bild.shape[:2]
    fehlt = round((h * 16 / 9 - b) / 2)
    return cv2.copyMakeBorder(bild, 0, 0, fehlt, fehlt, cv2.BORDER_CONSTANT) if fehlt > 2 else kern(bild)


def _weiss(q) -> bool:
    """GTAs Markierung: überall genau dasselbe Weiß (240). Nur „hell“ reicht nicht: Ein weißer Himmel scheint durchs Menü (01.01.)."""
    q = q[:, :, :3].reshape(-1, 3).astype(float)
    m = q.mean(axis=0)
    return bool(len(q)) and abs(m.mean() - 240) < 7 and m.max() - m.min() < 3 and q.std(axis=0).max() < 2


def _hell(b, x, y: float) -> bool:
    h, w = b.shape[:2]
    return _weiss(b[int((y - .008) * h):int((y + .008) * h), int(x[0] * w):int(x[1] * w)])


def zeile(b, spalte) -> int:
    """Nummer der markierten Zeile (0 = oberste), -1 = keine"""
    return next((i for i in range(ZEILEN) if _hell(b, spalte, ERSTE + i * ABSTAND)), -1)


def reiter(b) -> int:
    """Nummer des markierten Reiters oben (KARTE, ONLINE, …), -1 = kein Pausenmenü"""
    h, w = b.shape[:2]
    y0, y1 = int(.179 * h), int(.195 * h)
    hell = []
    for i in range(6):
        x = REITER + i * REITER_B
        hell.append(_weiss(b[y0:y1, int((x + .003) * w):int((x + .010) * w)]))             # schmal: „EINSTELLUNGEN“ reicht fast bis zum Rand
    return hell.index(True) if sum(hell) == 1 else -1


def im_spiel(b) -> bool:
    """Ist der Lebensbalken unter der Minimap zu sehen? Den gibt es nur, wenn man wirklich spielt, nicht beim Laden oder in Menüs.
    Er ist klar grün (fast leer: rot) und ganz gleichmäßig. Heller Boden während der Kamerafahrt ist gelblich und fleckig."""
    h, w = b.shape[:2]
    for y in range(int(.972 * h), int(.981 * h) + 1):
        q = b[y, int(.016 * w):int(.032 * w), :3].astype(float)
        blau, gruen, rot = q.mean(axis=0)
        farbig = gruen - max(blau, rot) > 40 or rot - max(blau, gruen) > 60
        if farbig and max(gruen, rot) > 105 and q.std(axis=0).max() < 5:
            return True
    return False


TEXT = {"links": (.166, .34), "mitte": (.391, .59), "wert": (.630, .8385)}      # Textbereich der Spalten, „wert“: Einstellungen, rechts


def text(b, spalte: str, nr: int, versuch: int = 0) -> str:
    """Text einer Zeile, egal ob markiert. Kurzes übergeht Windows manchmal: versuch 1 schneidet das Leere rechts ab, 2 verkleinert dazu."""
    h, w = b.shape[:2]
    y, (x0, x1) = ERSTE + nr * ABSTAND, TEXT[spalte]
    q = b[max(0, int((y - .0175) * h)):int((y + .0175) * h), int(x0 * w):int(x1 * w), :3]
    if versuch:
        grau = q.astype(np.int16).mean(axis=2)
        tinte = np.flatnonzero((np.abs(grau - np.median(grau)) > 60).any(axis=0))
        q = q[:, :tinte[-1] + 12] if len(tinte) else q
        q = cv2.resize(q, None, fx=.75, fy=.75, interpolation=cv2.INTER_AREA) if versuch > 1 else q
    return _lesen(q)


def wert(b, nr: int) -> str:
    """Wert der markierten Zeile in den Einstellungen, ohne die Pfeile. Zwei Ziffern („60“) übergeht Windows allein; dreimal nebeneinander
    liest es sie."""
    h, w = b.shape[:2]
    y, (x0, x1) = ERSTE + nr * ABSTAND, TEXT["wert"]
    q = b[max(0, int((y - .0160) * h)):int((y + .0160) * h), int(x0 * w):int(x1 * w), :3].min(axis=2)
    spalten = np.flatnonzero((q < 150).any(axis=0))
    if not len(spalten):
        return ""
    stuecke = np.split(spalten, np.flatnonzero(np.diff(spalten) > .004 * h) + 1)
    if len(stuecke) > 1:                                 # ganz außen stehen die Pfeile; Kursives kann am rechten kleben
        pfeil, letztes = len(stuecke[0]), stuecke[-1]
        stuecke = stuecke[1:-1] + ([letztes[:-pfeil - 1]] if len(letztes) > 1.4 * pfeil else [])
    if not stuecke:
        return ""
    q = q[:, max(0, stuecke[0][0] - 2):stuecke[-1][-1] + 3]
    f = 1440 / h
    q = _gerade(cv2.copyMakeBorder(cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC), 0, 0, 8, 8, cv2.BORDER_CONSTANT, value=240))
    weiss = np.full((q.shape[0], int(q.shape[0] * .3)), 240, np.uint8)
    rahmen = lambda x: cv2.copyMakeBorder(x, 20, 20, 30, 30, cv2.BORDER_CONSTANT, value=240)     # noqa: E731
    t = (ocr.text(rahmen(q)) or "").replace(" | ", " ").strip() if q.shape[1] > 2.2 * q.shape[0] else ""
    if not t:
        t = (ocr.text(rahmen(np.hstack([q, weiss, q, weiss, q]))) or "").strip().split(" ")[0]
    return t.strip(" <>«»‹›|")


_GEBIET = re.compile(r"^\W*(gebiet|area|zone|zona|regi|obszar|[áa]rea)\b\W*", re.I)


def feld(b) -> tuple:
    """(Gebiet, Beschreibung) rechts neben der Jobliste. Die Zeile „Gebiet“ wird gesucht: Bei gespeicherten Jobs steht sie tiefer."""
    h, w = b.shape[:2]
    q = b[int(.48 * h):int(.86 * h), int(.617 * w):int(.838 * w), :3]
    f = 1440 / h
    q = cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC) if abs(f - 1) > .05 else q.copy()
    zeilen = [(z[2] + z[4] / 2, z[1], z[0].strip()) for z in ocr.zeilen(q) or []]
    kopf = next((y for y, _x, t in zeilen if _GEBIET.match(t)), None)
    if kopf is None:
        return "", ""
    nah = .016 * 1440
    gebiet = next((t for y, x, t in sorted(((y, x, _GEBIET.sub("", t)) for y, x, t in zeilen), key=lambda z: -z[1]) if t and abs(y - kopf) < nah), "")
    return gebiet, " ".join(t for y, _x, t in sorted(zeilen) if y > kopf + nah)


def _gerade(q):
    """Was noch nicht übernommen ist, schreibt GTA fett und kursiv, und das liest Windows nicht. Kursiv ist es, wenn aufgerichtet mehr senkrechte
    Kanten übereinander liegen (normal unter 0,8-mal so viele, kursiv über 1)."""
    kanten = lambda x: float((np.diff(x.astype(np.float32).reshape(x.shape[0], x.shape[1], -1).mean(axis=(0, 2))) ** 2).sum())     # noqa: E731
    z = cv2.warpAffine(q, np.float32([[1, .24, -.12 * q.shape[0]], [0, 1, 0]]), (q.shape[1], q.shape[0]), flags=cv2.INTER_CUBIC,
                       borderMode=cv2.BORDER_REPLICATE)
    return z if kanten(z) > .92 * kanten(q) else q


def _lesen(q) -> str:
    """Für die Texterkennung auf etwa dieselbe Schriftgröße bringen und einen Rand lassen"""
    f = 1440 * 1.3 / 1080 * .035 * 1080 / max(1, q.shape[0]) if q.shape[0] < 60 else 1.0
    q = cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC) if f != 1 else q.copy()
    q = _gerade(q)
    rand = [int(v) for v in np.median(q[:, :6].reshape(-1, 3), axis=0)]
    q = cv2.copyMakeBorder(q, 14, 14, 16, 16, cv2.BORDER_CONSTANT, value=rand)
    return re.sub(r"\s+", " ", (ocr.text(q) or "").replace("|", " ")).strip()


def gleich(a: str, b: str) -> float:
    """Wie ähnlich zwei gelesene Texte sind, 0–1 (die Texterkennung verwechselt o/0, l/1/I)"""
    n = lambda t: re.sub(r"[\W_]", "", t.lower()).translate(str.maketrans("01i", "oll"))   # noqa: E731
    return difflib.SequenceMatcher(None, n(a), n(b)).ratio() if a and b else 0.0
