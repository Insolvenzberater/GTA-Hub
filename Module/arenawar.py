"""Arena War – dein Arena-War-AFK-Skript (vorher eigenes AutoHotkey-v1-Skript), 1:1 übertragen.

Läuft jetzt als Thread im Hub statt als eigener Prozess. Gleich geblieben:
  - Ablauf, Tasten, Wartezeiten (RSleep ±10 %), Bilderkennung mit den FindText-v1-Regeln
  - Watchdog: dauert eine Runde länger als 180 s (2 Spieler) bzw. 360 s (3 Spieler)
    -> GTA neu starten (restartGTA) -> weiter mit "Resume" (früher: Reload des Skripts)
  - restartGTA hängt länger als 15 min -> neu laden
  - Start aus dem Hub: settings.xml (1920x1080, randlos, 30 FPS) und sofort GTA-Neustart
  - F2 = Notaus: GTA + Rockstar zu, settings_backup.xml zurück, Arena War aus.
    (Der Hub selbst läuft weiter.)
Neu im Hub:
  - Lüfter (FanControl NACHTMODUS) und Licht (Wallpaper Engine zu, SignalRGB an) nur noch,
    wenn auf der Arena-Seite angehakt (Module\\nacht.py) – und beim Beenden wieder zurück, nicht nur bei F2.
  - Solange Arena War läuft, sind Maus und Tastatur gesperrt (Lib\\tasten.py).
    Esc 1 s halten = Arena War beenden, F2 = Notaus wie bisher.
  - GTA ist nur für die Eingaben vorne, dazwischen hat der Desktop den Fokus – wie Raustabben:
    GTA bleibt sichtbar (Bilderkennung), läuft weiter und ist im Hintergrund stumm (Wunsch 12.12.).
    Kommt GTA dafür erst nach vorne, wartet der Hub wie Cashflow, bis es vorne ist, + 500 ms.
Tasten wie im Original mit SendInput (ohne Pause zwischen den Tasten), ResetAllKeys,
Mausklicks in GTA_Click und das Tippen der Namen wie SendEvent (mit Tastenpause 10 ms).

Kleine Sicherheits-Änderungen gegenüber dem Original:
  - "Launcher.exe" wird nur beendet, wenn es der Rockstar-Launcher ist, und "UnrealWindow"
    nur beim Epic-Launcher (der Name ist sonst nicht eindeutig).
  - Fehlt ein FanControl-Profil, steht das im Protokoll statt in einem Meldungsfenster.
"""
import os
import random
import shutil
import subprocess
import threading
import time

import psutil

from Lib import bild, eingabe, ini, pfade, signale, tasten, winapi, zeit
from Lib.protokoll import protokoll
from Module import arenawar_muster as M


class _Stopp(Exception):
    """Hub-Stopp oder F2"""


class _Neustart(Exception):
    """WatchdogCheck: Runde dauert zu lange -> restartGTA"""


class _NeuLaden(Exception):
    """restartCheck: restartGTA hängt -> Reload"""


PC = os.environ.get("COMPUTERNAME", "")
INI = pfade.daten(f"ARENA_AFK_{PC}.ini")
SETTINGS = pfade.SETTINGS
SETTINGS_BACKUP = os.path.join(pfade.GTA_ORDNER, "settings_backup.xml")
EPIC_GTA = ("com.epicgames.launcher://apps/b0cd075465c44f87be3b505ac04a2e46%3A122e5e90b7b8424d930be8bc1a7e05fb"
            "%3A8769e24080ea413b8ebca3f1b8c50951?action=launch&silent=true")
SIGNALRGB_EXE = "SignalRgb.exe"
SIGNALRGB_PFAD = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VortxEngine", "SignalRgbLauncher.exe")
FC_DIR = r"C:\Program Files (x86)\FanControl"
FC_EXE = FC_DIR + r"\FanControl.exe"
FC_DEFAULT = FC_DIR + r"\Configurations\Default.json"
FC_NIGHT = FC_DIR + r"\Configurations\NACHTMODUS.json"
FC_USER = FC_DIR + r"\Configurations\userConfig.json"

STANDARD_STRING_1 = ("|<Your Rockstar FindText String>*122$40.y09U00300a000AAzwtuzkn9YqBbvAaFMWQAmNxW9kn9Y68b3Aa"
                     "HMWQAmNBW9kTAna8a")
STANDARD_STRING_2 = ("|<Your second Rockstar FindText String>*122$40.y09U00300a000AAzwtuzkn9YqBbvAaFMWQAmNxW9kTA"
                     "na8a")

# Tasten (wie im Original)
ENTER, UP, DOWN, LEFT, RIGHT = "vk0Dsc1C", "vk26sc148", "vk28sc150", "vk25sc14B", "vk27sc14D"
SPACE, W, CTRL, HOME, ESC, D, E = "vk20sc39", "vk57sc11", "vkA2sc1D", "vk24sc147", "vk1Bsc01", "vk44sc020", "vk45sc12"

# --- Zustand ---
_thread = None
_stopp = False
_panik = False
seit = 0.0                       # time.time() des Starts (Anzeige im Hub)

# "Skript"-Variablen (bei jedem Neu-Laden frisch aus der INI)
mode = 0
launcher_mode = 0
winner_variant = 1
player_mode = 0
watchdog_timeout = 360000
name_of_helper = ""
name_of_helper2 = ""
helper_name_sc = ""
helper2_name_sc = ""

# Timer wie im Original: WatchdogCheck (5 s bzw. 500 ms) und restartCheck (5 s)
_watchdog = 0.0
_wd_an = False
_wd_takt = 0.0
_wd_periode = 5000
_restart_watchdog = 0.0
_rc_an = False
_rc_takt = 0.0
_fehler_gemeldet: set = set()


def laeuft() -> bool:
    return bool(_thread and _thread.is_alive())


# ==============================================================================
# STEUERUNG (Hub)
# ==============================================================================

def starten() -> bool:
    """Wie "/hubstart": INI-Werte übernehmen und direkt loslegen."""
    global _thread, _stopp, _panik, seit
    if laeuft():
        return True
    _stopp = _panik = False
    seit = time.time()
    tasten.kuerzel.sperren("arena", beenden)
    _thread = threading.Thread(target=_prozess, name="Arena War", daemon=True)
    _thread.start()
    return True


def beenden() -> None:
    """Sauber beenden (wie früher Rechtsklick -> Exit im Tray). GTA bleibt offen."""
    global _stopp
    if not laeuft():
        return
    _stopp = True
    _thread.join(5)


def panik() -> None:
    """$F2:: – Notaus (läuft im Thread des Tastenkürzels)."""
    global _stopp, _panik
    if not laeuft() or _panik:
        return
    _panik = True
    _stopp = True                    # Arena-War-Thread schickt ab jetzt nichts mehr
    _thread.join(2)
    protokoll("Arena War: F2 Notaus")
    winapi.eingaben_sperren(False)
    eingabe.reset_all_keys(mit_win=True)
    _prozess_schliessen("GTA5_Enhanced.exe")
    _prozess_schliessen("PlayGTAV.exe")
    _fenster_schliessen("Rockstar Games Launcher")
    for n in ("LauncherLauncher.exe", "Launcher.exe", "RockstarService.exe", "RockstarErrorHandler.exe",
              "SocialClubHelper.exe"):
        _prozess_schliessen(n)
    zeit.ahk_sleep(zeit.zufall(2000))
    restore_original_gta_settings()
    tasten.kuerzel.entsperren("arena")                # falls der Thread noch hängt
    from Module import nacht
    nacht.aus("arena")                                # Lüfter/Licht zurück (falls umgestellt)
    signale.meldung("Skript beendet", "F2 wurde gepressed. GTA und das Skript wurden geschlossen.")


# ==============================================================================
# "PROZESS": Start -> (Watchdog -> restartGTA -> Reload/Resume) -> …
# ==============================================================================

def _ini_laden() -> int:
    """Wie der Kopf des Skripts: INI lesen. -> Resume-Wert"""
    global mode, launcher_mode, winner_variant, player_mode, watchdog_timeout
    global name_of_helper, name_of_helper2, helper_name_sc, helper2_name_sc

    def zahl(schluessel, standard):
        try:
            return int(str(ini.lesen(INI, PC, schluessel, standard)).strip())
        except ValueError:
            return 0
    mode = zahl("Mode", 0)
    resume = zahl("Resume", 0)
    launcher_mode = zahl("Launcher", 0)
    winner_variant = zahl("WinnerVariant", 1)
    player_mode = zahl("PlayerMode", 0)
    watchdog_timeout = 180000 if player_mode == 0 else 360000
    name_of_helper = ini.lesen(INI, PC, "HelperName", "yourRockstarName")
    helper_name_sc = ini.lesen(INI, PC, "HelperString", STANDARD_STRING_1)
    name_of_helper2 = ini.lesen(INI, PC, "Helper2Name", "yourSecondRockstarName")
    helper2_name_sc = ini.lesen(INI, PC, "Helper2String", STANDARD_STRING_2)
    return resume


def _prozess() -> None:
    global _wd_an, _wd_takt, _wd_periode, _watchdog, _rc_an, _rc_takt, _restart_watchdog
    erster = True
    protokoll("Arena War: gestartet")
    try:
        while True:
            _wd_an = _rc_an = False
            resume = _ini_laden()
            try:
                if resume == 1:
                    ini.schreiben(INI, PC, "Resume", "0")    # direkt wieder 0, sonst Endlosschleife
                    signale.meldung("Arena War", "Arena War AFK Script Auto-Resumed!")
                    protokoll("Arena War: Auto-Resume")
                    _watchdog = zeit.jetzt()
                    _wd_starten(5000)
                    _hauptstart()
                elif erster:
                    signale.meldung("Arena War", "Arena War AFK Script gestartet (GTA Hub)")
                    _starte_ablauf()
                    while True:                       # wie das Ende des Auto-Execute-Teils
                        _sleep(100)
                else:
                    return
            except _Neustart:
                # WatchdogCheck
                _wd_an = False
                eingabe.reset_all_keys(mit_win=True)
                winapi.eingaben_sperren(False)
                _restart_watchdog = zeit.jetzt()
                _rc_an, _rc_takt = True, zeit.jetzt() + 5000
                protokoll(f"Arena War: Watchdog -> GTA-Neustart ({'Winner' if mode else 'Helper'})")
                try:
                    ok = restart_gta(mode)
                    protokoll("Arena War: GTA-Neustart " + ("fertig" if ok else "nicht geschafft (Zeitlimit)"))
                except _NeuLaden:
                    _neu_laden_nach_timeout()
                    erster = False
                    continue
                _rc_an = False
                ini.schreiben(INI, PC, "Resume", "1")
            except _NeuLaden:
                _neu_laden_nach_timeout()
            erster = False                            # Reload
    except _Stopp:
        pass
    except Exception as e:
        protokoll(f"Arena War: Fehler {e!r}")
    finally:
        _wd_an = _rc_an = False
        winapi.eingaben_sperren(False)               # nur dieser Thread kann es wieder freigeben
        if not _panik:
            eingabe.reset_all_keys(mit_win=True)
            from Module import nacht
            nacht.aus_im_hintergrund("arena")         # F2 macht das selbst
        tasten.kuerzel.entsperren("arena")
        protokoll("Arena War: beendet")
        signale.aktualisieren()


def _neu_laden_nach_timeout() -> None:
    """restartCheck: restartGTA hängt seit 15 min."""
    global _rc_an
    _rc_an = False
    eingabe.reset_all_keys(mit_win=True)
    winapi.eingaben_sperren(False)
    ini.schreiben(INI, PC, "Resume", "1")
    signale.meldung("Timeout Error!", "restartGTA hat sich aufgehangen. Skript wird neu geladen...")
    protokoll("Arena War: restartGTA nach 15 min aufgegeben -> neu laden")
    _sleep(1500, pruefen=False)


def _wd_starten(periode: float) -> None:
    global _wd_an, _wd_takt, _wd_periode
    _wd_an, _wd_periode, _wd_takt = True, periode, zeit.jetzt() + periode


def _pruefen() -> None:
    """Statt AutoHotkeys Timer: wird vor jeder Aktion und beim Warten aufgerufen."""
    global _wd_an, _wd_takt, _rc_takt
    if _stopp:
        raise _Stopp()
    t = zeit.jetzt()
    if _wd_an and t >= _wd_takt:
        while _wd_takt <= t:
            _wd_takt += _wd_periode
        if t - _watchdog > watchdog_timeout:
            _wd_an = False
            raise _Neustart()
    if _rc_an and t >= _rc_takt:
        while _rc_takt <= t:
            _rc_takt += 5000
        if t - _restart_watchdog > 900000:
            raise _NeuLaden()


# ==============================================================================
# HAUPTSCHLEIFE (Hauptstart)
# ==============================================================================

def _hauptstart() -> None:
    global _watchdog
    while True:
        _watchdog = zeit.jetzt()
        park_mouse()
        while True:
            if finde_lang(M.Host, M.Host_DE):         # bin ich Host? ("Host" oben in der Spielerliste)
                if player_mode == 1:
                    joined = finde_lang(M.Joined2, M.Joined2_DE)
                else:
                    joined = finde_lang(M.Joined1, M.Joined1_DE)
                if joined and mode and winner_variant == 1:    # alle da -> Einstellungen bestätigen, Job starten
                    rsleep(600)
                    block(True)
                    win_activate_gta()
                    reset_all_keys()
                    druck(ENTER, 70, 200)
                    druck(UP, 70, 200)
                    druck(ENTER, 70, 500)
                    druck(UP, 70, 500)
                    send(ENTER, False)
                    rsleep(70)
                    send(ENTER, True)
                    block(False)
                    gta_passiv()
                    break
            if finde_lang(M.Team, M.Team_DE):         # Team-Auswahl ist da
                break
        park_mouse()
        while not finde_lang(M.Team, M.Team_DE):
            _sleep(100)

        rsleep(200)
        block(True)
        win_activate_gta()
        reset_all_keys()
        druck(UP, 70, 200)
        send(ENTER, False)
        rsleep(70)
        send(ENTER, True)
        park_mouse()
        while not finde_lang(M.Vehicle, M.Vehicle_DE):
            _sleep(100)

        rsleep(200)
        win_activate_gta()
        reset_all_keys()
        for _ in range(3):
            druck(LEFT, 70, 300)
        druck(UP, 70, 200)
        druck(ENTER, 70, 200)
        send(ENTER, False)
        rsleep(70)
        send(ENTER, True)
        block(False)
        gta_passiv()

        if not mode:                                  # nur Helper: Strg+W halten (Wheelie -> sterben)
            park_mouse()
            while True:
                r3 = finde(M.Three)
                r2 = finde(M.Two)
                r1 = finde(M.One)
                rg = finde(M.Go)
                if r3 or r2 or r1 or rg:
                    break
            rsleep(200)
            win_activate_gta()
            send(W, False)
            send(CTRL, False)
            while True:                               # bis Like/Dislike- oder Abstimmungs-Bildschirm
                lds = finde_lang(M.LDS, M.LDS_DE)
                vs = finde_lang(M.VS, M.VS_DE)
                if lds or vs:
                    break
            send(W, True)
            send(CTRL, True)
            gta_passiv()
        park_mouse()
        rsleep(200)
        while True:
            if finde_lang(M.LDS, M.LDS_DE):           # Like/Dislike: Dislike, damit der Timer übersprungen wird
                block(True)
                win_activate_gta()
                reset_all_keys()
                rsleep(100)
                send(SPACE, False)
                rsleep(70)
                send(SPACE, True)
                block(False)
                gta_passiv()
                break
            if finde_lang(M.VS, M.VS_DE):
                break
        park_mouse()
        while not finde_lang(M.VS, M.VS_DE):
            _sleep(100)

        block(True)
        win_activate_gta()
        reset_all_keys()
        rsleep(500)
        # Abstimmung: Carnage 2, Carnage 3, Hot Bomb 1–3, Carnage 1 (Reihenfolge wie im Original)
        for muster in (M.C2, M.C3, M.HB1, M.HB2, M.HB3, M.C1):
            r = finde(muster)
            if r:
                rsleep(200)
                gta_click(r.x, r.y)
                rsleep(200)
                x, y = winapi.maus_position()
                maus(x, y - 35)                       # Maus weg, sonst verdeckt sie die Jobs
                while finde_lang(M.VS, M.VS_DE):      # klicken, bis die Abstimmung weg ist
                    rsleep(200)
                    klick(False)
                    rsleep(200)
                    klick(True)
        block(False)
        gta_passiv()


# ==============================================================================
# restartGTA
# ==============================================================================

def restart_gta(is_winner: int) -> int:
    """Timings: RSleep(60) Tasten runter, 300 nach Tasten, 500 nach Enter im Tab, 700 Kacheln im
    Hauptmenü, 800 Online-Tabs, 1000 nach Esc, 3000 nach Ladebildschirm."""
    block(True)                                       # 1. keine manuellen Klicks
    _sleep(500)
    _fenster_schliessen("Rockstar Games Launcher")    # 2. GTA schließen
    _fenster_schliessen("UnrealWindow", "EpicGamesLauncher.exe")
    for n in ("LauncherLauncher.exe", "Launcher.exe", "PlayGTAV.exe", "RockstarService.exe",
              "RockstarErrorHandler.exe", "SocialClubHelper.exe", "GTA5_Enhanced.exe"):
        _prozess_schliessen(n)
    rsleep(20000)                                     # 3. Sicherheitspause
    apply_required_gta_settings()
    rsleep(5000)
    _pruefen()
    if launcher_mode != 1:                            # Steam-Konto (nur wenn im Hub vorgemerkt)
        from Module import konten
        if not konten.vor_gta_start():
            protokoll("Arena War: Steam-Konto – " + konten.fehler)
    os.startfile(EPIC_GTA if launcher_mode == 1 else "steam://rungameid/3240220")    # 4. starten
    start_time = zeit.jetzt()
    max_waiting_time = 300000

    # 5. Warten, bis das Hauptmenü da ist
    if not _win_wait_gta(120):
        return 0
    win_activate_gta()
    park_mouse()
    while True:
        mm = finde(M.GTA_MAINMENU) or finde(M.GTA_MAINMENU_ALT)
        skip = finde_lang(M.SKIP_Button, M.SKIP_BUTTON_DE)
        if zeit.jetzt() - start_time > max_waiting_time:
            return 0
        _sleep(100)
        if mm or skip:
            break
    _sleep(500)
    if skip:
        win_activate_gta()
        druck(ENTER, 60, 1000)
        while True:
            if finde(M.GTA_MAINMENU) or finde(M.GTA_MAINMENU_ALT):
                break
            _sleep(100)

    if not is_winner:                                 # Helper: Social Club öffnen, Einladung annehmen
        win_activate_gta()
        rsleep(2000)
        druck(HOME, 60, 1000)
        park_mouse()
        _social_club_einladung_annehmen()

    if is_winner:                                     # Winner lädt den Helper ein (der im Hauptmenü wartet)
        if winner_variant == 2:
            rsleep(1000)
            druck(HOME, 60, 1000)
            park_mouse()
            _social_club_einladung_annehmen()
        else:
            park_mouse()
            while True:
                druck(E, 60, 700)
                if finde(M.MAINMENU_Story):
                    break
            _sleep(1500)
            druck(ENTER, 60, 1000)
            park_mouse()
            while not finde(M.GTA_StoryModeLoadingScreen):
                _sleep(100)
            while finde(M.GTA_StoryModeLoadingScreen):
                _sleep(1000)
            _sleep(15000)

            druck(ESC, 60, 1000)
            for _ in range(5):
                druck(RIGHT, 60, 300)
            rsleep(800)
            druck(ENTER, 60, 800)
            druck(UP, 60, 300)
            druck(ENTER, 60, 500)
            druck(DOWN, 60, 300)
            druck(ENTER, 60, 500)
            druck(ENTER, 60, 3000)
            park_mouse()
            start_time = zeit.jetzt()
            while True:
                online = finde(M.GTAOnlineReached)
                weiter = finde(M.continueOnline)
                if weiter:
                    druck(ENTER, 60, 1000)
                if online:
                    break
                _sleep(100)
                druck(D, 70, 500)
                if zeit.jetzt() - start_time > max_waiting_time:
                    return 0

            rsleep(500)
            druck(ESC, 60, 1000)
            druck(RIGHT, 60, 1000)
            druck(ENTER, 60, 500)
            druck(ENTER, 60, 500)
            druck(DOWN, 60, 300)
            druck(ENTER, 60, 500)
            for _ in range(3):
                druck(DOWN, 60, 300)
            druck(ENTER, 60, 500)
            druck(ENTER, 60, 500)
            for _ in range(7):
                druck(DOWN, 60, 300)
            druck(ENTER, 60, 500)
            druck(ENTER, 60, 3000)

            if player_mode == 1:                      # Helper 2 einladen (nur 3 Spieler)
                park_mouse()
                while not finde_lang(M.Host, M.Host_DE):
                    _sleep(100)
                _spieler_einladen(name_of_helper2, helper2_name_sc, mit_pause_danach=True)

            if player_mode == 1:                      # Helper 1 einladen
                park_mouse()
                while not finde_lang(M.Joined1, M.Joined1_DE):
                    _sleep(100)
                rsleep(500)
            while not finde_lang(M.Host, M.Host_DE):
                _sleep(100)
            _spieler_einladen(name_of_helper, helper_name_sc, mit_pause_danach=False)

    block(False)
    gta_passiv()
    return 1


def _social_club_einladung_annehmen() -> None:
    """Social Club: Reiter "Social" -> Einladungen -> Annehmen (Helper bzw. Winner Variante 2)."""
    while True:
        social = finde_lang(M.SC_SOCIAL, M.SC_SOCIAL_DE)
        orange = finde_lang(M.SC_SOCIAL_Orange, M.SC_SOCIAL_Orange_DE)
        _sleep(100)
        if social or orange:
            break
    r = orange or social                              # wie X/Y im Original: der letzte Fund zählt
    _sleep(200)
    gta_click(r.x, r.y)
    _sleep(500)
    while not (r := finde_lang(M.SC_INVITES, M.SC_INVITES_DE)):
        _sleep(100)
    _sleep(200)
    gta_click(r.x, r.y)
    _sleep(500)
    while not (r := finde_lang(M.SC_ACCEPT, M.SC_ACCEPT_DE)):
        _sleep(100)
    _sleep(200)
    gta_click(r.x, r.y)
    _sleep(500)


def _spieler_einladen(name: str, string: str, mit_pause_danach: bool) -> None:
    """Social Club -> Spieler suchen -> Name tippen -> Spieler -> Aktionen -> Ins Spiel einladen."""
    druck(HOME, 100, 1000)
    _sleep(500)
    while True:
        social = finde_lang(M.SC_SOCIAL, M.SC_SOCIAL_DE)
        orange = finde_lang(M.SC_SOCIAL_Orange, M.SC_SOCIAL_Orange_DE)
        _sleep(100)
        if social or orange:
            break
    r = orange or social                              # wie X/Y im Original: der letzte Fund zählt
    _sleep(200)
    gta_click(r.x, r.y)
    rsleep(1000)
    while not (r := finde_lang(M.SC_FIND_PLAYER, M.SC_FIND_PLAYER_DE)):
        _sleep(100)
    _sleep(200)
    gta_click(r.x, r.y)
    _sleep(600)
    type_human(name)
    _sleep(150)
    druck(ENTER, 100, 1000)
    while not (r := finde(string)):
        _sleep(100)
    rsleep(200)
    gta_click(r.x, r.y)
    rsleep(200)
    while not (r := finde_lang(M.PLAYER_ACTIONS, M.PLAYER_ACTIONS_DE)):
        _sleep(100)
    rsleep(200)
    gta_click(r.x, r.y)
    rsleep(200)
    while not (r := finde_lang(M.INVITE_TO_GAME, M.INVITE_TO_GAME_DE)):
        _sleep(100)
    rsleep(200)
    gta_click(r.x, r.y)
    rsleep(200)
    rsleep(500)
    druck(ESC, 100, 2500)
    if mit_pause_danach:
        _sleep(500)


# ==============================================================================
# START (StarteAblauf) + EINSTELLUNGEN + FANCONTROL
# ==============================================================================

def _starte_ablauf() -> None:
    global _watchdog
    from Module import nacht
    nacht.an("arena")                                 # Lüfter/Licht – nur wenn angehakt
    _pruefen()
    apply_required_gta_settings()
    # F7-Logik direkt auslösen: Watchdog läuft sofort ab -> GTA-Neustart nach 500 ms
    _watchdog = zeit.jetzt() - 500000
    _wd_starten(500)


def ensure_settings_backup() -> None:
    if not os.path.exists(SETTINGS_BACKUP) and os.path.exists(SETTINGS):
        shutil.copyfile(SETTINGS, SETTINGS_BACKUP)


def apply_required_gta_settings() -> None:
    from Module import gtastart
    try:
        ensure_settings_backup()
    except OSError:
        pass
    for tag, wert in (("ScreenWidth", "1920"), ("ScreenHeight", "1080"), ("Windowed", "2"), ("FrameLimit", "30")):
        gtastart.xml_wert(tag, wert, SETTINGS)


def restore_original_gta_settings() -> bool:
    if os.path.exists(SETTINGS_BACKUP):
        try:
            shutil.copyfile(SETTINGS_BACKUP, SETTINGS)
            return True
        except OSError:
            pass
    return False


def set_fan_control_profile(profil: str, frei: bool = False) -> None:
    """FanControl beenden, Profil als Default.json einsetzen, FanControl versteckt starten.
    frei=True: Wartezeiten ohne Stopp-Prüfung (für F2)."""
    if not os.path.exists(profil):
        protokoll(f"Arena War: FanControl-Profil nicht gefunden: {profil}")
        return
    if not os.path.exists(FC_DEFAULT):
        protokoll(f"Arena War: FanControl-Default nicht gefunden: {FC_DEFAULT}")
        return
    _prozess_schliessen("FanControl.exe")
    bis = zeit.jetzt() + 5000                         # WinWaitClose ahk_exe FanControl.exe,, 5
    while winapi.finde_fenster(("fancontrol.exe",)) and zeit.jetzt() < bis:
        _sleep(50, pruefen=not frei)
    _sleep(500, pruefen=not frei)
    try:
        shutil.copyfile(profil, FC_DEFAULT)
    except OSError as e:
        protokoll(f"Arena War: FanControl-Profil nicht kopiert: {e}")
    _starten(FC_EXE, FC_DIR, 0)                       # versteckt
    _sleep(1500, pruefen=not frei)


# ==============================================================================
# HELFER (wie im Original)
# ==============================================================================

def _sleep(ms: float, pruefen: bool = True) -> None:
    """Wie AutoHotkeys Sleep(ms) – gleiche echte Dauer (Lib\\zeit.py)."""
    ende = zeit.jetzt() + zeit.ahk(ms)
    while True:
        if pruefen:
            _pruefen()
        rest = ende - zeit.jetzt()
        if rest <= 0:
            return
        zeit.schlafen(min(50, rest))


def rsleep(target: float) -> None:
    """Varianz: 10 % des Zielwerts oder mindestens 10 ms."""
    _sleep(zeit.zufall(target))


def send(vk: str, hoch: bool) -> None:
    _pruefen()
    eingabe.send(vk, hoch)


def druck(vk: str, halten: float, warten: float) -> None:
    """Send {vk Down}, RSleep(halten), Send {vk Up}, RSleep(warten)"""
    send(vk, False)
    rsleep(halten)
    send(vk, True)
    rsleep(warten)


def block(an: bool) -> None:
    if an:
        _pruefen()
    winapi.eingaben_sperren(an)


def reset_all_keys() -> None:
    _pruefen()
    eingabe.reset_all_keys(mit_win=True)


def win_activate_gta() -> None:
    _pruefen()
    h = winapi.finde_fenster(winapi.GTA_ENHANCED)
    if h:
        vorne = winapi.ist_aktiv(h)
        eingabe.win_activate(h)
        if not vorne:                                 # 12.12.: GTA war im Hintergrund (gta_passiv) ->
            winapi.warte_aktiv(h, 5)                  # wie Cashflows focus_gta warten, bis es vorne ist,
            _sleep(500)                               # + 500 ms, sonst gehen die ersten Tasten verloren.
                                                      # War GTA schon vorne: wie im Original, ohne Pause.


def gta_passiv() -> None:
    """Gerade keine Eingaben: GTA nicht mehr vorne (Desktop) – läuft sichtbar und stumm weiter."""
    _pruefen()
    winapi.gta_passiv()


def _win_wait_gta(sekunden: float) -> bool:
    bis = zeit.jetzt() + sekunden * 1000
    while not winapi.finde_fenster(winapi.GTA_ENHANCED):
        if zeit.jetzt() > bis:
            return False
        _sleep(50)
    zeit.ahk_sleep(eingabe.WIN_DELAY)
    return True


def finde(text: str):
    _pruefen()
    try:
        return bild.finde(bild.bildschirm(0, 0, 4001, 4001), text, True)
    except ValueError as e:                           # z. B. FindText-String in einem Modus, den der Hub nicht kann
        if text not in _fehler_gemeldet:
            _fehler_gemeldet.add(text)
            protokoll(f"Arena War: FindText-String unbrauchbar ({e}): {text[:40]}…")
        return None


def finde_lang(en: str, de: str = ""):
    return (en and finde(en)) or (de and finde(de)) or None


def maus(x: int, y: int) -> None:
    _pruefen()
    winapi.maus_bewegen(x, y)


def klick(hoch: bool) -> None:
    """Click, Down / Click, Up (SendInput, ohne Pause)"""
    _pruefen()
    eingabe.send("lbutton", hoch)


def park_mouse() -> None:
    maus(15, winapi.hauptbildschirm()[1] // 2)
    rsleep(120)


def gta_click(x: int, y: int) -> None:
    maus(x, y)
    rsleep(250)                                       # kurze Pause vor dem Klick
    _pruefen()
    eingabe.send_event("lbutton", False)
    _sleep(random.randint(80, 130))                   # so lange bleibt die Taste gedrückt
    eingabe.send_event("lbutton", True)
    rsleep(300)                                       # Pause nach dem Klick


def type_human(text: str) -> None:
    """Buchstabe für Buchstabe (SendEvent, Tastenpause 10/10), dazwischen 50–110 ms."""
    for ch in text:
        _pruefen()
        eingabe.send_event_zeichen(ch, 10, 10)
        _sleep(random.randint(50, 110))


def _prozess_schliessen(name: str) -> None:
    """Wie "Process, Close": den ersten Prozess dieses Namens beenden."""
    low = name.lower()
    for p in psutil.process_iter(["name"]):
        if (p.info.get("name") or "").lower() != low:
            continue
        if low == "launcher.exe":
            try:
                if "\\rockstar games\\" not in (p.exe() or "").lower():
                    continue
            except (psutil.Error, OSError):
                continue
        try:
            p.kill()
        except (psutil.Error, OSError):
            pass
        return


def _fenster_schliessen(klasse: str, exe: str = "") -> None:
    """WinClose ahk_class …  (danach SetWinDelay wie bei AutoHotkey)"""
    for h in winapi.fenster_liste():
        if winapi.fenster_klasse(h) == klasse and (not exe or winapi.prozess_name(winapi.fenster_pid(h)) == exe.lower()):
            winapi.schliessen(h)
            zeit.ahk_sleep(eingabe.WIN_DELAY)
            return


def _starten(pfad: str, ordner, anzeige: int) -> None:
    """Programm starten (anzeige: 0 = versteckt, 7 = minimiert ohne Fokus)."""
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = anzeige
        subprocess.Popen([pfad], cwd=ordner or os.path.dirname(pfad), startupinfo=si,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP,
                         close_fds=True)
    except OSError as e:
        protokoll(f"Arena War: {os.path.basename(pfad)} startet nicht: {e}")
