"""Schreibt man gerade in GTA selbst (1.8.9, Wunsch 01.01.: „tippen können, ohne dass das T-Menü aufgeht“)? Dann gehören Buchstaben, Ziffern und
Pfeiltasten GTA, nur die F-Tasten bleiben beim Hub. Zwei Stellen verraten es:
- Rockstar-Overlay: Über der Schrift der Leiste unten (Freunde, Erfolge, Store …) liegt ein langer, gleichmäßig grauer Streifen.
- GTAs Eingabefeld (SMS, Name von Fahrzeug oder Firma; 1.8.10): immer an derselben Stelle ein dünner grauer Rand, darunter reines Schwarz."""
import threading
import time

from . import vision, winapi

TAKT = 0.4                                               # s; ein Blick kostet rund 4 ms
LEISTE = .8235, .8415, .24                               # Ausschnitt: oben, unten, halbe Breite (Anteile der Bildhöhe)
FELD = .4355, .4462, .318
GRAU = 35

offen = False


def leiste(q) -> bool:
    """q = Ausschnitt von knapp über der Leiste (erste Zeile) bis in ihren Streifen (letzte Zeile)"""
    unten, darueber = q[-1, :, :3].astype(int), q[0, :, :3].astype(int)
    return bool(len(unten) > 50 and abs(unten - GRAU).max() <= 4 and abs(darueber - GRAU).max() > 4)


def feld(q) -> bool:
    """q = Ausschnitt um den oberen Rand des Eingabefelds: eine durchgehend graue Zeile, kurz darunter zwei ganz schwarze"""
    z = q[:, :, :3].max(axis=2).astype(int)
    unten, oben = z.min(axis=1), z.max(axis=1)
    return any(unten[i] >= 20 and oben[i] <= 95 and oben[i] - unten[i] <= 26 and oben[i + 2:i + 4].max() <= 8
               for i in range(len(z) - 3))


STELLEN = (LEISTE, leiste), (FELD, feld)


def im_bild(bgr) -> bool:
    h, w = bgr.shape[:2]
    for wo, passt in STELLEN:
        x, y, b, n = _stelle(wo, w, h)
        if passt(bgr[y:y + n, x:x + b]):
            return True
    return False


def _stelle(wo: tuple, w: int, h: int) -> tuple:
    oben, unten, halb = wo
    y = round(oben * h)
    return round(w / 2 - halb * h), y, round(2 * halb * h), round(unten * h) - y + 1


def nachsehen() -> bool:
    if not winapi.gta_aktiv():
        return False
    r = winapi.innen_rechteck(winapi.vordergrund())
    if not r or r[3] < 300:
        return False
    for wo, passt in STELLEN:
        x, y, b, n = _stelle(wo, r[2], r[3])
        if passt(vision.bildschirm(r[0] + x, r[1] + y, b, n).bgra):
            return True
    return False


def gehoert_gta(vk: int) -> bool:
    """Taste, mit der man schreibt: Leertaste bis Ziffernblock und die Satzzeichen"""
    return offen and (0x20 <= vk < 0x70 or 0xBA <= vk <= 0xE2)


def starten(geaendert) -> None:
    """geaendert() läuft, sobald Overlay oder Eingabefeld auf- oder zugeht"""
    def lauf():
        global offen
        from .log import protokoll
        while True:
            try:
                neu = nachsehen()
                if neu != offen:
                    offen = neu
                    geaendert()
            except Exception as e:
                offen = False
                protokoll(f"Texteingabe: Fehler {e!r}")
                time.sleep(5)
            time.sleep(TAKT)
    threading.Thread(target=lauf, daemon=True, name="Texteingabe").start()
