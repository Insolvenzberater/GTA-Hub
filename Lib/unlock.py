"""Seite „Skripte“ (AFK, Cashflow, Arena-Grind, Bot, Anti-Save): bei neuen Nutzern ausgeblendet, bis sie sie in den
Einstellungen unter „Hub“ selbst freischalten (Wunsch 28.12.). Wer den Hub schon vorher hatte, behält sie."""
from . import ini, paths

_an = None


def _datei() -> str:
    return paths.daten("hub.ini")


def festlegen() -> None:
    """Einmal beim Start, bevor der Hub selbst etwas in die hub.ini schreibt. Das Setup legt die Datei schon mit der
    Sprache an – sie allein heißt also noch nicht, dass es den Hub hier schon gab."""
    h = _datei()
    if ini.lesen(h, "Skripte", "Frei", "") == "":
        alt = ini.lesen(h, "Hub", "Standards", "") or ini.lesen(h, "Fenster", "Seite", "")
        setzen(bool(alt))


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
