"""Makros – F-Tasten fürs Interaktionsmenü.

F1–F3: 1:1 aus GTAHotkeys.ahk – Tasten-Codes, Halte- und Wartezeiten unverändert.
F5/F6: Sparrow bestellen / einlagern (F4 bleibt frei für Alt+F4), Timings wie F3.
M3:    mittlere Maustaste = "GTA Instant Stop" – vorher ein Logitech-G-Hub-Makro, jetzt hier
       (Tasten und Zeiten 1:1 aus G Hub). Nur, solange GTA vorne ist (Lib\\tasten.py).

Die Zeiten sind AutoHotkey-Zeiten und werden genauso lang wie im alten Hub:
  TapKey = SendEvent Down (+ Tastenpause 10) -> Sleep halten -> SendEvent Up (+ 10) -> Sleep warten
  Sleep 1 und die Tastenpause 10 dauern bei AutoHotkey echt ~15,6 ms (siehe Lib\\zeit.py).
  WinActivate wartet danach 100 ms (SetWinDelay).

- pausiert automatisch, solange Arena War läuft (das hat eigene F2-Taste)
- wird übersprungen, solange Cashflow gerade kassiert
"""
import threading

from Lib import eingabe, signale, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue

aktiv = True
abbruch = False
laeuft = False
_zuletzt_gemeldet = 0.0
_lock = threading.Lock()

LISTE = [("F1", "Snack-Menü"), ("F2", "Panzerungs-Menü"), ("F3", "Auto einlagern"),
         ("F5", "Sparrow bestellen"), ("F6", "Sparrow einlagern"), ("M3", "GTA Instant Stop")]

BACK, M, UP, DOWN, ENTER = "vk08sc00E", "vk4Dsc032", "vk26sc148", "vk28sc150", "vk0Dsc01C"
F5, ESC = "vk74sc03F", "vk1Bsc001"
# G Hub "GTA Instant Stop" (aufgezeichnete Verzögerungen): F5 runter, 350 ms, F5 hoch, 115 ms,
# Esc runter, 82 ms, Esc hoch. Echte Millisekunden – keine AutoHotkey-Zeiten.
INSTANT_STOP = [(F5, False, 350), (F5, True, 115), (ESC, False, 82), (ESC, True, 0)]


def bereit() -> bool:
    """Hotkeys nur aktiv, wenn eingeschaltet, GTA läuft, Arena War nicht läuft und GTA nicht
    gerade hochfährt. Ohne GTA bleiben die F-Tasten für andere Programme frei."""
    global _zuletzt_gemeldet
    from Module import arenagrind, cashflow
    gta = winapi.gta_fenster()
    b = aktiv and bool(gta) and not arenagrind.laeuft() and not cashflow.hochfahren
    if not b and zeit.jetzt() - _zuletzt_gemeldet > 1500:
        _zuletzt_gemeldet = zeit.jetzt()
        protokoll(f"Makro: F-Taste nicht abgefangen (an={int(aktiv)} GTA={1 if gta else 0} "
                  f"ArenaWar={int(arenagrind.laeuft())} GTA-Start={int(cashflow.hochfahren)})")
    return b


def m3_gehoert_uns() -> bool:
    """M3 nur, solange GTA vorne ist (und Makros an sind) – sonst normaler Mittelklick."""
    return aktiv and winapi.gta_aktiv()


def m3_bereit() -> bool:
    """Feuern nur, wenn kein anderes Skript gerade Tasten an GTA schickt (sonst geschluckt)."""
    from Module import arenagrind, cashflow, gtastart
    return not (laeuft or arenagrind.laeuft() or cashflow.hochfahren or cashflow.sequenz_aktiv
                or cashflow.afk_aktiv or gtastart.laeuft)


def makro(nr: int) -> None:
    """nr 1..6 (läuft im eigenen Thread des Tastenkürzels)"""
    global laeuft, abbruch
    from Module import cashflow
    protokoll(f"Makro: {LISTE[nr - 1][0]} gedrückt ({LISTE[nr - 1][1]})  "
              f"[GTA {'aktiv' if winapi.gta_aktiv() else 'NICHT aktiv'}]")
    if cashflow.sequenz_aktiv:
        signale.info(ue("Cashflow kassiert gerade – Makro übersprungen"))
        protokoll("Makro: übersprungen – Cashflow kassiert gerade")
        return
    with _lock:
        if laeuft:
            return
        laeuft = True
    abbruch = False
    eingabe.hohe_prioritaet()            # nichts darf die Haltezeiten verlängern
    try:
        {1: snack, 2: makro2, 3: einlagern, 4: sparrow_bestellen, 5: sparrow_einlagern, 6: instant_stop}[nr]()
    finally:
        winapi.eingaben_sperren(False)
        laeuft = False


def stopp() -> None:
    global abbruch
    abbruch = True
    winapi.eingaben_sperren(False)


def _gta() -> int:
    return winapi.gta_fenster()


# --- F1: Snack-Menü ---
def snack() -> None:
    h = _gta()
    if not h:
        return
    reset_all_keys()
    winapi.eingaben_sperren(True)
    eingabe.win_activate(h)
    tap_key(BACK, 1, 1)
    tap_key(BACK, 1, 1)
    tap_key(BACK, 1, 50)
    tap_key(M, 100, 1)
    for _ in range(7):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    tap_key(DOWN, 1, 1)
    tap_key(DOWN, 1, 1)
    tap_key(ENTER, 1, 1)
    winapi.eingaben_sperren(False)


# --- F2: Panzerungs-Menü ---
def makro2() -> None:
    h = _gta()
    if not h:
        return
    winapi.eingaben_sperren(True)
    reset_all_keys()
    eingabe.win_activate(h)
    tap_key(BACK, 1, 1)
    tap_key(BACK, 1, 1)
    tap_key(BACK, 1, 50)
    tap_key(M, 30, 1)
    for _ in range(7):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    tap_key(DOWN, 1, 1)
    tap_key(ENTER, 1, 1)
    tap_key(UP, 1, 1)
    tap_key(UP, 1, 1)
    tap_key(UP, 1, 1)
    winapi.eingaben_sperren(False)


# --- F3: Auto einlagern ---
def einlagern() -> None:
    h = _gta()
    if not h:
        return
    winapi.eingaben_sperren(True)
    reset_all_keys()
    eingabe.win_activate(h)
    for _ in range(3):                   # 3x Rücktaste zum Schließen offener Menüs
        tap_key(BACK, 1, 1)
    tap_key(M, 30, 1)                    # Menü öffnen & navigieren
    for _ in range(9):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    tap_key(UP, 1, 1)
    tap_key(UP, 1, 1)
    tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    for _ in range(3):
        tap_key(BACK, 1, 1)
    winapi.eingaben_sperren(False)


# --- F5 / F6: Sparrow bestellen bzw. einlagern (getrennt – nach dem Einlagern hat GTA einen
# Cooldown, direkt neu bestellen geht nicht). Haltezeiten wie F3: M 30 ms, alles andere 1 ms.

def sparrow_bestellen() -> None:
    """F5: M, 8x hoch, Enter, 2x hoch, Enter, 1x runter, Enter"""
    if not sparrow_start():
        return
    menue_bis_kosatka()
    tap_key(DOWN, 1, 1)
    tap_key(ENTER, 1, 1)
    winapi.eingaben_sperren(False)


def sparrow_einlagern() -> None:
    """F6: M, 8x hoch, Enter, 2x hoch, Enter, 3x runter, Enter, 2x hoch, Enter, 4x Rücktaste"""
    if not sparrow_start():
        return
    menue_bis_kosatka()
    for _ in range(3):
        tap_key(DOWN, 1, 1)
    tap_key(ENTER, 1, 1)
    for _ in range(2):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    for _ in range(4):                   # Menüs zu – 11.12. Rücktaste statt Rechtsklick (dein Wunsch)
        tap_key(BACK, 1, 1)
    winapi.eingaben_sperren(False)


# --- M3: GTA Instant Stop (vorher Logitech G Hub) ---
def instant_stop() -> None:
    """Genau wie das G-Hub-Makro: kein Fenster-Aktivieren, keine Sperre, nichts losgelassen."""
    for taste, hoch, danach in INSTANT_STOP:   # ohne Abbruch dazwischen – sonst bliebe F5 hängen
        eingabe.send(taste, hoch)
        zeit.schlafen(danach)


def sparrow_start() -> bool:
    h = _gta()
    if not h:
        return False
    winapi.eingaben_sperren(True)
    reset_all_keys()
    eingabe.win_activate(h)
    for _ in range(3):
        tap_key(BACK, 1, 1)              # offene Menüs zu
    return True


def menue_bis_kosatka() -> None:
    """Gemeinsamer Anfang beider Sparrow-Folgen: M, 8x hoch, Enter, 2x hoch, Enter"""
    tap_key(M, 30, 1)
    for _ in range(8):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)
    for _ in range(2):
        tap_key(UP, 1, 1)
    tap_key(ENTER, 1, 1)


def tap_key(taste: str, halte_zeit: float = 70, warte_zeit: float = 200) -> None:
    """Identisch zu GTAHotkeys.ahk – nur mit Abbruch-Prüfung davor."""
    if abbruch:
        return
    eingabe.send_event(taste, False)
    zeit.ahk_sleep(halte_zeit)
    eingabe.send_event(taste, True)
    zeit.ahk_sleep(warte_zeit)


def reset_all_keys() -> None:
    eingabe.reset_all_keys()
