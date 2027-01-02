"""Jemanden in den Kontakten des GTA-Handys anrufen, ohne zu wissen, an welcher Stelle er steht (2.0).

Das Handy steht unten rechts und ist in jedem Seitenverhältnis gleich groß. Gemessen am 02.01.: Bis es oben ist, vergehen 520 ms, die
Kontakte sind 60 ms nach Enter da. Fünf Kontakte sind auf einmal zu sehen; welcher markiert ist, verrät die Farbe am rechten Rand der
Zeile (die Farbe hängt am Handy-Design, hellgrau sind immer nur die anderen)."""
import re

import cv2
import numpy as np

from Lib import clock, gtamenu, gtastate, ocr, vision, winapi
from Lib.log import protokoll

MITTE, HALB = .0969, .109                                # Mitte der Liste vom rechten Rand aus (Anteil der Breite), halbe Breite (Anteil der Höhe)
OBEN, ZEILE, ZEILEN = .708, .0448, 5
TITEL = .672, .706
KONTAKTE = re.compile(r"kontakt|contact|contatt|contato|kontakty", re.I)
MECHANIKER = re.compile(r"e[ck]hani|m[ée]cani|meccani", re.I)
HOCH_MAX = 3000                                          # ms, bis das Handy oben ist
SCHRITT = 260                                            # ms: GTA geht hier höchstens alle 200 ms weiter
SUCHEN_MAX = 60                                          # so viele Kontakte weit sucht er


def _ausschnitt(g, oben: float, unten: float):
    x, y, b, h = winapi.innen_rechteck(g)
    r = gtamenu.rand(b, h)
    m = x + b - r - int(MITTE * (b - 2 * r))
    return vision.bildschirm(m - int(HALB * h), y + int(oben * h), int(2 * HALB * h), int((unten - oben) * h)).bgra[:, :, :3], h


def _titel(g) -> str:
    q, h = _ausschnitt(g, *TITEL)
    f = 2160 / h
    q = 255 - cv2.resize(q.min(axis=2), None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    return ocr.text(cv2.copyMakeBorder(q, 20, 20, 20, 20, cv2.BORDER_REPLICATE)) or ""


def _liste(g) -> tuple:
    """(markierte Zeile oder None, [(Zeile, Text)])"""
    q, h = _ausschnitt(g, OBEN, OBEN + ZEILEN * ZEILE)
    zh = ZEILE * h
    rand = [q[int((k + .3) * zh):int((k + .7) * zh), -int(.012 * h):-int(.006 * h)].reshape(-1, 3).astype(int) for k in range(ZEILEN)]
    bunt = [k for k, r in enumerate(rand) if r.size and (np.median(r.max(axis=1) - r.min(axis=1)) > 25 or np.median(r.min(axis=1)) < 170)]
    f = 2160 / h
    gross = cv2.resize(np.ascontiguousarray(q[:, int(.032 * h):]), None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    zeilen = [(int((y + hh / 2) / f / zh), t.strip()) for t, _x, y, _b, hh in ocr.zeilen(gross) or []]
    return bunt[0] if len(bunt) == 1 else None, zeilen


def _oben(gang) -> bool:
    """Warten, bis das Handy da ist und stillsteht"""
    ende, vorher = clock.jetzt() + HOCH_MAX, None
    while clock.jetzt() < ende:
        gang.pruefen()
        q = _ausschnitt(gang.g, TITEL[0], OBEN + ZEILEN * ZEILE)[0].astype(np.int16)
        if vorher is not None and np.abs(q - vorher).mean() < 1.5 and gtastate.handy_schnell(gang.g):
            return True
        vorher = q
        clock.schlafen(20)
    return False


def anrufen(gang, wen=MECHANIKER) -> bool:
    """Handy auf, Kontakte, hin zum Kontakt, Enter. False = nicht gefunden (das Handy bleibt dann offen)"""
    gang.taste("Up", 30, 0)
    if not _oben(gang):
        protokoll("Handy: ging nicht auf")
        return False
    for _ in range(3):                                   # vom mittleren Symbol aus liegen die Kontakte rechts oben
        gang.taste("Right", 30, 30)
        gang.taste("Up", 30, 40)
        if KONTAKTE.search(_titel(gang.g)):
            break
    else:
        protokoll(f"Handy: Kontakte nicht gefunden („{_titel(gang.g)}“)")
        return False
    gang.taste("Enter", 30, 60)
    gesehen = []
    for _ in range(SUCHEN_MAX):
        gang.pruefen()
        markiert, zeilen = _liste(gang.g)
        da = next((k for k, t in zeilen if wen.search(t)), None)
        if da is not None and markiert == da:
            gang.taste("Enter", 30, 0)
            return True
        if not zeilen or markiert is None:               # Liste baut sich gerade auf
            clock.schlafen(30)
            continue
        gesehen = zeilen
        gang.taste("Down" if da is not None and da > markiert else "Up", 30, 0)      # von oben springt „hoch“ ans Ende, dort steht er meist
        ende = clock.jetzt() + SCHRITT
        while clock.jetzt() < ende and _liste(gang.g) == (markiert, zeilen):
            gang.pruefen()
    protokoll(f"Handy: Kontakt nicht gefunden, zuletzt zu sehen: {[t for _k, t in gesehen]}")
    return False
