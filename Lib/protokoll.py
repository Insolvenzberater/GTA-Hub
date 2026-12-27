"""Protokoll: data\\hub-log.txt – eine Zeile pro Ereignis (immer deutsch).

Wird die Datei größer als 1 MB, wird sie beim nächsten Hub-Start zu hub-log.old.txt.
"""
import os
import threading
import time

from . import pfade

_lock = threading.Lock()
_geprueft = False
DATEI = pfade.daten("hub-log.txt")


def protokoll(text: str) -> None:
    global _geprueft
    with _lock:
        try:
            if not _geprueft:
                _geprueft = True
                pfade.daten_anlegen()
                if os.path.exists(DATEI) and os.path.getsize(DATEI) > 1_000_000:
                    os.replace(DATEI, pfade.daten("hub-log.old.txt"))
            zeit = time.strftime("%d.%m. %H:%M:%S")
            with open(DATEI, "a", encoding="utf-8") as f:
                f.write(f"{zeit}  {text}\n")
        except OSError:
            pass
