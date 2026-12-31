"""Lobby vor einem GTA-Job am Aussehen erkennen, ohne Text (31.12.): „UNREADY“ / „NICHT BESTÄTIGT“ steht in GTAs schmaler
Schrift, die liest die Windows-Texterkennung fast nie.

Überall gleich, egal welcher Job und welche Sprache: eine farbige Kopfzeile über zwei Spalten, links darunter das Menü. Die
Zeile zum Weitermachen („Bestätigen“, „Bereit zum Spielen“) ist in der Farbe der Kopfzeile getönt und leuchtet kräftig, wenn
sie gewählt ist. Was dort steht (feld), sagt, ob man noch dran ist: Danach heißt sie „Nicht bereit“. Das Schild neben der
Figur taugt dafür nicht – in Team-Jobs gehört es dem Team und bleibt rot, bis alle bereit sind (31.12.)."""
from collections import namedtuple

import cv2
import numpy as np

HOCH = 720                       # auf diese Bildhöhe verkleinert, das reicht für Flächen
GETOENT = 0.14                   # so viel von der Farbe der Kopfzeile hat die Zeile zum Weitermachen mindestens
GEWAEHLT = 0.6                   # … und so viel, wenn sie gewählt ist (gemessen 0,92, sonst 0,2–0,3)

Lobby = namedtuple("Lobby", "rot an feld tiefer")
# rotes Schild da? · Zeile zum Weitermachen gewählt? · wo sie steht (x0, y0, x1, y1) · so viele Zeilen unter der weißen
# Auswahl (0 = gewählt oder keine Auswahl zu sehen)


def _laeufe(maske):
    """[(von, bis)] der zusammenhängenden True-Stücke."""
    k = np.flatnonzero(np.diff(np.concatenate(([0], np.asarray(maske, np.int8), [0]))))
    return list(zip(k[::2], k[1::2]))


def _schild(b) -> bool:
    h = b.shape[0]
    i = b.astype(np.int16)
    m = ((i[:, :, 2] > 180) & (i[:, :, 1] < 90) & (i[:, :, 0] < 90)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    for k in cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        _x, _y, br, ho = cv2.boundingRect(k)
        if .032 * h <= ho <= .065 * h and 1.8 <= br / ho <= 9 and cv2.contourArea(k) >= .85 * (br - 1) * (ho - 1):
            return True
    return False


def _kopf(b):
    """Farbige Kopfzeile -> (Farbe, links, rechts der linken Spalte, unten) oder None."""
    h, w = b.shape[:2]
    oben = int(h * .08)
    feld = b[oben:int(h * .36)].astype(np.int16)
    farbe = np.median(feld[:, int(w * .15):int(w * .6)], axis=1)
    gleich = np.abs(feld - farbe[:, None, :]).max(axis=2) <= 16
    # Farbe im Verhältnis zur Helligkeit: Auf dunkel oder blass eingestellten Bildschirmen bleibt sonst nichts übrig
    zeilen = (farbe.max(axis=1) - farbe.min(axis=1) > np.maximum(12, .2 * farbe.max(axis=1))) & (gleich.mean(axis=1) > .4)
    for y0, y1 in _laeufe(zeilen):
        if not .02 * h <= y1 - y0 <= .07 * h:
            continue
        spalten = _laeufe(gleich[y0 + 2:y1 - 2].mean(axis=0) > .5)
        if not spalten:
            continue
        x0 = spalten[0][0]
        # die Überschrift reißt kleine Lücken, der Trennstrich geht dagegen ganz durch
        strich = _laeufe(gleich[y0 + 2:y1 - 2].mean(axis=0) < .05)
        x1 = next((v for v, _b in strich if v > x0 + .12 * w), 0)
        if x1 and x1 - x0 < .55 * w:
            return np.median(farbe[y0:y1], axis=0), x0, x1, oben + y1, y1 - y0
    return None


def lesen(bgr):
    """-> Lobby oder None, wenn gerade kein Job-Menü zu sehen ist."""
    if bgr is None or not bgr.size:
        return None
    f = HOCH / bgr.shape[0]
    b = cv2.resize(bgr[:, :, :3], None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    k = _kopf(b)
    if not k:
        return None
    farbe, x0, x1, unten, hoch = k
    br = x1 - x0
    ton = farbe - farbe.mean()
    feld = b[unten:min(HOCH, unten + 14 * hoch), x0 + int(br * .45):x1 - int(br * .04)].astype(np.int16)
    zeile = np.median(feld, axis=1)
    anteil = (zeile - zeile.mean(axis=1, keepdims=True)) @ ton / (ton @ ton)
    a = next((a for a, e in _laeufe(anteil >= GETOENT) if e - a >= .6 * hoch), None)
    if a is None:
        return None
    mitte = slice(a + int(hoch * .3), a + int(hoch * .7))
    an = float(np.median(anteil[mitte])) >= GEWAEHLT and float(zeile[mitte].mean()) > 1.2 * farbe.mean() + 4
    rand = np.median(b[unten:unten + a, x0 + 2:x0 + max(5, int(br * .025))], axis=1)      # links vom Text
    oben = [v for v, e in _laeufe(rand.min(axis=1) > 205) if e - v >= .6 * hoch] if not an and a else []
    tiefer = max(1, round((a - oben[-1]) / (1.05 * hoch))) if oben else 0
    return Lobby(_schild(b), an, tuple(int(v / f) for v in (x0, unten + a, x1, unten + a + hoch)), tiefer)


# --- Abstimmung über den nächsten Job (31.12.) ---------------------------------------------------------------------
KACHEL_B, KACHEL_H = 0.3995, 0.2246          # Abstand der Kacheln, Anteil der Bildhöhe (überall gleich)
Wahl = namedtuple("Wahl", "stimmen selbst")
# stimmen = {(Spalten, Zeilen) vom weißen Rahmen aus: Bild der Zahl} · selbst = schon gestimmt


def _rahmen(b):
    """Weißer Rahmen um die gewählte Kachel -> (links, oben) oder None. Gesucht werden seine vier geraden Linien: Helle Stellen
    in den Bildern daneben berühren ihn oft, darum ist sein Umriss allein nicht zu gebrauchen."""
    h = b.shape[0]
    breit = KACHEL_B * h
    weiss = (b.min(axis=2) > 225).astype(np.uint8)
    quer = cv2.morphologyEx(weiss, cv2.MORPH_OPEN, np.ones((1, int(breit * .92)), np.uint8))
    balken = [(v, e) for v, e in _laeufe(quer.any(axis=1)) if e - v <= .03 * h]
    for n, (oben, o_ende) in enumerate(balken):
        for u_anfang, unten in balken[n + 1:]:
            hoch = unten - oben
            if abs(hoch - .220 * h) > .014 * h and abs(hoch - .073 * h) > .014 * h:
                continue
            voll = _laeufe(weiss[o_ende:u_anfang].mean(axis=0) > .9)
            for links, _e in voll:
                if any(abs(e - links - breit) <= .014 * h for _v, e in voll):
                    return links, oben
    return None


def _haken(b, mx: int, my: int) -> bool:
    """Weißes Häkchen links oben im grünen Kreis? Dort ist sonst alles grün, egal was für ein Bild darunter liegt."""
    y, x = np.mgrid[-14:1, -14:1]
    feld = b[my - 14:my + 1, mx - 14:mx + 1].min(axis=2)
    return feld.shape == y.shape and float((feld[x * x + y * y <= 169] > 190).mean()) > .08


def abstimmung(bgr):
    """-> Wahl, solange „Stimme über den nächsten Job ab“ offen ist und schon jemand gestimmt hat, sonst None."""
    if bgr is None or not bgr.size:
        return None
    f = HOCH / bgr.shape[0]
    b = cv2.resize(bgr[:, :, :3], None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    r = _rahmen(b)
    if not r:
        return None
    i = b.astype(np.int16)
    gruen = ((i[:, :, 1] > 150) & (i[:, :, 1] - i[:, :, 2] > 50) & (i[:, :, 1] - i[:, :, 0] > 50)).astype(np.uint8)
    gruen = cv2.morphologyEx(gruen, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    stimmen, selbst = {}, False
    for k in cv2.findContours(gruen, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, br, ho = cv2.boundingRect(k)
        if not (.026 * HOCH < br < .05 * HOCH and .026 * HOCH < ho < .05 * HOCH and .6 < cv2.contourArea(k) / (br * ho) < .92):
            continue
        mx, my = x + br - .0195 * HOCH, y + ho - .0195 * HOCH        # Häkchen verdeckt links oben etwas
        sp, ze = (mx - r[0]) / HOCH / KACHEL_B, (my - r[1]) / HOCH / KACHEL_H
        s, z = int(np.floor(sp)), int(np.floor(ze))
        if abs(sp - s - .078) > .04 or abs(ze - z - .131) > .06 or abs(s) > 2 or abs(z) > 2:
            continue                                                 # etwas Grünes im Bild, nicht oben links in einer Kachel
        selbst |= _haken(b, int(mx), int(my))
        stimmen[s, z] = b[int(my - .0195 * HOCH):int(my + .0195 * HOCH), int(mx - .0195 * HOCH):int(mx + .0195 * HOCH)]
    return Wahl(stimmen, selbst) if stimmen else None
