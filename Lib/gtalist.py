"""GTAs Listenmenüs links oben (Interaktionsmenü, Mechaniker, Garagen) schnell lesen. 2.0

Der weiße Balken verrät in rund 5 ms, ob ein Menü offen ist und welche Zeile dran ist. Die Texterkennung liest nur diese eine Zeile
(rund 5 ms) statt des ganzen Menüs. Gemessen am 02.01. in GTA Enhanced, 120 Bilder/s, 1440p: Menü zu sehen 55 ms nach M, Untermenü
55 ms nach Enter, zurück 45 ms. Tasten nimmt GTA an, sobald sie ein ganzes Bild lang unten und ein ganzes Bild lang oben waren.

Alle Maße sind Anteile der Bildhöhe: Das Menü hängt links oben und ist in jedem Seitenverhältnis gleich groß."""
import re

import cv2
import numpy as np

from . import gtamenu, ocr, vision, winapi

LINKS, RECHTS = .0285, .427                              # Kanten des Menüs
ZEILE = .0347                                            # Höhe einer Zeile
UNTEN = .72                                              # weiter unten steht kein Menü mehr
KOPF = .0139                                             # die schwarze Kopfzeile liegt mit ihrer Mitte so weit über der ersten Zeile


def bild(g=0):
    """Nur die Ecke mit dem Menü, direkt vom Bildschirm (5 ms). GTA muss vorne sein. None = kein Fenster"""
    r = winapi.innen_rechteck(g or winapi.gta_fenster())
    if not r:
        return None
    s, b, h = gtamenu.saum(r[2], r[3]), int(r[3] * RECHTS), int(r[3] * UNTEN)
    q = vision.bildschirm(r[0] + max(0, s), r[1], b + min(0, s), h).bgra[:, :, :3]
    return (cv2.copyMakeBorder(q, 0, 0, -s, 0, cv2.BORDER_REPLICATE) if s < 0 else q), r[3]


def balken(b, hoch: int):
    """Mitte der markierten Zeile in Pixeln, None = kein Menü offen. Der Balken ist fast weiß, auf ganzer Breite und genau eine
    Zeile hoch. Ob hell, sagen die beiden Ränder: Dort steht nie Text, egal wie lang der Name ist."""
    q = b[:, int((LINKS + .004) * hoch):int((RECHTS - .004) * hoch)]
    rand = max(2, int(.005 * hoch))
    l, r = int((LINKS + .001) * hoch), int((RECHTS - .001) * hoch)
    if b.shape[1] < r - 1:
        return None
    hell = q.min(axis=2)
    voll = (b[:, l:l + rand].min(axis=(1, 2)) > 150) & (b[:, r - rand:r].min(axis=(1, 2)) > 150) & ((hell > 150).mean(axis=1) > .35)
    lauf = np.flatnonzero(np.diff(np.concatenate(([0], voll.astype(np.int8), [0]))))
    for a, e in zip(lauf[::2], lauf[1::2]):
        if not .8 * ZEILE * hoch <= e - a <= 1.25 * ZEILE * hoch:
            continue
        oben = q[max(0, a - int(.02 * hoch)):max(0, a - 2)]           # darüber: Kopfzeile oder die Zeile davor, beides dunkel
        if oben.size and np.median(oben.max(axis=2)) < 130:
            return (a + e) / 2
    return None


def offen(g=0) -> bool:
    x = bild(g)
    return x is not None and balken(*x) is not None


def zeile(b, hoch: int, y=None) -> str:
    """Text der markierten Zeile (oder der bei y), links der Name, dahinter mit „|“ der Wert rechts"""
    y = balken(b, hoch) if y is None else y
    if y is None:
        return ""
    q = b[max(0, int(y - .46 * ZEILE * hoch)):int(y + .46 * ZEILE * hoch), int(LINKS * hoch):int(RECHTS * hoch)]
    f = 1440 / hoch
    if abs(f - 1) > .05:
        q = cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)
    q = cv2.normalize(cv2.cvtColor(np.ascontiguousarray(q), cv2.COLOR_BGR2GRAY), None, 0, 255, cv2.NORM_MINMAX)     # gesperrte Zeilen sind blass
    q = cv2.copyMakeBorder(q, 16, 16, 16, 16, cv2.BORDER_CONSTANT, value=int(np.median(q)))
    gelesen = ocr.zeilen(q) or ocr.zeilen(cv2.resize(q, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)) or []      # „GPS“: zu kurz, um klein lesbar zu sein
    teile = sorted((x, t.strip()) for t, x, _y, _b, _h in gelesen)
    return " | ".join(t for _x, t in teile if t)


def _stuecke(b, hoch: int):
    """Die markierte Zeile in Buchstaben zerlegt -> (Bild mit herausgerechnetem Balken, 1 = Balken, darunter Schrift; [Spalten je
    Buchstabe]; wie viele davon zum Namen gehören). Zwischen Name und Wert ist die größte Lücke; ohne Wert gehören alle zum Namen."""
    y = balken(b, hoch)
    if y is None:
        return None
    q = b[int(y - .40 * ZEILE * hoch):int(y + .40 * ZEILE * hoch), int((LINKS + .004) * hoch):int((RECHTS - .004) * hoch)].min(axis=2)
    rand = max(2, int(.05 * ZEILE * hoch))               # ganz oben und unten im Balken steht nie Schrift
    n = q.astype(np.float32) / np.maximum(1, np.median(np.vstack([q[:rand], q[-rand:]]), axis=0))      # der Balken wird nach rechts grauer
    tinte = np.flatnonzero(((n < .955).sum(axis=0) >= 2))
    if len(tinte) < 3:
        return None
    stuecke = np.split(tinte, np.flatnonzero(np.diff(tinte) > max(1, .0015 * hoch)) + 1)
    luecken = [stuecke[k + 1][0] - stuecke[k][-1] for k in range(len(stuecke) - 1)]
    return n, stuecke, int(np.argmax(luecken)) + 1 if luecken and max(luecken) >= .013 * hoch else len(stuecke)


def _lesen(n, teil, hoch: int) -> str:
    """Ein Stück der Zeile groß und mit vollem Kontrast lesen"""
    g = n[:, max(0, teil[0][0] - 2):teil[-1][-1] + 3]
    unten = float(np.percentile(g, .5))
    g = ((np.clip(g, unten, 1) - unten) / max(.05, 1 - unten) * 255).astype(np.uint8)
    f = 1.5 * 1440 / hoch
    g = cv2.copyMakeBorder(cv2.resize(g, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC), 24, 24, 30, 30, cv2.BORDER_CONSTANT, value=255)
    return (ocr.text(g) or "").replace(" | ", " ").strip(" <>«»‹›•")


def name(b, hoch: int) -> str:
    """Nur der Name der markierten Zeile, ohne den Wert rechts"""
    s = _stuecke(b, hoch)
    return _lesen(s[0], s[1][:s[2]], hoch) if s else ""


def wert(b, hoch: int) -> tuple:
    """(Wert rechts in der markierten Zeile, blass): „< Scuba >“ -> ("Scuba", False). Was es gerade nicht gibt, schreibt GTA blass."""
    s = _stuecke(b, hoch)
    if s is None or s[2] >= len(s[1]):
        return "", False
    n, teil = s[0], s[1][s[2]:]
    ton = [float(n[:, x[0]:x[-1] + 1].min()) for x in teil]
    if len(teil) >= 3 and ton[0] < .45 and ton[-1] < .45 and len(teil[0]) < .012 * hoch and len(teil[-1]) < .012 * hoch:
        teil, ton = teil[1:-1], ton[1:-1]                # die Pfeile sind immer schwarz und stehen ganz außen
    return _lesen(n, teil, hoch), min(ton) > .45


def gesperrt(b, hoch: int) -> bool:
    """Ist die markierte Zeile ausgegraut? Dort steht blasse Schrift (150) auf dem weißen Balken statt schwarzer (unter 60)."""
    y = balken(b, hoch)
    if y is None:
        return False
    q = b[int(y - .3 * ZEILE * hoch):int(y + .3 * ZEILE * hoch), int((LINKS + .006) * hoch):int(.3 * hoch)].min(axis=2)
    return int((q < 100).sum()) < 4 and int((q < 185).sum()) > 30


def hinweis(b, hoch: int) -> str:
    """Der Satz unter dem Menü: warum etwas gerade nicht geht. Seine Zeilen stehen enger als die Menüpunkte."""
    q = np.ascontiguousarray(b[:, int(LINKS * hoch):int(RECHTS * hoch)].min(axis=2))
    f = max(1.0, 1440 / hoch)
    ab = 170
    if f > 1.05:                                         # kleines Bild: dünne Schrift ist nicht mehr ganz weiß
        q, ab = cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC), 140
    q = 255 - cv2.convertScaleAbs(cv2.subtract(q, ab), alpha=255 / (235 - ab))   # nur die weiße Schrift, das Spiel dahinter fällt weg
    zeilen = sorted(((y + h / 2) / f, t.strip()) for t, _x, y, _b, h in ocr.zeilen(q) or [])
    satz = zeilen[-1:]
    for z in reversed(zeilen[:-1]):
        if satz[0][0] - z[0] > .030 * hoch:
            break
        satz.insert(0, z)
    y = balken(b, hoch)
    if satz and y is not None:                           # der Satz steht neben dem Raster der Menüzeilen; sonst ist es nur die letzte Zeile
        ab = (satz[0][0] - y) / (ZEILE * hoch)
        if abs(ab - round(ab)) < .09:
            return ""
    return " ".join(t for _y, t in satz)


def flach(t: str) -> str:
    """Zum Vergleichen: nur Buchstaben und Ziffern, und was die Texterkennung verwechselt, wird gleich"""
    return re.sub(r"[\W_]", "", t.split(" | ")[0].lower()).translate(str.maketrans("01i|", "olll"))


def passt(gelesen: str, namen) -> bool:
    """Steht einer der Namen da? Kleine Lesefehler sind erlaubt, und „*“ steht für einen Namen, den man in GTA selbst vergibt."""
    t = gelesen.split(" | ")[0]
    for n in namen:
        if "*" in n:
            vorne, hinten = (flach(x) for x in n.split("*"))
            if flach(t) and flach(t).startswith(vorne) and flach(t).endswith(hinten):
                return True
        elif gtamenu.gleich(t, n) >= .8 or len(t) > 4 and flach(n).startswith(flach(t)[:-1]) and len(flach(t)) >= .7 * len(flach(n)):
            return True
    return False


def kopf(b, hoch: int) -> np.ndarray:
    """Kleiner Abdruck von Kopfzeile und Zeilen: ändert sich, sobald ein anderes Menü zu sehen ist"""
    q = b[:int(.45 * hoch), int(LINKS * hoch):int(RECHTS * hoch)].max(axis=2)
    return cv2.resize((q > 170).astype(np.float32), (64, 128), interpolation=cv2.INTER_AREA)


def anders(a, b) -> bool:
    return float(np.abs(a - b).mean()) > .008
