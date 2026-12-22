"""Updates (Wunsch 18.12.): Der Hub schaut auf GitHub nach dem neuesten Release und installiert ihn auf Wunsch
selbst – ZIP laden, über den Hub-Ordner entpacken (Daten und .venv bleiben unangetastet), bei geänderten Paketen
pip, dann neu starten.

1.1.70 (Wunsch 22.12.: „andere Update-Vorgänge vergleichen, das Beste raussuchen“): Wie bei Chrome & Co. wird eine neue
Version still im Hintergrund geladen und geprüft (Prüfsumme, ZIP heil, Code übersetzbar) – ein Klick braucht dann nur noch
einen kurzen Neustart. Geht beim Einspielen etwas schief, kommen alle alten Dateien zurück. Danach zeigt der Hub, was neu ist.

Nichts Persönliches geht raus: nur eine Anfrage an die öffentliche GitHub-Seite des Hubs.
Ein Git-Ordner (Entwickler) wird nie überschrieben – der aktualisiert sich per git."""
import hashlib
import io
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
from Lib.sprache import ue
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
fehler_bei = ""                # "suche" (offline …) oder "laden" (Update selbst ging nicht -> Knopf „nochmal“)
fortschritt = 0.0              # 0..1: Laden bis LADE_TEIL, Einspielen der Rest (für den Ladebalken)
LADE_TEIL = 0.7
_zip_url = _digest = ""
_groesse = 0
_paket = ("", b"")             # (Version, geprüfte ZIP) – fertig geladen, wartet auf den Klick
_lock = threading.Lock()
_lade_lock = threading.Lock()
NEU_DATEI = "update-neu.json"  # nach dem Update: von, auf, Neuerungen (für „Was ist neu?“)
NEU_TAGE = 1                   # so lange bleibt der Hinweis, wenn niemand klickt
VERSIONEN_MAX = 4              # so viele übersprungene Versionen zeigt „Was ist neu?“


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


def _laden(url: str) -> bytes:
    """ZIP laden, dabei fortschritt setzen."""
    global fortschritt
    req = urllib.request.Request(url, headers={"User-Agent": "GTA-Hub-Updater"})
    with urllib.request.urlopen(req, timeout=ZEITLIMIT) as r:
        gesamt = int(r.headers.get("Content-Length") or _groesse or 0)
        teile, n = [], 0
        while True:
            b = r.read(65536)
            if not b:
                break
            teile.append(b)
            n += len(b)
            if gesamt:
                fortschritt = min(1.0, n / gesamt) * LADE_TEIL
    if gesamt and n != gesamt:
        raise ValueError(ue("Download unvollständig"))
    return b"".join(teile)


def _paket_pruefen(roh: bytes, digest: str = "") -> None:
    """Erst wenn alles stimmt, wird später eine Datei angefasst: Prüfsumme von GitHub, ZIP heil, Code übersetzbar."""
    if digest.startswith("sha256:") and hashlib.sha256(roh).hexdigest() != digest[7:].lower():
        raise ValueError(ue("Prüfsumme stimmt nicht"))
    with zipfile.ZipFile(io.BytesIO(roh)) as z:
        if z.testzip():
            raise ValueError(ue("ZIP ist beschädigt"))
        for n in z.namelist():
            if n.endswith((".py", ".pyw")):
                compile(z.read(n).decode("utf-8-sig"), n, "exec")


def paket_holen() -> bytes:
    """Neueste Version laden und prüfen (einmal – danach liegt sie bereit). Fehler -> Ausnahme."""
    global _paket, fortschritt
    with _lade_lock:
        v = neueste
        if _paket[0] == v and _paket[1]:
            return _paket[1]
        fortschritt = 0.0
        roh = _laden(_zip_url)
        _paket_pruefen(roh, _digest)
        _paket = (v, roh)
        protokoll(f"Update: {v} geladen und geprüft ({len(roh) // 1024} KB)")
        return roh


def bereit() -> bool:
    return bool(_paket[1]) and _paket[0] == neueste


def vorladen() -> None:
    """Still im Hintergrund. Klappt es nicht, lädt eben erst der Klick."""
    if stand != "neu" or bereit() or git_ordner():
        return
    try:
        paket_holen()
    except Exception as ex:
        protokoll(f"Update: Vorladen ging nicht ({type(ex).__name__}: {str(ex)[:100]})")


# --- Was ist neu? ------------------------------------------------------------------------------------------------------
def neuerungen(text: str, en: bool) -> str:
    """Release-Text (EN, „---“, DE) -> nur eine Sprache, ohne Markdown und ohne den „Hubs ab …“-Satz."""
    teile = (text or "").replace("\r\n", "\n").split("\n---\n")
    t = teile[0] if en or len(teile) < 2 else teile[1]
    z = [x.rstrip() for x in t.split("\n") if x.strip() and not x.startswith(("Hubs ab ", "Hubs from ")) and not x.startswith("#")]
    t = "\n".join("•  " + x[2:] if x.startswith(("- ", "* ")) else x for x in z)
    return t.replace("**", "").replace("`", "")


def _merken() -> None:
    """Vor dem Neustart: Texte aller Versionen zwischen jetzt und der neuen (bestes Bemühen, nie ein Hindernis)."""
    liste = []
    try:
        for d in json.loads(_holen(f"https://api.github.com/repos/{REPO}/releases?per_page=30").decode("utf-8")):
            v = str(d.get("tag_name", "")).lstrip("vV")
            if zahl(VERSION) < zahl(v) <= zahl(neueste):
                liste.append([v, str(d.get("body") or "")])
    except Exception as ex:
        protokoll(f"Update: Neuerungen nicht gelesen ({type(ex).__name__})")
    liste.sort(key=lambda x: zahl(x[0]), reverse=True)
    try:
        with open(pfade.daten(NEU_DATEI), "w", encoding="utf-8") as f:
            json.dump({"von": VERSION, "auf": neueste, "um": time.time(), "texte": liste[:VERSIONEN_MAX]}, f, ensure_ascii=False)
    except OSError:
        pass


def gerade_aktualisiert() -> dict:
    """Nach einem Update: {"von", "auf", "texte"} – {} wenn nicht, schon gesehen oder zu lange her."""
    try:
        with open(pfade.daten(NEU_DATEI), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("auf") == VERSION and 0 <= time.time() - float(d.get("um", 0)) < NEU_TAGE * 86400:
            return d
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {}


def gesehen() -> None:
    try:
        os.remove(pfade.daten(NEU_DATEI))
    except OSError:
        pass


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
    global stand, neueste, fehler, fehler_bei, _zip_url, _digest, _groesse, geprueft_um
    with _lock:
        if stand in ("laedt", "fertig"):
            return stand
        stand = "sucht"
    try:
        try:
            d = json.loads(_holen(API).decode("utf-8"))
            tag = d.get("tag_name", "")
            a = next((a for a in d.get("assets", []) if a.get("name", "").lower().endswith(".zip")), {})
            url, digest, groesse = a.get("browser_download_url", ""), str(a.get("digest") or ""), int(a.get("size") or 0)
        except Exception as ex_api:
            (tag, url), digest, groesse = _ueber_seite(), "", 0   # API gesperrt/gestört: über die normale Seite
            protokoll(f"Update: API ging nicht ({type(ex_api).__name__}: {str(ex_api)[:80]}) – über die Release-Seite")
        neueste, _zip_url, _digest, _groesse, fehler, fehler_bei = tag.lstrip("vV"), url, digest, groesse, "", ""
        geprueft_um = time.time()
        if zahl(tag) <= zahl(VERSION):
            stand = "aktuell"
        elif git_ordner():
            stand = "git"
        else:
            stand = "neu" if url else "aktuell"
    except Exception as ex:
        fehler, fehler_bei, stand = f"{type(ex).__name__}: {ex}"[:160], "suche", "fehler"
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
    tmp = ziel + ".neu"
    try:                                                 # erst daneben, dann tauschen: nie eine halbe Datei (Stromausfall)
        with open(tmp, "wb") as f:
            f.write(inhalt)
        os.replace(tmp, ziel)
    except PermissionError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        alt = ziel + ".alt"
        if os.path.exists(alt):
            os.remove(alt)
        os.replace(ziel, alt)
        with open(ziel, "wb") as f:
            f.write(inhalt)


def entpacken(zip_pfad, hub: str, pakete=None, melden=None) -> tuple:
    """ZIP (Pfad oder Datei-Objekt) über den Hub-Ordner legen. -> (Anzahl geänderter Dateien, requirements.txt geändert?).
    pakete(inhalt): installiert geänderte Pakete, bevor die erste Datei angefasst wird. Fehler mittendrin -> alles zurück."""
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
    req_neu = dateien.get("requirements.txt", req_alt)
    anders = req_neu.split() != req_alt.split()
    if anders and pakete:
        pakete(req_neu)
    vorher = {}                                              # Ziel -> alter Inhalt (None = gab es nicht)
    try:
        for i, (rel, inhalt) in enumerate(dateien.items()):
            if melden:
                melden(i / len(dateien))
            ziel = os.path.join(hub, *rel.split("/"))
            alt = None
            if os.path.isfile(ziel):
                with open(ziel, "rb") as f:
                    alt = f.read()
            if alt != inhalt:
                vorher[ziel] = alt
                _schreiben(ziel, inhalt)
    except Exception:
        for ziel, alt in vorher.items():
            try:
                if alt is not None:
                    _schreiben(ziel, alt)
                elif os.path.isfile(ziel):
                    os.remove(ziel)
            except OSError as ex:
                protokoll(f"Update: {os.path.basename(ziel)} nicht zurückgeholt ({ex})")
        protokoll("Update: Einspielen ging nicht – alte Version ist wieder da")
        raise
    return len(vorher), anders


FRUEHER = "Lib/frueher.txt"    # 1.1.58: Dateien, die früher zum Hub gehörten und jetzt nicht mehr (aus git, je Release)


def aufraeumen(hub: str = "") -> int:
    """1.1.58 (Wunsch 21.12.: „Update soll keine Leichen hinterlassen“): beim Start im Hintergrund Altlasten weg –
    Dateien aus Lib/frueher.txt (alte Icons, alte AutoHotkey-Dateien …), „.alt“-Reste von gesperrten Dateien,
    verwaiste __pycache__-Dateien und leer gewordene Ordner. Nie: Daten, .venv, .git; nie in einem Git-Ordner.
    Nur, was laut Liste früher zum Hub gehörte – eigene Dateien bleiben. -> Anzahl entfernter Dateien."""
    hub = hub or pfade.HUB
    if os.path.isdir(os.path.join(hub, ".git")):
        return 0
    weg, ordner = 0, set()

    def loeschen(pfad: str) -> None:
        nonlocal weg
        try:
            os.remove(pfad)
            weg += 1
            ordner.add(os.path.dirname(pfad))
        except OSError:
            pass                                         # gesperrt -> beim nächsten Start

    liste = os.path.join(hub, *FRUEHER.split("/"))
    try:
        with open(liste, encoding="utf-8") as f:
            frueher = [z.strip() for z in f if z.strip() and not z.startswith("#")]
    except OSError:
        frueher = []
    for rel in frueher:
        if not _sicher(rel):
            continue
        p = os.path.join(hub, *rel.split("/"))
        if os.path.isfile(p):
            loeschen(p)
    for wurzel, dirs, files in os.walk(hub):
        rel_w = os.path.relpath(wurzel, hub).replace("\\", "/")
        if rel_w != "." and any((rel_w + "/").startswith(n) for n in NIE if n != "__pycache__/"):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in (".git", ".venv", "Daten", "Daten-vorher")]
        for name in files:
            if name.endswith((".alt", ".neu")):
                loeschen(os.path.join(wurzel, name))
        if os.path.basename(wurzel) == "__pycache__":   # .pyc ohne .py daneben (gelöschtes Modul)
            eltern = os.path.dirname(wurzel)
            for name in files:
                if name.endswith(".pyc") and not os.path.isfile(os.path.join(eltern, name.split(".")[0] + ".py")):
                    loeschen(os.path.join(wurzel, name))
    for d in sorted(ordner, key=len, reverse=True):     # leer gewordene Ordner (nie den Hub selbst)
        while d and os.path.normcase(d) != os.path.normcase(hub) and os.path.isdir(d):
            try:
                os.rmdir(d)                               # geht nur, wenn leer
            except OSError:
                break
            d = os.path.dirname(d)
    if weg:
        protokoll(f"Update: {weg} alte Datei(en) aufgeräumt")
    return weg


def _pip(hub: str, req: str = "") -> None:
    py = os.path.join(hub, ".venv", "Scripts", "python.exe")
    if not os.path.isfile(py):
        py = sys.executable
    r = subprocess.run([py, "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                        req or os.path.join(hub, "requirements.txt")], cwd=hub, capture_output=True, text=True,
                       timeout=900, creationflags=0x08000000)              # CREATE_NO_WINDOW
    if r.returncode:
        raise RuntimeError("pip: " + (r.stderr or r.stdout).strip().splitlines()[-1][:120])


def _pakete(hub: str, inhalt: bytes) -> None:
    protokoll("Update: Pakete geändert – pip install")
    fd, pfad = tempfile.mkstemp(prefix="GTA-Hub-", suffix=".txt")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(inhalt)
        _pip(hub, pfad)
    finally:
        try:
            os.remove(pfad)
        except OSError:
            pass


def installieren() -> bool:
    """Neueste Version (laden und) einspielen (blockiert – im Hintergrund aufrufen). True = fertig, neu starten."""
    global stand, fehler, fehler_bei, fortschritt
    with _lock:
        if stand != "neu" or git_ordner():
            return False
        stand = "laedt"
    try:
        roh = paket_holen()
        fortschritt = LADE_TEIL
        _merken()

        def melden(v: float) -> None:
            global fortschritt
            fortschritt = LADE_TEIL + (1 - LADE_TEIL) * v
        n, _req = entpacken(io.BytesIO(roh), pfade.HUB, lambda inhalt: _pakete(pfade.HUB, inhalt), melden)
        fortschritt = 1.0
        protokoll(f"Update auf {neueste} installiert ({n} Dateien)")
        stand = "fertig"
        return True
    except Exception as ex:
        gesehen()
        fehler, fehler_bei, stand = f"{type(ex).__name__}: {ex}"[:160], "laden", "fehler"
        protokoll("Update fehlgeschlagen: " + fehler)
        return False
