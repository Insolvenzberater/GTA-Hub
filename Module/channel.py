"""Kanal-Spiegel (Wunsch 13.12.): den Crew-Kanal aus Discord im Hub und als Overlay über GTA zeigen – und
aus dem Hub hineinschreiben, ohne GTA zu verlassen.

Quelle „browser“ (Standard, Wunsch 13.12.): dein Standardbrowser mit eigenem Discord-Profil, unsichtbar im
Crew-Kanal (webchannel.py) –
unabhängig davon, was du in der Discord-App anschaust. Gelesen und geprüft wird über die Windows-Bedienungshilfen
(exakter Text, Kanal-ID aus der Adresse), keine Bilderkennung. Quelle „app“: dieselbe Lesart in der Discord-App
(dann muss sie den Crew-Kanal zeigen); geht das nicht, die alte Bilderkennung unten.

Bilderkennung (Rückfall), wie bei „Crew-Lobby beitreten“ ohne Bot und ohne Discord-Token:
- Lesen: alle TAKT ms ein Bild vom Discord-Fenster (PrintWindow, geht auch im Hintergrund / auf dem 2. Monitor)
  und Windows-Texterkennung. Der Text der Nachrichten beginnt genau dort, wo der Platzhalter im Eingabefeld
  steht („Nachricht in "…" senden“ / „Nachricht an #…“) – nur Zeilen an dieser Kante zählen, alles andere
  (Mitgliederliste, Stream-Bild, Knöpfe) fällt weg. Der Platzhalter verrät auch, welcher Kanal offen ist.
- Senden: Discord kurz nach vorne, ins leere Eingabefeld klicken, Text tippen, Enter, zurück zum vorigen Fenster.
  Nur wenn im Eingabefeld der Platzhalter steht (also nichts angefangen ist) und der Kanal der gemerkte
  Crew-Kanal ist – sonst wird nichts geschickt.
"""
import contextlib
import json
import os
import re
import threading
import time

from Lib import clipboard, vision, emojis, gta, ini, ocr, paths, profileranks, ranks, winapi, clock
from Lib.files import tauschen
from Lib.log import protokoll
from Lib.language import ue
from Module import crew, webchannel

TAKT = 2000                 # so oft liest der Hub das Discord-Fenster
BLICK_TAKT = 50             # im Browser dazwischen: so oft nachsehen, ob unten etwas Neues steht (Blick ~1 ms)
NACH_SENDEN = 700           # nach dem Senden über die Discord-App: so lange bis zum nächsten Lesen
# 1.3.15 (26.12. gemessen: fest im Kanal nach 0,3–0,6 s, manchmal über 0,8 s – und dann kam das nächste Lesen erst 2 s später)
EIL_TAKT = 100              # nach dem Abschicken im Browser: so oft nachsehen, bis die Nachricht im Kanal steht
EIL_MAX = 6000              # … höchstens so lange
SCHREIBT_MS = 4000          # zuletzt im Chatfeld getippt -> so lange keine Fotos von Smileys und Bildern
NACH_AKTIV = 150            # Discord vorne -> so lange bis zum Klick ins Eingabefeld
FOKUS_MAX = 1000            # so lange darf es dauern, bis Discord wirklich vorne ist
NACH_KLICK = 80             # Klick ins Eingabefeld -> tippen
VOR_ENTER = 60              # getippt -> Enter
NACH_ENTER = 150            # Enter -> zurück zum vorigen Fenster
NACH_LINK = 1500            # „Kanal öffnen“: Link -> Discord hat den Kanal gezeichnet
MAX_ZEICHEN = 500
UNTEN_VERSUCHE = 3
NACH_OBEN = 700             # ms: so lange lädt Discord ältere Nachrichten nach, dann neu lesen          # so oft pro Lesen nach unten (Discord lädt beim Scrollen ans Ende ggf. nach)
NACH_UNTEN = 350            # danach neu lesen (Discord braucht kurz zum Nachladen)
BEITRITT_WECKEN = 45000     # 18.12.: so lange auf den geweckten Browser warten (Start + Discord laden ~10–25 s)
BEITRITT_TAKT = 700         # dabei alle 0,7 s nachsehen (ein Lesen dauert selbst ~0,1–0,3 s)
NACHRICHTEN_MAX = 40        # so viele stehen im Spiegel (daten["nachrichten"])
LESEN_MAX = 200             # so viele liest der Browser-Spiegel (alles, was Discord bereithält, ~60) – für den Verlauf
ARCHIV_MAX = 400            # so viele ältere merkt sich der Verlauf (Overlay: ↑ blättert dorthin)

# Platzhalter im leeren Eingabefeld (Discord deutsch / englisch)
EINGABE = re.compile(r"^\s*(?:nachricht\s+(?:an|in)|message)\s+(.+?)(?:\s+senden)?\s*$", re.IGNORECASE)
# Zeit am Ende der Kopfzeile einer Nachricht: „gestern um 22:17 Uhr“, „heute um 10:07 Uhr“, „12.12.2026 22:17“,
# „Today at 10:07 AM“, „12/12/2026 10:07 PM“ – oder nur „22:20“ (halb verdeckt)
ZEIT = re.compile(r"(?:(?:heute|gestern|today|yesterday)\s*(?:um|at)\s*|\d{1,2}[./]\d{1,2}[./]\d{2,4},?\s*)?"
                  r"(\d{1,2})[:.](\d{2})(?:\s*(?:uhr|am|pm))?\s*$", re.IGNORECASE)
ZEIT_SICHER = re.compile(r"heute|gestern|today|yesterday|uhr|am$|pm$|\d{1,2}[./]\d{1,2}[./]\d{2,4}", re.IGNORECASE)
WEG = re.compile(r"schreibt\b|schreiben\b|tippt\b|is\s+typing|are\s+typing|several\s+people|liest\s+[äa]ltere|"
                 r"neue\w?\s+nachrichten|new\s+messages|viewing\s+older|jump\s+to\s+present", re.IGNORECASE)
ABZEICHEN = re.compile(r"(?:\s+[•·ö©®9|]?\s*[A-Z0-9]{2,5})+$")     # Server-Tags / Plattform hinter dem Namen
KANTE = (-12, 28)           # Abstand zur Textkante (Platzhalter): Text beginnt dort, Antworten 20 px weiter rechts
GLEICHE_ZEILE = 150         # Name und Zeit sind getrennte Stücke derselben Zeile (dazwischen Abzeichen) – höchstens
                            # so weit auseinander (Bild 13.12.: „Name [TAG] [PC] gestern um …“ = 91 px)
ANTWORT_AB = 10             # Antwort-Vorschau über einer Kopfzeile steht ~20 px rechts der Textkante

# Zustand für die Oberfläche
daten = {"kanal": "", "nachrichten": [], "hinweis": "", "art": "info", "stand": 0, "gelesen": 0.0, "anmelden": False}
sendet = False
REIHE_MAX = 5                # so viele Nachrichten dürfen aufs Abschicken warten
_reihe, _reihe_lock = [], threading.Lock()
nicht_raus = []              # (Text, Bild), die nicht abgeschickt werden konnten: das Chatfeld bietet den letzten wieder an
meldung = ""
meldung_art = "info"
neu_da = lambda: None        # vom Hub gesetzt: es gibt Neues zu zeigen
pause_wenn = lambda: False   # vom Hub gesetzt: solange ein Skript Tasten schickt / OCR braucht, nicht lesen

_lock = threading.Lock()
_wecken = threading.Event()
_eil_bis = 0.0               # bis dahin wird im EIL_TAKT gelesen
_eil_nach = 0                # neueste Nachricht beim Abschicken
_getippt_um = -1e9
_laeuft = False
_eingabe = None              # (x, y) Mitte des Platzhalters im Discord-Bild beim letzten Lesen
_leser = webchannel.Leser()    # Bedienungshilfen: Dokument, Nachrichtenliste, Eingabefeld (gemerkt)
_leser.eilig = lambda: _eilig()
_leser_lock = threading.RLock()
_unten_log = 0.0             # „nicht ganz unten“ höchstens einmal pro Minute ins Protokoll
_leiste_log = False          # Feld-Umgebung nur einmal pro Lauf ins Protokoll
_archiv = {}                 # Nachrichten-ID -> Nachricht (Browser): Verlauf fürs Overlay
_archiv_kanal = ""
_verlaeufe = {}              # Name -> Farben seines Verlaufs von links nach rechts (Nitro/Sonderrollen)
_neulinge = set()            # Namen, die sicher keine Rollenfarbe haben
_farben = {}                 # Name -> Discord-Rollenfarbe "RRGGBB" (Browser; "" = keine)
ich = ""                     # eigener Discord-Name (Browser, Benutzerbereich unten links) – für den Chat-Ton
_war_login = False           # der Browser stand auf der Discord-Anmeldeseite (danach einmal neu starten)
_verlauf = False             # Overlay blättert gerade im Verlauf -> Browser nicht nach unten holen
_runter = 0                  # nach dem Blättern: so oft noch ganz nach unten holen
_anmelde_modus = False       # Browser wurde zum Anmelden gezeigt -> nach dem Anmelden wieder verstecken
_neustart_bis = 0.0          # Browser landet in einem anderen Kanal: höchstens so oft neu starten
_letzter_link = None
_start_erlaubt = False       # Spiegel gerade im Hub eingeschaltet: Browser darf auch mit GTA vorne starten
RUHE_NACH = 60000            # ms: so lange nach GTA-Ende läuft der unsichtbare Browser noch, dann zu (Wunsch 18.12.)
_ruht = False                # Browser zu, weil GTA nicht läuft – startet wieder, sobald GTA da ist
_wach_bis = 0.0              # bis dahin keine Pause: nach „Crew-Lobby beitreten“ startet GTA über die Einladung
BEITRITT_WACH = 300000       # ms: so lange nach dem Beitreten wach bleiben, auch wenn GTA noch nicht da ist
_gta_weg_seit = 0.0
afk = lambda: False          # vom Hub gesetzt: läuft gerade etwas, bei dem niemand am PC sitzt (AFK-Cashflow, Arena-Grind, Bot)?
AFK_RUHE_NACH = 15000        # ms: so lange nach dem Start eines AFK-Skripts geht der Browser zu (Wunsch 25.12.)
_afk_ruht = False            # Browser zu, weil ein AFK-Skript läuft
_afk_seit = 0.0
NEUSTART_PAUSE = 60000
NACH_EINGABE_MAX = 600       # getippt -> so lange darauf warten, dass genau der Text im Eingabefeld steht
ERWAEHNEN_MAX = 1200         # @Name getippt -> so lange auf Discords Liste warten, sonst bleibt es beim getippten Text
ERWAEHNEN_NACH = 800         # Eintrag gewählt -> höchstens so lange, bis das Feld ihn zeigt
BILD_MAX = 5000              # eingefügt -> so lange darauf warten, dass das Bild am Eingabefeld hängt
ABGESCHICKT_MAX = 900        # Enter -> so lange darauf warten, dass das Eingabefeld wieder leer ist


# --- Einstellungen ------------------------------------------------------------------------------------------------
def an() -> bool:
    return ini.lesen(crew.INI, "Crew", "Spiegel", "0") == "1"


def an_setzen(wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Spiegel", "1" if wert else "0")
    global _start_erlaubt
    if wert:
        _start_erlaubt = True
        starten()
        _wecken.set()
    else:
        _setzen_daten(nachrichten=[], hinweis="", art="info", anmelden=False)
        threading.Thread(target=webchannel.beenden, daemon=True).start()   # unsichtbarer Browser nie ohne Spiegel


def quelle() -> str:
    """„browser“ (unsichtbar, eigenes Discord-Profil) – oder „app“ (Discord-App), nur wenn es keinen passenden Browser
    gibt. 1.1.67 (Wunsch 22.12.): entscheidet der Hub allein, nichts zum Auswählen."""
    return "browser" if webchannel.browser()[1] else "app"


def beenden() -> None:
    """Hub geht zu: den unsichtbaren Browser (eigenes Discord-Profil) schließen – dein normaler Browser bleibt."""
    try:
        webchannel.beenden()
    except Exception as e:
        protokoll(f"Kanal-Browser: Fehler beim Schließen {e!r}")


def overlay_an() -> bool:
    """Seit 18.12. kein eigener Knopf mehr: Overlay ist an, solange gespiegelt wird – F7 klappt es zum Punkt ein."""
    return True


# Wunsch 18.12.: Größe des Chats über GTA – in % des GTA-Bilds, Schrift in % (Seite Crew -> „Chat-Größe“)
# Wunsch 19.12.: Chat ~1,5 cm weiter nach rechts (viele kurze Nachrichten) – linke Kante rückt, rechts bleibt
GROESSE_STANDARD = {"breite": 19.5, "hoehe": 42, "oben": 26, "schrift": 100}  # sonst wie bis 1.0.11 (Wunsch 18.12.)


_groesse = None                                  # gemerkt (der Hub fragt jeden Takt)


def overlay_groesse() -> dict:
    """Wunsch 18.12.: keine Chat-Größe zum Einstellen mehr – ein fester, guter Chat (Werte wie 1.0.11)."""
    return dict(GROESSE_STANDARD)


def alte_ausblenden() -> bool:
    """Wunsch 18.12.: alte Nachrichten ganz ausblenden statt grau/klein stehen lassen."""
    return False                                         # fest: alte klein und grau (keine Einstellung mehr)


def eingeklappt() -> bool:
    """F7 (Wunsch 18.12.): Overlay eingeklappt – nur ein Punkt, der neue Nachrichten anzeigt."""
    return ini.lesen(crew.INI, "Crew", "OverlayZu", "0") == "1"


def eingeklappt_setzen(wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "OverlayZu", "1" if wert else "0")


def ton_an() -> bool:
    """Wunsch 20.12.: Chat-Töne (leiser „Plopp“ / Glocke bei @Erwähnung) – Standard an."""
    return ini.lesen(crew.INI, "Crew", "Ton", "1") != "0"


def ton_setzen(wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Ton", "1" if wert else "0")


def kanal_gewechselt(name: str) -> None:
    """Dropdown auf der Seite Crew: anderer Kanal gewählt -> Spiegel leeren, gleich im neuen Kanal lesen."""
    global _neustart_bis
    kanalname_setzen("")                           # Discord-App-Quelle: Namen im neuen Kanal neu lernen
    _neustart_bis = 0.0
    _setzen_daten(nachrichten=[], kanal="", hinweis=ue("Öffne {1} …", name), art="info")
    _wecken.set()


def kanalname() -> str:
    return ini.lesen(crew.INI, "Crew", "Kanal", "")


def kanalname_setzen(name: str) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Kanal", name)


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower().replace("i", "l").replace("o", "0"))


def gleicher_kanal(a: str, b: str) -> bool:
    import difflib
    x, y = _norm(a), _norm(b)
    return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85)


def passt() -> bool:
    """Zeigt Discord gerade den gemerkten Crew-Kanal?"""
    return bool(daten["kanal"]) and not daten["hinweis"] if _uia_aktiv else gleicher_kanal(daten["kanal"], kanalname())


_uia_aktiv = False           # letztes Lesen kam über die Bedienungshilfen (Kanal sicher an der ID erkannt)


def _texte() -> dict:
    return {"beitreten": ue("🎮 GTA-Einladung – Beitreten"), "drin": ue("🎮 GTA-Einladung – beigetreten"),
            "abgelaufen": ue("🎮 GTA-Einladung – abgelaufen"), "beendet": ue("🎮 GTA-Einladung – Spiel beendet"),
            "laedt": ue("🎮 GTA-Einladung – lädt …"), "anhang": ue("📎 Anhang")}


def anhang_text(n: dict) -> str:
    """Zeile für etwas Angehängtes, das nicht als Bild im Chat steht (1.2.0, 24.12.: „Anhang“ klang zu allgemein)."""
    return {"gif": "🎬 GIF", "sticker": "✨ Sticker", "bild": ue("🖼 Bild"), "ton": ue("🎤 Sprachnachricht"),
            "video": ue("🎬 Video"), "datei": ue("📄 Datei"), "link": ue("🔗 Link")}.get(n.get("art", "")) \
        or (ue("📋 Karte") if n.get("karte") else ue("🖼 Bild") if n.get("bilder") else ue("👀 In Discord ansehen"))


EINLADUNG_ARTEN = ("beitreten", "drin", "abgelaufen", "beendet", "laedt")


def einladung_art(zeile: str, t: dict) -> str:
    """Spiegel-Zeile -> Art der Einladung („beitreten“ …) oder "" (keine Einladungszeile). Genau vergleichen:
    hinter dem Text darf nur „ · 4/32 Spieler“ stehen."""
    for art in EINLADUNG_ARTEN:
        if zeile == t[art] or zeile.startswith(t[art] + " ·"):
            return art
    return ""


# --- Zerlegen ------------------------------------------------------------------------------------------------------
def _kanal_aus(text: str) -> str:
    m = EINGABE.match(text or "")
    if not m:
        return ""
    return m.group(1).strip().strip("\"'„“”«»#@ ").strip()


def eingabe_finden(zeilen: list, hoehe: int):
    """Platzhalter im leeren Eingabefeld -> (kanal, x, y, b, h) oder None (Feld nicht da oder schon Text drin)."""
    kand = [(t, x, y, b, h) for t, x, y, b, h in zeilen if y > hoehe * 0.8 and _kanal_aus(t)]
    if not kand:
        return None
    t, x, y, b, h = max(kand, key=lambda e: e[2])
    return _kanal_aus(t), x, y, b, h


def _zeilen_zusammen(zeilen: list, kante: float) -> list:
    """Stücke derselben Zeile zusammensetzen (Name | Abzeichen | Zeit kommen getrennt) – nur Zeilen, die an der
    Textkante beginnen. -> [(text, x, y, h, nur_zeit)] von oben nach unten; nur_zeit: das letzte angehängte Stück
    ist nur eine Uhrzeit (Kopfzeile, deren „gestern um … Uhr“ halb verdeckt ist)."""
    links = [z for z in zeilen if kante + KANTE[0] <= z[1] <= kante + KANTE[1]]
    rest = [z for z in zeilen if z[1] > kante + KANTE[1] and not WEG.search(z[0])]   # nicht „Du liest ältere …“ anhängen
    aus = []
    for t, x, y, b, h in sorted(links, key=lambda e: e[2]):
        mitte, ende, teile = y + h / 2, x + b, [t]
        for t2, x2, y2, b2, h2 in sorted(rest, key=lambda e: e[1]):
            if abs((y2 + h2 / 2) - mitte) <= max(h, h2) * 0.8 and 0 <= x2 - ende <= GLEICHE_ZEILE:
                teile.append(t2)
                ende = x2 + b2
        nur_zeit = len(teile) > 1 and bool(re.fullmatch(r"\s*\d{1,2}[:.]\d{2}\s*", teile[-1]))
        aus.append((" ".join(teile).strip(), x, y, h, nur_zeit))
    return aus


def _autor(text: str, nur_zeit: bool = False) -> tuple:
    """Kopfzeile -> (name, "22:17") oder None. Eine bloße Uhrzeit am Ende zählt nur, wenn sie ein eigenes Stück
    rechts vom Namen war (sonst wäre „treffen um 22:20“ ein Name)."""
    m = ZEIT.search(text)
    if not m:
        return None
    vor = text[:m.start()].strip()
    if not vor or not (ZEIT_SICHER.search(m.group(0)) or nur_zeit):
        return None
    name = ABZEICHEN.sub("", vor).strip(" •·|") or vor
    return name, f"{int(m.group(1)):02d}:{m.group(2)}"


def zerlegen(zeilen: list, breite: int, hoehe: int) -> dict:
    """OCR-Zeilen des Discord-Fensters -> {"kanal", "eingabe": (x, y) oder None, "nachrichten": [...]}.
    Nachricht: {"autor", "zeit", "text": [Zeilen], "antwort": "@… …"}; "autor" leer = Rest einer Nachricht,
    deren Kopf über dem Bildrand liegt."""
    e = eingabe_finden(zeilen, hoehe)
    if not e:
        return {"kanal": "", "eingabe": None, "nachrichten": []}
    kanal, ex, ey, eb, eh = e
    oben = hoehe * 0.075                          # Kopfleiste mit dem Kanalnamen
    innen = [z for z in zeilen if oben < z[2] < ey - 4]
    einl = [(k[1][1], k[0]) for z in innen if (k := crew.einladung_finden([z]))]
    nachrichten, antwort = [], ""

    def anhaengen(t, y):
        if not nachrichten:
            nachrichten.append({"autor": "", "zeit": "", "text": [], "antwort": "", "y": y})
        nachrichten[-1]["text"].append(t)
    for text, x, y, h, nur_zeit in _zeilen_zusammen(innen, ex):
        if WEG.search(text):
            continue
        a = _autor(text, nur_zeit)
        if a:
            nachrichten.append({"autor": a[0], "zeit": a[1], "text": [], "antwort": antwort, "y": y})
            antwort = ""
            continue
        if antwort:                               # war doch keine Antwort-Vorschau (keine Kopfzeile danach)
            anhaengen(antwort, y)
            antwort = ""
        if x >= ex + ANTWORT_AB:                  # eingerückt: Antwort-Vorschau über der nächsten Kopfzeile
            antwort = text if text.startswith("@") else "@" + text
            continue
        anhaengen(text, y)
    if antwort:
        anhaengen(antwort, 0)
    for my, art in sorted(einl):                  # GTA-Einladung der Nachricht darüber zuordnen
        zeile = _texte()[art]
        ziel = [n for n in nachrichten if n["y"] <= my]
        if ziel:
            ziel[-1]["text"].append(zeile)
        elif nachrichten and not nachrichten[0]["autor"]:     # Kopf der Nachricht liegt über dem Bildrand
            nachrichten[0]["text"].insert(0, zeile)
        else:
            nachrichten.insert(0, {"autor": "", "zeit": "", "text": [zeile], "antwort": "", "y": my})
    for n in nachrichten:
        n.pop("y", None)
    return {"kanal": kanal, "eingabe": (ex + eb / 2, ey + eh / 2), "nachrichten": nachrichten[-NACHRICHTEN_MAX:]}


# --- Lesen im Hintergrund ------------------------------------------------------------------------------------------
def _setzen_daten(**k) -> None:
    with _lock:
        alt = (daten["kanal"], daten["nachrichten"], daten["hinweis"])
        daten.update(k)
        if (daten["kanal"], daten["nachrichten"], daten["hinweis"]) != alt:
            daten["stand"] += 1
        else:
            return
    neu_da()


def starten() -> None:
    global _laeuft
    if _laeuft:
        return
    _laeuft = True
    threading.Thread(target=_schleife, name="Kanal-Spiegel", daemon=True).start()


def _abwarten() -> None:
    """Bis zum nächsten Lesen: normal nach TAKT, geweckt oder bei einer neuen Nachricht sofort."""
    ende = clock.jetzt() + (EIL_TAKT if clock.jetzt() < _eil_bis else TAKT)
    while (rest := ende - clock.jetzt()) > 0:
        if _wecken.wait(min(rest, BLICK_TAKT) / 1000) or _neues():
            break
    _wecken.clear()


def _neues() -> bool:
    if not an() or sendet or quelle() != "browser" or _beitritt or _commend or _ruht or _afk_ruht or pause_wenn():
        return False
    if not _leser_lock.acquire(blocking=False):
        return False
    try:
        return _leser.neues()
    finally:
        _leser_lock.release()


def _schleife() -> None:
    try:
        if not crew.laeuft and winapi.wieder_sichtbar(crew.discord_fenster()):
            protokoll("Discord war nach einem Absturz noch unsichtbar – wieder normal")
        webchannel.alte_reste()
        webchannel.fremde_beenden()
    except Exception as e:
        protokoll(f"Kanal-Spiegel: Fehler beim Aufräumen {e!r}")
    while True:
        _abwarten()
        if not an() or sendet:
            continue
        try:
            if _afk_ruhen() or pause_wenn():
                continue
            lesen()
        except Exception as e:                    # nie den Hub mitreißen
            protokoll(f"Kanal-Spiegel: Fehler {e!r}")
            clock.schlafen(TAKT)


def lesen() -> dict:
    """Einmal lesen (Browser oder Discord-App) und den Spiegel setzen."""
    return _lesen_browser() if quelle() == "browser" else _lesen_app()


def _nr(n: dict) -> int:
    i = n.get("id") or ""
    return int(i) if i.isdigit() else 0


ERSETZT_MS = 30000           # vorläufige Kennung -> echte: liegen höchstens so weit auseinander


def _inhalt(n: dict) -> tuple:
    return (n.get("autor", ""), tuple(n.get("text") or ()), n.get("antwort", ""))


def getippt() -> None:
    """Vom Chatfeld bei jeder Änderung: gleich wird gesendet, bis dahin keine Fotos anfangen."""
    global _getippt_um
    _getippt_um = clock.jetzt()


def _eilig() -> bool:
    jetzt = clock.jetzt()
    return sendet or jetzt < _eil_bis or jetzt - _getippt_um < SCHREIBT_MS


def _eile_an() -> None:
    """Gerade abgeschickt: im EIL_TAKT nachsehen, bis sie im Kanal steht."""
    global _eil_bis, _eil_nach
    _eil_nach = max((_nr(n) for n in daten["nachrichten"]), default=0)
    _eil_bis = clock.jetzt() + EIL_MAX
    _wecken.set()


def _eile_pruefen(nachrichten: list) -> None:
    """Eigene neue Nachricht fest im Kanal (vorläufige sind hier schon aussortiert) -> wieder normaler Takt."""
    global _eil_bis
    if _eil_bis and any(_nr(n) > _eil_nach and von_mir(n) for n in nachrichten):
        _eil_bis = 0.0
        _wecken.set()                                # einmal gleich nochmal, jetzt mit Fotos (Smileys, Bilder)


def _ersetzt(archiv: dict, gelesen: list) -> list:
    """Beim Senden zeigt Discord deine Nachricht erst mit einer vorläufigen Kennung (Nonce) und ersetzt sie
    dann durch die echte – beide sind Snowflakes. Gemerkte Nachrichten, die jetzt fehlen, während dieselbe
    Nachricht (Autor, Text, Antwort) mit einer anderen Kennung keine 30 s daneben da ist -> Kennungen zum Löschen."""
    da = {n["id"] for n in gelesen if _nr(n)}
    gleich = {}
    for n in gelesen:
        if _nr(n):
            gleich.setdefault(_inhalt(n), []).append(_nr(n) >> 22)
    weg = []
    for k, n in archiv.items():
        if k in da or not k.isdigit():
            continue
        t = int(k) >> 22
        if any(abs(t - t2) <= ERSETZT_MS for t2 in gleich.get(_inhalt(n), ())):
            weg.append(k)
    return weg


def _ziel_daten(d: dict) -> None:
    """Gelesen über die Bedienungshilfen, Kanal passt: Spiegel setzen, Kanalnamen merken (für den Rückfall).
    Alle gelesenen Nachrichten mit ID kommen in den Verlauf (Discord-IDs sind nach Zeit sortiert)."""
    global _uia_aktiv, _archiv_kanal, ich
    _uia_aktiv = True
    if d["kanal"] and not gleicher_kanal(d["kanal"], kanalname()):
        kanalname_setzen(d["kanal"])
    neu = False
    # 1.2.3: noch nicht im Kanal – ihre Nummer ist vorläufig, Neues geriete sonst darunter. Bis dahin zeigt das Overlay
    # die wartende (Ladeschnecke) ganz unten.
    if any(n.get("unterwegs") for n in d["nachrichten"]):
        d = dict(d, nachrichten=[n for n in d["nachrichten"] if not n.get("unterwegs")])
    weg = {n["id"] for n in d["nachrichten"] if n.get("weg")}    # 1.1.81: überflüssige Bot-Nachrichten (botfilter)
    if weg:
        d = dict(d, nachrichten=[n for n in d["nachrichten"] if n["id"] not in weg])
    with _lock:
        for k in weg:
            if _archiv.pop(k, None):
                neu = True
        if d.get("kanal_id", "") != _archiv_kanal:
            _archiv.clear()
            _archiv_kanal = d.get("kanal_id", "")
            emojis.server_setzen(_server())
        for n in d["nachrichten"]:
            if _nr(n) and _archiv.get(n["id"]) != n:
                _archiv[n["id"]] = n
                neu = True
        for k in _ersetzt(_archiv, d["nachrichten"]):
            del _archiv[k]
            neu = True
        if len(_archiv) > ARCHIV_MAX:
            for k in sorted(_archiv, key=int)[:len(_archiv) - ARCHIV_MAX]:
                del _archiv[k]
        _farben_laden()
        f = d.get("farben") or {}
        vl = d.get("verlaeufe") or {}
        if any(_farben.get(k) != v or _verlaeufe.get(k) != vl.get(k) for k, v in f.items()):
            _farben.update(f)
            for k in f:
                if k in vl:
                    _verlaeufe[k] = vl[k]
                else:
                    _verlaeufe.pop(k, None)
            neu = True
            _aussehen_neu()
        if not _neulinge >= (d.get("grau") or set()):    # wer später eine Farbe bekommt: neuling() sieht die Farbe zuerst
            _neulinge.update(d["grau"])
            neu = True
            _aussehen_neu()
        ich = d.get("ich") or ich
    _setzen_daten(kanal=d["kanal"], nachrichten=d["nachrichten"][-NACHRICHTEN_MAX:], hinweis="", art="info",
                  anmelden=False, gelesen=clock.jetzt())
    _eile_pruefen(d["nachrichten"])
    if crew.wartet_auf_platz:
        global _lobby
        t = _texte()
        _lobby = (clock.jetzt(), crew.stand_aus(d["nachrichten"], lambda z: einladung_art(z, t)))
    if neu:
        with _lock:
            daten["stand"] += 1


def _namen_gleich(a: str, b: str) -> bool:
    """„_spieler123_“ (Name im Chat) = „spieler123“ (Benutzerbereich): ohne Zeichen außer Buchstaben/Ziffern."""
    na = re.sub(r"[\W_]+", "", (a or "").lower())
    return bool(na) and na == re.sub(r"[\W_]+", "", (b or "").lower())


# 1.1.34 (Wunsch 22.12.: im Chat stand der Discord-Name): Auf HeistTeams soll man sich wie in Rockstar nennen – Pflicht ist
# es nicht. Unten links zeigt Discord aber den Anzeigenamen, im Kanal steht ggf. ein anderer (Server-Name).
# Dann erkannte der Hub die eigenen Nachrichten nicht: die blasse „wird gesendet“-Nachricht blieb 25 s stehen, die echte
# kam daneben, und es gab einen Ton für die eigene Nachricht. Jetzt zählen als „ich“: der Discord-Name, der
# Rockstar-Name und jeder Name, unter dem eine gerade abgeschickte Nachricht im Kanal auftaucht (gelernt, gespeichert).
ICH_NAMEN_MAX = 6
_ich_gelernt = None            # [Name, …] aus hub.ini [Crew] IchNamen
_rockstar = ("", -1.0)         # (Name, wann gelesen)


def rockstar_name() -> str:
    """Eigener Rockstar-Name (Konten / Launcher) – 30 s gemerkt, das Lesen kostet."""
    global _rockstar
    if clock.jetzt() - _rockstar[1] > 30000 or _rockstar[1] < 0:
        try:
            _rockstar = ((crew.eigener_name() or "").strip(), clock.jetzt())
        except Exception:
            _rockstar = ("", clock.jetzt())
    return _rockstar[0]


def _gelernt() -> list:
    global _ich_gelernt
    if _ich_gelernt is None:
        w = ini.lesen(crew.INI, "Crew", "IchNamen", "")
        _ich_gelernt = [x for x in w.split("|") if x.strip()][:ICH_NAMEN_MAX]
    return _ich_gelernt


def ich_lernen(name: str) -> None:
    """Unter diesem Namen stand gerade die eigene, abgeschickte Nachricht im Kanal -> künftig „ich“."""
    name = (name or "").strip()
    if not name or von_mir({"autor": name}):
        return
    neu = ([name] + _gelernt())[:ICH_NAMEN_MAX]
    _gelernt()[:] = neu
    try:
        paths.daten_anlegen()
        ini.schreiben(crew.INI, "Crew", "IchNamen", "|".join(neu))
    except Exception:
        pass
    protokoll(f"Kanal: „{name}“ bist du (deine Nachricht kam unter diesem Namen an)")


def ich_namen() -> list:
    return [x for x in (ich, rockstar_name(), *_gelernt()) if x]


def von_mir(n: dict) -> bool:
    a = n.get("autor", "")
    return bool(a) and any(_namen_gleich(a, x) for x in ich_namen())


def anzeige_name(n: dict) -> str:
    """Name im Chat (Overlay/Hub): genau wie im Discord-Kanal (der Server-Spitzname). 1.1.39 (Wunsch 21.12.): auch
    eigene Nachrichten – vorher stand dort der Rockstar-Name aus dem Hub, der vom Kanal abweichen kann."""
    return (n.get("autor") or "").strip()


# Wunsch 20.12.: Helfer-Gesuche erkennen. Aus dem echten Kanal-Verlauf (20.12., 124 Nachrichten): fast immer
# „LF“ + Zahl (+ Geschäft) – „LF 1 bunker“, „lf 3 weed“, „LF3 coke“, „lf 1-2 weed“ –, seltener als Frage („Can we sale
# acid lab ?“, „need help selling“). Angebote („ANYONE NEED HELP??“) und Antworten („inv“) zählen nicht.
_GESUCH = re.compile(
    r"\blf\s*\d+(?:\s*[-/]\s*\d+)?\b"                         # LF3, lf 1-2, LF 1
    r"|\blf\s*(?:help|helpers?|ppl|people|more|crew|players?|someone|anyone|sell|sale|cayo|heist|bunker|coke|weed|meth|"
    r"cash|counterfeit|docs?|acid|nightclub|nc|hangar|cargo|crates?|salvage|mc|biker|ceo)\b"
    r"|\blfg\b|\bneed\s+\d+(?:\s+more)?\b"
    r"|\blooking\s+for\s+(?:\d+|help|helpers?|people|ppl|some(?:one|body)?|a\s+few|players?|crew)\b"
    r"|\b(?:i|we)?\s*need\s+(?:\d+\s+)?(?:help|helpers?|more\s+(?:people|ppl|players?)|people|ppl|players?)\b"
    r"|\bhelp\s+(?:me\s+|us\s+)?(?:sell|selling|with\s+(?:a\s+|my\s+|the\s+)?(?:sell|sale|heist|cayo))\b"
    r"|\b(?:can|could|will|would)\s+(?:some(?:one|body)|anyone|any1|u|you|we|ya)\s+(?:help|sell|sale)\b"
    r"|\bwho\s+(?:wants?|can|could)\s+(?:to\s+)?help\b"
    r"|\bsuche?\s+(?:\d+|hilfe|helfer|leute|spieler)\b|\bbrauche?\s+(?:\d+\s+)?(?:hilfe|helfer|leute)\b",
    re.IGNORECASE)
_ANGEBOT = re.compile(r"\b(?:anyone|any1|anybody|who|u|you)\s+(?:still\s+)?needs?\s+(?:a\s+)?help", re.IGNORECASE)


def sucht_hilfe(n: dict) -> bool:
    """Sucht jemand Helfer (LF3 coke, need help selling …)? Eigene Nachrichten nie."""
    if von_mir(n):
        return False
    t = " ".join(z for z in (n.get("text") or []) if not z.startswith("🎮"))
    return bool(t) and len(t) <= 160 and bool(_GESUCH.search(t)) and not _ANGEBOT.search(t)


def an_mich(n: dict) -> bool:
    """Wunsch 20.12.: Nachricht erwähnt dich (@Name) oder antwortet auf dich (für den markanteren Chat-Ton)."""
    namen = ich_namen()
    if not namen or von_mir(n):
        return False
    wer = (n.get("antwort") or "").split(" ", 1)[0]
    if wer.startswith("@") and any(_namen_gleich(wer[1:], x) for x in namen):
        return True
    return any(w.startswith("@") and any(_namen_gleich(w[1:], x) for x in namen)
               for z in (n.get("text") or []) for w in z.split(" "))


def antwort_an_mich(n: dict) -> bool:
    """1.1.56 (Wunsch 21.12.): Nachricht ist eine Discord-Antwort auf DEINE Nachricht (nicht nur @Erwähnung)."""
    namen = ich_namen()
    if not namen or von_mir(n):
        return False
    wer = (n.get("antwort") or "").split(" ", 1)[0]
    return wer.startswith("@") and any(_namen_gleich(wer[1:], x) for x in namen)


def farbe(autor: str) -> str:
    """Discord-Rollenfarbe eines Namens ("RRGGBB") – leer, wenn keine bekannt (Discord-App oder Standardname)."""
    with _lock:
        return _farben.get((autor or "").strip(), "")


def farbverlauf(autor: str) -> tuple:
    """Farben eines Namens mit Farbverlauf von links nach rechts – () = einfarbig oder unbekannt."""
    with _lock:
        return _verlaeufe.get((autor or "").strip(), ())


_rang_server = [-1e9, False]
aussehen_stand = 0           # zählt hoch, wenn Farbe oder Rang von jemandem dazukommt (Overlay zeichnet dann neu)


FARBEN_DATEI = paths.daten("name-colors.json")
FARBEN_TAKT = 20000          # ms: höchstens so oft speichern
FARBEN_MAX = 400
FARBEN_STAND = "2:"          # die Farben aus 1.2.1 nicht übernehmen: darunter kann das Blau von Discords Balken sein
_farben_fuer = [None, {}, 0]     # Server, gespeicherter Stand, wann zuletzt gespeichert


def _farben_laden() -> None:
    """1.2.1: Namensfarben über den Neustart merken (je Server) – sonst ist ein Name mit Farbverlauf erst grau, bis er im
    unsichtbaren Browser wieder zu sehen war. Danach: Neues speichern. (_lock ist gehalten)
    Eintrag: „RRGGBB“, bei einem Verlauf danach seine Farben von links nach rechts."""
    s = _server()
    if _farben_fuer[0] != s:
        try:
            with open(FARBEN_DATEI, encoding="utf-8") as f:
                alt = {str(k): str(v) for k, v in json.load(f).get(FARBEN_STAND + s, {}).items()
                       if re.fullmatch("[0-9A-F]{6}( [0-9A-F]{6})*|-", str(v))}
        except (OSError, ValueError, AttributeError):
            alt = {}
        _farben_fuer[:] = [s, dict(alt), clock.jetzt()]
        for k, v in alt.items():
            if v == "-":                                 # 1.3.8: beim letzten Mal sicher ohne Farbe
                _neulinge.add(k)
                continue
            v, *teile = v.split()
            _farben.setdefault(k, v)
            _leser.farb_proben.setdefault(k, [v, v])     # zählt wie zwei Messungen
            if teile:
                _verlaeufe.setdefault(k, tuple(teile))
                _leser.verlaeufe.setdefault(k, tuple(teile))
        if alt:
            _aussehen_neu()
        return
    jetzt = {k: " ".join((v, *_verlaeufe.get(k, ()))) for k, v in _farben.items() if v}
    jetzt.update({k: "-" for k in _neulinge if k not in jetzt})
    if not s or jetzt == _farben_fuer[1] or clock.jetzt() - _farben_fuer[2] < FARBEN_TAKT:
        return
    _farben_fuer[1:] = [jetzt, clock.jetzt()]
    threading.Thread(target=_farben_speichern, args=(s, jetzt), daemon=True, name="Namensfarben").start()


def _farben_speichern(s: str, jetzt: dict) -> None:
    """Eigener Thread: Wartet das Speichern auf eine gesperrte Datei, darf das Overlay nicht mitwarten."""
    try:
        try:
            with open(FARBEN_DATEI, encoding="utf-8") as f:
                alles = json.load(f)
        except (OSError, ValueError):
            alles = {}
        alles = {k: v for k, v in alles.items() if k.startswith(FARBEN_STAND)} if isinstance(alles, dict) else {}
        alles[FARBEN_STAND + s] = dict(list(jetzt.items())[-FARBEN_MAX:])
        with open(FARBEN_DATEI + ".neu", "w", encoding="utf-8") as f:
            json.dump(alles, f, ensure_ascii=False, indent=1)
        tauschen(FARBEN_DATEI + ".neu", FARBEN_DATEI)
    except OSError as e:
        protokoll(f"Namensfarben: Speichern ging nicht ({e!r})")


def _aussehen_neu() -> None:
    global aussehen_stand
    aussehen_stand += 1


def _rang_hier() -> bool:
    if clock.jetzt() - _rang_server[0] > 5000:            # wird je Bild und Nachricht gefragt: Link nicht ständig lesen
        _rang_server[:] = [clock.jetzt(), _server() == ranks.SERVER]
    return _rang_server[1]


def farb_rang(autor: str):
    """Rang, den die Namensfarbe zeigt (Lib/ranks.py), oder None – nur auf dem Server, dessen Farben das bedeuten."""
    if farbverlauf(autor):                               # Verläufe gehören nie zu einem Level
        return None
    f = farbe(autor)
    return ranks.rang(f) if f and _rang_hier() else None


def rang(autor: str):
    """Rang fürs Abzeichen: aus der Farbe – bei einer Sonderfarbe der aus dem Profil (1.1.92), sonst None."""
    if not _rang_hier():
        return None
    return farb_rang(autor) or profileranks.rang((autor or "").strip()) or (ranks.NEULING if neuling(autor) else None)


def neuling(autor: str) -> bool:
    """1.3.8 (Wunsch 26.12.): sicher keine Rollenfarbe, also noch unter Level 5."""
    a = (autor or "").strip()
    return a in _neulinge and not farbe(a) and quelle() == "browser"


def farblos(autor: str) -> bool:
    """Browser: keine Rollenfarbe (oder noch nicht gelesen). In der Discord-App kennt der Hub nie Farben -> False."""
    return not farbe(autor) and quelle() == "browser"


def verlauf() -> list:
    """Alle bekannten Nachrichten (alt -> neu) fürs Overlay: Browser = Verlauf, sonst der Spiegel."""
    with _lock:
        if _archiv and quelle() == "browser":
            return [_archiv[k] for k in sorted(_archiv, key=int)]
        return list(daten["nachrichten"])


def verlauf_setzen(an: bool) -> None:
    """Overlay blättert im Verlauf (an) bzw. ist wieder unten (aus -> Browser gleich wieder ganz nach unten)."""
    global _verlauf, _runter
    if an == _verlauf:
        return
    _verlauf = an
    if not an:
        _runter = UNTEN_VERSUCHE
        _wecken.set()


def aeltere_laden() -> bool:
    """Overlay ist oben angekommen: Discord im unsichtbaren Browser ältere Nachrichten laden lassen – die älteste
    gelesene Nachricht in Sicht holen (ohne Fokus, ohne Maus), Discord lädt dann davor nach. Nur Browser-Quelle."""
    global _verlauf
    if quelle() != "browser" or webchannel.gezeigt or not an() or not webchannel.fenster():
        return False
    _verlauf = True

    def los() -> None:
        with _leser_lock:
            ok = _leser.nach_oben()
        if ok:
            clock.schlafen(NACH_OBEN)
        _wecken.set()                             # gleich neu lesen
    threading.Thread(target=los, name="Kanal-Verlauf", daemon=True).start()
    return True


def _ruhen() -> bool:
    """Wunsch 18.12.: Ohne GTA braucht niemand den unsichtbaren Browser – er kostet nur Leistung. Eine Minute nach
    GTA-Ende geht er zu, mit GTA startet er wieder. Ausnahmen: du meldest dich gerade an, er ist gezeigt, oder du hast
    „Spiegeln“ gerade eingeschaltet (dann läuft er noch eine Minute). True = ruht, nichts lesen."""
    global _ruht, _gta_weg_seit, _start_erlaubt, _wach_bis
    jetzt = clock.jetzt()
    if gta.gta_da():
        _gta_weg_seit = 0.0
        if not afk():
            _wach_bis = 0.0                        # GTA ist da: das Wachbleiben nach „Beitreten“ hat sich erledigt
        if _ruht:
            _ruht, _start_erlaubt = False, True    # GTA startet gerade (Ladebildschirm) – Browser darf jetzt starten
            protokoll("Kanal-Browser: GTA läuft – starte ihn wieder")
        return False
    if webchannel.gezeigt or _anmelde_modus or daten["anmelden"] or _war_login:
        return False
    if jetzt < _wach_bis:                          # Wunsch 19.12.: „Crew-Lobby beitreten“ startet ja gleich GTA
        _gta_weg_seit = jetzt
        return False
    if _start_erlaubt or not _gta_weg_seit:
        _gta_weg_seit = jetzt                      # gerade eingeschaltet bzw. GTA gerade weg: noch eine Minute
        if _start_erlaubt:
            return False
    if webchannel.fenster():
        if jetzt - _gta_weg_seit < RUHE_NACH or jetzt - _gta_weg_seit < PROFIL_NACH_GTA and _rang_hier() \
                and any(map(profileranks.faellig, profileranks.offene())):
            return False
        protokoll("Kanal-Browser: GTA läuft nicht – schließe ihn (spart Leistung)")
        webchannel.beenden()
    _ruht = True
    _setzen_daten(hinweis=ue("💤 Spiegel ruht, solange GTA zu ist – spart Leistung"), art="info")
    return True


def _afk_ruhen() -> bool:
    """Wunsch 25.12.: Bei AFK-Cashflow, Arena-Grind und Bot liest niemand mit – Browser zu, danach startet er von selbst.
    F10, eine offene T-Eingabe und ein gezeigtes Discord-Fenster halten ihn wach. True = ruht, nichts lesen."""
    global _ruht, _afk_ruht, _afk_seit, _start_erlaubt, _wach_bis, _gta_weg_seit
    if quelle() != "browser":
        return False
    jetzt = clock.jetzt()
    if not afk():
        _afk_seit = 0.0
        if _afk_ruht:
            _afk_ruht = False
            if gta.gta_da():                       # sonst entscheidet _ruhen(): Pause, bis GTA wieder läuft
                _ruht, _start_erlaubt, _gta_weg_seit = False, True, 0.0
                protokoll("Kanal-Browser: AFK ist vorbei – starte ihn wieder")
        return False
    if eingabe_offen():
        _wach_bis = max(_wach_bis, jetzt + BEITRITT_WACH)
    if jetzt < _wach_bis or _beitritt or _commend or crew.laeuft or crew.commend_laeuft or webchannel.gezeigt \
            or _anmelde_modus or daten["anmelden"] or _war_login:
        _afk_seit = jetzt
        if _afk_ruht:
            _afk_ruht = _ruht = False
        return False
    _afk_seit = _afk_seit or jetzt
    if _afk_ruht:
        return True
    if webchannel.fenster():
        if jetzt - _afk_seit < AFK_RUHE_NACH:
            return False
        protokoll("Kanal-Browser: AFK-Skript läuft – schließe ihn (spart Leistung)")
        webchannel.beenden()
    _afk_ruht = _ruht = True
    _setzen_daten(hinweis=ue("💤 Chat pausiert, solange du AFK bist"), art="info")
    return True


def afk_ruht() -> bool:
    return _afk_ruht


def nach_afk_warten(ms: float = 8000) -> None:
    """Cashflow gestoppt: erst den Chat-Browser starten lassen, dann geht GTA zurück ins Vollbild – beim Start holt er
    sich kurz den Fokus, das darf nicht mitten in den Tasten oder im Spiel passieren."""
    if not (_afk_ruht and an() and gta.gta_da()):
        return
    ende = clock.jetzt() + ms
    _wecken.set()
    while clock.jetzt() < ende and not afk() and (_afk_ruht or not webchannel.fenster() or webchannel.gezeigt):
        clock.schlafen(100)
    clock.schlafen(400)                             # Fokus ist zurückgegeben


def ruht() -> bool:
    """Spiegel an, Quelle Browser, aber pausiert, weil GTA nicht läuft (Browser zu, spart Strom) – fürs Hub-Fenster."""
    return _ruht and an() and quelle() == "browser"


HAENGT_NACH = 30000          # ms: so lange „lädt noch“ ohne eine einzige Nachricht -> Browser hängt, neu starten
_laedt_seit = 0.0


def _haengt(link: str) -> bool:
    """1.1.61 (22.12.: der versteckte Browser stand minutenlang auf einer leeren weißen Seite): zu lange nichts
    geladen -> einmal neu starten, höchstens alle NEUSTART_PAUSE. True = neu gestartet."""
    global _laedt_seit, _neustart_bis
    jetzt = clock.jetzt()
    if webchannel.gezeigt or _anmelde_modus:
        _laedt_seit = 0.0
        return False
    _laedt_seit = _laedt_seit or jetzt
    if jetzt - _laedt_seit < HAENGT_NACH or jetzt < _neustart_bis or im_spiel():   # im Spiel nie: der Start holt sich den Fokus
        return False
    _laedt_seit, _neustart_bis = 0.0, jetzt + NEUSTART_PAUSE
    protokoll("Kanal-Browser: lädt nicht fertig (leere Seite) – starte ihn neu")
    webchannel.beenden()
    clock.schlafen(1500)
    webchannel.starten(link)
    return True


KANAL_TAKT = 10000           # ms zwischen zwei Versuchen, im Spiel in den Crew-Kanal zurückzuwechseln
_kanal_um = -10 ** 9


def _lesen_browser() -> dict:
    global _anmelde_modus, _neustart_bis, _letzter_link, _laedt_seit
    if einrichten["an"] or _beitritt or _commend or _ruhen():   # Kanal wird gerade ausgesucht / F10 sucht -> Spiegel steht
        return {}
    link = crew.link()
    if link != _letzter_link:
        _letzter_link, _neustart_bis = link, 0.0
    soll = webchannel.kanal_id(link)
    h = _browser_bereit(link, soll)
    if not h:
        return {}
    with _leser_lock:
        d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), LESEN_MAX)
    if d is None:
        _setzen_daten(hinweis=ue("Chat lädt noch …"), art="info")
        _haengt(link)
        return {}
    angemeldet = _anmeldung(d, link)
    if angemeldet is not None:
        return angemeldet
    if d["kanal_id"] == soll and d.get("kanal"):
        # Wunsch 15.12.: Name fürs Dropdown aus Discord – „Kanal · Server“ (Fenstertitel: Discord | "Kanal" | Server | …)
        teile = [t.strip() for t in winapi.fenster_titel(h).split(" | ")]
        server = teile[2] if len(teile) > 2 and teile[0].lower() == "discord" else ""
        crew.kanal_name_lernen(link, d["kanal"] + (f" · {server}" if server else ""))
    if d["kanal_id"] == soll and not d["liste"]:
        _setzen_daten(hinweis=ue("Chat lädt noch …"), art="info")
        _haengt(link)
        return d
    _laedt_seit = 0.0
    if d["kanal_id"] != soll:
        _falscher_kanal(link, soll)
        return d
    if _anmelde_modus and webchannel.gezeigt:
        _anmelde_modus = False
        webchannel.verstecken(h)
        protokoll("Kanal-Browser: angemeldet, wieder unsichtbar")
        _meldung(ue("Angemeldet – der Chat läuft"), "ok")
    if not webchannel.gezeigt and not _verlauf:     # beim Blättern im Verlauf nicht nach unten holen
        d = _unten_halten(h, d)
    _ziel_daten(d)
    webchannel.zaehmen(h)
    smileys_schritt(d)
    profil_schritt(h, d)
    return d


def _browser_bereit(link: str, soll: str) -> int:
    """Fenster des unsichtbaren Browsers, startet ihn bei Bedarf. 0 = gerade nicht, der Grund steht dann im Spiegel."""
    global _start_erlaubt
    if not webchannel.browser()[1]:
        _setzen_daten(hinweis=ue("Chat nicht verfügbar – Hub neu starten"), art="fehler", nachrichten=[])
        return 0
    if not soll:
        _setzen_daten(hinweis=ue("Erst den Link zum Discord-Kanal eintragen"), art="warn", nachrichten=[])
        return 0
    h = webchannel.fenster()
    if not h:
        if im_spiel() and not _start_erlaubt:
            # Der Browser holt sich beim Start kurz den Fokus – nicht mitten im Spiel
            _setzen_daten(hinweis=ue("Der Chat startet, sobald GTA nicht vorne ist"), art="info")
            return 0
        _setzen_daten(hinweis=ue("Chat startet …"), art="info")
        _start_erlaubt = False
        h = webchannel.starten(link)
        if not h:
            _setzen_daten(hinweis=ue("Der Chat startet nicht – Hub neu starten"), art="fehler")
            return 0
    _start_erlaubt = False                               # 25.12.: Browser ist da – blieb sonst nach F10 stehen, und der Chat
    #                                                      pausierte nach dem Ende von GTA nie mehr
    if not webchannel.gezeigt and not webchannel.versteckt(h):
        webchannel.verstecken(h)                         # z. B. nach einem Monitorwechsel wieder rausschieben
    if webchannel.gezeigt and _anmelde_modus:
        webchannel.rueckfragen_schliessen(h)
    webchannel.aufraeumen(h)
    return h


def _anmeldung(d: dict, link: str):
    """Steht Discord auf der Anmeldeseite oder kommt gerade von dort? -> was _lesen_browser zurückgibt; None = angemeldet"""
    global _anmelde_modus, _war_login
    u = d["url"].lower()
    login = "/login" in u or "/register" in u
    if login:
        _war_login = True
    elif _war_login and "discord.com" in u:
        # Wunsch 14.12.: Nach der Anmeldung bleibt Discord im Ladebildschirm hängen, bis der Browser einmal zu und
        # wieder auf ist – das macht der Hub jetzt selbst (die Anmeldung bleibt im Profil gespeichert).
        _war_login = _anmelde_modus = False
        protokoll("Kanal-Browser: angemeldet – starte den Browser neu, damit Discord den Kanal lädt")
        _setzen_daten(hinweis=ue("Angemeldet – öffne den Crew-Kanal …"), art="info", anmelden=False, nachrichten=[], kanal="")
        _meldung(ue("Angemeldet – der Chat ist gleich da"), "ok")
        _browser_neu(link)
        return {}
    if login or ("discord.com" in u and "/channels/" not in u):
        _setzen_daten(hinweis=ue("Noch nicht bei Discord angemeldet"), art="warn", anmelden=True, nachrichten=[], kanal="")
        return d
    return None


def _browser_neu(link: str) -> None:
    webchannel.beenden()
    clock.schlafen(1500)
    webchannel.starten(link)


def _falscher_kanal(link: str, soll: str) -> None:
    global _kanal_um, _neustart_bis
    if webchannel.gezeigt:
        _setzen_daten(hinweis=ue("Im Discord-Fenster ist gerade ein anderer Kanal offen"), art="warn")
    elif im_spiel():                                     # 1.2.12: mitten im Spiel kein Neustart, nur in der Kanalliste wechseln
        _setzen_daten(hinweis=ue("Öffne den Crew-Kanal neu …"), art="info")
        if clock.jetzt() - _kanal_um > KANAL_TAKT:
            _kanal_um = clock.jetzt()
            with _leser_lock:
                _leser.kanal_oeffnen(soll)
    elif clock.jetzt() >= _neustart_bis:
        _neustart_bis = clock.jetzt() + NEUSTART_PAUSE
        protokoll("Kanal-Browser: falscher Kanal – öffne den Crew-Kanal neu")
        _setzen_daten(hinweis=ue("Öffne den Crew-Kanal neu …"), art="info")
        _browser_neu(link)
    else:
        _setzen_daten(hinweis=ue("Der Crew-Kanal geht nicht auf – hat dieses Konto dort Zugriff?"), art="warn")


def _unten_halten(h, d: dict) -> dict:
    """Wunsch 13.12.: Der unsichtbare Browser muss ganz unten stehen, sonst gehen neue Nachrichten am Spiegel vorbei
    (Discord öffnet gern bei der zuletzt gelesenen Stelle). Bei jedem Lesen prüfen; steht er höher: springen bzw.
    ans Ende scrollen (ohne Fokus, ohne Maus) und gleich neu lesen."""
    global _unten_log, _runter
    for _ in range(UNTEN_VERSUCHE):
        ende = _runter > 0                        # nach dem Blättern: letzte Nachricht in Sicht holen
        if ende:
            _runter -= 1
        with _leser_lock:
            was = _leser.unten_halten(ans_ende=ende)
        if not was:
            return d
        if was == "ende":
            clock.schlafen(NACH_UNTEN)
            with _leser_lock:
                neu = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), LESEN_MAX)
            return neu if neu is not None and neu["kanal_id"] == d["kanal_id"] and neu["liste"] else d
        if clock.jetzt() >= _unten_log:
            _unten_log = clock.jetzt() + 60000
            protokoll("Kanal-Spiegel: stand nicht ganz unten – " + ("„Zu neuen Nachrichten springen“" if was == "sprung"
                                                                   else "ans Ende gescrollt"))
        clock.schlafen(NACH_UNTEN)
        with _leser_lock:
            neu = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), LESEN_MAX)
        if neu is None or neu["kanal_id"] != d["kanal_id"] or not neu["liste"]:
            return d
        d = neu
    return d


def _lesen_app() -> dict:
    global _uia_aktiv
    h = crew.discord_fenster()
    if not h:
        _setzen_daten(hinweis=ue("Discord läuft nicht"), art="warn", nachrichten=[])
        return {}
    with _leser_lock:
        d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), NACHRICHTEN_MAX)
    if d is None or not (d["url"] or d["liste"]):
        _uia_aktiv = False
        return _lesen_ocr()
    if not d["liste"]:
        _setzen_daten(hinweis=ue("Discord zeigt gerade keinen Textkanal"), art="warn", gelesen=clock.jetzt())
        return d
    if d["kanal_id"] != webchannel.kanal_id(crew.link()):
        _setzen_daten(hinweis=ue("Discord zeigt gerade „{1}“, nicht deinen Crew-Kanal", d["kanal"]), art="warn",
                      gelesen=clock.jetzt())
        return d
    _ziel_daten(d)
    return d


def _lesen_ocr() -> dict:
    """Rückfall: Bild vom Discord-Fenster + Texterkennung."""
    global _eingabe
    h = crew.discord_fenster()
    if not h:
        _setzen_daten(hinweis=ue("Discord läuft nicht"), art="warn", nachrichten=[])
        return {}
    if winapi.minimiert(h):
        _setzen_daten(hinweis=ue("Discord ist minimiert – Fenster offen lassen (2. Monitor oder dahinter geht)"),
                      art="warn")
        return {}
    a = vision.fenster(h)
    if a is None:
        _setzen_daten(hinweis=ue("Kein Bild vom Discord-Fenster"), art="warn")
        return {}
    b = a.bgra[:, :, :3].copy()
    z = ocr.zeilen(b)
    if z is None:
        _setzen_daten(hinweis=ue("Texterkennung funktioniert nicht"), art="fehler")
        return {}
    d = zerlegen(z, b.shape[1], b.shape[0])
    _eingabe = d["eingabe"]
    if not d["eingabe"]:
        _setzen_daten(hinweis=ue("Discord zeigt gerade keinen Textkanal – oder im Eingabefeld steht schon Text"),
                      art="warn", gelesen=clock.jetzt())
        return d
    hinweis, art = "", "info"
    if not kanalname():
        hinweis, art = ue("Noch kein Crew-Kanal gemerkt – „Kanal öffnen“ drücken"), "warn"
    elif not gleicher_kanal(d["kanal"], kanalname()):
        hinweis, art = ue("Discord zeigt gerade „{1}“, nicht deinen Crew-Kanal", d["kanal"]), "warn"
    _setzen_daten(kanal=d["kanal"], nachrichten=d["nachrichten"], hinweis=hinweis, art=art, gelesen=clock.jetzt())
    return d


def beim_crew_lesen(zeilen: list, hoehe: int) -> None:
    """Crew-Lobby beitreten hat den Kanal über den Link geöffnet und gelesen: Kanalnamen merken."""
    try:
        e = eingabe_finden(zeilen, hoehe)
        if e and e[0] and not gleicher_kanal(e[0], kanalname()):
            kanalname_setzen(e[0])
            protokoll(f"Kanal-Spiegel: Crew-Kanal gemerkt – {e[0]}")
    except Exception:
        pass


crew.beim_lesen = beim_crew_lesen


BEITRITT_SEITEN = 30         # Crew-Lobby beitreten: so oft im unsichtbaren Browser weiter nach oben (Wunsch 18.12.: 10–20)
BEITRITT_LADEN = 2500        # ms: so lange je Seite auf ältere Nachrichten warten (1.1.33: vorher 4 s) …
BEITRITT_TAKT = 400          # … und so oft dabei nachsehen, ob sie schon da sind
BEITRITT_RUHIG = 3           # so viele Seiten hintereinander nichts Neues -> Anfang des Kanals erreicht
BEITRITT_GENUG = 5           # 1.1.28: so viele Einladungen gesammelt -> genug Kandidaten, nicht weiter hoch
BEITRITT_KARTEN = 4000       # ms: unten so lange warten, bis Discord leere Karten („📎 Anhang“/„lädt“) gefüllt hat
BEITRITT_ZEIT = 7000         # 1.1.33 (Wunsch 21.12.: schneller): so lange höchstens nach oben blättern
BEITRITT_NACH_FUND = 1       # 1.1.33: nach der ersten gefundenen Einladung nur noch so viele Seiten weiter
_beitritt = False            # sucht gerade -> Spiegel pausiert (Nachrichten bleiben stehen, Hinweis oben)


def einladung_im_browser():
    """Wunsch 14./15.12.: „Crew-Lobby beitreten“ sucht die neueste Einladung im unsichtbaren Browser – von ganz unten
    nach oben, Seite für Seite (Discord hält nur einen Ausschnitt bereit). Solange pausiert der Spiegel und zeigt
    „Crew-Lobby wird beigetreten …“; danach steht der Browser wieder ganz unten.
    -> (art, nachricht_id, kanal_id, alle) – art „beitreten“/„drin“/„abgelaufen“, "" = keine Einladung gefunden –
    oder None, wenn der Browser-Spiegel gerade nicht bereit ist (dann sucht Crew wie früher in Discord)."""
    global _beitritt, _verlauf, _runter, _ruht, _wach_bis
    if not (an() and quelle() == "browser") or webchannel.gezeigt:
        return None
    _wach_bis = clock.jetzt() + BEITRITT_WACH            # Wunsch 19.12.: Pause sofort raus, GTA startet gleich
    if _ruht:
        _ruht = False
        _setzen_daten(hinweis=ue("🎮 Crew-Lobby wird beigetreten …"), art="info")
    soll = webchannel.kanal_id(crew.link())
    da = _spiegel_wecken(soll) if soll else None
    if da is None:
        return None
    h, d = da
    _beitritt = True
    _setzen_daten(hinweis=ue("🎮 Crew-Lobby wird beigetreten …"), art="info")
    try:
        d = _karten_abwarten(h, _unten_halten(h, d), soll)     # erst ganz nach unten – dort steht die neueste Einladung
        gesehen, seiten = _hochblaettern(h, d, soll)
        e = _einladungen(gesehen)
        if not e:
            leer = sum(1 for n in gesehen.values() if _texte()["anhang"] in n["text"])
            protokoll(f"Crew: im Chat keine Einladung erkannt – {len(gesehen)} Nachrichten auf {seiten + 1} Seite(n) "
                      f"gelesen, {leer} davon mit leerer Karte")
            return "", "", soll, []
        protokoll(f"Crew: {len(e)} Einladung(en) im Spiegel – neueste {e[0][1].get('zeit', '')} (Browser sagt "
                  f"„{e[0][0]}“), {seiten} Seite(n) gelesen")
        liste = [(a, n["id"], n.get("kanal_id") or soll) for a, n in e]
        return *liste[0], liste
    finally:
        _verlauf, _runter = False, UNTEN_VERSUCHE        # beim nächsten Lesen wieder ganz unten (neueste Nachricht)
        try:
            with _leser_lock:
                _leser.unten_halten(auch_ohne_bildlauf=True, ans_ende=True)
        except Exception:
            pass
        _beitritt = False
        _setzen_daten(hinweis="", art="info")
        _wecken.set()


def _kanal_lesen(h, soll: str):
    """Alles, was Discord gerade bereithält – None, wenn es nicht der Crew-Kanal ist"""
    with _leser_lock:
        d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), LESEN_MAX)
    return d if d and d["kanal_id"] == soll else None


def _spiegel_wecken(soll: str):
    """18.12.: Schläft der Browser (GTA war zu / startet gerade) oder lädt er noch, erst wecken und warten – sonst ging es über
    das sichtbare Discord. -> (Fenster, Gelesenes) oder None nach BEITRITT_WECKEN"""
    global _ruht, _start_erlaubt, _gta_weg_seit
    ende, geweckt = clock.jetzt() + BEITRITT_WECKEN, False
    while True:
        h = webchannel.fenster()
        d = _kanal_lesen(h, soll) if h else None
        if d and d["liste"]:
            if geweckt:
                crew._setzen(ue("Suche die neueste Einladung im Chat …"))
            return h, d
        if clock.jetzt() >= ende or crew._abbruch or daten["anmelden"]:
            if geweckt:
                protokoll("Crew: Spiegel nicht rechtzeitig bereit – suche in Discord")
            return None
        if not geweckt:
            geweckt = True
            _ruht, _start_erlaubt, _gta_weg_seit = False, True, 0.0   # Browser darf jetzt starten, auch mit GTA vorne
            _wecken.set()
            protokoll("Crew: Spiegel schläft bzw. lädt noch – wecke ihn und warte")
            crew._setzen(ue("Chat startet – suche gleich nach einer Einladung …"))
        clock.schlafen(BEITRITT_TAKT)


def _karten_abwarten(h, d: dict, soll: str) -> dict:
    """1.1.28: Frisch geweckt füllt Discord die Karten erst nach ein paar Sekunden – vorher sieht eine Einladung aus wie ein
    leerer Anhang. Unten warten, bis sie da sind."""
    t, ende = _texte(), clock.jetzt() + BEITRITT_KARTEN

    def leer(n: dict) -> bool:
        return not (n.get("bilder") or n.get("fremd") or n.get("art")) and any(z in (t["anhang"], t["laedt"]) for z in n["text"])
    while any(leer(n) for n in d["nachrichten"][-12:]) and clock.jetzt() < ende and not crew._abbruch:
        clock.schlafen(BEITRITT_TAKT)
        d = _kanal_lesen(h, soll) or d
    return d


def _einladungen(gesehen: dict) -> list:
    """[(art, nachricht)] – neueste zuerst. 19.12.: Frisch gestartet zeigt der Browser „abgelaufen“, wo die Discord-App
    „Beitreten · 4/32 Spieler“ zeigt. Darum zählen alle Einladungen, gedrückt wird, wo wirklich ein offener Knopf da ist."""
    t, erg = _texte(), []
    for n in sorted(gesehen.values(), key=_nr, reverse=True):
        art = next((a for z in n["text"] if (a := einladung_art(z, t))), "")
        if art:
            erg.append((art, n))
    return erg


def _hochblaettern(h, d: dict, soll: str) -> tuple:
    """Seite für Seite nach oben -> (Nachrichten nach Nummer, Seite, auf der Schluss war). 1.1.28: nicht bei der ersten Einladung
    aufhören, sondern mehrere sammeln – ist die neueste kaputt, kommt die nächstältere dran. 1.1.33: nach dem ersten Fund noch
    BEITRITT_NACH_FUND Seiten, insgesamt höchstens BEITRITT_ZEIT."""
    gesehen, ruhig, fund = {}, 0, None
    bis = clock.jetzt() + BEITRITT_ZEIT
    for seite in range(BEITRITT_SEITEN + 1):
        neu = sum(n["id"] not in gesehen for n in d["nachrichten"])
        gesehen.update((n["id"], n) for n in d["nachrichten"])      # immer der frischeste Stand (Karte war evtl. noch leer)
        ruhig = 0 if neu else ruhig + 1
        zahl = len(_einladungen(gesehen))
        if zahl and fund is None:
            fund = seite
        if zahl >= BEITRITT_GENUG or seite == BEITRITT_SEITEN or ruhig >= BEITRITT_RUHIG or crew._abbruch \
                or (fund is not None and seite - fund >= BEITRITT_NACH_FUND) or clock.jetzt() >= bis:
            break
        with _leser_lock:
            _leser.nach_oben()                           # älteste in Sicht -> Discord lädt davor nach
        ende = clock.jetzt() + BEITRITT_LADEN            # Wunsch 18.12.: warten, bis wirklich ältere da sind
        while True:
            clock.schlafen(BEITRITT_TAKT)
            d2 = _kanal_lesen(h, soll)
            d = d2 or d
            if d2 and any(n["id"] not in gesehen for n in d2["nachrichten"]) or clock.jetzt() >= ende or crew._abbruch:
                break
    return gesehen, seite


crew.browser_einladung = einladung_im_browser


def bekannte_einladungen() -> list:
    """Nummern aller GTA-Einladungen, die der Spiegel gesehen hat (egal, was der Browser über sie sagt)."""
    t = _texte()
    with _lock:
        alle = list(_archiv.values())
    return [n["id"] for n in alle if any(einladung_art(z, t) for z in n.get("text") or ())]


crew.bekannte_einladungen = bekannte_einladungen
crew.einladung_alt = lambda nid: nid.isdigit() and time.time() * 1000 - ((int(nid) >> 22) + DISCORD_ANFANG) > EINLADUNG_ALT


# --- /commend unsichtbar (Wunsch 18.12.) -----------------------------------------------------------------------
# Discord will die Namen aus seinem Menü (blau mit @) – kopierter Text gilt als „ungültig“. Der Hub tippt deshalb im
# unsichtbaren Browser wie du: /commend, Enter, Name tippen, den passenden Eintrag im Menü wählen, Kategorie, user2 …
# Alles per Nachricht ans Browserfenster, ohne Fokus – GTA bleibt vorne. Jeder Schritt wird geprüft; passt etwas
# nicht, wird das Feld geleert und nichts geschickt.
C_MENUE_MAX = 3000           # ms: so lange auf Discords Vorschlagsliste warten
C_WEITERE_MAX = 1500         # ms: dasselbe für die weiteren Schreibweisen eines Namens (l/I, 0/O)
C_LISTE_VOLL = 10            # so viele Vorschläge: Liste evtl. abgeschnitten, „nur einer passt“ ist dann nicht sicher
C_KERN_FORMEN = 2            # so viele Schreibweisen des Namenskerns probieren
C_MENUE_TAKT = 100
_c_gelernt = {}              # gelesener Name -> Schreibweise, die Discord kennt
C_NACH_WAHL = 600            # ms: nach Enter im Menü, bis das Feld den Eintrag zeigt
C_NACH_TASTE = 60            # ms zwischen Pfeiltasten
C_GESENDET_MAX = 4000        # ms: so lange, bis das Feld nach dem Abschicken leer ist
_commend = False
H_NACH_KLICK = 150          # ms: nach dem Klick ins Feld (im Hintergrund), bis getippt wird
H_ZEICHEN = 8               # ms je Zeichen beim Tippen im Hintergrund


def _c_menue(h, wie, ms: int = C_MENUE_MAX) -> list:
    """Warten, bis Discords Menü passende Einträge zeigt. wie(liste) -> True = passt."""
    start = clock.jetzt()
    ende = start + ms
    while True:
        with _leser_lock:
            m = _leser.menue()
        if m and wie(m):
            return m
        if clock.jetzt() >= ende:
            return []
        # 1.2.4: kommt nicht gleich etwas, seltener nachsehen – jeder Blick kostet den Browser Rechenzeit, die GTA fehlt
        clock.schlafen(C_MENUE_TAKT if clock.jetzt() - start < 1000 else 3 * C_MENUE_TAKT)


def _c_feld() -> str:
    with _leser_lock:
        return _leser.feld_text() or ""


def _c_waehlen(r, index: int, danach: int = 0) -> None:
    for _ in range(index):
        winapi.taste_senden(r, 0x28)                 # Pfeil runter
        clock.schlafen(C_NACH_TASTE)
    winapi.taste_senden(r, 0x0D)                     # Enter = Eintrag übernehmen (im Menü schickt Enter nichts ab)
    clock.schlafen(danach or C_NACH_WAHL)


def _c_leeren(r, feld=None) -> None:
    """Feld leeren ohne Fokus: Backspace und Entf – so ist egal, wo der Cursor steht. Mit feld (Punkt im Feld)
    ohne Esc, dafür vor jeder Runde ins Feld klicken (Esc nimmt Discord sonst manchmal den Fokus aus dem Feld)."""
    if feld is None:
        winapi.taste_senden(r, 0x1B)
    for _ in range(3):
        n = len(_c_feld())
        if not n:
            return
        if feld is not None:
            winapi.klick_senden(r, *feld)
            clock.schlafen(H_NACH_KLICK)
        for _ in range(n + 10):
            winapi.taste_senden(r, 0x08)
            winapi.taste_senden(r, 0x2E, erweitert=True)  # Entf (erweitert – sonst ist es die Ziffernblock-Taste)
            clock.schlafen(8)
        clock.schlafen(250)


def _c_mitglied(m: list, name: str) -> int:
    """Index des Menüeintrags, der zum GTA-Namen passt (Discord zeigt „Anzeigename Benutzername“), sonst -1."""
    import difflib
    x, bester, wert = crew._norm(name), -1, 0.0
    for i, eintrag in enumerate(m):                  # der ähnlichste, nicht der erstbeste (1.1.86)
        for t in [eintrag] + eintrag.split():
            if crew.gleicher_spieler(t, name):
                w = difflib.SequenceMatcher(None, x, crew._norm(t)).ratio()
                if w > wert:
                    bester, wert = i, w
    return bester


def _c_fest(m: list, gesucht: str) -> int:
    """Fest zugeordneter Name (1.1.86): nur genau dieser Benutzer- oder Anzeigename zählt, nichts Ähnliches. Heißen
    mehrere so, -1 – lieber niemanden commenden als den Falschen."""
    g = gesucht.casefold()
    konto = [i for i, e in enumerate(m) if e.split() and e.split()[-1].lstrip("@").casefold() == g]
    if len(konto) == 1:
        return konto[0]
    n = [i for i, e in enumerate(m) if g in [t.casefold() for t in e.split()] or e.casefold().startswith(g + " ")
         or e.casefold() == g]
    return n[0] if len(n) == 1 else -1


def _c_kern(m: list, name: str) -> int:
    """Wunsch 24.12.: Heißt jemand in Discord anders, hilft oft der Benutzername – der bleibt, auch wenn der Anzeigename
    dauernd wechselt. Es zählt nur ein einziger Eintrag mit demselben Namenskern; bei zweien oder einer vollen Liste
    (da könnten weitere fehlen) -1."""
    if len(m) >= C_LISTE_VOLL:
        return -1
    n = [(i, t) for i, e in enumerate(m) for t in e.split() if crew.gleicher_kern(t, name)]
    if len({i for i, _t in n}) != 1 or not _c_konto(m[n[0][0]]) or not all(crew.zahl_passt(t, name) for _i, t in n):
        return -1
    return n[0][0]


def _c_kern_suchen(h, r, name: str) -> tuple:
    """Nach dem Namenskern suchen -> (Menü, Index) oder ([], -1); das Suchwort ist dann wieder gelöscht."""
    kern = crew.namenskern(name)[0]
    if len(kern) < crew.KERN_MIN:
        return [], -1
    for form in crew.schreibweisen(kern)[:C_KERN_FORMEN]:
        winapi.zeichen_senden(r, form)
        m = _c_menue(h, lambda m: _c_kern(m, name) >= 0, C_WEITERE_MAX)
        if m:                                            # Liste füllt sich noch? Erst wenn sie steht, zählt „nur einer“
            clock.schlafen(400)
            m = _c_menue(h, lambda m: _c_kern(m, name) >= 0, C_WEITERE_MAX)
        if m:
            return m, _c_kern(m, name)
        for _ in range(len(form)):
            winapi.taste_senden(r, 0x08)
            clock.schlafen(8)
        clock.schlafen(200)
    return [], -1


def _c_konto(eintrag: str) -> str:
    """Benutzername aus „Anzeigename Benutzername“ ("" = keiner zu erkennen)."""
    t = eintrag.split()
    k = t[-1].lstrip("@") if t else ""
    return k if re.fullmatch(r"[a-z0-9_.]{2,32}", k) else ""


def _c_name(eintrag: str, name: str) -> str:
    """Der Name, wie er in Discord wirklich heißt (1.1.75, 22.12.: in der Karte stand „wid01234“ statt „_wido1234_“ –
    so las ihn die Texterkennung). Aus „Anzeigename Benutzername“ der Teil, der am besten zum GTA-Namen passt."""
    import difflib
    x = crew._norm(name)
    teile = [t for t in eintrag.split() if crew.gleicher_spieler(t, name)]
    if not teile:
        return eintrag.strip() or name
    return max(teile, key=lambda t: difflib.SequenceMatcher(None, x, crew._norm(t)).ratio())


def commend_senden(namen: list) -> None:
    """Im Hintergrund: /commend mit diesen GTA-Namen im gespiegelten Crew-Kanal abschicken (Wunsch 18.12.: Commend
    gehört immer zur Crew, deren Kanal gerade gespiegelt wird). Ergebnis in crew.commend_meldung."""
    threading.Thread(target=_commend_los, args=(list(namen),), daemon=True, name="Commend-Senden").start()


def commend_nachholen(name: str) -> None:
    """1.2.4 (Wunsch 24.12.): Wer beim letzten Commend in Discord fehlte und jetzt zugeordnet ist, bekommt ihn nachträglich –
    nur diese Person, mit Meldung über GTA wie bei F11."""
    if crew.commend_laeuft or crew.laeuft or _commend:
        crew._c_setzen(ue("Der Chat ist gerade nicht bereit. Versuch es gleich noch einmal."), "warn")
        return
    crew._rueckmelden = True
    crew._c_setzen(ue("Hole den Commend für {1} nach …", name))
    threading.Thread(target=_commend_los, args=([name], True), daemon=True, name="Commend-Nachholen").start()


def _commend_los(namen: list, nachholen: bool = False) -> None:
    global _commend, _runter, sendet
    h = webchannel.fenster()
    grund = _commend_hindernis(h)
    if grund:                                          # jede Meldung hier ist das Ende (Ton + Meldung über GTA)
        crew.commend_ende(grund, "warn")
        return
    lauf = _Commend(h)
    _commend, sendet = True, True
    _setzen_daten(hinweis=ue("📣 Commend wird gesendet …"), art="info")
    _probe_beenden()
    try:
        lauf.senden(namen, nachholen)
    except CommendHalt as ex:
        crew.commend_ende(str(ex), "warn")
    except Exception as ex:
        crew.commend_ende(ue("Fehler: {1}", repr(ex)), "fehler")
    finally:
        try:
            if lauf.getippt:
                _c_leeren(lauf.r)                        # nie einen halben Befehl im Feld stehen lassen
        except Exception:
            pass
        _commend, sendet, _runter = False, False, UNTEN_VERSUCHE
        _setzen_daten(hinweis="", art="info")
        _wecken.set()


def _commend_hindernis(h) -> str:
    if not webchannel.kanal_id(crew.link()):
        return ue("Erst einen Crew-Kanal eintragen (Seite Crew)")
    if not (an() and quelle() == "browser"):
        return ue("/commend schickt der Hub über den Crew-Chat – erst „Chat anzeigen“ einschalten")
    if not h or webchannel.gezeigt or sendet or _beitritt:
        return ue("Der Chat ist gerade nicht bereit. Versuch es gleich noch einmal.")
    return ""


class CommendHalt(Exception):
    """Hier geht es nicht weiter, es ist nichts gesendet. Der Text sagt warum."""


class _Commend:
    """Ein /commend im unsichtbaren Browser: Befehl wählen, je Spieler Name tippen und den Eintrag nehmen, abschicken."""

    def __init__(self, h):
        self.h, self.r = h, winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        self.getippt = False                             # im Discord-Feld steht etwas von uns
        self.gewaehlt, self.fehlt = [], []

    def senden(self, namen: list, nachholen: bool) -> None:
        self._befehl()
        for name in namen:
            if len(self.gewaehlt) >= crew.COMMEND_MAX:
                break
            self._spieler(name, len(self.gewaehlt) + 1)
        nachgeholt = []
        if not nachholen:
            crew.commend_fehlt, crew.commend_fehlt_um = list(self.fehlt), clock.jetzt()
        elif not self.fehlt:                             # die anderen, die noch fehlen, bleiben in der Liste
            nachgeholt = [n for n in crew.commend_fehlt if any(crew._norm(n) == crew._norm(x) for x in namen)]
        if not self.gewaehlt:
            raise CommendHalt(ue("Niemand aus deiner CEO/MC in Discord gefunden – nichts gesendet"))
        self._abschicken()
        if nachgeholt:
            crew.commend_fehlt = [n for n in crew.commend_fehlt if n not in nachgeholt]
        wer, wer_nicht = ", ".join(self.gewaehlt), ", ".join(self.fehlt)
        protokoll(f"Crew-Commend: /commend gesendet ({len(self.gewaehlt)} Spieler, unsichtbar)")
        crew.commend_ende(ue("✓ Commend gesendet: {1}", wer) + (ue(" – nicht in Discord gefunden: {1}", wer_nicht) if wer_nicht else ""),
                          "ok", wer + (ue("  ·  nicht in Discord: {1}", wer_nicht) if wer_nicht else ""))

    def _befehl(self) -> None:
        """Der Spiegel steht schon im Crew-Kanal (nur prüfen); Feld anklicken, /commend wählen"""
        with _leser_lock:
            d = _leser.lesen(self.h, crew.KNOPF_ARTEN, _texte(), 3)
        if not d or d["kanal_id"] != webchannel.kanal_id(crew.link()):
            raise CommendHalt(ue("Der Spiegel steht gerade nicht im Crew-Kanal – nichts gesendet"))
        if not d["feld_frei"]:
            raise CommendHalt(ue("Im Discord-Eingabefeld steht schon Text – nichts gesendet"))
        with _leser_lock:
            p = _leser.feld_mitte()
        if not p:
            raise CommendHalt(ue("Eingabefeld nicht gefunden – nichts gesendet"))
        winapi.klick_senden(self.r, *p)
        clock.schlafen(250)
        self.getippt = True
        if self._waehlen("/commend", lambda x: x.startswith("/commend user1")) is None:
            raise CommendHalt(ue("Discord zeigt /commend nicht an – nichts gesendet"))
        if "user1" not in _c_feld():
            raise CommendHalt(ue("/commend ließ sich nicht wählen – nichts gesendet"))

    def _waehlen(self, text: str, passt):
        """Text tippen ("" = das Menü ist schon offen) und den ersten passenden Eintrag nehmen -> Eintrag oder None"""
        if text:
            winapi.zeichen_senden(self.r, text)
        m = _c_menue(self.h, lambda m: any(passt(x) for x in m))
        k = next((i for i, x in enumerate(m or []) if passt(x)), -1)
        if k < 0:
            return None
        _c_waehlen(self.r, k)
        return m[k]

    def _spieler(self, name: str, platz: int) -> None:
        if platz > 1:
            self._feld_oeffnen(platz)
        vorher = _c_feld().count("@")
        fest = crew.fester_name(name)
        m, k, fest = self._suchen(name, fest)
        if k < 0:
            self.fehlt.append(name)
            if platz > 1:
                self._feld_schliessen(platz)
            return
        echt, fest_neu = _c_name(m[k], name), fest
        if fest:
            konto = _c_konto(m[k])
            echt = (m[k].rsplit(None, 1)[0] if konto and len(m[k].split()) > 1 else m[k]).strip()
            fest_neu = (fest[0], echt, konto or fest[2])
        _c_waehlen(self.r, k)
        if _c_feld().count("@") <= vorher:
            raise CommendHalt(ue("{1} ließ sich nicht auswählen – nichts gesendet", name))
        self.gewaehlt.append(echt)
        if fest_neu != fest:                             # neuer Anzeigename / Benutzername gelernt
            self._merken(fest, fest_neu)
        if echt != name:
            protokoll(f"Crew-Commend: „{name}“ gelesen, in Discord „{echt}“ gewählt")
        if platz == 1:
            self._kategorie()                            # Discord springt jetzt in „category“

    def _feld_oeffnen(self, platz: int) -> None:
        opt = f"user{platz}"
        if self._waehlen(opt, lambda x: x.split()[:1] == [opt]) is None:
            raise CommendHalt(ue("Feld {1} nicht gefunden – nichts gesendet", opt))
        if opt not in _c_feld():
            raise CommendHalt(ue("Feld {1} ließ sich nicht öffnen – nichts gesendet", opt))

    def _feld_schliessen(self, platz: int) -> None:
        """Leeres Zusatzfeld wieder entfernen"""
        winapi.taste_senden(self.r, 0x08)
        clock.schlafen(300)
        if f"user{platz}\u200b" in _c_feld():
            raise CommendHalt(ue("Leeres Feld user{1} ließ sich nicht entfernen – nichts gesendet", platz))

    def _suchen(self, name: str, fest) -> tuple:
        """Namen tippen, bis Discord den richtigen Eintrag zeigt (blau mit @) -> (Menü, Nummer oder -1, fester Name).
        1.1.60: l/I und 0/O verwechselt die Texterkennung -> auch die anderen Schreibweisen suchen. Was einmal gefunden wurde,
        kommt beim nächsten Mal zuerst dran."""
        if fest:                                         # zugeordnet: Benutzername, sonst der eingetragene Name
            formen, finden = [fest[2] or fest[1]], _c_fest
        else:
            formen, finden = crew.schreibweisen(name), _c_mitglied
            if name in _c_gelernt:
                formen = [_c_gelernt[name]] + [f for f in formen if f != _c_gelernt[name]]
        for nr, form in enumerate(formen):
            winapi.zeichen_senden(self.r, form)
            m = _c_menue(self.h, lambda m, n=form: finden(m, n) >= 0, C_WEITERE_MAX if nr else C_MENUE_MAX)
            if m and fest:                               # Liste füllt sich noch? Erst wenn sie steht, zählt „nur einer“
                clock.schlafen(400)
                m = _c_menue(self.h, lambda m, n=form: finden(m, n) >= 0, C_WEITERE_MAX)
            k = finden(m, form) if m else -1
            if k >= 0:
                if not fest:
                    if form != name:
                        protokoll(f"Crew-Commend: „{name}“ heißt in Discord „{form}“")
                    _c_gelernt[name] = form
                return m, k, fest
            for _ in range(len(form)):                   # nicht gefunden -> wieder löschen
                winapi.taste_senden(self.r, 0x08)
                clock.schlafen(8)
            clock.schlafen(200)
        if fest:
            return None, -1, fest
        m, k = _c_kern_suchen(self.h, self.r, name)
        if k >= 0:                                       # eindeutig: wie ein fester Name behandeln und merken
            protokoll(f"Crew-Commend: „{name}“ nicht gefunden, über den Namenskern: „{m[k]}“")
            fest = (name, "", "")
        return m, k, fest

    @staticmethod
    def _merken(fest: tuple, neu: tuple) -> None:
        try:
            crew.fester_name_setzen(*neu)
            protokoll(f"Crew-Commend: „{fest[0]}“ ist in Discord fest „{neu[1]}“ ({neu[2] or '?'})")
        except OSError as ex:
            protokoll(f"Crew-Commend: fester Name nicht gespeichert ({ex!r})")

    def _kategorie(self) -> None:
        kat = crew.COMMEND_KATEGORIE
        if self._waehlen("", lambda x: kat in x) is None:
            raise CommendHalt(ue("Kategorie {1} nicht gefunden – nichts gesendet", kat))
        if kat.split()[-1] not in _c_feld():
            raise CommendHalt(ue("Kategorie ließ sich nicht wählen – nichts gesendet"))

    def _abschicken(self) -> None:
        winapi.taste_senden(self.r, 0x0D)
        ende = clock.jetzt() + C_GESENDET_MAX
        while _c_feld() and clock.jetzt() < ende:
            clock.schlafen(100)
        if _c_feld():
            raise CommendHalt(ue("Discord hat /commend nicht abgeschickt – nichts gesendet"))
        self.getippt = False


crew.commend_absenden = commend_senden
crew.zurueck_nach_beitritt = lambda: not (an() and quelle() == "app")   # Spiegel liest die App: im Kanal bleiben


# --- Browser zeigen / verstecken (Anmelden) -------------------------------------------------------------------------
def browser_knopf() -> None:
    """Knopf auf der Seite Crew: zeigen (zum Anmelden / Nachsehen) bzw. wieder verstecken."""
    if webchannel.gezeigt:
        threading.Thread(target=webchannel.verstecken, daemon=True).start()
        return
    threading.Thread(target=_browser_zeigen, daemon=True).start()


def _browser_zeigen() -> None:
    global _anmelde_modus
    try:
        h = webchannel.fenster() or webchannel.starten(crew.link())
        if not h:
            _meldung(ue("Das Discord-Fenster startet nicht"), "fehler")
            return
        _anmelde_modus = bool(daten["anmelden"])
        webchannel.zeigen(h)
        if _anmelde_modus:
            _meldung(ue("Melde dich im Fenster bei Discord an – danach verschwindet es wieder"), "info")
        _wecken.set()
    except Exception as ex:
        _meldung(ue("Fehler: {1}", repr(ex)), "fehler")


# --- Einrichten ohne Link (1.1.67, Wunsch 22.12.: „2 Knöpfe drücken, anmelden und fertig“) ---------------------------
# Knopf 1 öffnet das Discord-Fenster; man meldet sich an und klickt den Kanal seiner Crew an. Knopf 2 nimmt ihn.
# 1.8.12 (Wunsch 02.01.): genauso kommen weitere Kanäle, Gruppen und Direktnachrichten dazu – die haben keinen Link zum Kopieren.
einrichten = {"an": False, "schritt": 0, "kanal": "", "link": "", "fehler": ""}   # 0 lädt, 1 anmelden, 2 Kanal anklicken, 3 nehmen
EINRICHTEN_TAKT = 400


def einrichten_starten() -> bool:
    if einrichten["an"]:
        return False
    einrichten.update(an=True, schritt=0, kanal="", link="", fehler="")
    threading.Thread(target=_einrichten_lauf, daemon=True, name="Crew-Einrichten").start()
    return True


def einrichten_abbrechen(fehler: str = "") -> None:
    if einrichten["an"]:
        einrichten.update(an=False, schritt=0, kanal="", link="", fehler=fehler)
        protokoll("Crew-Einrichten: abgebrochen" + (f" ({fehler})" if fehler else ""))
        threading.Thread(target=webchannel.beenden, daemon=True).start()


def einrichten_schritt(d) -> tuple:
    """Gelesenes Discord-Fenster -> (Schritt, Kanalname, Link). Der schon gewählte Kanal zählt nicht als Auswahl."""
    u = (d or {}).get("url", "")
    if "/login" in u.lower() or "/register" in u.lower():
        return 1, "", ""
    if "/channels/" not in u:
        return 0, "", ""
    link = webchannel.url(u)
    if link and d.get("liste") and d.get("kanal") and webchannel.kanal_id(link) != webchannel.kanal_id(crew.link()):
        return 3, d["kanal"], link
    return 2, "", ""


def _einrichten_lauf() -> None:
    try:
        h = webchannel.starten("", einrichten=True)
        if not h:
            einrichten_abbrechen(ue("Das Discord-Fenster startet nicht"))
            return
        if einrichten["an"]:
            webchannel.zeigen(h)
        war_login = False
        while einrichten["an"]:
            h = webchannel.fenster()
            if not h:                              # Fenster zugemacht = abgebrochen
                einrichten_abbrechen()
                return
            if webchannel.rueckfragen_schliessen(h):
                winapi.aktivieren(h)
            with _leser_lock:
                d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), 5)
            schritt, name, link = einrichten_schritt(d)
            if schritt == 2:                       # lädt noch (evtl. kommt gleich die Anmeldung) -> noch nicht „Kanal anklicken“
                with _leser_lock:
                    schritt = 2 if _leser.oberflaeche_da() else 0
            if schritt == 1:
                war_login = True
            elif war_login and d and "discord.com" in d["url"]:
                # wie im Spiegel (14.12.): nach dem Anmelden hängt Discord im Ladebildschirm, bis das Fenster neu startet
                war_login = False
                einrichten["schritt"] = 0
                protokoll("Crew-Einrichten: angemeldet – lade Discord neu")
                webchannel.beenden()
                clock.schlafen(1500)
                h = webchannel.starten("", einrichten=True)
                if h and einrichten["an"]:
                    webchannel.zeigen(h)
                continue
            if einrichten["an"]:
                einrichten.update(schritt=schritt, kanal=name, link=link)
            clock.schlafen(EINRICHTEN_TAKT)
    except Exception as e:
        protokoll(f"Crew-Einrichten: Fehler {e!r}")
        einrichten_abbrechen(ue("Fehler: {1}", repr(e)))


def einrichten_nehmen() -> bool:
    """Den gerade angeklickten Kanal nehmen: speichern, Fenster weg, Chat an."""
    link, name = einrichten["link"], einrichten["kanal"]
    if not einrichten["an"] or not link or not crew.kanal_hinzufuegen(link):
        return False
    einrichten.update(an=False, schritt=0, kanal="", link="")
    if name:
        crew.kanal_name_lernen(link, name)
    ini.schreiben(crew.INI, "Crew", "Eingerichtet", "1")
    protokoll("Crew-Einrichten: Kanal übernommen, Chat eingeschaltet")
    webchannel.verstecken()
    an_setzen(True)
    return True


def chat_wecken() -> None:
    """1.1.67: Ohne GTA ruht der Chat – fürs Fragen nach einer Einladung (Knopf im Hub) kurz aufwecken."""
    global _ruht, _start_erlaubt, _wach_bis, _gta_weg_seit
    if an() and quelle() == "browser":
        _wach_bis, _ruht, _start_erlaubt, _gta_weg_seit = clock.jetzt() + BEITRITT_WACH, False, True, 0.0
        _wecken.set()


crew.chat_wecken = chat_wecken
crew.chat_an = lambda: an()
crew.chat_ruht = ruht


# --- Kanal öffnen (lernt den Namen) --------------------------------------------------------------------------------
def kanal_oeffnen() -> bool:
    if sendet or crew.laeuft:
        return False
    ziel = crew.protokoll_link(crew.link())
    if not ziel:
        _meldung(ue("Erst den Link zum Discord-Kanal eintragen"), "warn")
        return False
    threading.Thread(target=_kanal_oeffnen, args=(ziel,), daemon=True).start()
    return True


def _kanal_oeffnen(ziel: str) -> None:
    vorher = winapi.vordergrund()
    try:
        _meldung(ue("Öffne den Kanal in Discord …"))
        os.startfile(ziel)
        clock.schlafen(NACH_LINK)
        h = crew.discord_fenster()
        if not h:
            _meldung(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler")
            return
        if winapi.minimiert(h):
            winapi.ohne_fokus_zeigen(h)
            clock.schlafen(300)
        if vorher and vorher != h and winapi.existiert(vorher):
            winapi.aktivieren(vorher)                 # Discord gleich wieder nach hinten
        a = vision.fenster(h)
        z = ocr.zeilen(a.bgra[:, :, :3].copy()) if a is not None else None
        e = eingabe_finden(z or [], a.bgra.shape[0]) if a is not None else None
        if not e or not e[0]:
            _meldung(ue("Kanal nicht erkannt – steht im Discord-Eingabefeld schon Text?"), "warn")
            return
        kanalname_setzen(e[0])
        protokoll(f"Kanal-Spiegel: Crew-Kanal gemerkt – {e[0]}")
        _meldung(ue("Crew-Kanal gemerkt: {1}", e[0]), "ok")
        _wecken.set()
    except Exception as ex:
        _meldung(ue("Fehler: {1}", repr(ex)), "fehler")


# --- Senden --------------------------------------------------------------------------------------------------------
def _meldung(text: str, art: str = "info") -> None:
    global meldung, meldung_art
    meldung, meldung_art = text, art


def mit_erwaehnung(text: str, autor: str) -> str:
    """„@Autor Text“ – außer der Text beginnt schon mit dieser Erwähnung."""
    autor = (autor or "").strip()
    if not autor or text.lower().startswith("@" + autor.lower()):
        return text
    return f"@{autor} {text}"


def kann_senden(text: str, bild=None) -> bool:
    """Würde senden() die Nachricht annehmen? (dann zeigt der Chat sie schon vorher)"""
    text = (text or "").strip()
    return bool(text or bild) and len(_reihe) < REIHE_MAX and not crew.laeuft and not text.startswith("/")


def senden(text: str, zurueck: int = 0, antwort: dict | None = None, vorher=None, bild=None) -> bool:
    """Text in den Crew-Kanal schicken (im Hintergrund). zurueck: dieses Fenster danach wieder nach vorne
    (0 = das, was beim Aufruf vorne war). antwort: {"id", "autor"} = als Discord-Antwort auf diese Nachricht
    (geht das nicht, mit @Erwähnung). vorher: läuft zuerst im Sende-Thread (1.1.53: GTA nach vorne holen, ohne
    dass die Oberfläche darauf wartet). bild: (PNG, DIB) von Lib/snapshot.py, text darf dann leer sein.
    False = gar nicht erst versucht."""
    global sendet
    text = re.sub(r"\s+", " ", text or "").strip()[:MAX_ZEICHEN]
    if not (text or bild) or crew.laeuft:
        return False
    if bild and quelle() != "browser":
        _meldung(ue("Bilder gehen nur mit dem Chat im Hub, nicht über die Discord-App"), "warn")
        return False
    if text.startswith("/"):
        _meldung(ue("Slash-Befehle (z. B. /commend) gehen so nicht – Discord braucht dafür die Auswahl im Menü"), "warn")
        return False
    with _reihe_lock:                                # 1.7.0: läuft schon eine, kommt diese gleich danach dran
        if len(_reihe) >= REIHE_MAX:
            return False
        _reihe.append((text, zurueck or winapi.vordergrund(), antwort, vorher, bild))
        if sendet:
            return True
        sendet = True
    threading.Thread(target=_reihe_senden, daemon=True, name="Senden").start()
    return True


def _reihe_senden() -> None:
    """Alles, was abgeschickt wurde, der Reihe nach."""
    global sendet
    while True:
        with _reihe_lock:
            if not _reihe:
                sendet = False
                return
            dran = _reihe.pop(0)
        _senden(*dran)


crew.chat_senden = senden                         # 1.1.36: „Keine Einladung“ -> im Chat höflich fragen
crew.chat_frei = lambda: not sendet and an() and bool(webchannel.fenster() if quelle() == "browser" else crew.discord_fenster())


# 1.1.67: „Crew-Lobby beitreten“ drückt wieder in der Discord-App – eigener Leser, ohne Fotos von Smileys/Bildern/Farben
class _AppLeser(webchannel.Leser):
    def _farben_lesen(self, h, eintraege) -> None:
        pass

    def _smileys_pruefen(self, uia, h, nachrichten) -> None:
        pass

    def _anhaenge_pruefen(self, uia, h, nachrichten) -> None:
        pass

    def _gifs_pruefen(self, uia, h, nachrichten) -> None:
        pass


crew.app_leser = _AppLeser()
# 1.1.76: Fürs Foto eines Bildes kurz hinrollen – nie, während jemand liest, sendet, commendet oder beitritt
_leser.rollen_erlaubt = lambda: quelle() == "browser" and not (webchannel.gezeigt or _verlauf or sendet or _commend or _beitritt)
crew.app_texte = lambda: _texte()
crew.app_art = lambda zeile: einladung_art(zeile, _texte())


EINLADUNG_ALT = 2 * 3600000  # ms: danach zeigt Discord jede Einladung als abgelaufen
DISCORD_ANFANG = 1420070400000


def letzte_nr() -> int:
    """1.1.36: Kennung der neuesten Nachricht im Spiegel (0 = keine)."""
    with _lock:
        return max((_nr(n) for n in daten["nachrichten"]), default=0)


LOBBY_FRISCH = 20000            # ms: ältere Spielerzahlen zählen nicht (Spiegel steht gerade)
_lobby = (0.0, None)


def lobby_stand():
    """1.1.103: Spielerzahl der neuesten offenen Einladung, wie sie der Spiegel gerade gelesen hat, oder None."""
    um, stand = _lobby
    return stand if um and clock.jetzt() - um <= LOBBY_FRISCH else None


crew.lobby_stand = lobby_stand


def einladung_neuer_als(nr_ab: int) -> bool:
    """1.1.36: Steht im Spiegel eine GTA-Einladung, die neuer ist als Nachricht nr_ab? Nur die schon gelesenen
    Nachrichten im Speicher – kostet nichts, kein Blättern im Browser."""
    t = _texte()
    with _lock:
        liste = list(daten["nachrichten"])
    return any(_nr(n) > nr_ab and any(einladung_art(z, t) for z in n.get("text") or ()) for n in liste)


_gesperrt = False


def _sperren_an() -> None:
    global _gesperrt
    winapi.eingaben_sperren(True)                 # deine Tasten/Maus dürfen nicht dazwischen kommen
    _gesperrt = True


# --- 1.1.84: Welche Smileys kommen in der Crew als Bild an? ----------------------------------------------------------
_probe = threading.Lock()    # gehalten, solange Discords Smiley-Auswahl im unsichtbaren Browser offen ist
_probe_stopp = False


def _ohne_leer(t) -> str:
    return re.sub(r"[\s\u200b\u2060\ufeff]+", "", t or "")


def _server() -> str:
    m = re.search(r"/channels/(\d+)/", webchannel.url(crew.link()) or "")
    return m.group(1) if m else ""


def _feld_klick(h, r, p, ms: int) -> None:
    """In den unsichtbaren Browser klicken, ohne dass sein Fenster dabei nach vorne kommt – das würde die offene
    T-Eingabe schließen."""
    stil = winapi.ex_style(h)
    winapi.ex_style_setzen(h, stil | 0x08000000)     # WS_EX_NOACTIVATE
    try:
        winapi.klick_senden(r, *p)
        clock.schlafen(ms)
    finally:
        winapi.ex_style_setzen(h, stil)


@contextlib.contextmanager
def _browser_hinten(h):
    """Solange geklickt wird: der unsichtbare Browser kommt nicht nach vorne – und wenn doch, sofort wieder zurück."""
    stil, vorne, fertig = winapi.ex_style(h), winapi.vordergrund(), threading.Event()

    def hinten_halten():
        zuletzt = vorne if vorne != h else 0
        while not fertig.wait(0.005):
            v = winapi.vordergrund()
            if v == h and zuletzt:
                winapi.aktivieren(zuletzt)
            elif v and v != h:
                zuletzt = v                              # inzwischen woanders (z. B. wieder T gedrückt): dorthin zurück
    winapi.ex_style_setzen(h, stil | 0x08000000)         # WS_EX_NOACTIVATE
    winapi.vordergrund_sperren(True)
    threading.Thread(target=hinten_halten, daemon=True).start()
    try:
        yield
        clock.schlafen(150)
    finally:
        fertig.set()
        winapi.vordergrund_sperren(False)
        winapi.ex_style_setzen(h, stil)


# --- 1.1.92: Rang von Leuten mit Sonderfarbe aus dem Discord-Profil --------------------------------------------------
PROFIL_TAKT = 1500           # ms zwischen zwei Profilen
PROFIL_PAUSE = 5000          # ms ohne Taste und Maus, erst dann geht es los – und bei der nächsten Eingabe hört es auf
PROFIL_NACH_GTA = 180000     # ms nach GTA-Ende: so lange höchstens bleibt der Browser für offene Ränge noch an
rang_liest = ""              # wessen Profil gerade gelesen wird (fürs Overlay)
rang_seit, rang_um = 0.0, -10.0 ** 9    # diese Runde: Beginn, zuletzt aktiv
RANG_NACH = 2600             # ms: so lange gilt die Runde zwischen zwei Profilen noch als laufend
_profil_wartet = set()       # steht schon im Protokoll
_profil_um = -10 ** 9
# 1.3.4 (25.12.: beim Bruder fehlten Ränge weiter): Wer durchspielt, ließ dem Hub nie einen Moment – und dann zählte nur,
# wessen Name gerade unten im Bild stand. Jetzt alle geladenen Nachrichten, und der Hub scrollt zu so einer hin.
PROFIL_NACHRICHTEN = 4       # so viele Nachrichten der Person höchstens ansteuern


eingabe_offen = lambda: False   # Hub-Fenster hängt sich hier ein: Ist die T-Eingabe über GTA offen?


def rang_arbeit() -> tuple:
    """(Beginn, Ende) der laufenden Runde fürs Overlay – () = es wird gerade nichts nachgelesen."""
    jetzt = clock.jetzt()
    ende = jetzt + RANG_NACH if rang_liest else rang_um + RANG_NACH
    return (rang_seit, ende) if jetzt < ende else ()


def _raenge_vormerken(d) -> None:
    """1.3.7: Wer eine Sonderfarbe hat und keinen bekannten Rang, kommt auf die Warteliste – auch mitten im Spiel."""
    neu = {}
    for n in d["nachrichten"]:
        a = n.get("autor", "")
        if a and not n.get("folge") and _nr(n) and farbe(a) and not farb_rang(a) and profileranks.unbekannt(a):
            neu.setdefault(a, []).append(n["id"])
    for a, ids in neu.items():
        profileranks.vormerken(a, ids)
    profileranks.offene_speichern()


def im_spiel() -> bool:
    """GTA ist vorne (oder du schreibst gerade über GTA). Dann klickt und startet der Hub von sich aus nichts im
    unsichtbaren Browser: Der könnte sich dabei vordrängeln und GTA den Fokus nehmen (24.12., beim Bruder seit 1.2.6)."""
    return winapi.gta_aktiv() or bool(eingabe_offen())


def profil_schritt(h, d) -> None:
    """Nach jedem Lesen: Steht jemand mit Sonderfarbe im Chat, dessen Rang der Hub noch nicht kennt? Dann vormerken und
    in einem ruhigen Moment im unsichtbaren Browser einmal das Profil öffnen, Rollen lesen, zu. Ruhig heißt: GTA ist
    nicht vorne, seit ein paar Sekunden keine Eingabe, und niemand sendet, blättert, commendet oder tritt bei – der
    Klick auf den Namen holt den Browser nämlich kurz nach vorne. Getippt oder verschickt wird nichts."""
    global _profil_um, _probe_stopp, rang_liest, rang_seit, rang_um, _runter
    if quelle() != "browser" or not d or not d.get("liste") or not _rang_hier() \
            or d["kanal_id"] != webchannel.kanal_id(crew.link()):
        return
    _raenge_vormerken(d)
    if clock.jetzt() - _profil_um < PROFIL_TAKT or _verlauf or _probe_halt_jetzt():
        return
    wer = next((a for a in (n.get("autor", "") for n in reversed(d["nachrichten"]) if not n.get("folge"))
                if a and farbe(a) and not farb_rang(a) and profileranks.faellig(a)), "")
    weit = ()                                            # Nachrichten von jemandem, der nicht mehr im geladenen Chat steht
    if not wer:
        wer, weit = next(((a, i) for a, i in profileranks.offene().items() if not farb_rang(a) and profileranks.faellig(a)), ("", ()))
    if not wer:
        return
    if im_spiel():
        if wer not in _profil_wartet:
            _profil_wartet.add(wer)
            protokoll(f"Ränge: {wer} hat eine Sonderfarbe – Profil wird gelesen, sobald GTA nicht vorne ist")
        return
    if winapi.leerlauf_ms() < PROFIL_PAUSE and (not rang_arbeit() or winapi.eingabe_seit(PROFIL_PAUSE)):
        return
    if not _probe.acquire(blocking=False):
        return
    neu, los = False, clock.jetzt()

    def halt() -> bool:
        return _probe_halt() or im_spiel() or winapi.eingabe_seit(max(0, int(clock.jetzt() - los) - 50))
    ids = [n["id"] for n in reversed(d["nachrichten"]) if n.get("autor") == wer and not n.get("folge") and _nr(n)]
    try:
        if not rang_arbeit():
            rang_seit = los
        rang_liest = wer
        _profil_um, _probe_stopp = clock.jetzt(), False
        if weit:
            _runter = UNTEN_VERSUCHE                     # danach steht der Chat wieder ganz unten
            with _leser_lock:
                da = _leser.nachricht_suchen(weit, halt)
            if not da:
                if not halt():                           # zu weit oben oder gelöscht: beim nächsten Schreiben wieder
                    profileranks.vergessen(wer)
                return
            ids = list(weit)
        r = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        with _leser_lock, _browser_hinten(h):
            rollen = _leser.profil_rollen(wer, lambda p: winapi.klick_senden(r, *p),
                                          lambda: winapi.taste_senden(r, 0x1B), halt,
                                          ids[:PROFIL_NACHRICHTEN])
        if not rollen:
            if rollen is None:                   # gar nichts geklickt: gleich beim nächsten Lesen der nächste Name
                _profil_um = -10 ** 9
            if not halt():
                profileranks.fehlversuch(wer, rollen is not None)
                if (wer, rollen is None) not in _profil_wartet:
                    _profil_wartet.add((wer, rollen is None))
                    protokoll(f"Ränge: {wer} – " + ("Name gerade nicht frei anklickbar" if rollen is None else
                                                    "Profil blieb zu oder zeigt keine Rollen") + ", später nochmal")
            return
        rg = ranks.aus_rollen(rollen)
        neu = profileranks.merken(wer, rg)
        protokoll(f"Ränge: {wer} laut Profil {rg.name if rg else 'ohne Rang'}")
    except Exception as e:
        profileranks.fehlversuch(wer)
        protokoll(f"Ränge: Profil lesen ging nicht: {e!r}")
    finally:
        rang_liest, rang_um = "", clock.jetzt()
        _probe.release()
        _wecken.set()                                    # gleich weiter mit dem Nächsten
        if neu:
            with _lock:
                _aussehen_neu()
                daten["stand"] += 1


_smileys_liest = False


def smileys_pruefen() -> None:
    """Im Hintergrund, sobald du die Smiley-Auswahl öffnest: in Discords eigener Auswahl (unsichtbarer Browser)
    nachlesen, welche Smileys du verschicken kannst. Getippt oder verschickt wird dabei nichts."""
    global _smileys_liest
    emojis.server_setzen(_server())
    if not _server():                                    # Direktnachricht: Dort gibt es keine Liste eines Servers
        return
    if not (an() and quelle() == "browser") or sendet or crew.laeuft or _smileys_liest \
            or not webchannel.fenster() or (emojis.voll(_server()) and not emojis.sendbar_offen(_server())):
        return
    _smileys_liest = True
    _smileys_neu.clear()
    _smileys_phase[0] = "auf"
    threading.Thread(target=_smileys_pruefen_los, daemon=True, name="Smileys-Liste").start()


SMILEYS_NOCHMAL = 600000     # ms: war die Liste eines neuen Servers nicht lesbar, erst dann wieder von selbst
_smileys_um = {}             # Server -> zuletzt von selbst nachgesehen
_smileys_neu = []            # 1.3.9: in dieser Runde aufgenommen
_smileys_phase = [""]


def smileys_schritt(d) -> None:
    """2.0: Neuer Chat? Dann in einem ruhigen Moment gleich nachsehen, welche Smileys dort gehen – nicht erst beim Öffnen."""
    if d and d.get("liste") and d["kanal_id"] == webchannel.kanal_id(crew.link()) and _server() \
            and not emojis.bereit(_server()) and not im_spiel() and not _verlauf and not _probe_halt_jetzt() \
            and clock.jetzt() - _smileys_um.get(_server(), -10 ** 9) > SMILEYS_NOCHMAL:
        _smileys_um[_server()] = clock.jetzt()
        smileys_pruefen()


def smileys_stand() -> tuple:
    """(was der Hub gerade macht, in dieser Runde aufgenommene Smileys) fürs Ladebild."""
    n = len(_smileys_neu)
    if _smileys_phase[0] == "ende":
        text = ue("Sortiert alles ein …")
    elif n:
        text = ue("Nimmt neue Smileys auf · {1}", n)
    elif _smileys_phase[0] == "liste":
        text = ue("Schaut, was es Neues gibt …")
    else:
        text = ue("Öffnet Discords Smiley-Liste …")
    return text, _smileys_neu


def smileys_laden() -> bool:
    """1.1.104: Ladebildschirm nötig? (Der Hub liest gerade und weiß für diesen Server noch nicht, was geht.)"""
    return _smileys_liest and not emojis.bereit(_server())


def nachlesen_vorne(h) -> bool:
    """Hat sich gerade nur der unsichtbare Browser beim Nachlesen vorgedrängelt? (T soll dann offen bleiben)"""
    return _probe.locked() and bool(h) and h == webchannel.fenster()


def _probe_halt() -> bool:
    return _probe_stopp or _probe_halt_jetzt()


def _probe_halt_jetzt() -> bool:
    return sendet or _commend or _beitritt or crew.laeuft or webchannel.gezeigt


def _probe_beenden() -> None:
    """Vor dem Senden: Discords Auswahl erst wieder zu."""
    global _probe_stopp
    _probe_stopp = True
    if _probe.acquire(timeout=4):
        _probe.release()


def _smileys_pruefen_los() -> None:
    global _probe_stopp, _smileys_liest
    if not _probe.acquire(timeout=6):                # liest gerade ein Profil: kurz warten
        _smileys_liest = False
        return
    try:
        _probe_stopp = False
        h, server = webchannel.fenster(), _server()
        if not h or not server or _probe_halt():
            return
        r = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
        with _leser_lock:                            # der Spiegel liest solange nicht (die Auswahl verdeckt den Chat)
            d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), 5)
            if not d or d["kanal_id"] != webchannel.kanal_id(crew.link()):
                return
            with _browser_hinten(h):                 # Discord setzt den Fokus selbst ins Suchfeld der Auswahl
                def rollen(q, n):
                    _smileys_phase[0] = "liste"
                    winapi.rad_senden(r, *q, n)
                namen, mit_nitro = _leser.server_smileys(lambda q: winapi.klick_senden(r, *q), rollen,
                                                         lambda: winapi.taste_senden(r, 0x1B), _probe_halt,
                                                         _smileys_neu.append)
        _smileys_phase[0] = "ende"
        if namen or mit_nitro is False:              # leer und kein Nitro: Der Server hat keine eigenen
            alle = emojis.sendbar_offen("")
            emojis.sendbar_merken({**namen, **{n: namen.get(n, False) for n in alle}}, server, mit_nitro)
            fehlen = sum(1 for n, g in namen.items() if g and not emojis.zeigbar(n))
            emojis.voll_merken(server, fehlen)
            protokoll(f"Smileys: {sum(emojis.zeigbar(n) for n, g in namen.items() if g)} kannst du verschicken, "
                      f"{len(_smileys_neu)} neu aus Discords Liste" + (f", {fehlen} ohne Bild" if fehlen else "")
                      + (" (mit Nitro)" if mit_nitro else ""))
        elif not _probe_halt():
            protokoll("Smileys: Discords Smiley-Liste war nicht lesbar")
    except Exception as e:
        protokoll(f"Smileys: Discords Smiley-Liste lesen ging nicht: {e!r}")
    finally:
        _probe.release()
        _smileys_liest = False


def _senden(text: str, zurueck: int, antwort: dict | None = None, vorher=None, bild=None) -> None:
    global sendet, _gesperrt
    _gesperrt = eil = False
    _probe_beenden()
    if vorher:
        try:
            vorher()
        except Exception as e:
            protokoll(f"Kanal-Spiegel: vor dem Senden Fehler {e!r}")
    try:
        if quelle() == "browser":
            h = webchannel.fenster()
            if not h:
                nicht_raus.append((text, bild))
                _meldung(ue("Der Browser läuft nicht – nichts gesendet"), "fehler")
                return
            # Wunsch 18.12.: ohne Fokus – Overlay bleibt stehen, GTA vorne. 1.3.5: auch als Antwort. Vorher kam der Browser
            # dafür kurz nach vorne: Musik weg, Maus und Tastatur gesperrt, ein gehaltenes W war weg (Bericht 25.12.)
            zurueck = 0                              # nichts kam nach vorne: Am Ende GTA zu holen nähme dem Chat den Fokus (1.7.7)
            with _browser_hinten(h):
                eil = bool(_senden_hintergrund(h, text, antwort, bild))
            return
        h = crew.discord_fenster()
        if not h:
            _meldung(ue("Discord läuft nicht – nichts gesendet"), "fehler")
            return
        with _leser_lock:
            d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), 5)
        if d is None or not (d["url"] or d["liste"]):
            if winapi.minimiert(h):
                _meldung(ue("Discord ist minimiert – nichts gesendet"), "warn")
                return
            _senden_ocr(h, mit_erwaehnung(text, antwort["autor"]) if antwort and not von_mir(antwort) else text)
        else:
            _senden_uia(h, text, antwort)
    except Exception as ex:
        protokoll(f"Kanal-Spiegel: Senden fehlgeschlagen {ex!r}")
        _meldung(ue("Fehler: {1}", repr(ex)), "fehler")
    finally:
        if _gesperrt:
            winapi.eingaben_sperren(False)
            _gesperrt = False
        with _reihe_lock:
            sendet = bool(_reihe)
        if zurueck and winapi.existiert(zurueck) and winapi.vordergrund() != zurueck:
            winapi.aktivieren(zurueck)
        if eil:
            _eile_an()
        else:
            clock.schlafen(NACH_SENDEN)
            _wecken.set()


VERSUCHE = 3                 # so oft versucht der Hub, eine Nachricht loszuwerden, bevor sie ins Feld zurückkommt
NEUER_VERSUCH = 700          # ms vor dem zweiten Versuch (vor dem dritten doppelt): was gerade lädt (GIF, Bild), steht dann


class NichtGesendet(Exception):
    """Nachricht ging nicht raus, mit dem Grund für die Anzeige. nochmal=False: Enter war schon gedrückt, und der Text steht
    nicht mehr unverändert im Feld – kein neuer Versuch, damit nie etwas doppelt im Kanal steht."""
    def __init__(self, grund: str, nochmal: bool = True):
        super().__init__(grund)
        self.nochmal = nochmal


def _senden_hintergrund(h, text: str, antwort: dict | None = None, bild=None) -> bool:
    """Nachricht im unsichtbaren Browser schicken, ohne ihn nach vorne zu holen: Feld per Nachricht anklicken,
    Zeichen als Nachrichten tippen, prüfen, Enter, prüfen. GTA behält den Fokus, das Overlay bleibt einfach stehen.
    Bricht es nach „Antworten“ ab, wird die Antwort verworfen (Esc) – sonst ginge die nächste Nachricht als Antwort raus."""
    r = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
    for versuch in range(1, VERSUCHE + 1):
        try:
            _senden_hinten_los(h, r, text, antwort, versuch == VERSUCHE, bild)
            return True
        except NichtGesendet as e:                   # sicher nicht abgeschickt: einmal neu, erst dann aufgeben (28.12.)
            grund, nochmal = str(e), e.nochmal
        protokoll(f"Kanal-Spiegel: nicht gesendet ({versuch}. Versuch): {grund}")
        if antwort:
            winapi.taste_senden(r, 0x1B)
        if not nochmal:
            break
        if versuch < VERSUCHE:
            webchannel.aufraeumen(h)                 # ein Fenster, das beim Klicken aufging, stünde sonst im Weg
            clock.schlafen(NEUER_VERSUCH * versuch)
    nicht_raus.append((text, bild))
    _meldung(grund, "fehler")
    return False


def _senden_hinten_los(h, r, text: str, antwort: dict | None, letzter: bool = True, bild=None) -> None:
    """Kommt zurück, wenn abgeschickt – sonst NichtGesendet. letzter: Geht das Antworten auch jetzt nicht, dann eben ohne –
    mit @Name davor, außer es ist deine eigene Nachricht (1.7.0: „@ich selbst“ ist albern)."""
    global _leiste_log
    with _leser_lock:
        d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), 5)
        if d is None or not d["liste"] or d["kanal_id"] != webchannel.kanal_id(crew.link()):
            raise NichtGesendet(ue("Nicht im Crew-Kanal – nichts gesendet"))
        if d["feld_frei"] is None:
            raise NichtGesendet(ue("Kein Eingabefeld gefunden. Darfst du dort schreiben? Nichts gesendet."))
        voll = not d["feld_frei"]                    # Wunsch 20.12.: alter Text im Feld wird gelöscht, nicht abgebrochen
        p = _leser.feld_mitte()
        alt = _leser.antwort_leiste()                # alte, offene Antwort (z. B. von Hand) – nicht mitschicken
    if not p:
        raise NichtGesendet(ue("Eingabefeld nicht erreichbar – nichts gesendet"))
    _feld_klick(h, r, p, H_NACH_KLICK)               # danach hält Discord sein Fenster für benutzt: nötig für „Antworten“
    if alt:
        winapi.taste_senden(r, 0x1B)
        clock.schlafen(120)
    art = ""
    if antwort:
        with _leser_lock:
            ok = bool(antwort.get("id")) and _leser.antworten(antwort["id"], r)
            p = _leser.feld_mitte() or p             # das Feld sitzt unter der Antwort-Leiste neu
            if not ok and not _leiste_log:
                _leiste_log = True
                protokoll("Kanal-Spiegel: Antwort-Leiste nicht erkannt – rund ums Feld: " + _leser.bereich_info())
        if ok:
            art = ", als Antwort"
        else:
            winapi.taste_senden(r, 0x1B)             # vielleicht ist die Leiste offen, nur unerkannt
            clock.schlafen(80)
            if not letzter:
                raise NichtGesendet(ue("Discord hat die Antwort nicht geöffnet"))
            if von_mir(antwort):
                art = ", nicht als Antwort"
            else:
                text, art = mit_erwaehnung(text, antwort.get("autor", "")), ", mit @Erwähnung"
        _feld_klick(h, r, p, H_NACH_KLICK)
    if voll or _c_feld():
        _c_leeren(r, p)
        if _c_feld():
            raise NichtGesendet(ue("Alter Text im Discord-Feld ließ sich nicht löschen – nichts gesendet"))
        protokoll("Kanal-Spiegel: alten Text im Discord-Eingabefeld gelöscht")
    if text:
        _tippen(h, r, text, waehlen=not letzter)
        if not _warte_feld(text):
            _c_leeren(r)
            raise NichtGesendet(ue("Text kam nicht richtig an – nicht abgeschickt"))
    if bild:
        _bild_anhaengen(r, bild)
    clock.schlafen(VOR_ENTER)
    if not _abschicken(h, r, p, bool(bild)):
        steht = bool(text) and _gleich(_c_feld(), text)     # 2.0: Der ganze Text ist noch da, also ging sicher nichts raus
        with _leser_lock:
            p = _leser.feld_mitte() or p
            protokoll(f"Kanal-Spiegel: Enter blieb ohne Wirkung – Fokus im Feld {_leser.fokus_im_feld()}, Fenster bedienbar "
                      f"{winapi.bedienbar(h)}, Text {'steht noch da' if steht else 'nicht mehr unverändert'}")
        _c_leeren(r, p)                              # mit Klick: Der Fokus lag gerade nicht sicher im Feld
        if bild:
            with _leser_lock:
                _leser.anhaenge_weg()
        raise NichtGesendet(ue("Discord hat nicht abgeschickt – nichts gesendet"), nochmal=steht)
    protokoll(f"Kanal-Spiegel: Nachricht gesendet ({len(text)} Zeichen{' + Bild' if bild else ''}, {webchannel.browser()[0]}, im Hintergrund{art})")
    _meldung(ue("Gesendet") if not art else ue("Gesendet – als Antwort an {1}", antwort.get("autor", ""))
             if art == ", als Antwort" else ue("Gesendet, aber nicht als Antwort"), "ok")


def _erwaehnungen(text: str) -> list:
    """[(Text davor, Name oder "")] – @Namen, die im Kanal schreiben, der längste passende zuerst"""
    with _lock:
        namen = {(n.get("autor") or "").strip() for n in (*_archiv.values(), *daten["nachrichten"])} - {""}
    if not namen or "@" not in text:
        return [(text, "")]
    muster = "|".join(re.escape(x) for x in sorted(namen, key=len, reverse=True))
    erg, ab = [], 0
    for m in re.finditer(rf"(?<!\S)@({muster})(?!\w)", text, re.IGNORECASE):
        erg.append((text[ab:m.start()], m.group(1)))
        ab = m.end()
    return erg + [(text[ab:], "")]


def namen_fest(text: str) -> str:
    """Selbst getippter Text, Erwähnungen so wie in einer Nachricht aus Discord (webchannel.name_fest)"""
    return "".join(davor + (webchannel.name_fest("@" + name) if name else "") for davor, name in _erwaehnungen(text))


def _tippen(h, r, text: str, waehlen: bool = True) -> None:
    """1.7.5: Erwähnungen aus Discords Liste wählen, wie von Hand. Nur getippt sucht Discord den Namen erst beim Abschicken und
    nimmt dabei auch einen kürzeren Benutzernamen: Aus „@Max77“ wurde „@Max77“ und ein übriges „77“ dahinter.
    waehlen=False (zweiter Versuch): nur tippen, falls beim ersten im Feld nicht das Richtige stand."""
    for davor, name in _erwaehnungen(text) if waehlen else [(text, "")]:
        if davor:
            winapi.zeichen_senden(r, davor, H_ZEICHEN)
        if name:
            winapi.zeichen_senden(r, "@" + name, H_ZEICHEN)
            _erwaehnung_waehlen(h, r, name)


def _erwaehnung_waehlen(h, r, name: str) -> None:
    """Erst Enter, wenn der Name ganz im Feld steht und die Liste zweimal gleich ist: Sie sortiert sich beim Tippen noch
    um, ein zu frühes Enter träfe den falschen Eintrag oder gar keinen (1.7.7)."""
    vorher = []

    def steht(m: list) -> bool:
        gleich = m == vorher
        vorher[:] = m
        return gleich and _c_fest(m, name) >= 0 and _ohne_leer(_c_feld()).endswith(_ohne_leer("@" + name))
    m = _c_menue(h, steht, ERWAEHNEN_MAX)
    if not m:
        return
    offen, ende = _c_feld(), clock.jetzt() + ERWAEHNEN_NACH
    _c_waehlen(r, _c_fest(m, name), C_NACH_TASTE)
    while _c_feld() == offen and clock.jetzt() < ende:
        clock.schlafen(30)


def _bild_anhaengen(r, bild) -> None:
    """Bild ans Eingabefeld hängen: über die Zwischenablage, die danach wieder ihren alten Inhalt hat."""
    with _leser_lock:
        if _leser.anhaenge():
            _leser.anhaenge_weg()                    # Rest von einem früheren Versuch
    try:
        with clipboard.mit_bild(*bild):
            winapi.strg_v_senden(r)
            ende = clock.jetzt() + BILD_MAX
            while clock.jetzt() < ende:
                with _leser_lock:
                    if _leser.anhaenge():
                        return
                clock.schlafen(60)
    except OSError as e:
        protokoll(f"Kanal-Spiegel: Bild einfügen ging nicht ({e})")
    _c_leeren(r)
    raise NichtGesendet(ue("Discord hat das Bild nicht angenommen"))


def _abschicken(h, r, p, bild: bool = False) -> bool:
    """Enter, bis das Feld leer ist – aber nur, solange der Fokus wirklich im Eingabefeld liegt. Sitzt er
    auf einem Knopf daneben, schickt Enter nichts ab und kann ein Fenster öffnen, das alles Weitere blockiert (29.12., 02.01.). Zweimal gleich (offene Vorschlagsliste: das erste Enter übernimmt nur), danach nach einem neuen
    Klick. Solange der Text dasteht, ist er nicht raus – doppelt gesendet wird dabei nichts."""
    def raus() -> bool:
        if _c_feld():
            return False
        if not bild:
            return True
        with _leser_lock:
            return not _leser.anhaenge()
    for versuch in range(4):
        webchannel.frei_machen(h)
        if not _im_feld(h, r, p, versuch >= 2):
            continue
        if versuch and raus():
            return True
        winapi.taste_senden(r, 0x0D)
        ende = clock.jetzt() + ABGESCHICKT_MAX
        while clock.jetzt() < ende:
            if raus():
                return True
            if not winapi.bedienbar(h):              # Enter hat ein Fenster geöffnet: gleich zu und neu
                break
            clock.schlafen(30)
    webchannel.frei_machen(h)
    return False


def _im_feld(h, r, p, klicken: bool) -> bool:
    """Liegt der Fokus im Eingabefeld? Wenn nicht (oder klicken=True), einmal hineinklicken. Verrät Discord es nicht: ja."""
    def sitzt():
        with _leser_lock:
            return _leser.fokus_im_feld()
    if not klicken and sitzt() is not False:
        return True
    with _leser_lock:
        p = _leser.feld_mitte() or p                 # ein Bild am Feld verschiebt es
    _feld_klick(h, r, p, H_NACH_KLICK)
    return sitzt() is not False


_SMILEY = re.compile("(?:[0-9#*]\uFE0F?\u20E3|[\u00A9\u00AE\u200D\u203C\u2049\u2122\u2139\u2190-\u21FF\u2300-\u27BF\u2900-\u297F\u2B00-\u2BFF"
                     "\u3030\u303D\u3297\u3299\uFE0F\U0001F000-\U0001FAFF\U000E0020-\U000E007F])+")


def _gleich(a, b) -> bool:
    """Steht im Feld, was getippt wurde? Ohne Leerraum: um ein Smiley herum fügt Discord Umbrüche und unsichtbare
    Zeichen ein (1.1.84 – „hi :kekw: jo“ galt sonst als „kam nicht richtig an“). Eine erkannte Erwähnung steht doppelt
    da („@Bob“, darunter nochmal „Bob“; 1.3.5). Normale Smileys stehen mit ihrem Namen da: „👍“ als „:thumbsup:“ (2.0)."""
    if isinstance(a, str):
        a = re.sub(r"@([^\n]+)\n+\1(?=\n)", r"@\1", a)
    a, b = _ohne_leer(a), _ohne_leer(b)
    if a == b or not (isinstance(a, str) and isinstance(b, str) and _SMILEY.search(b)):
        return a == b
    muster, ab = "", 0
    for m in _SMILEY.finditer(b):
        muster += re.escape(b[ab:m.start()]) + "(?:" + re.escape(m.group()) + r"|(?::[^:\s]+:)+)"
        ab = m.end()
    return bool(re.fullmatch(muster + re.escape(b[ab:]), a))


def _warte_feld(text: str) -> bool:
    """Warten, bis genau der Text im Feld steht – so lange noch etwas dazukommt, sonst höchstens NACH_EINGABE_MAX."""
    vorher, start = None, clock.jetzt()
    ende = start + NACH_EINGABE_MAX
    while True:
        f = _c_feld()
        if _gleich(f, text):
            return True
        if f != vorher:
            vorher, ende = f, clock.jetzt() + NACH_EINGABE_MAX
        if clock.jetzt() >= min(ende, start + 5000):
            return False
        clock.schlafen(30)


def _feld_leeren() -> None:
    winapi.taste("Ctrl", False)
    winapi.taste("a", False)
    winapi.taste("a", True)
    winapi.taste("Ctrl", True)
    clock.schlafen(30)
    winapi.taste("Backspace", False)
    winapi.taste("Backspace", True)


def _warte_leer(ms: int) -> bool:
    ende = clock.jetzt() + ms
    while clock.jetzt() < ende:
        if _leser.feld_text() == "":
            return True
        clock.schlafen(50)
    return _leser.feld_text() == ""


def _enter() -> None:
    winapi.taste("Enter", False)
    clock.schlafen(30)
    winapi.taste("Enter", True)


def _esc() -> None:
    winapi.taste("Escape", False)
    clock.schlafen(30)
    winapi.taste("Escape", True)
    clock.schlafen(80)


def _senden_uia(h, text: str, antwort: dict | None = None) -> None:
    """Über die Bedienungshilfen: Kanal an der ID prüfen, ggf. „Antworten“ auf die gewählte Nachricht, leeres Feld
    fokussieren, tippen, prüfen, Enter, prüfen. Bricht es nach „Antworten“ ab, wird die Antwort wieder verworfen
    (Esc) – sonst ginge die nächste Nachricht versehentlich als Antwort raus."""
    art = ""
    try:
        art = _senden_uia_los(h, text, antwort)
    finally:
        if art in ("antwort-offen", "erwaehnung") and winapi.vordergrund() == h:
            _esc()                                # auch bei „erwaehnung“: Leiste kann offen sein, nur unerkannt


def _senden_uia_los(h, text: str, antwort: dict | None) -> str:
    with _leser_lock:
        d = _leser.lesen(h, crew.KNOPF_ARTEN, _texte(), 5)
        if d is None:
            _meldung(ue("Discord nicht lesbar – nichts gesendet"), "fehler")
            return ""
        if not d["liste"] or d["kanal_id"] != webchannel.kanal_id(crew.link()):
            _meldung(ue("Nicht im Crew-Kanal – nichts gesendet"), "warn")
            return ""
        if d["feld_frei"] is None:
            _meldung(ue("Kein Eingabefeld gefunden. Darfst du dort schreiben? Nichts gesendet."), "warn")
            return ""
        _sperren_an()
        winapi.aktivieren(h)
        ende = clock.jetzt() + FOKUS_MAX
        while winapi.vordergrund() != h and clock.jetzt() < ende:
            clock.schlafen(20)
        if winapi.vordergrund() != h:
            _meldung(ue("Discord kam nicht nach vorne – nichts gesendet"), "warn")
            return ""
        art = ""
        if _leser.antwort_leiste():               # alte, offene Antwort (z. B. von Hand) – nicht mitschicken
            _leser.feld_fokus()
            _esc()
        if antwort:
            if antwort.get("id") and _leser.antworten(antwort["id"]):
                art = "antwort-offen"
            else:
                global _leiste_log
                if not _leiste_log:
                    _leiste_log = True
                    protokoll("Kanal-Spiegel: Antwort-Leiste nicht erkannt – rund ums Feld: " + _leser.bereich_info())
                if _leser.feld_text():            # z. B. ein „r“, das im Feld gelandet ist
                    _leser.feld_fokus()
                    _feld_leeren()
                    _warte_leer(400)
                text = text if von_mir(antwort) else mit_erwaehnung(text, antwort.get("autor", ""))
                art = "erwaehnung"
            if winapi.vordergrund() != h:
                _meldung(ue("Discord hat den Fokus verloren – nicht abgeschickt"), "warn")
                return art
        if not _leser.feld_fokus():
            _meldung(ue("Eingabefeld nicht erreichbar – nichts gesendet"), "warn")
            return art
        if _leser.feld_text():                    # Wunsch 20.12.: alter Text im Feld -> löschen, dann senden
            _feld_leeren()
            if not _warte_leer(800):
                _meldung(ue("Alter Text im Discord-Feld ließ sich nicht löschen – nichts gesendet"), "warn")
                return art
            protokoll("Kanal-Spiegel: alten Text im Discord-Eingabefeld gelöscht")
        winapi.text_unicode(text)
        ende = clock.jetzt() + NACH_EINGABE_MAX
        while not _gleich(_leser.feld_text(), text) and clock.jetzt() < ende:
            clock.schlafen(30)
        if winapi.vordergrund() != h:
            _meldung(ue("Discord hat den Fokus verloren – nicht abgeschickt"), "warn")
            return art
        if not _gleich(_leser.feld_text(), text):
            _feld_leeren()
            _meldung(ue("Text kam nicht richtig an – nicht abgeschickt"), "warn")
            return art
        clock.schlafen(VOR_ENTER)
        _enter()
        if not _warte_leer(ABGESCHICKT_MAX // 2):
            _enter()                              # z. B. Vorschlagsliste (@Name, :Emoji:) offen: erst übernehmen
            if not _warte_leer(ABGESCHICKT_MAX):
                if winapi.vordergrund() == h:
                    _feld_leeren()
                _meldung(ue("Discord hat nicht abgeschickt – nichts gesendet"), "warn")
                return art
        wie = {"antwort-offen": ", als Antwort", "erwaehnung": ", mit @Erwähnung"}.get(art, "")
        protokoll(f"Kanal-Spiegel: Nachricht gesendet ({len(text)} Zeichen, "
                  f"{webchannel.browser()[0] if quelle() == 'browser' else 'Discord'}{wie})")
        if art == "antwort-offen":
            _meldung(ue("Gesendet – als Antwort an {1}", antwort.get("autor", "")), "ok")
        elif art == "erwaehnung":
            _meldung(ue("Gesendet, aber nicht als Antwort"), "ok")
        else:
            _meldung(ue("Gesendet"), "ok")
        return "gesendet"


def _senden_ocr(h, text: str) -> None:
    """Rückfall: Discord-App über Bilderkennung (Platzhalter suchen, hineinklicken)."""
    a = vision.fenster(h)
    z = ocr.zeilen(a.bgra[:, :, :3].copy()) if a is not None else None
    if z is None:
        _meldung(ue("Discord nicht lesbar – nichts gesendet"), "fehler")
        return
    e = eingabe_finden(z, a.bgra.shape[0])
    if not e:
        _meldung(ue("Discord-Eingabefeld nicht frei (schon Text drin?) – nichts gesendet"), "warn")
        return
    if not kanalname():
        _meldung(ue("Noch kein Crew-Kanal gemerkt – erst „Kanal öffnen“, nichts gesendet"), "warn")
        return
    if not gleicher_kanal(e[0], kanalname()):
        _meldung(ue("Discord zeigt „{1}“, nicht deinen Crew-Kanal – nichts gesendet", e[0]), "warn")
        return
    r = winapi.innen_rechteck(h)
    if not r:
        _meldung(ue("Discord nicht lesbar – nichts gesendet"), "fehler")
        return
    punkt = (r[0] + int(e[1] + e[3] / 2), r[1] + int(e[2] + e[4] / 2))
    maus = winapi.maus_position()
    _sperren_an()
    winapi.aktivieren(h)
    ende = clock.jetzt() + FOKUS_MAX
    while winapi.vordergrund() != h and clock.jetzt() < ende:
        clock.schlafen(20)
    if winapi.vordergrund() != h:
        _meldung(ue("Discord kam nicht nach vorne – nichts gesendet"), "warn")
        return
    clock.schlafen(NACH_AKTIV)
    winapi.maus_bewegen(*punkt)
    clock.schlafen(40)
    winapi.taste("LButton", False)
    clock.schlafen(30)
    winapi.taste("LButton", True)
    clock.schlafen(NACH_KLICK)
    winapi.maus_bewegen(*maus)
    if winapi.vordergrund() != h:
        _meldung(ue("Discord hat den Fokus verloren – nichts gesendet"), "warn")
        return
    winapi.text_unicode(text)
    clock.schlafen(VOR_ENTER)
    if winapi.vordergrund() != h:             # Text steht dann im Feld, aber nichts geht raus
        _meldung(ue("Discord hat den Fokus verloren – nicht abgeschickt"), "warn")
        return
    winapi.taste("Enter", False)
    clock.schlafen(30)
    winapi.taste("Enter", True)
    clock.schlafen(NACH_ENTER)
    protokoll(f"Kanal-Spiegel: Nachricht gesendet ({len(text)} Zeichen)")
    _meldung(ue("Gesendet"), "ok")


# --- Anzeige -------------------------------------------------------------------------------------------------------
