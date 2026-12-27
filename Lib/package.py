"""Das Hub-Paket von GitHub: neuesten Release finden, laden, prüfen, zur Probe starten und über den Hub-Ordner legen (1.5.6).

Benutzt vom Update (update.py) und von der Rettung (rescue.py). Darum NUR Standardbibliothek und nichts aus dem Hub: Was hier
steht, muss auch dann laufen, wenn sonst alles kaputt ist. Keine Texte übersetzen, kein Protokoll – das machen die Aufrufer."""
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
import zipfile

REPO = "Insolvenzberater/GTA-Hub"
API = f"https://api.github.com/repos/{REPO}/releases"
SEITE = f"https://github.com/{REPO}/releases/latest"
KOPF = {"User-Agent": "GTA-Hub-Updater", "Accept": "application/vnd.github+json"}
ZEITLIMIT = 15                 # s je Anfrage
PREFIX = "GTA-Hub/"            # so liegt alles in der Release-ZIP (git archive --prefix=GTA-Hub/)
NIE = ("data/", "Daten/", ".venv/", ".git/", "__pycache__/")   # wird beim Entpacken nie angefasst
PROBE_MAX = 90                 # s: so lange darf der Probestart dauern


def holen(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=KOPF), timeout=ZEITLIMIT) as r:
        return r.read()


def _release(d: dict) -> tuple:
    """GitHub-Antwort -> (tag, zip_url, digest, größe)"""
    a = next((a for a in d.get("assets", []) if a.get("name", "").lower().endswith(".zip")), {})
    return d.get("tag_name", ""), a.get("browser_download_url", ""), str(a.get("digest") or ""), int(a.get("size") or 0)


def neuester() -> tuple:
    return _release(json.loads(holen(API + "/latest").decode("utf-8")))


def fruehere(anzahl: int = 5) -> list:
    """Die letzten Releases, neuester zuerst."""
    return [_release(d) for d in json.loads(holen(f"{API}?per_page={anzahl}").decode("utf-8")) if not d.get("prerelease")]


def ueber_seite() -> tuple:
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


def laden(url: str, groesse: int = 0, melden=None) -> bytes:
    """ZIP laden; melden(0..1) unterwegs."""
    req = urllib.request.Request(url, headers={"User-Agent": "GTA-Hub-Updater"})
    with urllib.request.urlopen(req, timeout=ZEITLIMIT) as r:
        gesamt = int(r.headers.get("Content-Length") or groesse or 0)
        teile, n = [], 0
        while True:
            b = r.read(65536)
            if not b:
                break
            teile.append(b)
            n += len(b)
            if gesamt and melden:
                melden(min(1.0, n / gesamt))
    if gesamt and n != gesamt:
        raise ValueError("Download unvollständig")
    return b"".join(teile)


def pruefen(roh: bytes, digest: str = "") -> None:
    """Erst wenn alles stimmt, wird später eine Datei angefasst: Prüfsumme von GitHub, ZIP heil, Code übersetzbar."""
    if digest.startswith("sha256:") and hashlib.sha256(roh).hexdigest() != digest[7:].lower():
        raise ValueError("Prüfsumme stimmt nicht")
    with zipfile.ZipFile(io.BytesIO(roh)) as z:
        if z.testzip():
            raise ValueError("ZIP ist beschädigt")
        for n in z.namelist():
            if n.endswith((".py", ".pyw")):
                compile(z.read(n).decode("utf-8-sig"), n, "exec")


def python(hub: str) -> str:
    p = os.path.join(hub, ".venv", "Scripts", "python.exe")
    return p if os.path.isfile(p) else sys.executable


def probe(roh: bytes, hub: str) -> str:
    """Vor dem Einspielen: das Paket in einen Wegwerf-Ordner legen und jede Datei darin einmal wirklich laden („GTA-Hub.pyw
    --check“). -> "" = startet, sonst der Fehler. Brauchen die neuen Dateien andere Pakete, sind die hier schon installiert."""
    d = tempfile.mkdtemp(prefix="GTA-Hub-Probe-")
    try:
        with zipfile.ZipFile(io.BytesIO(roh)) as z:
            z.extractall(d)                              # zipfile lässt keine Pfade nach draußen
        try:
            r = subprocess.run([python(hub), os.path.join(d, PREFIX.strip("/"), "GTA-Hub.pyw"), "--check"], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=PROBE_MAX, cwd=d,
                               env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"},
                               creationflags=0x08000000 | 0x4000)      # CREATE_NO_WINDOW, niedrige Priorität
        except subprocess.TimeoutExpired:
            return ""                                    # langsamer PC ist kein kaputtes Update
        return "" if r.returncode == 0 else ((r.stderr or r.stdout).strip().splitlines() or [f"Code {r.returncode}"])[-1][:160]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def sicher(rel: str) -> bool:
    teile = rel.replace("\\", "/").split("/")
    return bool(rel) and not rel.startswith(("/", "\\")) and ":" not in rel and ".." not in teile \
        and not any(rel.startswith(n) for n in NIE)


def schreiben(ziel: str, inhalt: bytes) -> None:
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


def entpacken(zip_pfad, hub: str, vorher_tun=None, melden=None) -> tuple:
    """ZIP (Pfad oder Datei-Objekt) über den Hub-Ordner legen. -> (Anzahl geänderter Dateien, requirements.txt geändert?).
    vorher_tun(requirements.txt, geändert?): läuft, bevor die erste Datei angefasst wird. Fehler mittendrin -> alles zurück."""
    with zipfile.ZipFile(zip_pfad) as z:
        namen = [n for n in z.namelist() if not n.endswith("/")]
        if not namen or not all(n.startswith(PREFIX) for n in namen) or PREFIX + "GTA-Hub.pyw" not in namen:
            raise ValueError("ZIP sieht nicht wie ein GTA-Hub-Release aus")
        dateien = {}
        for n in namen:
            rel = n[len(PREFIX):]
            if sicher(rel):
                dateien[rel] = z.read(n)                     # erst alles lesen – kaputte ZIP fällt hier auf
    req_alt = b""
    rp = os.path.join(hub, "requirements.txt")
    if os.path.isfile(rp):
        with open(rp, "rb") as f:
            req_alt = f.read()
    req_neu = dateien.get("requirements.txt", req_alt)
    anders = req_neu.split() != req_alt.split()
    if vorher_tun:
        vorher_tun(req_neu, anders)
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
                schreiben(ziel, inhalt)
    except Exception:
        for ziel, alt in vorher.items():
            try:
                if alt is not None:
                    schreiben(ziel, alt)
                elif os.path.isfile(ziel):
                    os.remove(ziel)
            except OSError:
                pass                                     # die Rettung zieht beim nächsten Start alles neu
        raise
    return len(vorher), anders


def pip(hub: str, req: str = "") -> None:
    r = subprocess.run([python(hub), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                        req or os.path.join(hub, "requirements.txt")], cwd=hub, capture_output=True, text=True,
                       timeout=900, creationflags=0x08000000)              # CREATE_NO_WINDOW
    if r.returncode:
        raise RuntimeError("pip: " + (r.stderr or r.stdout).strip().splitlines()[-1][:120])


def pakete(hub: str, inhalt: bytes) -> None:
    fd, pfad = tempfile.mkstemp(prefix="GTA-Hub-", suffix=".txt")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(inhalt)
        pip(hub, pfad)
    finally:
        try:
            os.remove(pfad)
        except OSError:
            pass
