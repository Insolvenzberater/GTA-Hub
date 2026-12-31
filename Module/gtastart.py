"""GTA-Start – GTA hochfahren und bis in eine Einladungssitzung von GTA Online durchklicken.

Für Cashflow (GTA zu oder abgestürzt) und Arena War; das Schließen nutzen auch Anti-Save und der Kontowechsel.

Neu gebaut am 25.12. (vorher 1:1 das Arena-War-Skript mit festen Wartezeiten und Bildschnipseln für 1920×1080):
  - Auflösung egal: Texte liest die Windows-Texterkennung, die Lebensleiste zählt im Verhältnis zur Bildhöhe
    (Lib\\gtascreen.py). Jeder Menüpunkt wird erst gedrückt, wenn er wirklich markiert ist.
  - Im Hintergrund: GTA lädt hinter deinen Fenstern. Nach vorne kommt es nur für die Tasten (Story-Kachel ~2 s,
    Sitzung wählen ~5 s, Kontrolle ~2 s); nur dann sind Maus und Tastatur gesperrt.
  - AFK: gleich als Fenster 1024×768 mit 60 FPS an deinem Platz (gtawindow.ziel) – kein Umstellen hinterher.
  - Abstürze: Fehlerfenster von GTA, verschwundenes Spiel oder zu lange nichts -> alles zu und nochmal (VERSUCHE).
Weg: Hauptmenü -> Story laden -> Pausenmenü -> Online -> Sitzung nur für Spieler mit Einladung. Direkt über „Freier
Modus“ landet man in einer öffentlichen Sitzung und es dauert länger (gemessen: 69 s + Wechsel 24 s statt 55 s).

Gemessen (25.12., 1024×768): Start -> Fenster 42 s, -> Hauptmenü 78–80 s (das Intro lässt sich nicht abkürzen),
Story 20 s, Menü 5 s, Online 28 s. Schließen, bis Steam GTA freigibt: 3 s.

Hintergrundmodus: Eingaben über den virtuellen Controller, GTA kommt gar nicht nach vorne (Enter = A, Esc = Start,
E = RB, Pfeile = Steuerkreuz).
"""
import os
import re
import shutil
import time
import winreg

import psutil

from Lib import vision, sendkeys, gta, gtascreen, paths, signals, steamhold, winapi, clock
from Lib.log import protokoll
from Lib.language import ue


class Stopp(Exception):
    """Schluss: gestoppt oder etwas, das auch beim nächsten Versuch nicht klappt."""


class Nochmal(Exception):
    """GTA hängt oder ist abgestürzt -> alles zu und von vorn (höchstens VERSUCHE mal)."""


laeuft = False
abbruch = False
schritt = ""
fehler = ""
ende = 0.0
gesichert = False
pad = None                       # vigem.Pad = Hintergrundmodus, None = Tastatur
vorher_fenster = 0               # dein zuletzt aktives Fenster (Fokus zurück)
fenster_seit = 0.0
nutzer_drin = False
beginn = 0.0

PADTASTE = {"Enter": "A", "Esc": "Start", "BackSpace": "B", "E": "RB", "Right": "Right", "Up": "Up", "Down": "Down"}
TASTE = {"Enter": "vk0Dsc1C", "Esc": "vk1Bsc01", "BackSpace": "vk08sc0E", "E": "vk45sc12", "Right": "vk27sc14D", "Up": "vk26sc148",
         "Down": "vk28sc150"}
PAD_HALTEN = 100                 # wie Cashflow: GTA im Hintergrund hat weniger FPS
RB_MAX = 20                      # Controller: so oft RB, bevor "kommt nicht an"
FOKUS_GRAB = 15000               # so lange nach dem Fenster holt GTA sich selbst den Fokus
BILD_DATEI = paths.daten("gta-start-screen.png")
MENUE_BILD = paths.daten("gta-start-menu-")      # + 1.png / 2.png

VERSUCHE = 3                     # so oft wird GTA gestartet, bevor der Hub aufgibt
MAX_GESAMT = 1800000             # ms: alle Versuche zusammen
MAX_FENSTER = 300000             # ms ohne Fenster (der Rockstar-Launcher kann vorher ein GTA-Update laden) – normal 42 s
MAX_MENUE = 180000               # Fenster -> Hauptmenü, normal 38 s
MAX_STORY = 150000               # Story laden, normal 20 s
MAX_ONLINE = 240000              # Online laden, normal 28 s
SCHAUEN = 300                    # Abstand zwischen zwei Blicken auf GTA
FOKUS_PAUSE = 450                # GTA vorne -> erste Taste (gemessen: nichts nötig; Reserve wie Cashflow)
STORY_STABIL = 1500              # Lebensleiste so lange am Stück da = Story geladen
LEISTE_WEG = 5000                # Online: erst so lange weg (Laden) …
ONLINE_STABIL = 2000             # … dann so lange am Stück wieder da
AFK_WERTE = {"ScreenWidth": "1024", "ScreenHeight": "768", "Windowed": "1", "FrameLimit": "60"}

STUFEN = ["GTA + Launcher schließen", "GTA starten", "Hauptmenü", "Story-Modus",
          "Einladungssitzung wählen", "GTA Online lädt"]
stufe_nr = 0
stufe_ab = [0.0] * len(STUFEN)
stufe_bis = 0.0
zuletzt = ""

SETTINGS = paths.SETTINGS
SETTINGS_VORHER = os.path.join(paths.GTA_ORDNER, "settings_vor-hub-start.xml")
MARKER = paths.daten("gta-settings-restore.txt")   # da = noch offen
STEAM_APP = 3240220
EPIC_URL = ("com.epicgames.launcher://apps/b0cd075465c44f87be3b505ac04a2e46%3A122e5e90b7b8424d930be8bc1a7e05fb"
            "%3A8769e24080ea413b8ebca3f1b8c50951?action=launch&silent=true")

klein = False                    # AFK: Fenster 1024×768 an deinem Platz
hinten = True                    # GTA lädt im Hintergrund (False = bleibt vorne: Arena War)
versteckt = False                # 1.4.9: … und steht dabei unsichtbar neben dem Bildschirm (Controller)
VERSTECK_NACH = 1500             # ms nach dem Erscheinen des Fensters
versuch = 0
_halt = None                     # Aufrufer: True = abbrechen
_bei_esc = None                  # Esc 1 s gehalten, während GTA vorne ist
_vor_start = None                # Aufrufer schreibt settings.xml selbst (Arena War)
_vorne = False                   # GTA ist gerade absichtlich vorne (Tasten)
_fenster_war_da = False
_geprueft = 0.0
_rauswurf = False                # GTA hatte dich wegen Untätigkeit rausgeworfen (AFK-Bildschirm)


def ausfuehren(launcher: int, padd=None, als_fenster: bool = False, im_hintergrund: bool = True, bis: str = "online",
               halt=None, bei_esc=None, vor_start=None, laeuft_schon: bool = False, unsichtbar: bool = False) -> bool:
    """padd = vigem.Pad -> Controller, None -> Tastatur (GTA kommt nur für die Tasten nach vorne).
    als_fenster: 1024×768 mit 60 FPS an deinem Platz. bis: "online" oder "menue" (Hauptmenü).
    laeuft_schon: GTA ist offen, aber nicht (mehr) online (Verbindung weg) -> erst ohne Neustart zurück.
    unsichtbar: GTA steht dabei neben dem Bildschirm (nur mit Controller).
    -> True, wenn GTA so weit ist (sonst steht der Grund in fehler)."""
    global laeuft, abbruch, fehler, pad, vorher_fenster, fenster_seit, nutzer_drin, ende, beginn, stufe_bis, schritt
    global klein, hinten, versteckt, versuch, _halt, _bei_esc, _vor_start
    if laeuft:
        return False
    laeuft, abbruch, fehler, pad = True, False, "", padd
    klein, hinten, _halt, _bei_esc, _vor_start = als_fenster, im_hintergrund, halt, bei_esc, vor_start
    versteckt = unsichtbar and im_hintergrund and padd is not None
    vorher_fenster = winapi.vordergrund()
    fenster_seit, nutzer_drin = 0.0, False
    ende = clock.jetzt() + MAX_GESAMT
    beginn = clock.jetzt()
    protokoll(f"===== GTA-Start ({'Controller' if pad else 'Tastatur'}, {'Epic' if launcher == 1 else 'Steam'}"
              f"{', kleines Fenster' if klein else ''}{', unsichtbar' if versteckt else ', im Hintergrund' if hinten else ''}) =====")
    ok = False
    try:
        for versuch in range(1, VERSUCHE + 1):
            stufen_reset()
            try:
                ablauf(launcher, bis, laeuft_schon and versuch == 1 and bool(_gta_hwnd()))
                ok = True
                break
            except Nochmal as e:
                kontrollbild("Versuch " + str(versuch))
                fehler = str(e)
                log(f"Versuch {versuch}/{VERSUCHE}: {e}")
            finally:
                _loslassen()
    except Stopp as e:
        fehler = str(e)
    except Exception as e:
        fehler = f"Fehler: {e!r} (Zeile {e.__traceback__.tb_lineno if e.__traceback__ else 0})"
    finally:
        stufe_bis = clock.jetzt()
        if ok:
            fehler = ""
            log("ONLINE erreicht" if bis == "online" else "Hauptmenü erreicht")
        else:
            log("ABBRUCH: " + fehler)
            kontrollbild("Abbruch")
        if pad:
            try:
                pad.reset()
            except Exception:
                pass
        else:
            _loslassen()
        pad = None
        einstellungen_zurueck()
        laeuft = False
        schritt = ""
    return ok


def ablauf(launcher: int, bis: str, ohne_neustart: bool = False) -> None:
    if ohne_neustart:
        ort = _einordnen()
        if ort == "online":
            if _rauswurf:
                _in_einladung()
            return
    else:
        _hochfahren(launcher)
        ort = "menue"
        if bis == "menue":
            return

    # --- 4. Story-Modus laden, 5. Sitzung wählen, 6. online ---
    if ort == "menue":
        stufe("Story-Modus lädt", 4)
        _story_waehlen()
        _warten_leiste(0, STORY_STABIL, MAX_STORY, "Der Story-Modus lädt nicht")
        log("Story erreicht (Lebensleiste)")
    for mal in (1, 2):
        stufe("Wechsel zu GTA Online", 5)
        _sitzung_waehlen()
        stufe("GTA Online lädt", 6)
        _warten_leiste(LEISTE_WEG, ONLINE_STABIL, MAX_ONLINE, "GTA Online lädt nicht")
        wo = _wo_bin_ich()
        if wo != "story":
            return                                     # in der Lobby bleiben
        log("Noch im Story-Modus" + (" – nochmal" if mal == 1 else ""))
    raise Nochmal("GTA Online lässt sich nicht betreten (zurück im Story-Modus)")


def _in_einladung() -> None:
    """Nach dem AFK-Rauswurf lädt GTA in irgendeine Sitzung -> in eine Einladungssitzung, wie bei jedem Start. Geht das
    Menü nicht, bleibt er, wo er ist: online ist er ja."""
    stufe("Wechsel in eine Einladungssitzung", 5)
    try:
        _sitzung_waehlen(online=True)
    except Nochmal as e:
        log(f"{e} – bleibe in dieser Sitzung")
        return
    stufe("GTA Online lädt", 6)
    _warten_leiste(LEISTE_WEG, ONLINE_STABIL, MAX_ONLINE, "GTA Online lädt nicht")


def _einordnen() -> str:
    """Wo steht das laufende GTA? "menue" / "story" / "online" – Hinweisseiten bestätigt der Hub."""
    global _fenster_war_da, fenster_seit, _rauswurf
    _fenster_war_da, fenster_seit, _rauswurf = True, 1.0, False
    stufe("Schaue, wo GTA gerade steht", 3)
    bis = clock.jetzt() + 45000
    while clock.jetzt() < bis:
        s = sicht()
        if gtascreen.hauptmenue(s):
            return "menue"
        if gtascreen.hinweisseite(s):
            log("Hinweis von GTA: " + s.text())
            _rauswurf = _rauswurf or gtascreen.rausgeworfen(s)
            with Vorne():
                taste("Enter", 60, 800)
            bis = clock.jetzt() + MAX_ONLINE            # danach lädt GTA erst wieder
        elif gtascreen.leiste(s.bgr) or gtascreen.pausenmenue(s):
            wo = _wo_bin_ich()
            if wo:
                return wo
        schlaf(700)
    raise Nochmal("Nicht zu erkennen, wo GTA steht")


def _hochfahren(launcher: int) -> None:
    """GTA zu -> gestartet -> Hauptmenü."""
    global fenster_seit, nutzer_drin, _fenster_war_da
    # --- 1. Alles schließen, warten, bis Steam es merkt ---
    _fenster_war_da = False
    _launcher_mal.clear()
    stufe_beginnt(1, "Prüfe, ob noch etwas von GTA läuft")
    alles_zu(launcher)
    fenster_seit, nutzer_drin = 0.0, False            # zählt erst ab dem neuen Fenster

    # --- 2. Steam-Konto (nur wenn im Hub bestätigt vorgemerkt), Einstellungen + starten ---
    if launcher != 1:
        from Module import accounts
        if accounts.wechsel_offen():
            stufe("Steam-Konto wechseln", 2)
        if not accounts.vor_gta_start(melden=log, halt=lambda: abbruch):
            raise Stopp("Steam-Konto: " + accounts.fehler)
    if _vor_start:
        _vor_start()
    else:
        einstellungen_setzen()
    stufe(f"Start über {'Epic' if launcher == 1 else 'Steam'}", 2)
    os.startfile(EPIC_URL if launcher == 1 else f"steam://rungameid/{STEAM_APP}")
    _warten(_gta_hwnd, MAX_FENSTER, "Kein GTA-Fenster gekommen", takt=100)
    _fenster_war_da = True
    log("GTA-Fenster da")
    fenster_seit = fenster_seit or clock.jetzt()
    if klein:
        from Module import gtawindow
        gtawindow.vom_start(_gta_hwnd())
    if hinten or pad:
        fokus_wache()                                  # GTA gleich wieder nach hinten
    if pad:                                            # Hintergrundmodus: erst jetzt, vorher ginge Steam dafür auf
        steamhold.loslassen("cashflow")                # beim Spielstart wählt Steam neu -> Befehl nochmal schicken
        steamhold.festhalten("cashflow")

    # --- 3. Hauptmenü oder "Überspringen" (Werbung für GTA+) ---
    stufe("Warte auf Hauptmenü", 3)

    def menue_da():
        s = sicht()
        if s.hat(gtascreen.UEBERSPRINGEN) and not gtascreen.hauptmenue(s):
            log("'Überspringen' gefunden")
            with Vorne():
                taste("Enter", 60, 600)
            return False
        return gtascreen.hauptmenue(s)
    _warten(menue_da, MAX_MENUE, "Das Hauptmenü kommt nicht")
    log("Hauptmenü gefunden")


# ==============================================================================
# SCHRITTE IM MENÜ
# ==============================================================================

class Vorne:
    """GTA kurz nach vorne holen, Tasten drücken, danach wieder nach hinten. Nur in dieser Zeit sind Maus und
    Tastatur gesperrt (Esc 1 s halten = abbrechen). Controller: nichts davon nötig."""

    def __enter__(self):
        global _vorne, vorher_fenster
        if pad:
            return self
        h = _gta_hwnd()
        if not h:
            raise Nochmal("GTA ist weg")
        aktiv = winapi.vordergrund()
        if aktiv != h and aktiv and brauchbar(aktiv):
            vorher_fenster = aktiv
        _vorne = True
        from Lib import hotkeys
        hotkeys.kuerzel.sperren("gtastart", _esc, True)
        winapi.eingaben_sperren(True)
        for _ in range(4):
            if winapi.gta_aktiv():
                break
            winapi.aktivieren(h)
            winapi.warte_aktiv(h, 1.5)
        else:
            raise Nochmal("GTA kommt nicht nach vorne")
        sendkeys.reset_all_keys()
        schlaf(FOKUS_PAUSE)
        return self

    def __exit__(self, *_):
        if not pad:
            _loslassen()
            if hinten and not nutzer_drin:
                nach_hinten()
        return False


def _loslassen() -> None:
    """Sperre weg, keine Taste bleibt gedrückt."""
    global _vorne
    if not _vorne:
        return
    _vorne = False
    sendkeys.reset_all_keys()
    winapi.eingaben_sperren(False)
    from Lib import hotkeys
    hotkeys.kuerzel.entsperren("gtastart", True)


def _esc() -> None:
    global abbruch
    if _bei_esc:
        _bei_esc()
    else:
        abbruch = True


def nach_hinten() -> None:
    """GTA hinter die anderen Fenster (nicht minimieren: ohne Bild sieht der Hub nichts), Fokus zurück."""
    h = _gta_hwnd()
    if not h or winapi.vordergrund() != h:
        return
    ziel = vorher_fenster if vorher_fenster != h and brauchbar(vorher_fenster) else naechstes_fenster(h)
    winapi.nach_hinten(h)
    if ziel:
        winapi.aktivieren(ziel)
    else:
        winapi.gta_passiv(0)                           # sonst Desktop


def _story_waehlen() -> None:
    """Hauptmenü: E bis der Reiter „Story-Modus“ markiert ist, Enter, bis das Menü weg ist."""
    for mal in range(4):
        with Vorne():
            n = 0
            while True:
                s = sicht()
                if s.markiert(gtascreen.STORY, 0, .35):
                    break
                if n and not gtascreen.hauptmenue(s) and not gtascreen.hinweisseite(s):
                    break                              # lädt schon
                if n >= RB_MAX:
                    if pad:
                        raise Stopp(f"Controller kommt bei GTA nicht an ({n}x RB ohne Wirkung). Ist Steam Input für GTA "
                                    "an? Steam → GTA V Enhanced → Eigenschaften → Controller")
                    raise Nochmal("Die Story-Kachel lässt sich nicht markieren")
                taste("E", 60, 250)
                n += 1
            if mal == 0:
                log(f"Story-Kachel markiert nach {n}x {'RB' if pad else 'E'}")
            schlaf(350)                                # Kachel blendet noch ein
            taste("Enter", 60, 300)
            bis = clock.jetzt() + 5000
            while clock.jetzt() < bis:
                if not gtascreen.hauptmenue(sicht()):
                    log("Story lädt")
                    return
                schlaf(150)
        log("Hauptmenü noch da – drücke Enter noch einmal")
    raise Nochmal("Der Story-Modus startet nicht")


def _zeile_markieren(muster: str, richtung: str, blind, oben: float = 0.0, unten: float = 1.0, hoechstens: int = 6) -> bool:
    """Taste, bis die Zeile mit muster weiß markiert ist. Andere Spielsprache (Text nirgends zu lesen): blind so oft
    wie auf Deutsch gezählt (None = dann lieber gar nicht). False = steht da, lässt sich aber nicht markieren."""
    for i in range(hoechstens + 1):
        s = sicht()
        if s.markiert(muster, oben, unten):
            return True
        if i == 0 and s.gelesen and s.zeilen and not s.hat(muster, oben, unten):
            for _ in range(4):                         # evtl. noch nicht gezeichnet
                schlaf(250)
                s = sicht()
                if s.hat(muster, oben, unten):
                    break
            else:
                if blind is None or gtascreen.laden(s) or s.hat(gtascreen.LESBAR):
                    # 26.12.2026: Das Menü war lesbar, nur der Reiter nicht – blind landete er im Rockstar-Store
                    log(f"Text „{muster}“ nicht gefunden – drücke nicht blind weiter")
                    kontrollbild("nicht gefunden")
                    return False
                log(f"Text „{muster}“ nicht gefunden – gehe nach der Reihenfolge")
                for _ in range(blind):
                    taste(richtung, 60, 400)
                return True
        if i < hoechstens:
            taste(richtung, 60, 140)
    return False


def _sitzung_waehlen(online: bool = False) -> None:
    """Pausenmenü -> Reiter Online -> „GTA Online spielen“ / „Neue Sitzung finden“ -> „Sitzung nur für Spieler mit
    Einladung“ -> bestätigen. Enter nur auf der richtigen Zeile (05.12.: blind war der Hub 2× öffentlich gelandet).
    online: aus GTA Online heraus – dort steht unten in der Liste „Spiel beenden“, also nie blind."""
    for mal in range(3):
        with Vorne():
            if not gtascreen.pausenmenue(sicht()):
                taste("Esc", 60, 350)
            if _kurz(lambda: gtascreen.pausenmenue(sicht()), 4000) \
                    and _zeile_markieren(gtascreen.ONLINE, "Right", 5, 0, .35, 10):
                schlaf(200)
                taste("Enter", 60, 350)                # in die Liste
                if _zeile_markieren(gtascreen.GTA_ONLINE, "Up", None if online else 1, .2):
                    kontrollbild("soll 'GTA Online spielen' markiert sein", MENUE_BILD + "1.png")
                    taste("Enter", 60, 300)
                    _kurz(lambda: sicht().hat(gtascreen.EINLADUNG, .2), 4000)
                    if _zeile_markieren(gtascreen.EINLADUNG, "Down", None if online else 1, .2):
                        kontrollbild("soll 'Sitzung nur auf Einladung' markiert sein", MENUE_BILD + "2.png")
                        taste("Enter", 60, 250)
                        _kurz(lambda: gtascreen.hinweisseite(sicht()), 4000)
                        taste("Enter", 60, 400)        # „Bist du sicher …?“
                        if _kurz(lambda: not gtascreen.hinweisseite(sicht()), 3000):
                            log("Einladungssitzung gewählt")
                            return
            log("Das Pausenmenü reagiert anders als erwartet. Der Hub schließt es und versucht es noch einmal.")
            for _ in range(4):                         # alles zu – mit der Rücktaste, Esc macht es sonst wieder auf
                if gtascreen.leiste(bild_jetzt()):
                    break
                taste("BackSpace", 60, 700)
    raise Nochmal("Die Einladungssitzung lässt sich nicht auswählen")


def _wo_bin_ich() -> str:
    """Pausenmenü kurz auf: „Grand Theft Auto Online“ oder „… V“? -> "online" / "story" / "" (nicht zu lesen)."""
    wo = ""
    with Vorne():
        for _ in range(3):
            taste("Esc", 60, 350)
            _kurz(lambda: gtascreen.pausenmenue(sicht()), 2500)
            wo = gtascreen.pausenmenue(sicht())
            if wo:
                break
        for _ in range(3):
            if gtascreen.leiste(bild_jetzt()):
                break
            taste("BackSpace", 60, 500)
    log({"online": "Kontrolle: GTA Online", "story": "Kontrolle: Story-Modus"}.get(wo, "Kontrolle: Pausenmenü nicht zu lesen"))
    return wo


# ==============================================================================
# WARTEN
# ==============================================================================

def bild_jetzt():
    auf = aufnahme()
    return auf.bgra[:, :, :3] if auf is not None else None


def sicht() -> "gtabild.Sicht":
    s = gtascreen.Sicht(bild_jetzt())
    if s.bgr is not None and not s.gelesen:
        from Lib import ocr
        if ocr.sprache_fehlt():
            raise Stopp("Die Texterkennung von Windows fehlt. Klick unter Autos auf „Garagen scannen“, dann installiert der Hub sie.")
        ocr.nochmal()
    return s


def _kurz(was, ms: float) -> bool:
    """Bis was() wahr ist, höchstens ms."""
    bis = clock.jetzt() + ms
    while not was():
        if clock.jetzt() >= bis:
            return False
        schlaf(80)
    return True


def _warten(was, ms: float, grund: str, takt: float = SCHAUEN) -> None:
    bis = clock.jetzt() + ms
    while not was():
        if clock.jetzt() >= bis:
            raise Nochmal(f"{grund} ({round(ms / 1000)} s)")
        schlaf(takt)


def _warten_leiste(weg: float, stabil: float, ms: float, grund: str) -> None:
    """Bis die Lebensleiste stabil da ist – mit weg > 0 muss sie vorher so lange gefehlt haben (= es wird geladen).
    Geht an jedem Spawnpunkt. Hinweisseiten („Verbindung …“) bestätigt der Hub."""
    bis = clock.jetzt() + ms
    weg_seit = da_seit = 0.0
    war_weg = weg <= 0
    naechster_text = 0.0
    while True:
        jetzt = clock.jetzt()
        if gtascreen.leiste(bild_jetzt()):
            weg_seit = 0.0
            da_seit = da_seit or jetzt
            if war_weg and jetzt - da_seit >= stabil:
                return
        else:
            da_seit = 0.0
            weg_seit = weg_seit or jetzt
            if not war_weg and jetzt - weg_seit >= weg:
                war_weg = True
                log("Lädt …")
            if jetzt >= naechster_text:
                naechster_text = jetzt + 1500
                s = sicht()
                if gtascreen.laden(s):
                    with Vorne():
                        _laden_zu()
                if gtascreen.hinweisseite(s):
                    log("Hinweis von GTA: " + s.text())
                    kontrollbild("Hinweis")
                    with Vorne():
                        taste("Enter", 60, 500)
                elif jetzt - weg_seit > 8000 and gtascreen.hauptmenue(s):
                    raise Nochmal("GTA ist zurück im Hauptmenü")
        if jetzt >= bis:
            raise Nochmal(f"{grund} ({round(ms / 1000)} s)")
        schlaf(SCHAUEN)


def gta_fehlerfenster() -> str:
    """Text eines Fehlerfensters von GTA/Rockstar („ERR_GEN_ZLIB_1 …“, „… funktioniert nicht mehr“) oder ""."""
    for h in winapi.fenster_liste():
        try:
            name = os.path.basename(winapi.prozess_pfad(winapi.fenster_pid(h))).lower()
            if name == "rockstarerrorhandler.exe" or (winapi.fenster_klasse(h) == "#32770"
                                                      and name in ("gta5_enhanced.exe", "gta5_enhanced_be.exe", "playgtav.exe",
                                                                   "gta5.exe", "launcher.exe")):
                return " ".join((winapi.fenster_titel(h) + ": " + winapi.kinder_text(h)).split())[:240] or name
        except Exception:
            continue
    return ""


def _absturz_pruefen() -> None:
    """Etwa jede Sekunde: Fehlerfenster? Spiel weg? (25.12.: „ERR_GEN_ZLIB_1“ – der Start wartete stur weiter.)"""
    global _geprueft
    if clock.jetzt() - _geprueft < 1000 or stufe_nr < 2:
        return
    _geprueft = clock.jetzt()
    text = gta_fehlerfenster()
    if text:
        raise Nochmal("GTA meldet einen Fehler – " + text)
    if _fenster_war_da and not _gta_hwnd():
        if not any(n == "GTA5_Enhanced.exe" for n, _ in gta_prozesse()):
            raise Nochmal("GTA ist abgestürzt (Fenster und Spiel sind weg)")


# ==============================================================================
# STUFEN + PROTOKOLL + KONTROLLBILD
# ==============================================================================

def stufe(text: str, nr: int = 0) -> None:
    """nr = neue Stufe in der Hub-Liste (0 = Unterschritt der aktuellen Stufe)"""
    global schritt, zuletzt
    schritt = text
    g = fenster_groesse()
    log("-> " + text + (f"   (GTA-Fenster {g[0]}x{g[1]})" if g[0] else ""))
    if nr:
        stufe_beginnt(nr, text)
    else:
        zuletzt = text


def stufe_beginnt(nr: int, text: str) -> None:
    global stufe_nr, zuletzt
    stufe_nr = nr
    stufe_ab[nr - 1] = clock.jetzt()
    zuletzt = text


def stufen_reset() -> None:
    global stufe_nr, stufe_bis, zuletzt, stufe_ab
    stufe_nr, stufe_bis, zuletzt = 0, 0.0, ""
    stufe_ab = [0.0] * len(STUFEN)


def fenster_groesse() -> tuple:
    h = _gta_hwnd()
    r = winapi.innen_rechteck(h) if h else None
    return (r[2], r[3]) if r else (0, 0)


def log(text: str, zeigen: bool = True) -> None:
    global zuletzt
    if zeigen and not text.startswith("-> "):
        zuletzt = text
    fokus = ("   [GTA hat Fokus]" if winapi.ist_aktiv(_gta_hwnd()) else "") if pad else ""
    protokoll(f"GTA-Start +{int((clock.jetzt() - beginn) // 1000):4}s  {text}{fokus}")


def kontrollbild(grund: str, datei: str = "") -> None:
    """Nimmt GTA jetzt frisch auf und speichert das Bild (überschreibt das letzte)."""
    datei = datei or BILD_DATEI
    try:
        auf = aufnahme()
        if auf is None or not auf.speichern(datei):
            return
        log(f"Kontrollbild {os.path.basename(datei)} ({grund})", False)
    except Exception:
        pass


# ==============================================================================
# HILFSFUNKTIONEN (wie im Arena-War-Skript)
# ==============================================================================

def _gta_hwnd() -> int:
    return winapi.finde_fenster(winapi.GTA_ENHANCED)


def aufnahme():
    """Direkt aus dem GTA-Fenster (PrintWindow) – klappt auch, wenn GTA verdeckt ist. Minimiert gibt es kein Bild."""
    h = _gta_hwnd()
    return vision.fenster(h) if h else None


def _laden_zu() -> None:
    """Rockstar-Store offen: nur schließen, nie etwas bestätigen, dann den ganzen Versuch abbrechen."""
    kontrollbild("Rockstar-Store offen")
    for k in ("BackSpace", "BackSpace", "BackSpace") + (() if pad else ("Esc",)):
        taste(k, 60, 900)
        if not gtascreen.laden(sicht()):
            break
    raise Nochmal("Der Rockstar-Store ist aufgegangen – geschlossen, nichts bestätigt")


def taste(k: str, halten: float, warten: float) -> None:
    """Tastatur: Send {k Down}, Pause, Send {k Up}, RSleep(warten).
    Controller: gleicher Knopf am virtuellen Controller (mind. 100 ms), dann RSleep(warten).
    Vor jedem Enter: Ist der Rockstar-Store offen? Dann wird nichts bestätigt."""
    if k == "Enter" and gtascreen.laden(sicht()):
        _laden_zu()
    if pad:
        try:
            from Module import cashflow
            cashflow.uebergeben()                      # sagt Bescheid, falls GTA vielleicht noch auf deinen Controller hört
            pad.tap(PADTASTE[k], max(clock.zufall(halten), PAD_HALTEN))
        except Exception as e:
            raise Stopp(f"Controller-Fehler: {e}")
    else:
        sendkeys.send(TASTE[k], False)
        clock.schlafen(clock.zufall(halten))
        sendkeys.send(TASTE[k], True)
    rsleep(warten)


def rsleep(ziel: float) -> None:
    schlaf(clock.zufall(ziel))


def schlaf(ms: float) -> None:
    """Sleep, das alle 100 ms auf Stopp, Absturz und Zeitlimit schaut und GTA im Hintergrund hält."""
    bis = clock.jetzt() + ms
    while True:
        if abbruch or (_halt and _halt()):
            raise Stopp("Gestoppt")
        if clock.jetzt() > ende:
            raise Stopp(f"Nach {round(MAX_GESAMT / 60000)} min aufgegeben ({schritt})")
        if not _vorne:
            _absturz_pruefen()
        if pad or (hinten and not _vorne):
            fokus_wache()
        rest = bis - clock.jetzt()
        if rest <= 0:
            return
        clock.schlafen(min(100, rest))


def fokus_wache() -> None:
    """GTA (und vorher der Rockstar-Launcher) holt sich beim Erscheinen selbst den Fokus – dann landet, was du gerade
    tippst, in GTA. Das wird sofort zurückgedreht: GTA nach hinten, dein letztes Fenster wieder nach vorne. Tabbst DU
    später selbst rein, darfst du zuschauen. Minimiert darf GTA nicht sein (dann gibt es kein Bild) -> ohne Fokus
    zurückholen. Fokus geht nie an die Taskleiste – das hat unter Windows 11 das Startmenü geöffnet."""
    global fenster_seit, vorher_fenster, nutzer_drin
    h = _gta_hwnd()
    aktiv = winapi.vordergrund()
    if h and not fenster_seit:
        fenster_seit = clock.jetzt()
    if h and versteckt and aktiv != h and not (nutzer_drin and not winapi.minimiert(h)):
        if clock.jetzt() - fenster_seit > VERSTECK_NACH:
            winapi.parken(h)                               # auch nochmal, wenn GTA sein Fenster beim Laden selbst verschiebt
    elif h and winapi.minimiert(h):
        winapi.ohne_fokus_zeigen(h)
    if h and klein and stufe_nr <= 3:                  # danach darfst du es verschieben
        from Module import gtawindow
        gtawindow.an_platz(h)
    if not h or aktiv != h:
        if aktiv and brauchbar(aktiv):
            vorher_fenster = aktiv
        elif aktiv and not nutzer_drin:
            _launcher_zurueck(aktiv)
        if nutzer_drin:
            nutzer_drin = False
            log("Du hast GTA wieder verlassen")
        return
    if nutzer_drin:
        return
    # GTA ist vorne: Hast du selbst reingetabbt? (Fenster schon länger da + gerade eben Eingabe)
    if clock.jetzt() - fenster_seit > FOKUS_GRAB and winapi.leerlauf_ms() < 1000:
        nutzer_drin = True
        log("Du siehst gerade in GTA zu. Der Start läuft weiter, bitte nichts drücken.")
        return
    log("GTA hatte den Fokus -> nach hinten", False)
    nach_hinten()


_launcher_mal = {}                # Programm -> so oft hat es sich in diesem Start den Fokus geholt


def _launcher_zurueck(h) -> None:
    """Der Rockstar-Launcher und seine Fenster drängen sich beim Start ~40 s lang nach vorne (gemessen 25.12.). Fokus
    zurück an dein Fenster – je Programm höchstens fünfmal (Reserve, falls der Launcher wirklich etwas von dir will)."""
    name = os.path.basename(winapi.prozess_pfad(winapi.fenster_pid(h))).lower()
    if name not in ("launcher.exe", "socialclubhelper.exe", "playgtav.exe", "gta5_enhanced_be.exe") \
            or _launcher_mal.get(name, 0) >= 5 or not (vorher_fenster and vorher_fenster != h and brauchbar(vorher_fenster)):
        return
    _launcher_mal[name] = _launcher_mal.get(name, 0) + 1
    winapi.aktivieren(vorher_fenster)


_NICHT = re.compile(r"(?i)^(GTA5_Enhanced|GTA5|PlayGTAV|Launcher|LauncherLauncher|SocialClubHelper|RockstarService"
                    r"|RockstarErrorHandler|StartMenuExperienceHost|SearchHost|ShellExperienceHost)\.exe$")


def brauchbar(hw) -> bool:
    """Ein Fenster, zu dem man den Fokus zurückgeben darf."""
    try:
        if not winapi.sichtbar(hw) or winapi.minimiert(hw):
            return False
        if not winapi.fenster_titel(hw) or (winapi.ex_style(hw) & 0x80):        # WS_EX_TOOLWINDOW
            return False
        if re.match(r"^(Shell_TrayWnd|Shell_SecondaryTrayWnd|Progman|WorkerW|Windows\.UI\.Core\.CoreWindow)$",
                    winapi.fenster_klasse(hw)):
            return False
        if _NICHT.match(os.path.basename(winapi.prozess_pfad(winapi.fenster_pid(hw)))):
            return False
        return not winapi.verborgen_uwp(hw)
    except Exception:
        return False


def naechstes_fenster(gta_h) -> int:
    for hw in winapi.fenster_liste():
        if hw != gta_h and brauchbar(hw):
            return hw
    return 0


# ==============================================================================
# EINSTELLUNGEN (settings.xml)
# ==============================================================================

def einstellungen_setzen() -> None:
    """Nur was für diesen Start nötig ist: Pause im Hintergrund aus, bei AFK dazu das kleine Fenster mit 60 FPS. Deine
    Auflösung bleibt sonst, wie sie ist. Vorher wird die settings.xml gesichert. Solange ein Zurückschreiben noch
    offen ist (Marker-Datei), bleibt die alte Sicherung stehen."""
    from Module import gtasettings, gtawindow
    global gesichert
    gesichert = False
    if not os.path.exists(SETTINGS):
        return
    gtasettings.abgleichen()                      # im Spiel geänderte Einstellungen vorher übernehmen
    werte = dict(AFK_WERTE) if klein else {}
    if hinten or pad:
        werte["PauseOnFocusLoss"] = "0"                # lädt im Hintergrund weiter
        if not klein and xml_lesen("Windowed") == "0":
            werte["Windowed"] = "3"                    # echtes Vollbild kann nicht im Hintergrund laufen -> randlos
    werte = {k: v for k, v in werte.items() if xml_lesen(k) != v}
    if not werte:
        return                                         # passt schon alles – nichts anfassen
    try:
        if not os.path.exists(MARKER) or not os.path.exists(SETTINGS_VORHER):
            shutil.copy2(SETTINGS, SETTINGS_VORHER)
        paths.daten_anlegen()
        with open(MARKER, "w", encoding="utf-8") as f:
            f.write((gtawindow.MARKER_TEXT + " (vom GTA-Start)" if klein else "GTA wurde vom Hub mit Start-Einstellungen gestartet")
                    + ": " + time.strftime("%Y%m%d%H%M%S"))
        gesichert = True
    except OSError:
        return                                         # ohne Sicherung nichts ändern
    for k, v in werte.items():
        xml_wert(k, v)


def xml_lesen(tag: str, datei: str = "") -> str:
    try:
        with open(datei or SETTINGS, "rb") as f:
            m = re.search(rb"<" + tag.encode() + rb' value="([^"]*)"', f.read())
    except OSError:
        return ""
    return m.group(1).decode("utf-8", "replace") if m else ""


def xml_wert(tag: str, w: str, datei: str = "") -> bool:
    datei = datei or SETTINGS
    try:
        xml = open(datei, "rb").read()
    except OSError:
        return False
    xml = re.sub(rb'<' + tag.encode() + rb' value="[^"]*" />', b'<' + tag.encode() + b' value="' + w.encode() + b'" />', xml)
    with open(datei, "wb") as f:
        f.write(xml)
    return True


def quelle() -> str:
    """Woher deine Einstellungen kommen: die verewigte Kopie im Hub, sonst die Sicherung."""
    from Module import gtasettings
    return gtasettings.DATEI if os.path.exists(gtasettings.DATEI) else SETTINGS_VORHER


def zurueckschreiben(grund: str) -> None:
    """Deine Einstellungen zurückschreiben, solange dieser Start die Datei verändert hat.
    NICHT früher: GTA liest die settings.xml nach dem Fenster nochmal (~8 s danach)."""
    if not gesichert or not os.path.exists(quelle()):
        return
    try:
        shutil.copy2(quelle(), SETTINGS)
        log(f"Deine Einstellungen zurück in settings.xml ({grund})")
    except OSError:
        pass


def einstellungen_zurueck() -> None:
    """Ende des Starts: deine Werte zurück – nur "Pause im Hintergrund" bleibt aus, solange
    dieses GTA läuft. Nach dem Beenden schreibt nach_gta_ende deine Datei komplett zurück.
    Kleines AFK-Fenster: settings.xml bleibt darauf stehen, solange GTA so läuft (wie nach dem Umstellen über das
    Menü) – zurück kommen deine Werte beim Wechsel ins Vollbild oder sobald GTA zu ist."""
    global gesichert
    war = gesichert
    if klein and gta.gta_da():
        gesichert = False
        return
    zurueckschreiben("Ende des Starts")
    if war and gta.gta_da() and xml_wert("PauseOnFocusLoss", "0"):
        log("Pause im Hintergrund bleibt aus, bis GTA zu ist")
    gesichert = False


# ==============================================================================
# GTA SCHLIESSEN / PROZESSE / STEAM
# ==============================================================================

PROZESSE = ["LauncherLauncher.exe", "Launcher.exe", "PlayGTAV.exe", "RockstarService.exe",
            "RockstarErrorHandler.exe", "SocialClubHelper.exe", "GTA5_Enhanced.exe", "GTA5.exe",
            "GTA5_Enhanced_BE.exe"]


def gta_prozesse() -> list:
    """Welche Prozesse aus PROZESSE laufen gerade? -> [(name, pid), …]
    "Launcher.exe" heißen viele Programme -> nur der aus dem Rockstar-Ordner zählt."""
    namen = {n.lower(): n for n in PROZESSE}
    liste = []
    for p in psutil.process_iter(["name"]):
        n = (p.info.get("name") or "").lower()
        if n not in namen:
            continue
        if n == "launcher.exe":
            try:
                if "\\rockstar games\\" not in (p.exe() or "").lower():
                    continue
            except (psutil.Error, OSError):
                continue
        liste.append((namen[n], p.pid))
    return liste


def schliessen() -> None:
    """Launcher-Fenster sanft, dann alle Prozesse aus der Liste hart (jede Instanz)."""
    winapi.schliessen_klasse("Rockstar Games Launcher")
    winapi.schliessen_klasse("UnrealWindow", "EpicGamesLauncher.exe")
    offen = gta_prozesse()
    for name in PROZESSE:
        for n, p in offen:
            if n == name:
                try:
                    psutil.Process(p).kill()
                except (psutil.Error, OSError):
                    pass
    gta.frisch()


def steam_gta_laeuft() -> bool:
    """Führt Steam GTA noch als laufend? (Steam schreibt das in die Registry.)"""
    k = r"Software\Valve\Steam"
    return (winapi.reg_lesen(winreg.HKEY_CURRENT_USER, k + rf"\Apps\{STEAM_APP}", "Running", 0) == 1
            or winapi.reg_lesen(winreg.HKEY_CURRENT_USER, k, "RunningAppID", 0) == STEAM_APP)


def offen() -> list:
    """Was von GTA noch zu ist, bevor neu gestartet werden darf. RockstarService ist ein Windows-Dienst, stört nicht und
    lässt sich nicht immer beenden – darauf hat der Start früher 30 s umsonst gewartet (gemessen 25.12.)."""
    return [n for n, _ in gta_prozesse() if n != "RockstarService.exe"]


def zu_machen(epic: bool, schlafen=None) -> str:
    """Alles von GTA schließen und warten, bis es wirklich weg ist und Steam GTA nicht mehr als laufend führt – dann
    kann „läuft bereits“ nicht passieren. Normal 3 s. Auch für Anti-Save und den Kontowechsel.
    -> "" oder der Grund, warum es nicht ging. schlafen(ms) darf eine Ausnahme werfen (Abbruch)."""
    from Module import gtasound
    schlafen = schlafen or clock.schlafen
    if offen() or _gta_hwnd():
        gtasound.laut()                                  # Windows merkt sich "stumm" sonst fürs nächste GTA
        schliessen()
        bis, nochmal = clock.jetzt() + 30000, clock.jetzt() + 1000
        while offen():
            if clock.jetzt() > bis:
                return ue("GTA ließ sich nicht ganz schließen")
            if clock.jetzt() > nochmal:
                schliessen()
                nochmal = clock.jetzt() + 1000
            schlafen(100)
        gta.frisch()
    bis = clock.jetzt() + 60000
    while not epic and steam_gta_laeuft():
        if clock.jetzt() > bis:
            return ue("Steam führt GTA nach 60 s noch als laufend")
        schlafen(100)
    return ""


def alles_zu(launcher: int) -> None:
    """Vor jedem Start: alles zu, was zu GTA gehört."""
    namen = list(dict.fromkeys(offen()))
    if namen or _gta_hwnd():
        stufe(f"Schließe vorher alles von GTA ({', '.join(namen) if namen else 'Fenster'})")
    elif launcher != 1 and steam_gta_laeuft():
        stufe("Warte, bis Steam GTA als beendet erkennt")
    grund = zu_machen(launcher == 1, schlaf)
    if grund:
        raise Stopp(grund + " – GTA-Start abgebrochen")
    if namen:
        log("GTA ist zu")


def nach_gta_ende() -> None:
    """Alle paar Sekunden im Hub: Ist das vom Hub gestartete GTA wieder zu, deine Einstellungen
    nochmal zurückschreiben (falls GTA beim Beenden seine 1920er-Werte geschrieben hat)."""
    if laeuft or not os.path.exists(MARKER) or gta.gta_da():
        return
    if os.path.exists(quelle()):
        try:
            shutil.copy2(quelle(), SETTINGS)
            protokoll("GTA ist zu -> deine Einstellungen in settings.xml geschrieben")
        except OSError:
            pass
    try:
        os.remove(MARKER)
    except OSError:
        pass
