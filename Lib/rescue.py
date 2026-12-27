"""Rettung (1.5.6, Wunsch 27.12.: „Sicherheits-Dings, das Kaputtmachen durch Updates verhindert und im Notfall neu zieht“).

GTA-Hub.pyw fragt hier zweimal nach:
  · beim Start: Ist das letzte Update mittendrin abgebrochen (Stromausfall)?  -> alles neu ziehen
  · wenn der Start mit einem Fehler endet                                    -> 1. Mal den neuesten Release neu ziehen,
                                                                                2. Mal den davor, danach nur noch Bescheid sagen
Sobald das Fenster steht (geschafft), ist alles vergessen. Eigene Daten (data\\) und .venv bleiben immer unangetastet, ein
Git-Ordner (Entwickler) wird nie überschrieben.

Wie package.py nur Standardbibliothek: Das hier muss laufen, wenn sonst nichts mehr läuft."""
import ctypes
import io
import json
import os
import shutil
import time

from . import package

HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MERKER = os.path.join(HUB, "data", "rescue.json")        # {"update": "1.5.6"} = läuft gerade · {"versuche": 1}
STUFEN = 2                                               # so oft neu ziehen, bevor nur noch die Meldung kommt


def _lesen() -> dict:
    try:
        with open(MERKER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _schreiben(d: dict) -> None:
    try:
        if d:
            os.makedirs(os.path.dirname(MERKER), exist_ok=True)
            with open(MERKER, "w", encoding="utf-8") as f:
                json.dump(d, f)
        elif os.path.exists(MERKER):
            os.remove(MERKER)
    except OSError:
        pass


def _log(text: str) -> None:
    try:
        with open(os.path.join(HUB, "data", "hub-log.txt"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%d.%m. %H:%M:%S") + "  Rettung: " + text + "\n")
    except OSError:
        pass


# --- vom Update --------------------------------------------------------------------------------------------------------
def update_beginnt(version: str) -> None:
    _schreiben({**_lesen(), "update": version})


def update_fertig() -> None:
    d = _lesen()
    if d.pop("update", None) is not None:
        _schreiben(d)


# --- vom Start ---------------------------------------------------------------------------------------------------------
def update_abgebrochen() -> bool:
    return bool(_lesen().get("update"))


def geschafft() -> bool:
    """Das Fenster steht. -> True, wenn der Hub dafür vorher repariert wurde."""
    d = _lesen()
    _schreiben({})
    return bool(d.get("versuche"))


def reparieren(grund: str) -> bool:
    """Hub-Dateien frisch von GitHub. -> True = neu starten, False = ging nicht (oder schon oft genug versucht)"""
    d = _lesen()
    versuch = int(d.get("versuche") or 0)
    _log(f"{grund} (Versuch {versuch + 1})")
    if versuch >= STUFEN or os.path.isdir(os.path.join(HUB, ".git")):
        return False
    _schreiben({**d, "versuche": versuch + 1})
    try:
        if versuch:
            tag, url, digest, groesse = [r for r in package.fruehere() if r[1]][versuch]
        else:
            try:
                tag, url, digest, groesse = package.neuester()
            except Exception:                            # API gesperrt: über die normale Seite
                (tag, url), digest, groesse = package.ueber_seite(), "", 0
        roh = package.laden(url, groesse)
        package.pruefen(roh, digest)
        n, _ = package.entpacken(io.BytesIO(roh), HUB, lambda inhalt, anders: package.pakete(HUB, inhalt) if anders else None)
        for ordner in ("Lib", "Module"):                 # übersetzte Reste können selbst der Fehler sein, Python baut sie neu
            shutil.rmtree(os.path.join(HUB, ordner, "__pycache__"), ignore_errors=True)
        update_fertig()
        _log(f"{tag} neu gezogen ({n} Dateien geändert), starte neu")
        return True
    except Exception as ex:
        _log(f"ging nicht ({type(ex).__name__}: {str(ex)[:140]})")
        return False


def melden(fehler: str) -> None:
    de = (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x07
    text = ("GTA Hub konnte nicht starten:\n{0}\n\nDeine Daten sind unverändert. Lade die neueste Version hier und entpacke sie "
            "über den Hub-Ordner:\n{1}" if de else
            "GTA Hub could not start:\n{0}\n\nYour data is unchanged. Download the latest version here and unpack it over the "
            "hub folder:\n{1}").format(fehler, package.SEITE)
    ctypes.windll.user32.MessageBoxW(None, text, "GTA Hub", 0x10)
