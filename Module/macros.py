"""Makros – F-Tasten fürs Interaktionsmenü.

F1–F3: 1:1 aus GTAHotkeys.ahk – Tasten-Codes, Halte- und Wartezeiten unverändert.
F4:    alle Autotüren öffnen. Nur F4 allein: Alt+F4 geht normal an Windows.
F5/F6: Sparrow bestellen / einlagern, Timings wie F3.
M3:    mittlere Maustaste = "GTA Instant Stop" – vorher ein Logitech-G-Hub-Makro auf M3, jetzt hier
       (Tasten und Zeiten 1:1 aus G Hub). Nur, solange GTA vorne ist (Lib\\hotkeys.py). Wunsch 21.12.: wieder
       auf M3 (war zwischendurch auf Maustaste 4).
       Am Controller dasselbe mit der Home-Taste (Xbox-Taste, pad_starten).

Die Zeiten stehen in Lib\\timings.py, in echten Millisekunden: Halten = Taste runter bis hoch,
Pause = hoch bis zur nächsten Taste. (Die alten AutoHotkey-Werte 1/1 dauerten in Wahrheit je ~31 ms
– so stehen sie jetzt auch da.)

- pausiert automatisch, solange Arena War läuft (es drückt selbst Tasten)
- wird übersprungen, solange Cashflow gerade kassiert
"""
import ctypes
import threading

from Lib import gtastate, phonecall, sendkeys, signals, timings, winapi, clock
from Lib.log import protokoll
from Lib.language import ue

from . import menuwalk

abbruch = False
laeuft = False
_zuletzt_gemeldet = 0.0
_lock = threading.Lock()
# Wunsch 20.12.: Instant Stop öffnet in GTA die Charakterauswahl – das Timing ist sehr knapp. Drückt man nochmal,
# solange GTA noch in seiner Sperrzeit vom letzten Mal steckt, bricht der ganze Vorgang. Darum: nach dem letzten
# gesendeten Befehl 2 s lang kein neues Instant Stop (Spammen der Taste schadet nicht).
STOPP_PAUSE = 2000               # ms
_stopp_frei_ab = 0.0
_stopp_laeuft = False

# Welches Makro auf welcher Taste liegt: Lib/hubkeys.py

# G Hub "GTA Instant Stop" (aufgezeichnete Verzögerungen): F5 runter, 350 ms, F5 hoch, 115 ms,
# Esc runter, 82 ms, Esc hoch – jetzt Folge "makro.m3" in Lib\timings.py.


def bereit(melden: bool = True) -> bool:
    """Hotkeys nur aktiv, wenn GTA läuft, Arena War nicht läuft und GTA nicht
    gerade hochfährt. Ohne GTA bleiben die F-Tasten für andere Programme frei.
    melden=False: still (1.1.35: der Hub rechnet das laufend für den Eingabe-Helfer aus)."""
    global _zuletzt_gemeldet
    from Module import arenagrind, cashflow
    gta = winapi.gta_fenster()
    b = bool(gta) and not arenagrind.laeuft() and not cashflow.hochfahren
    if not b and melden and clock.jetzt() - _zuletzt_gemeldet > 1500:
        _zuletzt_gemeldet = clock.jetzt()
        protokoll(f"Makro: F-Taste nicht abgefangen (GTA={1 if gta else 0} "
                  f"ArenaWar={int(arenagrind.laeuft())} GTA-Start={int(cashflow.hochfahren)})")
    return b


def bereit_still() -> bool:
    return bereit(False)


def m3_gehoert_uns() -> bool:
    """M3 (und die Home-Taste) nur, solange GTA vorne ist (und Makros an sind) – sonst normaler Klick."""
    return winapi.gta_aktiv()


def m3_bereit() -> bool:
    """Feuern nur, wenn kein anderes Skript gerade Tasten an GTA schickt (sonst geschluckt)."""
    from Module import arenagrind, cashflow, gtastart
    return not (laeuft or arenagrind.laeuft() or cashflow.hochfahren or cashflow.sequenz_aktiv
                or cashflow.afk_aktiv or gtastart.laeuft)


def makro(id_: str) -> None:
    """id_ aus hubkeys.MAKROS (läuft im eigenen Thread des Tastenkürzels)"""
    from Lib import hubkeys
    from Module import cashflow
    protokoll(f"Makro: {hubkeys.text(id_) or 'Home'} gedrückt ({hubkeys.TASTEN[id_][1]})  "
              f"[GTA {'aktiv' if winapi.gta_aktiv() else 'NICHT aktiv'}]")
    if cashflow.sequenz_aktiv:
        signals.info(ue("Cashflow kassiert gerade – Makro übersprungen"))
        protokoll("Makro: übersprungen – Cashflow kassiert gerade")
        return
    if id_ == "m3":
        _stopp_ausfuehren()
        return
    _einzeln(id_)


# Kacheln im Fenster links, Reiter Fahrzeuge (Wunsch 02.01.), ohne Taste. Folgen: Lib/timings.py
SONDERFAHRZEUGE = {"mk2": "Oppressor Mk II", "terrorbyte": "Terrorbyte", "moc": "Kommandozentrale", "avenger": "Avenger", "kosatka": "Kosatka",
                   "labor": "LSD-Labor"}


def sonderfahrzeug(id_: str) -> None:
    """Übers Interaktionsmenü bestellen"""
    protokoll(f"Makro: {SONDERFAHRZEUGE[id_]} bestellen (Kachel)")
    threading.Thread(target=_einzeln, args=(id_,), name="Sonderfahrzeug", daemon=True).start()


def _einzeln(id_: str) -> None:
    """Folge „makro.<id_>“ abspielen, nie zwei gleichzeitig"""
    global laeuft, abbruch
    with _lock:
        if (id_ == "tueren" or id_ in SONDERFAHRZEUGE) and (_stopp_laeuft or clock.jetzt() < _stopp_frei_ab):   # Wunsch 01.01.: nie in Instant Stop hinein
            protokoll("Makro: übersprungen – Instant Stop läuft gerade")
            return
        if laeuft:                       # läuft schon eins: nie doppelt
            protokoll("Makro: übersprungen – läuft gerade noch")
            return
        laeuft = True
    abbruch = False
    sendkeys.hohe_prioritaet()            # nichts darf die Haltezeiten verlängern
    try:
        _makro(id_)
    finally:
        laeuft = False


def _stopp_ausfuehren() -> None:
    """Wunsch 20.12.: Instant Stop sperrt NUR sich selbst (nie doppelt, 2 s Pause nach dem letzten Befehl) – keine
    anderen Tasten, keine anderen Makros, keine Eingabesperre. Darum eigene Sperre statt „laeuft“."""
    global _stopp_laeuft, _stopp_frei_ab
    with _lock:
        if _stopp_laeuft:
            protokoll("Makro: Instant Stop übersprungen – läuft gerade noch")
            return
        if clock.jetzt() < _stopp_frei_ab:
            protokoll(f"Makro: Instant Stop gesperrt – noch {(_stopp_frei_ab - clock.jetzt()) / 1000:.1f} s Pause")
            return
        _stopp_laeuft = True
    sendkeys.hohe_prioritaet()            # nichts darf die Haltezeiten verlängern
    try:
        instant_stop()
    finally:
        _stopp_frei_ab = clock.jetzt() + STOPP_PAUSE   # Pause zählt ab dem letzten gesendeten Befehl
        _stopp_laeuft = False


def eigenes(id_: str) -> None:
    """Selbst gebautes Makro (Seite Hotkeys). Es kann lang sein: solange sperrt der Hub Maus und Tastatur wie bei den
    Skripten (Esc 1 s = Abbruch), und verlässt man GTA, hört es sofort auf."""
    global laeuft, abbruch
    from Lib import hotkeys
    from Module import cashflow
    schritte = timings.folge(id_, timings.MAKRO_SATZ)
    protokoll(f"Makro: eigenes {id_} gedrückt ({len(schritte)} Schritte)")
    if cashflow.sequenz_aktiv:
        signals.info(ue("Cashflow kassiert gerade – Makro übersprungen"))
        return
    with _lock:
        if laeuft or not schritte:
            return
        laeuft = True
    abbruch = False
    sendkeys.hohe_prioritaet()
    hotkeys.kuerzel.sperren("makro", stopp, leise=True)
    try:
        winapi.eingaben_sperren(True)
        reset_all_keys()
        _eigenes_senden(schritte)
    finally:
        winapi.eingaben_sperren(False)
        hotkeys.kuerzel.entsperren("makro", leise=True)
        laeuft = False


def _warten(ms: float) -> bool:
    """False = abgebrochen oder GTA nicht mehr vorne"""
    ende = clock.jetzt() + ms
    while True:
        if abbruch or not winapi.gta_aktiv():
            return False
        rest = ende - clock.jetzt()
        if rest <= 0:
            return True
        clock.schlafen(min(50, rest))


def _eigenes_senden(schritte: list) -> None:
    for name, n, halten, pause in schritte:
        for _ in range(n):
            if name:
                if not _warten(0):
                    return
                k = timings.TASTEN[name]
                sendkeys.send(k, False)
                _warten(halten)
                sendkeys.send(k, True)                      # loslassen immer, auch beim Abbruch
            if not _warten(pause):
                protokoll("Makro: eigenes abgebrochen" if abbruch else "Makro: eigenes beendet – GTA ist nicht mehr vorne")
                return


def eigene_anmelden() -> None:
    """Tasten der eigenen Makros an den Hook geben – beim Start und nach jeder Änderung."""
    from Lib import custommacros, hotkeys
    hotkeys.kuerzel.eigene_setzen([(m["vk"], m["mods"], lambda i=m["id"]: eigenes(i)) for m in custommacros.alle() if m["vk"]], bereit_still)


def stopp() -> None:
    global abbruch
    abbruch = True
    winapi.eingaben_sperren(False)


def _gta() -> int:
    return winapi.gta_fenster()


# Die Folgen und Zeiten stehen in Lib\timings.py (Seite Hotkeys, immer der 120-FPS-Satz):
#   F1 Snack-Menü:      3x Rücktaste, M, 7x hoch, Enter, 2x runter, Enter
#   F2 Panzerung:       3x Rücktaste, M, 7x hoch, Enter, runter, Enter, 3x hoch
#   F3 Auto einlagern:  3x Rücktaste, M, 9x hoch, Enter, 3x hoch, Enter, 3x Rücktaste
#   F5 Sparrow holen:   3x Rücktaste, M, 8x hoch, Enter, 2x hoch, Enter, runter, Enter
#   F6 Sparrow weg:     … wie F5 bis Kosatka, 3x runter, Enter, 2x hoch, Enter, 4x Rücktaste
#                       (getrennt von F5 – nach dem Einlagern hat GTA einen Cooldown)
#   F4 Alle Türen:      5x Rücktaste, M, 9x hoch, Enter, hoch, Enter, 2x runter, Enter, 5x Rücktaste (Wunsch 01.01.)

def _menue_zu(gang) -> None:
    try:
        gang.zu()
    except menuwalk.Halt:
        pass


def _makro(id_: str) -> None:
    """GTA nach vorne (wie WinActivate), Folge abspielen. Wunsch 01.01.: ohne Eingabesperre und ohne gehaltene Tasten
    loszulassen – man fährt, läuft und zielt dabei weiter. Verlässt man GTA, hört es auf, damit nichts woanders landet."""
    h = _gta()
    if not h:
        return
    if not winapi.ist_aktiv(h):
        sendkeys.win_activate(h, timings.wert("makro.sys_aktivieren", timings.MAKRO_SATZ))
    if gtastate.handy_schnell(h):
        phonecall.wegdruecken(h, lambda: tap_key(timings.TASTEN["BackSpace"], 30, 0), lambda: not abbruch)
    folge, um = "makro." + id_, clock.jetzt()
    gang = menuwalk.Gang(h, lambda: not abbruch)
    try:
        gang.spielen(timings.folge(folge, timings.MAKRO_SATZ), () if timings.geaendert(folge, timings.MAKRO_SATZ) else menuwalk.WEGE.get(id_, ()))
        protokoll(f"Makro: {id_} fertig nach {clock.jetzt() - um:.0f} ms" + ("" if gang.sieht else ", ohne Nachsehen"))
    except menuwalk.Gesperrt as e:
        protokoll(f"Makro: {id_} beendet – GTA sperrt es gerade: {e}")
        signals.info(str(e) or ue("Das geht in GTA gerade nicht"), 4000)
        _menue_zu(gang)
    except menuwalk.NichtDa as e:
        protokoll(f"Makro: {id_} beendet – „{e}“ steht nicht im Menü")
        signals.info(ue("„{1}“ steht gerade nicht im Menü", str(e)), 4000)
        _menue_zu(gang)
    except menuwalk.Halt:
        protokoll(f"Makro: {id_} beendet – " + ("abgebrochen" if abbruch else "GTA ist nicht mehr vorne"))


# --- Controller: Home-Taste (Xbox-Taste) = Instant Stop (Wunsch 20.12.) ---
# Alle inneren Tasten machen in GTA etwas (L3 Boost, R3/LT Kamera/Bremse, LB Zielen). Die Home-Taste macht in GTA
# nichts. Normales XInput meldet sie nicht – nur das undokumentierte XInputGetStateEx (Ordinal 100, Bit 0x0400).
# Nur mitlesen: Steam/Game Bar sehen die Taste weiter (ggf. dort abschalten).
HOME = 0x0400                    # Guide-/Xbox-Taste (nur in XInputGetStateEx)
PAD_TAKT = 16                    # ms: so oft fragen, solange GTA vorne ist (≈ 60 Hz, kostet praktisch nichts)
PAD_RUHE = 500                   # ms: sonst so selten


class _PadZustand(ctypes.Structure):
    _fields_ = [("paket", ctypes.c_uint32), ("tasten", ctypes.c_uint16), ("lt", ctypes.c_uint8),
                ("rt", ctypes.c_uint8), ("lx", ctypes.c_int16), ("ly", ctypes.c_int16), ("rx", ctypes.c_int16),
                ("ry", ctypes.c_int16), ("frei", ctypes.c_uint32)]       # Ex-Variante ist 4 Byte länger


def _pad_lesen():
    """-> Funktion(i) -> Tasten-Bits (mit Home-Taste) von Controller i oder None (nicht da)."""
    for dll in ("xinput1_4", "xinput1_3"):
        try:
            x = ctypes.WinDLL(dll)
            f = x[100]                                   # XInputGetStateEx
            break
        except (OSError, AttributeError):
            continue
    else:
        return None

    def lesen(i):
        z = _PadZustand()
        return z.tasten if f(i, ctypes.byref(z)) == 0 else None
    return lesen


def pad_starten() -> None:
    """Wächter-Thread: Home-Taste -> Instant Stop. Einmal pro Druck (erst nach dem Loslassen wieder), nur wenn GTA
    vorne ist und die Makros an sind – wie M3."""
    lesen = _pad_lesen()
    if not lesen:
        protokoll("Controller: XInputGetStateEx nicht gefunden – Home-Taste aus")
        return

    def lauf():
        unten = [False] * 4
        while True:
            try:
                if not m3_gehoert_uns():
                    unten = [False] * 4
                    clock.schlafen(PAD_RUHE)
                    continue
                from Module import cashflow
                eigener = cashflow.pad is not None       # virtueller Cashflow-Controller verbunden: nie auslösen
                for i in range(4):
                    t = lesen(i)
                    home = t is not None and bool(t & HOME)
                    if home and not unten[i] and not eigener and m3_bereit():
                        protokoll(f"Makro: Home-Taste am Controller {i + 1}")
                        threading.Thread(target=makro, args=("m3",), daemon=True, name="Instant-Stop").start()
                    unten[i] = home
                clock.schlafen(PAD_TAKT)
            except Exception as e:                   # nie den Hub mitreißen
                protokoll(f"Controller: Fehler {e!r}")
                clock.schlafen(2000)
    threading.Thread(target=lauf, daemon=True, name="Controller-Home").start()


# --- M3 / Home-Taste: GTA Instant Stop (wie früher im Logitech G Hub) ---
def instant_stop() -> None:
    """Genau wie das G-Hub-Makro: kein Fenster-Aktivieren, keine Sperre, nichts losgelassen. Echte
    Millisekunden (clock.schlafen), keine AutoHotkey-Zeiten. Standard: F5 350 ms halten, 115 ms, Esc 82 ms."""
    for name, n, halten, pause in timings.folge("makro.m3", timings.MAKRO_SATZ):   # ohne Abbruch dazwischen – sonst bliebe F5 hängen
        for _ in range(n):
            if not name:
                clock.schlafen(pause)
                continue
            k = timings.TASTEN[name]
            sendkeys.send(k, False)
            clock.schlafen(halten)
            sendkeys.send(k, True)
            clock.schlafen(pause)


def tap_key(taste: str, halte_zeit: float = 70, warte_zeit: float = 200) -> None:
    """Taste halten_zeit ms drücken, dann warte_zeit ms warten (echte ms)."""
    if abbruch:
        return
    sendkeys.send(taste, False)
    clock.schlafen(halte_zeit)
    sendkeys.send(taste, True)
    clock.schlafen(warte_zeit)


def reset_all_keys() -> None:
    sendkeys.reset_all_keys()
