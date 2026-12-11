"""Brücke von den Hintergrund-Threads zur Oberfläche.

Die Module laufen in eigenen Threads und dürfen das Fenster nicht direkt anfassen.
Die Oberfläche trägt hier ihre (thread-sicheren) Funktionen ein.
"""


class _Bote:
    info = None             # (text, ms) -> Hinweis an der Maus (wie AutoHotkeys ToolTip)
    meldung = None          # (titel, text) -> Windows-Benachrichtigung am Tray-Symbol
    aktualisieren = None    # () -> Hub-Anzeige sofort neu


bote = _Bote()


def info(text: str, ms: int = 2000) -> None:
    if bote.info:
        bote.info(text, ms)


def meldung(titel: str, text: str) -> None:
    if bote.meldung:
        bote.meldung(titel, text)


def aktualisieren() -> None:
    if bote.aktualisieren:
        bote.aktualisieren()
