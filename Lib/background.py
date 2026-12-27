"""Hintergrundsteuerung (1.5.14): Sie braucht zwei Programme, immer beide zusammen.

  ViGEmBus  der virtuelle Xbox-Controller, mit dem der Hub GTA steuert (Lib\\vigem.py)
  HidHide   versteckt ihn vor allen anderen Spielen (Lib\\hidhide.py)

Wer AFK nur „Im Vordergrund“ benutzt, braucht keins davon. Installiert wird über Lib\\background_setup.ps1, dasselbe Skript
nimmt auch das Setup."""
import os
import subprocess
import tempfile
import threading
import winreg

from . import hidhide, paths, winapi
from .log import protokoll

SKRIPT = os.path.join(paths.LIB, "background_setup.ps1")
stand = ""                               # "" | vigem | laden | hidhide | fertig | neustart | fehler:<Grund>
laeuft = False


def _dienst(name: str) -> bool:
    return bool(winapi.reg_lesen(winreg.HKEY_LOCAL_MACHINE, "SYSTEM\\CurrentControlSet\\Services\\" + name, "ImagePath", ""))


def hidhide_geht() -> bool:
    """Nein, wenn es am PC den „XBOX Synthetic Gamepad Bus“ gibt: Den legt HidHide 1.5.230 lahm (Issue 223 bei nefarius/HidHide)."""
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Enum\SWD\SYNTHETICGAMEPADENUM"))
        return False
    except OSError:
        return True


def programme() -> dict:
    """Was gebraucht wird und ob es da ist."""
    p = {"ViGEmBus": _dienst("ViGEmBus")}
    if hidhide_geht() or _dienst("HidHide"):
        p["HidHide"] = _dienst("HidHide")
    return p


def da() -> bool:
    return all(programme().values())


def neustart_noetig() -> bool:
    """Installiert, aber Windows hat den Treiber noch nicht geladen."""
    return _dienst("HidHide") and not hidhide.geladen()


def installieren() -> bool:
    """Eigener Thread, der Stand steht in stand. Der Hub ist Admin, Windows fragt nicht noch einmal."""
    global laeuft, stand
    if laeuft:
        return False
    laeuft, stand = True, "vigem"
    threading.Thread(target=_lauf, daemon=True, name="Hintergrundsteuerung").start()
    return True


def _lauf() -> None:
    global laeuft, stand
    ordner = tempfile.mkdtemp(prefix="gta-hub-")
    datei = os.path.join(ordner, "stand.txt")
    try:
        p = subprocess.Popen(["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", SKRIPT, "-Stand", datei],
                             creationflags=subprocess.CREATE_NO_WINDOW)
        while True:
            ende = p.poll() is not None
            try:
                with open(datei, encoding="utf-8") as f:
                    neu = f.read().strip()
            except OSError:
                neu = ""
            if neu and neu != stand:
                stand = neu
                protokoll("Hintergrundsteuerung: " + stand)
            if ende:
                break
            threading.Event().wait(0.3)
        if stand not in ("fertig", "neustart") and not stand.startswith("fehler:"):
            stand = f"fehler:Code {p.returncode}"
    except OSError as e:
        stand = f"fehler:{e.strerror or e!r}"
        protokoll("Hintergrundsteuerung: " + stand)
    finally:
        laeuft = False
        try:
            if os.path.exists(datei):
                os.remove(datei)
            os.rmdir(ordner)
        except OSError:
            pass
