"""Kanal-Spiegel (Wunsch 13.12.): den Crew-Kanal aus Discord im Hub und als Overlay über GTA zeigen – und
aus dem Hub hineinschreiben, ohne GTA zu verlassen.

Wie bei „Crew-Lobby beitreten“ ohne Bot und ohne Discord-Token:
- Lesen: alle TAKT ms ein Bild vom Discord-Fenster (PrintWindow, geht auch im Hintergrund / auf dem 2. Monitor)
  und Windows-Texterkennung. Der Text der Nachrichten beginnt genau dort, wo der Platzhalter im Eingabefeld
  steht („Nachricht in "…" senden“ / „Nachricht an #…“) – nur Zeilen an dieser Kante zählen, alles andere
  (Mitgliederliste, Stream-Bild, Knöpfe) fällt weg. Der Platzhalter verrät auch, welcher Kanal offen ist.
- Senden: Discord kurz nach vorne, ins leere Eingabefeld klicken, Text tippen, Enter, zurück zum vorigen Fenster.
  Nur wenn im Eingabefeld der Platzhalter steht (also nichts angefangen ist) und der Kanal der gemerkte
  Crew-Kanal ist – sonst wird nichts geschickt.
"""
import html
import os
import re
import threading

from Lib import bild, ini, ocr, pfade, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue
from Module import crew

TAKT = 2000                 # so oft liest der Hub das Discord-Fenster
NACH_SENDEN = 700           # nach dem Senden: so lange bis zum nächsten Lesen (Discord zeigt die Nachricht)
NACH_AKTIV = 150            # Discord vorne -> so lange bis zum Klick ins Eingabefeld
FOKUS_MAX = 1000            # so lange darf es dauern, bis Discord wirklich vorne ist
NACH_KLICK = 80             # Klick ins Eingabefeld -> tippen
VOR_ENTER = 60              # getippt -> Enter
NACH_ENTER = 150            # Enter -> zurück zum vorigen Fenster
NACH_LINK = 1500            # „Kanal öffnen“: Link -> Discord hat den Kanal gezeichnet
MAX_ZEICHEN = 500
NACHRICHTEN_MAX = 40        # so viele merkt sich der Spiegel (der Rest ist im Bild ohnehin nicht zu sehen)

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
daten = {"kanal": "", "nachrichten": [], "hinweis": "", "art": "info", "stand": 0, "gelesen": 0.0}
sendet = False
meldung = ""
meldung_art = "info"
pause_wenn = lambda: False   # vom Hub gesetzt: solange ein Skript Tasten schickt / OCR braucht, nicht lesen

_lock = threading.Lock()
_wecken = threading.Event()
_laeuft = False
_eingabe = None              # (x, y) Mitte des Platzhalters im Discord-Bild beim letzten Lesen


# --- Einstellungen ------------------------------------------------------------------------------------------------
def an() -> bool:
    return ini.lesen(crew.INI, "Crew", "Spiegel", "0") == "1"


def an_setzen(wert: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Spiegel", "1" if wert else "0")
    if wert:
        starten()
        _wecken.set()
    else:
        _setzen_daten(nachrichten=[], hinweis="", art="info")


def overlay_an() -> bool:
    return ini.lesen(crew.INI, "Crew", "Overlay", "0") == "1"


def overlay_setzen(wert: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Overlay", "1" if wert else "0")


def kanalname() -> str:
    return ini.lesen(crew.INI, "Crew", "Kanal", "")


def kanalname_setzen(name: str) -> None:
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Kanal", name)


def _norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (t or "").lower().replace("i", "l").replace("o", "0"))


def gleicher_kanal(a: str, b: str) -> bool:
    import difflib
    x, y = _norm(a), _norm(b)
    return bool(x and y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.85)


def passt() -> bool:
    """Zeigt Discord gerade den gemerkten Crew-Kanal?"""
    return gleicher_kanal(daten["kanal"], kanalname())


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
        zeile = {"beitreten": "🎮 GTA-Einladung – Beitreten", "drin": "🎮 GTA-Einladung – beigetreten",
                 "abgelaufen": "🎮 GTA-Einladung – abgelaufen"}[art]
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


def starten() -> None:
    global _laeuft
    if _laeuft:
        return
    _laeuft = True
    threading.Thread(target=_schleife, name="Kanal-Spiegel", daemon=True).start()


def jetzt_lesen() -> None:
    _wecken.set()


def _schleife() -> None:
    while True:
        _wecken.wait(TAKT / 1000)
        _wecken.clear()
        if not an() or sendet:
            continue
        try:
            if pause_wenn():
                continue
            lesen()
        except Exception as e:                    # nie den Hub mitreißen
            protokoll(f"Kanal-Spiegel: Fehler {e!r}")
            zeit.schlafen(TAKT)


def lesen() -> dict:
    """Einmal das Discord-Fenster lesen und den Spiegel setzen. -> zerlegt (oder {} bei Problemen)."""
    global _eingabe
    h = crew.discord_fenster()
    if not h:
        _setzen_daten(hinweis=ue("Discord läuft nicht"), art="warn", nachrichten=[])
        return {}
    if winapi.minimiert(h):
        _setzen_daten(hinweis=ue("Discord ist minimiert – Fenster offen lassen (2. Monitor oder dahinter geht)"),
                      art="warn")
        return {}
    a = bild.fenster(h)
    if a is None:
        _setzen_daten(hinweis=ue("Kein Bild vom Discord-Fenster"), art="warn")
        return {}
    b = a.bgra[:, :, :3].copy()
    z = ocr.zeilen(b)
    if z is None:
        _setzen_daten(hinweis=ue("Texterkennung geht nicht"), art="fehler")
        return {}
    d = zerlegen(z, b.shape[1], b.shape[0])
    _eingabe = d["eingabe"]
    if not d["eingabe"]:
        _setzen_daten(hinweis=ue("Discord zeigt gerade keinen Textkanal – oder im Eingabefeld steht schon Text"),
                      art="warn", gelesen=zeit.jetzt())
        return d
    hinweis, art = "", "info"
    if not kanalname():
        hinweis, art = ue("Noch kein Crew-Kanal gemerkt – „Kanal öffnen“ drücken"), "warn"
    elif not gleicher_kanal(d["kanal"], kanalname()):
        hinweis, art = ue("Discord zeigt gerade „{1}“, nicht deinen Crew-Kanal", d["kanal"]), "warn"
    _setzen_daten(kanal=d["kanal"], nachrichten=d["nachrichten"], hinweis=hinweis, art=art, gelesen=zeit.jetzt())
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
crew.zurueck_nach_beitritt = lambda: not an()     # Spiegel an: Discord bleibt im Crew-Kanal (kein Alt+←)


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
        zeit.schlafen(NACH_LINK)
        h = crew.discord_fenster()
        if not h:
            _meldung(ue("Discord-Fenster nicht gefunden – läuft Discord?"), "fehler")
            return
        if winapi.minimiert(h):
            winapi.ohne_fokus_zeigen(h)
            zeit.schlafen(300)
        if vorher and vorher != h and winapi.existiert(vorher):
            winapi.aktivieren(vorher)                 # Discord gleich wieder nach hinten
        a = bild.fenster(h)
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


def senden(text: str, zurueck: int = 0) -> bool:
    """Text in den Crew-Kanal schicken (im Hintergrund). zurueck: dieses Fenster danach wieder nach vorne
    (0 = das, was beim Aufruf vorne war). False = gar nicht erst versucht."""
    global sendet
    text = re.sub(r"\s+", " ", text or "").strip()[:MAX_ZEICHEN]
    if not text or sendet or crew.laeuft:
        return False
    if text.startswith("/"):
        _meldung(ue("Slash-Befehle (z. B. /commend) gehen so nicht – Discord braucht dafür die Auswahl im Menü"), "warn")
        return False
    sendet = True
    threading.Thread(target=_senden, args=(text, zurueck or winapi.vordergrund()), daemon=True).start()
    return True


def _senden(text: str, zurueck: int) -> None:
    global sendet
    gesperrt = False
    try:
        h = crew.discord_fenster()
        if not h:
            _meldung(ue("Discord läuft nicht – nichts gesendet"), "fehler")
            return
        if winapi.minimiert(h):
            _meldung(ue("Discord ist minimiert – nichts gesendet"), "warn")
            return
        a = bild.fenster(h)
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
        winapi.eingaben_sperren(True)             # deine Tasten/Maus dürfen nicht dazwischen kommen
        gesperrt = True
        winapi.aktivieren(h)
        ende = zeit.jetzt() + FOKUS_MAX
        while winapi.vordergrund() != h and zeit.jetzt() < ende:
            zeit.schlafen(20)
        if winapi.vordergrund() != h:
            _meldung(ue("Discord kam nicht nach vorne – nichts gesendet"), "warn")
            return
        zeit.schlafen(NACH_AKTIV)
        winapi.maus_bewegen(*punkt)
        zeit.schlafen(40)
        winapi.taste("LButton", False)
        zeit.schlafen(30)
        winapi.taste("LButton", True)
        zeit.schlafen(NACH_KLICK)
        winapi.maus_bewegen(*maus)
        if winapi.vordergrund() != h:
            _meldung(ue("Discord hat den Fokus verloren – nichts gesendet"), "warn")
            return
        winapi.text_unicode(text)
        zeit.schlafen(VOR_ENTER)
        if winapi.vordergrund() != h:             # Text steht dann im Feld, aber nichts geht raus
            _meldung(ue("Discord hat den Fokus verloren – nicht abgeschickt"), "warn")
            return
        winapi.taste("Enter", False)
        zeit.schlafen(30)
        winapi.taste("Enter", True)
        zeit.schlafen(NACH_ENTER)
        protokoll(f"Kanal-Spiegel: Nachricht gesendet ({len(text)} Zeichen)")
        _meldung(ue("Gesendet"), "ok")
    except Exception as ex:
        _meldung(ue("Fehler: {1}", repr(ex)), "fehler")
    finally:
        if gesperrt:
            winapi.eingaben_sperren(False)
        sendet = False
        if zurueck and winapi.existiert(zurueck) and winapi.vordergrund() != zurueck:
            winapi.aktivieren(zurueck)
        zeit.schlafen(NACH_SENDEN)
        _wecken.set()


# --- Anzeige -------------------------------------------------------------------------------------------------------
def als_html(nachrichten: list, farben: dict, letzte: int = 0) -> str:
    """Nachrichten -> HTML für die Seite Crew / das Overlay. farben: autor, zeit, text, antwort, einladung."""
    teile = []
    for i, n in enumerate(nachrichten[-letzte:] if letzte else nachrichten):
        bloecke = []                              # (Stil, Inhalt) – Abstand nur über dem ersten Block einer Nachricht
        if n.get("antwort"):
            bloecke.append((f'color:#{farben["antwort"]}', f'↪ {html.escape(n["antwort"])}'))
        if n.get("autor"):
            bloecke.append(("", f'<span style="color:#{farben["autor"]};font-weight:700">{html.escape(n["autor"])}</span>'
                                f'&nbsp;&nbsp;<span style="color:#{farben["zeit"]}">{html.escape(n["zeit"])}</span>'))
        for z in n.get("text", []):
            bloecke.append((f'color:#{farben["einladung"] if z.startswith("🎮") else farben["text"]}', html.escape(z)))
        for j, (stil, inhalt) in enumerate(bloecke):
            abstand = "margin-top:7px;" if j == 0 and i else ""
            teile.append(f'<div style="{abstand}{stil}">{inhalt}</div>')
    return "".join(teile)
