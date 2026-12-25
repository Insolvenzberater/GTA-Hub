"""Sprache: Deutsch / English.

Im Code steht überall der deutsche Text, ue("…") holt bei "en" die Übersetzung.
Platzhalter: ue("Run in {1}", zeit). Fehlt ein Eintrag, bleibt der deutsche Text.
Wahl in Daten\\hub.ini [Hub] Sprache. Ohne Eintrag: Deutsch bei deutschem Windows, sonst
English. Das Protokoll (Daten\\hub-protokoll.txt) bleibt immer deutsch.
"""
import ctypes
import re

from . import ini, pfade
from .sprache_en import EN

INI = pfade.daten("hub.ini")
aktiv = ""

# Für zusammengesetzte Meldungen (GTA-Start, Controller-Fehler):
# {1} = Teil wie er ist, {t1} = Teil wird selbst wieder übersetzt
MUSTER = [
    (r"^Start über (Steam|Epic)$", "Starting via {1}"),
    (r"^Story-Kachel markiert nach (\d+)x (RB|E)$", "Story tile selected after {1}x {2}"),
    (r"^Schließe vorher alles von GTA \(Fenster\)$", "Closing everything GTA first (window)"),
    (r"^Schließe vorher alles von GTA \((.*)\)$", "Closing everything GTA first ({1})"),
    (r"^Deine Einstellungen zurück in settings\.xml \((.*)\)$", "Your settings restored to settings.xml ({1})"),
    (r"(?s)^Versuch (\d+)/(\d+): (.*)$", "Attempt {1}/{2}: {t3}"),
    (r"(?s)^GTA meldet einen Fehler – (.*)$", "GTA reports an error – {1}"),
    (r"(?s)^Hinweis von GTA: (.*)$", "Notice from GTA: {1}"),
    (r"^(Kein GTA-Fenster gekommen|Das Hauptmenü kommt nicht|Der Story-Modus lädt nicht|GTA Online lädt nicht) \((\d+) s\)$",
     "{t1} ({2} s)"),
    (r"^(.*) – GTA-Start abgebrochen$", "{t1} – GTA start cancelled"),
    (r"^Controller kommt bei GTA nicht an \((\d+)x RB ohne Wirkung\)\. ", "Controller isn't reaching GTA ({1}x RB without effect). "
     "Is Steam Input on for GTA? Steam → GTA V Enhanced → Properties → Controller"),
    (r"^Controller-Fehler: (.*)$", "Controller error: {t1}"),
    (r"^Nach (\d+) min aufgegeben \((.*)\)$", "Gave up after {1} min ({t2})"),
    (r"^ABBRUCH: (.*)$", "ABORTED: {t1}"),
    (r"(?s)^Fehler: (.*) \(Zeile (\d+)\)$", "Error: {1} (line {2})"),
    (r"(?s)^Controller: (.*)$", "Controller: {t1}"),
    (r"^ViGEm-Fehler (0x[0-9A-F]+)$", "ViGEm error {1}"),
    (r"(?s)^ViGEmClient\.dll fehlt:\n(.*)$", "ViGEmClient.dll missing:\n{1}"),
    (r"^Funktion fehlt in ViGEmClient\.dll: (.*)$", "Function missing in ViGEmClient.dll: {1}"),
]


def laden() -> None:
    global aktiv
    lang = ctypes.windll.kernel32.GetUserDefaultUILanguage()
    standard = "de" if (lang & 0x3FF) == 0x07 else "en"           # 0407, 0807, 0C07 … = Deutsch
    s = ini.lesen(INI, "Hub", "Sprache", standard)
    aktiv = "en" if s == "en" else "de"


def setzen(s: str) -> None:
    global aktiv
    aktiv = s
    pfade.daten_anlegen()
    ini.schreiben(INI, "Hub", "Sprache", s)


def _format(text: str, args) -> str:
    for i, a in enumerate(args, 1):
        text = text.replace("{" + str(i) + "}", str(a))
    return text


def _muster(text: str) -> str:
    for rx, aus in MUSTER:
        m = re.match(rx, text)
        if not m:
            continue
        for i, teil in enumerate(m.groups(), 1):
            aus = aus.replace("{t" + str(i) + "}", ue(teil)).replace("{" + str(i) + "}", teil)
        return aus
    return text


def ue(text: str, *args) -> str:
    """Übersetzen: ue("Text") bzw. ue("Run in {1}", zeit)"""
    if not aktiv:
        laden()
    if aktiv == "en":
        if text in EN:
            text = EN[text]
        elif not args and text:
            text = _muster(text)
        if "„" in text:                              # deutsche Anführungszeichen -> englische
            text = _EN_ZEICHEN.sub(r"“\1”", text)
    return _format(text, args) if args else text


_EN_ZEICHEN = re.compile(r"„([^“„]*)“")
