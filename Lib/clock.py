"""Zeit-Helfer. Alle Zeiten sind echte Millisekunden.

Bis 12.12. hat der Hub AutoHotkeys ungenaues Sleep nachgebildet (15,6-ms-Schritte). Das ist raus:
Was im Hub steht, dauert auch so lange. Python schläft unter Windows auf etwa 1 ms genau.
"""
import random
import time

def jetzt() -> float:
    """Millisekunden (wie A_TickCount, aber genauer)."""
    return time.monotonic() * 1000.0


def schlafen(ms: float) -> None:
    """ms Millisekunden schlafen."""
    if ms > 0:
        time.sleep(ms / 1000.0)


def zufall(ziel: float) -> int:
    """RSleep aus dem Arena-War-Skript: ±10 % (mindestens ±10 ms), nie unter 10 ms."""
    varianz = ziel * 0.1 if ziel * 0.1 > 10 else 10
    return max(10, int(random.uniform(ziel - varianz, ziel + varianz)))


def dauer(ms: float) -> str:
    """1:05 bzw. 1:02:03"""
    s = int(ms // 1000)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"
