"""GTA-Start – GTA hochfahren und bis GTA Online durchklicken.

Nur für Cashflow, wenn GTA zu ist. Läuft GTA (Fenster oder Prozess), ist der Knopf gesperrt.

Gekürzt aus deinem Arena-War-Skript (restartGTA, Weg des Winners):
  alles schließen, was zu GTA gehört (Launcher, Social Club, Reste) -> warten, bis Steam GTA
  nicht mehr als laufend führt -> settings.xml (1920x1080, randlos, 60 FPS, keine Pause bei
  Fokusverlust) -> über Steam/Epic starten -> Hauptmenü (ggf. "Überspringen") -> Story laden ->
  Pause-Menü -> Online -> warten, bis man online ist. Dort ist Schluss: man bleibt in der Lobby.

ZWEI EINGABE-ARTEN (folgt dem Cashflow-Modus):
  Controller (Standard) – virtueller Xbox-Controller, GTA bleibt im Hintergrund. Die
      Bilderkennung liest direkt das GTA-Fenster (PrintWindow, auch verdeckt). Holt sich GTA beim
      Erscheinen selbst den Fokus, wird es sofort wieder nach hinten gestellt. Tabbst du danach
      selbst rein, darfst du zuschauen (fokus_wache).
  Tastatur – wie im Arena-War-Skript: GTA vorne, Eingaben per BlockInput gesperrt.
  Tasten-Zuordnung Controller: Enter = A, Esc = Start, E = RB, Pfeile = Steuerkreuz.

"Online angekommen" – egal welcher Spawnpunkt:
  a) E-Prompt am Bett (Mansion, nur Tastatur) oder
  b) Lebensleiste unter der Minimap: erst mind. 10 s weg, dann 3 s am Stück wieder da.
FindText-Strings und Wartezeiten sind 1:1 aus dem alten Hub übernommen.
"""
import os
import re
import shutil
import time
import winreg

import psutil

from Lib import bild, eingabe, gta, pfade, signale, winapi, zeit
from Lib.protokoll import protokoll
from Lib.sprache import ue


class Stopp(Exception):
    pass


laeuft = False
abbruch = False
schritt = ""
fehler = ""
ende = 0.0
gesichert = False
pad = None                       # vigem.Pad = Controller-Modus, None = Tastatur
vorher_fenster = 0               # dein zuletzt aktives Fenster (Fokus zurück)
fenster_seit = 0.0
nutzer_drin = False
beginn = 0.0

PADTASTE = {"Enter": "A", "Esc": "Start", "E": "RB", "Right": "Right", "Up": "Up", "Down": "Down"}
TASTE = {"Enter": "vk0Dsc1C", "Esc": "vk1Bsc01", "E": "vk45sc12", "Right": "vk27sc14D", "Up": "vk26sc148",
         "Down": "vk28sc150", "D": "vk44sc020"}
PAD_HALTEN = 100                 # wie Cashflow: GTA im Hintergrund hat weniger FPS
RB_MAX = 20                      # Controller: so oft RB, bevor "kommt nicht an"
NOCHMAL_NACH = 5000              # Controller: Story-A wiederholen, wenn nach 5 s nichts lädt
FOKUS_GRAB = 15000               # so lange nach dem Fenster holt GTA sich selbst den Fokus
A_ALLE = 5000                    # Controller: beim Laden alle 5 s A ("Weiter")
STORY_STABIL = 2000              # Story erreicht: Lebensleiste so lange am Stück da
BILD_ALLE = 20000                # beim Warten alle 20 s ein Kontrollbild speichern
BILD_DATEI = pfade.daten("gta-start-bild.png")
MENUE_BILD = pfade.daten("gta-start-menue-")      # + 1.png / 2.png
HUD_WEG_MIN = 10000              # so lange muss die Leiste erst weg gewesen sein
HUD_STABIL = 3000                # ... und danach so lange am Stück wieder da
MAX_GESAMT = 900000              # wie restartCheck: nach 15 min aufgeben

STUFEN = ["GTA + Launcher schließen", "GTA starten", "Hauptmenü", "Story-Modus",
          "Einladungssitzung wählen", "GTA Online lädt"]
stufe_nr = 0
stufe_ab = [0.0] * len(STUFEN)
stufe_bis = 0.0
zuletzt = ""

SETTINGS = pfade.SETTINGS
SETTINGS_VORHER = os.path.join(pfade.GTA_ORDNER, "settings_vor-hub-start.xml")
MARKER = pfade.daten("gta-settings-zurueckschreiben.txt")   # da = noch offen
STEAM_APP = 3240220
EPIC_URL = ("com.epicgames.launcher://apps/b0cd075465c44f87be3b505ac04a2e46%3A122e5e90b7b8424d930be8bc1a7e05fb"
            "%3A8769e24080ea413b8ebca3f1b8c50951?action=launch&silent=true")

# --- FindText-Strings (aus dem Arena-War-Skript bzw. alten Hub, unverändert) ---
GTA_MAINMENU = "|<onlinemainmenublackwhite>000000-0.90$92.00000000000000000000000000000003y0A08A033U11zy3ks3U2300kw0ETzUk30s0Uk0AD04400M0MD08A033s1100A022M2300km0EE0200kW0Uk0AAk4400U048k8A03361100801262300kkUEM0600EUUUk0AAA47zkU048A8A0331V10080121W300kk8EE0200kU8Uk0AA34400k08838A0330N10060620O300kk3kE00k30U3Uk0AA0w400C3U80sA033071U00zU2063zskk0kTzU000000000000000000000000000000U"
GTA_MAINMENU_ALT = "|<storyblackwhite>E1E1E1-0.90$81.0000000000000000000000000003y3zy0zU7zUE0lkMTzUQD0zz10AA1U6060860AA11040k1U1Uk1UUM80060806604661U00k300Ek0UEUC0060M0360A3A0y00k200Mk1UB01z060E037zs0s00Q0k200Mzy06000k60M0360s0k0060k300kk1060M0k6080660A0k3060k1U1Uk1U60A0U6060M60A0k1kQ0k0QC0k1U603y0600zU60A0k00000000000000U"
MAINMENU_STORY = "|<story marked white>*130$83.000000000000001w0000T0000000DyDzw7zUDzVk3UzyTzsTzUTzVk63UQ0s1s3Uk3VUQ70Q1k3U3VU33VkC0s3UC0730733UQ0070M0760C7C0S00C1k0CA0Q7M0zk0Q3U0AM1k7k0Ts0s700Mzz0D007s1kC00lzy0C000s3UQ03Xzw0M000k70M0760Q0k0k1UC0s0QA0M1U1k30Q0s0sM0k303UC0s1s7Uk1U603zs1k1zy1U30A03zk3U1zs3060M00w0000S000000000000000000004"
SKIP_BUTTON = "|<skip button if gta online reminds you of gta+>*100$38.zzzzzzz1tzjzz0CTvzznlbzzzwyNlikzDyMvU7kTYStwz0sDiTDy63vbvztWStwtyNbiTDDaQvXXk3b6s1y1ttiEzzzzzbzzzzztzzzzzyTzzzzzbzzzzzzzs"
SKIP_BUTTON_DE = "|<ueberspringen>*119$66.zzzzzzs0000zzzzzzs0000zzzzzzs0006zzzzzzs0006w9sTEzs0006s1k70Ts0006nlbbCTs0006rtbnDDs0006btU3TDs0006btU3TDs1U06ntjzTDs3U06llbnTDsDzzys1l7TDsDzzyw9sDTDs7U00ztzzzzs1U00nnzzzzs0000k3zzzzs0000wDzzzzs0000zzzzzzs0000U"
STORY_LADEBILD = "|<GTAStoryLoadingScreen>*127$37.zzzzzzw00Tzzy00Dzzz007zzzU03zzzk01zzz00000000000000000000000000000000000000000000000000000000000000000000000000s00zzzw00Tzzy00Dzzw"
ONLINE_ERREICHT = "|<GTA Online reached>*131$8.zzz0kA3zkA30kDy"
WEITER_ONLINE = "|<continueOnline>*112$23.0000000M000k001U0030006000A000MA00ks01bzzzDzzyD00060000004"
# Neu im alten Hub: volle Lebensleiste unter der Minimap (1920x1080), 133x11 Pixel
HUD_LEBEN = "|<GTA Online HUD>[0.15,0.1]4D914C-0.85$133.0000000000000000000000TzzzzzzzzzzzzzzzzzzzzzjzzzzzzzzzzzzzzzzzzzzzrzzzzzzzzzzzzzzzzzzzzzvzzzzzzzzzzzzzzzzzzzzzxzzzzzzzzzzzzzzzzzzzzzyzzzzzzzzzzzzzzzzzzzzzzTzzzzzzzzzzzzzzzzzzzzzjzzzzzzzzzzzzzzzzzzzzzrzzzzzzzzzzzzzzzzzzzzzs0000000000000000000001"


def ausfuehren(launcher: int, padd=None) -> bool:
    """padd = vigem.Pad -> Controller/Hintergrund, None -> Tastatur/BlockInput.
    -> True, wenn GTA Online erreicht ist (sonst steht der Grund in fehler)."""
    global laeuft, abbruch, fehler, pad, vorher_fenster, fenster_seit, nutzer_drin, ende, beginn, stufe_bis, schritt
    if laeuft:
        return False
    laeuft, abbruch, fehler, pad = True, False, "", padd
    vorher_fenster = winapi.vordergrund()
    fenster_seit, nutzer_drin = 0.0, False
    ende = zeit.jetzt() + MAX_GESAMT
    beginn = zeit.jetzt()
    stufen_reset()
    protokoll(f"===== GTA-Start ({'Controller, Hintergrund' if pad else 'Tastatur, BlockInput'}, "
              f"{'Epic' if launcher == 1 else 'Steam'}) =====")
    ok = False
    try:
        ok = ablauf(launcher)
        if not ok:
            fehler = f"GTA hat zu lange gebraucht ({schritt})"
    except Stopp as e:
        fehler = str(e)
    except Exception as e:
        fehler = f"Fehler: {e!r} (Zeile {e.__traceback__.tb_lineno if e.__traceback__ else 0})"
    finally:
        stufe_bis = zeit.jetzt()
        if ok:
            log("ONLINE erreicht")
        else:
            log("ABBRUCH: " + fehler)
            kontrollbild("Abbruch")
        if pad:
            try:
                pad.reset()
            except Exception:
                pass
        else:
            winapi.eingaben_sperren(False)
            eingabe.reset_all_keys()
        pad = None
        einstellungen_zurueck()
        laeuft = False
        schritt = ""
    return ok


def ablauf(launcher: int) -> bool:
    global fenster_seit, nutzer_drin
    # --- 1. Wie restartGTA: erst alles schließen, dann warten, bis Steam es merkt ---
    stufe_beginnt(1, "Schaue, ob noch etwas von GTA läuft")
    alles_zu(launcher)
    fenster_seit, nutzer_drin = 0.0, False            # zählt erst ab dem neuen Fenster

    # --- 2. Steam-Konto (nur wenn im Hub bestätigt vorgemerkt), Einstellungen + starten ---
    if launcher != 1:
        from Module import konten
        if konten.wechsel_offen():
            stufe("Steam-Konto wechseln", 2)
        if not konten.vor_gta_start(melden=log, halt=lambda: abbruch):
            raise Stopp("Steam-Konto: " + konten.fehler)
    if not pad:
        winapi.eingaben_sperren(True)
    einstellungen_setzen()
    stufe(f"Start über {'Epic' if launcher == 1 else 'Steam'}", 2)
    os.startfile(EPIC_URL if launcher == 1 else f"steam://rungameid/{STEAM_APP}")
    start_zeit = zeit.jetzt()
    max_warten = 300000

    bis = zeit.jetzt() + 120000                        # WinWait, ..., 120
    while not _gta_hwnd():
        if zeit.jetzt() > bis:
            return False
        schlaf(100)
    log("GTA-Fenster da")
    if not fenster_seit:
        fenster_seit = zeit.jetzt()
    if pad:
        fokus_wache()                                  # GTA gleich wieder nach hinten
    else:
        winapi.aktivieren(_gta_hwnd())
    park_mouse()

    # --- 4. Hauptmenü oder "Überspringen" ---
    stufe("Warte auf Hauptmenü", 3)
    letztes_bild = zeit.jetzt()
    while True:
        auf = aufnahme()
        mm = finde(GTA_MAINMENU, auf) or finde(GTA_MAINMENU_ALT, auf)
        skip = finde(SKIP_BUTTON, auf) or finde(SKIP_BUTTON_DE, auf)
        if zeit.jetzt() - start_zeit > max_warten:
            return False
        if zeit.jetzt() - letztes_bild > BILD_ALLE:
            kontrollbild("wartet auf Hauptmenü")
            letztes_bild = zeit.jetzt()
        schlaf(100)
        if mm or skip:
            break
    log("'Überspringen' gefunden" if skip else "Hauptmenü gefunden")

    schlaf(500)
    if skip:
        if not pad:
            winapi.aktivieren(_gta_hwnd())
        taste("Enter", 60, 1000)
        while True:
            auf = aufnahme()
            if finde(GTA_MAINMENU, auf) or finde(GTA_MAINMENU_ALT, auf):
                break
            schlaf(100)
        log("Hauptmenü gefunden")

    # --- 5. Story-Modus laden ---
    stufe("Story-Modus lädt", 4)
    park_mouse()
    n = 0
    while True:
        # Controller: normal sind 2–3x RB. Kommt nach 20x nichts an -> klare Meldung statt
        # 15 min im Hauptmenü hängen. (Steam Input muss AN sein.)
        if pad and n >= RB_MAX:
            raise Stopp(f"Controller kommt bei GTA nicht an ({n}x RB ohne Wirkung). "
                        "Ist Steam Input für GTA an? Steam → GTA V Enhanced → Eigenschaften → Controller")
        taste("E", 60, 700)                            # E (Controller: RB) bis "Story" markiert ist
        n += 1
        if finde(MAINMENU_STORY):
            break
    log(f"Story-Kachel markiert nach {n}x {'RB' if pad else 'E'}")

    schlaf(1500)
    taste("Enter", 60, 1000)
    park_mouse()
    # Controller: Ein Druck kann im Hintergrund verloren gehen (05.12.). Steht nach 5 s noch die
    # Story-Kachel da und kein Ladebildschirm, A nochmal – nur dann.
    versuche, seit = 1, zeit.jetzt()
    while True:
        auf = aufnahme()
        if finde(STORY_LADEBILD, auf):
            break
        if pad and zeit.jetzt() - seit > NOCHMAL_NACH and finde(MAINMENU_STORY, auf):
            if versuche >= 5:
                raise Stopp("Story startet nicht (5x A ohne Wirkung) – Steam Input für GTA an?")
            log("Story-Kachel steht noch da -> A nochmal")
            taste("Enter", 60, 1000)
            versuche += 1
            seit = zeit.jetzt()
        schlaf(100)
    log("Story-Ladebildschirm da")
    while finde(STORY_LADEBILD):
        schlaf(1000)
    log("Story-Ladebildschirm weg")
    # Story erreicht: los, sobald die Lebensleiste 2 s am Stück zu sehen ist – spätestens nach 15 s
    bis, da_seit = zeit.jetzt() + 15000, 0.0
    while zeit.jetzt() < bis:
        if finde(HUD_LEBEN):
            da_seit = da_seit or zeit.jetzt()
            if zeit.jetzt() - da_seit >= STORY_STABIL:
                break
        else:
            da_seit = 0.0
        schlaf(250)
    log("Story erreicht (Lebensleiste)" if zeit.jetzt() < bis else "Story: 15 s gewartet (keine Leiste gesehen)")

    # --- 6. Pause-Menü -> Online -> Neue Sitzung suchen -> Sitzung nur auf Einladung ---
    # Ab dem ersten Enter langsamer (05.12., deine Ansage): GTA im Hintergrund war zu langsam
    # für die alten Abstände -> 2x in öffentlicher Sitzung gelandet.
    stufe("Wechsel zu GTA Online", 5)
    taste("Esc", 60, 1000)
    for _ in range(5):
        taste("Right", 60, 300)                        # Rechts -> Tab "Online"
    rsleep(800)
    taste("Enter", 60, 1200)                           # Enter -> in die Liste       (war 800)
    taste("Up", 60, 800)                               # Hoch -> "Neue Sitzung suchen" (war 300)
    kontrollbild("soll 'Neue Sitzung suchen' markiert sein", MENUE_BILD + "1.png")
    taste("Enter", 60, 2500)                           # Enter -> Sitzungsarten laden (war 500)
    taste("Down", 60, 800)                             # Runter -> "Sitzung nur auf Einladung" (war 300)
    kontrollbild("soll 'Sitzung nur auf Einladung' markiert sein", MENUE_BILD + "2.png")
    taste("Enter", 60, 800)                            # Enter                       (war 500)
    taste("Enter", 60, 3000)                           # Enter (bestätigen)
    log("Pause-Menü -> Online gewählt")
    park_mouse()

    # --- 7. Warten, bis man wirklich online ist (egal welcher Spawnpunkt) ---
    stufe("GTA Online lädt", 6)
    start_zeit = zeit.jetzt()
    hud_weg_seit = hud_da_seit = 0.0
    war_weg, letzte_a = False, zeit.jetzt()
    hud_vorher, letztes_bild = -1, zeit.jetzt()
    while True:
        auf = aufnahme()
        online = finde(ONLINE_ERREICHT, auf)           # Mansion: E-Prompt am Bett (Tastatur)
        weiter = finde(WEITER_ONLINE, auf)             # "Weiter ↵" (Tastatur)
        hud_da = 1 if finde(HUD_LEBEN, auf) else 0
        if weiter:
            log("'Weiter' gefunden -> Enter/A")
            taste("Enter", 60, 1000)
        if online:
            log("E-Prompt am Bett gefunden")
            break
        # Jeder Spawnpunkt: Lebensleiste erst lange weg, dann stabil wieder da
        if hud_da != hud_vorher:
            log(f"Lebensleiste {'SICHTBAR' if hud_da else 'weg'}")
            hud_vorher = hud_da
        if hud_da:
            hud_weg_seit = 0.0
            if war_weg:
                hud_da_seit = hud_da_seit or zeit.jetzt()
                if zeit.jetzt() - hud_da_seit >= HUD_STABIL:
                    break
        else:
            hud_da_seit = 0.0
            hud_weg_seit = hud_weg_seit or zeit.jetzt()
            if not war_weg and zeit.jetzt() - hud_weg_seit >= HUD_WEG_MIN:
                war_weg = True
                log("Leiste lange genug weg (Laden erkannt)")
        if zeit.jetzt() - letztes_bild > BILD_ALLE:
            kontrollbild("wartet auf Online")
            letztes_bild = zeit.jetzt()
        schlaf(100)
        if not pad:
            taste("D", 70, 500)                        # D (Mansion: Richtung Bett, damit E erscheint)
        else:
            # Controller: GTA zeigt "Weiter" mit A-Symbol -> solange die Leiste fehlt, alle 5 s A
            if not hud_da and zeit.jetzt() - letzte_a >= A_ALLE:
                log("A gedrückt (Leiste fehlt)")
                taste("Enter", 60, 300)
                letzte_a = zeit.jetzt()
            rsleep(500)
        if zeit.jetzt() - start_zeit > max_warten:
            return False
    return True                                        # in der Lobby bleiben, kein Job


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
    stufe_ab[nr - 1] = zeit.jetzt()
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
    protokoll(f"GTA-Start +{int((zeit.jetzt() - beginn) // 1000):4}s  {text}{fokus}")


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
    """Tastatur: Bildschirm (GTA ist vorne) – wie im Original. Controller: direkt aus dem
    GTA-Fenster (PrintWindow), klappt auch, wenn GTA verdeckt ist."""
    if not pad:
        return bild.bildschirm(0, 0, 4001, 4001)
    h = _gta_hwnd()
    return bild.fenster(h) if h else None


def finde(text: str, auf=None):
    if auf is None:
        auf = aufnahme()
    return bild.finde(auf, text) if auf is not None else None


def taste(k: str, halten: float, warten: float) -> None:
    """Tastatur: Send {k Down}, Pause, Send {k Up}, RSleep(warten).
    Controller: gleicher Knopf am virtuellen Controller (mind. 100 ms), dann RSleep(warten)."""
    if pad:
        try:
            pad.tap(PADTASTE[k], max(zeit.zufall(halten), PAD_HALTEN))
        except Exception as e:
            raise Stopp(f"Controller-Fehler: {e}")
    else:
        eingabe.send(TASTE[k], False)
        zeit.ahk_sleep(zeit.zufall(halten))
        eingabe.send(TASTE[k], True)
    rsleep(warten)


def rsleep(ziel: float) -> None:
    schlaf(zeit.zufall(ziel))


def schlaf(ms: float) -> None:
    """Sleep, das alle 100 ms auf Stopp und auf das Zeitlimit schaut
    (Controller: und GTA im Hintergrund hält)."""
    bis = zeit.jetzt() + ms
    while True:
        if abbruch:
            raise Stopp("Gestoppt")
        if zeit.jetzt() > ende:
            raise Stopp(f"Nach 15 min aufgegeben ({schritt})")
        if pad:
            fokus_wache()
        rest = bis - zeit.jetzt()
        if rest <= 0:
            return
        zeit.schlafen(min(100, rest))


def fokus_wache() -> None:
    """Controller-Modus: GTA holt sich beim Erscheinen des Fensters selbst den Fokus – dann
    landet, was du gerade tippst, in GTA. Das wird sofort zurückgedreht: GTA nach hinten, dein
    letztes Fenster wieder nach vorne. Tabbst DU später selbst rein, darfst du zuschauen.
    Minimiert darf GTA nicht sein (dann gibt es kein Bild) -> ohne Fokus zurückholen.
    Fokus geht nie an die Taskleiste – das hat unter Windows 11 das Startmenü geöffnet."""
    global fenster_seit, vorher_fenster, nutzer_drin
    h = _gta_hwnd()
    aktiv = winapi.vordergrund()
    if h and not fenster_seit:
        fenster_seit = zeit.jetzt()
    if h and winapi.minimiert(h):
        winapi.ohne_fokus_zeigen(h)
    if not h or aktiv != h:
        if aktiv and brauchbar(aktiv):
            vorher_fenster = aktiv
        if nutzer_drin:
            nutzer_drin = False
            log("Du bist wieder raus aus GTA")
        return
    if nutzer_drin:
        return
    # GTA ist vorne: Hast du selbst reingetabbt? (Fenster schon länger da + gerade eben Eingabe)
    if zeit.jetzt() - fenster_seit > FOKUS_GRAB and winapi.leerlauf_ms() < 1000:
        nutzer_drin = True
        log("Du schaust in GTA rein – Start läuft weiter, bitte nichts drücken")
        return
    ziel = vorher_fenster if (vorher_fenster and winapi.existiert(vorher_fenster) and brauchbar(vorher_fenster)) \
        else naechstes_fenster(h)
    name = "nichts (GTA nur nach hinten)"
    if ziel:
        name = os.path.basename(winapi.prozess_pfad(winapi.fenster_pid(ziel))) or name
    log(f"GTA hatte den Fokus -> nach hinten, zurück zu {name}")
    winapi.nach_hinten(h)
    if ziel:
        winapi.aktivieren(ziel)
    signale.info(ue("GTA startet im Hintergrund – reinschauen geht, aber bitte nichts drücken"), 3000)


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


def park_mouse() -> None:
    """Tastatur: Maus aus dem Bild (wie im Original). Controller: Maus gehört dir."""
    if not pad:
        winapi.maus_bewegen(15, winapi.hauptbildschirm()[1] // 2)
    rsleep(120)


# ==============================================================================
# EINSTELLUNGEN (settings.xml)
# ==============================================================================

def einstellungen_setzen() -> None:
    """ApplyRequiredGTASettings – vorher wird die aktuelle settings.xml gesichert. Solange ein
    Zurückschreiben noch offen ist (Marker-Datei), bleibt die alte Sicherung stehen."""
    from Module import gtaeinstellungen
    global gesichert
    gesichert = False
    if not os.path.exists(SETTINGS):
        return
    gtaeinstellungen.abgleichen()                      # im Spiel geänderte Einstellungen vorher übernehmen
    try:
        if not os.path.exists(MARKER) or not os.path.exists(SETTINGS_VORHER):
            shutil.copy2(SETTINGS, SETTINGS_VORHER)
        pfade.daten_anlegen()
        with open(MARKER, "w", encoding="utf-8") as f:
            f.write("GTA wurde vom Hub mit Start-Einstellungen gestartet: " + time.strftime("%Y%m%d%H%M%S"))
        gesichert = True
    except OSError:
        pass
    xml_wert("ScreenWidth", "1920")
    xml_wert("ScreenHeight", "1080")
    xml_wert("Windowed", "2")
    xml_wert("PauseOnFocusLoss", "0")                  # Story läuft im Hintergrund weiter
    xml_wert("FrameLimit", "60")                       # mind. 60 FPS (12.12.): bei 30 sind Menüs zu träge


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
    from Module import gtaeinstellungen
    return gtaeinstellungen.DATEI if os.path.exists(gtaeinstellungen.DATEI) else SETTINGS_VORHER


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
    dieses GTA läuft. Nach dem Beenden schreibt nach_gta_ende deine Datei komplett zurück."""
    global gesichert
    war = gesichert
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


def alles_zu(launcher: int) -> None:
    """Vor jedem Start: alles zu, was zu GTA gehört, und warten, bis es wirklich weg ist
    (Prozesse max. 30 s, Steam max. 60 s). So kann "läuft bereits" nicht passieren."""
    from Module import gtaton
    offen = gta_prozesse()
    if offen or _gta_hwnd():
        namen = list(dict.fromkeys(n for n, _ in offen))
        stufe(f"Schließe vorher alles von GTA ({', '.join(namen) if namen else 'Fenster'})")
        gtaton.laut()                                  # Windows merkt sich "stumm" sonst fürs nächste GTA
        schliessen()
        bis = zeit.jetzt() + 30000
        while True:
            rest = gta_prozesse()
            if not rest:
                break
            if zeit.jetzt() > bis:
                log(f"Nach 30 s noch offen: {len(rest)} Prozess(e) – weiter")
                break
            schliessen()
            schlaf(500)
        log("GTA-Prozesse zu")
    if launcher == 1 or not steam_gta_laeuft():
        return
    stufe("Warte, bis Steam GTA als beendet erkennt")
    bis = zeit.jetzt() + 60000
    while steam_gta_laeuft():
        if zeit.jetzt() > bis:
            raise Stopp("Steam führt GTA nach 60 s noch als laufend – GTA-Start abgebrochen")
        schlaf(500)
    log("Steam: GTA beendet")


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
