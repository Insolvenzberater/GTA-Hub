"""Wunsch 19.12.: Nutzerdaten (data\\) in einen Cloud-Ordner spiegeln – z. B. Google Drive für den Desktop
(„G:\\Meine Ablage\\…“), OneDrive oder Dropbox. Der Hub kopiert nur in einen normalen Ordner, das Hochladen macht
das Drive-Programm. So überlebt alles ein Neuaufsetzen von Windows: Beim ersten Start ohne Daten sucht der Hub die
Sicherung und bietet an, sie zurückzuholen.

Ablage: <Ordner>\\data\\… (gleiche Struktur wie hier). Nicht mit: Protokolle und Test-/OCR-Bilder (ändern sich
ständig bzw. sind wertlos). Gelöscht wird in der Sicherung nie etwas – nur hinzugefügt und aktualisiert."""
import fnmatch
import json
import os
import shutil
import string
import threading
import time

from Lib import files, ini, paths

AUSLASSEN = ("car-*.webp", "car-*.jpg", "car-*.png", "hub-log*.txt", "hub-protokoll*.txt", "ocr*.png", "overlay-preview.png", "overlay-vorschau.png", "*.tmp", "*.sync-tmp")
TAKT = 60.0                  # alle 60 s nachsehen, ob sich etwas geändert hat (nur Größe/Zeit, kostet nichts)
WURZELN = ("Meine Ablage", "My Drive", "Mi unidad", "Mon Drive", "Il mio Drive", "OneDrive", "Dropbox")

stand = "aus"                # aus · bereit · sichert · fehler
fehler = ""
zuletzt = 0.0                # Zeit (time.time) der letzten erfolgreichen Sicherung
_schnappschuss: dict = {}
_lock = threading.Lock()


def _ini() -> str:
    return paths.daten("hub.ini")


def ordner() -> str:
    return ini.lesen(_ini(), "Sicherung", "Ordner", "")


def an() -> bool:
    return bool(ordner()) and ini.lesen(_ini(), "Sicherung", "An", "0") == "1"


def setzen(pfad: str, wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(_ini(), "Sicherung", "Ordner", pfad)
    ini.schreiben(_ini(), "Sicherung", "An", "1" if wert else "0")
    _schnappschuss.clear()                       # nächster Takt sichert alles einmal


def _auslassen(name: str) -> bool:
    n = name.lower()
    return any(fnmatch.fnmatch(n, m) for m in AUSLASSEN)


def _dateien(basis: str) -> dict:
    """rel. Pfad -> (Größe, mtime) aller zu sichernden Dateien unter basis."""
    erg = {}
    if not os.path.isdir(basis):
        return erg
    for wurzel, ordner_, namen in os.walk(basis):
        ordner_[:] = [o for o in ordner_ if not o.startswith(".")]
        for n in namen:
            if _auslassen(n):
                continue
            p = os.path.join(wurzel, n)
            try:
                st = os.stat(p)
            except OSError:
                continue
            erg[os.path.relpath(p, basis)] = (st.st_size, int(st.st_mtime))
    return erg


def _kopieren(quelle: str, ziel: str) -> None:
    """Erst als .sync-tmp schreiben, dann umbenennen – ein halber Stand landet nie in der Cloud."""
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    tmp = ziel + ".sync-tmp"
    shutil.copy2(quelle, tmp)
    files.tauschen(tmp, ziel)


def _quelle(o: str) -> str:
    """Sicherung in diesem Ordner: data, bis 1.4.9 hieß sie Daten. Beide da (zweiter PC noch alt)? Die frischere. Sonst ""."""
    da = [os.path.join(o, n) for n in (paths.ORDNER, paths.ORDNER_ALT)]
    da = [d for d in da if os.path.isfile(os.path.join(d, "hub.ini"))]
    return max(da, key=lambda d: os.path.getmtime(os.path.join(d, "hub.ini")), default="")


def _spiegeln(von: str, nach: str, nur_neuer: bool) -> int:
    """Kopiert geänderte Dateien von -> nach (dort immer unter dem neuen Namen). nur_neuer: nur, wenn Größe oder Zeit
    abweicht. -> Anzahl."""
    hier, dort = _dateien(von), _dateien(nach)
    n = 0
    for rel, info in hier.items():
        ziel = os.path.normpath(paths.neuer_name(rel))
        if nur_neuer and dort.get(ziel) == info:
            continue
        _kopieren(os.path.join(von, rel), os.path.join(nach, ziel))
        n += 1
    return n


def sichern(erzwingen: bool = False) -> int:
    """data -> <Ordner>\\data, nur Geändertes. -> Anzahl kopierter Dateien (-1 = Fehler/aus)."""
    global stand, fehler, zuletzt, _schnappschuss
    o = ordner()
    if not o or (not erzwingen and not an()):
        stand = "aus"
        return -1
    if not _lock.acquire(blocking=False):
        return 0
    try:
        jetzt = _dateien(paths.DATEN)
        if not erzwingen and jetzt == _schnappschuss:
            stand = "bereit"
            return 0
        lw = os.path.splitdrive(o)[0]
        if lw and not os.path.isdir(lw + os.sep):
            stand, fehler = "fehler", "Laufwerk nicht gefunden. Läuft das Drive-Programm?"
            return -1
        stand = "sichert"
        n = _spiegeln(paths.DATEN, paths.ordner_umziehen(o)[0], True)
        _schnappschuss, zuletzt, stand, fehler = jetzt, time.time(), "bereit", ""
        global _offen
        _offen = False
        if n:
            from Lib.log import protokoll
            protokoll(f"Sicherung: {n} Datei(en) in den Cloud-Ordner kopiert")
        return n
    except OSError as e:
        stand, fehler = "fehler", str(e.strerror or e)
        return -1
    finally:
        _lock.release()


def finden() -> str:
    """Sicherung suchen (für den ersten Start ohne Daten): eingetragener Ordner, sonst auf allen Laufwerken
    unter „Meine Ablage“/„My Drive“/OneDrive/Dropbox …\\GTA-Hub bzw. …\\<Unterordner>\\GTA-Hub. -> Ordner oder ""."""
    def gueltig(p: str) -> bool:
        return bool(_quelle(p))
    o = ordner()
    if o and gueltig(o):
        return o
    kandidaten = []
    benutzer = os.path.expanduser("~")
    for w in WURZELN:
        kandidaten.append(os.path.join(benutzer, w))
    for lw in string.ascii_uppercase:
        if lw in "AB":
            continue
        r = lw + ":\\"
        if not os.path.isdir(r):
            continue
        kandidaten.append(r)
        kandidaten += [os.path.join(r, w) for w in WURZELN]
    for k in kandidaten:
        if not os.path.isdir(k):
            continue
        if gueltig(os.path.join(k, "GTA-Hub")):
            return os.path.join(k, "GTA-Hub")
        try:
            unter = [e.path for e in os.scandir(k) if e.is_dir() and not e.name.startswith(("$", "."))]
        except OSError:
            continue
        for u in unter[:200]:
            if gueltig(os.path.join(u, "GTA-Hub")):
                return os.path.join(u, "GTA-Hub")
    return ""


_vorschlag = ("", -1e9)


def vorschlag() -> str:
    """Standard (Wunsch 19.12.): Google Drive „Meine Ablage\\Gaming\\GTA-Hub“ auf dem Drive-Laufwerk (meist G:),
    sonst OneDrive/Dropbox. Änderbar über „📁 Ordner“. 1.1.58: höchstens einmal pro Minute auf allen Laufwerken
    nachsehen (leere Kartenleser/Netzlaufwerke können dabei hängen – die Einstellungsseite fragt oft)."""
    global _vorschlag
    if time.monotonic() - _vorschlag[1] < 60:
        return _vorschlag[0]
    _vorschlag = (_vorschlag_suchen(), time.monotonic())
    return _vorschlag[0]


def _vorschlag_suchen() -> str:
    for lw in string.ascii_uppercase[2:]:
        for w in WURZELN[:5]:
            p = os.path.join(lw + ":\\", w)
            if os.path.isdir(p):
                return os.path.join(p, "Gaming", "GTA-Hub")
    for w in ("OneDrive", "Dropbox"):
        p = os.path.join(os.path.expanduser("~"), w)
        if os.path.isdir(p):
            return os.path.join(p, "GTA-Hub")
    return ""


def _gta_werte_gelten() -> None:
    """Nach dem Zurückholen gelten DEINE GTA-Werte, nicht die von GTA auf diesem PC (25.12.2026): Ohne das hielte der
    Hub GTAs Standardtasten für eine Änderung von dir, und die frischere settings.xml würde deine Grafik überschreiben."""
    p = paths.daten("gta-settings.json")              # Tasten + Menü: alle Profile bekommen den Stand nur
    try:
        with open(p, encoding="utf-8") as f:
            s = json.load(f)
        s["bekannt_werte"], s["bekannt_tasten"] = [], []
        s.pop("frisch", None)
        with open(p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(s, f)
        os.replace(p + ".tmp", p)
    except (OSError, ValueError, TypeError):
        pass
    if os.path.exists(paths.daten("gta-graphics.xml")):           # Grafik: schreibt gtastart.nach_gta_ende
        with open(paths.daten("gta-settings-restore.txt"), "w", encoding="utf-8") as f:
            f.write("Aus der Sicherung zurückgeholt: " + time.strftime("%Y%m%d%H%M%S"))


def wiederherstellen(quelle: str) -> int:
    """<quelle>\\data -> data (überschreibt). Vorher wird der jetzige Stand nach data-before\\ gelegt.
    Danach ist die Sicherung eingetragen und an. -> Anzahl Dateien (-1 = Fehler)."""
    global stand, fehler
    q = _quelle(quelle)
    if not q:
        stand, fehler = "fehler", "Keine Sicherung in diesem Ordner"
        return -1
    try:
        if os.path.isdir(paths.DATEN) and os.listdir(paths.DATEN):
            alt = os.path.join(paths.HUB, "data-before")
            shutil.rmtree(alt, ignore_errors=True)
            shutil.copytree(paths.DATEN, alt)
        paths.daten_anlegen()
        n = _spiegeln(q, paths.DATEN, False)
        _gta_werte_gelten()
        setzen(quelle, True)
        from Lib.log import protokoll
        protokoll(f"Sicherung: {n} Datei(en) aus dem Cloud-Ordner zurückgeholt")
        return n
    except OSError as e:
        stand, fehler = "fehler", str(e.strerror or e)
        return -1


def zustand() -> str:
    """Für den Kreis links: "" (aus) · "ok" (alles im Drive) · "offen" (Änderung noch nicht gesichert) ·
    "sichert" · "fehler". Prüft höchstens alle 3 s (nur Größe/Zeit von ~20 Dateien)."""
    global _offen, _offen_zeit
    if not an():
        return ""
    if stand in ("sichert", "fehler"):
        return stand
    jetzt = time.monotonic()
    if jetzt - _offen_zeit > 3.0:
        _offen_zeit = jetzt
        _offen = not _schnappschuss or _dateien(paths.DATEN) != _schnappschuss
    return "offen" if _offen else "ok"


def takt() -> None:
    """Aus dem Hub-Takt (Oberflächen-Thread): sichert im Hintergrund, wenn an und etwas geändert ist."""
    global _naechste
    if not an():
        return
    jetzt = time.monotonic()
    if jetzt < _naechste:
        return
    _naechste = jetzt + TAKT
    threading.Thread(target=sichern, daemon=True, name="Sicherung").start()


_naechste = 0.0
_offen, _offen_zeit = True, 0.0
