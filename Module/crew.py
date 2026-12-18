"""Crew (Wunsch 12.12.): Crew-Lobby über die GTA-Einladung im Discord-Kanal beitreten.

Keine Discord-Schnittstelle (Bot bräuchte Server-Admin, ein Programm mit deinem Konto verstößt gegen
die Discord-Regeln, die lokale RPC-Schnittstelle gibt Nachrichten nicht heraus). Stattdessen bedient der
Hub das Discord-Fenster wie du:
1. Kanal öffnen über den Discord-Link (Rechtsklick auf den Kanal -> „Link kopieren“, im Hub eingetragen)
2. Discord-Fenster lesen (Windows-Texterkennung, Lib\\ocr.py) und den untersten Knopf „Beitreten“ suchen
   (= die neueste Einladung auf dem Bildschirm). Discord springt beim Öffnen zur neuesten Nachricht – steht die
   Einladung weiter oben, blättert der Hub mit Bild-auf seitenweise hoch, bis er sie findet (Test 12.12.)
3. Einmal draufklicken – Discord schickt GTA die Einladung. Maus zurück, voriges Fenster wieder nach vorne.
Findet er keinen Knopf, klickt er nichts.
"""
import os
import re
import threading

from Lib import bild, ini, ocr, pfade, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue

INI = pfade.daten("hub.ini")
DISCORD_EXE = ("discord.exe", "discordptb.exe", "discordcanary.exe")
KNOPF = ("beitreten", "join")             # Text auf dem Knopf (Discord auf Deutsch / Englisch)
LINK_MUSTER = re.compile(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)(?:/(\d+))?", re.IGNORECASE)

# Wartezeiten (ms): Discord ist eine Web-App und braucht nach dem Kanalwechsel einen Moment
NACH_LINK = 2500          # Kanal öffnen (discord://) bis die Nachrichten stehen
NACH_AKTIV = 400          # Discord nach vorne bis es gezeichnet ist
SUCHEN = 4000             # so lange sucht er unten nach „Beitreten“ (Nachrichten laden nach)
SEITEN_HOCH = 12          # Discord springt zur neuesten Nachricht – ältere Einladung: so oft eine Seite hochblättern
NACH_BLAETTERN = 450      # nach Bild auf, bis Discord gezeichnet (und ältere Nachrichten nachgeladen) hat
BILD_AUF = "vk21sc149"    # Bild-auf-Taste (in Discord: Chat eine Seite hoch, auch aus dem Eingabefeld)
BILD_AB = "vk22sc151"     # Bild-ab-Taste (Chat eine Seite runter)
# Discord öffnet den Kanal oft bei der zuletzt gelesenen Stelle – ohne Hinweis unten (13.12.: alte Einladung von vor
# 2 h gelesen). Darum immer erst ganz nach unten: blättern, bis sich der Chat nicht mehr bewegt.
UNTEN_MAX = 80            # höchstens so viele Seiten runter
UNTEN_RUHIG = 2           # so oft hintereinander unbewegt = ganz unten (lädt Discord nach, steht er einmal kurz)
NACH_RUNTER = 250         # nach einer Seite runter, bis Discord gezeichnet hat
RAD_RUNTER = 12           # leise: so viele Rasten je Seite runter
BEWEGT = 0.02             # Anteil geänderter Punkte im Chat darüber = hat sich bewegt (bewegte Emojis: unter 1 %)
NACH_KLICK = 300          # nach dem Klick, bevor die Maus zurückgeht
NACH_LINK_LEISE = 1500    # leise: Discord nur so lange vorne, dann zurück zum vorigen Fenster
RAD_RASTEN = 8            # leise: Blättern per Mausrad-Nachricht, so viele Rasten je „Seite“
ZURUECK_NACH = 1200       # nach dem Klick: so lange warten, dann Alt+← (zurück zum vorigen Kanal)
GTA_WARTEN = 180000       # so lange wartet der Hub auf die Beitrittsfrage in GTA (Ladeschnecke)
GTA_TAKT = 1000           # so oft liest er GTA
GTA_VOR_ENTER = 400       # GTA nach vorne bis Enter

laeuft = False
_abbruch = False
beim_lesen = None             # Kanal-Spiegel: bekommt die gelesenen Zeilen (merkt sich den Kanalnamen)
zurueck_nach_beitritt = lambda: True   # Kanal-Spiegel an: Discord bleibt im Crew-Kanal (kein Alt+←)
browser_einladung = None      # Kanal-Spiegel (Browser): neueste Einladung exakt finden, ohne Discord zu öffnen
GEZIELT_START = 15000     # so lange darf Discord brauchen, bis sein Fenster da ist (falls es nicht lief)
GEZIELT_FOKUS = 1500      # so lange darf Discord brauchen, um sich nach dem Link nach vorne zu holen
WAECHTER_TAKT = 15          # ms: so oft schaut der Wächter, ob Discord sich nach vorne geholt hat (≈ 1 Bild bei 60 FPS)
WAECHTER_NACH = 600         # ms: nach dem Klick noch aufpassen (Discord holt sich nach Alt+← mitunter nochmal nach vorne)
GEZIELT_SUCHEN = 5000     # so lange sucht er an der Nachricht nach „Beitreten“ (Discord springt hin und lädt)
meldung = ""              # letztes Ergebnis für die Seite Crew
meldung_art = "info"      # info | ok | warn | fehler
_lock = threading.Lock()


def link() -> str:
    return ini.lesen(INI, "Crew", "Link", "")


def link_setzen(text: str) -> bool:
    """Discord-Link speichern (https://discord.com/channels/…) = gewählter Kanal. False = kein Kanal-Link.
    Ein neuer Link kommt auch in die Kanal-Liste."""
    text = text.strip()
    if text and not LINK_MUSTER.search(text):
        return False
    pfade.daten_anlegen()
    ini.schreiben(INI, "Crew", "Link", text)
    if text and not _finden(kanaele(), text):
        _speichern(kanaele() + [{"link": text, "name": "", "eigen": False}])
    return True


# --- Mehrere Kanäle (Wunsch 15.12.): Session 1, Session 2, dein Kumpel-Server … – einer ist gewählt ---------------
def _kid(link_: str) -> str:
    m = LINK_MUSTER.search(link_ or "")
    return m.group(2) if m else ""


def _finden(liste: list, link_: str):
    k = _kid(link_)
    return next((e for e in liste if _kid(e["link"]) == k), None) if k else None


def kanaele() -> list:
    """[{"link", "name", "eigen"}] – eigen: Name selbst vergeben (wird nicht mehr aus Discord überschrieben)."""
    import json
    try:
        liste = [e for e in json.loads(ini.lesen(INI, "Crew", "Kanaele", "") or "[]")
                 if isinstance(e, dict) and LINK_MUSTER.search(e.get("link", ""))]
    except ValueError:
        liste = []
    jetzt = ini.lesen(INI, "Crew", "Link", "")
    if jetzt and not _finden(liste, jetzt):            # alter Hub: nur ein Link
        liste.append({"link": jetzt, "name": "", "eigen": False})
    for e in liste:
        e.setdefault("name", ""), e.setdefault("eigen", False)
    return liste


def _speichern(liste: list) -> None:
    import json
    pfade.daten_anlegen()
    ini.schreiben(INI, "Crew", "Kanaele", json.dumps(liste, ensure_ascii=False))


def kanal_hinzufuegen(text: str) -> bool:
    """Link einfügen -> in die Liste (falls neu) und gleich auswählen. False = kein Kanal-Link."""
    text = (text or "").strip()
    m = LINK_MUSTER.search(text)
    if not m:
        return False
    text = "https://discord.com/channels/" + "/".join(g for g in m.groups()[:2])
    liste = kanaele()
    if not _finden(liste, text):
        _speichern(liste + [{"link": text, "name": "", "eigen": False}])
    return kanal_waehlen(text)


def kanal_waehlen(link_: str) -> bool:
    e = _finden(kanaele(), link_)
    if not e:
        return False
    pfade.daten_anlegen()
    ini.schreiben(INI, "Crew", "Link", e["link"])
    return True


def kanal_entfernen(link_: str) -> None:
    liste = kanaele()
    k = _kid(link_)
    rest = [e for e in liste if _kid(e["link"]) != k]
    _speichern(rest)
    if _kid(link()) == k:
        ini.schreiben(INI, "Crew", "Link", rest[0]["link"] if rest else "")


def kanal_umbenennen(link_: str, name: str) -> None:
    """Eigener Name; leer = wieder automatisch aus Discord."""
    liste = kanaele()
    e = _finden(liste, link_)
    if e:
        e["name"], e["eigen"] = name.strip(), bool(name.strip())
        _speichern(liste)


def kanal_name_lernen(link_: str, name: str) -> bool:
    """Name aus Discord (Kanal · Server) – nur, solange du keinen eigenen vergeben hast. True = geändert."""
    liste = kanaele()
    e = _finden(liste, link_)
    if not e or e["eigen"] or not name or e["name"] == name:
        return False
    e["name"] = name
    _speichern(liste)
    return True


def kanal_anzeige(e: dict) -> str:
    return e["name"] or ue("Kanal …{1}", _kid(e["link"])[-4:])


def protokoll_link(text: str) -> str:
    """https://discord.com/channels/G/C -> discord://-/channels/G/C (öffnet direkt die Discord-App)."""
    m = LINK_MUSTER.search(text or "")
    if not m:
        return ""
    return "discord://-/channels/" + "/".join(g for g in m.groups() if g)


def discord_fenster() -> int:
    """Hauptfenster von Discord (auch minimiert). 0 = Discord läuft nicht / ist nur im Tray."""
    for h in winapi.fenster_liste():
        if winapi.hat_besitzer(h) or winapi.fenster_klasse(h) != "Chrome_WidgetWin_1":
            continue
        if winapi.prozess_name(winapi.fenster_pid(h)).lower() in DISCORD_EXE and winapi.fenster_titel(h):
            return h
    return 0


# Knopf unter der neuesten Einladung (Screenshots 12.12.): entscheidet, was zu tun ist
KNOPF_ARTEN = {"beitreten": "beitreten", "join": "beitreten",
               "beigetreten": "drin", "joined": "drin",
               "spielstarten": "abgelaufen", "launchgame": "abgelaufen", "play": "abgelaufen", "spielen": "abgelaufen"}


def einladung_finden(zeilen: list):
    """OCR-Zeilen -> (art, Mitte) des untersten Einladungs-Knopfs oder None.
    art: „beitreten“ (klicken) / „drin“ (Beigetreten – schon in der Lobby) / „abgelaufen“ (Spiel starten –
    Einladung kaputt). Nur Zeilen, die NUR aus dem Knopftext bestehen (nicht „… beitreten …“ in einer Nachricht)."""
    treffer = [(KNOPF_ARTEN[k], (x + b / 2, y + h / 2)) for t, x, y, b, h in zeilen
               if (k := re.sub(r"[^a-zäöü]", "", t.lower())) in KNOPF_ARTEN]
    return max(treffer, key=lambda e: e[1][1]) if treffer else None


# Discord öffnet einen Kanal mit Ungelesenem an der letzten gelesenen Stelle (live 13.12.: „27+ neue Nachrichten
# seit …“, unten „Du liest ältere Nachrichten · Zu neuen Nachrichten springen“) – erst nach unten springen
AELTERE = re.compile(r"liest\s*[äa]ltere\s*nachrichten|viewing\s*older\s*messages", re.IGNORECASE)
SPRUENGE = 3              # so oft versucht er, nach unten zu springen
NACH_SPRUNG = 800         # nach dem Klick auf „Zu neuen Nachrichten springen“


def aeltere_sichtbar(zeilen: list) -> bool:
    return any(AELTERE.search(t) for t, *_ in zeilen)


def springen_finden(bgr, zeilen: list):
    """Mitte des blauen Knopfs „Zu neuen Nachrichten springen“ (rechts neben „Du liest ältere Nachrichten“;
    den weißen Text auf Blau liest die Texterkennung nicht, deshalb über die Farbe #5865F2) oder None."""
    import cv2
    import numpy as np
    H, W = bgr.shape[:2]
    for t, x, y, b, h in zeilen:
        if not AELTERE.search(t):
            continue
        ym, x0 = int(y + h / 2), int(x + b)
        streifen = np.ascontiguousarray(bgr[max(0, ym - 3):min(H, ym + 4), x0:min(W, x0 + int(W * 0.25)), :3])
        if streifen.size == 0:
            return None
        hsv = cv2.cvtColor(streifen, cv2.COLOR_BGR2HSV)
        blau = ((hsv[..., 0] > 110) & (hsv[..., 0] < 128) & (hsv[..., 1] > 120) & (hsv[..., 2] > 150)).any(axis=0)
        xs = np.where(blau)[0]
        if len(xs) < 20:
            return None
        return x0 + int((xs.min() + xs.max()) / 2), ym
    return None


def knopf_finden(zeilen: list):
    """Mitte des untersten „Beitreten“-Knopfs – nur wenn die neueste Einladung noch beitretbar ist."""
    e = einladung_finden(zeilen)
    return e[1] if e and e[0] == "beitreten" else None


def leise() -> bool:
    """Leise (Standard): Discord nur kurz vorne, Lesen/Blättern/Klicken im Hintergrund, Maus bleibt, wo sie ist."""
    return ini.lesen(INI, "Crew", "Leise", "1") != "0"


def leise_setzen(an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(INI, "Crew", "Leise", "1" if an else "0")


def beitritt_frage(t: str) -> bool:
    """OCR-Text aus GTA -> True, wenn es die Frage „… beitreten?“ nach dem Klick auf die Einladung ist.
    Vorsichtig: Enter nur, wenn „beitreten“ UND ein Wort zur Sitzung/Einladung dasteht."""
    t = (t or "").lower()
    if not re.search(r"beitreten|beizutreten|\bjoin", t):
        return False
    return bool(re.search(r"sitzung|einladung|lobby|session|invite|spieler|spiel\b", t))


def _setzen(text: str, art: str = "info") -> None:
    global meldung, meldung_art
    meldung, meldung_art = text, art
    protokoll("Crew: " + text)


def abbrechen() -> None:
    global _abbruch
    _abbruch = True


def beitreten() -> bool:
    """Im Hintergrund starten. False = läuft schon / geht gerade nicht (Grund in meldung)."""
    global laeuft, _abbruch
    with _lock:
        if laeuft:
            return False
        laeuft, _abbruch = True, False
    threading.Thread(target=_beitreten, daemon=True, name="Crew-Beitreten").start()
    return True


def _warte(ms: float) -> bool:
    """Wartet, bricht bei „Abbrechen“ ab. False = abgebrochen."""
    ende = zeit.jetzt() + ms
    while zeit.jetzt() < ende:
        if _abbruch:
            return False
        zeit.schlafen(min(100, ende - zeit.jetzt()))
    return not _abbruch


def _aufnahme(h, sichtbar: bool):
    """Discord-Bild + Lage (x, y, b, h) des Innenbereichs auf dem Bildschirm. Leise: PrintWindow (geht im Hintergrund)."""
    r = winapi.innen_rechteck(h)
    if not r or r[2] < 50 or r[3] < 50:
        return None, None
    if sichtbar:
        return bild.bildschirm(*r).bgra, r
    a = bild.fenster(h)
    return (a.bgra[:, :, :3].copy() if a is not None else None), r


def _bewegt(a, b) -> float:
    """Anteil der Punkte im Chatbereich (ohne Server-/Kanal-/Mitgliederliste), die sich deutlich geändert haben."""
    import numpy as np
    if a is None or b is None or a.shape != b.shape:
        return 1.0
    H, W = a.shape[:2]
    y0, y1, x0, x1 = int(H * 0.08), int(H * 0.88), int(W * 0.25), int(W * 0.75)
    d = np.abs(a[y0:y1, x0:x1, :3].astype("int16") - b[y0:y1, x0:x1, :3].astype("int16")).max(axis=2)
    return float((d > 30).mean())


def _runter(h, render, r, sichtbar: bool, rasten: int = -RAD_RUNTER) -> bool:
    """Eine Seite runter (rasten > 0: hoch). Sichtbar: Bild ab/auf, leise: Mausrad als Nachricht. False = Fokus weg."""
    if sichtbar:
        if winapi.vordergrund() != h:
            return False
        k = BILD_AB if rasten < 0 else BILD_AUF
        winapi.taste(k, False)
        zeit.schlafen(30)
        winapi.taste(k, True)
    elif r:
        winapi.rad_senden(render, r[0] + int(r[2] * 0.45), r[1] + int(r[3] * 0.5), rasten)
    return True


def _nach_unten(h, render, sichtbar: bool):
    """Ganz nach unten im Kanal. -> (sichtbar, ok); ok False = abgebrochen oder Fokus weg.
    Leise erst prüfen, ob Discord das Mausrad im Hintergrund annimmt (einmal kurz hoch) – sonst sichtbar."""
    b, r = _aufnahme(h, sichtbar)
    if not sichtbar:
        _runter(h, render, r, False, 3)
        if not _warte(NACH_RUNTER):
            return sichtbar, False
        b2, r = _aufnahme(h, False)
        if _bewegt(b, b2) < BEWEGT:
            protokoll("Crew: Mausrad im Hintergrund wirkt nicht – sichtbar nach unten")
            sichtbar = True
            winapi.aktivieren(h)
            if not _warte(NACH_AKTIV):
                return sichtbar, False
            b2, r = _aufnahme(h, True)
        b = b2
    ruhig = 0
    for i in range(UNTEN_MAX):
        if not _runter(h, render, r, sichtbar):
            return sichtbar, False
        if not _warte(NACH_RUNTER):
            return sichtbar, False
        b2, r = _aufnahme(h, sichtbar)
        ruhig = ruhig + 1 if _bewegt(b, b2) < BEWEGT else 0
        b = b2
        if ruhig >= UNTEN_RUHIG:
            if i >= UNTEN_RUHIG:
                protokoll(f"Crew: Discord stand weiter oben – {i + 1 - UNTEN_RUHIG} Seite(n) nach unten")
            return sichtbar, True
    protokoll(f"Crew: nach {UNTEN_MAX} Seiten noch nicht ganz unten – suche trotzdem")
    return sichtbar, True


def _klicken(h, render, punkt, sichtbar: bool, maus) -> bool:
    """Sichtbar: echte Maus (nur für den Klick gesperrt, danach zurück). Leise: Klick als Nachricht ans Fenster.
    False = Discord hat den Fokus verloren (nichts geklickt)."""
    if not sichtbar:
        winapi.klick_senden(render, *punkt)      # deine Maus bleibt, wo sie ist
        return True
    if winapi.vordergrund() != h:
        return False
    winapi.eingaben_sperren(True)                # nur für den Klick: deine Maus darf ihn nicht verschieben
    try:
        winapi.maus_bewegen(*punkt)
        zeit.schlafen(60)
        winapi.taste("LButton", False)
        zeit.schlafen(40)
        winapi.taste("LButton", True)
        zeit.schlafen(NACH_KLICK)
        winapi.maus_bewegen(*maus)
    finally:
        winapi.eingaben_sperren(False)
    return True


def _beitreten() -> None:
    global laeuft
    vorher = winapi.vordergrund()
    maus = winapi.maus_position()
    try:
        ziel = protokoll_link(link())
        if not ziel:
            _setzen(ue("Erst den Link zum Discord-Kanal eintragen"), "warn")
            return
        if browser_einladung:
            _setzen(ue("Suche die neueste Einladung im Spiegel …"))
            b = browser_einladung()
            if b is not None:
                art, nid, kid = b
                if art == "drin":
                    _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)"), "ok")
                elif art == "abgelaufen":
                    _setzen(ue("Neueste Einladung ist abgelaufen – warte, bis jemand eine neue postet"), "warn")
                elif not art:
                    _setzen(ue("Keine Einladung im Kanal – warte, bis jemand eine postet"), "warn")
                else:
                    m = LINK_MUSTER.search(link())
                    _gezielt(f"discord://-/channels/{m.group(1)}/{kid}/{nid}", vorher)
                return
        sichtbar = not leise()
        h = discord_fenster()
        _setzen(ue("Öffne den Kanal in Discord …"))
        os.startfile(ziel)                       # Discord springt in den Kanal (startet Discord, falls zu)
        if not _warte(NACH_LINK_LEISE if not sichtbar and h else NACH_LINK):
            _setzen(ue("Abgebrochen"), "warn")
            return
        h = h or discord_fenster()
        if not h:
            _setzen(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler")
            return
        if not sichtbar:
            if winapi.minimiert(h):
                winapi.ohne_fokus_zeigen(h)      # minimiert gibt es kein Bild
            if vorher and vorher != h and winapi.vordergrund() == h and winapi.existiert(vorher):
                winapi.aktivieren(vorher)        # Discord gleich wieder nach hinten
        else:
            winapi.aktivieren(h)
            _warte(NACH_AKTIV)
        render = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        _setzen(ue("Suche die neueste Einladung …"))
        punkt, seite, ende, letztes, spruenge, unten = None, 0, zeit.jetzt() + SUCHEN, None, 0, False
        while not _abbruch:
            b, r = _aufnahme(h, sichtbar)
            if b is not None:
                z = ocr.zeilen(b)
                if z is None:
                    _setzen(ue("Texterkennung geht nicht"), "fehler")
                    return
                if beim_lesen and seite == 0:
                    beim_lesen(z, b.shape[0])
                if seite == 0 and aeltere_sichtbar(z):     # noch nicht unten -> erst springen, nichts entscheiden
                    if spruenge >= SPRUENGE:
                        _setzen(ue("Discord bleibt bei älteren Nachrichten – unten „Zu neuen Nachrichten springen“ "
                                   "klicken und nochmal versuchen"), "warn")
                        return
                    if spruenge == SPRUENGE - 1 and not sichtbar:
                        protokoll("Crew: Springen im Hintergrund nimmt Discord nicht an – jetzt sichtbar")
                        sichtbar = True
                        winapi.aktivieren(h)
                        _warte(NACH_AKTIV)
                        b, r = _aufnahme(h, sichtbar)
                        z = (ocr.zeilen(b) if b is not None else None) or z
                    spruenge += 1
                    p = springen_finden(b, z) if b is not None else None
                    if p and r:
                        protokoll("Crew: Discord stand bei älteren Nachrichten – springe zu den neuesten")
                        if not _klicken(h, render, (r[0] + p[0], r[1] + p[1]), sichtbar, maus):
                            _setzen(ue("Discord hat den Fokus verloren – nichts geklickt"), "warn")
                            return
                    _warte(NACH_SPRUNG)
                    ende, letztes = zeit.jetzt() + SUCHEN, None
                    continue
                if seite == 0 and not unten:     # erst ganz nach unten – dort steht die neueste Einladung
                    unten = True
                    _setzen(ue("Gehe im Kanal ganz nach unten …"))
                    sichtbar, ok = _nach_unten(h, render, sichtbar)
                    if not ok:
                        _setzen(ue("Abgebrochen") if _abbruch else ue("Discord hat den Fokus verloren – nichts geklickt"),
                                "warn")
                        return
                    _setzen(ue("Suche die neueste Einladung …"))
                    ende, letztes = zeit.jetzt() + SUCHEN, None
                    continue
                e = einladung_finden(z)
                if e and e[0] == "drin":
                    _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)"), "ok")
                    return
                if e and e[0] == "abgelaufen":
                    _setzen(ue("Neueste Einladung ist abgelaufen – warte, bis jemand eine neue postet"), "warn")
                    return
                if e:
                    punkt = (r[0] + int(e[1][0]), r[1] + int(e[1][1]))
                    break
                if seite and not sichtbar and letztes is not None and b.shape == letztes.shape \
                        and float(abs(b.astype("int16") - letztes).mean()) < 0.5:
                    protokoll("Crew: Blättern im Hintergrund nimmt Discord nicht an – jetzt sichtbar")
                    sichtbar = True              # Bild hat sich nicht bewegt -> wie früher, sichtbar
                    winapi.aktivieren(h)
                    _warte(NACH_AKTIV)
                    continue
                letztes = b.astype("int16")
            if zeit.jetzt() < ende:              # erst unten warten, bis der Kanal geladen ist
                _warte(400)
                continue
            if seite >= SEITEN_HOCH:
                break
            seite += 1                           # eine Seite hoch (ältere Nachrichten)
            if sichtbar:
                if winapi.vordergrund() != h:
                    _setzen(ue("Discord hat den Fokus verloren – nichts geklickt"), "warn")
                    return
                winapi.taste(BILD_AUF, False)
                zeit.schlafen(30)
                winapi.taste(BILD_AUF, True)
            elif r:
                winapi.rad_senden(render, r[0] + int(r[2] * 0.45), r[1] + int(r[3] * 0.5), RAD_RASTEN)
            _warte(NACH_BLAETTERN)
        if _abbruch:
            _setzen(ue("Abgebrochen"), "warn")
            return
        if not punkt:
            _setzen(ue("Keine Einladung („Beitreten“) in den letzten {1} Seiten gefunden", SEITEN_HOCH), "warn")
            return
        if seite:
            protokoll(f"Crew: Einladung {seite} Seite(n) weiter oben gefunden")
        if not _klicken(h, render, punkt, sichtbar, maus):
            _setzen(ue("Discord hat den Fokus verloren – nichts geklickt"), "warn")
            return
        _setzen(ue("„Beitreten“ geklickt – warte auf GTA …"), "ok")
        if _warte(ZURUECK_NACH) and zurueck_nach_beitritt():
            winapi.taste_senden(render, 0x25, alt=True, erweitert=True)   # Alt+← : zurück zum vorigen Kanal
        if sichtbar and vorher and vorher != h and winapi.existiert(vorher):
            winapi.aktivieren(vorher)
        _gta_bestaetigen(vorher, h)
    except Exception as e:                       # nie den Hub mitreißen
        _setzen(ue("Fehler: {1}", repr(e)), "fehler")
    finally:
        laeuft = False


class _Waechter:
    """Wunsch 18.12. („wie eine Ingame-Funktion“): Solange der Hub in Discord klickt, ist Discord durchsichtig und
    durchklickbar – holt es sich nach vorne, kommt sofort dein Fenster (GTA, Serie …) zurück. Man sieht nichts."""

    def __init__(self, h, vorher, lassen: bool):
        self.h, self.vorher, self.lassen = h, vorher, lassen
        self.war_vorne = False                   # Discord kam einmal nach vorne = es hat den Link verarbeitet
        self._stopp = threading.Event()
        self._t = threading.Thread(target=self._lauf, daemon=True, name="Discord-Wächter")

    def __enter__(self):
        if self.h and not self.lassen:
            winapi.unsichtbar(self.h, True)
        self._t.start()
        return self

    def _lauf(self) -> None:
        while not self._stopp.is_set():
            self.h = self.h or discord_fenster()
            if self.h and not self.lassen:
                winapi.unsichtbar(self.h, True)  # Discord lief nicht: sobald sein Fenster da ist
                if winapi.vordergrund() == self.h:
                    self.war_vorne = True
                    if self.vorher and self.vorher != self.h and winapi.existiert(self.vorher):
                        winapi.aktivieren(self.vorher)
            elif self.h and winapi.vordergrund() == self.h:
                self.war_vorne = True
            self._stopp.wait(WAECHTER_TAKT / 1000)

    def __exit__(self, *_):
        self._stopp.set()
        self._t.join(1)
        if self.h and not self.lassen:
            winapi.unsichtbar(self.h, False)


def _gezielt(ziel: str, vorher) -> None:
    """Wunsch 14.12./18.12.: Einladung ist schon bekannt (Spiegel) – Discord springt direkt an die Nachricht,
    unsichtbar und ohne dir den Fokus zu nehmen; gelesen und geklickt wird im Hintergrund, dann zurück zum vorigen
    Kanal, Discord zurück in seine Ebene (bzw. wieder minimiert) und dein Fenster bleibt vorne."""
    h = discord_fenster()
    lief, war_min = bool(h), bool(h) and winapi.minimiert(h)
    ueber = winapi.darueber(h) if h and not war_min else 0
    war_vorne = bool(h) and vorher == h
    _setzen(ue("Einladung gefunden – „Beitreten“ in Discord …"))
    with _Waechter(h, vorher, war_vorne) as w:
        os.startfile(ziel)                       # Discord springt direkt an die Nachricht (startet Discord, falls zu)
        ende = zeit.jetzt() + (GEZIELT_FOKUS if lief else GEZIELT_START)
        while zeit.jetzt() < ende and not _abbruch and not w.war_vorne:
            zeit.schlafen(30)                    # Discord hat den Link verarbeitet, wenn es sich nach vorne holt
        h = w.h
        if not h:
            _setzen(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler")
            return
        if winapi.minimiert(h):
            winapi.ohne_fokus_zeigen(h)          # minimiert gibt es kein Bild (durchsichtig sieht man es nicht)
        render = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        punkt, ende, art = None, zeit.jetzt() + GEZIELT_SUCHEN, ""
        while zeit.jetzt() < ende and not _abbruch:
            b, r = _aufnahme(h, False)
            z = ocr.zeilen(b) if b is not None else None
            if z:
                knoepfe = [(KNOPF_ARTEN[k], (x + bb / 2, y + hh / 2)) for t, x, y, bb, hh in z
                           if (k := re.sub(r"[^a-zäöü]", "", t.lower())) in KNOPF_ARTEN]
                bt = [e for e in knoepfe if e[0] == "beitreten"]
                if bt:                               # Discord markiert die Nachricht – die unterste ist die neueste
                    e = max(bt, key=lambda e: e[1][1])
                    punkt = (r[0] + int(e[1][0]), r[1] + int(e[1][1]))
                    break
                art = knoepfe[-1][0] if knoepfe else art
            _warte(250)
        try:
            if _abbruch:
                _setzen(ue("Abgebrochen"), "warn")
                return
            if not punkt:
                _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)") if art == "drin" else
                        ue("„Beitreten“ in Discord nicht gefunden – bitte selbst klicken"), "ok" if art == "drin" else "warn")
                return
            winapi.klick_senden(render, *punkt)  # Klick als Nachricht ans Fenster – deine Maus bleibt, wo sie ist
            protokoll("Crew: „Beitreten“ geklickt (gezielt über den Spiegel, unsichtbar)")
            _setzen(ue("„Beitreten“ geklickt – warte auf GTA …"), "ok")
            if _warte(ZURUECK_NACH) and zurueck_nach_beitritt():
                winapi.taste_senden(render, 0x25, alt=True, erweitert=True)   # Alt+← : zurück zum vorigen Kanal
        finally:
            zeit.schlafen(150)
            if war_min or not lief:
                winapi.minimieren(h)             # war minimiert bzw. lief nur im Tray -> wieder weg
            elif not war_vorne and ueber:
                winapi.unter_setzen(h, ueber)    # zurück in seine Ebene
            zeit.schlafen(WAECHTER_NACH)         # Discord holt sich gern noch einmal nach vorne – solange aufpassen
    if not war_vorne and vorher and vorher != h and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
        winapi.aktivieren(vorher)
    _gta_bestaetigen(vorher, h)


def _gta_text(g) -> str:
    """GTA-Bild (auch im Hintergrund) -> OCR-Text der Bildmitte, wo GTA seine Abfragen zeigt. "" = kein Bild."""
    a = bild.fenster(g)
    if a is None:
        return ""
    b = a.bgra[:, :, :3]
    hh, ww = b.shape[:2]
    mitte = b[int(hh * 0.18): int(hh * 0.85), int(ww * 0.12): int(ww * 0.88)]
    if mitte.shape[0] > 900:                     # große Auflösung: kleiner rechnen, Abfrage-Schrift ist groß
        import cv2
        f = 900 / mitte.shape[0]
        mitte = cv2.resize(mitte, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    return ocr.text(mitte.copy()) or ""


def _gta_bestaetigen(vorher, discord) -> None:
    """Nach dem Klick: Ladeschnecke abwarten, dann die Beitrittsfrage in GTA mit Enter bestätigen.
    Enter nur, wenn die Frage zweimal hintereinander erkannt wurde."""
    ende, treffer, gesehen = zeit.jetzt() + GTA_WARTEN, 0, set()
    while zeit.jetzt() < ende:
        if not _warte(GTA_TAKT):
            _setzen(ue("Abgebrochen"), "warn")
            return
        g = winapi.gta_fenster()
        if not g:
            continue
        t = _gta_text(g)
        kurz = re.sub(r"\s+", " ", t)[:160]
        if kurz and kurz not in gesehen and len(gesehen) < 12:     # fürs Protokoll: was GTA gerade zeigt
            gesehen.add(kurz)
            protokoll("Crew: GTA zeigt: " + kurz)
        treffer = treffer + 1 if beitritt_frage(t) else 0
        if treffer < 2:
            continue
        winapi.aktivieren(g)                     # Tasten nimmt GTA nur vorne an
        zeit.schlafen(GTA_VOR_ENTER)
        if winapi.vordergrund() != g:
            _setzen(ue("GTA kam nicht nach vorne – bitte selbst mit Enter bestätigen"), "warn")
            return
        winapi.eingaben_sperren(True)
        try:
            winapi.taste("Enter", False)
            zeit.schlafen(65)
            winapi.taste("Enter", True)
        finally:
            winapi.eingaben_sperren(False)
        _setzen(ue("Beitritt in GTA bestätigt"), "ok")
        return                                   # Wunsch 17.12.: danach in GTA bleiben (nicht zurück zum Hub)
    _setzen(ue("Keine Beitrittsfrage in GTA erkannt – bitte selbst mit Enter bestätigen"), "warn")


# --- Commend (12.12.): Spielerliste in GTA (Z) lesen, eigene CEO/MC-Gruppe an der Farbe erkennen ----------------
# Nur lesen + Befehl ins Textfeld der Seite Crew – an Discord wird (noch) nichts geschickt.
COMMEND_MAX = 7               # /commend kennt user1 … user7
COMMEND_KATEGORIE = "💰 Sale"
Z_NACH_FOKUS = 110            # GTA vorne -> so lange bis Z (wie die Systemzeit „Aktivieren“)
Z_SC = 0x2C                   # Z auf der US-Tastatur (auf der deutschen: Y) – GTA liest die Taste über die Stelle
OHNE_ORG = (211, 0.58, 0.44)  # Balkenfarbe (Farbton, Sättigung, Helligkeit) = in keiner CEO/MC (Screenshot 12.12.: 2F6DB1)

commend_laeuft = False
commend_text = ""             # fertiger Befehl (nur noch fürs Protokoll – Discord nimmt kopierte Namen nicht an)
commend_namen = []            # zuletzt gelesene Spieler deiner CEO/MC
commend_absenden = None       # vom Kanal-Spiegel gesetzt: schickt /commend unsichtbar im Browser (Wunsch 18.12.)
commend_meldung = ""
commend_art = "info"


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower().replace("i", "l").replace("o", "0"))


def gleicher_spieler(a: str, b: str) -> bool:
    import difflib
    x, y = _norm(a), _norm(b)
    return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85)


# Raster der Spielerliste (Anteile der Bildhöhe H, gemessen an Screenshots 12.12. bei 768 … 1440 px)
ZEILE_Y0, ZEILE_ABST = 0.0667, 0.03467        # Mitte der 1. Zeile, Abstand der Zeilen
BALKEN_X = (0.0615, 0.0695)                   # schmaler Organisations-Balken
STRICH_X = (0.0645, 0.0672)                   # Mitte des Strichs (ohne Ränder)
NAME_X = (0.0705, 0.47)                       # rechts vom Balken bis Ende der Liste
NAME_MAX_X = 0.14                             # ein Name beginnt links davon (sonst: Tag/Zahl)
KOPF_Y = (0.018, 0.048)


def _zeilen_y(H: int, k: int) -> int:
    return int((ZEILE_Y0 + k * ZEILE_ABST) * H)


def _platz_farbe(hls, H: int, k: int):
    """Farbe des Strichs zwischen Profilbild und Name am Zeilenplatz k -> (farbton 0-360, sättigung, helligkeit)
    oder None (keine Spielerzeile). Eine Zeile zählt nur, wenn der Strich über die Zeilenhöhe gleichmäßig farbig ist
    (ein Profilbild mit schwarzem Hintergrund machte die frühere Prüfung „schwarze Lücke“ unzuverlässig)."""
    import numpy as np
    y = _zeilen_y(H, k)
    r = max(2, int(ZEILE_ABST * H * 0.3))
    if y + r + 1 > hls.shape[0]:
        return None
    x0, x1 = int(STRICH_X[0] * H), max(int(STRICH_X[0] * H) + 1, int(STRICH_X[1] * H))
    feld = hls[y - r:y + r + 1, x0:x1].astype(np.float32)
    zeilen = feld.mean(axis=1)                     # je Bildzeile: H, L, S
    ll, ss = zeilen[:, 1], zeilen[:, 2]
    # Helligkeit ab 77 – oder ab 40 bei kräftiger Farbe: die eigene Zeile hat einen dunklen Petrol-Strich
    # (Bild 13.12.: L 68, Sättigung 0,91 – fehlte, Meldung „… steht nicht in der Liste“)
    l_min = 40 if ss.mean() / 255 >= 0.5 else 77
    if ll.std() > 14 or ss.std() > 20 or not (l_min < ll.mean() < 230) or ss.mean() / 255 <= 0.08:   # Braun-Org: 0,16
        return None
    ton = zeilen[:, 0] * 2
    if ton.max() - ton.min() > 20 and not (ton.max() > 340 and ton.min() < 20):
        return None
    # Spielerzeile: direkt links vom Strich dunkler Rand, rechts weiße Schrift (Himmel/Wand haben beides nicht)
    rz = int(ZEILE_ABST * H * 0.35)
    if float(hls[y - rz:y + rz, int(BALKEN_X[0] * H) - 1:int(0.0635 * H), 1].mean()) > 70:
        return None
    if float((hls[y - rz:y + rz, int(0.073 * H):int(NAME_MAX_X * H), 1] > 200).mean()) < 0.04:
        return None
    return (float(np.median(ton)), float(ss.mean()) / 255, float(ll.mean()) / 255)


def liste_lesen(bgra, erwartet: int = 0):
    """GTA-Bild mit offener Spielerliste -> (zeilen [(name, farbton, sättigung, helligkeit)], seite, seiten).
    Die Farbe kommt immer vom Strich zwischen Profilbild und Name am festen Zeilenplatz; jeder gelesene Name wird
    dem Zeilenplatz zugeordnet, auf dessen Höhe er steht. (Bild 12.12.: ein Stück vom Profilbild wurde als „-“ vor
    den Namen gelesen, die Farbe dann vom Gesicht genommen – falscher Spieler im Befehl.)
    erwartet: so viele Zeilen hat die Pixel-Prüfung gezählt – reicht der erste Durchgang, entfällt der zweite."""
    import cv2
    import numpy as np
    H, W = bgra.shape[:2]
    hls = cv2.cvtColor(np.ascontiguousarray(bgra[:int(0.65 * H), :int(0.45 * H), :3]), cv2.COLOR_BGR2HLS)
    plaetze = {k: f for k in range(ZEILEN_JE_SEITE) if (f := _platz_farbe(hls, H, k))}
    aus = bgra[0:int(H * 0.62), 0:min(W, int(H * 0.47)), :3]
    namen, kopf = {}, ""
    for ziel in (1500, 1900):                    # 1500 hoch liest am besten (Test 12.12.), 1900 füllt Lücken
        f = max(1.0, ziel / H)
        for t, x, y, b, h in ocr.zeilen(cv2.resize(aus, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)) or []:
            x, ym = x / f, (y + h / 2) / f
            if ym < KOPF_Y[1] * H:
                kopf += " " + t
                continue
            k = round((ym / H - ZEILE_Y0) / ZEILE_ABST)
            if k not in plaetze or abs(ym - _zeilen_y(H, k)) > ZEILE_ABST * H * 0.4:
                continue
            if x >= NAME_MAX_X * H or re.fullmatch(r"[\d\s()/]+", t) or "online" in t.lower():
                continue
            if (x + b / f) < NAME_X[0] * H or len(re.sub(r"\W", "", t)) < 2:
                continue                          # ganz auf dem Profilbild (z. B. Crew-„C“) oder nur ein Zeichen
            t = t.strip()
            if x < (NAME_X[0] - 0.002) * H:       # beginnt links vom Strich = Stück vom Profilbild davor
                t = re.sub(r"^[^\w]*[\s_]+", "", t) if re.match(r"^[^\w]*[\s_]", t) else t.lstrip("-_.,:;' ")
            if not t:
                continue
            if k not in namen:                    # erster Durchgang (1500) hat Vorrang
                namen[k] = (re.sub(r"\s+", "_", t), x, ziel)   # GTA-Namen haben keine Leerzeichen
        if erwartet and len(namen) >= min(erwartet, len(plaetze)):
            break
    seite, seiten = 1, 1
    m = re.search(r"\((\d)\s*/\s*(\d)\)", kopf)
    if m:
        seite, seiten = int(m.group(1)), int(m.group(2))
    return [(namen[k][0], *plaetze[k]) for k in sorted(plaetze) if k in namen], seite, seiten


# --- Schnell erkennen, ob die Liste offen ist (Pixel, < 1 ms – ohne OCR) ---------------------------------------
LISTE_MAX = 2500              # so lange wartet der Hub höchstens, bis die Liste nach Z steht
LISTE_RUHIG = 250             # so lange dürfen sich Farben und Namen nicht mehr ändern (GTA sortiert nach Z noch um)
SCHRIFT_GLEICH = 0.02         # Namensspalte: Unterschied darunter = gleich (Rauschen im Test: 0,01)
SCHRIFT_NEU = 0.05            # Unterschied darüber = andere Seite (zwei Seiten im Test: 0,10–0,16)
LISTE_TAKT = 30               # so oft schaut er nach
ZEILEN_JE_SEITE = 16


def listen_profil(bgra) -> list:
    """Je Zeilenplatz der Spielerliste: Farbton des Balkens oder None (Pixel, < 3 ms, ohne OCR)."""
    import cv2
    import numpy as np
    H = bgra.shape[0]
    hls = cv2.cvtColor(np.ascontiguousarray(bgra[:int(0.65 * H), :int(0.45 * H), :3]), cv2.COLOR_BGR2HLS)
    return [(f[0] if (f := _platz_farbe(hls, H, k)) else None) for k in range(ZEILEN_JE_SEITE)]


def liste_offen(profil: list) -> bool:
    return sum(1 for t in profil if t is not None) >= 3


def _gleiches_profil(a: list, b: list) -> bool:
    if a is None or b is None:
        return False
    for x, y in zip(a, b):
        if (x is None) != (y is None):
            return False
        if x is not None and min(abs(x - y) % 360, 360 - abs(x - y) % 360) > 8:
            return False
    return True


def schrift_bild(bgra):
    """Nur die weiße Schrift der Namensspalte, klein gerechnet – zum Vergleichen, ob sich die Namen noch ändern.
    (Der Hintergrund scheint durch die Zeilen durch und bewegt sich beim Fahren – die Schrift nicht.)"""
    import cv2
    import numpy as np
    H = bgra.shape[0]
    aus = bgra[int(0.05 * H):int(0.62 * H), int(0.07 * H):int(0.26 * H), :3]
    weiss = (aus.min(axis=2) > 200).astype(np.float32)
    return cv2.resize(weiss, (96, 64), interpolation=cv2.INTER_AREA)


def _schrift_anders(a, b) -> float:
    import numpy as np
    return float(np.abs(a - b).mean()) if a is not None and b is not None else 1.0


def _auf_liste_warten(g, alt=None):
    """Bild von GTA, sobald die Liste offen ist und sich LISTE_RUHIG lang nicht mehr ändert (Farben UND Namen).
    alt = Schrift der vorigen Seite: dann erst, wenn eine andere Seite da ist. -> (bgra, profil, schrift) oder Nones.
    Test 12.12.: GTA zeigt nach Z kurz noch die alte Reihenfolge und sortiert dann um – ein Bild mitten im
    Umsortieren mischte zwei Stände (falscher Spieler im Befehl)."""
    ende = zeit.jetzt() + LISTE_MAX
    ref, seit, best = None, 0.0, (None, None, None)
    while True:
        a = bild.fenster(g)
        if a is not None:
            p_ = listen_profil(a.bgra)
            m = schrift_bild(a.bgra)
            if liste_offen(p_) and (alt is None or _schrift_anders(m, alt) > SCHRIFT_NEU):
                if ref is not None and _gleiches_profil(p_, ref[1]) and _schrift_anders(m, ref[2]) < SCHRIFT_GLEICH:
                    if zeit.jetzt() - seit >= LISTE_RUHIG:
                        return a.bgra, p_, m
                else:
                    ref, seit = (a.bgra, p_, m), zeit.jetzt()
                best = (a.bgra, p_, m)
            else:
                ref = None
        if zeit.jetzt() >= ende:
            return best                          # letzte offene Liste (oder nichts)
        zeit.schlafen(LISTE_TAKT)


def _farbe_gleich(a, b, ton: float = 10) -> bool:
    """Zeilen (name, farbton, sättigung[, helligkeit]) mit gleicher Balkenfarbe."""
    d = abs(a[1] - b[1]) % 360
    if min(d, 360 - d) > ton or abs(a[2] - b[2]) > 0.15:
        return False
    return len(a) < 4 or len(b) < 4 or abs(a[3] - b[3]) <= 0.12


def ohne_org(e) -> bool:
    """Blauer Balken = gerade in keiner CEO/MC (hellblau ist eine Organisation – Helligkeit trennt)."""
    return _farbe_gleich(e, ("",) + OHNE_ORG, ton=8)


def eigene_zeile(zeilen: list, ich: str):
    return next((e for e in zeilen if gleicher_spieler(e[0], ich)), None)


def gruppe(zeilen: list, ich: str):
    """Alle mit derselben Balkenfarbe wie ich (ohne mich). None = ich stehe nicht in der Liste."""
    eigen = eigene_zeile(zeilen, ich)
    if not eigen:
        return None
    gleich = _farbe_gleich
    erg = []
    for e in zeilen:
        if e is not eigen and gleich(e, eigen) and not any(gleicher_spieler(e[0], n) for n in erg):
            erg.append(e[0])
    return erg


def befehl(namen: list) -> str:
    """/commend user1:@A category:💰 Sale user2:@B …"""
    if not namen:
        return ""
    teile = [f"/commend user1:@{namen[0]}", f"category:{COMMEND_KATEGORIE}"]
    teile += [f"user{i}:@{n}" for i, n in enumerate(namen[1:COMMEND_MAX], start=2)]
    return " ".join(teile)


def eigener_name() -> str:
    """GTA-Name = Name des angemeldeten Steam-Kontos im Hub (Seite Konten)."""
    try:
        from Module import konten
        k = konten.aktiv()
        return (k or {}).get("name", "")
    except Exception:
        return ""


def _c_setzen(text: str, art: str = "info") -> None:
    global commend_meldung, commend_art
    commend_meldung, commend_art = text, art
    protokoll("Crew-Commend: " + text)


def commend(senden: bool = False) -> bool:
    """Spielerliste lesen; senden=True (F11 / „Crew commenden“): danach /commend unsichtbar abschicken."""
    global commend_laeuft
    with _lock:
        if commend_laeuft or laeuft:
            return False
        commend_laeuft = True
    threading.Thread(target=_commend, args=(senden,), daemon=True, name="Crew-Commend").start()
    return True


def _z_druecken(g) -> bool:
    """GTA nach vorne, Z drücken (Eingaben nur dafür gesperrt). False = GTA kam nicht nach vorne."""
    if winapi.vordergrund() != g:
        winapi.aktivieren(g)
        ende = zeit.jetzt() + GTA_VOR_ENTER
        while winapi.vordergrund() != g and zeit.jetzt() < ende:
            zeit.schlafen(20)
        if winapi.vordergrund() == g:
            zeit.schlafen(Z_NACH_FOKUS)          # GTA nimmt Tasten erst kurz nach dem Fokus an
    if winapi.vordergrund() != g:
        return False
    vk = winapi.user32.MapVirtualKeyW(Z_SC, 1) or 0x5A
    name = f"vk{vk:02X}sc{Z_SC:03X}"
    winapi.eingaben_sperren(True)
    try:
        winapi.taste(name, False)
        zeit.schlafen(65)
        winapi.taste(name, True)
    finally:
        winapi.eingaben_sperren(False)
    return True


def _commend(senden: bool = False) -> None:
    global commend_laeuft, commend_text, commend_namen
    vorher = winapi.vordergrund()
    try:
        ich = eigener_name()
        if not ich:
            _c_setzen(ue("Kein Steam-Konto angemeldet – dein GTA-Name ist unbekannt"), "fehler")
            return
        g = winapi.gta_fenster()
        if not g:
            _c_setzen(ue("GTA läuft nicht"), "fehler")
            return
        _c_setzen(ue("Lese die Spielerliste …"))
        threading.Thread(target=ocr.starten, daemon=True).start()   # Texterkennung startet, während GTA die Liste zeigt
        bilder = []
        a0 = bild.fenster(g)
        p0 = listen_profil(a0.bgra) if a0 is not None else None
        if not (p0 and liste_offen(p0)):         # Liste schon offen -> kein Z nötig
            if not _z_druecken(g):
                _c_setzen(ue("GTA kam nicht nach vorne"), "warn")
                return
        bild1, prof1, schrift1 = _auf_liste_warten(g)
        if bild1 is not None:
            bilder.append((bild1, sum(1 for t in prof1 if t is not None)))
            if bilder[0][1] >= ZEILEN_JE_SEITE and _z_druecken(g):    # volle Seite -> es gibt wohl Seite 2
                bild2, prof2, _ = _auf_liste_warten(g, alt=schrift1)
                if bild2 is not None:
                    bilder.append((bild2, sum(1 for t in prof2 if t is not None)))
        if vorher and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
            winapi.aktivieren(vorher)            # Bilder sind da – du bekommst dein Fenster sofort zurück
        alle, seiten = [], 1
        for nr, (bgra, n) in enumerate(bilder, start=1):
            z, s_, n_ = liste_lesen(bgra, erwartet=n)
            seiten = max(seiten, n_)
            protokoll(f"Crew-Commend: Seite {s_}/{n_}: " + ", ".join(e[0] for e in z))
            alle += [e for e in z if not any(gleicher_spieler(e[0], x[0]) for x in alle)]
        if len(bilder) == 1 and seiten > 1 and _z_druecken(g):     # „(1/2)“, aber Seite 2 fehlt noch -> nachholen
            bild2, _, _ = _auf_liste_warten(g, alt=schrift1)
            if vorher and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
                winapi.aktivieren(vorher)
            if bild2 is not None:
                z, s_, n_ = liste_lesen(bild2)
                protokoll(f"Crew-Commend: Seite {s_}/{n_}: " + ", ".join(e[0] for e in z))
                alle += [e for e in z if not any(gleicher_spieler(e[0], x[0]) for x in alle)]
        if not alle:
            _c_setzen(ue("Keine Spielerliste erkannt – ist GTA Online offen?"), "warn")
            return
        eigen = eigene_zeile(alle, ich)
        if eigen and ohne_org(eigen):
            _c_setzen(ue("Du bist gerade in keiner CEO/MC – abgebrochen"), "fehler")
            return
        grp = gruppe(alle, ich)
        if grp is None:
            _c_setzen(ue("{1} steht nicht in der Liste – bist du in einer CEO/MC?", ich), "warn")
            return
        if not grp:
            _c_setzen(ue("Du bist allein in deiner CEO/MC – niemand zu commenden"), "warn")
            return
        commend_text, commend_namen = befehl(grp), list(grp)
        mehr = len(grp) - COMMEND_MAX
        _c_setzen(ue("{1} Spieler in deiner Organisation: {2}", len(grp), ", ".join(grp[:COMMEND_MAX]))
                  + (ue(" – nur die ersten {1} passen in /commend", COMMEND_MAX) if mehr > 0 else ""), "ok")
        if senden and commend_absenden:
            _c_setzen(ue("Schicke /commend für {1} Spieler …", min(len(grp), COMMEND_MAX)))
            commend_absenden(grp)
    except Exception as e:
        _c_setzen(ue("Fehler: {1}", repr(e)), "fehler")
    finally:
        commend_laeuft = False
        if vorher and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
            winapi.aktivieren(vorher)

