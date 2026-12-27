"""Dateien sicher tauschen: Windows verweigert das („Zugriff verweigert“), solange jemand die alte Datei gerade offen
hat – eine andere Stelle im Hub, die Cloud-Sicherung, der Virenscanner. Das dauert nur Millisekunden, also nochmal
versuchen statt aufgeben (23.12.: der Garagen-Scan brach deshalb bei Garage 16 ab)."""
import contextlib
import os
import time


def tauschen(neu: str, ziel: str, sekunden: float = 2.0, sperre=None) -> None:
    """neu -> ziel. sperre: Lock, das nur für den Tausch selbst gehalten wird, nie während des Wartens."""
    ende = time.monotonic() + sekunden
    while True:
        try:
            with sperre or contextlib.nullcontext():
                os.replace(neu, ziel)
            return
        except PermissionError:
            if time.monotonic() >= ende:
                raise
        time.sleep(0.02)
