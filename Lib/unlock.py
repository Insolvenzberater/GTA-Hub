"""Seite „Skripte“ (AFK, Cashflow, Arena-Grind, Bot, Anti-Save, Job-Warp): bei neuen Nutzern ausgeblendet, bis sie sie in den
Einstellungen unter „Hub“ selbst freischalten (Wunsch 28.12.). Wer den Hub schon vorher hatte, behält sie."""
from . import ini, paths

_an = None


def _datei() -> str:
    return paths.daten("hub.ini")


def festlegen(neu: bool) -> None:
    """Beim Start: Steht noch nichts fest, sind die Skripte bei einem neuen Hub zu und bei einem bestehenden offen."""
    if ini.lesen(_datei(), "Skripte", "Frei", "") == "":
        setzen(not neu)


def an() -> bool:
    global _an
    if _an is None:
        _an = ini.lesen(_datei(), "Skripte", "Frei", "0") == "1"
    return _an


def setzen(frei: bool) -> None:
    global _an
    paths.daten_anlegen()
    ini.schreiben(_datei(), "Skripte", "Frei", "1" if frei else "0")
    _an = bool(frei)
