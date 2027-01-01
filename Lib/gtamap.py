"""Die große Karte im Pausenmenü lesen (1.9.0, für den Teleporter): welche Zeile der Legende markiert ist, „‹ 5/9 ›“ und das Feld
links mit Gebiet und Beschreibung. Alle Lagen sind Anteile des Bildes, gemessen an 16:9."""
import difflib
import re

import cv2
import numpy as np

from . import ocr

NUMMER = re.compile(r"(\d+)\s*/\s*(\d+)")
# Im Feld links stehen Überschriften und Werte durcheinander, je nachdem, wie die Texterkennung die Spalten liest
_KOPF = re.compile(r"^\W*(wertung|erstellt von|offen ab rang|spieler|teams|typ|gebiet|rating|created by|opens at rank|players|type|area)\W*$", re.I)
JOB_STARTEN = re.compile(r"job\s*starten|start\s*job|launch\s*job", re.I)
ANSICHT = re.compile(r"ansicht\s*wechseln|(change|switch|toggle)\s*view", re.I)
STADT = re.compile(r"wegpunkt|zoom|waypoint", re.I)          # nur auf der Stadtkarte, nicht im Grundriss eines Gebäudes


def _text(b) -> str:
    return (ocr.text(cv2.resize(b, None, fx=1.6, fy=1.6, interpolation=cv2.INTER_CUBIC).copy()) or "").replace("\n", " ") if b.size else ""


def stadt(hinweise: str) -> bool:
    return bool(STADT.search(hinweise) or JOB_STARTEN.search(hinweise))


def leiste(b) -> str:
    """Tasten-Hinweise unten"""
    h, w = b.shape[:2]
    return _text(b[int(h * .935):, int(w * .22):, :3])


def markiert(b) -> str:
    """Text der weiß hinterlegten Zeile rechts, "" = keine"""
    h, w = b.shape[:2]
    hell = b[:int(h * .85), int(w * .955):int(w * .965), :3].min(axis=2).mean(axis=1) > 200
    ys = np.flatnonzero(hell)
    return _text(b[max(0, ys[0] - 4):ys[-1] + 4, int(w * .76):int(w * .97), :3]) if len(ys) else ""


def platz(zeile: str):
    """(5, 9) aus „… Capture ‹ 5/9 ›“ oder None"""
    m = NUMMER.search(zeile)
    return (int(m[1]), int(m[2])) if m and 0 < int(m[1]) <= int(m[2]) else None


def ersteller(zeile: str) -> str:
    """Wessen Captures die Zeile sammelt: „Max Capture ‹ 1/9 ›“ -> „Max“. "" = keine solche Zeile (die von Rockstar heißt nur „Capture“)."""
    m = re.match(r"^\W*(\w.*?)\s+capture\b", zeile, re.I)
    return m[1].strip("_ ") if m else ""


def feld(b) -> tuple:
    """(Gebiet, Beschreibung) aus dem Feld links; ("", "") = noch nicht da"""
    h, w = b.shape[:2]
    q = cv2.resize(b[int(h * .255):int(h * .6), int(w * .012):int(w * .245), :3], None, fx=1.3, fy=1.3, interpolation=cv2.INTER_CUBIC)
    zeilen = sorted(((z[2] + z[4] / 2, z[1], z[0].strip()) for z in ocr.zeilen(q.copy()) or []), key=lambda z: z[0])
    kopf = next((y for y, _x, t in zeilen if re.match(r"^\W*(gebiet|area)\b", t, re.I)), None)
    if kopf is None:
        return "", ""
    nah = q.shape[0] * .04
    gebiet = next((re.sub(r"^\W*(gebiet|area)\W*", "", t, flags=re.I) for y, x, t in sorted(zeilen, key=lambda z: -z[1])
                   if abs(y - kopf) < nah and not _KOPF.match(t)), "")
    return gebiet, " ".join(t for y, _x, t in zeilen if y > kopf + nah)


def gleich(a: str, b: str) -> float:
    """Wie ähnlich zwei gelesene Texte sind, 0–1 (die Texterkennung verwechselt o/0, l/1/I)"""
    n = lambda t: re.sub(r"[\W_]", "", t.lower()).translate(str.maketrans("01i", "oll"))   # noqa: E731
    return difflib.SequenceMatcher(None, n(a), n(b)).ratio() if a and b else 0.0
