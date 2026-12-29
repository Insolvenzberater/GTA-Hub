"""Crew (Wunsch 12.12.): Crew-Lobby über die GTA-Einladung im Discord-Kanal beitreten.

Keine Discord-Schnittstelle (Bot bräuchte Server-Admin, ein Programm mit deinem Konto verstößt gegen
die Discord-Regeln, die lokale RPC-Schnittstelle gibt Nachrichten nicht heraus). Stattdessen bedient der
Hub Discord wie du – seit 19.12. nur noch unsichtbar:
1. 1.1.67 (Wunsch 22.12.: Browser-Beitritt „auf Eis“, „über Discord wenigstens sehr clean“): Er drückt „Beitreten“
   in der Discord-App, über die Bedienungshilfe direkt am Knopf (_in_der_app) – ohne Bilderkennung und Maus. Zeigt die
   App den Crew-Kanal schon, rührt sich kein Fenster; sonst wechselt sie kurz (unsichtbar) dorthin und zurück.
   Die alte Bilderkennung (_gezielt) ist nur noch der Rückfall.
2. Der Weg über den versteckten Browser (_im_browser_beitreten) ruht: Discord gibt den Knopf dort nur manchmal frei.
3. Danach bestätigt er die Beitrittsfrage in GTA. Findet er keinen Knopf, klickt er nichts.
"""
import os
import random
import re
import threading
import time

from Lib import vision, gta, gtascreen, ini, ocr, paths, winapi, clock
from Lib.log import protokoll
from Lib.hubkeys import mit_tasten
from Lib.language import ue

INI = paths.daten("hub.ini")
DISCORD_EXE = ("discord.exe", "discordptb.exe", "discordcanary.exe")
LINK_MUSTER = re.compile(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)(?:/(\d+))?", re.IGNORECASE)

ZURUECK_NACH = 800        # nach dem Klick: so lange warten, dann Alt+← (zurück zum vorigen Kanal)
GTA_WARTEN = 15000        # 1.1.33/1.1.102: so lange nach dem Klick auf Frage / Ladeanzeige / Fehler in GTA warten
# 1.1.65 (Wunsch 22.12.): Kam der Klick im versteckten Browser sicher an, klappt es auch in GTA – Discord und GTA sind
# verbunden. Höchstens 10 s später kommt in GTA die Frage (in einer Sitzung) oder „GTA Online wird betreten“
# (Hauptmenü); ist GTA zu, kommt gar nichts. Darum zählt der Knopf im Browser: weg = angenommen.
GTA_WARTEN_BROWSER = 20000   # so lange auf Frage / Ladeanzeige warten, danach zählt „angenommen“
KNOPF_WARTEN = 30000         # 1.1.66: Einladung da, aber noch kein „Beitreten“ -> so lange in Sicht halten (gemessen: 10–35 s)
KNOPF_WARTEN_ZU = 15000      # … wenn alle „abgelaufen“ zeigen (stimmt meistens, manchmal kennt Discord den Stand nur noch nicht)
KNOPF_TAKT = 700             # so oft nachsehen, ob der Knopf weg ist (zweimal hintereinander = angenommen)
KNOPF_NEU_AB = 4000          # Knopf so lange nach dem Klick noch da -> einmal neu drücken (Mausklick)
GTA_TAKT = 350            # so oft liest er GTA (ein Lesen dauert selbst ~0,1–0,3 s)
GTA_NACHSEHEN = 240000    # 1.1.33: nach „lädt“ so lange im Hintergrund auf eine GTA-Fehlermeldung achten
                          # 1.1.37: und darauf, dass die Ladeanzeige weg ist (dann „angekommen“ statt „betritt …“)
GTA_NACHSEHEN_TAKT = 1500
GTA_NACH_ANKUNFT = 45000  # 1.1.102: „Sitzung voll – Warteschlange?“ kommt erst, wenn die Ladeanzeige schon weg ist
GTA_NACHSEHEN_START = 480000   # 1.1.65: GTA war zu – Start bis in die Lobby dauert Minuten
WARTEN_MAX = 3            # 1.1.66: bei so vielen Einladungen (neueste zuerst) auf den Knopf warten
VERSUCHE_MAX = 5          # 1.1.28: so viele Einladungen (neueste zuerst) probiert er in der App
UNVERAENDERT_MS = 5000    # 1.1.33: zeigt GTA so lange nach dem Klick nichts davon, wird einmal neu geklickt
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
GEZIELT_SUCHEN = 8000     # so lange sucht er an der Nachricht nach „Beitreten“ (Discord springt hin und lädt)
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
    paths.daten_anlegen()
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
    paths.daten_anlegen()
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
    paths.daten_anlegen()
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
               "spielstarten": "beendet", "launchgame": "beendet", "play": "beendet", "spielen": "beendet"}


def einladung_finden(zeilen: list):
    """OCR-Zeilen -> (art, Mitte) des untersten Einladungs-Knopfs oder None.
    art: „beitreten“ (klicken) / „drin“ (Beigetreten – schon in der Lobby) / „beendet“ (Spiel starten – die Lobby
    gibt es nicht mehr). Nur Zeilen, die NUR aus dem Knopftext bestehen (nicht „… beitreten …“ in einer Nachricht)."""
    treffer = [(KNOPF_ARTEN[k], (x + b / 2, y + h / 2)) for t, x, y, b, h in zeilen
               if (k := re.sub(r"[^a-zäöü]", "", t.lower())) in KNOPF_ARTEN]
    return max(treffer, key=lambda e: e[1][1]) if treffer else None


# Text auf der Karte selbst (Discord-App, 19.12.): steht statt eines Knopfs da
KARTEN_TEXT = ((re.compile(r"einladung\s+ist\s+abgelaufen|invite\s+(?:has\s+)?expired", re.IGNORECASE), "abgelaufen"),
               (re.compile(r"spiel\s+ist\s+beendet|neues\s+spiel\s+starten|game\s+has\s+ended", re.IGNORECASE), "beendet"))


# 1.1.30: fremde Karten mit „Beitreten“ (Spotify-Mithören o. Ä.) – deren Knopf nie klicken
FREMD = re.compile(r"spotify|mith[öo]ren|listen\s*along|zuh[öo]rer|listener|youtube|gemeinsam\s+(?:ansehen|anschauen)"
                   r"|watch\s+together|crunchyroll|twitch", re.IGNORECASE)


GTA_KARTE = re.compile(r"spieleinladung|game\s+invite|grand\s+theft|\bgta\b|\d+\s*/\s*\d+\s*(?:spieler|players)",
                       re.IGNORECASE)


def _fremd(zeilen: list, x: float, y: float, b: float, h: float) -> bool:
    """Gehört der Knopf zu einer fremden Karte? Spotify-/Mithören-Text knapp darunter („Spotify wird nicht erkannt“)
    oder darüber (bis ~200 px) – darüber nur, wenn zwischen ihm und dem Knopf kein GTA-Kartentext steht
    (sonst wäre es eine Nachricht über einer echten GTA-Einladung)."""
    nah = [(y2, t2) for t2, x2, y2, b2, h2 in zeilen if x2 < x + b + 300 and x2 + b2 > x - 120]
    if any(FREMD.search(t2) for y2, t2 in nah if y + h <= y2 <= y + h + 50):
        return True
    for y2, t2 in sorted((e for e in nah if y - 200 <= e[0] < y), reverse=True):   # vom Knopf nach oben
        if GTA_KARTE.search(t2):
            return False
        if FREMD.search(t2):
            return True
    return False


def einladung_zustand(zeilen: list):
    """OCR-Zeilen der Discord-App -> (art, Mitte) der UNTERSTEN Einladungskarte oder None.
    art: beitreten / drin (Beigetreten) / beendet (Spiel starten) / abgelaufen. Knöpfe zählen nur, wenn die Zeile
    genau der Knopftext ist; „Beitreten“ und „Beigetreten“ sind verschiedene Wörter (exakter Vergleich)."""
    treffer = []
    for t, x, y, b, h in zeilen:
        k = re.sub(r"[^a-zäöü]", "", t.lower())
        if k in KNOPF_ARTEN:
            if not _fremd(zeilen, x, y, b, h):           # 1.1.30: Spotify & Co. nicht mitzählen
                treffer.append((KNOPF_ARTEN[k], (x + b / 2, y + h / 2)))
            continue
        for muster, art in KARTEN_TEXT:
            if muster.search(t):
                treffer.append((art, (x + b / 2, y + h / 2)))
                break
    if not treffer:
        return None
    unten = max(treffer, key=lambda e: e[1][1])
    # 1.1.28: dazu die unterste OFFENE Karte („Beitreten“) darüber – falls die neueste kaputt/beendet ist
    offen = [e for e in treffer if e[0] == "beitreten"]
    return unten[0], unten[1], (max(offen, key=lambda e: e[1][1])[1] if offen else None)


# 1.1.33 (Wunsch 21.12.: „schnell wissen, was abgeht“): GTA-Fehlermeldungen beim Beitreten und die Ladeanzeige
# unten rechts („GTA Online wird betreten“) – vorher sah der Hub nur die Bildmitte und wartete bis zu 3 Minuten.
GTA_FEHLER = re.compile(r"nicht\s+mehr\s+verf[üu]gbar|nicht\s+verf[üu]gbar|no\s+longer\s+available|unavailable|"
                        r"zeit[üu]berschreitung|timed?\s*out|fehlgeschlagen|\bfailed|konnte\s+nicht|could\s+not|"
                        r"unable\s+to|kein[e]?\s+verbindung|ist\s+voll|is\s+full|\bfehler\b|\berror\b|abgelehnt|"
                        r"declined|nicht\s+beitreten|cannot\s+join|can.t\s+join|aus\s+der\s+sitzung\s+entfernt|"
                        r"removed\s+from|kicked", re.IGNORECASE)
GTA_LAEDT = re.compile(r"wird\s+betreten|betritt\s+gta|joining|beitritt\s+l[äa]uft|wird\s+beigetreten|"
                       r"sitzung\s+wird|session\s+wird|loading|l[äa]dt\b|wird\s+geladen|transition|"
                       r"entering\s+gta|lade\s+gta", re.IGNORECASE)


GTA_BETRITT = re.compile(r"wird\s+betreten|betritt\s+gta|wird\s+beigetreten|\bjoining\b|entering\s+gta", re.IGNORECASE)   # unten rechts
GTA_HOLT = re.compile(r"werden\s+abgerufen|details\s+der\s+gta|retrieving", re.IGNORECASE)   # GTA hat den Klick und arbeitet


def warteschlange_frage(t: str) -> bool:
    """1.1.102 (Bild 23.12.): „Die Sitzung … ist gegenwärtig voll mit Spielern. Willst du einer Warteschlange beitreten?“
    Streng, denn darauf folgt Esc: „voll“ UND die Frage selbst müssen dastehen. Ein Lobby-Menü, in dem irgendwo
    „Warteschlange“ steht, „Warteschlange verlassen?“ und Fehlermeldungen zählen nicht."""
    t = re.sub(r"[\s|]+", " ", (t or "").lower())
    if not re.search(r"\bvoll\b|\bfull\b", t):
        return False
    return bool(re.search(r"(willst|m[öo]chtest) du (dich )?(in )?(einer|der|eine|die) warteschlange (beitreten|einreihen)", t)
                or re.search(r"(want|like) to (join|enter) (a|the) queue", t))


def beitritt_frage(t: str) -> bool:
    """OCR-Text aus GTA -> True, wenn es die Frage „… beitreten?“ nach dem Klick auf die Einladung ist.
    Vorsichtig: Enter nur, wenn „beitreten“, ein Wort zur Sitzung/Einladung UND eine Frage dasteht – und keine
    Fehlermeldung („Die Sitzung, der du beitreten wolltest, ist nicht mehr verfügbar“ hat auch „beitreten“)."""
    if warteschlange_frage(t):
        return False                             # 1.1.103: nie der Warteschlange beitreten (Wunsch 23.12.)
    t = (t or "").lower()
    if not re.search(r"beitreten|beizutreten|\bjoin", t):
        return False
    if not re.search(r"sitzung|einladung|lobby|session|invite|spieler|spiel\b", t):
        return False
    if GTA_FEHLER.search(t):
        return False
    return bool(re.search(r"sicher|willst|m[öo]chtest|are\s+you\s+sure|want\s+to|\?", t))


def _spaete_frage(t: str) -> bool:
    """Im Hintergrund wird Enter nur bei einer eindeutigen GTA-Frage gedrückt – man spielt vielleicht schon."""
    return beitritt_frage(t) and bool(re.search(r"bist\s+du\s+sicher|are\s+you\s+sure", t, re.I))


def gta_fehler(t: str) -> bool:
    """1.1.33: GTA zeigt eine Fehlermeldung zum Beitreten (Sitzung weg, voll, Zeitüberschreitung …)."""
    return bool(t) and not beitritt_frage(t) and not warteschlange_frage(t) and bool(GTA_FEHLER.search(t))


def gta_laedt(t: str) -> bool:
    """1.1.33: GTA lädt gerade (Ladeanzeige unten rechts, z. B. „GTA Online wird betreten“)."""
    return bool(t) and bool(GTA_LAEDT.search(t))


beitreten_rueckmeldung = None   # vom Hub gesetzt: (ok, titel, text) -> Ton + Karte über GTA (Wunsch 21.12.)
_ergebnis = None                # (ok, titel, text) des letzten Beitreten-Laufs

# 1.1.36 (Wunsch 21.12.): Keine Einladung im Kanal -> anbieten, im Chat höflich nach einer zu fragen – die Mods sind
# fast immer da und posten dann meist eine. In GTA: F10 nochmal = fragen. Per Knopf im Hub: Ja/Nein-Frage.
# Englisch, weil der Server international ist. Höchstens alle FRAGE_PAUSE, damit es nie nach Spam aussieht.
# 1.2.4 (Wunsch 24.12.): zehn Fassungen, damit es nicht jedes Mal gleich klingt. FRAGE_TEXT ist immer die, die gerade
# angeboten, gezeigt und gesendet wird – neu gewählt wird nur in frage_waehlen(), bevor der Hub das Fragen anbietet.
# In jeder steht „crew lobby“ (Wunsch 24.12.) – „need an invite“ allein könnte auch ein Job sein.
FRAGEN = ("Can someone post an invite to the crew lobby please?",
          "Could anyone drop a crew lobby invite please?",
          "Hey, can I get an invite to the crew lobby?",
          "Anyone up for posting a crew lobby invite?",
          "Is the crew lobby up? An invite would be great",
          "Trying to join the crew lobby, could someone send an invite?",
          "Can I hop into the crew lobby? Need an invite please",
          "Mind posting an invite for the current crew lobby?",
          "Any chance for a fresh crew lobby invite? Thanks!",
          "Would love to join the crew lobby, invite please?")
FRAGE_TEXT = FRAGEN[0]
FRAGE_ZEIT = 10000              # ms: so lange heißt F10 nach „Keine Einladung“ „im Chat fragen“ (Ring auf der Karte)
FRAGE_PAUSE = 180000            # ms: frühestens dann wieder fragen
EINLADUNG_WARTEN = 300000       # ms: nach dem Fragen so lange auf eine neue Einladung im Spiegel achten
chat_senden = None              # vom Kanal-Spiegel gesetzt: (text) -> bool (im Hintergrund in den Kanal)
chat_frei = None                # vom Kanal-Spiegel gesetzt: () -> bool (sendet gerade nichts)
standbild_zeigen = None         # vom Hub gesetzt: (Aufnahme, Fenster darüber) -> True, sobald das Standbild zu sehen ist (1.1.68)
standbild_weg = lambda: None
STANDBILD_NACH = 120            # ms
chat_ruht = lambda: False       # vom Kanal-Spiegel gesetzt: Chat pausiert, weil GTA zu ist
chat_an = lambda: True          # vom Kanal-Spiegel gesetzt: ist der Chat eingeschaltet?
chat_wecken = lambda: None      # vom Kanal-Spiegel gesetzt: ruhenden Chat aufwecken (zum Fragen nach einer Einladung)
app_leser = None                # vom Kanal-Spiegel gesetzt: eigener Leser (Bedienungshilfen) für die Discord-App (1.1.67)
app_texte = None                # … () -> Textbausteine der Nachrichten-Zeilen
app_art = None                  # … (zeile) -> Art der GTA-Einladung oder ""
APP_NACHRICHTEN = 200           # so viele Nachrichten liest er in der App
APP_SPRUENGE = 3                # an so vielen gemerkten Einladungen sieht er in der App nach, wenn unten keine offene steht
APP_TAKT = 200                  # ms zwischen zwei Blicken in die App
APP_WECHSEL = 2000              # ms: so lange darf der Wechsel über die Seitenleiste dauern, sonst über den Link
APP_RUHE = 2500                 # ms: keine offene Einladung zu sehen -> so lange darf Discord noch laden
# 1.5.3 (27.12.: „awkward, wenn er nach einer Einladung fragt, obwohl 3 s entfernt eine ist“)
APP_KARTE_LAEDT = 7000          # ms: eine bekannte Einladung ist geladen, ihre Karte zeigt aber noch keinen Stand -> so lange warten
APP_KNOPF_WARTEN = 5000         # ms: „Beitreten“ gesehen, beim Drücken aber gerade nicht da (Discord zeichnet neu) -> so lange nochmal
APP_NACH_KLICK = 1500           # ms: so lange schaut er nach dem Druck, ob der Knopf weg ist
sucht_im_chat = False           # GTA ist zu: der Chat wacht gerade auf und wird durchsucht
bekannte_einladungen = lambda: []   # vom Kanal-Spiegel gesetzt: Nummern aller Einladungen im gemerkten Chat-Verlauf
einladung_alt = lambda nid: False   # vom Kanal-Spiegel gesetzt: so alt, dass sie sicher abgelaufen ist
browser_beitreten = None        # vom Kanal-Spiegel gesetzt: (nachricht_id) -> "geklickt"/"drin"/… (1.1.44)
beitreten_stand = None          # vom Kanal-Spiegel gesetzt: (nachricht_id) -> steht der Knopf noch da? (1.1.65)
knopf_warten = None             # vom Kanal-Spiegel gesetzt: ([nachricht_id], ms) -> nachricht_id mit Knopf oder "" (1.1.66)
browser_frisch = lambda: 0.0    # vom Kanal-Spiegel gesetzt: ms, in denen „abgelaufen“ nach dem Start noch falsch sein kann
# 1.1.103 (Wunsch 23.12.: „bei Warteschlange einfach Nein drücken und solange Ladeschnecke, bis weniger als 30 Personen in
# der Lobby sind … dann wieder beitreten versuchen … F10 nochmal zum Abbrechen“)
PLATZ_UNTER = 30                # ab weniger Spielern an der Einladung wird es neu versucht (Discord zählt bis 32)
PLATZ_TAKT = 1500               # ms: so oft auf die Spielerzahl schauen (der Spiegel liest sie ohnehin laufend)
PLATZ_SOFORT = 5000             # ms nach dem Ablehnen: frühestens dann, wenn die Zahl zwischendurch 30 oder mehr war
PLATZ_PAUSEN = (15000, 30000, 60000)   # … sonst (GTA sagt „voll“, Discord zeigt weniger als 30) immer etwas länger
PLATZ_FEHLVERSUCHE = 3          # so oft darf ein neuer Versuch anders scheitern, dann wird es gemeldet
PLATZ_GTA_WEG = 10000           # ms ohne GTA-Fenster -> aufhören (sonst würde Discord GTA neu starten)
PLATZ_DRIN = 20000              # ms: so lange „Beigetreten“ an der Einladung -> du bist schon drin
HAENGT_MAX = 120000             # ms: so lange auf Discord warten, wenn es dich noch für „Beigetreten“ hält (25.12.)
SCHLANGE_ESC_MAX = 3
lobby_stand = None              # vom Kanal-Spiegel gesetzt: () -> (offen/drin, Spieler, höchstens) der neuesten Einladung oder None
platz_wartet = None             # vom Hub gesetzt: () -> Karte mit Ladeschnecke zeigen
platz_frei = None               # vom Hub gesetzt: () -> Ton + neuer Versuch (nur, wenn gerade nichts anderes läuft)
wartet_auf_platz = False
platz_titel = platz_status = ""   # Überschrift der Karte / Stand auf der Crew-Seite
_haengt, _haengt_bis = False, 0.0  # Discord sagt „Beigetreten“, GTA zeigt eine andere Sitzung -> warten bis dahin
_drin_stand = None              # (art, Spieler, höchstens) der Einladung, an der „Beigetreten“ steht
platz_text = ""                 # zweite Zeile der Karte
_platz_nr = _ablehnungen = _fehlversuche = 0
_voll = _auto = False           # dieser Lauf: Warteschlange abgelehnt / vom Hub selbst gestartet
einladung_fragen = None         # vom Hub gesetzt: () -> Ja/Nein-Frage im Hub (Beitreten per Knopf)
frage_bis = 0.0                 # bis dahin: F10 = im Chat fragen
gefragt_um = 0.0                # zuletzt im Chat gefragt
_aus_gta = False                # dieser Lauf kam über F10 (sonst über den Knopf im Hub)


def frage_offen() -> bool:
    return clock.jetzt() < frage_bis


def schon_gefragt() -> bool:
    return bool(gefragt_um) and clock.jetzt() - gefragt_um < FRAGE_PAUSE


def frage_ablaufen(marke: float) -> None:
    """1.1.44 (Wunsch 21.12.): Ring auf der Karte ist abgelaufen, F10 kam nicht -> Lobby-Beitritt abbrechen."""
    global frage_bis
    if not marke or frage_bis != marke or laeuft:
        return                                   # inzwischen gefragt oder neu gestartet
    frage_bis = 0.0
    protokoll("Crew: F10 kam nicht nochmal – Lobby-Beitritt abgebrochen")
    _setzen(ue("Lobby-Beitritt abgebrochen – keine Einladung im Kanal"), "warn")


def fragen_moeglich() -> bool:
    """1.1.44: Jetzt im Chat fragen ginge (vor der Animation prüfen, damit sie nie umsonst läuft)."""
    return not schon_gefragt() and chat_senden is not None and not laeuft and (chat_frei is None or chat_frei())


def frage_waehlen() -> str:
    """Zufällig eine Fassung, nie die zuletzt gesendete (auch nicht nach einem Neustart)."""
    global FRAGE_TEXT
    zuletzt = ini.lesen(INI, "Crew", "LetzteFrage", "")
    FRAGE_TEXT = random.choice([f for f in FRAGEN if f != zuletzt])
    return FRAGE_TEXT


def einladung_erfragen() -> bool:
    """Im Crew-Kanal höflich um eine Einladung zur aktuellen Sitzung bitten. False = schon gefragt / ging nicht."""
    global frage_bis, gefragt_um
    frage_bis = 0.0
    if schon_gefragt() or chat_senden is None or laeuft:
        return False
    if not chat_senden(FRAGE_TEXT):
        protokoll("Crew: im Chat fragen ging gerade nicht (Spiegel sendet schon oder ist aus)")
        return False
    gefragt_um = clock.jetzt()
    try:
        ini.schreiben(INI, "Crew", "LetzteFrage", FRAGE_TEXT)
    except OSError:
        pass                                     # nur fürs Abwechseln – gefragt ist schon
    protokoll(f"Crew: im Chat höflich nach einer Einladung gefragt („{FRAGE_TEXT}“)")
    return True


def _setzen(text: str, art: str = "info", kurz=None) -> None:
    """kurz = (Titel, Text) für die Karte über GTA, wenn das das Ende des Beitretens ist."""
    global meldung, meldung_art, _ergebnis
    meldung, meldung_art = text, art
    protokoll("Crew: " + text)
    if kurz is not None:
        _ergebnis = (art == "ok", kurz[0], kurz[1])


def abbrechen() -> None:
    global _abbruch
    _abbruch = True


def beitreten(aus_gta: bool = False, auto: bool = False) -> bool:
    """Im Hintergrund starten. False = läuft schon / geht gerade nicht (Grund in meldung).
    aus_gta: über F10 in GTA (dann heißt „Keine Einladung“: F10 nochmal = im Chat fragen).
    auto (1.1.103): neuer Versuch, weil in der vollen Lobby ein Platz frei ist."""
    global laeuft, _abbruch, _aus_gta, frage_bis, wartet_auf_platz, _platz_nr, _ablehnungen, _fehlversuche, _voll, _auto, _haengt, _haengt_bis
    with _lock:
        if laeuft:
            return False
        if auto and not wartet_auf_platz:
            return False                         # gerade abgebrochen
        laeuft, _abbruch, _aus_gta, frage_bis = True, False, bool(aus_gta), 0.0
        wartet_auf_platz, _platz_nr, _voll, _auto = False, _platz_nr + 1, False, bool(auto)
        _haengt = False
        if not auto:
            _haengt_bis = 0.0
            _ablehnungen = _fehlversuche = 0
    ocr.nochmal()
    threading.Thread(target=ocr.starten, daemon=True).start()    # startet, während er die Einladung sucht
    threading.Thread(target=_beitreten, daemon=True, name="Crew-Beitreten").start()
    return True


def platz_abbrechen() -> None:
    """F10 / Knopf, während auf einen Platz gewartet wird: aufhören. Das nächste F10 fängt ganz normal neu an."""
    global wartet_auf_platz, _platz_nr
    with _lock:
        if not wartet_auf_platz:
            return
        wartet_auf_platz, _platz_nr = False, _platz_nr + 1
    _platz_ende(ue("Warten abgebrochen"), mit_tasten(ue("F10 startet einen neuen Versuch")), "warn")


def _platz_ende(titel: str, text: str, art: str) -> None:
    _setzen(f"{titel} – {text}", art)
    if beitreten_rueckmeldung:
        try:
            beitreten_rueckmeldung(art == "ok", titel, text)
        except Exception as e:
            protokoll(f"Crew: Rückmeldung ging nicht ({e!r})")


def _platz_lesen():
    """(art, spieler, höchstens) der neuesten offenen Einladung oder None. Spiegel zuerst; ist er aus, die Discord-App –
    aber nur, wenn sie den Crew-Kanal ohnehin gerade zeigt (nichts anfassen)."""
    try:
        r = lobby_stand() if lobby_stand is not None else None
        if r is not None or (chat_an() and lobby_stand is not None):
            return r
        h = discord_fenster()
        if not h or winapi.minimiert(h) or app_leser is None:
            return None
        d = _app_lesen(h)
        return stand_aus(d["nachrichten"], app_art) if d and d.get("kanal_id") == _kid(link()) else None
    except Exception as e:
        protokoll(f"Crew: Spielerzahl lesen ging nicht ({e!r})")
        return None


def _haengt_lesen():
    """Stand der neuesten Einladung, wenn Discord hinterherhängt: die App zählt; zeigt sie den Kanal gerade nicht, der Spiegel."""
    try:
        h = discord_fenster()
        if h and not winapi.minimiert(h) and app_leser is not None:
            d = _app_lesen(h)
            if d and d.get("kanal_id") == _kid(link()):
                return stand_aus(d["nachrichten"], app_art)
    except Exception as e:
        protokoll(f"Crew: Stand in Discord lesen ging nicht ({e!r})")
    return _platz_lesen()


def stand_aus(nachrichten: list, art_von):
    """Neueste offene (oder schon beigetretene) GTA-Einladung -> (art, spieler, höchstens); ohne Zahl (art, None, None)."""
    for n in sorted(nachrichten, key=lambda n: int(n["id"]) if str(n["id"]).isdigit() else 0, reverse=True):
        for z in n.get("text") or ():
            art = art_von(z)
            if art in ("beitreten", "drin"):
                m = re.search(r"(\d+)\s*/\s*(\d+)", z)
                return (art, int(m.group(1)), int(m.group(2))) if m else (art, None, None)
    return None


def _auf_platz_warten() -> None:
    """1.1.103: Warteschlange ist abgelehnt -> auf die Spielerzahl der Einladung achten, bis weniger als PLATZ_UNTER drin
    sind, dann über den Hub (Ton) neu beitreten. Läuft, bis es klappt oder F10 / „Abbrechen“ kommt. Der Hub bleibt
    solange frei (Chat, Commend …), denn „laeuft“ ist dabei aus."""
    global wartet_auf_platz, _platz_nr, platz_text, platz_titel, platz_status, _ablehnungen, _haengt_bis
    haengt = _haengt                             # 25.12.: nicht voll – Discord gibt den Knopf noch nicht frei
    with _lock:
        _platz_nr += 1
        nr, wartet_auf_platz = _platz_nr, True
        _ablehnungen += 0 if haengt else 1
    pause = PLATZ_PAUSEN[max(1, min(_ablehnungen, len(PLATZ_PAUSEN))) - 1]
    if haengt:
        platz_titel, platz_status = ue("Discord ist noch nicht so weit"), ue("● Wartet auf Discord …")
        platz_text = mit_tasten(ue("Warte, bis „Beitreten“ frei wird – F10 bricht ab"))
        _setzen(ue("Discord hält dich noch für beigetreten – warte, bis „Beitreten“ frei wird"))
    else:
        _haengt_bis = 0.0
        platz_titel, platz_status = ue("Sitzung ist voll"), ue("● Wartet auf einen Platz …")
        platz_text = mit_tasten(ue("Warte auf einen Platz – F10 bricht ab"))
        _setzen(ue("Sitzung ist voll – warte, bis weniger als {1} Spieler drin sind", PLATZ_UNTER))

    def fertig(titel: str, text: str, art: str) -> None:
        global wartet_auf_platz, _platz_nr
        with _lock:
            if nr != _platz_nr:
                return
            wartet_auf_platz, _platz_nr = False, _platz_nr + 1
        _platz_ende(titel, text, art)

    def lauf():
        global platz_text
        while laeuft and nr == _platz_nr:        # der Beitreten-Lauf räumt noch auf
            time.sleep(0.02)
        start = da = clock.jetzt()
        drin_seit, war_voll, letzte = 0.0, False, None
        while nr == _platz_nr:
            jetzt = clock.jetzt()
            if gta.gta_da():
                da = jetzt
            elif jetzt - da > PLATZ_GTA_WEG:
                fertig(ue("Warten beendet"), ue("GTA ist zu"), "warn")
                return
            st = _haengt_lesen() if haengt else _platz_lesen()
            art, n, hoch = st or ("", None, None)
            if st != letzte:
                letzte = st
                protokoll("Crew: warte auf Platz – " + (f"{n}/{hoch} Spieler" if n is not None else "Spielerzahl nicht zu sehen")
                          + (f", Discord sagt {art or 'nichts'}" if haengt else ""))
            if haengt:
                if jetzt >= _haengt_bis:
                    fertig(ue("Discord zeigt weiter „Beigetreten“"), mit_tasten(ue("Lass dich in GTA einladen oder drück später nochmal F10")), "warn")
                    return
                if art == "beitreten" and platz_frei is not None and nr == _platz_nr:
                    platz_frei()
                clock.schlafen(PLATZ_TAKT)
                continue
            drin_seit = (drin_seit or jetzt) if art == "drin" else 0.0
            if drin_seit and jetzt - drin_seit >= PLATZ_DRIN:
                fertig(ue("Schon in der Lobby"), ue("„Beigetreten“ – du bist schon drin"), "ok")
                return
            if n is None and jetzt - start < 6000:
                pass                             # der Spiegel liest gleich
            elif n is None:
                platz_text = mit_tasten(ue("Spielerzahl nicht zu sehen – F10 bricht ab")) if st else mit_tasten(ue("Warte auf eine offene Einladung – F10 bricht ab"))
            elif n >= PLATZ_UNTER:
                war_voll = True
                platz_text = mit_tasten(ue("{1}/{2} Spieler drin – F10 bricht ab", n, hoch))
            elif jetzt - start < (PLATZ_SOFORT if war_voll else pause):
                platz_text = ue("{1}/{2} Spieler – gleich neuer Versuch", n, hoch)
            elif art == "beitreten":
                platz_text = ue("{1}/{2} Spieler – trete bei …", n, hoch)
                if platz_frei is not None and nr == _platz_nr:
                    platz_frei()                 # startet neu oder lässt es (Chat-Eingabe offen, Cashflow …) – dann gleich nochmal
            clock.schlafen(PLATZ_TAKT)
    threading.Thread(target=lauf, daemon=True, name="Crew-Platz").start()
    if platz_wartet is not None:
        try:
            platz_wartet()
        except Exception as e:
            protokoll(f"Crew: Warte-Karte ging nicht ({e!r})")


def _warte(ms: float) -> bool:
    """Wartet, bricht bei „Abbrechen“ ab. False = abgebrochen."""
    ende = clock.jetzt() + ms
    while clock.jetzt() < ende:
        if _abbruch:
            return False
        clock.schlafen(min(100, ende - clock.jetzt()))
    return not _abbruch


def _aufnahme(h):
    """Discord-Bild (PrintWindow, geht im Hintergrund) + Lage (x, y, b, h) des Innenbereichs auf dem Bildschirm."""
    r = winapi.innen_rechteck(h)
    if not r or r[2] < 50 or r[3] < 50:
        return None, None
    a = vision.fenster(h)
    return (a.bgra[:, :, :3].copy() if a is not None else None), r


def _im_browser_beitreten(vorher) -> str:
    """RUHT seit 1.1.67 (Wunsch 22.12.: „Browser-Beitritt erstmal auf Eis“) – niemand ruft das auf. Beitritt komplett
    im versteckten Browser; Discord gibt den Knopf dort nur manchmal frei. -> "gta"/"hub"/"" = Fragen anbieten."""
    fragen = ""
    if not browser_einladung:
        _setzen(ue("Kanal-Spiegel fehlt – Crew-Lobby beitreten geht nur über den Spiegel"), "fehler",
                (ue("Nicht beigetreten"), ue("Kanal-Spiegel fehlt")))
        return ""
    _setzen(ue("Suche die neueste Einladung im Chat …"))
    b = browser_einladung()
    if _abbruch:
        _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
        return ""
    if b is None:
        _setzen(ue("Kanal-Spiegel ist nicht bereit – „Spiegeln“ mit Quelle Browser einschalten (ggf. anmelden) "
                   "und nochmal versuchen"), "warn", (ue("Nicht beigetreten"), ue("Kanal-Spiegel ist nicht bereit")))
        return ""
    art, nid, kid, liste = b
    if not art and not _abbruch:
        # 1.1.44 (Wunsch 21.12.: „zuverlässig finden“): vor „keine Einladung“ einmal nachlesen – frisch geladene
        # Karten sind manchmal erst beim zweiten Blick fertig
        protokoll("Crew: keine Einladung gefunden – lese zur Sicherheit noch einmal")
        b2 = browser_einladung()
        if b2 and b2[0]:
            art, nid, kid, liste = b2
    if not art:
        if schon_gefragt():
            _setzen(ue("Keine Einladung im Kanal – schon im Chat gefragt, warte auf eine"), "warn",
                    (ue("Noch keine Einladung"), ue("Schon im Chat gefragt – kommt eine, meldet sich der Hub")))
        elif _aus_gta:
            fragen = "gta"
            _setzen(ue("Keine Einladung im Kanal – warte, bis jemand eine postet"), "warn",
                    (ue("Keine Einladung im Kanal"), mit_tasten(ue("F10 nochmal: im Chat nach einer Einladung fragen"))))
        else:
            fragen = "hub" if chat_senden is not None else ""
            _setzen(ue("Keine Einladung im Kanal – warte, bis jemand eine postet"), "warn",
                    (ue("Nicht beigetreten"), ue("Keine Einladung im Kanal")))
    else:
        # 1.1.28 (Wunsch 21.12.): Ist die neueste kaputt/beendet, die nächstältere probieren – bis eine offen ist.
        # 1.1.61: nur noch im Browser. Hat keine einen offenen Knopf, zählt das wie „keine Einladung“ -> fragen.
        r = ""
        # 1.1.65: Frisch gestartet zeigt der Browser offene Einladungen noch als „abgelaufen“ -> kurz warten
        if browser_frisch() > 0 and liste and liste[0][0] == "abgelaufen":
            protokoll("Crew: Browser ist gerade erst gestartet – warte, bis Discord den Stand der Einladung kennt")
            _setzen(ue("Einladung gefunden – warte, bis Discord ihren Stand kennt …"))
            while browser_frisch() > 0 and beitreten_stand is not None and _warte(1000):
                if beitreten_stand(liste[0][1]) == "beitreten":
                    break
        for i, (_a, nid, _kid_) in enumerate([] if _abbruch else liste[:VERSUCHE_MAX]):
            if i:
                protokoll(f"Crew: probiere die {i + 1}. neueste Einladung")
                _setzen(ue("Neueste Einladung ist zu – probiere eine ältere …"))
            r = _im_browser(nid, vorher)
            if r or _abbruch:
                break
        if not r and not _abbruch and knopf_warten is not None:
            # 1.1.66: Karte ist da, nur der Knopf noch nicht – Discord braucht dafür ein paar Sekunden
            protokoll("Crew: noch kein Knopf – halte die Einladung in Sicht und warte")
            _setzen(ue("Einladung gefunden – warte auf den „Beitreten“-Knopf …"))
            nid = knopf_warten([x[1] for x in liste[:WARTEN_MAX] if x[0] != "beendet"],
                               KNOPF_WARTEN if any(x[0] == "beitreten" for x in liste[:WARTEN_MAX]) else KNOPF_WARTEN_ZU)
            if nid and not _abbruch:
                r = _im_browser(nid, vorher)
        if _abbruch and not r:
            _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
        elif not r and any(x[0] == "beitreten" for x in liste[:WARTEN_MAX]):
            # 1.1.66: Die Lobby läuft, nur gibt Discord im Browser keinen Knopf frei – das ist nicht „keine Einladung“
            titel = ue("Einladung da, aber ohne „Beitreten“")
            grund = (ue("Discord gibt den Knopf gerade nicht frei") if gta.gta_da()
                     else ue("GTA ist zu – der Knopf kommt erst, wenn GTA und die Discord-App laufen"))
            protokoll(f"Crew: Einladung erkannt, aber kein Knopf (GTA läuft: {'ja' if gta.gta_da() else 'nein'})")
            _setzen(f"{titel} – {grund}", "warn", (titel, grund))
            if gta.gta_da() and not schon_gefragt():
                fragen = _fragen_anbieten(titel)
        elif not r:
            _setzen(ue("Keine offene Einladung im Kanal – warte, bis jemand eine postet"), "warn",
                    (ue("Keine offene Einladung"), ue("Schon im Chat gefragt – kommt eine, meldet sich der Hub")
                     if schon_gefragt() else ue("Warte, bis jemand eine postet")))
            if not schon_gefragt():
                fragen = _fragen_anbieten(ue("Keine offene Einladung"))
    return fragen


def _im_chat_suchen():
    """Wunsch 25.12.: GTA ist zu -> der Chat ruht. Erst ihn aufwecken, dann darin suchen. Der Browser sagt nur, WO
    Einladungen stehen – ob eine offen ist, weiß allein die Discord-App (er zeigt oft „abgelaufen“, wo sie „Beitreten“
    zeigt, und hat ältere nicht geladen). -> Nachrichten-Nummern, neueste zuerst; None = abgebrochen."""
    global sucht_im_chat
    ziele = []
    if not gta.gta_da() and browser_einladung is not None and chat_an():
        sucht_im_chat = True                     # der Chat darf starten, obwohl das Beitreten läuft
        try:
            _setzen(ue("Chat ist pausiert – schalte ihn erst ein …") if chat_ruht() else ue("Suche die neueste Einladung im Chat …"))
            b = browser_einladung()
        finally:
            sucht_im_chat = False
        if _abbruch:
            _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
            return None
        ziele = [n for _a, n, _k in b[3]] if b else []
    try:
        ziele += bekannte_einladungen()
    except Exception as e:
        protokoll(f"Crew: gemerkte Einladungen lesen ging nicht ({e!r})")
    return sorted({n for n in ziele if n.isdigit()}, key=int, reverse=True)


def _beitreten() -> None:
    """1.1.67 (Wunsch 22.12.): immer über die Discord-App (_in_der_app). Keine offene Einladung -> fragen anbieten."""
    global laeuft, _ergebnis, _nachsehen_nr, frage_bis, _fehlversuche, _haengt
    vorher = winapi.vordergrund()
    _ergebnis = None
    eigene = bool(_laedt_nr) and _laedt_nr == _nachsehen_nr      # GTA lädt noch vom letzten F10
    fragen = ""                                  # 1.1.36: "gta" / "hub" = keine Einladung -> fragen anbieten
    _nachsehen_nr += 1                           # ein altes Nachsehen (vorheriger Beitritt) hört auf
    try:
        if not protokoll_link(link()):
            _setzen(ue("Erst den Link zum Discord-Kanal eintragen"), "warn", (ue("Nicht beigetreten"), ue("Erst den Kanal-Link eintragen")))
            return
        if not _aus_afk_zurueck() or _betritt_schon(eigene):
            return
        ziele = _im_chat_suchen()
        r = "abbruch" if ziele is None else _in_der_app(vorher, 1, ziele)
        if r == "drin" and not _abbruch:
            _haengt = _drin_klaeren()
        if r in ("beendet", "abgelaufen", "keine") and not _abbruch and not _auto:
            if schon_gefragt():
                _ergebnis = (False, _ergebnis[1], ue("Schon im Chat gefragt – kommt eine, meldet sich der Hub"))
            else:
                fragen = _fragen_anbieten(_ergebnis[1])
    except Exception as e:                       # nie den Hub mitreißen
        _setzen(ue("Fehler: {1}", repr(e)), "fehler", (ue("Nicht beigetreten"), ue("Unerwarteter Fehler – siehe Protokoll")))
    finally:
        erg = _ergebnis or (meldung_art == "ok", ue("Lobby beigetreten") if meldung_art == "ok"
                            else ue("Nicht beigetreten"), meldung)
        weiter = (_voll or _haengt) and not _abbruch
        if _auto and not _voll and not _haengt and not _abbruch and not erg[0]:      # neuer Versuch ging anders schief: weiter warten
            _fehlversuche += 1
            weiter = _fehlversuche < PLATZ_FEHLVERSUCHE
            _haengt = bool(_haengt_bis)          # weiter mit derselben Karte
        if weiter:                               # vor laeuft = False: F10 heißt ohne Lücke „abbrechen“
            _auf_platz_warten()
            laeuft = False
            return
        laeuft = False
        if fragen == "gta":                      # vor der Karte: sie zeigt den ablaufenden Ring
            frage_bis = clock.jetzt() + FRAGE_ZEIT
        if beitreten_rueckmeldung:               # Wunsch 21.12.: Ergebnis wie beim Commenden als Karte über GTA
            try:
                beitreten_rueckmeldung(*erg)
            except Exception as e:
                protokoll(f"Crew: Rückmeldung ging nicht ({e!r})")
        if fragen == "hub" and einladung_fragen:
            try:
                einladung_fragen()
            except Exception as e:
                protokoll(f"Crew: Frage im Hub ging nicht ({e!r})")


def sitzung_zahl(kopf: str):
    """„GTA Online (Crew, 17) (1/2)“ über der Spielerliste -> 17; 0 = Kopf da, Zahl nicht lesbar; None = keine Liste."""
    if "online" not in (kopf or "").lower():
        return None
    for innen in reversed(re.findall(r"\(([^()]*)", kopf)):
        if re.fullmatch(r"\s*\d\s*/\s*\d\s*", innen):
            continue                             # Seitenzahl
        m = re.search(r"(?:^|[^\w])(\d{1,2}|[lI|])\s*$", innen)
        if m:
            return int(m.group(1)) if m.group(1).isdigit() else 1
    return 0


def _spieler_in_sitzung():
    """Spielerzahl deiner GTA-Sitzung aus der Spielerliste (Z) oder None. Nur, wenn GTA ohnehin vorne ist."""
    import cv2
    g = winapi.gta_fenster()
    if not g or winapi.vordergrund() != g or not ocr.geht():
        return None

    def lesen():
        a = vision.fenster(g)
        if a is None:
            return None, ""
        H = a.bgra.shape[0]
        k = a.bgra[int(0.008 * H):int(0.056 * H), int(0.01 * H):int(0.47 * H), :3]
        f = 2000 / H
        t = ocr.text(cv2.resize(k.copy(), None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)) or ""
        n = sitzung_zahl(t)
        return (None if n is None else max(n, sum(1 for x in listen_profil(a.bgra) if x is not None))), t

    n, t = lesen()
    if n is None and not _z_druecken(g):
        return None
    letzte, ende = None, clock.jetzt() + LISTE_MAX
    while clock.jetzt() < ende and not _abbruch:
        n, t = lesen()
        if n and n == letzte:                    # zweimal dasselbe: die Liste ist fertig aufgebaut
            protokoll(f"Crew: GTA-Spielerliste: {n} Spieler in deiner Sitzung ({re.sub(chr(10), ' ', t)[:80]})")
            return n
        letzte = n
        clock.schlafen(120)
    protokoll("Crew: GTA-Spielerliste nicht erkannt")
    return None


def _drin_klaeren() -> bool:
    """25.12.: An der Einladung steht „Beigetreten“ und der Knopf ist gesperrt. Discord hängt dabei manchmal hinterher (du
    bist längst in einer eigenen Sitzung) – GTA weiß es. -> True = hängt, auf die Freigabe warten; sonst steht die Meldung."""
    global _haengt_bis
    if _auto and _haengt_bis:                    # neuer Versuch aus dem Warten: Discord war noch nicht so weit
        return True
    _setzen(ue("Discord zeigt „Beigetreten“ – vergleiche mit GTA …"))
    n = _spieler_in_sitzung()
    if _abbruch:
        _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
        return False
    m = _drin_stand[1] if _drin_stand else None
    if n is None:
        _setzen(ue("Discord zeigt „Beigetreten“ und sperrt den Knopf"), "warn",
                (ue("Discord zeigt „Beigetreten“"), mit_tasten(ue("Nicht in der Lobby? Dann gleich nochmal F10"))))
        return False
    if (n == 1 and m != 1) or (m and n * 2 < m):
        _haengt_bis = clock.jetzt() + HAENGT_MAX
        return True
    _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)"), "ok",
            (ue("Schon in der Lobby"), ue("{1} Spieler in deiner Sitzung", n)))
    return False


def _fragen_anbieten(titel: str) -> str:
    """Keine brauchbare Einladung -> anbieten, im Chat zu fragen: "gta" (F10 nochmal), "hub" (Ja/Nein) oder ""."""
    global _ergebnis
    if not chat_an():
        return ""                                # Chat ist aus – dann geht auch kein Fragen
    chat_wecken()
    frage_waehlen()
    if _aus_gta:
        _ergebnis = (False, titel, mit_tasten(ue("F10 nochmal: im Chat nach einer Einladung fragen")))
        return "gta"
    return "hub" if chat_senden is not None else ""


class _Waechter:
    """Wunsch 18.12. („wie eine Ingame-Funktion“): Solange der Hub in Discord klickt, ist Discord durchsichtig und
    durchklickbar – holt es sich nach vorne, kommt sofort dein Fenster (GTA, Serie …) zurück. Man sieht nichts.
    lassen: Discord ist selbst dein Vordergrund-Fenster – nichts anfassen. sichtbar (1.1.67): nicht durchsichtig
    machen (es rührt sich ja nicht), nur aufpassen. Dazu darf es sich solange nicht aktivieren."""

    def __init__(self, h, vorher, lassen: bool, sichtbar: bool = False):
        self.h, self.vorher, self.lassen, self.sichtbar = h, vorher, lassen, sichtbar
        self.war_vorne = False                   # Discord kam einmal nach vorne = es hat den Link verarbeitet
        self._standbild = False
        self._stopp = threading.Event()
        self._t = threading.Thread(target=self._lauf, daemon=True, name="Discord-Wächter")

    def _verdecken(self) -> None:
        if self.h and not self.lassen:
            winapi.ohne_aktivierung(self.h, True)
            if not self.sichtbar:
                winapi.unsichtbar(self.h, True)

    def __enter__(self):
        self._verdecken()
        self._t.start()
        return self

    def _lauf(self) -> None:
        while not self._stopp.is_set():
            if not self.h:
                self.h = discord_fenster()       # Discord lief nicht: sobald sein Fenster da ist
                self._verdecken()
            if self.h and winapi.vordergrund() == self.h:
                self.war_vorne = True
                if not self.lassen and self.vorher and self.vorher != self.h and winapi.existiert(self.vorher):
                    winapi.aktivieren(self.vorher)
            self._stopp.wait(WAECHTER_TAKT / 1000)

    def durchsichtig(self) -> None:
        """Erst jetzt nötig (Discord wechselt gleich den Kanal bzw. holt sich nach vorne). 1.1.68 (Wunsch 22.12.: „ploppt
        immer noch auf, nix mit Hintergrund“): Steht es offen da, liegt an seinem Platz solange ein Standbild – sonst
        wäre das Fenster ein paar Sekunden weg."""
        if self.lassen or not self.sichtbar:
            return
        if self.h and standbild_zeigen is not None:
            try:
                a = vision.fenster(self.h)
                self._standbild = a is not None and bool(standbild_zeigen(a, winapi.darueber(self.h)))
            except Exception as e:
                protokoll(f"Crew: Standbild ging nicht ({e!r})")
        self.sichtbar = False
        self._verdecken()

    def __exit__(self, *_):
        self._stopp.set()
        self._t.join(1)
        if self.h and not self.lassen:
            if not self.sichtbar:
                winapi.unsichtbar(self.h, False)
            winapi.ohne_aktivierung(self.h, False)
        if self._standbild:
            clock.schlafen(STANDBILD_NACH)        # erst weg, wenn Windows das echte Fenster wieder zeichnet
            standbild_weg()


def _im_browser(nid: str, vorher, versuch: int = 1) -> str:
    """1.1.44 (Wunsch 21.12.: „warum nicht im versteckten Browser annehmen? Discord aufploppen ist doof, gerade wenn
    man auf einem anderen Server Voice hat“): „Beitreten“ direkt im unsichtbaren Browser drücken – über die
    Bedienungshilfe, ohne Fokus, ohne Maus, die Discord-App bleibt in Ruhe.
    -> "geklickt" / "drin" / "" (kein offener Knopf -> nächste Einladung bzw. im Chat fragen)."""
    if browser_beitreten is None:
        return ""
    _setzen(ue("Einladung gefunden – „Beitreten“ im versteckten Browser …"))
    try:
        r = browser_beitreten(nid, versuch)   # Versuch 2: als Mausklick an den Knopf statt Bedienungshilfe
    except Exception as e:
        protokoll(f"Crew: Beitreten im Browser ging nicht ({e!r})")
        return ""
    if r == "drin":
        _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)"), "ok",
                (ue("Schon in der Lobby"), ue("„Beigetreten“ – du bist schon drin")))
        return "drin"
    if r != "geklickt":
        protokoll(f"Crew: im Browser kein offenes „Beitreten“ ({r or 'kein Knopf'})")
        return ""
    protokoll(f"Crew: „Beitreten“ im versteckten Browser gedrückt (Versuch {versuch})")
    _setzen(ue("„Beitreten“ geklickt – warte auf GTA …"), "ok")
    _gta_bestaetigen(vorher, None, annahme=_Annahme(nid))
    return "geklickt"


class _Annahme:
    """1.1.65: Hat Discord den Klick im versteckten Browser angenommen? Der Knopf an der Einladung ist dann weg."""

    def __init__(self, nid: str):
        self.nid, self.ok, self.neu = nid, False, False
        self.unklar = True                       # Knopf gerade nicht zu sehen (Nachricht nicht geladen)
        self._start = self._zuletzt = clock.jetzt()
        self._weg = 0

    def sehen(self) -> bool:
        jetzt = clock.jetzt()
        if self.ok or jetzt - self._zuletzt < KNOPF_TAKT or beitreten_stand is None:
            return self.ok
        self._zuletzt = jetzt
        try:
            r = beitreten_stand(self.nid)
        except Exception:
            r = "fehler"
        self.unklar = r in ("weg", "fehler")
        if self.unklar:
            return False
        self._weg = 0 if r == "beitreten" else self._weg + 1
        if self._weg >= 2:
            self.ok = True
            protokoll("Crew: Knopf im Browser ist weg – Discord hat die Einladung angenommen")
            _setzen(ue("Einladung angenommen – warte auf GTA …"), "ok")
        elif r == "beitreten" and not self.neu and jetzt - self._start > KNOPF_NEU_AB:
            self.neu = True
            protokoll("Crew: Knopf ist noch da – drücke ihn noch einmal")
            try:
                browser_beitreten(self.nid, 2)
            except Exception as e:
                protokoll(f"Crew: zweiter Klick ging nicht ({e!r})")
        return self.ok


class _AppAnnahme:
    """Stand nach dem Druck in der App: ok = der Knopf war danach weg, oder GTA ist zu (dann startet Discord es)."""
    unklar = False

    def __init__(self, ok: bool):
        self.ok = ok

    def sehen(self) -> bool:
        return self.ok


def _app_lesen(h):
    """Nachrichten der Discord-App über die Bedienungshilfen (kein Bild, kein Fokus) oder None."""
    try:
        d = app_leser.lesen(h, KNOPF_ARTEN, app_texte(), APP_NACHRICHTEN)
        # 25.12.: Discords Adresse hinkt manchmal hinterher – der Kanal steht verlässlich an den Nachrichten selbst
        k = next((n["kanal_id"] for n in reversed(d["nachrichten"]) if n.get("kanal_id")), "") if d else ""
        if k and k != d["kanal_id"]:
            d["kanal_id"], d["adresse_alt"] = k, True
        return d
    except Exception as e:
        protokoll(f"Crew: Discord-App lesen ging nicht ({e!r})")
        return None


def _app_einladungen(d) -> list:
    """[(art, nachricht_id, zeit)] der GTA-Einladungen, neueste zuerst."""
    erg = []
    for n in sorted((d or {}).get("nachrichten") or [], key=lambda n: int(n["id"]) if n["id"].isdigit() else 0, reverse=True):
        art = next((a for z in n["text"] if (a := app_art(z))), "")
        if art:
            erg.append((art, n["id"], n.get("zeit", "")))
    return erg


def _link_oeffnen(ziel: str) -> bool:
    try:
        os.startfile(ziel)
        return True
    except OSError as e:                         # Discord ist nicht installiert (niemand kennt discord://)
        protokoll(f"Crew: Discord-Link ging nicht auf ({e!r})")
        return False


def _in_der_app(vorher, versuch: int = 1, ziele=()) -> str:
    """1.1.67 (Wunsch 22.12.: „sehr clean“): „Beitreten“ in der Discord-App über die Bedienungshilfe drücken.
    · App zeigt den Crew-Kanal -> nur drücken, kein Fenster rührt sich, kein Fokuswechsel
    · App zeigt einen anderen Kanal desselben Servers -> in der Seitenleiste wechseln (kein Fokus), danach zurück
    · sonst (anderer Server, nur im Tray, aus) -> Link öffnen; solange ist Discord durchsichtig (minimiert: immer)
    ziele (25.12.): Nummern bekannter Einladungen – steht unten keine offene, springt er unsichtbar dorthin.
    versuch 2: als Mausnachricht an den Knopf. -> "geklickt" / "drin" / "keine" / "beendet" / "abgelaufen" / "fehler" / "abbruch"."""
    if app_leser is None or app_art is None:
        return _gezielt(protokoll_link(link()), vorher, versuch)
    kid, start = _kid(link()), clock.jetzt()
    h = discord_fenster()
    if h and winapi.wieder_sichtbar(h):
        protokoll("Crew: Discord war von einem früheren Lauf noch unsichtbar – wieder normal")
    lief, war_min = bool(h), bool(h) and winapi.minimiert(h)
    war_vorne = bool(h) and vorher == h
    ueber = winapi.darueber(h) if h and not war_min else 0
    _setzen(ue("Suche die neueste Einladung in Discord …"))
    r, d, da, per_link, gewechselt, gesprungen = None, None, False, False, False, False
    # Durchsichtig nur, wenn Discord sich beim Link nach vorne holt – ein sichtbares Fenster kurz verschwinden zu
    # lassen, wäre selbst das Flackern
    with _Waechter(h, vorher, war_vorne, sichtbar=lief and not war_min) as w:
        try:
            if h:
                if war_min:
                    winapi.ohne_fokus_zeigen(h)  # minimiert lädt Discord keine Nachrichten
                for _ in range(3):               # Discord baut den Baum erst beim ersten Lesen auf
                    d = _app_lesen(h)
                    if d and d["url"]:
                        break
                    clock.schlafen(300)
                da = bool(d and d["kanal_id"] == kid and d["liste"])
                if not da and h and not war_min:
                    w.durchsichtig()             # ab hier wechselt die App den Kanal
                gewechselt = not da and bool(d and d["url"]) and _app_seitenleiste(h, kid)
            per_link = not da and not gewechselt
            protokoll("Crew: Discord-App " + ("zeigt den Crew-Kanal schon" if da else "wechselt über die Seitenleiste"
                                              if gewechselt else "öffnet den Kanal über den Link") + f" (Versuch {versuch})")
            if per_link:
                w.durchsichtig()
                if not _link_oeffnen(protokoll_link(link())):
                    _setzen(ue("Discord-App nicht gefunden – fürs Beitreten muss sie installiert sein"), "fehler",
                            (ue("Nicht beigetreten"), ue("Discord-App nicht gefunden")))
                    return "fehler"
                ende = clock.jetzt() + GEZIELT_START
                while not (h or w.h) and clock.jetzt() < ende and not _abbruch:
                    clock.schlafen(50)            # Discord startet erst
                h = h or w.h
                if not h:
                    _setzen(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler",
                            (ue("Nicht beigetreten"), ue("Discord-App nicht gefunden")))
                    return "fehler"
                if winapi.minimiert(h):
                    winapi.ohne_fokus_zeigen(h)
            liste, im_kanal = _app_warten(h, kid, GEZIELT_SUCHEN if lief else GEZIELT_START, ziele or ())
            if _abbruch:
                _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
                return "abbruch"
            if im_kanal and not any(a in ("beitreten", "drin") for a, _n, _z in liste[:VERSUCHE_MAX]):
                liste, gesprungen = _app_nachsehen(h, liste, ziele or (), w)
                if _abbruch:
                    _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
                    return "abbruch"
            if im_kanal:
                r = _app_druecken(h, liste, versuch)
            elif app_leser.doc is not None:
                _setzen(ue("Die Discord-App zeigt den Crew-Kanal nicht – hat das Konto dort Zugriff?"), "warn",
                        (ue("Nicht beigetreten"), ue("Discord-App zeigt den Crew-Kanal nicht")))
                return "fehler"
        finally:
            if h and (per_link or gewechselt) and d and d["url"] and d["kanal_id"] != kid and zurueck_nach_beitritt():
                _app_zurueck(h, d, w)
            elif h and gesprungen:
                try:
                    app_leser.unten_halten()     # der Crew-Kanal war schon offen: wieder zur neuesten Nachricht
                except Exception as e:
                    protokoll(f"Crew: Discord wieder nach unten ging nicht ({e!r})")
            if h and (per_link or gewechselt or gesprungen or war_min):
                clock.schlafen(150)
                if war_min or not lief:
                    winapi.minimieren(h)         # war minimiert bzw. lief nur im Tray -> wieder weg
                elif not war_vorne and ueber:
                    winapi.unter_setzen(h, ueber)    # zurück in seine Ebene
                if per_link or gewechselt or gesprungen:
                    clock.schlafen(WAECHTER_NACH)     # Discord holt sich gern noch einmal nach vorne
    if not war_vorne and vorher and vorher != h and winapi.existiert(vorher) and winapi.vordergrund() == h:
        winapi.aktivieren(vorher)
    if r is None:                                # Discord gibt über die Bedienungshilfe nichts heraus -> über das Bild
        protokoll("Crew: Discord-App ist nicht lesbar – nehme die Bilderkennung")
        return _gezielt(protokoll_link(link()), vorher, versuch)
    if r not in ("weg", "geklickt"):
        return r
    protokoll(f"Crew: „Beitreten“ in Discord gedrückt nach {(clock.jetzt() - start) / 1000:.1f} s (Versuch {versuch}, "
              f"Knopf danach {'weg' if r == 'weg' else 'noch da'})")
    _setzen(ue("„Beitreten“ geklickt – warte auf GTA …"), "ok")
    ok = r == "weg" or not gta.gta_da()
    _gta_bestaetigen(vorher, h, (lambda: _in_der_app(vorher, 2, ziele)) if versuch == 1 and not ok else None, _AppAnnahme(ok))
    return "geklickt"


def _app_zurueck(h, vor: dict, w) -> None:
    """Discord wieder in den Kanal stellen, der vorher offen war. Über die Seitenleiste, sonst über seinen Link –
    Alt+← kam ohne Fokus nicht an (gemessen 22.12.)."""
    m = re.search(r"/channels/(\d+|@me)(?:/(\d+))?", vor["url"])
    if not m:
        return
    try:
        if vor.get("adresse_alt"):               # Adresse war veraltet: nur der Kanal an den Nachrichten zählt
            app_leser.kanal_oeffnen(vor["kanal_id"])
            return
        if not (m.group(2) and app_leser.kanal_oeffnen(m.group(2))):
            w.durchsichtig()
            _link_oeffnen("discord://-" + m.group(0))
        ende = clock.jetzt() + APP_WECHSEL
        while clock.jetzt() < ende:
            clock.schlafen(APP_TAKT)
            d = _app_lesen(h)
            if d and m.group(0) in d["url"]:
                return
        protokoll("Crew: Discord steht nicht wieder im vorigen Kanal")
    except Exception as e:
        protokoll(f"Crew: zurück zum vorigen Kanal ging nicht ({e!r})")


def _app_seitenleiste(h, kid: str) -> bool:
    """Crew-Kanal in der Seitenleiste anklicken (nur, wenn die App gerade denselben Server zeigt). True = er ist offen."""
    e = _finden(kanaele(), link())
    name = "" if not e or e["eigen"] else e["name"].rsplit(" · ", 1)[0]      # gelernter Name „Kanal · Server“
    try:
        if not app_leser.kanal_oeffnen(kid, name):
            return False
    except Exception as ex:
        protokoll(f"Crew: Seitenleiste ging nicht ({ex!r})")
        return False
    ende = clock.jetzt() + APP_WECHSEL
    while clock.jetzt() < ende and not _abbruch:
        clock.schlafen(APP_TAKT)
        d = _app_lesen(h)
        if d and d["kanal_id"] == kid:
            return True
    return False


def _app_warten(h, kid: str, ms: float, ziele=()) -> tuple:
    """Lesen, bis die Einladungen im Crew-Kanal da sind: eine offene -> sofort fertig, sonst nach APP_RUHE (Discord
    kennt den Stand frisch geladener Karten erst nach ein, zwei Sekunden) – steht eine der ziele schon da, aber noch ohne
    Stand, bis APP_KARTE_LAEDT. -> (Einladungen, Kanal war zu sehen)."""
    liste, ab, unten, ende = [], 0.0, False, clock.jetzt() + ms
    while not _abbruch:
        d = _app_lesen(h)
        if d and d["kanal_id"] == kid and d["liste"]:
            ab = ab or clock.jetzt()
            gesprungen = False
            if not unten:                        # hochgescrollt -> die neueste Einladung wäre nicht geladen
                unten = True
                try:
                    gesprungen = bool(app_leser.unten_halten())
                except Exception:
                    pass
            liste = _app_einladungen(d)
            offen = any(a in ("beitreten", "drin") for a, _n, _z in liste[:VERSUCHE_MAX])
            fertig = {n for _a, n, _z in liste}
            laedt = any(n["id"] in ziele and n["id"] not in fertig and not einladung_alt(n["id"]) for n in d["nachrichten"])
            if (offen and not gesprungen) or clock.jetzt() - ab >= (APP_KARTE_LAEDT if laedt else APP_RUHE):
                break
        if clock.jetzt() >= ende:
            break
        _warte(APP_TAKT)
    return liste, bool(ab)


def _app_springen(h, nid: str, w) -> tuple:
    """25.12. (Wunsch: „merken, wo die Einladung war, und im Discord versteckt dorthin springen“): Discord unsichtbar an
    diese Nachricht springen lassen und dort nachsehen. -> (Art der Einladung oder "" = nicht zu sehen, Nummer). Ist sie
    nicht zu sehen (gelöscht), dort aber eine andere offene, nimmt er die, statt weiter zu warten und nochmal zu springen."""
    m = LINK_MUSTER.search(link())
    w.durchsichtig()                             # der Link holt Discord nach vorne – man sieht nichts davon
    if not m or not _link_oeffnen(f"discord://-/channels/{m.group(1)}/{m.group(2)}/{nid}"):
        return "", nid
    art, ab, neben, ende = "", 0.0, 0.0, clock.jetzt() + GEZIELT_SUCHEN
    while clock.jetzt() < ende and _warte(APP_TAKT):
        alle = _app_einladungen(_app_lesen(h))
        art = next((a for a, n, _z in alle if n == nid), "")
        if art in ("beitreten", "drin"):
            break
        andere = next((n for a, n, _z in alle if a == "beitreten"), "")
        if andere and not art:
            neben = neben or clock.jetzt()
            if clock.jetzt() - neben >= APP_RUHE:
                protokoll("Crew: gemerkte Einladung nicht zu sehen – daneben steht eine andere offene")
                return "beitreten", andere
        if art:
            ab = ab or clock.jetzt()
            if clock.jetzt() - ab >= APP_RUHE:    # Discord kennt den Stand frisch geladener Karten erst nach 1–2 s
                break
    protokoll(f"Crew: in Discord an der Einladung nachgesehen – {art or 'nicht zu sehen'}")
    return art, nid


def _app_nachsehen(h, liste: list, ziele, w) -> tuple:
    """Unten in der App steht keine offene -> an den gemerkten Einladungen nachsehen, die dort nicht geladen sind.
    -> (Einladungen, ist gesprungen)."""
    da = {n for _a, n, _z in liste}
    fehlen = [n for n in ziele if n not in da]
    # Nach zwei Stunden schließt Discord jede Einladung – die neueste sieht er sich trotzdem immer an
    fehlen = [n for n in fehlen if n == ziele[0] or not einladung_alt(n)][:APP_SPRUENGE]
    for nid in fehlen:
        if _abbruch:
            break
        _setzen(ue("Prüfe die Einladung in Discord …"))
        art, nid = _app_springen(h, nid, w)
        if art:
            liste = sorted(liste + [(art, nid, "")], key=lambda x: int(x[1]) if x[1].isdigit() else 0, reverse=True)
        if art in ("beitreten", "drin"):
            return [(art, nid, "")], True        # nur sie ist jetzt sicher geladen
    return liste, bool(fehlen)


def _app_druecken(h, liste: list, versuch: int) -> str:
    """Neueste offene Einladung drücken. -> "weg" (gedrückt, Knopf danach weg), "geklickt" (gedrückt, noch da) oder
    "drin" / "beendet" / "abgelaufen" / "keine" – dann steht die Meldung schon."""
    ohne_knopf = False
    for i, (art, nid, wann) in enumerate(liste[:VERSUCHE_MAX]):
        r = art
        if art == "beitreten":
            if versuch == 1 and _betritt_schon(False):       # erst während der Suche losgeladen
                return "andere"
            _setzen(ue("Einladung gefunden – „Beitreten“ in Discord …"))
            r, ende = app_leser.einladung_druecken(h, nid, KNOPF_ARTEN, klick=versuch > 1), clock.jetzt() + APP_KNOPF_WARTEN
            while r in ("", "weg", "fehler") and clock.jetzt() < ende and _warte(APP_TAKT):
                app_leser.liste = None           # gerade neu gezeichnet: Liste frisch suchen, dann nochmal
                r = app_leser.einladung_druecken(h, nid, KNOPF_ARTEN, klick=versuch > 1)
            ohne_knopf = ohne_knopf or r in ("", "weg", "fehler")
            protokoll(f"Crew: Einladung von {wann or '?'} ({i + 1}. neueste): {r or 'kein Knopf'}")
            if r == "drin":
                liste = [(r, nid, wann)]
        if r == "geklickt":
            ende = clock.jetzt() + APP_NACH_KLICK
            while clock.jetzt() < ende:
                clock.schlafen(APP_TAKT)
                if app_leser.einladung_druecken(h, nid, KNOPF_ARTEN, nur_sehen=True) not in ("beitreten", "weg", "fehler"):
                    return "weg"
            return "geklickt"
        if r == "drin":                          # ob das stimmt, klärt _drin_klaeren in GTA
            global _drin_stand
            _drin_stand = stand_aus([n for n in (_app_lesen(h) or {}).get("nachrichten") or [] if n["id"] == nid], app_art)
            protokoll(f"Crew: an der Einladung von {wann or '?'} steht „Beigetreten“ – Discord zählt "
                      + (f"{_drin_stand[1]}/{_drin_stand[2]} Spieler" if _drin_stand and _drin_stand[1] else "keine Spieler"))
            return "drin"
    if _abbruch:
        _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
        return "abbruch"
    if ohne_knopf:                               # es gibt eine offene -> nie behaupten, es gäbe keine, und nicht im Chat fragen
        _setzen(ue("Einladung ist da, aber Discord reagiert nicht auf den Klick. Versuch es gleich noch einmal."), "warn",
                (ue("Nicht beigetreten"), mit_tasten(ue("Einladung ist da – F10 nochmal drücken"))))
        return "fehler"
    if not liste:
        _setzen(ue("Keine Einladung im Kanal – warte, bis jemand eine postet"), "warn",
                (ue("Keine Einladung im Kanal"), ue("Warte, bis jemand eine postet")))
        return "keine"
    protokoll("Crew: keine offene Einladung – " + ", ".join(f"{z} {a}" for a, _n, z in liste[:VERSUCHE_MAX]))
    _setzen(ue("Keine offene Einladung im Kanal – warte, bis jemand eine postet"), "warn",
            (ue("Keine offene Einladung"), ue("Warte, bis jemand eine postet")))
    return liste[0][0] if liste[0][0] in ("beendet", "abgelaufen") else "keine"


def _gezielt(ziel: str, vorher, versuch: int = 1) -> str:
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
        ende = clock.jetzt() + (GEZIELT_FOKUS if lief else GEZIELT_START)
        while clock.jetzt() < ende and not _abbruch and not w.war_vorne:
            clock.schlafen(30)                    # Discord hat den Link verarbeitet, wenn es sich nach vorne holt
        h = w.h
        if not h:
            _setzen(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler",
                    (ue("Nicht beigetreten"), ue("Discord-App nicht gefunden")))
            return "fehler"
        if winapi.minimiert(h):
            winapi.ohne_fokus_zeigen(h)          # minimiert gibt es kein Bild (durchsichtig sieht man es nicht)
        render = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        # 19.12.: Die App entscheidet (der Browser zeigt ohne laufendes GTA „abgelaufen“, wo die App „Beitreten“
        # zeigt). Es zählt NUR die unterste Karte auf dem Bild – die gesuchte, neueste Einladung. Früher nahm er den
        # untersten „Beitreten“-Knopf irgendwo; stand an der neuesten „Beigetreten“, traf das eine ältere darüber.
        punkt, ende, art, gleich = None, clock.jetzt() + GEZIELT_SUCHEN, "", 0
        while clock.jetzt() < ende and not _abbruch:
            b, r = _aufnahme(h)
            z = ocr.zeilen(b) if b is not None else None
            if z:
                e = einladung_zustand(z)
                if e and e[0] == "beitreten":
                    punkt = (r[0] + int(e[1][0]), r[1] + int(e[1][1]))
                    break
                if e:
                    gleich = gleich + 1 if e[0] == art else 1
                    art = e[0]
                    if gleich >= 3:                  # dreimal derselbe Zustand: Karte ist fertig geladen
                        if art in ("beendet", "abgelaufen") and e[2]:
                            # 1.1.28: unterste ist zu, aber darüber steht eine offene – die nehmen
                            punkt = (r[0] + int(e[2][0]), r[1] + int(e[2][1]))
                            protokoll(f"Crew: unterste Einladung ist {art} – nehme die offene darüber")
                        break
            _warte(250)
        try:
            if _abbruch:
                _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
                return "abbruch"
            if not punkt:
                if art == "drin":
                    _setzen(ue("Du bist schon in dieser Lobby („Beigetreten“)"), "ok",
                            (ue("Schon in der Lobby"), ue("„Beigetreten“ – du bist schon drin")))
                elif art == "beendet":
                    _setzen(ue("Neueste Einladung: Spiel ist beendet („Spiel starten“) – warte, bis jemand eine neue "
                               "postet"), "warn", (ue("Nicht beigetreten"), ue("Einladung ist beendet – warte auf eine neue")))
                elif art == "abgelaufen":
                    _setzen(ue("Neueste Einladung ist abgelaufen – warte, bis jemand eine neue postet"), "warn",
                            (ue("Nicht beigetreten"), ue("Einladung ist abgelaufen")))
                else:
                    _setzen(ue("„Beitreten“ in Discord nicht gefunden – bitte selbst klicken"), "warn",
                            (ue("Nicht beigetreten"), ue("„Beitreten“ in Discord nicht gefunden")))
                return art
            if versuch == 1 and _betritt_schon(False):
                return "andere"
            # 1.1.27: erst drüberfahren, kurz warten, dann drücken/loslassen – Discord nimmt den Klick sonst
            # manchmal nicht an (21.12.: „geklickt“, aber GTA blieb im Hauptmenü)
            winapi.klick_senden(render, *punkt, langsam=True)
            protokoll(f"Crew: „Beitreten“ geklickt (gezielt über den Spiegel, unsichtbar, Versuch {versuch})")
            _setzen(ue("„Beitreten“ geklickt – warte auf GTA …"), "ok")
            if _warte(ZURUECK_NACH) and zurueck_nach_beitritt():
                winapi.taste_senden(render, 0x25, alt=True, erweitert=True)   # Alt+← : zurück zum vorigen Kanal
        finally:
            clock.schlafen(150)
            if war_min or not lief:
                winapi.minimieren(h)             # war minimiert bzw. lief nur im Tray -> wieder weg
            elif not war_vorne and ueber:
                winapi.unter_setzen(h, ueber)    # zurück in seine Ebene
            clock.schlafen(WAECHTER_NACH)         # Discord holt sich gern noch einmal nach vorne – solange aufpassen
    if not war_vorne and vorher and vorher != h and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
        winapi.aktivieren(vorher)
    _gta_bestaetigen(vorher, h, (lambda: _gezielt(ziel, vorher, 2)) if versuch == 1 else None)
    return "geklickt"


def _gta_text(g, ecke: bool = False):
    """GTA-Bild (auch im Hintergrund) -> OCR-Text der Bildmitte, wo GTA seine Abfragen zeigt. "" = kein Bild.
    ecke=True (1.1.33) -> (mitte, ecke): dazu die Ecke unten rechts, wo die Ladeanzeige steht."""
    a = vision.fenster(g)
    if a is None:
        return ("", "") if ecke else ""
    b = a.bgra[:, :, :3]
    hh, ww = b.shape[:2]
    mitte = b[int(hh * 0.18): int(hh * 0.85), int(ww * 0.12): int(ww * 0.88)]
    if mitte.shape[0] > 900:                     # große Auflösung: kleiner rechnen, Abfrage-Schrift ist groß
        import cv2
        f = 900 / mitte.shape[0]
        mitte = cv2.resize(mitte, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    t = ocr.text(mitte.copy()) or ""
    if not ecke:
        return t
    return t, _ecke_text(a)


def _ecke_text(a) -> str:
    """Ladeanzeige unten rechts aus einer GTA-Aufnahme. Kleine Schrift: in Originalgröße lesen."""
    hh, ww = a.bgra.shape[:2]
    return ocr.text(a.bgra[int(hh * 0.86): hh, int(ww * 0.55): ww, :3].copy()) or ""


def _betritt_schon(eigene: bool) -> bool:
    """1.5.16 (Wunsch 28.12.): Steht in GTA schon „GTA Online wird betreten“, bevor der Hub auf die Einladung klickt, ist GTA
    unterwegs in eine Sitzung und nimmt keine Einladung an -> nicht klicken, sondern Bescheid sagen (die Meldung steht dann).
    eigene = es ist noch der Beitritt vom letzten F10."""
    g = winapi.gta_fenster()
    if not g or winapi.minimiert(g):             # minimiert: das Bild wäre alt
        return False
    for i in range(2):                           # zweimal gelesen, damit ein Lesefehler nichts abbricht
        if i:
            clock.schlafen(250)
        a = vision.fenster(g)
        if a is None or not GTA_BETRITT.search(_ecke_text(a)):
            return False
    if eigene:
        _setzen(ue("GTA ist schon auf dem Weg in die Crew-Lobby"), "warn",
                (ue("Lobby lädt schon"), ue("GTA ist schon auf dem Weg in die Crew-Lobby")))
        _nachsehen_starten(laedt=True)           # weiter auf „Sitzung voll“ und Fehler achten
    else:
        _setzen(ue("Beitreten geht gerade nicht – GTA betritt schon eine andere Lobby"), "warn",
                (ue("Beitreten geht gerade nicht"), ue("GTA betritt schon eine andere Lobby")))
    return True


def _aehnlich(a: str, b: str) -> float:
    import difflib
    return difflib.SequenceMatcher(None, re.sub(r"\s+", " ", a)[:300], re.sub(r"\s+", " ", b)[:300]).ratio()


def _gta_bestaetigen(vorher, discord, wiederholen=None, annahme=None) -> None:
    """Nach dem Klick schnell klären, was GTA macht (1.1.33, Wunsch 21.12.: „nicht 30 s orgeln und nix liefern“):
    · Beitrittsfrage (man ist schon in einer Lobby) -> zweimal erkannt -> Enter -> fertig
    · „Sitzung voll – einer Warteschlange beitreten?“ -> Nein (Esc) und auf einen Platz warten; kommt oft erst nach der
      Ladeanzeige (1.1.102/103)
    · Fehlermeldung (Sitzung weg, voll, Zeitüberschreitung …) -> sofort melden
    · Ladeanzeige unten rechts („GTA Online wird betreten“, aus dem Hauptmenü kommt keine Frage) -> sofort „lädt“
      melden und im Hintergrund noch auf eine Fehlermeldung achten (GTA wirft einen sonst still ins Hauptmenü)
    · nichts davon nach UNVERAENDERT_MS -> einmal neu klicken; danach nach GTA_WARTEN ehrlich melden.
    annahme (1.1.65) = Beitritt im versteckten Browser: Der Knopf dort sagt, ob der Klick ankam."""
    warten = GTA_WARTEN_BROWSER if annahme else GTA_WARTEN
    global _spaete_enter
    _spaete_enter = 0
    start, treffer, fehler_n, gesehen = clock.jetzt(), 0, 0, set()
    erst, veraendert, holt, voll_n = None, False, False, 0
    while clock.jetzt() - start < warten:
        if not _warte(GTA_TAKT):
            _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
            return
        if annahme and annahme.sehen() and not gta.gta_da():
            _setzen(ue("Einladung angenommen – GTA ist zu, es startet jetzt über Discord"), "ok",
                    (ue("Einladung angenommen"), ue("GTA war zu – es startet in die Lobby")))
            _nachsehen_starten(gta_zu=True)
            return
        g = winapi.gta_fenster()
        if not g:
            continue
        t, ecke = _gta_text(g, ecke=True)
        alles = (t + " | " + ecke).strip(" |")
        if erst is None and t.strip():
            erst = t
        elif erst is not None and t.strip() and _aehnlich(erst, t) < 0.45:
            veraendert = True
        kurz = re.sub(r"\s+", " ", alles)[:160]
        if kurz and kurz not in gesehen and len(gesehen) < 12:     # fürs Protokoll: was GTA gerade zeigt
            gesehen.add(kurz)
            protokoll("Crew: GTA zeigt: " + kurz)
        holt = holt or bool(GTA_HOLT.search(alles))
        fehler_n = fehler_n + 1 if gta_fehler(t) else 0
        if fehler_n >= 2:
            _setzen(ue("GTA meldet einen Fehler: {1}", _kurz_text(t)), "fehler",
                    (ue("Nicht beigetreten"), ue("GTA: {1}", _kurz_text(t, 70))))
            return
        if gta_laedt(ecke) or gta_laedt(t):
            protokoll("Crew: GTA lädt (Ladeanzeige erkannt) – melde sofort, achte im Hintergrund auf Fehler")
            _setzen(ue("GTA betritt die Crew-Lobby …"), "ok", (ue("Lobby wird geladen"), ue("GTA betritt die Crew-Lobby")))
            _nachsehen_starten(laedt=True)
            return
        treffer = treffer + 1 if beitritt_frage(t) else 0
        if treffer >= 2:
            _enter_in_gta(g)
            _nachsehen_starten()                 # 1.1.103: „Sitzung voll – Warteschlange?“ kommt auch danach noch
            return
        voll_n = voll_n + 1 if warteschlange_frage(t) else 0
        if voll_n >= 2:
            _schlange_ablehnen(g)
            return
        if wiederholen and not holt and clock.jetzt() - start > UNVERAENDERT_MS:
            protokoll("Crew: GTA zeigt nach dem Klick weder Frage noch Ladeanzeige – Klick kam wohl nicht an, "
                      "versuche es noch einmal")
            _setzen(ue("Klick kam nicht an – versuche es noch einmal …"))
            wiederholen()
            return
    if ((annahme and annahme.ok) or holt) and ocr.geht():    # Klick sicher angekommen -> klappt auch in GTA
        _setzen(ue("Einladung angenommen – GTA betritt die Lobby"), "ok",
                (ue("Einladung angenommen"), ue("GTA betritt die Crew-Lobby")))
        _nachsehen_starten()
        return
    if (annahme is None or annahme.ok) and not ocr.geht():
        _setzen(ue("Die Texterkennung hat nicht funktioniert. Fragt GTA etwas, bestätige es bitte selbst mit Enter."), "warn",
                (ue("Einladung angenommen"), ue("Fragt GTA nach, selbst mit Enter bestätigen")))
        return
    if veraendert or (annahme and annahme.unklar):
        _setzen(ue("GTA zeigt etwas anderes, aber keine Ladeanzeige – schau kurz in GTA"), "warn",
                (ue("Unklar"), ue("Keine Ladeanzeige erkannt – schau kurz in GTA")))
        _nachsehen_starten()
        return
    _setzen(ue("GTA hat nicht reagiert – bitte selbst in Discord „Beitreten“ klicken"), "warn",
            (ue("Nicht beigetreten"), ue("GTA hat nicht reagiert")))


def _kurz_text(t: str, n: int = 110) -> str:
    """OCR-Text einer GTA-Meldung -> eine Zeile ohne Kopf („Achtung“/„Alert“)."""
    t = re.sub(r"^\s*(achtung|warnung|alert|warning)\s*\|?\s*", "", re.sub(r"\s+", " ", t or ""), flags=re.IGNORECASE)
    return t[:n].rstrip() + ("…" if len(t) > n else "")


def _schlange_ablehnen(g) -> bool:
    """„Willst du einer Warteschlange beitreten?“ -> Nein (Esc). Nochmal nur, wenn die Frage nachweislich noch dasteht –
    ein Esc zu viel öffnet das Pausenmenü."""
    global _voll
    protokoll("Crew: Sitzung ist voll – lehne die Warteschlange ab")
    for _ in range(SCHLANGE_ESC_MAX):
        winapi.aktivieren(g)
        clock.schlafen(GTA_VOR_ENTER)
        if winapi.vordergrund() != g:
            break
        winapi.eingaben_sperren(True)
        try:
            winapi.taste("Escape", False)
            clock.schlafen(65)
            winapi.taste("Escape", True)
        finally:
            winapi.eingaben_sperren(False)
        clock.schlafen(1000)
        if not warteschlange_frage(_gta_text(g)):
            _voll = True
            return True
    _setzen(ue("Sitzung ist voll – die Warteschlange bitte selbst mit Esc ablehnen"), "warn",
            (ue("Sitzung ist voll"), ue("Warteschlange bitte selbst mit Esc ablehnen")))
    return False


def _aus_afk_zurueck() -> bool:
    """1.4.2: GTA steht auf dem AFK-Bildschirm („Wegen zu langer Untätigkeit aus der Sitzung geworfen“) – dort nimmt es
    keine Einladung an. Erst „Fortfahren“ (Enter), warten, bis man wieder in GTA Online steht, dann beitreten.
    False = abgebrochen oder Enter ging nicht (Meldung steht)."""
    g = winapi.gta_fenster()

    def aufnahme():
        a = vision.fenster(g)
        return None if a is None else a.bgra
    if not g or winapi.minimiert(g):
        return True
    b = aufnahme()
    if b is None or not b.size or float(b[::4, ::4, :3].mean()) >= gtascreen.DUNKEL:      # normal: ~1 ms
        return True
    ocr.starten()                                # direkt nach dem Hub-Start: kurz auf die Texterkennung warten
    if not gtascreen.rausgeworfen_bild(b):
        return True
    protokoll("Crew: GTA hat dich wegen Untätigkeit rausgeworfen – erst zurück zu GTA Online")
    _setzen(ue("Wegen Untätigkeit rausgeworfen – erst zurück zu GTA Online …"))
    ende, da_seit, gedrueckt = clock.jetzt() + AFK_ZURUECK_MAX, 0.0, 0
    while clock.jetzt() < ende and not _abbruch:
        b = aufnahme()
        if b is not None and gtascreen.leiste(b):
            da_seit = da_seit or clock.jetzt()
            if clock.jetzt() - da_seit >= 2000:
                protokoll("Crew: wieder in GTA Online – trete jetzt bei")
                return True
        else:
            da_seit = 0.0
            if gtascreen.rausgeworfen_bild(b):
                winapi.aktivieren(g)
                clock.schlafen(GTA_VOR_ENTER)
                if gedrueckt >= 3 or winapi.vordergrund() != g:
                    _setzen(mit_tasten(ue("Drück in GTA einmal Enter und dann nochmal F10")), "warn",
                            (ue("Wegen Untätigkeit rausgeworfen"), mit_tasten(ue("In GTA Enter drücken, dann nochmal F10"))))
                    return False
                gedrueckt += 1
                winapi.eingaben_sperren(True)
                try:
                    winapi.taste("Enter", False)
                    clock.schlafen(65)
                    winapi.taste("Enter", True)
                finally:
                    winapi.eingaben_sperren(False)
                clock.schlafen(1500)
        clock.schlafen(300)
    if _abbruch:
        _setzen(ue("Abgebrochen"), "warn", (ue("Abgebrochen"), ue("Beitreten abgebrochen")))
        return False
    protokoll("Crew: GTA lädt noch – versuche es trotzdem")
    return True


def _enter_in_gta(g) -> None:
    winapi.aktivieren(g)                         # Tasten nimmt GTA nur vorne an
    clock.schlafen(GTA_VOR_ENTER)
    if winapi.vordergrund() != g:
        _setzen(ue("GTA kam nicht nach vorne – bitte selbst mit Enter bestätigen"), "warn",
                (ue("Fast geschafft"), ue("In GTA selbst mit Enter bestätigen")))
        return
    winapi.eingaben_sperren(True)
    try:
        winapi.taste("Enter", False)
        clock.schlafen(65)
        winapi.taste("Enter", True)
    finally:
        winapi.eingaben_sperren(False)
    _setzen(ue("Beitritt in GTA bestätigt"), "ok", (ue("Lobby beigetreten"), ue("Beitritt in GTA bestätigt")))
    # Wunsch 17.12.: danach in GTA bleiben (nicht zurück zum Hub)


AFK_ZURUECK_MAX = 150000      # ms: so lange darf GTA nach dem AFK-Bildschirm laden
_nachsehen_nr = 0
_laedt_nr = 0                   # Nummer des Nachsehens, solange GTA noch in die Lobby vom letzten F10 lädt
SPAETE_ENTER_MAX = 3
_spaete_enter = 0


def _nachsehen_starten(laedt: bool = False, gta_zu: bool = False) -> None:
    """1.1.33: Nach „lädt“ ist der Beitritt fertig gemeldet. Wirft GTA danach eine Fehlermeldung (Sitzung weg …),
    kommt eine zweite Karte. Endet nach GTA_NACHSEHEN, sobald ein neuer Beitritt startet oder GTA zu ist.
    1.1.37 (Wunsch 21.12.): Ist die Ladeanzeige wieder weg, steht im Hub „In der Crew-Lobby angekommen“ statt
    weiter „GTA betritt die Crew-Lobby …“. laedt = die Ladeanzeige war beim Start schon zu sehen."""
    global _nachsehen_nr, _laedt_nr
    _nachsehen_nr += 1
    nr = _nachsehen_nr
    _laedt_nr = nr if laedt else 0

    def angekommen(text: str) -> None:
        if nr == _nachsehen_nr and not laeuft and meldung_art == "ok":
            _setzen(text, "ok")

    def lauf():
        global _spaete_enter, _laedt_nr
        ganz = ende = clock.jetzt() + (GTA_NACHSEHEN_START if gta_zu else GTA_NACHSEHEN)
        n, lud, ohne = 0, laedt, 0
        frage, voll_n, da = 0, 0, False
        gesehen = not gta_zu                     # GTA war zu: erst warten, bis sein Fenster kommt
        # 1.1.103: Der Beitreten-Lauf ist hier meist noch nicht ganz zu Ende (laeuft) – ohne das Warten hörte das Nachsehen
        # sofort wieder auf und sah die späte Warteschlangen-Frage nie
        while laeuft and nr == _nachsehen_nr:
            time.sleep(0.02)
        while clock.jetzt() < ende and nr == _nachsehen_nr and not laeuft:
            clock.schlafen(GTA_NACHSEHEN_TAKT)
            g = winapi.gta_fenster()
            if not g:
                if gesehen:
                    return
                continue
            gesehen = True
            try:
                t, ecke = _gta_text(g, ecke=True)
            except Exception:
                return
            frage = frage + 1 if _spaete_frage(t) else 0
            if frage:                                        # 1.1.102: zweimal gelesen -> Enter
                if frage >= 2 and nr == _nachsehen_nr and not laeuft:
                    if _spaete_enter >= SPAETE_ENTER_MAX:
                        return                               # GTA nimmt Enter nicht an: nicht endlos drücken
                    _spaete_enter += 1
                    protokoll("Crew: GTA fragt noch nach: " + _kurz_text(t))
                    _enter_in_gta(g)
                    frage = 0                                # weiter achten: danach kann noch „Sitzung voll“ kommen
                continue
            voll_n = voll_n + 1 if warteschlange_frage(t) else 0
            if voll_n:                                       # 1.1.103: Nein, dann warten, bis ein Platz frei ist
                if voll_n >= 2 and nr == _nachsehen_nr and not laeuft:
                    if _schlange_ablehnen(g):
                        if nr == _nachsehen_nr and not laeuft:       # nicht, wenn gerade F10 kam
                            _auf_platz_warten()
                    elif beitreten_rueckmeldung:
                        beitreten_rueckmeldung(False, ue("Sitzung ist voll"), ue("Warteschlange bitte selbst mit Esc ablehnen"))
                    return
                continue
            if gta_laedt(ecke) or gta_laedt(t):
                lud, ohne, da, ende = True, 0, False, ganz
                _laedt_nr = nr if nr == _nachsehen_nr else _laedt_nr
            elif lud:
                ohne += 1
                if ohne >= 2 and not gta_fehler(t):          # zweimal hintereinander keine Ladeanzeige: drin
                    protokoll("Crew: Ladeanzeige ist weg – in der Lobby angekommen")
                    angekommen(ue("In der Crew-Lobby angekommen"))
                    _laedt_nr = 0 if _laedt_nr == nr else _laedt_nr
                    lud, da = False, True                    # noch kurz auf die Warteschlangen-Frage achten
                    ende = min(ende, clock.jetzt() + GTA_NACH_ANKUNFT)
            n = n + 1 if gta_fehler(t) and not da else 0     # angekommen: „fehlgeschlagen“ gehört dann zum Spiel
            if n >= 2 and nr == _nachsehen_nr and not laeuft:
                _setzen(ue("GTA meldet beim Laden einen Fehler: {1}", _kurz_text(t)), "fehler")
                if beitreten_rueckmeldung:
                    try:
                        beitreten_rueckmeldung(False, ue("Beitritt fehlgeschlagen"), ue("GTA: {1}", _kurz_text(t, 70)))
                    except Exception as e:
                        protokoll(f"Crew: Rückmeldung ging nicht ({e!r})")
                return
        if clock.jetzt() >= ende and not da:                  # lange nichts Auffälliges: „betritt …“ nicht ewig stehen lassen
            angekommen(ue("Lobby beigetreten"))
    threading.Thread(target=lauf, daemon=True, name="Crew-Nachsehen").start()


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
commend_rueckmeldung = None   # vom Hub gesetzt: (ok, titel, text) -> Ton + Meldung über GTA (Wunsch 20.12.)
_rueckmelden = False          # F11 / „Crew commenden“ läuft: das Ende bekommt Ton + Meldung


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower().replace("i", "l").replace("o", "0"))


NAMEN_MAX = 6                 # so viele Schreibweisen probiert der Hub höchstens in Discords Suche


def schreibweisen(name: str) -> list:
    """1.1.60 (22.12.: „lk_devito“ kam als „Ik_devito“ an): In GTAs Schrift sehen l/I und 0/O gleich aus. Discords
    Suche braucht aber den genauen Namen -> der gelesene Name zuerst, dann die verwechselbaren Fassungen."""
    erg, gesehen = [], set()
    formen = (lambda t: t, lambda t: t.replace("I", "l"), lambda t: t.replace("l", "I"))
    nullen = (lambda t: t, lambda t: re.sub("[Oo]", "0", t), lambda t: t.replace("0", "o"))
    for n in nullen:
        for f in formen:
            v = n(f(name))
            if v and v.lower() not in gesehen:       # Groß/klein ist Discord egal
                gesehen.add(v.lower())
                erg.append(v)
    return erg[:NAMEN_MAX]


def gleicher_spieler(a: str, b: str) -> bool:
    import difflib
    x, y = _norm(a), _norm(b)
    return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85)


def namenskern(name: str) -> tuple:
    """-> (Kern wie geschrieben, Ziffern am Ende): „__Rider_77“ -> („Rider“, „77“). Viele heißen in Discord wie in GTA,
    nur mit anderer Zahl oder ohne."""
    t = re.sub(r"^[\W_]+|[\W_]+$", "", name or "")
    m = re.search(r"\d+$", t)
    zahl = m.group(0) if m else ""
    return re.sub(r"[\W_]+$", "", t[:len(t) - len(zahl)]), zahl


KERN_MIN = 4                                  # kürzere Namenskerne sagen nichts aus


def gleicher_kern(a: str, b: str) -> bool:
    """Gleicher Name bis auf die Zahl am Ende?"""
    x, y = _norm(namenskern(a)[0]), _norm(namenskern(b)[0])
    return len(x) >= KERN_MIN and x == y


def zahl_passt(a: str, b: str) -> bool:
    """Haben beide am Ende eine Zahl, muss sie gleich sein – sonst sind es wohl zwei Leute."""
    m, n = namenskern(a)[1], namenskern(b)[1]
    return not m or not n or m == n


# --- Feste Namen (1.1.86, 23.12.): Wer in Discord anders heißt als in GTA, wird einmal zugeordnet. Der Anzeigename darf
# sich danach ändern: beim ersten Treffer merkt sich der Hub den Benutzernamen und sucht ab dann nur noch nach dem.
FEST = "CommendNamen"                         # Abschnitt in hub.ini: GTA-Name = Benutzername (oder -)|Name in Discord
commend_fehlt = []                            # beim letzten Commend nicht in Discord gefunden (Liste in der Commend-Kachel)
commend_fehlt_um = 0.0                        # wann das war
NACHHOLEN_MAX = 60 * 60000                    # ms: so lange danach lässt sich der Commend noch nachholen
fest_stand = 0                                # zählt hoch, sobald sich die festen Namen ändern


def feste_namen() -> dict:
    """{GTA-Name: (eingetragener Discord-Name, gelernter Benutzername oder "")}"""
    erg = {}
    for gta, w in ini.abschnitt_lesen(INI, FEST).items():
        konto, _, dc = w.partition("|")              # Anzeigenamen dürfen selbst ein | enthalten, Benutzernamen nie
        if dc.strip():
            erg[gta] = (dc.strip(), "" if konto.strip() == "-" else konto.strip())
    return erg


def fester_name(name: str) -> tuple:
    """-> (GTA-Name im Eintrag, Discord-Name, Benutzername) oder (). l/I und 0/O zählen als gleich, sonst genau."""
    for gta, (d, konto) in feste_namen().items():
        if _norm(gta) and _norm(gta) == _norm(name):
            return gta, d, konto
    return ()


def offene_namen() -> list:
    """Beim letzten Commend nicht gefunden und noch nicht zugeordnet."""
    return [n for n in commend_fehlt if not fester_name(n)]


def fehlte(name: str) -> bool:
    return bool(name) and any(_norm(n) == _norm(name) for n in commend_fehlt)


def nachholen_geht() -> bool:
    return bool(commend_fehlt) and clock.jetzt() - commend_fehlt_um < NACHHOLEN_MAX


def nachholbar() -> tuple:
    """Feste Namen, die beim letzten Commend noch fehlten."""
    return tuple(g for g in feste_namen() if fehlte(g)) if nachholen_geht() else ()


def fester_name_setzen(gta: str, discord: str, konto: str = "") -> None:
    """discord leer = Zuordnung löschen."""
    global fest_stand
    fest_stand += 1
    alt = fester_name(gta)
    if alt and alt[0] != gta:
        ini.loeschen(INI, FEST, alt[0])
    if discord:
        ini.schreiben(INI, FEST, gta, f"{konto or '-'}|{discord}")
    else:
        ini.loeschen(INI, FEST, gta)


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
    dem Zeilenplatz zugeordnet, auf dessen Höhe er steht. Die Profilbilder bekommt die Texterkennung nie zu sehen.
    erwartet: so viele Zeilen hat die Pixel-Prüfung gezählt – reicht der erste Durchgang, entfällt der zweite."""
    import cv2
    import numpy as np
    H, W = bgra.shape[:2]
    hls = cv2.cvtColor(np.ascontiguousarray(bgra[:int(0.65 * H), :int(0.45 * H), :3]), cv2.COLOR_BGR2HLS)
    plaetze = {k: f for k in range(ZEILEN_JE_SEITE) if (f := _platz_farbe(hls, H, k))}
    aus = bgra[0:int(H * 0.62), 0:min(W, int(H * 0.47)), :3].copy()
    # 1.5.22: Unter der Kopfzeile alles bis zum Farbstreifen abdecken – aus einem Profilbild wurde sonst ein Buchstabe
    # vor dem Namen („A_“), und so fand Discord niemanden
    # (mit der Farbe der Zeile gleich daneben: eine harte Kante verschluckt den ersten Buchstaben)
    y0, x0 = int(KOPF_Y[1] * H), int(NAME_X[0] * H)
    aus[y0:, :x0] = aus[y0:, x0:x0 + 1]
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
            t = t.strip()
            if len(re.sub(r"\W", "", t)) < 2:
                continue                          # nur ein Zeichen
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
    ende = clock.jetzt() + LISTE_MAX
    ref, seit, best = None, 0.0, (None, None, None)
    while True:
        a = vision.fenster(g)
        if a is not None:
            p_ = listen_profil(a.bgra)
            m = schrift_bild(a.bgra)
            if liste_offen(p_) and (alt is None or _schrift_anders(m, alt) > SCHRIFT_NEU):
                if ref is not None and _gleiches_profil(p_, ref[1]) and _schrift_anders(m, ref[2]) < SCHRIFT_GLEICH:
                    if clock.jetzt() - seit >= LISTE_RUHIG:
                        return a.bgra, p_, m
                else:
                    ref, seit = (a.bgra, p_, m), clock.jetzt()
                best = (a.bgra, p_, m)
            else:
                ref = None
        if clock.jetzt() >= ende:
            return best                          # letzte offene Liste (oder nichts)
        clock.schlafen(LISTE_TAKT)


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
    """Dein Name in GTA = Rockstar-Name (Wunsch 20.12.: nicht der Steam-Name – der kann ganz anders heißen). Gelernt
    aus dem Log des Rockstar Launchers; noch unbekannt -> der gerade im Launcher angemeldete, sonst der Hub-Name."""
    try:
        from Module import accounts
        k = accounts.aktiv() or {}
        if k.get("rockstar"):
            return k["rockstar"]
        r = accounts.rockstar_angemeldet() if accounts._launcher_seit() else None
        return r[0] if r else k.get("name", "")
    except Exception:
        return ""


def _c_setzen(text: str, art: str = "info") -> None:
    global commend_meldung, commend_art
    commend_meldung, commend_art = text, art
    protokoll("Crew-Commend: " + text)


def commend_ende(text: str, art: str = "warn", details: str = "") -> None:
    """Letzte Meldung eines Commend-Laufs. Beim Senden (F11 / Knopf) zusätzlich Ton + Meldung über GTA:
    art "ok" = gesendet, sonst nicht. details = kurze zweite Zeile (Namen bzw. Grund; leer = text)."""
    global _rueckmelden
    _c_setzen(text, art)
    if not _rueckmelden:
        return
    _rueckmelden = False
    if commend_rueckmeldung:
        ok = art == "ok"
        try:
            commend_rueckmeldung(ok, ue("Commend gesendet") if ok else ue("Kein Commend gesendet"),
                                 details or text.lstrip("✓ ").strip())
        except Exception as e:
            protokoll(f"Crew-Commend: Rückmeldung ging nicht ({e!r})")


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
        ende = clock.jetzt() + GTA_VOR_ENTER
        while winapi.vordergrund() != g and clock.jetzt() < ende:
            clock.schlafen(20)
        if winapi.vordergrund() == g:
            clock.schlafen(Z_NACH_FOKUS)          # GTA nimmt Tasten erst kurz nach dem Fokus an
    if winapi.vordergrund() != g:
        return False
    vk = winapi.user32.MapVirtualKeyW(Z_SC, 1) or 0x5A
    name = f"vk{vk:02X}sc{Z_SC:03X}"
    winapi.eingaben_sperren(True)
    try:
        winapi.taste(name, False)
        clock.schlafen(65)
        winapi.taste(name, True)
    finally:
        winapi.eingaben_sperren(False)
    return True


def _commend(senden: bool = False) -> None:
    global commend_laeuft, commend_text, commend_namen, _rueckmelden
    _rueckmelden = senden
    vorher = winapi.vordergrund()
    try:
        ich = eigener_name()
        if not ich:
            commend_ende(ue("Dein Rockstar-Name ist unbekannt – Steam anmelden und GTA einmal starten"), "fehler")
            return
        g = winapi.gta_fenster()
        if not g:
            commend_ende(ue("GTA läuft nicht"), "fehler")
            return
        _c_setzen(ue("Lese die Spielerliste …"))
        threading.Thread(target=ocr.starten, daemon=True).start()   # Texterkennung startet, während GTA die Liste zeigt
        bilder = []
        a0 = vision.fenster(g)
        p0 = listen_profil(a0.bgra) if a0 is not None else None
        if not (p0 and liste_offen(p0)):         # Liste schon offen -> kein Z nötig
            if not _z_druecken(g):
                commend_ende(ue("GTA kam nicht nach vorne"), "warn")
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
            commend_ende(ue("Keine Spielerliste erkannt – ist GTA Online offen?"), "warn")
            return
        eigen = eigene_zeile(alle, ich)
        if eigen and ohne_org(eigen):
            commend_ende(ue("Du bist gerade in keiner CEO/MC – abgebrochen"), "fehler")
            return
        grp = gruppe(alle, ich)
        if grp is None:
            commend_ende(ue("{1} steht nicht in der Liste – bist du in einer CEO/MC?", ich), "warn")
            return
        if not grp:
            commend_ende(ue("Du bist allein in deiner CEO/MC – niemand zu commenden"), "warn")
            return
        commend_text, commend_namen = befehl(grp), list(grp)
        mehr = len(grp) - COMMEND_MAX
        _c_setzen(ue("{1} Spieler in deiner Organisation: {2}", len(grp), ", ".join(grp[:COMMEND_MAX]))
                  + (ue(" – nur die ersten {1} passen in /commend", COMMEND_MAX) if mehr > 0 else ""), "ok")
        if senden and commend_absenden:
            _c_setzen(ue("Schicke /commend für {1} Spieler …", min(len(grp), COMMEND_MAX)))
            commend_absenden(grp)
        elif senden:
            commend_ende(ue("Der Kanal-Spiegel ist nicht bereit – nichts gesendet"), "warn")
    except Exception as e:
        commend_ende(ue("Fehler: {1}", repr(e)), "fehler")
    finally:
        commend_laeuft = False
        if vorher and winapi.existiert(vorher) and winapi.vordergrund() != vorher:
            winapi.aktivieren(vorher)

