"""Bot-Modus (Wunsch 21.12.): für Zweit-Accounts auf ihren eigenen PCs – solange er an ist:

  - Einladungen annehmen: Rockstar-Meldung „… has invited you to play … – HOME to view“ -> Pos1 (Rockstar-Overlay),
    „Confirm“ klicken, „Join Game“ klicken. Fragt danach GTA „Are you sure you want to join a different GTA Online
    session?“ -> Enter.
  - Tot („Wasted“, „Respawning“): Linksklick spammen, bis die Figur wieder steht – spawnt schneller.
  - Job-Lobby: Solange das rote Schild leuchtet, die farbige Zeile wählen und Enter, dazu „Fortfahren“. Kein fester Ablauf:
    Was kommt und in welcher Reihenfolge, ist je nach Job und für Host und Mitspieler verschieden (31.12.).
  - Anti-AFK: spätestens alle 45 s eine Eingabe. Im freien Spiel kurz vor und zurück (W/S wie beim Cashflow),
    in Menüs/Lobbys nur die Maus ein Stück hin und her (W/S würde dort Einstellungen verstellen).

Erkannt wird alles per Texterkennung auf dem GTA-Bild. Für Eingaben kommt GTA nach vorne – auf einem Zweit-PC
sitzt ja niemand. Jeder Teil ist ein Modul und lässt sich einzeln ausschalten (1.4.3, MODULE). Was der Bot sieht und tut, steht im Protokoll; klappt die Einladung nicht, legt er ein Bild
des Overlays in data\\bot-overlay.png ab (zum Nachbessern).
"""
import re
import threading
import time

import cv2
import numpy as np

from Lib import joblobby, vision, sendkeys, gtascreen, ini, ocr, paths, steamhold, winapi, clock
from Lib.log import protokoll
from Lib.language import ue
from Module import crew, gtawindow

INI = paths.daten("hub.ini")
TAKT = 700                    # ms zwischen zwei Blicken auf GTA
AFK_ABSTAND = 45000           # ms: spätestens so oft eine Eingabe (Wunsch 21.12.)
TOT_KLICK = 140               # ms zwischen zwei Klicks beim Wiederbeleben
TOT_MAX = 15000               # ms: so lange höchstens am Stück klicken
OVERLAY_WARTEN = 9000         # ms: so lange auf „Confirm“ / „Join Game“ im Rockstar-Overlay warten
BEREIT_PAUSE = 2500           # ms: klappte es nicht, so lange warten, bevor er es nochmal versucht
BEREIT_MAX = 12000            # ms: so lange höchstens am Stück
BEREIT_WARTEN = 4000          # ms: so lange darf GTA nach Enter brauchen, bis man es sieht
AUSWAHL_WARTEN = 1500         # ms: … und nach Pfeil runter, bis die neue Auswahl zu sehen ist
AUSWAHL_RUHE = 250            # ms: erst handeln, wenn sich so lange nichts bewegt hat
BLIND_AB = 5                  # so oft hintereinander nichts gelesen -> er sagt es
NOCHMAL = 3000                # ms: steht „Confirm“ dann noch da, kam der Klick nicht an
OCR_HOEHE = 1080              # größere Bilder werden für die Texterkennung verkleinert

EINLADUNG = re.compile(r"invited\s+you\s+to\s+play|hat\s+dich.{0,40}eingeladen|l[äa]dt\s+dich.{0,30}ein", re.I)
TOT = re.compile(r"\bwasted\b|\brespawn(ing)?\b|wiedereinstieg|\bverstorben\b|wiederbeleb", re.I)
# Knopf-Beschriftungen im Rockstar-Overlay (ganze Zeile)
# Texterkennung liest die kleine Schrift manchmal falsch („Conflrm“) – darum etwas großzügig
BESTAETIGEN = re.compile(r"^\s*(con[fl1i|]{1,3}r[mn]|confirm|best[äa]tig\w*|accept|annehmen|akzeptieren)\s*$", re.I)
SPIEL_BEITRETEN = re.compile(r"^\s*(join\s+game|spiel\s+beitreten|beitreten|join)\s*$", re.I)
OVERLAY = re.compile(r"game\s+invites|spieleinladungen|pending\s+invites|offene\s+einladungen|ausstehende", re.I)
# Rückfrage des Overlays: „Join …'s Game? Joining another session will end your current session.“
RUECKFRAGE = re.compile(r"will\s+end\s+your\s+current\s+session|join\s+\S+\s*'?s\s+game|"
                        r"aktuelle\s+sitzung\s+beendet|dem\s+spiel\s+von\s+.{1,40}beitreten", re.I)   # DE: Bilder 21.12.
# Der Job läuft schon (Bild 31.12.): „Player is active on a Job. Would you like to spectate?“ – Deutsch geraten
ZUSCHAUEN = re.compile(r"like\s+to\s+spectate|(m[öo]chtest|willst)\s+du\b.{0,40}(zuschauen|zusehen|beobachten)", re.I)
# Lobby (Bilder vom 21.12.): Menüpunkt „Ready to Play“ / „Bereit zum Spielen“. Wer bereit ist, sieht ihn nicht mehr.
BEREIT = re.compile(r"^\s*(ready\s+to\s+play|bereit\s+zum\s+spielen)\s*$", re.I)
WEITER = re.compile(r"^\s*(continue|fortfahren)\s*$", re.I)
WAHL_BEDENKEN = 2000          # ms: so lange muss die grüne Zahl stehen bleiben, falls sich noch jemand umentscheidet
# Was in der farbigen Zeile steht, solange man noch dran ist („Unready“ / „Nicht bereit“ gehört nicht dazu). Nur der Anfang:
# Der Mauszeiger verdeckt manchmal das Ende.
DRAN = re.compile(r"^\W*(ready|bereit\s*z|confirm|best[äa]tig|contin|fortfa)", re.I)
# „Fortfahren“ nur, wenn es um den Job geht, und nie, wenn man damit rausgeht oder etwas kauft
JOB_FRAGE = re.compile(r"\bjob\b|spieler|player|\bbereit|\bready|lobby|starten|launch|\bteam", re.I)
NICHT_WEITER = re.compile(r"verlassen|\bleave|\bquit|beenden|\bexit|kaufen|\bbuy|purchase|l[öo]schen|delete|\d\s*[$€]|[$€]\s*\d", re.I)
# Ergebnis nach dem Job (Bild 21.12.): unten „Like ↵  Dislike ␣  No Vote Esc“ – Enter = Like, Lobby geht schneller weiter
LIKE = re.compile(r"\b(like|gef[äa]llt\s+mir)\b", re.I)
DISLIKE = re.compile(r"\b(dislike|gef[äa]llt\s+mir\s+nicht|no\s+vote|keine\s+(stimme|wertung|bewertung))\b", re.I)
# Die kleinen Wörter „Like“/„Dislike“ liest die Texterkennung oft nicht – „Nominate Job“/„Bookmark Job“ aus derselben
# Leiste dagegen sicher (DE geraten: „Job nominieren/vorschlagen“, „Lesezeichen“)
ERGEBNIS = re.compile(r"nominate\s+job|bookmark\s+job|job\s+(nominieren|vorschlagen|merken)|lesezeichen", re.I)
LIKE_PAUSE = 8000             # ms: nach „Like“ so lange nicht nochmal
MENUE = re.compile(r"\b(ready|bereit|lobby|players|spieler|launch|starten|settings|einstellungen|job|"
                   r"vote|abstimm|replay|wiederholen|continue|weiter|team)\b", re.I)

# 1.4.3 (Wunsch 26.12.: „sodass er nicht immer alles macht“): Modul -> (Name, was es macht). Alle an, bis man sie ausschaltet.
MODULE = {
    "einladung": ("Einladungen annehmen", "Nimmt Rockstar-Einladungen an und bestätigt die Rückfrage in GTA."),
    "zuschauen": ("Zuschauen", "Läuft der Job schon, schaut er zu. Ausgeschaltet lehnt er ab und bleibt im freien Modus."),
    "tot": ("Wiederbeleben", "Klickt nach dem Tod, bis die Figur wieder steht."),
    "bereit": ("Bereit machen", "Bestätigt in Job-Lobbys alles, was GTA verlangt, bis du bereit bist."),
    "like": ("Jobs liken", "Drückt nach einem Job Enter für „Gefällt mir“."),
    "wahl": ("Job mitwählen", "Stimmt nach 2 Sekunden für den Job, den die anderen gewählt haben."),
    "afk": ("Anti-AFK", "Bewegt sich mindestens alle 45 s, in Menüs nur die Maus."),
    "zurueck": ("Zurück nach Rauswurf", "Drückt „Fortfahren“, wenn GTA dich wegen Untätigkeit rauswirft."),
}
module = {k: ini.lesen(INI, "Bot", "Modul_" + k, "1") != "0" for k in MODULE}
_ART_MODUL = {"einladung": "einladung", "join": "einladung", "gta_frage": "einladung", "schlange": "einladung", "zuschauen": "einladung",
              "tot": "tot", "bereit": "bereit", "weiter": "bereit", "like": "like"}


def modul_setzen(k: str, wert: bool) -> None:
    """Gilt sofort, auch wenn der Bot läuft."""
    global _letzte_eingabe
    if k not in MODULE or module[k] == bool(wert):
        return
    module[k] = bool(wert)
    ini.schreiben(INI, "Bot", "Modul_" + k, "1" if wert else "0")
    if k == "afk" and wert:
        _letzte_eingabe = clock.jetzt()           # nicht sofort losrennen
    protokoll(f"Bot: Modul „{MODULE[k][0]}“ {'an' if wert else 'aus'}")


_lock = threading.Lock()
an = False
zustand = ""                  # was gerade los ist (für die Seite)
zaehler = {"einladungen": 0, "respawns": 0, "bereit": 0, "afk": 0}
letzte = ""                   # letzte Aktion (Text)
_letzte_eingabe = 0.0
_blind = False                # bekommt gerade nichts zu lesen
_bereit_um = 0.0
_like_um = 0.0
_wahl = (None, 0.0)           # (wo die grünen Zahlen stehen, seit wann)


def blind() -> bool:
    """An, aber er bekommt nichts zu lesen."""
    return an and _blind


def gemerkt() -> bool:
    return ini.lesen(INI, "Bot", "An", "0") == "1"


def starten(merken: bool = True) -> bool:
    global an, _letzte_eingabe
    with _lock:
        if an:
            return False
        an = True
        _letzte_eingabe = clock.jetzt()
        threading.Thread(target=_lauf, name="Bot", daemon=True).start()
    if merken:
        ini.schreiben(INI, "Bot", "An", "1")   # Zweit-PC: nach einem Neustart des Hubs geht er von selbst wieder an
    protokoll("Bot: an")
    return True


def stoppen(merken: bool = True) -> None:
    global an, zustand
    an = False
    zustand = ""
    steamhold.loslassen("bot")
    if merken:
        ini.schreiben(INI, "Bot", "An", "0")
    protokoll("Bot: aus")


def _merken(text: str, art: str = "") -> None:
    global letzte, _letzte_eingabe
    letzte = f"{time.strftime('%H:%M:%S')}  {text}"
    _letzte_eingabe = clock.jetzt()
    if art:
        zaehler[art] += 1
    protokoll("Bot: " + text)


# --- Bild + Texterkennung -------------------------------------------------------------------------------------
def _lesen(g, gross: bool = False):
    """-> (zeilen, aufnahme) – zeilen = [(text, x, y, b, h)] in Bildschirm-Koordinaten; None ohne Bild.
    gross: doppelt so groß lesen – die Knöpfe im Rockstar-Overlay („Confirm“, „Join Game“) sind klein."""
    a = vision.fenster(g)
    if a is None:
        return None
    b = a.bgra[:, :, :3]
    f = 1.0
    if gross:
        f = min(2.0, 2400 / b.shape[0])
        b = cv2.resize(b, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    elif b.shape[0] > OCR_HOEHE:
        f = OCR_HOEHE / b.shape[0]
        b = cv2.resize(b, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    z = ocr.zeilen(b.copy())
    if z is None:
        return None
    return [(t, a.x + x / f, a.y + y / f, bb / f, hh / f) for t, x, y, bb, hh in z], a


def _finden(zeilen, muster):
    for t, x, y, b, h in zeilen:
        if muster.search(t):
            return int(x + b / 2), int(y + h / 2)
    return None


def _pille(grau, ab: int, h_min: float, h_max: float):
    """Mitte der größten Knopf-Pille (breiter als hoch, gefüllt), die heller als `ab` ist – oder None."""
    maske = (grau >= ab).astype("uint8")
    konturen, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)   # nur außen: Schrift zählt mit
    beste = None
    for k in konturen:
        x, y, b, h = cv2.boundingRect(k)
        if h_min <= h <= h_max and 1.8 <= b / h <= 6 and cv2.contourArea(k) >= 0.8 * b * h:
            if beste is None or b * h > beste[2] * beste[3]:
                beste = x, y, b, h
    return beste and (beste[0] + beste[2] // 2, beste[1] + beste[3] // 2)


def _knopf(zeilen, a, frage: bool):
    """1.7.10: Knopf im Overlay an seiner Form finden – in kleinen Fenstern liest die Texterkennung „Confirm“ nicht.
    frage: die helle Pille „Join Game“ unter der Rückfrage, sonst die graue „Confirm“ rechts in der Zeile der Einladung."""
    z = next((z for z in zeilen if (RUECKFRAGE if frage else EINLADUNG).search(z[0])), None)
    if not z:
        return None
    _t, x, y, b, h = z
    x, y = x - a.x, y - a.y
    if frage:
        x0, y0, x1, y1 = x, y + h, x + 45 * h, y + 16 * h
    else:
        x0, y0, x1, y1 = x + b + h, y - 1.5 * h, a.bgra.shape[1], y + 3 * h
    x0, y0 = max(0, int(x0)), max(0, int(y0))
    feld = a.bgra[y0:max(0, int(y1)), x0:max(0, int(x1)), :3]
    if min(feld.shape[:2]) < 10:
        return None
    grau = feld.max(axis=2)
    grund = int(np.median(grau[grau.shape[0] // 2, : max(1, int(4 * h))]))
    p = _pille(grau, 190 if frage else grund + 14, 1.2 * h, 4.5 * h)
    return p and (int(a.x + x0 + p[0]), int(a.y + y0 + p[1]))


def entscheiden(zeilen, nur=None) -> tuple:
    """Was zeigt GTA? -> (art, wert): einladung / join (Punkt) / gta_frage / tot / bereit (Zeile) / "".
    nur = Module, die an sind (None = alle). Ein ausgeschaltetes verdeckt die anderen nicht: Steht eine Einladung da und
    die Figur ist tot, wird trotzdem wiederbelebt."""
    def darf(art):
        return nur is None or bool(nur.get(_ART_MODUL[art]))
    alles = " | ".join(t for t, *_ in zeilen)
    if darf("einladung") and (EINLADUNG.search(alles) or OVERLAY.search(alles) or RUECKFRAGE.search(alles)):
        return "einladung", None                    # Meldung, offenes Overlay oder seine Rückfrage
    p = _finden(zeilen, SPIEL_BEITRETEN) if darf("join") else None
    if p and re.search(r"are\s+you\s+sure|bist\s+du\s+sicher|another\s+session|andere\s+sitzung", alles, re.I):
        return "join", p
    z = next((z for z in zeilen if BEREIT.search(z[0])), None)
    if darf("schlange") and crew.warteschlange_frage(alles):          # 1.1.103: nie in eine GTA-Warteschlange (Wunsch 23.12.)
        return "schlange", None
    if darf("zuschauen") and ZUSCHAUEN.search(alles):
        return "zuschauen", None
    # GTA-Rückfrage nur ohne Lobby-Menü und nur mit „Sitzung/Session“ – Enter in einer Lobby wäre falsch
    if darf("gta_frage") and not z and crew.beitritt_frage(alles) and re.search(r"sitzung|session", alles, re.I):
        return "gta_frage", None
    if darf("tot") and TOT.search(alles):
        return "tot", None
    if darf("like") and (ERGEBNIS.search(alles) or (DISLIKE.search(alles) and any(LIKE.search(x[0]) and not DISLIKE.search(x[0])
                                                               for x in zeilen))):
        return "like", None
    if darf("bereit") and z:
        return "bereit", z
    if darf("weiter") and any(WEITER.search(x[0]) for x in zeilen) and JOB_FRAGE.search(alles) \
            and not NICHT_WEITER.search(alles):
        return "weiter", None
    return "", None


# --- Eingaben (GTA kommt dafür nach vorne) ---------------------------------------------------------------------
def _vorne(g) -> bool:
    if winapi.ist_aktiv(g):
        return True
    sendkeys.win_activate(g)
    if not sendkeys.win_wait_active(g, 4):
        return False
    clock.schlafen(400)
    return True


def _taste(name: str, halten: int = 60) -> None:
    sendkeys.send(name, False)
    clock.schlafen(halten)
    sendkeys.send(name, True)


def _klick(x: int, y: int) -> None:
    winapi.maus_bewegen(x, y)
    clock.schlafen(120)
    _taste("lbutton", 70)


# --- Abläufe ---------------------------------------------------------------------------------------------------
def _einladung(g) -> None:
    """Rockstar-Overlay: Pos1 -> „Confirm“ -> „Join Game“."""
    global zustand
    zustand = ue("Nimmt Einladung an …")
    if not _vorne(g):
        return
    r = _lesen(g)
    if not (r and OVERLAY.search(" | ".join(t for t, *_ in r[0]))):   # Overlay noch zu -> Pos1
        _taste("home")
        protokoll("Bot: Einladung gesehen – Pos1 (Rockstar-Overlay)")
    ende, schritt, letzte_zeilen, geklickt = clock.jetzt() + OVERLAY_WARTEN, "confirm", [], 0.0
    while an and clock.jetzt() < ende:
        clock.schlafen(600)
        r = _lesen(g, gross=True)
        if not r:
            continue
        zeilen, a = r
        letzte_zeilen = zeilen
        p = _finden(zeilen, SPIEL_BEITRETEN) or _knopf(zeilen, a, True)
        if p:                                       # Rückfrage „Join …'s Game?“ -> „Join Game“
            _klick(*p)
            _merken(ue("Einladung angenommen („Join Game“)"), "einladungen")
            zustand = ue("Tritt bei …")
            return
        if clock.jetzt() - geklickt >= NOCHMAL:
            gelesen = _finden(zeilen, BESTAETIGEN)
            p = gelesen or _knopf(zeilen, a, False)
            if p:
                _klick(*p)
                protokoll(f"Bot: „Confirm“ geklickt ({'gelesen' if gelesen else 'an der Form erkannt'}) – warte auf „Join Game“")
                if schritt == "confirm":            # nur einmal verlängern, sonst liefe es endlos
                    schritt, ende = "join", clock.jetzt() + OVERLAY_WARTEN
                geklickt = clock.jetzt()
    # nicht geklappt: Bild + Text fürs Nachbessern, Overlay wieder zu
    try:
        a = vision.fenster(g)
        if a is not None:
            a.speichern(paths.daten("bot-overlay.png"))
    except Exception:
        pass
    text = " | ".join(t for t, *_ in letzte_zeilen)[:300]
    protokoll(f"Bot: Einladung nicht angenommen (Schritt {schritt}) – Overlay zeigte: {text}")
    _taste("home")
    _merken(ue("Einladung: Knopf nicht gefunden – Bild in data\\bot-overlay.png"))


def _wiederbeleben(g) -> None:
    global zustand, _letzte_eingabe
    zustand = ue("Tot – klickt zum Wiedereinstieg …")
    if not _vorne(g):
        return
    _merken(ue("Tot – Linksklick bis zum Wiedereinstieg"), "respawns")
    ende, naechster_blick = clock.jetzt() + TOT_MAX, clock.jetzt() + 1500
    while an and module["tot"] and clock.jetzt() < ende:
        _taste("lbutton", 40)
        clock.schlafen(TOT_KLICK)
        if clock.jetzt() >= naechster_blick:
            naechster_blick = clock.jetzt() + 1500
            r = _lesen(g)
            if r and not TOT.search(" | ".join(t for t, *_ in r[0])):
                break
    _letzte_eingabe = clock.jetzt()


def _zeile(a, lobby) -> str:
    """Was in der farbigen Zeile steht ("" = nicht zu lesen). DRAN passt darauf, solange man noch etwas drücken muss. Wer
    bereit ist, hat dort „Nicht bereit“: Enter würde ihn wieder abmelden."""
    x0, y0, x1, y1 = lobby.feld
    zeile = cv2.copyMakeBorder(a.bgra[y0:y1, x0:x1, :3], 12, 12, 12, 12, cv2.BORDER_REPLICATE)
    f = 80 / max(1, y1 - y0)                        # kleine Schrift groß genug für die Texterkennung
    zeilen = ocr.zeilen(cv2.resize(zeile, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC))
    return max((z[0].strip() for z in zeilen or []), key=len, default="")


def _dran(a, lobby) -> bool:
    return bool(DRAN.search(_zeile(a, lobby)))


def _lobby(g):
    """-> (Text der Zeile zum Weitermachen, gewählt?, wie viele Zeilen tiefer sie steht) oder None = keine Job-Lobby."""
    a = vision.fenster(g)
    lobby = joblobby.lesen(a.bgra) if a is not None else None
    if lobby:
        return _zeile(a, lobby), lobby.an, lobby.tiefer
    r = _lesen(g)                                   # Menü sieht anders aus als bekannt: am Text versuchen
    z = next((z for z in r[0] if BEREIT.search(z[0])), None) if r else None
    return (z[0], _leuchtet(r[1], z), 1) if z else None


def _lobby_ruhig(g):
    """Wie _lobby, aber erst, wenn zweimal hintereinander dasselbe dasteht: Auf langsameren PCs zeigt GTA die Auswahl
    verspätet, dann träfe das Enter eine andere Zeile (31.12.: „Schutzweste kaufen“ steht direkt darüber)."""
    ende, lage = clock.jetzt() + AUSWAHL_WARTEN, _lobby(g)
    while an and lage and clock.jetzt() < ende:
        clock.schlafen(AUSWAHL_RUHE)
        neu = _lobby(g)
        if neu == lage:
            break
        lage = neu
    return lage


def _warte_anders(g, davor, ms: float) -> None:
    ende = clock.jetzt() + ms
    while an and clock.jetzt() < ende and _lobby(g) == davor:
        clock.schlafen(100)


def _leuchtet(a, zeile) -> bool:
    """Ist die Menüzeile viel heller hinterlegt als die darüber?"""
    _t, x, y, b, h = zeile
    x0, y0 = int(x - a.x), int(y - a.y)
    feld = lambda oben: a.bgra[max(0, oben):max(0, oben) + max(1, int(h)), max(0, x0):x0 + int(b), :3]
    hier, darueber = feld(y0), feld(int(y0 - 1.9 * h))
    return hier.size > 0 and darueber.size > 0 and float(np.median(hier)) > 1.4 * float(np.median(darueber)) + 20


def _bereit(g) -> None:
    """Job-Lobby: mit ↓ auf die Zeile zum Weitermachen und Enter, solange man noch dran ist. Klappt es nicht, liegt ein Bild
    in data\\bot-lobby.png."""
    global _bereit_um, zustand
    if clock.jetzt() - _bereit_um < BEREIT_PAUSE:
        return
    zustand = ue("Lobby – macht sich bereit")
    if not _vorne(g):
        _bereit_um = clock.jetzt()
        protokoll("Bot: Lobby – GTA ließ sich nicht nach vorne holen")
        return
    ende, gedrueckt = clock.jetzt() + BEREIT_MAX, 0
    while an and module["bereit"] and clock.jetzt() < ende:
        lage = _lobby_ruhig(g)
        if not lage or (lage[0] and not DRAN.search(lage[0])):
            if gedrueckt:
                protokoll(f"Bot: Lobby – in der Zeile steht jetzt „{lage[0]}“" if lage else "Bot: Lobby – Seite ist weg")
                _merken(ue("Lobby: bereit gemacht"), "bereit")
            return                                  # was danach kommt, sieht die Schleife beim nächsten Blick
        text, gewaehlt, tiefer = lage
        if not text:                                # gerade nicht zu lesen: nichts drücken
            clock.schlafen(200)
        elif gewaehlt:
            _taste("Enter", 80)
            gedrueckt += 1
            protokoll(f"Bot: Lobby – Enter auf „{text}“")
            _warte_anders(g, lage, BEREIT_WARTEN)   # nicht zu früh nochmal, das zweite Enter würde wieder abmelden
        else:
            protokoll(f"Bot: Lobby – „{text}“ steht {tiefer or '?'} tiefer")
            for _ in range(tiefer or 1):
                _taste("Down", 70)
                clock.schlafen(120)
            _warte_anders(g, lage, AUSWAHL_WARTEN)
    if not an or not module["bereit"]:
        return
    _bereit_um = clock.jetzt()
    try:
        a = vision.fenster(g)
        if a is not None:
            a.speichern(paths.daten("bot-lobby.png"))
    except Exception:
        pass
    protokoll("Bot: Lobby – bereit machen hat nicht geklappt (Bild in data\\bot-lobby.png)")


def _meiste(stimmen: dict) -> tuple:
    """Kachel mit den meisten Stimmen. Bei nur einer muss die Zahl nicht gelesen werden."""
    def zahl(bild):
        z = ocr.zeilen(cv2.resize(bild, None, fx=5, fy=5, interpolation=cv2.INTER_CUBIC))
        ziffern = re.sub(r"\D", "", "".join(x[0] for x in z or []))
        return int(ziffern) if ziffern else 1
    return next(iter(stimmen)) if len(stimmen) == 1 else max(sorted(stimmen), key=lambda k: zahl(stimmen[k]))


def _abstimmung(a):
    """Offene Abstimmung über den nächsten Job, bei der schon andere gestimmt haben und man selbst noch nicht."""
    w = joblobby.abstimmung(a.bgra) if a is not None else None
    return w if w and not w.selbst else None


def _waehlen(g) -> None:
    """Zur Kachel mit den meisten Stimmen und Enter. Gehandelt wird erst, wenn der weiße Rahmen zur Ruhe gekommen ist – sonst
    träfe das Enter eine andere Kachel."""
    global zustand
    zustand = ue("Stimmt für den nächsten Job")
    if not _vorne(g):
        return

    def lage():
        w = _abstimmung(vision.fenster(g))
        return w, tuple(sorted(w.stimmen)) if w else None

    ende, gedrueckt = clock.jetzt() + 12000, 0
    while an and module["wahl"] and clock.jetzt() < ende:
        w, wo = lage()
        clock.schlafen(AUSWAHL_RUHE)
        w, neu = lage()
        if neu != wo:
            continue
        if not w:
            if gedrueckt:
                _merken(ue("Für den nächsten Job gestimmt"))
            return
        spalte, zeile = _meiste(w.stimmen)
        tasten = ["Right" if spalte > 0 else "Left"] * abs(spalte) + ["Down" if zeile > 0 else "Up"] * abs(zeile)
        for name in tasten or ["Enter"]:
            _taste(name, 80 if name == "Enter" else 70)
            clock.schlafen(120)
        gedrueckt += not tasten
        bis = clock.jetzt() + (AUSWAHL_WARTEN if tasten else 2500)
        while an and clock.jetzt() < bis and lage()[1] == wo:
            clock.schlafen(100)


def _im_hintergrund() -> bool:
    from Module import cashflow
    return cashflow.modus == "controller"


def _anti_afk_hinten() -> bool:
    """Hintergrundmodus: im freien Spiel mit dem virtuellen Controller vor und zurück, GTA bleibt, wo es ist."""
    from Module import cashflow
    if cashflow.aktiv():                            # bewegt sich schon selbst
        _merken(ue("Anti-AFK (Hintergrund)"))
        return True
    if not cashflow.pad_verbinden():
        return False
    steamhold.festhalten("bot")
    cashflow.uebergeben()
    for y in (32767, -32768):
        cashflow.pad.stick(0, y, 450)
    cashflow.pad.reset()
    _merken(ue("Anti-AFK (Hintergrund)"), "afk")
    return True


def _untaetig(zeilen, a) -> bool:
    """AFK-Bildschirm: „Wegen zu langer Untätigkeit aus der Sitzung geworfen“ auf schwarzer Seite."""
    return bool(gtascreen.RAUSWURF.search(" ".join(t for t, *_ in zeilen))) \
        and float(a.bgra[::4, ::4, :3].mean()) < gtascreen.DUNKEL and not gtascreen.leiste(a.bgra)


def _zurueck_ins_spiel(g) -> None:
    """1.4.2: AFK-Bildschirm mit „Fortfahren“ bestätigen – im Hintergrundmodus mit dem Controller, ohne GTA nach vorne."""
    global zustand
    zustand = ue("Rausgeworfen – geht zurück zu GTA Online")
    from Module import cashflow
    if not winapi.ist_aktiv(g) and _im_hintergrund() and cashflow.pad_verbinden():
        steamhold.festhalten("bot")
        cashflow.uebergeben()
        cashflow.pad.tap("A", 100)
    elif _vorne(g):
        _taste("Enter", 70)
    else:
        return
    _merken(ue("Wegen Untätigkeit rausgeworfen – zurück zu GTA Online"))
    clock.schlafen(1500)


def _anti_afk(g, menue: bool) -> None:
    if not menue and not winapi.ist_aktiv(g) and _im_hintergrund() and _anti_afk_hinten():
        return
    if not _vorne(g):
        return
    if menue:                                       # Menü/Lobby: nur die Maus wackeln – verstellt nichts
        for dx in (40, -40, 25, -25):
            winapi.maus_ruck(dx, 0)
            clock.schlafen(60)
        _merken(ue("Anti-AFK (Maus)"), "afk")
    else:                                           # freies Spiel: kurz vor und zurück
        for name in ("w", "s"):
            _taste(name, 450)
            clock.schlafen(80)
        _merken(ue("Anti-AFK (W/S)"), "afk")


def _lauf() -> None:
    global zustand, _like_um, _letzte_eingabe, _blind, _bereit_um, _wahl
    platziert = blind = 0
    _blind = False
    while an:
        try:
            g = winapi.gta_fenster()
            if g and g != platziert and not winapi.minimiert(g):   # 1.3.5: einmal je GTA-Start an deinen Platz
                platziert = g
                gtawindow.platz_einnehmen(g)
            if not g:
                zustand = ue("Wartet auf GTA")
                clock.schlafen(2000)
                continue
            if winapi.minimiert(g):
                if _im_hintergrund():                  # nur sichtbar machen, nicht nach vorne holen
                    winapi.parken(g)
                else:
                    sendkeys.win_activate(g)
                clock.schlafen(1500)
            r = _lesen(g)
            if r is None:
                blind += 1
                if blind >= BLIND_AB or ocr.sprache_fehlt():
                    _blind = True
                    zustand = ue("Kann GTA nicht lesen: Texterkennung fehlt") if ocr.sprache_fehlt() else ue("Kann GTA gerade nicht lesen")
                if blind == BLIND_AB:                  # 31.12.: Er stand auf „Aktiv“ und konnte nichts lesen
                    protokoll("Bot: kann GTA nicht lesen – " + (ocr.grund() or "kein Bild vom Fenster"))
                clock.schlafen(TAKT)
                continue
            if blind >= BLIND_AB:
                protokoll("Bot: liest GTA wieder")
            blind, _blind = 0, False
            zeilen, _a = r
            alles = " | ".join(t for t, *_ in zeilen)
            art, w = entscheiden(zeilen, module)
            if module["bereit"] and art in ("", "bereit", "weiter"):
                lobby = joblobby.lesen(_a.bgra)
                if lobby:                             # das Schild kann die Texterkennung nicht lesen, das Aussehen zählt
                    art = "bereit" if _dran(_a, lobby) else ""
            w_offen = _abstimmung(_a) if not art and module["wahl"] else None
            stand = tuple(sorted(w_offen.stimmen)) if w_offen else None
            if stand != _wahl[0]:
                _wahl = stand, clock.jetzt()
            raus = _untaetig(zeilen, _a)
            if raus and module["zurueck"]:
                _zurueck_ins_spiel(g)
            elif raus:                                # Modul aus: in Ruhe lassen, W/S bringt hier nichts
                zustand = ue("Wegen Untätigkeit rausgeworfen")
                _letzte_eingabe = clock.jetzt()
            elif art == "einladung":
                _einladung(g)
            elif art == "join":                       # Rückfrage aus dem Overlay steht noch offen
                if _vorne(g):
                    _klick(*w)
                    _merken(ue("Einladung angenommen („Join Game“)"), "einladungen")
            elif art == "gta_frage":                  # GTA: „Are you sure you want to join …?“
                if _vorne(g):
                    _taste("Enter", 70)
                    _merken(ue("Beitritt in GTA bestätigt"))
            elif art == "zuschauen":                  # Job läuft schon: zuschauen oder ablehnen, sonst hinge er davor fest
                if _vorne(g):
                    _taste("Enter" if module["zuschauen"] else "Escape", 70)
                    _merken(ue("Job läuft schon – schaut zu") if module["zuschauen"] else ue("Job läuft schon – Zuschauen abgelehnt"))
                    clock.schlafen(1500)
            elif art == "schlange":                   # „Sitzung voll – Warteschlange?“ -> Nein
                if _vorne(g):
                    _taste("Escape", 70)
                    _merken(ue("Sitzung voll – Warteschlange abgelehnt"))
            elif art == "tot":
                _wiederbeleben(g)
            elif art == "bereit":
                _bereit(g)
            elif stand:
                if clock.jetzt() - _wahl[1] >= WAHL_BEDENKEN:
                    _waehlen(g)
                    _wahl = None, 0.0
            elif art == "weiter":
                if clock.jetzt() - _bereit_um >= BEREIT_PAUSE and _vorne(g):
                    _bereit_um = clock.jetzt()
                    _taste("Enter", 80)
                    _merken(ue("Lobby: Fortfahren gedrückt"))
            elif art == "like":                       # Ergebnis-Bildschirm: Enter = Like (Wunsch 21.12.)
                if clock.jetzt() - _like_um >= LIKE_PAUSE and _vorne(g):
                    _like_um = clock.jetzt()
                    _taste("Enter", 80)
                    _merken(ue("Job bewertet: Like (Enter)"))
            else:
                zustand = ue("Aktiv – wartet auf Einladungen") if module["einladung"] else \
                    ue("Aktiv") if any(module.values()) else ue("Alle Module sind aus")
            if an and module["afk"] and clock.jetzt() - _letzte_eingabe >= AFK_ABSTAND:
                _anti_afk(g, bool(MENUE.search(alles)))
        except Exception as e:                      # nie den Hub mitreißen
            protokoll(f"Bot: Fehler {e!r}")
            clock.schlafen(2000)
        clock.schlafen(TAKT)
    zustand = ""
