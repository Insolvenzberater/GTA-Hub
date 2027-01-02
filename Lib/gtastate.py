"""Wo ist GTA gerade? (Wunsch 02.01.: „dass der Hub zu jedem Zeitpunkt weiß, wo er sich befindet“) Ein Thread sieht alle 1,2 s auf das
GTA-Fenster, auch wenn es verdeckt ist oder neben dem Bildschirm steht, und merkt sich zwei Dinge:
  ort    – aus / minimiert / start (Hauptmenü) / story / online / spiel (im Spiel, Story oder Online noch nicht gesehen)
  offen  – was davor liegt: pause / lobby / handy / menue / eingabe / warnung, "" = nichts
Fast alles verraten Farben und Flächen (zusammen wenige ms). Die Texterkennung läuft nur, wenn weder Lebensbalken noch ein bekanntes Menü
zu sehen ist, und dann höchstens alle 4 s.

Dabei fällt die Rockstar-Meldung „… has invited you to play …“ oben rechts auf -> eigener Ton, egal wo GTA gerade ist. Minimiert malt GTA
nichts; mit „Auch minimiert“ stellt der Hub es deshalb neben den Bildschirm, statt es minimiert zu lassen."""
import re
import threading
import time

import cv2
import numpy as np

from . import clock, gtamenu, gtascreen, ini, joblobby, ocr, paths, textinput, vision, winapi
from .language import ue
from .log import protokoll

TAKT = 1.2                       # s; die Meldung steht rund 4 s da
LESEN_ALLE = 4000, 30000         # ms zwischen zwei Blicken mit der Texterkennung; bleibt alles gleich, wird es immer seltener
ECKE = .62, .24                  # Meldung: ab hier nach rechts, bis hier nach unten (Anteile)
WIEDER_AB = 9000                 # ms: dieselbe Meldung zählt nicht zweimal
PARKEN_NACH = 2500               # ms minimiert, bevor GTA neben den Bildschirm kommt
EINLADUNG = re.compile(r"invited\s+you|hat\s+dich.{0,40}eingeladen|l[äa]dt\s+dich.{0,30}ein|invit[ée]|\binvita|convid|zaprosi", re.I)
NAMEN = {"aus": "aus", "minimiert": "minimiert", "start": "Hauptmenü", "story": "Story", "online": "Online", "spiel": "im Spiel",
         "pause": "Pausenmenü", "lobby": "Job-Lobby", "handy": "Handy", "menue": "Menü", "eingabe": "Texteingabe", "warnung": "Meldung"}

ort, offen = "aus", ""
bei_einladung = lambda: None     # vom Hub gesetzt
beschaeftigt = lambda: False     # läuft gerade ein Skript, das GTA selbst verschiebt?
geaendert = lambda: None
_gelesen = _eingeladen = -1e9
_klein_seit = 0.0
_pause = LESEN_ALLE[0]


# --- Einladungs-Ton: aus / an / immer (auch minimiert) ----------------------------------------------------------------
def ton() -> str:
    w = ini.lesen(paths.daten("hub.ini"), "GTA", "Einladungston", "an")
    return w if w in ("aus", "an", "immer") else "an"


def ton_setzen(w: str) -> None:
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "GTA", "Einladungston", w)
    protokoll(f"Einladungs-Ton: {w}")


# --- Was ist zu sehen? ------------------------------------------------------------------------------------------------
def handy(bgr) -> bool:
    """Offenes Handy unten rechts: roter Pfeil (oder Hörer) auf der schwarzen Leiste am Fuß des Bildschirms"""
    h, w = bgr.shape[:2]
    q = bgr[int(.925 * h):int(.975 * h), w - int(.125 * h):w - int(.04 * h), :3].astype(np.int16)
    if q.size == 0:
        return False
    rot = (q[:, :, 2] > 110) & (q[:, :, 2] - q[:, :, 1] > 70) & (q[:, :, 2] - q[:, :, 0] > 70)
    n = float(rot.mean())
    return .012 < n < .2 and float((q.max(axis=2) < 60).mean()) > .6


def menue(bgr) -> bool:
    """Interaktionsmenü, Mechaniker, Läden: schwarze Kopfzeile links oben und darunter eine weiß markierte Zeile"""
    h = bgr.shape[0]
    x0, x1 = int(.36 * h), int(.415 * h)
    spalte = bgr[int(.02 * h):int(.5 * h), x0:x1, :3]
    if spalte.shape[1] < 8:
        return False
    hell = spalte.min(axis=2)
    weiss = (np.median(hell, axis=1) > 150) & (hell.std(axis=1) < 6)
    dunkel = np.median(spalte.max(axis=2), axis=1) < 70
    lauf = np.flatnonzero(np.diff(np.concatenate(([0], weiss.astype(np.int8), [0]))))
    for a, b in zip(lauf[::2], lauf[1::2]):
        darueber = dunkel[max(0, a - int(.03 * h)):max(0, a - 3)]
        if .028 * h <= b - a <= .042 * h and len(darueber) > .012 * h and darueber.mean() > .8:
            return True
    return False


def _meldung_da(ecke) -> bool:
    """Könnte oben rechts eine Meldung stehen? Weiße Schrift auf dunklem Grund, mehrere Zeilen hoch – spart die Texterkennung."""
    hell = ecke[:, :, :3].min(axis=2)
    dunkel = cv2.blur(hell, (41, 41)) < 95
    return int(((hell > 185) & dunkel).sum()) > hell.size * .0035


def einladung(bgr) -> bool:
    """Steht die Rockstar-Meldung mit einer Einladung da?"""
    h, w = bgr.shape[:2]
    ecke = bgr[:int(ECKE[1] * h), int(ECKE[0] * w):, :3]
    if not _meldung_da(ecke):
        return False
    b = cv2.cvtColor(ecke, cv2.COLOR_BGR2GRAY)
    f = 1440 / h                                         # so groß liest sie sicher
    if abs(f - 1) > .05:
        b = cv2.resize(b, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC if f > 1 else cv2.INTER_AREA)
    return bool(EINLADUNG.search(ocr.text(b) or ""))


def erkennen(bgr, bisher: str = "", lesen: bool = True) -> tuple:
    """Bild -> (ort, offen). bisher = was zuletzt feststand (Story oder Online sieht man nur in den Menüs)."""
    welt = bisher if bisher in ("story", "online") else "spiel"
    if textinput.im_bild(bgr):
        return welt, "eingabe"
    if gtamenu.reiter(bgr) >= 0:
        if welt == "spiel" and lesen:
            welt = gtascreen.pausenmenue(gtascreen.Sicht(bgr)) or welt
        return welt, "pause"
    if gtamenu.im_spiel(bgr) or gtascreen.leiste(bgr):
        return welt, "handy" if handy(bgr) else "menue" if menue(bgr) else ""
    if joblobby.lesen(bgr):
        return "online", "lobby"
    if not lesen:
        return "", ""
    s = gtascreen.Sicht(bgr)
    p = gtascreen.pausenmenue(s)
    if p:
        return p, "pause"
    if gtascreen.hauptmenue(s):
        return "start", ""
    if gtascreen.rausgeworfen(s):
        return "online", "warnung"
    if gtascreen.hinweisseite(s):
        return welt, "warnung"
    return "", ""                                        # Zwischenszene oder Ladebild: nichts Neues


def text() -> str:
    """Kurz für die GTA-Kachel"""
    return ue(NAMEN[offen if offen and ort not in ("aus", "minimiert") else ort])


def nicht_online() -> str:
    """Grund, warum etwas aus GTA Online gerade sicher nicht gehen kann, sonst "". """
    return ue("GTA ist im Story-Modus") if ort == "story" else ue("GTA ist im Hauptmenü") if ort == "start" else ""


# --- Ablauf -----------------------------------------------------------------------------------------------------------
def _setzen(o: str, v: str) -> None:
    global ort, offen, _pause
    if (o, v) == (ort, offen):
        return
    if o != ort:
        protokoll(f"GTA-Zustand: {NAMEN[o]}")
    ort, offen, _pause = o, v, LESEN_ALLE[0]
    geaendert()


def _minimiert(g) -> None:
    """„Auch minimiert“: GTA unsichtbar neben den Bildschirm, damit es weiter malt. Ein Klick in der Taskleiste holt es wie immer zurück."""
    global _klein_seit
    if not _klein_seit:
        _klein_seit = clock.jetzt()
    if ort != "minimiert" and ort in ("story", "start"):
        return
    if ton() == "immer" and clock.jetzt() - _klein_seit >= PARKEN_NACH and not beschaeftigt() and winapi.minimiert(g) and winapi.parken(g):
        protokoll("Einladungs-Ton: GTA war minimiert und steht jetzt neben dem Bildschirm")


def blick() -> None:
    global _gelesen, _eingeladen, _klein_seit, _pause
    g = winapi.gta_fenster()
    if not g:
        _klein_seit = 0.0
        return _setzen("aus", "")
    if winapi.minimiert(g):
        return _minimiert(g)                             # der Ort bleibt stehen: Story oder Online gilt weiter
    _klein_seit = 0.0
    a = vision.fenster(g)
    if a is None or a.h < 300:
        return
    b, jetzt = a.bgra, clock.jetzt()
    lesen = jetzt - _gelesen >= _pause and ocr.geht()
    o, v = erkennen(b, ort, lesen)
    if lesen and (not o or v == "pause" or o == "start"):
        _gelesen, _pause = jetzt, min(LESEN_ALLE[1], _pause * 1.6)
    if o:
        _setzen(o, v)
    elif ort == "aus":
        _setzen("spiel", "")
    if ton() != "aus" and ocr.geht() and einladung(b):
        neu, _eingeladen = jetzt - _eingeladen > WIEDER_AB, jetzt
        if neu:
            protokoll("Einladung in GTA gesehen")
            bei_einladung()


def starten() -> None:
    def lauf():
        while True:
            try:
                blick()
            except Exception as e:
                protokoll(f"GTA-Zustand: Fehler {e!r}")
                time.sleep(5)
            time.sleep(TAKT)
    threading.Thread(target=lauf, daemon=True, name="GTA-Zustand").start()
