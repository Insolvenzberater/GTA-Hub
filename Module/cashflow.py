"""Cashflow – Crew losschicken (Hangar, Lager, Agenten) & Safes abräumen.

Zwei Modi:
  tastatur   = Hauptweg (wie früher): GTA bleibt die ganze Zeit vorne, deine Maus und Tastatur
               sind gesperrt, solange Cashflow läuft (Lib\\tasten.py). Esc 1 s halten = Pause,
               im Hub "Fortsetzen" macht weiter (beim GTA-Start: Stopp).
               Während der Hub Tasten schickt, sperrt er zusätzlich per BlockInput.
  controller = Nebenweg: virtueller Xbox-Controller, GTA bleibt im Hintergrund, nichts
               gesperrt. Kommt nur an, solange Steam den Controller bei GTA lässt.
Tasten-Zuordnung Controller: Up/Down/Right = Steuerkreuz, Enter = A, BackSpace = B,
w = linker Stick vor.

Läuft GTA beim Start nicht, fährt gtastart GTA erst komplett hoch bis GTA Online – danach
geht es ganz normal los. Ist GTA unterwegs weg (abgestürzt, geschlossen), startet Cashflow
GTA selbst neu (höchstens 3x hintereinander) – zum Laufenlassen über Nacht.
Lüfter/Licht beim Start und Stopp: Module\\nacht.py. Menü-Zeiten 1:1 aus dem alten Hub.

Ablauf wie AutoHotkeys Timer: Run und Anti-AFK laufen in eigenen Threads und weichen sich aus
(läuft die Anti-AFK-Bewegung, kommt der Run 8 s später; läuft ein Run, fällt Anti-AFK aus).
"""
import random
import threading
import time

from Lib import eingabe, gta, ini, pfade, tasten, timer, vigem, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue

# --- TIMINGS ---
INTERVALL = 50 * 60 * 1000       # alle 50 Minuten
SAFE_ALLE = 5                    # jeden 5. Durchgang Safes leeren
AFK_MIN = 45000                  # Anti-AFK frühestens nach 45 s
AFK_MAX = 75000                  # ... spätestens nach 75 s
# Anti-AFK: 1 s vor, 1 s zurück, 2 s Pause, 1 s links, 1 s rechts (endet am Startpunkt).
# Ein 0,1-s-Antippen hat GTA nicht als Aktivität gezählt -> Kick (06.12.). Die Zeiten sind die
# aus dem Skript deines Kollegen – gilt jetzt für Controller (Stick) UND Tastatur (W/S/A/D).
AFK_BEWEGUNG = 1000
AFK_PAUSE = 2000
NEUSTARTS_MAX = 3                # GTA weg -> so oft hintereinander neu starten, dann aufgeben
# Pause nach normalen Menü-Tasten. GTA baut jedes Menü langsam auf: Nach hoch/runter muss der
# Eintrag ~1,5 s markiert sein, bevor A ankommt (06.12., vorher 1 s -> Drücker verloren)
WARTE_MENU = 1500
# Pause nach "Personal beantragen" (05.12. von dir gemessen)
WARTE_HANGAR = 3000
WARTE_LAGER = 6000
WARTE_AGENT = 2000
WARTE_SAFE = 6000                # Pause nach jedem Safe (06.12.: max. 6 s)
PAD_HALTEN = 100                 # Controller-Tasten mind. so lange halten
NACH_LADEN = 10000               # nach dem GTA-Start: erster Run erst 10 s nach "online"

KEY = {"Up": "vk26sc148", "Down": "vk28sc150", "Right": "vk27sc14D", "Enter": "vk0Dsc01C",
       "BackSpace": "vk08sc00E", "w": "vk57sc011", "s": "vk53sc01F", "a": "vk41sc01E", "d": "vk44sc020"}
AFK_TASTEN = [("w", AFK_BEWEGUNG), ("s", AFK_BEWEGUNG), ("", AFK_PAUSE), ("a", AFK_BEWEGUNG), ("d", AFK_BEWEGUNG)]
INI = pfade.daten("hub.ini")
PADTASTE = {"Up": "Up", "Down": "Down", "Right": "Right", "Enter": "A", "BackSpace": "B", "w": "Stick_Vor"}

# --- ZUSTAND ---
modus = "controller" if ini.lesen(INI, "Cashflow", "Modus", "tastatur") == "controller" else "tastatur"
gestartet = False
sequenz_aktiv = False
afk_aktiv = False
abbruch = False
zaehler = SAFE_ALLE              # erster Durchgang leert Safes
status = "bereit"                # bereit|laeuft|fertig|abgebrochen|gestoppt|kein_gta|pad_fehler|gta_start|start_fehler
hochfahren = False               # GTA wird gerade gestartet
mit_gta_start = False
erster_run_skip = False          # Crew schon selbst losgeschickt -> erst den Cooldown abwarten
skip_wartet = False
warte_dauer = 1
start_beginn = 0.0
start_fehler = ""
naechster_lauf = 0.0
naechster_afk = 0.0
letzter_lauf = 0.0               # time.time() des letzten Runs (0 = noch keiner)
letzter_mit_safe = False
gesamt = 0
schritt_nr = 0
schritt_gesamt = 1
pad = None
pad_fehler = ""
w_vor = False                    # Run-Laufschritt: abwechselnd vor/zurück
neustarts = 0                    # GTA hintereinander neu gestartet (zurück auf 0 nach einem Run)
_nacht_offen = False             # Lüfter/Licht beim ersten Schritt umstellen (Module\nacht.py)
pausiert = False                 # Esc 1 s gehalten: Timer stehen, Maus/Tastatur frei
_rest_run = 0.0                  # ms bis zum nächsten Run beim Pausieren (0 = Run war mittendrin)

_lock = threading.RLock()        # Run und Anti-AFK nicht gleichzeitig beginnen
_nacht_lock = threading.Lock()


def aktiv() -> bool:
    return gestartet or hochfahren


def _gta() -> int:
    return winapi.gta_fenster()


# ==============================================================================
# STEUERUNG
# ==============================================================================

def start() -> bool:
    """Fall 1: GTA läuft -> nur Cashflow. Fall 2: GTA ist zu -> erst GTA bis in eine Lobby."""
    global mit_gta_start, status, neustarts, _nacht_offen
    if aktiv():
        return True
    neustarts = 0
    if not gta.gta_da():
        mit_gta_start = True
        ok = kaltstart()
    elif not _gta():                     # Prozess da, Fenster noch nicht -> nichts anfassen
        status = "kein_gta"
        return False
    else:
        mit_gta_start = False
        ok = loslegen(1)                 # erster Run sofort
    if ok:
        _nacht_offen = True
    return ok


def _sperren() -> None:
    """Tastatur-Modus: ab jetzt kommt keine echte Eingabe mehr an. Esc 1 s halten = pausieren()."""
    if modus == "tastatur":
        tasten.kuerzel.sperren("cashflow", pausieren)


def pausieren() -> None:
    """Esc 1 s gehalten: Cashflow anhalten, Maus und Tastatur frei. fortsetzen() macht weiter.
    Läuft gerade ein Run, wird er abgebrochen (Menüs zu) und kommt nach dem Fortsetzen gleich
    nochmal. Während des GTA-Starts geht kein Anhalten -> dann wie bisher Stopp."""
    global pausiert, _rest_run, naechster_lauf, naechster_afk, abbruch
    if hochfahren:
        return stopp()
    with _lock:
        if not gestartet or pausiert:
            return
        pausiert = True
        timer.stoppen("Cashflow-Run")
        timer.stoppen("Cashflow-AFK")
        _rest_run = 0.0 if sequenz_aktiv else max(0.0, naechster_lauf - zeit.jetzt())
        if sequenz_aktiv:
            abbruch = True               # Rest erledigt der laufende Durchgang (Menüs zu)
        naechster_lauf = naechster_afk = 0.0
    tasten.kuerzel.entsperren("cashflow")
    protokoll("Cashflow pausiert" + (" (Run abgebrochen, kommt nach dem Fortsetzen gleich)" if not _rest_run
                                     else f", nächster Run {round(_rest_run / 60000)} min nach dem Fortsetzen"))
    try:
        import winsound
        winsound.Beep(990, 120)          # Ton runter = pausiert (GTA ist vorne, kein Fenster)
        winsound.Beep(660, 160)
    except Exception:
        pass


def fortsetzen() -> bool:
    """Im Hub "Fortsetzen": Sperre wieder an, Restzeit läuft weiter, GTA wieder nach vorne."""
    global pausiert, naechster_lauf, warte_dauer
    with _lock:
        if not pausiert or not gestartet or sequenz_aktiv:   # abgebrochener Run räumt noch auf
            return False
        pausiert = False
        rest = _rest_run or 1            # Run war mittendrin -> sofort (wie beim Start)
        naechster_lauf = zeit.jetzt() + rest
        if not _rest_run:
            warte_dauer = rest
        timer.starten("Cashflow-Run", rest, durchgang)
        plan_anti_afk()
    protokoll("Cashflow fortgesetzt")
    _sperren()
    if modus == "tastatur" and _rest_run:
        threading.Thread(target=focus_gta, name="GTA nach vorne", daemon=True).start()
    return True


def _beendet() -> None:
    """Cashflow läuft nicht mehr: Sperre weg, Lüfter/Licht zurück."""
    global _nacht_offen
    tasten.kuerzel.entsperren("cashflow")
    _nacht_offen = False
    from Module import nacht
    nacht.aus_im_hintergrund("cashflow")


def _nacht_pruefen() -> None:
    """Beim ersten Schritt (im Thread des Schritts – FanControl braucht ein paar Sekunden)."""
    global _nacht_offen
    with _nacht_lock:
        if not _nacht_offen:
            return
        _nacht_offen = False
    from Module import nacht
    nacht.an("cashflow")


def loslegen(erster_run_in: float) -> bool:
    global skip_wartet, gestartet, status, naechster_lauf, warte_dauer
    if modus == "controller" and not pad_verbinden():
        return False
    # Ersten Run überspringen: Crew wurde schon von Hand losgeschickt -> erst der normale
    # Cooldown, dann der erste Run. Anti-AFK läuft in der Zeit ganz normal.
    skip = erster_run_skip
    if skip:
        erster_run_in = INTERVALL
    skip_wartet = skip
    gestartet = True
    status = "bereit"
    _sperren()
    plan_anti_afk()
    naechster_lauf = zeit.jetzt() + erster_run_in
    warte_dauer = erster_run_in
    timer.starten("Cashflow-Run", erster_run_in, durchgang)
    wann = f"{round(erster_run_in / 60000)} min" if erster_run_in >= 60000 else f"{round(erster_run_in / 1000)} s"
    protokoll(f"Cashflow gestartet ({modus}{', nach GTA-Start' if mit_gta_start else ''}"
              f"{', erster Run übersprungen' if skip else ''}), erster Run in {wann}"
              f"  [GTA {'hat Fokus' if winapi.gta_aktiv() else 'im Hintergrund'}]")
    return True


def kaltstart() -> bool:
    global hochfahren, start_beginn, start_fehler, status
    from Module import gtastart
    if gtastart.laeuft:                  # alter Start wird gerade noch beendet
        return False
    hochfahren = True
    start_beginn = zeit.jetzt()
    start_fehler = ""
    gtastart.stufen_reset()
    status = "gta_start"
    _sperren()
    threading.Thread(target=_gta_hochfahren, name="GTA-Start", daemon=True).start()
    return True


def _gta_hochfahren() -> None:
    """Eigener Thread: blockiert, bis GTA online ist (oder aufgibt).
    Controller-Modus: Controller VOR dem GTA-Start einstecken, dann läuft der ganze Start
    im Hintergrund. Tastatur-Modus: alter Weg mit BlockInput."""
    global hochfahren, start_fehler, status
    from Module import arenagrind, gtastart
    _nacht_pruefen()
    p = None
    if modus == "controller":
        if not pad_verbinden():
            hochfahren = False
            start_fehler = "Controller: " + pad_fehler
            status = "start_fehler"
            _beendet()
            return
        p = pad
    ok = gtastart.ausfuehren(arenagrind.launcher(), p)       # Steam/Epic wie bei Arena-Grind
    if not hochfahren:                   # zwischendurch gestoppt
        if not gestartet:
            pad_trennen()
        return
    if (not ok or not _gta()) and 0 < neustarts < NEUSTARTS_MAX:
        protokoll(f"Cashflow: GTA-Neustart hat nicht geklappt ({gtastart.fehler}) -> nochmal")
        _gta_neu_starten(nochmal=True)
        return
    hochfahren = False
    if not ok or not _gta():
        start_fehler = gtastart.fehler or "GTA nicht gefunden"
        status = "start_fehler"
        pad_trennen()
        _beendet()
        return
    loslegen(NACH_LADEN)                 # Controller steckt schon -> wird weiterbenutzt


def _gta_neu_starten(nochmal: bool = False) -> None:
    """GTA ist unterwegs weg (abgestürzt, geschlossen) -> neu hochfahren, dann normal weiter.
    Nach NEUSTARTS_MAX Versuchen hintereinander ohne Run dazwischen: aufgeben."""
    global gestartet, mit_gta_start, neustarts, hochfahren
    if (hochfahren and not nochmal) or not aktiv():
        return
    if neustarts >= NEUSTARTS_MAX:
        protokoll(f"Cashflow: GTA {NEUSTARTS_MAX}x hintereinander neu gestartet – gebe auf")
        stopp()
        return
    neustarts += 1
    protokoll(f"Cashflow: GTA ist weg -> neu starten ({neustarts}/{NEUSTARTS_MAX})")
    timer.stoppen("Cashflow-Run")
    timer.stoppen("Cashflow-AFK")
    gestartet = False
    hochfahren = False
    mit_gta_start = True
    if not kaltstart():                  # alter Start hängt noch -> nichts mehr offen lassen
        stopp()


def abbrechen() -> None:
    """Laufenden Run abbrechen, Timer laufen weiter (beim GTA-Start: Start abbrechen)."""
    global abbruch
    if hochfahren:
        return stopp()
    if sequenz_aktiv:
        abbruch = True


def stopp() -> None:
    """Alles anhalten."""
    global hochfahren, status, gestartet, naechster_lauf, naechster_afk, abbruch, pausiert
    from Module import gtastart
    pausiert = False
    if aktiv():
        protokoll("Cashflow gestoppt" + (" (während GTA-Start)" if hochfahren else ""))
    if hochfahren:
        hochfahren = False
        gtastart.abbruch = True          # Start-Thread bricht bei der nächsten Pause ab
        status = "gestoppt"
        _beendet()
        return
    timer.stoppen("Cashflow-Run")
    timer.stoppen("Cashflow-AFK")
    gestartet = False
    naechster_lauf = naechster_afk = 0.0
    if sequenz_aktiv:
        abbruch = True                   # Rest erledigt der laufende Durchgang
    else:
        status = "gestoppt"
        if not afk_aktiv:                # sonst trennt die Anti-AFK-Bewegung selbst
            pad_trennen()
    _beendet()


def set_modus(m: str) -> bool:
    global modus
    if aktiv():
        return False
    modus = m
    pfade.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "Modus", m)
    protokoll(f"Cashflow-Modus: {m}")
    if m == "tastatur":
        pad_trennen(True)
    return True


# ==============================================================================
# HAUPTSEQUENZ
# ==============================================================================

def _schritte() -> list:
    M, H, L, A = WARTE_MENU, WARTE_HANGAR, WARTE_LAGER, WARTE_AGENT
    # Jedes Enter, das wirklich etwas BESTELLT, bekommt seine eigene Pause (H/L/A).
    # Das kurze "w" tippt Vorwärtslaufen an (gegen AFK).
    s = [
        # Handy -> Vinewood-Club-App -> Personal-Menü (Hangar / Lagerhaus / Kautionsbüro)
        ("Up", 20, M), ("Right", 20, M), ("Enter", 20, M), ("Up", 20, M), ("Enter", 20, M),
        # Hangar bestellen (wenn grau: passiert nichts)
        ("Enter", 20, H),
        # Lagerhaus öffnen + Lager 1 bestellen
        ("Down", 20, M), ("w", 50, 100), ("Enter", 20, M), ("Enter", 20, L),
    ]
    for _ in range(4):                   # Lager 2 bis 5
        s += [("Down", 20, M), ("w", 50, 100), ("Enter", 20, L)]
    s += [
        # zurück -> Kautionsbüro öffnen
        ("BackSpace", 20, M), ("Down", 20, M), ("w", 50, 100), ("Enter", 20, M),
        # Agent 1 bestellen, runter, Agent 2 bestellen
        ("Enter", 20, A), ("Down", 20, M), ("w", 50, 100), ("Enter", 20, A),
        # Menüs schließen
        ("BackSpace", 20, M), ("BackSpace", 20, M), ("BackSpace", 20, M), ("BackSpace", 20, 20),
    ]
    return s


def durchgang() -> None:
    global naechster_lauf, warte_dauer, skip_wartet, status, sequenz_aktiv, abbruch
    global schritt_nr, schritt_gesamt, zaehler, letzter_lauf, letzter_mit_safe, gesamt, neustarts
    with _lock:
        if pausiert:                     # Timer lief gerade ab, als pausiert wurde
            return
        # Läuft gerade die Anti-AFK-Bewegung (Stick gehalten)? -> in 8 s nochmal
        if afk_aktiv:
            naechster_lauf = zeit.jetzt() + 8000
            warte_dauer = 8000
            timer.starten("Cashflow-Run", 8000, durchgang)
            return
        # Nächsten Durchgang sofort einplanen (auch wenn dieser hier ausfällt)
        naechster_lauf = zeit.jetzt() + INTERVALL
        warte_dauer = INTERVALL
        skip_wartet = False
        timer.starten("Cashflow-Run", INTERVALL, durchgang)
        if sequenz_aktiv:
            return
        weg = not _gta() and not gta.gta_da()
        if not _gta() and not weg:
            status = "kein_gta"
            return
        tastatur = modus == "tastatur"
        schritte = _schritte()
        safe_dran = zaehler >= SAFE_ALLE
        if not weg:
            sequenz_aktiv = True
    if weg:                              # GTA abgestürzt/zu -> neu starten (AFK über Nacht)
        _gta_neu_starten()
        return
    _nacht_pruefen()
    abbruch = False
    status = "laeuft"
    schritt_nr = 0
    schritt_gesamt = 5 + len(schritte) + (30 if safe_dran else 0)
    safe_geleert = False
    M = WARTE_MENU
    protokoll(f"Cashflow: Run startet{' (mit Safes)' if safe_dran else ''}  "
              f"[GTA {'hat Fokus' if winapi.gta_aktiv() else 'im Hintergrund'}]")
    try:
        if tastatur:
            focus_gta()
            winapi.eingaben_sperren(True)    # den ganzen Run (nur dieser Thread darf jetzt senden)
        for _ in range(5):
            taste("BackSpace", 20, 50)
        for s in schritte:
            taste(*s)
        # --- SAFES LEEREN (jeder 5. Durchgang) ---
        # Nachtclub, Spielhalle, Agentur, Schrotthandel, Kautionsbüro, Textilfabrik, Waschanlage …
        # 10.12.: es blieb immer 1 Safe übrig – die Waschanlage ist grau, lässt sich aber trotzdem
        # leeren -> 7x runter statt 6x (gibt es keinen weiteren, trifft das Enter einen leeren Safe)
        if not abbruch and safe_dran:
            warte(2000)
            taste("Up", 20, M)
            taste("Right", 20, M)
            taste("Enter", 20, M)
            taste("Enter", 20, M)
            taste("Enter", 20, WARTE_SAFE)
            for _ in range(7):
                taste("Down", 20, M)
                taste("w", 50, 100)
                taste("Enter", 20, WARTE_SAFE)
            # Ganz raus (Safe-Liste -> App -> Handy -> zu), jedes Mal mit Ladezeit –
            # bleibt ein Menü offen, hängt der nächste Run
            for _ in range(4):
                taste("BackSpace", 20, M)
            if not abbruch:
                zaehler = 0
                safe_geleert = True
        if not abbruch and zaehler < SAFE_ALLE:
            zaehler += 1
        if not abbruch:
            neustarts = 0
    finally:
        if abbruch:
            menues_schliessen(tastatur)
            if status != "pad_fehler":
                status = "abgebrochen" if gestartet else "gestoppt"
        else:
            status = "fertig"
            letzter_lauf = time.time()
            letzter_mit_safe = safe_geleert
            gesamt += 1
            from Module import konten
            konten.run_gezaehlt()            # Runs je Steam-Konto (Reiter Konten)
        sequenz_aktiv = False
        abbruch = False
        ende = status + (" – " + pad_fehler if status == "pad_fehler" else "")
        protokoll("Cashflow: Run " + ende)
        if tastatur:
            winapi.eingaben_sperren(False)   # GTA bleibt vorne – die Sperre (Hook) bleibt
        if not gestartet:
            pad_trennen()


def menues_schliessen(tastatur: bool) -> None:
    """Bei Abbruch offene Menüs verlassen."""
    for _ in range(4):
        if tastatur:
            if not winapi.gta_aktiv():
                break
            eingabe.send_event(KEY["BackSpace"], False)
            zeit.ahk_sleep(20)
            eingabe.send_event(KEY["BackSpace"], True)
        else:
            if not pad:
                break
            try:
                pad.tap("B", PAD_HALTEN)
            except Exception:
                break
        zeit.ahk_sleep(200)


# ==============================================================================
# ANTI-AFK (Abstand wird jedes Mal neu ausgewürfelt)
# ==============================================================================

def plan_anti_afk() -> None:
    global naechster_afk
    delay = random.randint(AFK_MIN, AFK_MAX)
    naechster_afk = zeit.jetzt() + delay
    timer.starten("Cashflow-AFK", delay, anti_afk)


def anti_afk() -> None:
    global afk_aktiv, pad_fehler
    if pausiert:
        return
    plan_anti_afk()
    with _lock:
        if sequenz_aktiv:
            return
        weg = not _gta() and not gta.gta_da()
        if not _gta() and not weg:
            return
        if modus == "controller" and not pad and not weg:
            return
        if not weg:
            afk_aktiv = True
    if weg:
        _gta_neu_starten()
        return
    _nacht_pruefen()
    if modus == "controller":
        B = AFK_BEWEGUNG
        # [x, y, Dauer] – vor, zurück, Pause, links, rechts (endet wieder am Startpunkt)
        ablauf = [(0, 32767, B), (0, -32768, B), (0, 0, AFK_PAUSE), (-32768, 0, B), (32767, 0, B)]
        protokoll("Cashflow: Anti-AFK-Bewegung")
        p = pad
        try:
            for x, y, d in ablauf:
                if not gestartet or pausiert or not pad or sequenz_aktiv:
                    break
                p.stick(x, y, d)
        except Exception as e:
            pad_fehler = str(e)
            protokoll("Cashflow: Controller-Fehler bei Anti-AFK – " + str(e))
        finally:
            try:
                p.reset()
            except Exception:
                pass
            afk_aktiv = False
            if not gestartet:
                pad_trennen()
        return
    # Tastatur: GTA nach vorne (falls nicht), W/S/A/D wie oben, solange gesperrt per BlockInput
    protokoll("Cashflow: Anti-AFK-Bewegung")
    try:
        if not focus_gta():
            return
        winapi.eingaben_sperren(True)
        for name, dauer in AFK_TASTEN:
            if not gestartet or pausiert or sequenz_aktiv or not _gta():
                break
            if not name:
                zeit.ahk_sleep(dauer)
                continue
            if not winapi.gta_aktiv() and not focus_gta():
                break
            eingabe.send_event(KEY[name], False)
            zeit.ahk_sleep(dauer)
            eingabe.send_event(KEY[name], True)
    finally:
        winapi.eingaben_sperren(False)
        afk_aktiv = False


# ==============================================================================
# HILFSFUNKTIONEN
# ==============================================================================

def taste(name: str, halten: float, warten: float) -> None:
    global abbruch, w_vor, pad_fehler, status, schritt_nr
    if abbruch:
        return
    if modus == "controller":
        if not pad or not _gta():
            abbruch = True
            return
        try:
            if name == "w":
                # Laufen gegen AFK: 0,1 s war zu kurz (Kick). 1 s, abwechselnd vor/zurück,
                # damit die Figur nicht wegläuft
                w_vor = not w_vor
                pad.stick(0, 32767 if w_vor else -32768, AFK_BEWEGUNG)
            else:
                pad.tap(PADTASTE[name], max(halten, PAD_HALTEN))
        except Exception as e:
            pad_fehler = str(e)
            status = "pad_fehler"
            abbruch = True
            return
    else:
        if not winapi.gta_aktiv() and not focus_gta():
            abbruch = True
            return
        k = KEY[name]                    # BlockInput hält durchgang() den ganzen Run über
        eingabe.send_event(k, False)
        zeit.ahk_sleep(halten)
        eingabe.send_event(k, True)
    if sequenz_aktiv:
        schritt_nr += 1
    warte(warten)


def warte(ms: float) -> None:
    """Wartet ms Millisekunden, prüft dabei alle 100 ms auf Abbruch."""
    ende = zeit.jetzt() + ms
    while zeit.jetzt() < ende:
        if abbruch:
            return
        zeit.ahk_sleep(min(100, ende - zeit.jetzt()))


def focus_gta() -> bool:
    h = _gta()
    if not h:
        return False
    if not winapi.ist_aktiv(h):
        eingabe.win_activate(h)
        if not eingabe.win_wait_active(h, 5):
            return False
        zeit.ahk_sleep(500)
    eingabe.reset_all_keys()
    return True


def pad_verbinden() -> bool:
    global pad, pad_fehler, status
    if pad:
        return True
    try:
        pad = vigem.Pad(pfade.DLL)
        pad_fehler = ""
        if pad.wartezeit >= 1000:
            protokoll(f"Controller eingesteckt – Windows brauchte {pad.wartezeit / 1000:.1f} s")
        zeit.ahk_sleep(500)              # GTA kurz Zeit geben, den Controller zu sehen
        return True
    except Exception as e:
        pad = None
        pad_fehler = str(e)
        status = "pad_fehler"
        protokoll("Controller-Fehler: " + str(e))
        return False


def pad_trennen(immer: bool = False) -> None:
    """Solange GTA läuft, bleibt der Controller eingesteckt (nur losgelassen), damit GTA die
    ganze Sitzung denselben Controller hat. Ganz raus erst, wenn GTA zu ist (pad_aufraeumen),
    beim Wechsel auf Tastatur und beim Beenden des Hubs (immer=True)."""
    global pad
    if not pad:
        return
    if not immer and gta.gta_laeuft():
        try:
            pad.reset()
        except Exception:
            pass
        return
    try:
        pad.close()
    except Exception:
        pass
    pad = None


def pad_aufraeumen() -> None:
    """Alle 5 s aus dem Hub: GTA zu und Cashflow aus -> Controller ausstecken."""
    from Module import gtastart
    if pad and not aktiv() and not sequenz_aktiv and not afk_aktiv and not gtastart.laeuft and not gta.gta_laeuft():
        pad_trennen(True)


# ==============================================================================
# ANZEIGE (für Hub und Mini-Overlay)
# ==============================================================================

def status_info() -> tuple:
    """-> (Text, Farbe, Prozent, Kurztext fürs Mini-Overlay oder None).
    In der Wartezeit füllt sich der Balken (blau) bis zum nächsten Run."""
    from Module import gtastart
    wartet = gestartet and not sequenz_aktiv and naechster_lauf
    rest = max(0.0, naechster_lauf - zeit.jetzt()) if wartet else 0.0
    pct = max(0, min(100, round(100 - rest * 100 / max(1, warte_dauer))))
    d = zeit.dauer(rest)
    if pausiert and gestartet:
        return ue("⏸ Pausiert  ·  Maus und Tastatur sind frei"), "FBBF24", 0, ue("⏸ Pausiert")
    if status == "laeuft":
        pct = round(schritt_nr / schritt_gesamt * 100)
        return ue("● Kassiert …  {1} %", pct), "FBBF24", pct, None
    if status == "fertig":
        if wartet:
            return ue("✓ Kassiert  ·  nächster Run in {1}", d), "4ADE80", pct, ue("✓ Kassiert")
        return ue("✓ Alles kassiert"), "4ADE80", 100, None
    if status == "abgebrochen":
        return ue("✕ Abgebrochen"), "F87171", 0, None
    if status == "gestoppt":
        return ue("■ Gestoppt"), "A1A1AA", 0, None
    if status == "kein_gta":
        return ue("● GTA nicht gefunden"), "F87171", 0, None
    if status == "pad_fehler":
        return ue("✕ Controller-Fehler"), "F87171", 0, None
    if status == "gta_start":
        nr, n = gtastart.stufe_nr, len(gtastart.STUFEN)
        text = ue("● GTA fährt hoch …  {1}", zeit.dauer(zeit.jetzt() - start_beginn))
        if nr:
            text += ue("  ·  Stufe {1}/{2}", nr, n)
        return text, "FBBF24", round((nr - 1) * 100 / n) if nr else 0, None
    if status == "start_fehler":
        return ue("✕ GTA-Start fehlgeschlagen"), "F87171", 0, None
    if wartet and status == "bereit":
        if skip_wartet:
            return ue("⏭ Übersprungen  ·  erster Run in {1}", d), "60A5FA", pct, "⏭ Cooldown"
        if warte_dauer < INTERVALL:
            return ue("⏳ Gleich geht's los  ·  Run in {1}", d), "60A5FA", pct, ue("⏳ Gleich geht's los")
        return ue("⏳ Cooldown  ·  nächster Run in {1}", d), "60A5FA", pct, "⏳ Cooldown"
    return (ue("● Wartet auf den nächsten Run") if gestartet else ue("● Bereit")), "A1A1AA", 0, None


def werte() -> dict:
    w = {}
    if not letzter_lauf:
        w["letzter"] = "–"
    else:
        w["letzter"] = ue("{1} Uhr", time.strftime("%H:%M", time.localtime(letzter_lauf))) + \
            (" + Safes" if letzter_mit_safe else "")
    if hochfahren:
        w["naechster"], w["noch"] = ue("nach GTA-Start"), "–"
    elif pausiert and gestartet:
        w["naechster"] = ue("pausiert")
        w["noch"] = zeit.dauer(_rest_run) if _rest_run and not sequenz_aktiv else "–"
    elif not gestartet or not naechster_lauf:
        w["naechster"], w["noch"] = "–", "–"
    elif sequenz_aktiv:
        w["naechster"] = ue("läuft gerade")
        w["noch"] = ue("{1} / {2} Schritte", schritt_nr, schritt_gesamt)
    else:
        rest = max(0.0, naechster_lauf - zeit.jetzt())
        w["naechster"] = ue("{1} Uhr", time.strftime("%H:%M", time.localtime(time.time() + rest // 1000)))
        w["noch"] = zeit.dauer(rest)
    in_durchg = SAFE_ALLE - zaehler + 1
    if sequenz_aktiv and in_durchg <= 1:
        w["safes"] = ue("dieser Run")
    else:
        w["safes"] = ue("nächster Run") if in_durchg <= 1 else ue("in {1} Runs", in_durchg)
    if not gestartet or pausiert:
        w["afk"] = "–"
    elif afk_aktiv:
        w["afk"] = ue("bewegt sich …")
    else:
        w["afk"] = ue("in {1}", zeit.dauer(max(0.0, naechster_afk - zeit.jetzt())))
    w["anzahl"] = str(gesamt)
    return w
