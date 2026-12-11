"""Zeit-Helfer.

AutoHotkey schläft nie genau: Windows weckt es nur alle 15,625 ms. Gemessen am 09.12. auf
deinem PC (AutoHotkey v2): Sleep 1/10/20 -> ~15,6 ms, Sleep 30 -> ~31 ms, Sleep 50 -> ~47 ms,
Sleep 70 -> ~78 ms, Sleep 100 -> ~109 ms, Sleep 300 -> ~297 ms.
Python schläft dagegen auf die Millisekunde genau. Damit Makros und Tastendrücke genauso
lange dauern wie im alten Hub, rechnet ahk() eine AHK-Zeit in die echte Dauer um.
Wartezeiten mit festem Ende (Warte/Schlaf im alten Hub) brauchen das nicht.
"""
import math
import random
import time

TICK = 15.625        # ms, Windows-Standardtakt


def jetzt() -> float:
    """Millisekunden (wie A_TickCount, aber genauer)."""
    return time.monotonic() * 1000.0


def ahk(ms: float) -> float:
    """Echte Dauer von AutoHotkeys Sleep(ms) in Millisekunden (siehe oben)."""
    if ms <= 0:
        return 0.0
    return max(1, math.ceil((ms - 5) / TICK)) * TICK


def schlafen(ms: float) -> None:
    """Genau ms Millisekunden schlafen (ohne Umrechnung)."""
    if ms > 0:
        time.sleep(ms / 1000.0)


def ahk_sleep(ms: float) -> None:
    """Wie AutoHotkeys Sleep(ms) – gleiche echte Dauer."""
    schlafen(ahk(ms))


def zufall(ziel: float) -> int:
    """RSleep aus dem Arena-War-Skript: ±10 % (mindestens ±10 ms), nie unter 10 ms."""
    varianz = ziel * 0.1 if ziel * 0.1 > 10 else 10
    return max(10, int(random.uniform(ziel - varianz, ziel + varianz)))


def dauer(ms: float) -> str:
    """1:05 bzw. 1:02:03"""
    s = int(ms // 1000)
    h, m, s = s // 3600, (s % 3600) // 60, s % 60
    return f"{h}:{m:02}:{s:02}" if h else f"{m}:{s:02}"
