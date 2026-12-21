"""Updates (Wunsch 18.12.): Der Hub schaut auf GitHub nach dem neuesten Release und installiert ihn auf Wunsch
selbst – ZIP laden, über den Hub-Ordner entpacken (Daten und .venv bleiben unangetastet), bei geänderten Paketen
pip, dann neu starten.

Nichts Persönliches geht raus: nur eine Anfrage an die öffentliche GitHub-Seite des Hubs.
Ein Git-Ordner (Entwickler) wird nie überschrieben – der aktualisiert sich per git."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import zipfile

from Lib import ini, pfade
from Lib.protokoll import protokoll
from Lib.version import VERSION

REPO = "Insolvenzberater/GTA-Hub"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
SEITE = f"https://github.com/{REPO}/releases/latest"
KOPF = {"User-Agent": "GTA-Hub-Updater", "Accept": "application/vnd.github+json"}
ZEITLIMIT = 15                 # s je Anfrage
PREFIX = "GTA-Hub/"            # so liegt alles in der Release-ZIP (git archive --prefix=GTA-Hub/)
NIE = ("Daten/", ".venv/", ".git/", "__pycache__/")   # wird beim Entpacken nie angefasst

stand = "aus"                  # aus · sucht · aktuell · neu · laedt · fertig · fehler · git
neueste = ""                   # z. B. "1.0.10"
fehler = ""
geprueft_um = 0.0              # time.time() der letzten erfolgreichen Prüfung (Anzeige links im Hub)
_zip_url = ""
_lock = threading.Lock()


def git_ordner() -> bool:
    return os.path.isdir(os.path.join(pfade.HUB, ".git"))


def automatisch() -> bool:
    return ini.lesen(pfade.daten("hub.ini"), "Update", "Automatisch", "0") == "1"   # 19.12.: neu = aus


def automatisch_setzen(an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(pfade.daten("hub.ini"), "Update", "Automatisch", "1" if an else "0")


def zahl(v: str) -> tuple:
    """„v1.0.10“ -> (1, 0, 10) – vergleicht richtig (1.0.10 > 1.0.9)."""
    teile = []
    for t in (v or "").strip().lstrip("vV").split("."):
        ziffern = "".join(c for c in t if c.isdigit())
        teile.append(int(ziffern) if ziffern else 0)
    return tuple(teile) or (0,)


def _holen(url: str, ziel=None):
    req = urllib.request.Request(url, headers=KOPF)
    with urllib.request.urlopen(req, timeout=ZEITLIMIT) as r:
        if ziel is None:
            return r.read()
        shutil.copyfileobj(r, ziel)


def _ueber_seite() -> tuple:
    """1.1.32: Ausweg ohne API (die erlaubt ohne Anmeldung nur 60 Anfragen/Stunde je Internetanschluss, dann
    „HTTP Error 403: rate limit exceeded“). github.com/…/releases/latest leitet auf …/releases/tag/vX um – daraus
    Tag und die ZIP-Adresse (Name wie bei jedem Release: GTA-Hub-X.zip). -> (tag, zip_url)"""
    req = urllib.request.Request(SEITE, headers={"User-Agent": "GTA-Hub-Updater"}, method="HEAD")
    with urllib.request.urlopen(req, timeout=ZEITLIMIT) as r:
        ziel = r.geturl()
    if "/releases/tag/" not in ziel:
        raise ValueError("keine Release-Seite gefunden")
    tag = urllib.parse.unquote(ziel.rsplit("/releases/tag/", 1)[1]).strip("/")
    nr = tag.lstrip("vV")
    return tag, f"https://github.com/{REPO}/releases/download/{tag}/GTA-Hub-{nr}.zip"


def pruefen() -> str:
    """Neuesten Release nachsehen -> neuer Stand („aktuell“, „neu“, „fehler“, „git“)."""
    global stand, neueste, fehler, _zip_url, geprueft_um
    with _lock:
        if stand in ("laedt", "fertig"):
            return stand
        stand = "sucht"
    try:
        try:
            d = json.loads(_holen(API).decode("utf-8"))
            tag = d.get("tag_name", "")
            url = next((a.get("browser_download_url", "") for a in d.get("assets", [])
                        if a.get("name", "").lower().endswith(".zip")), "")
        except Exception as ex_api:
            tag, url = _ueber_seite()                        # API gesperrt/gestört: über die normale Seite
            protokoll(f"Update: API ging nicht ({type(ex_api).__name__}: {str(ex_api)[:80]}) – über die Release-Seite")
        neueste, _zip_url, fehler = tag.lstrip("vV"), url, ""
        geprueft_um = time.time()
        if zahl(tag) <= zahl(VERSION):
            stand = "aktuell"
        elif git_ordner():
            stand = "git"
        else:
            stand = "neu" if url else "aktuell"
    except Exception as ex:
        fehler, stand = f"{type(ex).__name__}: {ex}"[:160], "fehler"
    return stand


def _sicher(rel: str) -> bool:
    teile = rel.replace("\\", "/").split("/")
    return bool(rel) and not rel.startswith(("/", "\\")) and ":" not in rel and ".." not in teile \
        and not any(rel.startswith(n) for n in NIE)


def _schreiben(ziel: str, inhalt: bytes) -> None:
    """Gleiche Datei -> nichts tun. Gesperrte Datei (z. B. geladene DLL) -> alte umbenennen, neue daneben."""
    if os.path.isfile(ziel):
        with open(ziel, "rb") as f:
            if f.read() == inhalt:
                return
    os.makedirs(os.path.dirname(ziel), exist_ok=True)
    try:
        with open(ziel, "wb") as f:
            f.write(inhalt)
    except PermissionError:
        alt = ziel + ".alt"
        if os.path.exists(alt):
            os.remove(alt)
        os.replace(ziel, alt)
        with open(ziel, "wb") as f:
            f.write(inhalt)


def entpacken(zip_pfad: str, hub: str) -> tuple:
    """ZIP über den Hub-Ordner legen. -> (Anzahl geänderter Dateien, requirements.txt geändert?)."""
    with zipfile.ZipFile(zip_pfad) as z:
        namen = [n for n in z.namelist() if not n.endswith("/")]
        if not namen or not all(n.startswith(PREFIX) for n in namen) or PREFIX + "GTA-Hub.pyw" not in namen:
            raise ValueError("ZIP sieht nicht wie ein GTA-Hub-Release aus")
        dateien = {}
        for n in namen:
            rel = n[len(PREFIX):]
            if _sicher(rel):
                dateien[rel] = z.read(n)                     # erst alles lesen – kaputte ZIP fällt hier auf
    req_alt = b""
    rp = os.path.join(hub, "requirements.txt")
    if os.path.isfile(rp):
        with open(rp, "rb") as f:
            req_alt = f.read()
    geaendert = 0
    for rel, inhalt in dateien.items():
        ziel = os.path.join(hub, *rel.split("/"))
        vorher = open(ziel, "rb").read() if os.path.isfile(ziel) else None
        if vorher != inhalt:
            _schreiben(ziel, inhalt)
            geaendert += 1
    return geaendert, dateien.get("requirements.txt", req_alt).strip() != req_alt.strip()


def _pip(hub: str) -> None:
    py = os.path.join(hub, ".venv", "Scripts", "python.exe")
    if not os.path.isfile(py):
        py = sys.executable
    r = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                        os.path.join(hub, "requirements.txt")], cwd=hub, capture_output=True, text=True,
                       timeout=900, creationflags=0x08000000)              # CREATE_NO_WINDOW
    if r.returncode:
        raise RuntimeError("pip: " + (r.stderr or r.stdout).strip().splitlines()[-1][:120])


def installieren() -> bool:
    """Neueste Version laden und entpacken (blockiert – im Hintergrund aufrufen). True = fertig, neu starten."""
    global stand, fehler
    with _lock:
        if stand != "neu" or git_ordner():
            return False
        stand = "laedt"
    tmp = os.path.join(tempfile.gettempdir(), f"GTA-Hub-{neueste}.zip")
    try:
        with open(tmp, "wb") as f:
            _holen(_zip_url, f)
        n, req = entpacken(tmp, pfade.HUB)
        if req:
            protokoll("Update: Pakete geändert – pip install")
            _pip(pfade.HUB)
        protokoll(f"Update auf {neueste} installiert ({n} Dateien)")
        stand = "fertig"
        return True
    except Exception as ex:
        fehler, stand = f"{type(ex).__name__}: {ex}"[:160], "fehler"
        protokoll("Update fehlgeschlagen: " + fehler)
        return False
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
