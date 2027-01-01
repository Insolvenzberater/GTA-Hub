"""Schreibt man gerade in GTA selbst (1.8.9, Wunsch 01.01.: „tippen können, ohne dass das T-Menü aufgeht“)? Solange das Rockstar-Overlay
offen ist – dort landen auch Nachrichten an Freunde –, gehören Buchstaben, Ziffern und Pfeiltasten GTA. F-Tasten bleiben beim Hub.
Erkannt an der Leiste unten (Freunde, Erfolge, Store …): Über ihrer Schrift liegt ein langer, völlig gleichmäßig grauer Streifen."""
import threading
import time

from . import vision, winapi

TAKT = 0.4                                               # s; ein Blick kostet rund 4 ms
OBEN, STREIFEN, HALB = .8235, .8415, .24                 # Höhe über der Leiste, Höhe des Streifens, halbe Breite (Anteile der Bildhöhe)
GRAU = 35

offen = False


def leiste(q) -> bool:
    """q = Ausschnitt von knapp über der Leiste (erste Zeile) bis in ihren Streifen (letzte Zeile)"""
    unten, darueber = q[-1, :, :3].astype(int), q[0, :, :3].astype(int)
    return bool(len(unten) > 50 and abs(unten - GRAU).max() <= 4 and abs(darueber - GRAU).max() > 4)


def im_bild(bgr) -> bool:
    h, w = bgr.shape[:2]
    x, y, b, n = _stelle(w, h)
    return leiste(bgr[y:y + n, x:x + b])


def _stelle(w: int, h: int) -> tuple:
    y = round(OBEN * h)
    return round(w / 2 - HALB * h), y, round(2 * HALB * h), round(STREIFEN * h) - y + 1


def nachsehen() -> bool:
    if not winapi.gta_aktiv():
        return False
    r = winapi.innen_rechteck(winapi.vordergrund())
    if not r or r[3] < 300:
        return False
    x, y, b, n = _stelle(r[2], r[3])
    return leiste(vision.bildschirm(r[0] + x, r[1] + y, b, n).bgra)


def gehoert_gta(vk: int) -> bool:
    """Taste, mit der man schreibt: Leertaste bis Ziffernblock und die Satzzeichen"""
    return offen and (0x20 <= vk < 0x70 or 0xBA <= vk <= 0xE2)


def starten(geaendert) -> None:
    """geaendert() läuft, sobald das Overlay auf- oder zugeht"""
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
