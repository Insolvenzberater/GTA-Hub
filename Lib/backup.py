"""Wunsch 19.12.: Nutzerdaten (data\\) in einen Cloud-Ordner spiegeln – z. B. Google Drive für den Desktop
(„G:\\Meine Ablage\\…“), OneDrive oder Dropbox. Der Hub kopiert nur in einen normalen Ordner, das Hochladen macht
das Drive-Programm. So überlebt alles ein Neuaufsetzen von Windows: Beim ersten Start ohne Daten sucht der Hub die
Sicherung und bietet an, sie zurückzuholen.

Ablage: <Ordner>\\<PC-Name>\\data\\… (gleiche Struktur wie hier). Bis 1.7.13 lag alles direkt in <Ordner>\\data, dann hätten
sich mehrere PCs gegenseitig überschrieben (Wunsch 31.12.). Nicht mit: Test-/OCR-Bilder (wertlos). Gelöscht wird in der
Sicherung nie etwas – nur hinzugefügt und aktualisiert. Neben data liegen status.json (Version, Konto, was gerade läuft)
und das Ende des Protokolls: So lässt sich an einem PC nachsehen, was die anderen machen."""
import fnmatch
import json
import os
import re
import shutil
import string
import threading
import time

from Lib import files, ini, paths

AUSLASSEN = ("car-*.webp", "car-*.jpg", "car-*.png", "hub-log*.txt", "hub-protokoll*.txt", "ocr*.png", "overlay-preview.png", "overlay-vorschau.png", "*.tmp", "*.sync-tmp")
PROTOKOLL_ENDE = 300_000     # Bytes: so viel vom Protokoll kommt mit
LEBENSZEICHEN = 600.0        # s: spätestens so oft ein neuer status.json, auch wenn sich nichts geändert hat
TAKT = 60.0                  # alle 60 s nachsehen, ob sich etwas geändert hat (nur Größe/Zeit, kostet nichts)
WURZELN = ("Meine Ablage", "My Drive", "Mi unidad", "Mon Drive", "Il mio Drive", "OneDrive", "Dropbox")

stand = "aus"                # aus · bereit · sichert · fehler
fehler = ""
zuletzt = 0.0                # Zeit (time.time) der letzten erfolgreichen Sicherung
_schnappschuss: dict = {}
_lock = threading.Lock()
lage = None                  # Funktion -> dict für status.json (setzt das Hauptfenster)
_berichtet = (None, 0.0)     # (was zuletzt drinstand, wann)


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
    ini.schreiben(_ini(), "Sicherung", "JePC", "1")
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


def pc() -> str:
    return re.sub(r'[<>:"/\\|?*]', "_", os.environ.get("COMPUTERNAME", "")).strip(" .") or "PC"


def _alte(o: str) -> str:
    """Sicherung direkt im Ordner (bis 1.7.13): data, bis 1.4.9 hieß sie Daten. Beide da? Die frischere. Sonst ""."""
    da = [os.path.join(o, n) for n in (paths.ORDNER, paths.ORDNER_ALT)]
    da = [d for d in da if os.path.isfile(os.path.join(d, "hub.ini"))]
    return max(da, key=lambda d: os.path.getmtime(os.path.join(d, "hub.ini")), default="")


def quellen(o: str) -> list:
    """Alle Sicherungen in diesem Ordner -> [(PC-Name, Pfad)], dieser PC zuerst, dann die frischeste. Name "" = von vor 1.7.14."""
    try:
        namen = [e.name for e in os.scandir(o) if e.is_dir() and not e.name.startswith(".")]
    except OSError:
        return []
    da = [(n, os.path.join(o, n, paths.ORDNER)) for n in namen if n not in (paths.ORDNER, paths.ORDNER_ALT)]
    da = [(n, d) for n, d in da if os.path.isfile(os.path.join(d, "hub.ini"))]
    if _alte(o):
        da.append(("", _alte(o)))
    return sorted(da, key=lambda x: (x[0] != pc(), -os.path.getmtime(os.path.join(x[1], "hub.ini"))))


def _einziehen(o: str) -> str:
    """-> Ordner dieses PCs. Lief die Sicherung hier schon vor 1.7.14, zieht sie einmal dorthin um. Hat jemand den Ordner
    erst jetzt gewählt, gehört das alte data einem anderen PC und bleibt liegen."""
    mein = os.path.join(o, pc())
    if ini.lesen(_ini(), "Sicherung", "JePC", "") != "1":
        if _alte(o) and not os.path.exists(os.path.join(mein, paths.ORDNER)):
            os.makedirs(mein, exist_ok=True)
            os.rename(paths.ordner_umziehen(o)[0], os.path.join(mein, paths.ORDNER))
        ini.schreiben(_ini(), "Sicherung", "JePC", "1")
    return mein


def _berichten(mein: str) -> None:
    """status.json und das Ende des Protokolls neben die Daten legen, wenn sich etwas geändert hat."""
    global _berichtet
    try:
        st = lage() if lage else {}
        log = paths.daten("hub-log.txt")
        gross = os.path.getsize(log) if os.path.exists(log) else 0
        neu = (json.dumps(st, sort_keys=True, default=str), gross)
        if neu == _berichtet[0] and time.monotonic() - _berichtet[1] < LEBENSZEICHEN:
            return
        os.makedirs(mein, exist_ok=True)
        teile = {"status.json": json.dumps({"pc": pc(), "zeit": time.strftime("%d.%m.%Y %H:%M:%S"), **st},
                                           ensure_ascii=False, indent=1, default=str).encode("utf-8")}
        if gross:
            with open(log, "rb") as f:
                f.seek(max(0, gross - PROTOKOLL_ENDE))
                ende = f.read()
            teile["hub-log.txt"] = ende if gross <= PROTOKOLL_ENDE else ende[ende.find(b"\n") + 1:]
        for name, inhalt in teile.items():
            ziel = os.path.join(mein, name)
            with open(ziel + ".sync-tmp", "wb") as f:
                f.write(inhalt)
            files.tauschen(ziel + ".sync-tmp", ziel)
        _berichtet = neu, time.monotonic()
    except Exception as e:                       # nur eine Zugabe: darf die Sicherung nie stören
        if not isinstance(e, OSError):           # Drive gerade weg meldet schon die Sicherung selbst
            from Lib.log import protokoll
            protokoll(f"Sicherung: Status nicht geschrieben: {e!r}")
            _berichtet = None, time.monotonic()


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
    """data -> <Ordner>\\<PC-Name>\\data, nur Geändertes. -> Anzahl kopierter Dateien (-1 = Fehler/aus)."""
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
            _berichten(os.path.join(o, pc()))
            return 0
        lw = os.path.splitdrive(o)[0]
        if lw and not os.path.isdir(lw + os.sep):
            stand, fehler = "fehler", "Laufwerk nicht gefunden. Läuft das Drive-Programm?"
            return -1
        stand = "sichert"
        mein = _einziehen(o)
        n = _spiegeln(paths.DATEN, os.path.join(mein, paths.ORDNER), True)
        _schnappschuss, zuletzt, stand, fehler = jetzt, time.time(), "bereit", ""
        _berichten(mein)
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
        return bool(quellen(p))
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


def wiederherstellen(quelle: str, von: str = "") -> int:
    """Sicherung aus dem Ordner -> data (überschreibt). von = Pfad aus quellen(), sonst dieser PC oder die frischeste. Vorher
    wird der jetzige Stand nach data-before\\ gelegt. Danach ist die Sicherung eingetragen und an. -> Anzahl (-1 = Fehler)."""
    global stand, fehler
    q = von or next((d for _n, d in quellen(quelle)), "")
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
