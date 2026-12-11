"""Tasten senden wie AutoHotkey.

send()        = AutoHotkeys Send/SendInput: Taste sofort, ohne Pause.
send_event()  = AutoHotkeys SendEvent: nach jeder Taste die Standard-Tastenpause (SetKeyDelay 10,
                in Wahrheit ~15,6 ms – siehe zeit.ahk). Die Makros wurden mit SendEvent abgestimmt.
"""
from . import winapi, zeit

KEY_DELAY = 10

_MAUS_VK = {1: "lbutton", 2: "rbutton", 4: "mbutton"}


def send(name: str, hoch: bool) -> None:
    winapi.taste(name, hoch)


def send_event(name: str, hoch: bool, delay: float = KEY_DELAY) -> None:
    winapi.taste(name, hoch)
    zeit.ahk_sleep(delay)


def reset_all_keys(mit_win: bool = False) -> None:
    """Alle gedrückten Tasten loslassen (ResetAllKeys aus dem alten Hub/Arena-War-Skript).
    Maustasten nur, wenn sie wirklich gedrückt sind (Schleife unten): Das alte feste
    "LButton up / RButton up" hat bei jedem GTA-nach-vorne unter dem Mauszeiger ein
    Kontextmenü geöffnet (Windows öffnet es beim Loslassen) – 10.12. auf dem Desktop gesehen."""
    for vk in range(1, 256):
        if vk in (5, 6) or not winapi.taste_gedrueckt(vk):
            continue
        send_event(_MAUS_VK.get(vk, f"vk{vk:x}"), True)
    for n in ("shift", "ctrl", "alt") + (("lwin", "rwin") if mit_win else ()):
        send_event(n, True)
    if not mit_win:
        zeit.ahk_sleep(2 * KEY_DELAY)    # Dauer wie vorher mit den zwei Maus-Tasten (Timing 1:1)


# AutoHotkey wartet nach jedem Fenster-Befehl (WinActivate, WinMinimize, WinWait…) SetWinDelay
# = 100 ms (echt ~109 ms). Der alte Hub hat das nie geändert – also hier genauso.
WIN_DELAY = 100


def win_activate(hwnd) -> bool:
    ok = winapi.aktivieren(hwnd)
    zeit.ahk_sleep(WIN_DELAY)
    return ok


def win_minimize(hwnd) -> None:
    winapi.minimieren(hwnd)
    zeit.ahk_sleep(WIN_DELAY)


def win_wait_active(hwnd, sekunden: float) -> bool:
    ok = winapi.warte_aktiv(hwnd, sekunden)
    if ok:
        zeit.ahk_sleep(WIN_DELAY)
    return ok


def hohe_prioritaet() -> None:
    """Aktuellen Thread bevorzugen (wie Thread "NoTimers"/Critical im alten Hub):
    Haltezeiten sollen nicht durch andere Arbeit des Hubs länger werden."""
    k = winapi.kernel32
    k.SetThreadPriority(k.GetCurrentThread(), 2)              # THREAD_PRIORITY_HIGHEST


def send_event_zeichen(ch: str, delay: float = KEY_DELAY, druck: float = -1) -> None:
    """Ein Zeichen wie AutoHotkeys SendEvent: (Umschalt runter) Taste runter, (druck), Taste hoch,
    jeweils mit Tastenpause. Zeichen ohne eigene Taste gehen als Unicode raus."""
    r = winapi.user32.VkKeyScanW(ch)
    if r == -1 or (r & 0xFF) == 0xFF or (r & 0x600):        # keine Taste / nur mit AltGr
        winapi.text_tippen(ch)
        zeit.ahk_sleep(delay)
        return
    vk = f"vk{r & 0xFF:x}"
    shift = bool(r & 0x100)
    if shift:
        send_event("shift", False, delay)
    winapi.taste(vk, False)
    if druck >= 0:
        zeit.ahk_sleep(druck)
    send_event(vk, True, delay)
    if shift:
        send_event("shift", True, delay)
