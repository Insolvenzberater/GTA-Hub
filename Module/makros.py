"""Makros – F-Tasten fürs Interaktionsmenü.

F1–F3: 1:1 aus GTAHotkeys.ahk – Tasten-Codes, Halte- und Wartezeiten unverändert.
F5/F6: Sparrow bestellen / einlagern (F4 bleibt frei für Alt+F4), Timings wie F3.
M4:    Maustaste 4 (seitlich) = "GTA Instant Stop" – vorher ein Logitech-G-Hub-Makro auf M3, jetzt hier
       (Tasten und Zeiten 1:1 aus G Hub). Nur, solange GTA vorne ist (Lib\\tasten.py). Wunsch 20.12.: von M3
       auf M4 umgezogen – M3 belegst du in GTA selbst (Handy).
       Am Controller dasselbe mit R3 zweimal schnell (pad_starten).

Die Zeiten stehen in Lib\\timings.py, in echten Millisekunden: Halten = Taste runter bis hoch,
Pause = hoch bis zur nächsten Taste. (Die alten AutoHotkey-Werte 1/1 dauerten in Wahrheit je ~31 ms
– so stehen sie jetzt auch da.)

- pausiert automatisch, solange Arena War läuft (das hat eigene F2-Taste)
- wird übersprungen, solange Cashflow gerade kassiert
"""
import ctypes
import threading

from Lib import eingabe, ini, pfade, signale, timings, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue

aktiv = ini.lesen(pfade.daten("hub.ini"), "Makros", "An", "0") == "1"   # 19.12.: gespeichert, neu = aus
abbruch = False
laeuft = False
_zuletzt_gemeldet = 0.0
_lock = threading.Lock()

LISTE = [("F1", "Snack-Menü"), ("F2", "Panzerungs-Menü"), ("F3", "Auto einlagern"),
         ("F5", "Sparrow bestellen"), ("F6", "Sparrow einlagern"), ("M4 · R3 2×", "GTA Instant Stop")]

# G Hub "GTA Instant Stop" (aufgezeichnete Verzögerungen): F5 runter, 350 ms, F5 hoch, 115 ms,
# Esc runter, 82 ms, Esc hoch – jetzt Folge "makro.m3" in Lib\timings.py.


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
    """M4 (und R3 zweimal) nur, solange GTA vorne ist (und Makros an sind) – sonst normaler Klick."""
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


# Die Folgen und Zeiten stehen in Lib\timings.py (Seite Debug, immer der 120-FPS-Satz):
#   F1 Snack-Menü:      3x Rücktaste, M, 7x hoch, Enter, 2x runter, Enter
#   F2 Panzerung:       3x Rücktaste, M, 7x hoch, Enter, runter, Enter, 3x hoch
#   F3 Auto einlagern:  3x Rücktaste, M, 9x hoch, Enter, 3x hoch, Enter, 3x Rücktaste
#   F5 Sparrow holen:   3x Rücktaste, M, 8x hoch, Enter, 2x hoch, Enter, runter, Enter
#   F6 Sparrow weg:     … wie F5 bis Kosatka, 3x runter, Enter, 2x hoch, Enter, 4x Rücktaste
#                       (getrennt von F5 – nach dem Einlagern hat GTA einen Cooldown)

def _makro(id_: str, reset_zuerst: bool) -> None:
    """GTA nach vorne (wie WinActivate), Eingaben sperren, Folge abspielen. reset_zuerst: F1 lässt erst
    alle Tasten los, dann sperrt es (so war es im alten Hub), die anderen umgekehrt."""
    h = _gta()
    if not h:
        return
    if reset_zuerst:
        reset_all_keys()
        winapi.eingaben_sperren(True)
    else:
        winapi.eingaben_sperren(True)
        reset_all_keys()
    try:
        eingabe.win_activate(h, timings.wert("makro.sys_aktivieren", timings.MAKRO_SATZ))
        for name, n, halten, pause in timings.folge("makro." + id_, timings.MAKRO_SATZ):
            for _ in range(n):
                if name:
                    tap_key(timings.TASTEN[name], halten, pause)
                elif not abbruch:
                    zeit.schlafen(pause)
    finally:
        winapi.eingaben_sperren(False)


def snack() -> None:                     # F1
    _makro("f1", True)


def makro2() -> None:                    # F2
    _makro("f2", False)


def einlagern() -> None:                 # F3
    _makro("f3", False)


def sparrow_bestellen() -> None:         # F5
    _makro("f5", False)


def sparrow_einlagern() -> None:         # F6
    _makro("f6", False)


# --- Controller: R3 zweimal schnell = Instant Stop (Wunsch 20.12.) ---
# Die Share-Taste gibt Windows nicht her (nur Game Bar), die Xbox-Taste gehört Game Bar und Steam. L3 + R3 ging
# nicht: L3 ist beim Fahren der Raketenboost (wirkt dem Stoppen entgegen). R3 = Blick nach hinten – der rechte
# Daumen liegt beim Fahren eh auf dem Stick, kein Umgreifen. Gelesen wird über XInput – nur mitlesen, GTA bekommt
# die Tasten wie immer.
R3 = 0x0080                      # XINPUT_GAMEPAD_RIGHT_THUMB
R3_DOPPEL = 350                  # ms: zweiter Klick muss so schnell nach dem ersten kommen (Druck zu Druck)
PAD_TAKT = 16                    # ms: so oft fragen, solange GTA vorne ist (≈ 60 Hz, kostet praktisch nichts)
PAD_RUHE = 500                   # ms: sonst so selten


class _PadZustand(ctypes.Structure):
    _fields_ = [("paket", ctypes.c_uint32), ("tasten", ctypes.c_uint16), ("lt", ctypes.c_uint8),
                ("rt", ctypes.c_uint8), ("lx", ctypes.c_int16), ("ly", ctypes.c_int16), ("rx", ctypes.c_int16),
                ("ry", ctypes.c_int16)]


def _pad_lesen():
    """-> Funktion(i) -> Tasten-Bits von Controller i oder None (nicht da)."""
    for dll in ("xinput1_4", "xinput1_3", "xinput9_1_0"):
        try:
            x = ctypes.WinDLL(dll)
            break
        except OSError:
            continue
    else:
        return None
    f = x.XInputGetState

    def lesen(i):
        z = _PadZustand()
        return z.tasten if f(i, ctypes.byref(z)) == 0 else None
    return lesen


def pad_starten() -> None:
    """Wächter-Thread: R3 zweimal schnell (innerhalb R3_DOPPEL ms) -> Instant Stop. Ein dritter Klick zählt
    nicht gleich wieder (nach dem Auslösen beginnt es von vorn). Nur wenn GTA vorne ist und die Makros an sind –
    wie Maustaste 4."""
    lesen = _pad_lesen()
    if not lesen:
        protokoll("Controller: XInput nicht gefunden – R3 zweimal aus")
        return

    def lauf():
        unten = [False] * 4                          # R3 gerade gedrückt
        erster = [0.0] * 4                           # Zeit des ersten Klicks (0 = keiner offen)
        while True:
            try:
                if not m3_gehoert_uns():
                    unten, erster = [False] * 4, [0.0] * 4
                    zeit.schlafen(PAD_RUHE)
                    continue
                from Module import cashflow
                eigener = cashflow.pad is not None       # virtueller Cashflow-Controller verbunden: nie auslösen
                jetzt = zeit.jetzt()
                for i in range(4):
                    t = lesen(i)
                    r3 = t is not None and bool(t & R3)
                    if r3 and not unten[i]:              # neuer Druck
                        if erster[i] and jetzt - erster[i] <= R3_DOPPEL:
                            erster[i] = 0.0
                            if not eigener and m3_bereit():
                                protokoll(f"Makro: R3 zweimal am Controller {i + 1}")
                                threading.Thread(target=makro, args=(6,), daemon=True, name="Instant-Stop").start()
                        else:
                            erster[i] = jetzt
                    elif erster[i] and jetzt - erster[i] > R3_DOPPEL:
                        erster[i] = 0.0                  # zu langsam – war nur ein einzelner Blick zurück
                    unten[i] = r3
                zeit.schlafen(PAD_TAKT)
            except Exception as e:                   # nie den Hub mitreißen
                protokoll(f"Controller: Fehler {e!r}")
                zeit.schlafen(2000)
    threading.Thread(target=lauf, daemon=True, name="Controller-R3").start()


# --- M4 / R3 zweimal: GTA Instant Stop (vorher Logitech G Hub auf M3) ---
def instant_stop() -> None:
    """Genau wie das G-Hub-Makro: kein Fenster-Aktivieren, keine Sperre, nichts losgelassen. Echte
    Millisekunden (zeit.schlafen), keine AutoHotkey-Zeiten. Standard: F5 350 ms halten, 115 ms, Esc 82 ms."""
    for name, n, halten, pause in timings.folge("makro.m3", timings.MAKRO_SATZ):   # ohne Abbruch dazwischen – sonst bliebe F5 hängen
        for _ in range(n):
            if not name:
                zeit.schlafen(pause)
                continue
            k = timings.TASTEN[name]
            eingabe.send(k, False)
            zeit.schlafen(halten)
            eingabe.send(k, True)
            zeit.schlafen(pause)


def tap_key(taste: str, halte_zeit: float = 70, warte_zeit: float = 200) -> None:
    """Taste halten_zeit ms drücken, dann warte_zeit ms warten (echte ms)."""
    if abbruch:
        return
    eingabe.send(taste, False)
    zeit.schlafen(halte_zeit)
    eingabe.send(taste, True)
    zeit.schlafen(warte_zeit)


def reset_all_keys() -> None:
    eingabe.reset_all_keys()
