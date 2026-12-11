"""Einmal-Timer wie AutoHotkeys SetTimer(fn, -ms).

starten("name", ms, fn) ersetzt einen laufenden Timer gleichen Namens, stoppen("name") hebt ihn
auf. fn läuft – wie bei AutoHotkey ein eigener Timer-Thread – in einem eigenen Thread.
"""
import threading

from .protokoll import protokoll

_timer: dict = {}
_lock = threading.Lock()


def starten(name: str, ms: float, fn) -> None:
    with _lock:
        alt = _timer.pop(name, None)
        if alt:
            alt.cancel()
        t = threading.Timer(max(0.0, ms) / 1000.0, _ausfuehren, args=(name, fn))
        t.daemon = True
        t.name = "Timer " + name
        _timer[name] = t
        t.start()


def stoppen(name: str) -> None:
    with _lock:
        t = _timer.pop(name, None)
    if t:
        t.cancel()


def _ausfuehren(name: str, fn) -> None:
    with _lock:
        if _timer.get(name) is threading.current_thread():
            del _timer[name]
    try:
        fn()
    except Exception as e:
        protokoll(f"Fehler in {name}: {e!r}")
