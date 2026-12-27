"""Pfade des Hubs: Programmordner, Daten-Ordner, GTA-Dateien."""
import os
import sys
import time

# Programmordner (neben GTA-Hub.pyw). Als .exe (PyInstaller): Ordner der .exe.
if getattr(sys, "frozen", False):
    HUB = os.path.dirname(sys.executable)
else:
    HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LIB = os.path.join(HUB, "Lib")

# 1.4.10 (Wunsch 27.12.: „so, dass jeder sie versteht“): der Ordner heißt data statt Daten, die Dateien darin englisch.
# Umbenannt wird beim Start (umziehen). Solange etwas noch unter dem alten Namen liegt, wird es dort gefunden.
ORDNER, ORDNER_ALT = "data", "Daten"
UMBENANNT = {                                          # alt -> neu; Unterordner und Dateien darin mit /
    "autos.json": "cars.json", "raenge.json": "ranks.json", "raenge-offen.json": "ranks-pending.json",
    "namensfarben.json": "name-colors.json", "bot-aushaenge.json": "bot-notices.json", "geld.wav": "money.wav",
    "ArenaWar-Spieler.ini": "arena-players.ini", "steam-festgehalten.txt": "steam-held.txt",
    "GTA-Einstellungen.xml": "gta-graphics.xml", "gta-einstellungen.json": "gta-settings.json",
    "gta-wuensche.json": "gta-pending.json", "gta-geparkt.json": "gta-parked.json", "gta-stumm.txt": "gta-muted.txt",
    "gta-settings-zurueckschreiben.txt": "gta-settings-restore.txt", "gta-start-bild.png": "gta-start-screen.png",
    "hub-protokoll.txt": "hub-log.txt", "hub-protokoll.alt.txt": "hub-log.old.txt", "setup-protokoll.txt": "setup-log.txt",
    "absturz.txt": "crash.txt", "absturz.alt.txt": "crash.old.txt", "overlay-vorschau.png": "overlay-preview.png",
    "update-neu.json": "update-new.json", "konten-sicherung": "account-backup", "Anhaenge": "Attachments",
    "Smileys": "Emojis", "Töne": "Sounds",
    "Töne/neu": "Sounds/new", "Töne/erwaehnt": "Sounds/mention", "Töne/gesuch": "Sounds/request",
    "Smileys/Andere": "Emojis/Others", "Smileys/animiert.json": "Emojis/animated.json", "Smileys/benutzt.json": "Emojis/used.json",
    "Smileys/geprueft.json": "Emojis/checked.json", "Smileys/kennungen.json": "Emojis/ids.json",
    "Smileys/sendbar.json": "Emojis/sendable.json", "Smileys/zuordnung.json": "Emojis/matches.json",
    "konten-sicherung/tasten-vorher.xml": "account-backup/keys-before.xml"}
ANFANG = {"ton-plopp-": "sound-drop-", "ton-glocke-": "sound-bell-", "ton-ruf-": "sound-call-", "ton-beitritt-": "sound-join-",
          "ton-akkord-": "sound-chord-", "ton-harfe-": "sound-harp-", "ton-muenze-": "sound-coin-", "ton-wasser-": "sound-water-",
          "ton-": "sound-", "timings.vor-": "timings.before-", "gta-start-menue-": "gta-start-menu-"}
# (Dateinamen, die so anfangen – Genaueres steht vorne)
_ALT = {n: a for a, n in UMBENANNT.items()}


def _ordner_waehlen(basis: str) -> str:
    """data – außer der Umzug steht noch aus: Dann liegt deine hub.ini noch in Daten."""
    neu, alt = os.path.join(basis, ORDNER), os.path.join(basis, ORDNER_ALT)
    return alt if os.path.isfile(os.path.join(alt, "hub.ini")) and not os.path.isfile(os.path.join(neu, "hub.ini")) else neu


DATEN = _ordner_waehlen(HUB)
# Der alte AutoHotkey-Hub (nur für den einmaligen Import deiner Daten beim ersten Start):
# neben diesem Ordner – oder schon ins Archiv verschoben
ALT_HUB = next((p for p in (os.path.join(os.path.dirname(HUB), "GTA-Hub"),
                            os.path.join(os.path.dirname(HUB), "_Archiv", "GTA", "GTA-Hub-AutoHotkey"))
                if os.path.isdir(p)), os.path.join(os.path.dirname(HUB), "GTA-Hub"))

DLL = os.path.join(LIB, "ViGEmClient.dll")
TREIBER_MSI = os.path.join(LIB, "ViGEmBusSetup_x64.msi")
ICON = os.path.join(LIB, "GTA-Hub-Triangle.ico")   # neuer Dateiname bei jedem neuen Logo (1.1.8, 1.1.43, 1.1.45, 1.1.46, 1.1.50): Windows
# merkt sich Symbole je Pfad – am alten Pfad zeigen Taskleiste und Verknüpfungen sonst ewig das alte Bild


def dokumente() -> str:
    """Eigener Dokumente-Ordner (wie A_MyDocuments, auch wenn er verschoben wurde)."""
    import ctypes
    from ctypes import wintypes
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:   # CSIDL_PERSONAL
        return buf.value
    return os.path.join(os.path.expanduser("~"), "Documents")


GTA_ORDNER = os.path.join(dokumente(), "Rockstar Games", "GTAV Enhanced")
SETTINGS = os.path.join(GTA_ORDNER, "settings.xml")


def _tauschen(rel: str, tabelle: dict, anfang: dict) -> str:
    teile = rel.replace("\\", "/").split("/")
    for n in (2, 1):                                   # „Töne/neu“ vor „Töne“
        kopf = "/".join(teile[:n])
        if len(teile) >= n and kopf in tabelle:
            return "/".join([tabelle[kopf]] + teile[n:])
    for a, b in anfang.items():
        if teile[0].startswith(a):
            return b + rel[len(a):]
    return rel


def neuer_name(rel: str) -> str:
    """„autos.json“ -> „cars.json“, „Töne/neu/x.mp3“ -> „Sounds/new/x.mp3“ (immer mit /)."""
    return _tauschen(rel, UMBENANNT, ANFANG)


def alter_name(rel: str) -> str:
    return _tauschen(rel, _ALT, {b: a for a, b in ANFANG.items()})


def daten(name: str) -> str:
    """Pfad im Ordner data (neuer Name). Liegt die Datei noch unter ihrem alten Namen, kommt der."""
    p = os.path.join(DATEN, *name.split("/"))
    alt = alter_name(name)
    if alt != name and not os.path.exists(p):
        q = os.path.join(DATEN, *alt.split("/"))
        if os.path.exists(q):
            return q
    return p


def darin(ordner: str, neu: str) -> str:
    """Datei/Unterordner in einem Ordner aus data, z. B. darin(ORDNER, "Emojis/used.json") – sonst wie daten()."""
    p, q = (os.path.join(ordner, os.path.basename(n)) for n in (neu, alter_name(neu)))
    return q if p != q and not os.path.exists(p) and os.path.exists(q) else p


def _umbenennen(alt: str, neu: str, versuche: int = 6) -> bool:
    """Windows gibt eine eben noch offene Datei manchmal erst nach einem Moment frei."""
    for i in range(versuche):
        try:
            os.rename(alt, neu)
            return True
        except OSError:
            if i + 1 < versuche:
                time.sleep(0.25)
    return False


def ordner_umziehen(basis: str) -> tuple:
    """<basis>\\Daten -> <basis>\\data, Dateien darin auf ihre neuen Namen. Überschreibt und löscht nie etwas.
    -> (Ordner, Zahl der umbenannten Dateien, was gerade nicht ging)"""
    neu, alt = os.path.join(basis, ORDNER), os.path.join(basis, ORDNER_ALT)
    if _ordner_waehlen(basis) == alt:
        if os.path.isdir(neu):                         # ohne hub.ini, z. B. halb angelegt: beiseite
            i = 1
            while os.path.exists(f"{neu}-{i}"):
                i += 1
            _umbenennen(neu, f"{neu}-{i}", 2)
        if os.path.isdir(neu) or not _umbenennen(alt, neu):
            return alt, 0, [ORDNER_ALT]
    n, offen = 0, []
    for ebene in (False, True):                        # erst die Ordner und Dateien oben, dann was in den Ordnern liegt
        rels = []
        for wurzel, _ordner, _namen in os.walk(neu):
            tiefe = 0 if wurzel == neu else os.path.relpath(wurzel, neu).count(os.sep) + 1
            if tiefe > 1:
                continue
            if (tiefe == 1) == ebene:
                v = "" if wurzel == neu else os.path.basename(wurzel) + "/"
                rels += [v + x for x in _ordner + _namen]
        for rel in rels:
            # „Sounds/neu“ (Ordner schon umbenannt) steht als „Töne/neu“ in der Tabelle
            ziel = neuer_name(rel if not ebene else alter_name(rel.split("/")[0]) + "/" + rel.split("/")[1])
            if ziel == rel or os.path.exists(os.path.join(neu, *ziel.split("/"))):
                continue
            if _umbenennen(os.path.join(neu, *rel.split("/")), os.path.join(neu, *ziel.split("/"))):
                n += 1
            else:
                offen.append(rel)
    return neu, n, offen


def umziehen() -> str:
    """Einmal beim Start, bevor der Hub eine Datei öffnet und nachdem ein alter Hub beendet ist. -> Text fürs Protokoll"""
    global DATEN
    war = DATEN
    DATEN, n, offen = ordner_umziehen(HUB)
    vorher = os.path.join(HUB, "Daten-vorher")
    if os.path.isdir(vorher) and not os.path.exists(os.path.join(HUB, "data-before")):
        _umbenennen(vorher, os.path.join(HUB, "data-before"), 2)
    text = []
    if war != DATEN:
        text.append("Ordner „Daten“ heißt jetzt „data“")
    if n:
        text.append(f"{n} Dateien haben verständliche Namen bekommen")
    if offen:
        text.append("noch gesperrt, nächster Start: " + ", ".join(offen[:6]))
    return " – ".join(text)


def daten_anlegen() -> None:
    os.makedirs(DATEN, exist_ok=True)
