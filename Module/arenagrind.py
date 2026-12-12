"""Arena-Grind – Einstellungen + Start von Arena War.

Der Hub ersetzt die Setup-GUI von Arena War: gleiche INI (Daten\\ARENA_AFK_<PC-Name>.ini,
Abschnitt = PC-Name) und gleiche Schlüssel. Arena War selbst läuft in Module\\arenawar.py.
  Launcher: 0 Steam, 1 Epic
  Rolle:    helper = Mode 0 / WinnerVariant 0
            winner = Mode 1 / WinnerVariant 1
            winner2 = Mode 1 / WinnerVariant 2
  PlayerMode: 0 = 2 Spieler, 1 = 3 Spieler
Gespeicherte Spieler: Daten\\ArenaWar-Spieler.ini [Spieler] Name=FindText-String
"""
import glob
import os
import re
import subprocess

from Lib import ini, pfade
from Module import arenawar

INI = arenawar.INI
PC = arenawar.PC
SPIELER_INI = pfade.daten("ArenaWar-Spieler.ini")
FINDTEXT_V1 = os.path.join(pfade.LIB, "FindTextV1.ahk")       # FindText-Werkzeug (AutoHotkey v1)

geaendert = False
form = {"launcher": 0, "rolle": "winner", "spieler": 2, "h1_name": "", "h1_string": "", "h2_name": "",
        "h2_string": ""}                 # was gerade im Hub-Formular steht (noch nicht gespeichert)


def laeuft() -> bool:
    return arenawar.laeuft()


def starten() -> bool:
    return arenawar.starten()


def beenden() -> None:
    arenawar.beenden()


def launcher() -> int:
    """Steam (0) oder Epic (1) – gilt auch für den GTA-Start von Cashflow."""
    return 1 if str(ini.lesen(INI, PC, "Launcher", "0")).strip() == "1" else 0


def ahk_v1() -> str:
    """AutoHotkey v1 – nur noch für das FindText-Werkzeug (Spieler-Strings erstellen)."""
    for p in sorted(glob.glob(r"C:\Program Files\AutoHotkey\v1*\AutoHotkeyU64.exe")):
        return p
    p = r"C:\Program Files\AutoHotkey\AutoHotkeyU64.exe"
    return p if os.path.exists(p) else ""


def findtext_oeffnen() -> str:
    """-> "" wenn gestartet, sonst Fehlertext."""
    exe = ahk_v1()
    if not os.path.exists(FINDTEXT_V1) or not exe:
        return FINDTEXT_V1
    subprocess.Popen([exe, FINDTEXT_V1], cwd=os.path.dirname(FINDTEXT_V1))
    return ""


def ordner_oeffnen() -> None:
    os.startfile(pfade.DATEN)


# ==============================================================================
# EINSTELLUNGEN
# ==============================================================================

def laden() -> dict:
    def zahl(k, std):
        try:
            return int(str(ini.lesen(INI, PC, k, std)).strip())
        except ValueError:
            return 0
    mode, wv = zahl("Mode", 0), zahl("WinnerVariant", 1)
    return {
        "launcher": 1 if zahl("Launcher", 0) == 1 else 0,
        "rolle": "helper" if mode == 0 else ("winner2" if wv == 2 else "winner"),
        "spieler": 3 if zahl("PlayerMode", 0) == 1 else 2,
        "h1_name": ini.lesen(INI, PC, "HelperName", ""),
        "h1_string": ini.lesen(INI, PC, "HelperString", ""),
        "h2_name": ini.lesen(INI, PC, "Helper2Name", ""),
        "h2_string": ini.lesen(INI, PC, "Helper2String", ""),
    }


def form_laden() -> None:
    """Formular aus der INI; eingesetzte Spieler auch in der Spieler-Liste führen (einmal beim Hub-Start)."""
    global geaendert
    form.update(laden())
    geaendert = False
    liste = spieler_liste()
    for n, st in ((form["h1_name"], form["h1_string"]), (form["h2_name"], form["h2_string"])):
        if n and n not in liste:
            spieler_merken(n, st)


def speichern(e: dict) -> None:
    global geaendert
    pfade.daten_anlegen()
    ini.schreiben(INI, PC, "HelperName", e["h1_name"])
    ini.schreiben(INI, PC, "HelperString", e["h1_string"])
    ini.schreiben(INI, PC, "Helper2Name", e["h2_name"])
    ini.schreiben(INI, PC, "Helper2String", e["h2_string"])
    ini.schreiben(INI, PC, "Launcher", str(e["launcher"]))
    ini.schreiben(INI, PC, "Mode", "0" if e["rolle"] == "helper" else "1")
    ini.schreiben(INI, PC, "WinnerVariant", "0" if e["rolle"] == "helper" else ("2" if e["rolle"] == "winner2" else "1"))
    ini.schreiben(INI, PC, "PlayerMode", "1" if e["spieler"] == 3 else "0")
    spieler_merken(e["h1_name"], e["h1_string"])         # für später in der Spieler-Liste
    spieler_merken(e["h2_name"], e["h2_string"])
    geaendert = False


def pruefe(e: dict) -> str:
    """Gleiche Pflichtfelder wie in der Setup-GUI -> "" = alles ok"""
    if e["rolle"] != "winner":
        return ""
    if not e["h1_name"]:
        return "Bitte den Rockstar-Namen des Helpers eintragen."
    if not e["h1_string"]:
        return "Bitte den FindText-String des Helpers eintragen."
    if e["spieler"] == 3:
        if not e["h2_name"]:
            return "Bitte den Rockstar-Namen von Winner 2 eintragen (3 Spieler)."
        if not e["h2_string"]:
            return "Bitte den FindText-String von Winner 2 eintragen (3 Spieler)."
    return ""


# ==============================================================================
# SPIELER-LISTE
# ==============================================================================

def spieler_liste() -> dict:
    return dict(ini.abschnitt_lesen(SPIELER_INI, "Spieler")) if os.path.exists(SPIELER_INI) else {}


def spieler_merken(name: str, string: str) -> None:
    if not name or not string:
        return
    pfade.daten_anlegen()
    ini.schreiben(SPIELER_INI, "Spieler", name, string)


def spieler_loeschen(name: str) -> None:
    if name:
        ini.loeschen(SPIELER_INI, "Spieler", name)


def name_gueltig(name: str) -> bool:
    """Rockstar-Namen dürfen nichts enthalten, was die INI zerlegt."""
    return bool(name) and not re.search(r"[=\[\]\r\n]", name)


# Voraussetzungen (Fenster „Voraussetzungen“ im Arena-Grind): (Punkt, Zusatz)
VORAUSSETZUNGEN = [
    ("GTA läuft in 1920x1080 – Vollbild auf Full-HD-Monitoren oder randloses Fenster bei höherer Auflösung.",
     "Arena War stellt Auflösung/Fenstermodus beim Start selbst in der settings.xml ein."),
    ("Spielsprache Deutsch oder Englisch.", ""),
    ("Cloud-Speicherung im Rockstar Launcher ausschalten.", ""),
    ("Job-Lobby auf „Geschlossen“.", ""),
    ("Alle PCs benutzen denselben Zielmodus.", ""),
    ("Richtige Rockstar-Namen + FindText-Strings.", "Nur auf dem Winner/Host-PC."),
    ("Spawnpunkt: Villa, Bett rechts.", ""),
]
VORAUSSETZUNGEN_EN = [
    ("GTA runs at 1920x1080 – fullscreen on Full HD monitors or borderless window at higher resolutions.",
     "Arena War sets resolution/window mode in settings.xml by itself on start."),
    ("Game language German or English.", ""),
    ("Turn off cloud saves in the Rockstar Launcher.", ""),
    ("Job lobby set to “Closed”.", ""),
    ("All PCs use the same target mode.", ""),
    ("Correct Rockstar names + FindText strings.", "Only on the Winner/host PC."),
    ("Spawn point: villa, bed on the right.", ""),
]
FINDTEXT_SCHRITTE = [
    "GTA randlos in 1920x1080.",
    "Social Club öffnen (POS1) und den Namen suchen.",
    "„FindText öffnen“ (Knopf unten).",
    "Nur den sichtbaren Namen erfassen, eng zuschneiden (ggf. Gray/GrayDiff).",
    "OK – den kompletten String kopieren und ohne Anführungszeichen einfügen.",
]
FINDTEXT_SCHRITTE_EN = [
    "GTA borderless at 1920x1080.",
    "Open the Social Club (Home) and search the name.",
    "“Open FindText” (button below).",
    "Capture only the visible name, crop tightly (Gray/GrayDiff if needed).",
    "OK – copy the complete string and paste it without quotes.",
]
