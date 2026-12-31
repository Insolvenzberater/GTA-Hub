"""Cashflow – Crew losschicken (Hangar, Lager, Agenten) & Safes abräumen.

Zwei Modi:
  tastatur   = Hauptweg: Für jeden Run und jede Anti-AFK-Bewegung kommt GTA nach vorne, deine Maus
               und Tastatur sind solange gesperrt (Lib\\hotkeys.py + BlockInput). Esc 1 s halten = Pause,
               im Hub "Fortsetzen" macht weiter (beim GTA-Start: Stopp). Dazwischen (die Wartezeit
               bis zum nächsten Run) ist alles frei und GTA minimiert: der Fokus geht zurück ans Fenster
               von vorher, sonst an den Desktop. GTA läuft weiter, im Hintergrund stumm
               (Module\\gtasound.py). Wunsch 12.12.: wie Raustabben, Tastatur nur kurz gesperrt.
  controller = Hintergrundmodus (1.4.0): virtueller Xbox-Controller, GTA bleibt im Hintergrund (auch minimiert),
               nichts gesperrt. Damit Steam die Eingaben bei GTA lässt, hält Lib\\steamhold.py die Belegung fest –
               dort steht auch, warum das nötig ist und was gemessen wurde.
Tasten-Zuordnung Controller: Up/Down/Right = Steuerkreuz, Enter = A, BackSpace = B,
w = linker Stick vor.

Läuft GTA beim Start nicht, fährt gtastart GTA erst komplett hoch bis GTA Online – danach
geht es ganz normal los. Ist GTA unterwegs weg (abgestürzt, geschlossen), startet Cashflow
GTA selbst neu (höchstens 3x hintereinander) – zum Laufenlassen über Nacht.
Lüfter/Licht beim Start und Stopp: Module\\nightmode.py. Menü-Zeiten 1:1 aus dem alten Hub.

Ablauf wie AutoHotkeys Timer: Run und Anti-AFK laufen in eigenen Threads und weichen sich aus
(läuft die Anti-AFK-Bewegung, kommt der Run 8 s später; läuft ein Run, fällt Anti-AFK aus).
"""
import random
import threading
import time
from datetime import datetime, timezone

from Lib import phonecall, language, vision, sendkeys, gta, gtascreen, ini, ocr, paths, steamhold, hidhide, hotkeys, timer, timings, winapi, clock
from Lib import background, controller, padbridge
from Lib.log import protokoll
from Lib.language import ue

# --- TIMINGS ---
INTERVALL = 50 * 60 * 1000       # alle 50 Minuten
SAFE_ALLE = 5                    # jeden 5. Durchgang Safes leeren
# Anti-AFK-Abstand (zufällig dazwischen). Hart unter 90 s: Ist GTA im Hintergrund (minimiert oder ohne
# Fokus), zählt es dich schon nach ~90 s als AFK (12.12. – daher kamen auch die früheren Kicks).
# Dazu kommen bis zu ~2,5 s, bis die Tasten nach dem Zurückholen ankommen -> 75 s lässt genug Luft.
AFK_MIN = 45000
AFK_MAX = 75000
AFK_GRENZE = 90000
assert AFK_MAX + 5000 < AFK_GRENZE
# Hintergrundmodus: öfter und länger. 26.12.2026 in der Crew-Lobby rausgeflogen, obwohl GTA 5 min lang alle 45–75 s eine
# halbe Sekunde Stick bekam – durchgehend minimiert.
AFK_HINTEN = (30000, 45000)
# Dropdown „Anti-AFK“ (Wunsch 18.12.): 0 = Standard 45–75 s, GTA im Hintergrund. Über 90 s darf GTA nicht in
# den Hintergrund (sonst AFK-Kick nach ~90 s): GTA bleibt vorne. Vorne kickt GTA erst nach ~15 min -> max 14:30.
AFK_STUFEN = (0, 120, 180, 300, 450, 600, 750, 870)      # Sekunden
AFK_STREUUNG = 15000             # lange Abstände: zufällig bis 15 s früher (nie über der Stufe)
AFK_WEG_MAX = 60000              # langer Abstand, GTA trotzdem ohne Fokus: spätestens nach 60 s Anti-AFK
AFK_TAKT = 5000                  # so oft schaut der lange Abstand nach, ob GTA noch vorne ist
# Laufen im Run (Controller "w"): 1 s. Ein 0,1-s-Antippen hat GTA nicht als Aktivität gezählt -> Kick (06.12.)
AFK_BEWEGUNG = 1000
# Anti-AFK: 0,5 s vor, 0,5 s zurück (endet am Startpunkt) – Test vom 12.12.: reicht das? Dann ist GTA nur
# kurz vorne. Vorher (Zeiten aus dem Skript deines Kollegen): 1 s vor, 1 s zurück, 2 s Pause, 1 s links,
# 1 s rechts. Kickt GTA wieder, hierher zurück. Gilt für Controller (Stick) UND Tastatur (W/S).
AFK_SCHRITT_HINTEN = 1000
NEUSTARTS_MAX = 3                # GTA weg -> so oft hintereinander neu starten, dann aufgeben
# Alle Pausen der Runs/Safes/Anti-AFK stehen in Lib\timings.py (Seite Wartezeiten, je 60/120 FPS). Standard:
#   Menü-Tasten 1,5 s (nach hoch/runter muss der Eintrag ~1,5 s markiert sein, bevor A ankommt – 06.12.),
#   Hangar 3 s, Lager 6 s, Agent 2 s (05.12. von dir gemessen), Safe 7 s (12.12.: 6 s waren zu kurz),
#   GTA geholt -> 0,5 s bis zur ersten Taste (+1,5 s, wenn minimiert), Anti-AFK nur 0,1 s
PAD_HALTEN = 100                 # Controller-Tasten mind. so lange halten
NACH_LADEN = 3000                # nach dem GTA-Start: erster Run 3 s nach "online" (25.12. gemessen: Handy geht nach 1 s auf)

KEY = timings.TASTEN               # gleiche Codes wie bisher, dazu alle Tasten der Seite Wartezeiten
# Anti-AFK (Tastatur): Folge "cashflow.afk" in Lib\timings.py – erst 3x Rücktaste (ein offenes Esc-/
# Interaktionsmenü geht zu, sonst landen W/S darin, Wunsch 12.12.), dann W und S je 0,5 s
INI = paths.daten("hub.ini")
PADTASTE = {"Esc": "Start", "Up": "Up", "Down": "Down", "Right": "Right", "Enter": "A", "BackSpace": "B", "w": "Stick_Vor"}

# --- ZUSTAND ---
modus = "controller" if ini.lesen(INI, "Cashflow", "Modus", "tastatur") == "controller" else "tastatur"
_vorher = 0                      # Fenster, das vor dem Run/Anti-AFK vorne war (bekommt den Fokus zurück)
fenster_aktiv = False            # GTA kommt gerade ins Fenster auf den 2. Monitor (Module\\gtawindow.py)
gestartet = False
sequenz_aktiv = False
afk_aktiv = False
abbruch = False
zaehler = SAFE_ALLE              # erster Durchgang leert Safes
status = "bereit"                # bereit|laeuft|fertig|abgebrochen|gestoppt|kein_gta|pad_fehler|gta_start|start_fehler
hochfahren = False               # GTA wird gerade gestartet
mit_gta_start = False
einmal = False                   # „Einmal einsammeln“: ein Run, dann frei + Erinnerung, wenn wieder fällig
manuell = ""                     # Knöpfe „Personal bestellen“ / „Safes leeren“ (12.12.): "personal" | "safes"
_manuell_faellig = False         # Personal von Hand: war der Cooldown um? (nur dann Zeit merken)
fenster_beim_afk = ini.lesen(INI, "Cashflow", "FensterAFK", "1" if modus == "controller" else "0") == "1"   # AFK: GTA ins Fenster (Strom sparen)
_KLEIN_GEWAEHLT = ini.lesen(INI, "Cashflow", "FensterAFK", "") != ""        # selbst eingestellt? Sonst gilt: im Hintergrundmodus an
sichtbar = ini.lesen(INI, "Cashflow", "Sichtbar", "0") == "1"  # Hintergrundmodus: GTA klein an deinem Platz statt unsichtbar
raeumt_auf = False                   # Skript geht gerade an oder stellt GTA nach dem Stopp zurück (solange bleibt es geparkt)
try:                             # Anti-AFK-Abstand in s (0 = Standard 45–75 s, Hintergrund)
    afk_abstand = int(ini.lesen(INI, "Cashflow", "AntiAFK", "0"))
except ValueError:
    afk_abstand = 0
if afk_abstand not in AFK_STUFEN:
    afk_abstand = 0
# Anzeige beim Stoppen (Wunsch 27.12.): Mit 60 FPS stellt der Hub GTA danach erst zurück ins Vollbild, das dauert ~30 s
# 1.5.3: nur, wenn GTA wirklich zurück ins Vollbild umgestellt wird – sonst ist beim Stoppen nichts zu sehen (Nutzer 27.12.)
stopp_phase = ""                     # "" | "taste" | "monitor" | "chat" | "vollbild"
stopp_seit = 0.0                     # clock.jetzt() beim Stoppen
stopp_ergebnis = ("", 0.0)           # ("ok" | "fehler", time.time()) vom letzten Zurückstellen
try:                                 # 30 s sind die Vorgabe, bis der Hub die Dauer auf diesem PC einmal gemessen hat
    stopp_dauer = min(120000, max(5000, int(ini.lesen(INI, "Cashflow", "StoppMs", "30000"))))
except ValueError:
    stopp_dauer = 30000
_afk_weg_seit = 0.0              # langer Abstand: seit wann GTA ohne Fokus ist (0 = hat Fokus)
erinnerung = 0.0                 # time.time(), wann die Erinnerung „wieder fällig“ kommt (0 = keine)
skip_wartet = False              # erster Run wartet auf den Cooldown (letztes Einsammeln < 50 min her)
warte_dauer = 1
start_beginn = 0.0
start_fehler = ""
naechster_lauf = 0.0
naechster_afk = 0.0
letzter_lauf = 0.0               # time.time() des letzten Runs (0 = noch keiner)
letzter_mit_safe = False
_letzter_geladen = False         # letzter_lauf schon aus hub.ini (je Konto) gelesen?
gesamt = 0
schritt_nr = 0
schritt_gesamt = 1
# Fortschritt nach Zeit (Wunsch 12.12.: flüssig statt Schritt für Schritt) + was gerade passiert
lauf_start = 0.0                 # clock.jetzt() beim Run-Start
lauf_dauer = 1.0                 # geplante Dauer (Summe aller Halte-/Wartezeiten + Holen von GTA)
lauf_gespart = 0.0               # durch übersprungene Safes/Mitarbeiter weggefallene Zeit
schritt_phase = ""               # z. B. „Personal · Lager 3 (4/8)“
schritt_taste = None             # (Taste, Halten, Pause) des aktuellen Tastendrucks
schritt_seit = 0.0
PERSONAL_NAMEN = ("Hangar", "Lager 1", "Lager 2", "Lager 3", "Lager 4", "Lager 5", "Agent 1", "Agent 2")
SAFE_NAMEN = ("Nachtclub", "Spielhalle", "Agentur", "Schrotthandel", "Kautionsbüro", "Textilfabrik", "Waschanlage")
pad = None
_pad_um = 0.0                    # zuletzt gebraucht (clock.jetzt)
_pad_lock = threading.RLock()
_pad_thread = None
_pad_fehlt = ""
_andere_pads = None              # es gibt hier Controller, die kein Xbox-Controller sind (None = noch nicht nachgesehen)
melden = protokoll               # der Hub hängt hier seine Meldung auf dem Bildschirm ein
_hinweis_pid = 0                 # diesem GTA schon gesagt, dass es vielleicht noch auf deinen Controller hört
PAD_RUHE = 5000                  # ms: so lange nach der letzten Benutzung bleibt er noch stecken
PAD_BOT = 150000                 # … beim Bot, der sich alle ein, zwei Minuten bewegt
pad_fehler = ""
w_vor = False                    # Run-Laufschritt: abwechselnd vor/zurück
neustarts = 0                    # GTA hintereinander neu gestartet (zurück auf 0 nach einem Run)
_nacht_offen = False             # Lüfter/Licht beim ersten Schritt umstellen (Module\nightmode.py)
pausiert = False                 # Esc 1 s gehalten: Timer stehen, Maus/Tastatur frei
_rest_run = 0.0                  # ms bis zum nächsten Run beim Pausieren (0 = Run war mittendrin)

# Allgemeines AFK (1.4.0, Wunsch 26.12.): nur online bleiben, keine Runs – geht ohne GTA+
nur_afk = False
afk_seit = 0.0                   # time.time() beim Start (0 = läuft nicht)
afk_ende = 0.0                   # time.time(), wann Schluss ist (0 = ohne Ende)
afk_bewegungen = 0
AFK_DAUER = (0, 1, 2, 4, 8)      # Stunden zur Auswahl, 0 = ohne Ende
try:
    afk_stunden = int(ini.lesen(INI, "AFK", "Stunden", "0"))
except ValueError:
    afk_stunden = 0
if afk_stunden not in AFK_DAUER:
    afk_stunden = 0
afk_gta_zu = ini.lesen(INI, "AFK", "GtaZu", "0") == "1"      # nach der Dauer GTA schließen
_afk_online = 0.0                # seit wann er (wieder) online ist
AFK_STABIL = 600000              # ms: so lange gut gelaufen -> die Neustart-Versuche zählen von vorn

_lock = threading.RLock()        # Run und Anti-AFK nicht gleichzeitig beginnen
_nacht_lock = threading.Lock()


def aktiv() -> bool:
    return gestartet or hochfahren


def afk_laeuft() -> bool:
    """AFK-Cashflow – nicht „Einmal einsammeln“, die Knöpfe von Hand oder eine Pause (da sitzt du ja am PC)."""
    return aktiv() and not einmal and not pausiert


def _gta() -> int:
    return winapi.gta_fenster()


def wo() -> str:
    """Wo GTA beim AFK ist: "unsichtbar" | "fenster" (klein an deinem Platz) | "vorne" (Tastatur: kommt für die Tasten kurz)."""
    return "vorne" if modus != "controller" else "fenster" if sichtbar else "unsichtbar"


def klein() -> bool:
    """AFK im kleinen Fenster mit 60 FPS? Wer GTA sehen will, bekommt es immer klein."""
    return fenster_beim_afk or wo() == "fenster"


def sichtbar_setzen(an: bool) -> None:
    global sichtbar
    sichtbar = bool(an)
    paths.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "Sichtbar", "1" if sichtbar else "0")


def gta_weg() -> bool:
    """1.4.9 (Wunsch 27.12.: „click and go, GTA soll direkt weg sein“): GTA sofort unsichtbar neben den Bildschirm."""
    h = _gta()
    if not h or wo() != "unsichtbar":
        return False
    if winapi.vordergrund() == h:
        winapi.gta_passiv(0)
    return winapi.parken(h, offen=not winapi.minimiert(h))


# ==============================================================================
# STEUERUNG
# ==============================================================================

def start(nur_einmal: bool = False, nur: str = "", ohne_runs: bool = False) -> bool:
    """Fall 1: GTA läuft -> nur Cashflow. Fall 2: GTA ist zu -> erst GTA bis in eine Lobby (nur AFK).
    nur_einmal: ein Run, dann frei (GTA muss laufen).
    nur ("personal" | "safes", Knöpfe von Hand): nur diesen Teil, SOFORT (ohne auf den Cooldown zu warten), dann frei.
    Personal merkt die Zeit nur, wenn der Cooldown wirklich um war (sonst lehnt GTA ab); Safes merken nie eine Zeit.
    ohne_runs: allgemeines AFK – nur bewegen, nichts einsammeln (braucht kein GTA+)."""
    global mit_gta_start, status, neustarts, _nacht_offen, einmal, manuell, _manuell_faellig, raeumt_auf
    global nur_afk, afk_seit, afk_ende, afk_bewegungen
    if aktiv():
        return True
    neustarts = 0
    nur_afk, afk_bewegungen = ohne_runs, 0
    afk_seit = time.time() if ohne_runs else 0.0
    afk_ende = afk_seit + afk_stunden * 3600 if ohne_runs and afk_stunden else 0.0
    manuell = nur if nur in ("personal", "safes") else ""
    einmal = nur_einmal or bool(manuell)
    rest = bis_cooldown_um()
    _manuell_faellig = rest is None or rest <= 1000
    if einmal and not _gta():
        status = "kein_gta"
        einmal = False
        return False
    if not gta.gta_da():
        mit_gta_start = True
        ok = kaltstart()
    elif not _gta():                     # Prozess da, Fenster noch nicht -> nichts anfassen
        status = "kein_gta"
        return False
    else:
        mit_gta_start = False
        if not einmal:
            raeumt_auf = True   # bis „gestartet“ gilt, sonst holt der Hub GTA gleich wieder ins Bild
            gta_weg()                    # vor allem anderen: Der Controller braucht evtl. ein paar Sekunden
        try:
            ok = loslegen(1)             # erster Run, sobald der Cooldown um ist (unbekannt: sofort)
        finally:
            raeumt_auf = False
    if ok:
        _nacht_offen = True
        if afk_ende:
            timer.starten("AFK-Ende", afk_stunden * 3600000, _afk_schluss)
    return ok


def afk_einstellen(stunden: int | None = None, gta_zu: bool | None = None) -> None:
    global afk_stunden, afk_gta_zu
    if stunden is not None:
        afk_stunden = stunden if stunden in AFK_DAUER else 0
        ini.schreiben(INI, "AFK", "Stunden", str(afk_stunden))
    if gta_zu is not None:
        afk_gta_zu = bool(gta_zu)
        ini.schreiben(INI, "AFK", "GtaZu", "1" if afk_gta_zu else "0")


def _afk_schluss() -> None:
    """Die gewählte Zeit ist um."""
    if not (aktiv() and nur_afk):
        return
    protokoll(f"AFK: {afk_stunden} h sind um – Schluss" + (", GTA geht zu" if afk_gta_zu else ""))
    stopp()
    if afk_gta_zu:
        from Module import gtastart
        gtastart.schliessen()


def _sperren(leise: bool = False) -> None:
    """Tastatur-Modus: keine echte Eingabe kommt an – beim GTA-Start und während Run/Anti-AFK,
    dazwischen frei (Wunsch 12.12.). Esc 1 s halten = esc_abbruch() (Wunsch 20.12.: abbrechen, nie pausieren)."""
    if modus == "tastatur":
        hotkeys.kuerzel.sperren("cashflow", esc_abbruch, leise)


def _nach_eingaben() -> None:
    """Run/Anti-AFK fertig (Tastatur): Sperre weg, GTA minimiert (wie Raustabben) – der Fokus geht zurück
    ans Fenster von vorher, sonst an den Desktop. GTA läuft weiter, im Hintergrund stumm. 1.1.62
    (Wunsch 22.12.): auch im Fenstermodus (gtafenster) – GTA ist nur zu sehen, solange Tasten kommen.
    Pausiert oder gestoppt: GTA bleibt, wie es ist (dann gehört es dir)."""
    global _vorher
    zurueck, _vorher = _vorher, 0
    hotkeys.kuerzel.entsperren("cashflow", leise=True)
    if gestartet and not pausiert and not hochfahren and not einmal and vorne_bleiben():
        return                           # Anti-AFK über 90 s: GTA bleibt vorne und behält den Fokus
    if gestartet and not pausiert and not hochfahren and not einmal:   # Einmal: GTA bleibt vorne (deins)
        winapi.gta_wegpacken(zurueck)


def esc_abbruch() -> None:
    """Wunsch 20.12.: Esc 1 s gehalten = Cashflow ganz normal abbrechen (wie „Stopp“) – nie mehr pausieren.
    Esc drückt man nur, wenn etwas schiefläuft; ein halb angehaltener Cashflow störte nur (Chat weg …)."""
    if not aktiv():
        return
    protokoll("Cashflow: Esc gehalten – abgebrochen")
    stopp()
    try:
        import winsound
        winsound.Beep(880, 110)          # Ton runter = abgebrochen (GTA ist vorne, kein Fenster)
        winsound.Beep(587, 180)
    except Exception:
        pass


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
        _rest_run = 0.0 if sequenz_aktiv else max(0.0, naechster_lauf - clock.jetzt())
        if sequenz_aktiv:
            abbruch = True               # Rest erledigt der laufende Durchgang (Menüs zu)
        naechster_lauf = naechster_afk = 0.0
    hotkeys.kuerzel.entsperren("cashflow")
    protokoll("AFK pausiert" if nur_afk else "Cashflow pausiert" + (" (Run abgebrochen, kommt nach dem Fortsetzen gleich)" if not _rest_run
                                     else f", nächster Run {round(_rest_run / 60000)} min nach dem Fortsetzen"))
    try:
        import winsound
        winsound.Beep(990, 120)          # Ton runter = pausiert (GTA ist vorne, kein Fenster)
        winsound.Beep(660, 160)
    except Exception:
        pass


def fortsetzen() -> bool:
    """Im Hub "Fortsetzen": Restzeit läuft weiter (gesperrt wird erst wieder beim Run/Anti-AFK)."""
    global pausiert, naechster_lauf, warte_dauer
    with _lock:
        if not pausiert or not gestartet or sequenz_aktiv:   # abgebrochener Run räumt noch auf
            return False
        pausiert = False
        rest = _rest_run or 1            # Run war mittendrin -> sofort (wie beim Start)
        naechster_lauf = clock.jetzt() + rest
        if not _rest_run:
            warte_dauer = rest
        if nur_afk:
            naechster_lauf = 0.0
        else:
            timer.starten("Cashflow-Run", rest, durchgang)
        plan_anti_afk()
    protokoll("AFK fortgesetzt" if nur_afk else "Cashflow fortgesetzt")
    return True


def _beendet() -> None:
    """Cashflow läuft nicht mehr: Sperre weg, Lüfter/Licht zurück."""
    global _nacht_offen
    hotkeys.kuerzel.entsperren("cashflow")
    _nacht_offen = False
    from Module import nightmode
    nightmode.aus_im_hintergrund("afk" if nur_afk else "cashflow")


def _nacht_pruefen() -> None:
    """Beim ersten Schritt (im Thread des Schritts – FanControl braucht ein paar Sekunden)."""
    global _nacht_offen
    with _nacht_lock:
        if not _nacht_offen:
            return
        _nacht_offen = False
    from Module import nightmode
    nightmode.an("afk" if nur_afk else "cashflow")


def _utc_text(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_zeit(text: str) -> float:
    try:
        return datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        return 0.0


def letzter_laden() -> float:
    """Wann (UTC) zuletzt eingesammelt wurde – je Steam-Konto (Cooldown hängt am Charakter), ohne
    erkanntes Konto der Wert unter [Cashflow]. 0 = unbekannt."""
    global letzter_lauf, _letzter_geladen
    from Module import accounts
    text = accounts.letzter_run_utc()
    if text is None:
        text = ini.lesen(INI, "Cashflow", "LetzterRunUTC", "")
    letzter_lauf = _utc_zeit(text)
    _letzter_geladen = True
    return letzter_lauf


def _letzter_merken(t: float) -> None:
    """Run fertig: Zeit (UTC) merken – beim Konto, sonst unter [Cashflow]."""
    from Module import accounts
    text = _utc_text(t)
    if not accounts.run_gezaehlt(text):                  # zählt auch die Runs je Konto (Reiter Konten)
        paths.daten_anlegen()
        ini.schreiben(INI, "Cashflow", "LetzterRunUTC", text)


def bis_cooldown_um() -> float:
    """ms, bis 50 min seit dem letzten Einsammeln um sind (0 = schon um). None = unbekannt."""
    t = letzter_laden()
    if not t:
        return None
    return min(INTERVALL, max(0.0, INTERVALL - (time.time() - t) * 1000))   # Uhr verstellt: höchstens 50 min


def loslegen(mindestens: float) -> bool:
    """Erster Run frühestens nach mindestens ms – und erst, wenn 50 min seit dem letzten Einsammeln um
    sind (UTC, je Konto; die Zeit läuft auch, wenn du nicht spielst). Nichts gemerkt: gleich (12.12.)."""
    global skip_wartet, gestartet, status, naechster_lauf, warte_dauer, _los_um
    if modus == "controller":
        if not pad_verbinden():
            return False
        steamhold.festhalten("cashflow", False)
    if nur_afk:
        return _loslegen_afk()
    rest = bis_cooldown_um()
    erster_run_in = mindestens if manuell else max(mindestens, rest or 0)
    if manuell:
        protokoll(f"Cashflow: von Hand – nur {'Personal bestellen' if manuell == 'personal' else 'Safes leeren'}")
    elif rest is not None:
        protokoll(f"Cashflow: zuletzt eingesammelt {_utc_text(letzter_lauf)} -> "
                  + ("Cooldown schon um" if rest <= 1 else f"noch {round(rest / 60000)} min Cooldown"))
    skip_wartet = erster_run_in > mindestens
    _los_um = clock.jetzt()
    gestartet = True
    status = "bereit"
    hotkeys.kuerzel.entsperren("cashflow")    # nach dem GTA-Start: bis zum ersten Run frei (12.12.)
    if not einmal:
        erinnerung_aus()                     # AFK sammelt selbst – keine Erinnerung nötig
        gta_weg()
        if klein():
            _fenster_rein_starten()          # GTA ins Fenster auf den 2. Monitor (der erste Run wartet)
        plan_anti_afk()
        if mit_gta_start and skip_wartet and modus == "tastatur" and not fenster_aktiv and not vorne_bleiben() \
                and not winapi.gta_aktiv():
            winapi.gta_wegpacken()           # bis zum ersten Run nicht im Weg (steht sonst offen da)
    naechster_lauf = clock.jetzt() + erster_run_in
    warte_dauer = erster_run_in
    timer.starten("Cashflow-Run", erster_run_in, durchgang)
    wann = f"{round(erster_run_in / 60000)} min" if erster_run_in >= 60000 else f"{round(erster_run_in / 1000)} s"
    protokoll(f"Cashflow gestartet ({modus}{', einmal' if einmal else ', AFK'}"
              f"{', Fenster' if not einmal and klein() else ''}"
              f"{', nach GTA-Start' if mit_gta_start else ''}), erster Run in {wann}"
              f"  [GTA {'hat Fokus' if winapi.gta_aktiv() else 'im Hintergrund'}]")
    return True


def _loslegen_afk() -> bool:
    """Allgemeines AFK: keine Runs, nur die Bewegung gegen den AFK-Kick."""
    global gestartet, status, skip_wartet, naechster_lauf, _afk_online
    skip_wartet, naechster_lauf, _afk_online = False, 0.0, clock.jetzt()
    gestartet, status = True, "afk"
    hotkeys.kuerzel.entsperren("cashflow")
    gta_weg()
    if klein():
        _fenster_rein_starten()
    plan_anti_afk()
    if modus == "tastatur" and not fenster_aktiv and not vorne_bleiben() and not winapi.gta_aktiv():
        winapi.gta_wegpacken()
    protokoll(f"AFK gestartet ({'Hintergrundmodus' if modus == 'controller' else 'Tastatur'}, "
              f"{f'{afk_stunden} h' if afk_ende else 'ohne Ende'}{', nach GTA-Start' if mit_gta_start else ''})")
    return True


def vorne_bleiben() -> bool:
    """Anti-AFK-Abstand über 90 s (nur Tastatur): GTA darf nicht in den Hintergrund."""
    return modus == "tastatur" and afk_abstand * 1000 > AFK_GRENZE


def afk_text(s: int = -1) -> str:
    s = afk_abstand if s < 0 else s
    if not s:
        return ue("30–45 s") if modus == "controller" else ue("45–75 s")
    return f"{s // 60}:{s % 60:02d} min"


def afk_setzen(s: int) -> None:
    """Dropdown „Anti-AFK“. Läuft AFK schon, gilt der neue Abstand ab sofort."""
    global afk_abstand
    afk_abstand = s if s in AFK_STUFEN else 0
    paths.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "AntiAFK", str(afk_abstand))
    protokoll(f"Cashflow: Anti-AFK alle {afk_text()}" + (" – GTA bleibt vorne" if vorne_bleiben() else ""))
    if gestartet and not einmal and not pausiert and not hochfahren:
        plan_anti_afk()


def fenster_setzen(an: bool) -> None:
    global fenster_beim_afk, _KLEIN_GEWAEHLT
    fenster_beim_afk, _KLEIN_GEWAEHLT = an, True
    paths.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "FensterAFK", "1" if an else "0")


# --- Erinnerung „wieder fällig“ (Einmal einsammeln / selbst gemacht) ----------------------------------

def erinnerung_stellen(wann: float) -> None:
    """Um wann (time.time()) melden, dass wieder eingesammelt werden kann – Tray-Nachricht + Geld-Sound."""
    global erinnerung
    erinnerung = wann
    paths.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "ErinnerungUTC", _utc_text(wann))
    timer.starten("Cashflow-Erinnerung", max(0.0, (wann - time.time()) * 1000), _erinnern)
    protokoll(f"Cashflow: Erinnerung um {time.strftime('%H:%M', time.localtime(wann))}")


def erinnerung_aus() -> None:
    global erinnerung
    if erinnerung or ini.lesen(INI, "Cashflow", "ErinnerungUTC", ""):
        ini.schreiben(INI, "Cashflow", "ErinnerungUTC", "")
    erinnerung = 0.0
    timer.stoppen("Cashflow-Erinnerung")


def erinnerung_laden() -> None:
    """Beim Hub-Start: gestellte Erinnerung wieder aufnehmen (schon vorbei = still verwerfen)."""
    t = _utc_zeit(ini.lesen(INI, "Cashflow", "ErinnerungUTC", ""))
    if t > time.time():
        erinnerung_stellen(t)
    elif t:
        erinnerung_aus()


def _erinnern() -> None:
    global erinnerung
    erinnerung = 0.0
    ini.schreiben(INI, "Cashflow", "ErinnerungUTC", "")
    if aktiv():                          # AFK läuft schon und sammelt selbst
        return
    from Lib import signals
    protokoll("Cashflow: Erinnerung – wieder fällig")
    signals.meldung(ue("💸 Cashflow ist fällig"), ue("Die {1} Minuten sind um, dein Personal kann wieder los.",
                                                    INTERVALL // 60000))
    try:
        from Lib import sounds
        sounds.geld()
    except Exception as e:
        protokoll(f"Cashflow: Sound ging nicht ({e!r})")
    signals.aktualisieren()


def selbst_gemacht() -> None:
    """„Selbst gemacht“: nur die Zeit merken (wie nach einem Run) und die Erinnerung stellen."""
    global letzter_lauf, letzter_mit_safe
    letzter_lauf, letzter_mit_safe = time.time(), False
    _letzter_merken(letzter_lauf)
    protokoll("Cashflow: selbst eingesammelt – Zeit gemerkt")
    erinnerung_stellen(letzter_lauf + INTERVALL / 1000)


def einmal_fertig() -> None:
    """Einmal-Run ist durch: alles freigeben, Erinnerung auf „wieder fällig“ stellen."""
    global gestartet, einmal, naechster_lauf, naechster_afk, manuell
    timer.stoppen("Cashflow-Run")
    timer.stoppen("Cashflow-AFK")
    war, manuell = manuell, ""
    gestartet, einmal = False, False
    naechster_lauf = naechster_afk = 0.0
    pad_trennen()
    _beendet()
    if letzter_lauf and war != "safes":
        erinnerung_stellen(letzter_lauf + INTERVALL / 1000)
    protokoll("Cashflow: " + ({"personal": "Personal bestellt", "safes": "Safes geleert"}.get(war)
                               or "einmal eingesammelt") + " – frei")
    signale_aktualisieren()


def _fenster_rein_starten() -> None:
    global fenster_aktiv
    from Module import gtawindow
    if not (gtawindow.ziel() or winapi.geparkt(_gta())) or gtawindow.verschoben():
        return                               # verschoben: kam beim GTA-Start schon klein an seinen Platz
    fenster_aktiv = True                     # sofort: ein Run/Anti-AFK wartet, bis das Fenster steht
    threading.Thread(target=_fenster_rein, name="GTA-Fenster", daemon=True).start()


def _fenster_rein() -> None:
    """Cashflow-/AFK-Start: GTA in den Fenstermodus auf den 2. Monitor (Wunsch 12.12.). Seit 1.4.4 auch im
    Hintergrundmodus – über den Controller, ohne Sperre und ohne GTA nach vorne zu holen."""
    global fenster_aktiv
    from Module import gtawindow
    if modus == "controller":
        try:
            _fenster_hinten(lambda: gtawindow.einrichten(lambda: gestartet and not pausiert, pad))
        except Exception as e:
            protokoll(f"Cashflow: GTA-Fenster nicht eingerichtet ({e!r})")
        finally:
            fenster_aktiv = False
        return
    try:
        _sperren(leise=True)
        if gestartet and not pausiert and focus_gta():
            winapi.eingaben_sperren(True)
            gtawindow.einrichten(lambda: gestartet and not pausiert)
    except Exception as e:
        protokoll(f"Cashflow: GTA-Fenster nicht eingerichtet ({e!r})")
    finally:
        winapi.eingaben_sperren(False)
        fenster_aktiv = False
        _nach_eingaben()


def _fenster_hinten(tun) -> None:
    """Hintergrundmodus: GTA im Hintergrund umstellen. War es minimiert, kommt es solange ohne Fokus hinter alle Fenster
    (minimiert zeichnet es nichts, dann liest der Hub das Menü nicht) und verschwindet danach wieder."""
    if not pad:
        return
    steamhold.festhalten("fenster")
    war_klein = _hinten_zeigen()
    uebergeben()
    try:
        tun()
    finally:
        try:
            pad.reset()
        except Exception:
            pass
        steamhold.loslassen("fenster")
        if war_klein:
            clock.schlafen(500)               # das Verschieben läuft asynchron
            winapi.gta_wegpacken()


vor_rueckweg = lambda: None                  # vom Hub gesetzt: channel.nach_afk_warten


def _stopp_anzeigen(phase: str) -> None:
    """Neuer Abschnitt beim Stoppen ("" = fertig)."""
    global stopp_phase, stopp_seit, stopp_ergebnis
    if phase and not stopp_phase:
        stopp_seit, stopp_ergebnis = clock.jetzt(), ("", 0.0)
    if phase != stopp_phase:
        stopp_phase = phase
        signale_aktualisieren()


def stoppt() -> bool:
    """Gestoppt, aber GTA geht noch vom kleinen 60-FPS-Fenster zurück ins Vollbild?"""
    return bool(stopp_phase) and not aktiv()


def stopp_anteil() -> float:
    """0–97 %, nach Zeit – wird für jedes Bild des Balkens gefragt, muss also billig sein."""
    if not stopp_phase or stopp_phase == "monitor":
        return 0.0
    return max(1.0, min(97.0, (clock.jetzt() - stopp_seit) * 100 / stopp_dauer))


def stopp_info():
    """-> (was gerade passiert, Prozent, Rest als Text) oder None"""
    if not stoppt():
        return None
    ph = stopp_phase
    was = ue({"taste": "Der letzte Tastendruck läuft noch", "monitor": "Wartet, bis dein Hauptmonitor wieder an ist",
              "chat": "GTA wird gleich zurückgestellt"}.get(ph, "GTA geht zurück ins Vollbild"))
    if ph == "monitor":
        return was, 0, ""
    rest = stopp_dauer - (clock.jetzt() - stopp_seit)
    return was, stopp_anteil(), \
        ue("noch etwa {1} s", max(1, round(rest / 1000))) if rest > 1500 else ue("gleich fertig")


def _fenster_zurueck() -> None:
    global raeumt_auf, stopp_ergebnis
    ok = None                                # bleibt None, wenn GTA nur an seinen Platz kam oder nichts zu tun war
    try:
        ok = _zurueckstellen()
    finally:
        raeumt_auf = False
        if ok is not None and not aktiv():
            stopp_ergebnis = ("ok" if ok else "fehler", time.time())
        _stopp_anzeigen("")


def _zurueckstellen():
    """Cashflow gestoppt: GTA zurück an seinen Platz bzw. ins randlose Vollbild. Wartet, bis ein
    laufender Run/Anti-AFK/Fenster-Einrichten fertig ist. Eigene Sperre (Esc 1 s = abbrechen).
    -> True/False = Umstellen ins Vollbild hat geklappt oder nicht, None = es gab nichts umzustellen"""
    global _vorher, stopp_seit
    from Module import gtawindow
    ende = clock.jetzt() + 60000
    while (sequenz_aktiv or afk_aktiv or fenster_aktiv) and clock.jetzt() < ende:
        clock.schlafen(200)
    voll = gtawindow.umgestellt
    _stopp_anzeigen(stopp_phase if voll else "")
    # 1.1.63: Monitore aus -> das Umstellen ins Vollbild ginge schief (falsche Auflösung). Warten, bis sie wieder da sind.
    if gtawindow.verschoben() and not gtawindow.haupt_da():
        protokoll("Cashflow: Hauptmonitor ist aus – GTA geht zurück ins Vollbild, sobald er wieder an ist")
        _stopp_anzeigen("monitor" if voll else "")
        while not aktiv() and gtawindow.verschoben() and not gtawindow.haupt_da():
            clock.schlafen(2000)
        clock.schlafen(3000)                  # Windows ordnet die Fenster danach noch neu an
        stopp_seit = clock.jetzt()       # die Wartezeit zählt nicht zur Dauer
    if not aktiv() and gtawindow.verschoben():
        _stopp_anzeigen("chat" if voll else "")
        vor_rueckweg()                       # Chat startet zuerst, sonst nähme er GTA gleich danach den Fokus
    if aktiv() or not gtawindow.verschoben():
        return None                          # schon wieder gestartet / GTA weg
    voll, ok = gtawindow.umgestellt, []
    _stopp_anzeigen("vollbild" if voll else "")
    if modus == "controller":
        try:
            if pad_verbinden():
                _fenster_hinten(lambda: ok.append(gtawindow.zuruecksetzen(lambda: not aktiv(), pad)))
        except Exception as e:
            protokoll(f"Cashflow: GTA-Fenster nicht zurückgesetzt ({e!r})")
        return _stopp_fertig(voll, any(ok))
    hotkeys.kuerzel.sperren("gtafenster", lambda: setattr(gtawindow, "abbruch", True))
    try:
        if focus_gta():
            winapi.eingaben_sperren(True)
            ok.append(gtawindow.zuruecksetzen(lambda: not aktiv()))
    except Exception as e:
        protokoll(f"Cashflow: GTA-Fenster nicht zurückgesetzt ({e!r})")
    finally:
        winapi.eingaben_sperren(False)
        hotkeys.kuerzel.entsperren("gtafenster")
        _vorher = 0
        signale_aktualisieren()
    return _stopp_fertig(voll, any(ok))


def _stopp_fertig(voll: bool, ok: bool):
    """Dauer merken, damit der Balken beim nächsten Mal passt (nur ganze Rückwege ins Vollbild)."""
    global stopp_dauer
    if not voll:
        return None
    if ok:
        stopp_dauer = min(120000, max(5000, int(clock.jetzt() - stopp_seit)))
        paths.daten_anlegen()
        ini.schreiben(INI, "Cashflow", "StoppMs", str(stopp_dauer))
    return ok


def signale_aktualisieren() -> None:
    try:
        from Lib import signals
        signals.aktualisieren()
    except Exception:
        pass


def kaltstart(laeuft_schon: bool = False) -> bool:
    global hochfahren, start_beginn, start_fehler, status
    from Module import gtastart
    if gtastart.laeuft:                  # alter Start wird gerade noch beendet
        return False
    hochfahren = True
    start_beginn = clock.jetzt()
    start_fehler = ""
    gtastart.stufen_reset()
    status = "gta_start"                 # keine Dauersperre mehr: gtastart sperrt nur, solange es Tasten drückt
    threading.Thread(target=_gta_hochfahren, args=(laeuft_schon,), name="GTA-Start", daemon=True).start()
    return True


def _gta_hochfahren(laeuft_schon: bool = False) -> None:
    """Eigener Thread: blockiert, bis GTA online ist (oder aufgibt). GTA lädt im Hintergrund; im Tastatur-Modus kommt
    es nur für die Tasten kurz nach vorne. Controller: VOR dem GTA-Start einstecken.
    laeuft_schon: GTA ist offen, nur nicht mehr online -> erst ohne Neustart versuchen."""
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
    # 25.12.: GTA lädt im Hintergrund, bei „Fenster“ gleich klein mit 60 FPS an deinem Platz (kein Umstellen danach)
    ok = gtastart.ausfuehren(arenagrind.launcher(), p, als_fenster=klein(), unsichtbar=wo() == "unsichtbar",
                             bei_esc=esc_abbruch, laeuft_schon=laeuft_schon)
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


def _gta_neu_starten(nochmal: bool = False, laeuft_schon: bool = False) -> None:
    """GTA ist unterwegs weg (abgestürzt, geschlossen) -> neu hochfahren, dann normal weiter. laeuft_schon: GTA ist noch
    offen, aber aus GTA Online geflogen -> zurück in eine Einladungssitzung.
    Nach NEUSTARTS_MAX Versuchen hintereinander ohne Run dazwischen: aufgeben."""
    global gestartet, mit_gta_start, neustarts, hochfahren
    if (hochfahren and not nochmal) or not aktiv():
        return
    if neustarts >= NEUSTARTS_MAX:
        protokoll(f"Cashflow: GTA {NEUSTARTS_MAX}x hintereinander neu gestartet – gebe auf")
        stopp()
        return
    neustarts += 1
    protokoll(f"Cashflow: {'nicht mehr in GTA Online -> zurück' if laeuft_schon else 'GTA ist weg -> neu starten'} "
              f"({neustarts}/{NEUSTARTS_MAX})")
    timer.stoppen("Cashflow-Run")
    timer.stoppen("Cashflow-AFK")
    gestartet = False
    hochfahren = False
    mit_gta_start = True
    if not kaltstart(laeuft_schon):      # alter Start hängt noch -> nichts mehr offen lassen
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
    global hochfahren, status, gestartet, naechster_lauf, naechster_afk, abbruch, pausiert, einmal, manuell, stopp_ergebnis, raeumt_auf
    from Module import gtastart
    stopp_ergebnis = ("", 0.0)
    pausiert = False
    einmal, manuell = False, ""
    if aktiv():
        protokoll("Cashflow gestoppt" + (" (während GTA-Start)" if hochfahren else ""))
    if hochfahren:
        hochfahren = False
        timer.stoppen("AFK-Ende")
        gtastart.abbruch = True          # Start-Thread bricht bei der nächsten Pause ab
        status = "gestoppt"
        _beendet()
        return
    timer.stoppen("Cashflow-Run")
    timer.stoppen("Cashflow-AFK")
    timer.stoppen("AFK-Ende")
    from Module import gtawindow
    zurueck = fenster_aktiv or gtawindow.verschoben()
    if zurueck:                          # vor gestartet = False: sonst holt der Hub GTA schon vor dem Zurückstellen ins Bild
        raeumt_auf = True
    voll = zurueck and (gtawindow.umgestellt or gtawindow.laeuft == "rein")      # nur dann dauert es und nur dann zeigt der Hub es
    _stopp_anzeigen("" if not voll else "taste" if sequenz_aktiv or afk_aktiv or fenster_aktiv else "chat")
    gestartet = False
    naechster_lauf = naechster_afk = 0.0
    if sequenz_aktiv:
        abbruch = True                   # Rest erledigt der laufende Durchgang
    else:
        status = "gestoppt"
        if not afk_aktiv:                # sonst trennt die Anti-AFK-Bewegung selbst
            pad_trennen()
    _beendet()
    if zurueck:
        threading.Thread(target=_fenster_zurueck, name="GTA-Fenster zurück", daemon=True).start()


def set_modus(m: str) -> bool:
    global modus, fenster_beim_afk
    from Module import gtawindow
    if aktiv() or gtawindow.laeuft:         # GTA geht gerade ins Fenster/zurück: Den Controller nicht wegnehmen
        return False
    modus = m
    paths.daten_anlegen()
    ini.schreiben(INI, "Cashflow", "Modus", m)
    if not _KLEIN_GEWAEHLT:
        fenster_beim_afk = m == "controller"     # Strom sparen gehört dort von Anfang an dazu
    protokoll(f"Cashflow-Modus: {m}")
    if m == "tastatur":
        pad_trennen(True)
    return True


# ==============================================================================
# HAUPTSEQUENZ
# ==============================================================================

def _schritte(id_: str = "cashflow.run") -> list:
    """Die Folge als einzelne Tastendrücke (Taste, Halten, Pause) – Zeiten aus Lib\\timings.py (Seite Wartezeiten,
    Satz passend zu GTAs FPS). Jedes Enter, das wirklich etwas BESTELLT, hat seine eigene Pause
    (Hangar/Lager/Agent); das kurze "w" tippt Vorwärtslaufen an (gegen AFK). Taste "" = nur warten."""
    return [(name, halten, pause) for name, n, halten, pause in timings.folge(id_) for _ in range(n)]


schritt_hinweis = ("", 0.0)       # „Lager 2 (3/8) · übersprungen“ – bleibt kurz stehen, auch wenn es schon weitergeht
HINWEIS_MS = 1500


def _phase(text: str) -> None:
    global schritt_phase
    schritt_phase = text


def _abspielen(schritte: list, phase: str = "") -> None:
    if phase:
        _phase(phase)
    for name, halten, pause in schritte:
        if name:
            taste(name, halten, pause)
        else:
            warte(pause)


SAFE_ENTER_MIN = 3000            # Enter mit so langer Pause = hier wird ein Safe geleert
BESTELL_ENTER_MIN = 2000         # Personal: Enter mit so langer Pause = hier wird bestellt (Menü-Enter haben 1500)


# 1.1.63 (Wunsch 22.12.: „Cashflow sollte auch gehen, wenn beide Monitore aus sind“): Am DisplayPort meldet Windows
# ausgeschaltete Monitore oft ganz ab. Dann kann GTAs Bild fehlen, schwarz sein oder stehen bleiben – und ein stehendes
# Bild sähe aus wie „Runter nicht angekommen“ (der Hub drückte doppelt und landete im falschen Eintrag). Darum prüft er
# vor jedem Run, ob das Bild lebt. Wenn nicht: nichts lesen, nur die Tasten mit den vollen Wartezeiten.
BILD_PRUEFEN = 1500              # ms: so lange darf es dauern, bis sich in GTAs Bild etwas ändert
_blind = False                   # dieser Run läuft ohne Bild
FOKUS_NOCHMAL = 60000            # ms: Run kam nicht los, weil GTA nicht nach vorne kam -> dann nochmal
FOKUS_VERSUCHE = 3
AFK_NOCHMAL = 5000               # ms: dasselbe bei Anti-AFK (sonst wirft GTA nach ~90 s raus)
_fokus_fehl = 0
_afk_fehl = 0
_monitore = None                 # zuletzt gesehene Monitore (fürs Protokoll und den Fensterplatz)


def _gta_bild(h):
    return vision.fenster(h) if h and not _blind else None


def _bild_lebt() -> bool:
    """Ändert sich GTAs Bild? Meist nach zwei Aufnahmen klar. Fehlt es, ist es schwarz oder steht es -> False."""
    h = _gta()
    erst, ende = None, clock.jetzt() + BILD_PRUEFEN
    while not abbruch:
        b = vision.fenster(h) if h else None
        if b is not None:
            k = b.bgra[::4, ::4, :3]
            if float(k.std()) >= 2.0:
                if erst is not None and (k.shape != erst.shape or bool((k != erst).any())):
                    return True
                if erst is None:
                    erst = k.copy()
        if clock.jetzt() >= ende:
            return False
        clock.schlafen(60)
    return True


def _monitore_pruefen() -> None:
    """Monitore aus-/eingeschaltet? Ins Protokoll – und liegt GTA im Cashflow-Fenster, wieder an seinen Platz
    (Windows schiebt Fenster beim Abmelden eines Monitors woanders hin). GTA darf dabei nicht minimiert sein."""
    global _monitore
    from Module import gtawindow
    jetzt = sorted(gtawindow.monitore())
    if jetzt == _monitore:
        return
    neu, _monitore = _monitore is not None, jetzt
    protokoll("Cashflow: Monitore" + (" geändert" if neu else "") + ": "
              + (", ".join(f"{b}x{hh} bei {x},{y}" for x, y, b, hh, _ in jetzt) or "keiner"))
    if neu:
        gtawindow.nachruecken()


def _personal_pruefen(frisch: bool = False):
    """Vor dem Bestell-Enter (Wunsch 12.12.): steht „… erledigt gerade einen Job.“ unter der Liste?
    frisch = der Text gehört sicher zum neuen Eintrag (Markierung nach Runter sichtbar weiter, oder davor lief die
    volle Menü-Pause) -> einmal „beschäftigt“ reicht. Sonst (Markierung nicht gesehen) zweimal im Abstand lesen.
    -> True beschäftigt, False/None = wie immer bestellen."""
    h = _gta()
    ende = clock.jetzt() + timings.wert("cashflow.sys_lesen")
    vorher = None
    while not abbruch:
        b = _gta_bild(h)
        if b is None:
            return None
        e = ocr.personal(b.bgra)
        if e is False:
            return False                 # frei -> bestellen
        if e is True and (frisch or vorher is True):
            return True                  # beschäftigt (frisch: einmal reicht, sonst zweimal)
        vorher = e
        if clock.jetzt() >= ende:
            return None
        clock.schlafen(200)
    return None


def _personal_abspielen(schritte: list) -> None:
    """Personal: Steht „… erledigt gerade einen Job.“, nicht bestellen, nur cashflow.sys_belegt und weiter."""
    def pruefen(frisch=False):
        e = _personal_pruefen(frisch)
        if e:
            protokoll("Cashflow: Mitarbeiter ist schon auf einem Job – nicht bestellt, weiter")
        return e
    _pruef_abspielen(schritte, BESTELL_ENTER_MIN, pruefen, lambda e: e is True, "cashflow.sys_belegt", "Personal",
                     ue("Personal"), PERSONAL_NAMEN, ue("schon auf einem Job – übersprungen"),
                     fertig=ocr.personal, erledigt=ocr.alle_beschaeftigt,
                     erledigt_text="Alle Mitarbeiter sind gerade beschäftigt")


def _safe_pruefen(vorher):
    """Vor dem Enter eines Safes (Wunsch 12.12.): per Windows-OCR die Beschreibung unter der Liste lesen,
    bis sie zu einem NEUEN Safe gehört (anderer Name als beim vorigen – sonst lädt das Menü noch).
    -> (Name, leer?) oder None = unsicher -> wie immer Enter + volle Wartezeit."""
    h = _gta()
    ende = clock.jetzt() + timings.wert("cashflow.sys_lesen")
    while not abbruch:
        b = _gta_bild(h)
        if b is None:
            return None
        e = ocr.safe(b.bgra)
        if e and (vorher is None or not ocr.gleicher_name(e[0], vorher)):
            return e
        if clock.jetzt() >= ende:
            return None
        clock.schlafen(50)
    return None


NAVI_TASTEN = ("Down", "Up")
MARKIER_TAKT = 30                # so oft schaut der Hub nach Runter, ob die Markierung weiter ist (nur Pixel)


def _markierung(h):
    b = _gta_bild(h)
    return ocr.markierung(b.bgra) if b is not None else None


def _auf_weiter(h, vor, limit: int) -> bool:
    """Nach Runter (Wunsch 13.12.: „ohne Wartezeit“): warten, bis die Markierung sichtbar weiter ist –
    meist nach ein paar Bildern. True = weiter. Markierung nicht erkennbar -> wie bisher limit ms warten."""
    if vor is None:
        warte(limit)
        return False
    ende = clock.jetzt() + limit
    while not abbruch and clock.jetzt() < ende:
        jetzt = _markierung(h)
        if jetzt is not None and abs(jetzt - vor) > 0.015:
            return True
        clock.schlafen(MARKIER_TAKT)
    return False


def _navi_vor(schritte: list, j: int):
    """Index der letzten Hoch/Runter-Taste direkt vor dem Prüf-Enter j (dazwischen nur „w“/Warten) – sonst None."""
    k = j - 1
    while k >= 0 and schritte[k][0] not in NAVI_TASTEN:
        if schritte[k][0] not in ("w", ""):
            return None
        k -= 1
    return k if k >= 0 and j - k <= 3 else None


def _auf_fertig(fertig, limit: float, halten: int = 30) -> bool:
    """Nach Einsammeln/Bestellen (Wunsch 13.12.: „schneller“): statt der vollen Pause lesen, bis GTA es
    erledigt hat („ist leer“ / „erledigt gerade einen Job“), dann cashflow.sys_fertig und weiter.
    Nichts erkannt -> die volle Pause wie bisher. True = erledigt erkannt.
    fertig(bgra) -> True erledigt / False sicher NICHT erledigt (noch „Schicke …“ bzw. Safe voll) / None unsicher.
    Steht nach cashflow.sys_nochmal sicher noch „nicht erledigt“ da, hat GTA das Enter verschluckt -> einmal nachdrücken."""
    h = _gta()
    t0 = clock.jetzt()
    ende = t0 + limit
    takt = timings.wert("cashflow.sys_pruef")
    nochmal_ab = t0 + timings.wert("cashflow.sys_nochmal")
    nachgedrueckt = False
    while not abbruch and clock.jetzt() < ende:
        b = _gta_bild(h)
        try:
            ok = fertig(b.bgra) if b is not None else None
        except Exception:
            ok = None
        if ok is False and not nachgedrueckt and clock.jetzt() >= nochmal_ab:
            protokoll("Cashflow: Enter nicht angekommen – nochmal")
            taste("Enter", halten, 0)
            nachgedrueckt = True
            continue
        if ok is True:
            rest = ende - clock.jetzt()
            warte(min(timings.wert("cashflow.sys_fertig"), max(0, rest)))
            return True
        noch = ende - clock.jetzt()
        if noch <= 0:
            break
        clock.schlafen(min(takt, noch))
    return False


ZU_AUS_APP = 3                   # alles erledigt: aus dem App-Hauptmenü raus – App -> Handy -> zu, +1 Reserve wie in der
                                 # Safe-Folge (die drückt auch eine Rücktaste mehr als nötig)
ERLEDIGT_NOCHMAL = 150           # „alles erledigt“ nicht gelesen -> so lange warten und ein zweites Mal lesen


def _alles_erledigt(pruef) -> bool:
    """Vor dem Enter in „Personal verwalten“ / „Einkünfte … abholen“: steht dort, dass nichts zu tun ist?
    Nur ein sicher gelesener Text zählt – sonst wie immer hinein."""
    h = _gta()
    for v in range(2):
        b = _gta_bild(h)
        if b is None or abbruch:
            return False
        try:
            if pruef(b.bgra):
                return True
        except Exception:
            return False
        if v == 0:
            clock.schlafen(ERLEDIGT_NOCHMAL)
    return False


def _pruef_abspielen(schritte: list, pruef_min: int, pruefen, ueberspringen, kurz_id: str, was: str,
                     titel: str = "", namen: tuple = (), weg: str = "", fertig=None,
                     erledigt=None, erledigt_text: str = "") -> None:
    _Pruefung(schritte, pruef_min, pruefen, ueberspringen, kurz_id, was, titel, namen, weg, fertig, erledigt, erledigt_text).abspielen()


class _Pruefung:
    """Spielt eine Folge ab und liest vor jedem Prüf-Enter (Pause >= pruef_min) per OCR, ob es übersprungen werden kann.
    Schneller (Wunsch 12.12./13.12.): Nach dem Runter davor wartet der Hub nur, bis die Markierung sichtbar
    weiter ist (höchstens cashflow.sys_navi), und liest sofort.
    - überspringen -> kein Enter, nur kurz_id warten, sofort zum nächsten Eintrag
    - sonst / unsicher -> der Rest der alten Wartezeit wird nachgeholt (GTA braucht >= 1,5 s nach Runter, bevor
      Enter ankommt), dann Enter wie immer. Ein voller Safe / freier Mitarbeiter wird nie übersprungen.
    erledigt(bgra) -> True: vor dem Menü-Enter (dem letzten Enter vor dem ersten Prüf-Enter, also in „Personal
    verwalten“ bzw. „Einkünfte … abholen“) gelesen – steht dort „alles erledigt“, geht es gar nicht hinein:
    nur die letzten ZU_AUS_APP Rücktasten der Folge und fertig (Wunsch 13.12.)."""

    def __init__(self, schritte, pruef_min, pruefen, ueberspringen, kurz_id, was, titel, namen, weg, fertig, erledigt, erledigt_text):
        self.schritte, self.pruefen, self.ueberspringen, self.kurz_id, self.was = schritte, pruefen, ueberspringen, kurz_id, was
        self.titel, self.namen, self.weg, self.fertig = titel, namen, weg, fertig
        self.erledigt, self.erledigt_text = erledigt, erledigt_text
        self.pruef_idx = [j for j, (n, _h, pz) in enumerate(schritte) if n == "Enter" and pz >= pruef_min]
        self.menue_idx = max((j for j, (n, _h, _p) in enumerate(schritte) if n == "Enter" and self.pruef_idx and j < self.pruef_idx[0]),
                             default=None)
        k = len(schritte)
        while k > 0 and schritte[k - 1][0] == "BackSpace":
            k -= 1
        self.zu = schritte[k:][-ZU_AUS_APP:]
        self.kurz_bei = {k: j for j in self.pruef_idx if (k := _navi_vor(schritte, j)) is not None}     # Runter -> sein Prüf-Enter
        self.frei_ab = None                              # vorher nimmt GTA das Enter noch nicht an
        self.gespart = 0
        self.gelesen = True                              # OCR geht
        self.frisch_bei = self.kurz_ziel = None

    def abspielen(self) -> None:
        navi = timings.wert("cashflow.sys_navi")
        for i, (name, halten, pause) in enumerate(self.schritte):
            if abbruch:
                return
            self._melden(self._eintrag(i))
            if i == self.menue_idx and self.erledigt is not None and self.gelesen and self.zu and self._alles_erledigt(i):
                break
            if i in self.kurz_bei and self.gelesen and pause > navi:
                self._runter(i, name, halten, pause, navi)
                continue
            pruef = i in self.pruef_idx
            if pruef and self.gelesen and self._uebersprungen(i, pause):
                continue
            if pruef:
                self._melden(f"{self._eintrag(i)} · " + (ue("einsammeln") if self.was == "Safes" else ue("bestellen")))
            if name == "Enter" and self.frei_ab is not None:
                noch, self.frei_ab = self.frei_ab - clock.jetzt(), None      # Rest der alten Wartezeit nach dem Runter nachholen
                if noch > 0:
                    warte(noch)
            if pruef and self.fertig is not None and self.gelesen:
                self._bis_fertig(i, name, halten, pause)
            elif name:
                taste(name, halten, pause)
            else:
                warte(pause)
        if self.gespart:
            protokoll(f"Cashflow: {self.was} {self.gespart / 1000:.0f} s schneller")

    def _eintrag(self, i: int) -> str:
        """Name des Eintrags, auf den Schritt i hinarbeitet"""
        k = sum(1 for j in self.pruef_idx if j < i)
        if k >= len(self.pruef_idx):
            return ue("zurück, Menüs schließen")
        n = ue(self.namen[k]) if k < len(self.namen) else ue("Eintrag {1}", k + 1)
        return f"{n} ({k + 1}/{len(self.pruef_idx)})"

    def _melden(self, text: str) -> None:
        if self.titel:
            _phase(f"{self.titel} · {text}")

    def _sparen(self, ms: float) -> None:
        global lauf_gespart
        self.gespart += ms
        lauf_gespart += ms

    def _alles_erledigt(self, i: int) -> bool:
        """Steht im Menü schon „alles erledigt“? Dann nur noch zurück aus der App."""
        global schritt_nr, schritt_hinweis
        self._melden(ue("Texterkennung liest …"))
        if not _alles_erledigt(self.erledigt):
            return False
        rest = self.schritte[i:]
        self._sparen(max(0, sum(h + pz for _, h, pz in rest) - sum(h + pz for _, h, pz in self.zu)))
        schritt_nr += max(0, len(rest) - len(self.zu))
        protokoll(f"Cashflow: {self.erledigt_text} – {self.was} übersprungen")
        self._melden(f"{ue(self.erledigt_text)} · " + ue("zurück, Menüs schließen"))
        if self.titel:
            schritt_hinweis = (f"↷ {ue(self.erledigt_text)}", clock.jetzt())
        for schritt in self.zu:
            taste(*schritt)
        return True

    def _runter(self, i: int, name: str, halten: float, pause: float, navi: float) -> None:
        """Runter vor einem Prüf-Enter: nicht 1,5 s warten, nur bis die Markierung weiter ist"""
        h = _gta()
        vor = _markierung(h)
        for versuch in range(3):                         # verschluckt (GTA war noch beschäftigt)? -> nochmal
            taste(name, halten, 0)
            gedrueckt = clock.jetzt()
            weiter = _auf_weiter(h, vor, navi)
            if weiter or abbruch or vor is None or versuch == 2:
                break
            jetzt = _markierung(h)
            if jetzt is None or abs(jetzt - vor) > 0.015:
                break
            protokoll("Cashflow: Runter nicht angekommen – nochmal")
        self.kurz_ziel = j = self.kurz_bei[i]
        self.frei_ab = gedrueckt + pause + sum(hh + pz for _, hh, pz in self.schritte[i + 1:j])
        self.frisch_bei = j if weiter else None

    def _uebersprungen(self, i: int, pause: float) -> bool:
        """Eintrag lesen. Ist er leer bzw. unterwegs: kein Enter, gleich weiter -> True"""
        global schritt_nr, schritt_hinweis
        self._melden(f"{self._eintrag(i)} · " + ue("Texterkennung liest …"))
        # frisch: Markierung sichtbar weiter – oder davor lief die volle Pause (Hangar, Lager 1, Agent 1)
        e = self.pruefen(self.kurz_ziel != i or self.frisch_bei == i)
        self.frisch_bei = self.kurz_ziel = None
        if self.ueberspringen(e):
            schritt_nr += 1
            kurz = timings.wert(self.kurz_id)
            self._sparen(max(0, pause - kurz) + max(0, (self.frei_ab or 0) - clock.jetzt()))
            self._melden(f"{self._eintrag(i)} · {self.weg}")
            if self.titel:
                schritt_hinweis = (f"↷ {self._eintrag(i)} · {self.weg}", clock.jetzt())
            self.frei_ab = None
            if kurz:
                warte(kurz)
            return True
        if e is None and not abbruch:
            protokoll(f"Cashflow: {self.was} nicht gelesen – wie immer" + (f" (OCR: {ocr.letzter_text[:160]})" if ocr.letzter_text else ""))
            self.gelesen = ocr.geht()                    # OCR geht gar nicht -> für den Rest nicht weiter versuchen
        return False

    def _bis_fertig(self, i: int, name: str, halten: float, pause: float) -> None:
        """Einsammeln/bestellen – dann nur warten, bis es erledigt ist"""
        taste(name, halten, 0)
        self._melden(f"{self._eintrag(i)} · " + ue("wartet bis erledigt …"))
        t0 = clock.jetzt()
        if _auf_fertig(self.fertig, pause, halten):
            self._sparen(max(0, pause - (clock.jetzt() - t0)))


def _safes_abspielen(schritte: list) -> None:
    """Safes: Steht „Dein Tresor (…) ist leer.“, kein Enter, nur cashflow.sys_leer und weiter."""
    stand = {"vorher": None, "jetzt": None, "davor": None}

    def pruefen(frisch=False):
        e = _safe_pruefen(stand["vorher"])
        stand["davor"], stand["jetzt"] = stand["vorher"], (e[0] if e else None)
        if e:
            stand["vorher"] = e[0]
            protokoll(f"Cashflow: Safe {e[0]} ist leer – kein Enter, weiter" if e[1] else f"Cashflow: Safe {e[0]} – einsammeln")
        return e

    def leer(b):
        """Wunsch 20.12.: erst weiter, wenn „Dein Tresor (DIESER Safe) ist leer.“ dasteht – ein noch sichtbares
        „leer“ vom Safe davor zählt nicht. False = sicher noch „Hole … ab“ (dann ggf. Enter nachdrücken)."""
        r = ocr.safe_ergebnis(b)
        if r is None:
            return None
        name, ist_leer, voll = r
        if stand["jetzt"]:
            passt = ocr.gleicher_name(name, stand["jetzt"])
        else:                                    # Name vorher nicht gelesen: nur nicht der Safe davor
            passt = not (stand["davor"] and ocr.gleicher_name(name, stand["davor"]))
        if not passt:
            return None
        if ist_leer:
            return True
        return False if voll else None
    _pruef_abspielen(schritte, SAFE_ENTER_MIN, pruefen, lambda e: bool(e and e[1]), "cashflow.sys_leer", "Safes",
                     ue("Safes"), SAFE_NAMEN, ue("leer – übersprungen"), fertig=leer,
                     erledigt=ocr.keine_einkuenfte, erledigt_text="Keine Einkünfte abzuholen")


def _noch_online() -> bool:
    """Vor jedem AFK-Run (GTA vorne, Menüs zu): Steht GTA wirklich noch in GTA Online? Nachts kann die Verbindung weg
    sein – dann tippte der Run sonst im Story-Modus oder Hauptmenü herum. Esc auf, Titel lesen, mit der Rücktaste zu
    (~1,5 s; zuverlässiger als Esc, das ein schon geschlossenes Menü wieder aufmacht – Nutzer 26.12.).
    Gleich nach dem Start (FRISCH) ohne Menü: Da hast du gerade geklickt bzw. der GTA-Start hat schon nachgesehen.
    Nicht zu erkennen = ja (weiter wie bisher)."""
    def sicht():
        b = vision.fenster(_gta())
        return gtascreen.Sicht(b.bgra if b is not None else None)

    def leiste(ms):
        bis = clock.jetzt() + ms
        while not abbruch:
            b = vision.fenster(_gta())
            if b is not None and gtascreen.leiste(b.bgra):
                return True
            if clock.jetzt() >= bis:
                break
            clock.schlafen(100)
        return False

    def druecken(name):
        if modus == "controller":
            if pad:
                pad.tap(PADTASTE[name], PAD_HALTEN)
            return
        sendkeys.send(KEY[name], False)
        clock.schlafen(60)
        sendkeys.send(KEY[name], True)
    if not leiste(3000):
        s = sicht()
        return not (gtascreen.hauptmenue(s) or gtascreen.hinweisseite(s))
    if clock.jetzt() - _los_um < FRISCH:
        return True
    druecken("Esc")
    wo, bis = "", clock.jetzt() + 2500
    while not wo and not abbruch and clock.jetzt() < bis:
        clock.schlafen(150)
        wo = gtascreen.pausenmenue(sicht())
    for _ in range(4):                       # eine Ebene je Druck; im Spiel macht die Rücktaste nichts
        if abbruch or (leiste(0) and not wo):
            break
        druecken("BackSpace")
        if leiste(900):
            break
    return wo != "story"


def _hinten_zeigen() -> bool:
    """Hintergrundmodus: minimiertes GTA ohne Fokus unsichtbar neben den Bildschirm stellen (dort bleibt es, bis kein Skript
    mehr läuft – minimiert wirft GTA nach 120 s raus). True = war minimiert."""
    h = _gta()
    if h and aktiv() and not einmal:
        if wo() == "fenster":                            # soll zu sehen sein: offen an seinen Platz, ohne Fokus
            if winapi.minimiert(h) or winapi.geparkt(h):
                if not winapi.entparken(h) or winapi.minimiert(h):
                    winapi.ganz_hinten(h)
                clock.schlafen(timings.wert("cashflow.fokus_minimiert"))
            return False
        if not winapi.weg(h) and not winapi.ist_aktiv(h):
            gta_weg()                                    # du warst zwischendurch drin: wieder unsichtbar
            return False
    if not h or not (winapi.minimiert(h) or winapi.geparkt(h)):
        return False
    war = winapi.minimiert(h)
    if not winapi.parken(h) or not war:                  # stand schon da (oder ist zurück ins Bild gerückt)
        return False
    clock.schlafen(timings.wert("cashflow.fokus_minimiert"))
    return True


_draussen = 0                    # so oft hintereinander stand GTA beim Anti-AFK im Hauptmenü / auf einer Hinweisseite


FRISCH = 120000                  # ms nach dem Start: noch sicher in GTA Online, kein Blick ins Pausenmenü nötig
_los_um = -FRISCH


def _rauswurf() -> bool:
    """Zeigt GTA den AFK-Bildschirm („Wegen zu langer Untätigkeit aus der Sitzung geworfen“)?"""
    b = vision.fenster(_gta())
    if b is None or not gtascreen.rausgeworfen_bild(b.bgra):
        return False
    protokoll("Cashflow: GTA hat dich wegen Untätigkeit aus der Sitzung geworfen")
    return True


def _draussen_pruefen() -> bool:
    """Nach der Anti-AFK-Bewegung (GTA ist eh gerade vorne): zweimal hintereinander sicher nicht in der Spielwelt?
    Der AFK-Bildschirm ist eindeutig und zählt sofort."""
    global _draussen
    b = vision.fenster(_gta())
    if b is None or gtascreen.leiste(b.bgra):
        _draussen = 0
        return False
    s = gtascreen.Sicht(b.bgra)
    if gtascreen.rausgeworfen(s):
        protokoll("Cashflow: GTA hat dich wegen Untätigkeit aus der Sitzung geworfen")
        _draussen = 0
        return True
    _draussen = _draussen + 1 if gtascreen.hauptmenue(s) or gtascreen.hinweisseite(s) else 0
    return _draussen >= 2


def durchgang() -> None:
    """Ein Run: offene Menüs zu, Personal bestellen, jedes fünfte Mal Safes leeren – und den nächsten einplanen."""
    global status, sequenz_aktiv, abbruch, schritt_nr
    plan = _run_planen()
    if plan is None:
        return
    if plan == "weg":                    # GTA abgestürzt/zu -> neu starten (AFK über Nacht)
        _gta_neu_starten()
        return
    tastatur, schritte, safe_dran = plan
    _nacht_pruefen()
    abbruch, status, schritt_nr = False, "laeuft", 0
    anfang, safes = _schritte("cashflow.anfang"), _schritte("cashflow.safes") if safe_dran else []
    war_klein = False
    if not tastatur:                         # Hintergrundmodus: minimiert gäbe es kein Bild zum Lesen
        pad_verbinden()                      # in der Pause war er ausgesteckt
        steamhold.festhalten("cashflow")
        war_klein = _hinten_zeigen()
        uebergeben()
    _run_dauer(tastatur, anfang + schritte + safes)
    safe_geleert = rausgeflogen = False
    protokoll(f"Cashflow: Run startet{' (mit Safes)' if safe_dran else ''}  "
              f"[GTA {'hat Fokus' if winapi.gta_aktiv() else 'im Hintergrund'}]")
    try:
        rausgeflogen = _run_anfangen(tastatur, anfang)
        _personal_abspielen(schritte)
        safe_geleert = _run_safes(safe_dran, safes)
    finally:
        _run_werten(tastatur, safe_geleert)
        if tastatur:                         # vor sequenz_aktiv = False: sonst könnte ein Anti-AFK
            winapi.eingaben_sperren(False)   # dazwischen anfangen und wir nähmen ihm die Sperre weg
            _nach_eingaben()                 # Sperre weg, GTA in den Hintergrund
        elif war_klein:
            winapi.gta_wegpacken()           # war vorher minimiert -> wieder so
        sequenz_aktiv = abbruch = False
        _run_danach(rausgeflogen)


def _naechsten_planen(ms: float) -> None:
    global naechster_lauf, warte_dauer
    naechster_lauf, warte_dauer = clock.jetzt() + ms, ms
    timer.starten("Cashflow-Run", ms, durchgang)


def _run_planen():
    """-> (Tastatur-Modus, Schritte fürs Personal, Safes dran) | "weg" = GTA ist zu | None = dieser Run fällt aus"""
    global skip_wartet, status, sequenz_aktiv
    with _lock:
        if pausiert:                         # Timer lief gerade ab, als pausiert wurde
            return None
        if afk_aktiv or fenster_aktiv:       # Anti-AFK bewegt sich gerade oder GTA kommt ins Fenster -> in 8 s nochmal
            _naechsten_planen(8000)
            return None
        # Nächsten Durchgang sofort einplanen (auch wenn dieser hier ausfällt) – nicht bei „Einmal“
        skip_wartet = False
        if not einmal:
            _naechsten_planen(INTERVALL)
        if sequenz_aktiv:
            return None
        if not _gta():
            if not gta.gta_da():
                return "weg"
            status = "kein_gta"
            return None
        schritte = [] if manuell == "safes" else _schritte()
        sequenz_aktiv = True
        return modus == "tastatur", schritte, manuell == "safes" or (not manuell and zaehler >= SAFE_ALLE)


def _run_dauer(tastatur: bool, alle: list) -> None:
    """Für die Anzeige: wie viele Schritte und wie lange es ungefähr dauert"""
    global schritt_gesamt, lauf_start, lauf_dauer, lauf_gespart, schritt_taste, schritt_hinweis
    h, holen = _gta(), 0
    if tastatur and not (h and winapi.ist_aktiv(h)):
        holen = timings.wert("cashflow.sys_aktivieren") + timings.wert("cashflow.sys_fokus") + timings.wert("cashflow.fokus") \
            + (timings.wert("cashflow.fokus_minimiert") if h and winapi.minimiert(h) else 0)
    schritt_gesamt = max(1, sum(1 for x in alle if x[0]))
    lauf_dauer = max(1.0, holen + sum(hh + pz for _, hh, pz in alle))
    lauf_start, lauf_gespart, schritt_taste = clock.jetzt(), 0.0, None
    schritt_hinweis = ("", 0.0)
    _phase(ue("GTA nach vorne holen") if tastatur else ue("Läuft im Hintergrund"))


def _run_anfangen(tastatur: bool, anfang: list) -> bool:
    """GTA nach vorne, offene Menüs zu -> True, wenn GTA gar nicht mehr in GTA Online ist (dann ist abbruch gesetzt)"""
    global _blind, _fokus_fehl, abbruch
    if tastatur:
        _sperren(leise=True)                 # nur für den Run (12.12.: dazwischen frei)
        if focus_gta():
            _fokus_fehl = 0
            _monitore_pruefen()
        else:                                # 1.1.63: nicht 50 min warten, sondern gleich nochmal
            _fokus_fehl += 1
            abbruch = True
            protokoll(f"Cashflow: GTA kam nicht nach vorne ({_fokus_fehl}. Mal)")
        winapi.eingaben_sperren(True)        # den ganzen Run (nur dieser Thread darf jetzt senden)
    _blind = False
    if not abbruch and not _bild_lebt():
        _blind = True
        protokoll("Cashflow: GTA liefert kein lebendes Bild (Monitore aus?) – Run ohne Texterkennung, volle Wartezeiten")
    _anruf_weg()
    _abspielen(anfang, ue("Offene Menüs schließen"))
    if not _blind and not abbruch and (_rauswurf() if einmal else not _noch_online()):
        abbruch = True
        protokoll("Cashflow: GTA ist nicht mehr in GTA Online")
        return True
    _anruf_weg()
    return False


def _anruf_weg() -> None:
    """Ruft in GTA gerade jemand an, geht das Handy für den Run nicht auf -> erst wegdrücken."""
    global schritt_nr
    if _blind or abbruch:
        return
    nr = schritt_nr
    phonecall.wegdruecken(_gta(), lambda: taste("BackSpace", 30, 0), lambda: not abbruch)
    schritt_nr = nr                          # zählt nicht zu den Schritten des Runs


def _run_safes(dran: bool, safes: list) -> bool:
    """Safes leeren (jeder 5. Durchgang) -> geleert? 7 Safes: Nachtclub, Spielhalle, Agentur, Schrotthandel, Kautionsbüro,
    Textilfabrik, Waschanlage. 12.12.: Dass einer übrig blieb, lag an den zu kurzen 6 s je Safe -> 7 s. Am Ende ganz raus
    (Safe-Liste -> App -> Handy -> zu), jedes Mal mit Ladezeit – bleibt ein Menü offen, hängt der nächste Run."""
    global zaehler, neustarts
    if not abbruch and dran:
        _anruf_weg()
        _safes_abspielen(safes)
    if abbruch:
        return False
    if dran:
        zaehler = 0
    if zaehler < SAFE_ALLE and manuell != "safes":       # Safes von Hand: kein Personal-Run
        zaehler += 1
    neustarts = 0
    return dran


def _run_werten(tastatur: bool, safe_geleert: bool) -> None:
    """Abgebrochen: Menüs zu. Geschafft: Zeit merken, ab da läuft der Cooldown."""
    global status, gesamt, letzter_lauf, letzter_mit_safe
    if abbruch:
        menues_schliessen(tastatur)
        if status != "pad_fehler":
            status = "abgebrochen" if gestartet else "gestoppt"
        return
    status = "fertig"
    gesamt += 1
    if manuell == "safes" or (manuell == "personal" and not _manuell_faellig):
        protokoll("Cashflow: von Hand – Zeit nicht neu gemerkt" + (" (Cooldown lief noch)" if manuell == "personal" else ""))
        return
    letzter_lauf, letzter_mit_safe = time.time(), safe_geleert
    try:
        _letzter_merken(letzter_lauf)        # UTC je Konto (Cooldown) + Runs je Konto
    except Exception as e:
        protokoll(f"Cashflow: letzten Run nicht gemerkt ({e!r})")


def _run_danach(rausgeflogen: bool) -> None:
    protokoll("Cashflow: Run " + status + (" – " + pad_fehler if status == "pad_fehler" else ""))
    if not gestartet:
        pad_trennen()
    elif rausgeflogen:
        _gta_neu_starten(laeuft_schon=True)
    elif einmal and status == "fertig":
        einmal_fertig()
    elif status == "abgebrochen" and 0 < _fokus_fehl <= FOKUS_VERSUCHE and not einmal and not pausiert:
        _naechsten_planen(FOKUS_NOCHMAL)


def menues_schliessen(tastatur: bool) -> None:
    """Bei Abbruch offene Menüs verlassen."""
    for _ in range(4):
        if tastatur:
            if not winapi.gta_aktiv():
                break
            sendkeys.send_event(KEY["BackSpace"], False)
            clock.schlafen(20)
            sendkeys.send_event(KEY["BackSpace"], True)
        else:
            if not pad:
                break
            try:
                pad.tap("B", PAD_HALTEN)
            except Exception:
                break
        clock.schlafen(200)


# ==============================================================================
# ANTI-AFK (Abstand wird jedes Mal neu ausgewürfelt)
# ==============================================================================

def plan_anti_afk() -> None:
    global naechster_afk, _afk_weg_seit
    _afk_weg_seit = 0.0
    if vorne_bleiben():
        ms = afk_abstand * 1000
        naechster_afk = clock.jetzt() + random.randint(ms - AFK_STREUUNG, ms)
        timer.starten("Cashflow-AFK", min(AFK_TAKT, naechster_afk - clock.jetzt()), _afk_takt)
        return
    delay = random.randint(*(AFK_HINTEN if modus == "controller" else (AFK_MIN, AFK_MAX)))
    naechster_afk = clock.jetzt() + delay
    timer.starten("Cashflow-AFK", delay, anti_afk)


def _afk_takt() -> None:
    """Langer Abstand: alle 5 s nachsehen. Fällig -> Anti-AFK. Hat GTA den Fokus verloren (du hast
    rausgetabbt), zählt GTA nach ~90 s als AFK -> spätestens nach 60 s ohne Fokus Anti-AFK, das GTA
    wieder nach vorne holt."""
    global _afk_weg_seit
    if pausiert or not gestartet:
        return
    jetzt = clock.jetzt()
    if not vorne_bleiben():                  # inzwischen kurzer Abstand gewählt
        plan_anti_afk()
        return
    if _gta() and not winapi.gta_aktiv() and not (sequenz_aktiv or afk_aktiv or fenster_aktiv):
        _afk_weg_seit = _afk_weg_seit or jetzt
    else:
        _afk_weg_seit = 0.0
    if jetzt >= naechster_afk:
        anti_afk()
        return
    if _afk_weg_seit and jetzt - _afk_weg_seit >= AFK_WEG_MAX:
        protokoll(f"Cashflow: GTA seit {round((jetzt - _afk_weg_seit) / 1000)} s ohne Fokus – Anti-AFK holt es "
                  "nach vorne (sonst AFK nach 90 s)")
        anti_afk()
        return
    timer.starten("Cashflow-AFK", min(AFK_TAKT, max(0.0, naechster_afk - jetzt)), _afk_takt)


def anti_afk() -> None:
    global afk_aktiv, pad_fehler, _afk_fehl, naechster_afk, afk_bewegungen
    global neustarts
    if pausiert:
        return
    if nur_afk and neustarts and clock.jetzt() - _afk_online >= AFK_STABIL:
        neustarts = 0
    plan_anti_afk()
    with _lock:
        if sequenz_aktiv or fenster_aktiv:
            return
        weg = not _gta() and not gta.gta_da()
        if not _gta() and not weg:
            return
        if modus == "controller" and not weg and not pad_verbinden():     # in der Pause war er ausgesteckt
            return
        if not weg:
            afk_aktiv = True
    if weg:
        _gta_neu_starten()
        return
    _nacht_pruefen()
    if modus == "controller":
        B = AFK_SCHRITT_HINTEN
        # [x, y, Dauer] – vor, zurück (endet wieder am Startpunkt)
        ablauf = [(0, 32767, B), (0, -32768, B)]
        protokoll("Cashflow: Anti-AFK-Bewegung" if not nur_afk else "AFK: Bewegung")
        p, draussen, klein = pad, False, False
        try:
            steamhold.festhalten("cashflow")
            klein = _hinten_zeigen()         # minimiert: für die Bewegung ohne Fokus hinter alle Fenster
            uebergeben()
            for _ in range(3):               # offene Menüs zu (B = Rücktaste), sonst landet der Stick darin
                if not gestartet or pausiert or not pad or sequenz_aktiv:
                    break
                p.tap("B", PAD_HALTEN)
                clock.schlafen(50)
            for x, y, d in ablauf:
                if not gestartet or pausiert or not pad or sequenz_aktiv:
                    break
                p.stick(x, y, d)
            afk_bewegungen += 1
            if gestartet and not pausiert and not sequenz_aktiv:
                draussen = _draussen_pruefen() or (klein and _draussen_pruefen())   # minimiert: gleich zweimal
        except Exception as e:
            pad_fehler = str(e)
            protokoll("Cashflow: Controller-Fehler bei Anti-AFK – " + str(e))
        finally:
            try:
                p.reset()
            except Exception:
                pass
            if klein and not winapi.gta_aktiv():     # wieder klein – außer du hast GTA inzwischen selbst geholt
                winapi.gta_wegpacken()
            afk_aktiv = False
            if not gestartet:
                pad_trennen()
        if draussen and gestartet:
            _gta_neu_starten(laeuft_schon=True)
        return
    # Tastatur: gesperrt + GTA nach vorne, W/S wie oben (BlockInput), danach wieder frei + minimiert
    protokoll("Cashflow: Anti-AFK-Bewegung" if not nur_afk else "AFK: Bewegung")
    draussen = False
    try:
        _sperren(leise=True)
        if not focus_gta(schnell=True):
            _afk_fehl += 1
            if _afk_fehl in (1, 10, 100):
                protokoll(f"Cashflow: Anti-AFK – GTA kam nicht nach vorne ({_afk_fehl}. Mal), gleich nochmal")
            if gestartet and not pausiert and not vorne_bleiben():
                naechster_afk = clock.jetzt() + AFK_NOCHMAL
                timer.starten("Cashflow-AFK", AFK_NOCHMAL, anti_afk)
            return
        _afk_fehl = 0
        _monitore_pruefen()
        winapi.eingaben_sperren(True)
        for name, halten, pause in _schritte("cashflow.afk"):
            if not gestartet or pausiert or sequenz_aktiv or not _gta():
                break
            if name:
                if not winapi.gta_aktiv() and not focus_gta(schnell=True):
                    break
                sendkeys.send(KEY[name], False)
                clock.schlafen(halten)
                sendkeys.send(KEY[name], True)
            if pause:
                clock.schlafen(pause)
        afk_bewegungen += 1
        draussen = gestartet and not pausiert and _draussen_pruefen()
    finally:
        winapi.eingaben_sperren(False)
        _nach_eingaben()
        afk_aktiv = False
    if draussen:
        _gta_neu_starten(laeuft_schon=True)


# ==============================================================================
# HILFSFUNKTIONEN
# ==============================================================================

def taste(name: str, halten: float, warten: float) -> None:
    global abbruch, w_vor, pad_fehler, status, schritt_nr
    if abbruch:
        return
    _merken(name, halten, warten)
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
                if name in PADTASTE:     # Tasten ohne Controller-Gegenstück (aus der Seite Wartezeiten) überspringen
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
        # 20.12.: Runter NICHT kürzer als ein Bild – 15 ms (1.0.36) verpasste GTA oft („Runter nicht angekommen“),
        # dann lief die Folge im falschen Menü weiter. Mindestens RUNTER_HALTEN, sonst wie eingestellt.
        if name in ("Down", "Up"):
            halten = max(halten, RUNTER_HALTEN)
        sendkeys.send(k, False)
        clock.schlafen(halten)
        sendkeys.send(k, True)
    if sequenz_aktiv:
        schritt_nr += 1
    _warten(warten)
    # 20.12.: das zusätzliche „Warten, bis das Bild ruhig ist“ (1.0.36) ist wieder raus – es machte jeden Run langsamer.
    # Wo es zählt, wartet der Hub ohnehin per Texterkennung (Safe leer / Mitarbeiter auf Job / Markierung weiter).


RUNTER_HALTEN = 30               # ms: Runter/Hoch mindestens so lange – kürzer verpasst GTA den Druck
def _merken(name: str, halten: float, warten: float) -> None:
    global schritt_taste, schritt_seit
    if sequenz_aktiv:
        schritt_taste, schritt_seit = (name, halten, warten), clock.jetzt()


def warte(ms: float) -> None:
    """Wartet ms Millisekunden, prüft dabei alle 100 ms auf Abbruch (reines Warten – Anzeige „wartet noch …“)."""
    _merken("", 0, ms)
    _warten(ms)


def _warten(ms: float) -> None:
    ende = clock.jetzt() + ms
    while clock.jetzt() < ende:
        if abbruch:
            return
        clock.schlafen(min(100, ende - clock.jetzt()))


def focus_gta(schnell: bool = False) -> bool:
    """GTA nach vorne. schnell (Anti-AFK): danach kurz warten (cashflow.afk_rein), sonst cashflow.fokus (+ …_minimiert)."""
    global _vorher
    h = _gta()
    if not h:
        return False
    if not winapi.ist_aktiv(h):
        if not _vorher:
            _vorher = winapi.vordergrund()   # bekommt nach dem Run/Anti-AFK den Fokus zurück
        war_minimiert = winapi.minimiert(h)
        sendkeys.win_activate(h, timings.wert("cashflow.sys_aktivieren"))   # holt GTA auch aus dem Minimieren
        if not sendkeys.win_wait_active(h, 5, timings.wert("cashflow.sys_fokus")):
            return False
        if schnell:
            clock.schlafen(timings.wert("cashflow.afk_rein"))
            sendkeys.reset_all_keys()
            return True
        clock.schlafen(timings.wert("cashflow.fokus"))
        if war_minimiert:                    # 12.12.: minimiert zeichnet GTA nichts – nach dem Zurückholen
            clock.schlafen(timings.wert("cashflow.fokus_minimiert"))   # länger, bis es Bilder macht und Tasten nimmt
    sendkeys.reset_all_keys()
    return True


def pad_verbinden() -> bool:
    with _pad_lock:
        return _pad_rein()


def _pad_rein() -> bool:
    global pad, pad_fehler, status, _pad_um
    _pad_um = clock.jetzt()
    if pad and padbridge.laeuft():
        return True
    try:                                 # auch, wenn der Helfer mittendrin weg war: einfach neu einstecken
        pad = _bruecke()
        pad_fehler = ""
        _pad_um = clock.jetzt()
        return True
    except Exception as e:
        pad = None
        padbridge.beenden()
        hidhide.aufraeumen()
        pad_fehler = str(e)
        status = "pad_fehler"
        protokoll("Controller-Fehler: " + str(e))
        return False


def _bruecke():
    """Controller vom Hub: steckt er schon (Lib\\padbridge.py), übernimmt ihn das Skript einfach."""
    neu = not padbridge.laeuft()
    if neu:
        hidhide.vor_einstecken()         # kein anderes Spiel sieht ihn, auch nicht für einen Moment
    p = padbridge.Pad(_gta_pid())
    if neu:
        hidhide.nach_einstecken()
        if p.wartezeit >= 1000:
            protokoll(f"Controller eingesteckt – Windows brauchte {p.wartezeit / 1000:.1f} s")
        clock.schlafen(500)              # GTA kurz Zeit geben, den Controller zu sehen
        hidhide.nach_einstecken()
    return p


def _gta_pid() -> int:
    return gta.pid("GTA5_Enhanced.exe") or gta.pid("GTA5.exe")


def uebergeben() -> None:
    """1.5.15: GTA hört nur auf einen Controller (Lib\\padbridge.py). Kann das noch deiner sein, nimmt ihn dir der Hub nicht weg,
    sondern sagt einmal Bescheid."""
    global _hinweis_pid
    pid = _gta_pid()
    if not pad or not pid or pid == _hinweis_pid or padbridge.erster():
        return
    _hinweis_pid = pid
    protokoll("Controller: GTA hört vielleicht noch auf deinen eigenen – dann hilft einmal aus- und wieder einschalten")
    melden(ue("Bewegt sich bei AFK nichts? Dann schalte deinen Controller einmal aus und wieder ein"))


def pad_trennen(immer: bool = False) -> None:
    """Läuft GTA, wird hier nur losgelassen; deinen Controller lässt pad_takt ein paar Sekunden später wieder durch (gleich
    danach stellt der Hub oft noch das Fenster zurück). Sofort: GTA zu, Wechsel auf Tastatur, Hub zu (immer=True)."""
    global pad
    steamhold.loslassen("cashflow")
    if not pad:
        return
    if not immer and gta.gta_laeuft():
        try:
            pad.reset()
        except Exception:
            pass
        return
    pad.close()
    pad = None
    pad_durch()


def _pad_gebraucht() -> bool:
    from Module import bot, cars, gtastart, gtawindow
    if (aktiv() and not pausiert) or sequenz_aktiv or afk_aktiv or fenster_aktiv or gtastart.laeuft or gtawindow.laeuft or cars.laeuft:
        return True
    ruhe = PAD_BOT if bot.an and not winapi.gta_aktiv() else PAD_RUHE
    return clock.jetzt() - _pad_um < ruhe


def _pad_bleibt() -> bool:
    """Bleibt der Hub-Controller drin, solange GTA läuft? Nur wenn ihn sonst kein Spiel sieht und deiner durchgereicht werden kann.
    Wer einmal einen anderen Controller als Xbox benutzt hat, behält das alte Verhalten: drin nur, solange ein Skript läuft."""
    global _andere_pads
    if modus != "controller" or not hidhide.geladen() or not background.da():
        return False
    if _andere_pads is None:
        _andere_pads = ini.lesen(INI, "Hintergrund", "AndererController", "0") == "1"
    if not _andere_pads and controller.ohne_xinput():
        _andere_pads = True
        ini.schreiben(INI, "Hintergrund", "AndererController", "1")
        protokoll("Controller: Deiner lässt sich nicht durchreichen – der vom Hub steckt nur, solange ein Skript läuft")
    return not _andere_pads


def pad_durch() -> None:
    """Jede Sekunde: Darf dein Controller gerade in GTA ankommen? Mit dem Haken immer, sonst nur, wenn GTA vorne ist."""
    padbridge.takt(_gta_pid(), steamhold.echt or winapi.gta_aktiv())


def pad_takt() -> None:
    """Alle 5 s aus dem Hub: braucht ihn kein Skript mehr, kommt dein Controller wieder in GTA an; ohne GTA geht er heraus."""
    global _pad_thread
    if not _pad_lock.acquire(blocking=False):                # steckt gerade jemand ein: nicht warten, das ist die Oberfläche
        return
    try:
        if pad and not _pad_gebraucht():
            pad_trennen(True)
            protokoll("Skript braucht den Controller nicht mehr – GTA gehört wieder deinem eigenen")
        if pad or padbridge.laeuft():
            hidhide.takt()
            if not pad and (not _gta_pid() or not _pad_bleibt()):
                padbridge.beenden()
                hidhide.aufraeumen()
        elif _gta_pid() and _pad_bleibt() and not (_pad_thread and _pad_thread.is_alive()):
            _pad_thread = threading.Thread(target=_pad_vorneweg, daemon=True, name="Controller-Helfer")
            _pad_thread.start()
    finally:
        _pad_lock.release()


def _pad_vorneweg() -> None:
    """GTA läuft: Der Hub-Controller geht gleich hinein und meldet sich, bevor deiner etwas drückt."""
    global _pad_fehlt
    if ini.lesen(INI, "Hintergrund", "ControllerErklaert", "0") != "1":              # nur beim allerersten Mal
        ini.schreiben(INI, "Hintergrund", "ControllerErklaert", "1")
        melden(ue("Steam meldet gleich noch einen Controller. Das ist der vom Hub, deiner funktioniert ganz normal weiter."))
    steamhold.festhalten("vorneweg")                         # GTA soll ihn auch hören, wenn es gerade nicht vorne ist
    try:
        with _pad_lock:
            if pad or padbridge.laeuft():
                return
            try:
                _bruecke().close()
                pad_durch()
            except Exception as e:
                padbridge.beenden()
                hidhide.aufraeumen()
                if str(e) != _pad_fehlt:                     # nicht alle 5 s dasselbe ins Protokoll
                    _pad_fehlt = str(e)
                    protokoll(f"Controller: Der vom Hub ließ sich nicht einstecken ({e})")
                return
        _pad_fehlt = ""
        protokoll("Controller: Der vom Hub steckt und reicht deinen an GTA durch")
        clock.schlafen(padbridge.MELDEN * 1000)              # ohne Sperre: ein Skript darf in der Zeit schon starten
    finally:
        steamhold.loslassen("vorneweg")


# ==============================================================================
# ANZEIGE (für Hub und Mini-Overlay)
# ==============================================================================

def status_info() -> tuple:
    """-> (Text, Farbe, Prozent, Kurztext fürs Mini-Overlay oder None).
    In der Wartezeit füllt sich der Balken (blau) bis zum nächsten Run."""
    from Module import gtastart
    wartet = gestartet and not sequenz_aktiv and naechster_lauf
    rest = max(0.0, naechster_lauf - clock.jetzt()) if wartet else 0.0
    pct = max(0, min(100, round(100 - rest * 100 / max(1, warte_dauer))))
    d = clock.dauer(rest)
    if nur_afk and gestartet and status == "afk" and not pausiert:
        seit = time.time() - afk_seit
        if afk_ende:
            return ue("● AFK  ·  noch {1}", clock.dauer(max(0.0, afk_ende - time.time()) * 1000)), "4ADE80", \
                max(0, min(100, round(seit * 100 / max(1.0, afk_ende - afk_seit)))), None
        return ue("● AFK  ·  seit {1}", clock.dauer(seit * 1000)), "4ADE80", 0, None
    if pausiert and gestartet:
        return ue("⏸ Pausiert  ·  Maus und Tastatur sind frei"), "FBBF24", 0, ue("⏸ Pausiert")
    st = stopp_info()
    if st:
        return ue("◌ Stoppt  ·  {1}", st[0]) + ("  ·  " + st[2] if st[2] else ""), "60A5FA", st[1], None
    from Module import gtawindow
    if fenster_aktiv and gestartet:
        return ue("⧉ GTA geht ins Fenster auf den 2. Monitor …"), "60A5FA", 0, None
    if gtawindow.laeuft == "raus":
        return ue("⧉ GTA geht zurück ins Vollbild …"), "60A5FA", 0, None
    if status == "laeuft":
        pct = lauf_pct()
        rest = max(0.0, lauf_dauer - lauf_gespart - (clock.jetzt() - lauf_start))
        return ue("● Kassiert …  {1} %  ·  noch ~{2}", int(pct), clock.dauer(rest + 999)), "FBBF24", pct, \
            ue("● Kassiert …  {1} %", int(pct))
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
        text = ue("● GTA fährt hoch …  {1}", clock.dauer(clock.jetzt() - start_beginn))
        if nr:
            text += ue("  ·  Stufe {1}/{2}", nr, n)
        return text, "FBBF24", round((nr - 1) * 100 / n) if nr else 0, None
    if status == "start_fehler":
        return ue("✕ GTA-Start fehlgeschlagen"), "F87171", 0, None
    if wartet and status == "bereit":
        if skip_wartet:
            return ue("⏭ Cooldown läuft  ·  erster Run in {1}", d), "60A5FA", pct, "⏭ Cooldown"
        if warte_dauer < INTERVALL:
            return ue("⏳ Gleich geht's los  ·  Run in {1}", d), "60A5FA", pct, ue("⏳ Gleich geht's los")
        return ue("⏳ Cooldown  ·  nächster Run in {1}", d), "60A5FA", pct, "⏳ Cooldown"
    return (ue("● Wartet auf den nächsten Run") if gestartet else ue("● Bereit")), "A1A1AA", 0, None


def lauf_pct() -> float:
    """Fortschritt des laufenden Runs nach Zeit (0–99,9): vergangene + übersprungene Zeit / geplante Dauer.
    Bleibt unter 100, bis der Run wirklich fertig ist (Texterkennung kann etwas länger brauchen)."""
    if not sequenz_aktiv or not lauf_start:
        return 0.0
    return max(0.0, min(99.9, (clock.jetzt() - lauf_start + lauf_gespart) * 100 / lauf_dauer))


TASTEN_TEXT = {"Up": "↑", "Down": "↓", "Left": "←", "Right": "→", "Enter": "Enter", "BackSpace": "Zurück", "w": "W"}


def schritt_info() -> tuple:
    """(Phase, Taste/Warten live, Schritt x/y) für die Seite Cashflow – leer, wenn kein Run läuft."""
    if not sequenz_aktiv or status != "laeuft":
        return "", "", ""
    detail = ""
    sek = lambda ms: f"{ms / 1000:.1f}" if language.aktiv == "en" else f"{ms / 1000:.1f}".replace(".", ",")
    if schritt_taste:
        name, halten, pause = schritt_taste
        noch = max(0.0, schritt_seit + halten + pause - clock.jetzt())
        if name:
            t = TASTEN_TEXT.get(name, name)
            detail = ue("Taste {1}", ue(t)) + (ue("  ·  wartet noch {1} s", sek(noch)) if noch > 50 else "")
        elif noch > 50:
            detail = ue("wartet noch {1} s", sek(noch))
    if schritt_hinweis[0] and clock.jetzt() - schritt_hinweis[1] < HINWEIS_MS:
        detail = schritt_hinweis[0]          # gerade übersprungen: kurz zeigen, es geht ohne Pause weiter
    return schritt_phase, detail, ue("Schritt {1} / {2}", min(schritt_nr + 1, schritt_gesamt), schritt_gesamt)


def werte() -> dict:
    global _letzter_geladen
    w = {}
    if not _letzter_geladen:
        try:
            letzter_laden()
        except Exception as e:
            protokoll(f"Cashflow: letzten Run nicht gelesen ({e!r})")
            _letzter_geladen = True
    if not letzter_lauf:
        w["letzter"] = "–"
    else:
        lt = time.localtime(letzter_lauf)
        tag = "" if time.strftime("%d.%m.", lt) == time.strftime("%d.%m.") else time.strftime("%d.%m. ", lt)
        w["letzter"] = ue("{1} Uhr", tag + time.strftime("%H:%M", lt)) + (" + Safes" if letzter_mit_safe else "")
    if hochfahren:
        w["naechster"], w["noch"] = ue("nach GTA-Start"), "–"
    elif pausiert and gestartet:
        w["naechster"] = ue("pausiert")
        w["noch"] = clock.dauer(_rest_run) if _rest_run and not sequenz_aktiv else "–"
    elif not gestartet or not naechster_lauf:
        if letzter_lauf:                 # nichts läuft: wann wieder fällig (50 min nach dem letzten Einsammeln)
            faellig = letzter_lauf + INTERVALL / 1000
            rest = (faellig - time.time()) * 1000
            w["naechster"] = (ue("fällig {1} Uhr", time.strftime("%H:%M", time.localtime(faellig))) if rest > 0
                              else ue("jetzt fällig"))
            w["noch"] = clock.dauer(rest) if rest > 0 else "–"
        else:
            w["naechster"], w["noch"] = "–", "–"
    elif sequenz_aktiv:
        w["naechster"] = ue("läuft gerade")
        w["noch"] = "~" + clock.dauer(max(0.0, lauf_dauer - lauf_gespart - (clock.jetzt() - lauf_start)) + 999) \
            if status == "laeuft" else "–"
    else:
        rest = max(0.0, naechster_lauf - clock.jetzt())
        w["naechster"] = ue("{1} Uhr", time.strftime("%H:%M", time.localtime(time.time() + rest // 1000)))
        w["noch"] = clock.dauer(rest)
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
        w["afk"] = ue("in {1}", clock.dauer(max(0.0, naechster_afk - clock.jetzt())))
    w["anzahl"] = str(gesamt)
    return w
