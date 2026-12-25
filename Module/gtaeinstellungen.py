"""GTA-Einstellungen – deine settings.xml, verewigt im Hub + bearbeiten.

Daten\\GTA-Einstellungen.xml = DEINE Einstellungen (komplette Kopie der settings.xml).
  - Nach einem GTA-Start durch den Hub wird genau diese Datei zurückgeschrieben.
  - Auf der Seite "Einstellungen" bearbeitest du diese Datei. Ist GTA zu, landet sie beim
    Speichern sofort in der echten settings.xml, sonst sobald GTA zu ist.
  - Änderst du etwas direkt im Spiel (GTA selbst gestartet), übernimmt der Hub das beim
    nächsten Abgleich automatisch (settings.xml neuer als die Kopie).
Echte Datei: Dokumente\\Rockstar Games\\GTAV Enhanced\\settings.xml
"""
import os
import re
import shutil
import threading
import time

from Lib import gta, pfade
from Lib.protokoll import protokoll

DATEI = pfade.daten("GTA-Einstellungen.xml")


class Eintrag:
    __slots__ = ("bereich", "name", "wert", "zeile")

    def __init__(self, bereich, name, wert, zeile):
        self.bereich, self.name, self.wert, self.zeile = bereich, name, wert, zeile


zeilen: list = []
eintraege: list = []
bom = False
nl = "\r\n"
geaendert = False
lock = threading.RLock()

# Alles, was auf "Grundlegend" steht: [Bereich, Name]
GRUND = {
    "Breite": ("video", "ScreenWidth"), "Hoehe": ("video", "ScreenHeight"),
    "Hz": ("video", "RefreshRate"), "Fps": ("video", "FrameLimit"),
    "Modus": ("video", "Windowed"), "VSync": ("video", "VSync"),
    "Pause": ("video", "PauseOnFocusLoss"), "RT": ("graphics", "Raytracing_Enabled"),
}


def _marker():
    from Module import gtastart
    return gtastart.MARKER


def abgleichen() -> bool:
    """Kopie anlegen bzw. mit der echten settings.xml abgleichen. Nicht, solange der Hub noch
    etwas zurückschreiben muss (Marker) – dann stehen dort evtl. die 1920er-Start-Werte."""
    if geaendert or os.path.exists(_marker()):
        return False
    echt = pfade.SETTINGS
    if not os.path.exists(echt):
        return False
    if os.path.exists(DATEI) and int(os.path.getmtime(echt)) <= int(os.path.getmtime(DATEI)):
        return False
    from Module import gtafenster
    if os.path.exists(DATEI) and gtafenster.hub_werte(gtafenster.xml_werte(echt)):
        return False                     # AFK-Fenster 1024×768 (Cashflow) oder Arena War – nie als deine Einstellung
    try:
        pfade.daten_anlegen()
        shutil.copy2(echt, DATEI)
        protokoll("GTA-Einstellungen: aus settings.xml übernommen")
        return True
    except OSError:
        return False


def sicherstellen() -> None:
    """Beim Hub-Start: gibt es noch keine Kopie, jetzt anlegen (bei offenem Marker aus der
    Sicherung von vor dem Hub-Start, sonst aus der echten settings.xml)."""
    from Module import gtastart
    if not os.path.exists(DATEI) and os.path.exists(gtastart.MARKER) and os.path.exists(gtastart.SETTINGS_VORHER):
        pfade.daten_anlegen()
        shutil.copy2(gtastart.SETTINGS_VORHER, DATEI)
        protokoll("GTA-Einstellungen: aus der Sicherung vor dem Hub-Start angelegt")
    abgleichen()
    pause_aus()
    laden()


def laden() -> bool:
    global zeilen, eintraege, geaendert, bom, nl
    with lock:
        zeilen, eintraege, geaendert = [], [], False
        if not os.path.exists(DATEI):
            return False
        roh = open(DATEI, "rb").read()
        bom = roh.startswith(b"\xef\xbb\xbf")
        text = roh.decode("utf-8-sig", errors="replace")
        nl = "\r\n" if "\r\n" in text else "\n"
        zeilen = text.split(nl)
        bereich = ""
        for i, z in enumerate(zeilen):
            m = re.match(r'^\s*<(\w+) value="([^"]*)"\s*/>', z)
            if m:
                eintraege.append(Eintrag(bereich, m.group(1), m.group(2), i))
                continue
            m = re.match(r"^\s*<(\w+)>\s*$", z)
            if m and m.group(1) != "Settings":
                bereich = m.group(1)
                continue
            m = re.match(r"^\s*</(\w+)>", z)
            if m and m.group(1) == bereich:
                bereich = ""
        return True


def finde(bereich: str, name: str):
    for e in eintraege:
        if e.bereich == bereich and e.name == name:
            return e
    return None


def wert(bereich: str, name: str) -> str:
    e = finde(bereich, name)
    return e.wert if e else ""


def gueltig(w: str) -> bool:
    """Nur einfache Werte (Zahlen, true/false) – nichts, was das XML kaputt macht."""
    return bool(re.match(r"^[A-Za-z0-9.\-]+$", w))


def setzen(bereich: str, name: str, w: str) -> bool:
    global geaendert
    with lock:
        e = finde(bereich, name)
        if not e or e.wert == w or not gueltig(w):
            return False
        if name == "PauseOnFocusLoss" and w != "0":       # bleibt immer aus (siehe pause_aus)
            return False
        e.wert = w
        zeilen[e.zeile] = re.sub(r'value="[^"]*"', f'value="{w}"', zeilen[e.zeile], count=1)
        geaendert = True
        return True


def speichern() -> str:
    """Kopie speichern und an GTA weitergeben.
    -> "geschrieben" (GTA zu, settings.xml aktualisiert) oder "vorgemerkt" (GTA läuft)"""
    global geaendert
    with lock:
        text = nl.join(zeilen)
        with open(DATEI, "wb") as f:
            f.write((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))
        geaendert = False
    if gta.gta_da():
        # GTA liest die Datei nur beim Start und schreibt evtl. beim Beenden ->
        # erst übernehmen, wenn GTA zu ist (gtastart.nach_gta_ende)
        with open(_marker(), "w", encoding="utf-8") as f:
            f.write("Einstellungen im Hub geändert, GTA lief: " + time.strftime("%Y%m%d%H%M%S"))
        protokoll("GTA-Einstellungen gespeichert – werden geschrieben, sobald GTA zu ist")
        return "vorgemerkt"
    shutil.copy2(DATEI, pfade.SETTINGS)
    protokoll("GTA-Einstellungen gespeichert und in settings.xml geschrieben")
    return "geschrieben"


def verwerfen() -> None:
    laden()


def pause_aus() -> None:
    """"Pause im Hintergrund" immer aus (Wunsch 05.12.). Im Hintergrund geht stattdessen nur
    der Ton aus (gtaton). Nur bei geschlossenem GTA (GTA liest die Datei beim Start). Erst im
    Spiel Geändertes übernehmen, dann settings.xml und zuletzt die Kopie (bleibt die neuere)."""
    from Module import gtastart
    if gta.gta_da() or gtastart.laeuft or os.path.exists(gtastart.MARKER):
        return
    abgleichen()
    n = _pause_null(pfade.SETTINGS) + _pause_null(DATEI)
    if not n:
        return
    if not geaendert:
        laden()
    protokoll("Pause im Hintergrund in settings.xml ausgeschaltet (im Hintergrund geht nur der Ton aus)")


def _pause_null(datei: str) -> int:
    an = b'<PauseOnFocusLoss value="1" />'
    try:
        xml = open(datei, "rb").read()
    except OSError:
        return 0
    if an not in xml:
        return 0
    try:
        with open(datei, "wb") as f:
            f.write(xml.replace(an, b'<PauseOnFocusLoss value="0" />'))
        return 1
    except OSError:
        return 0
