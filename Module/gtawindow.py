"""GTA-Fenster für Cashflow (Wunsch 12.12.): beim Start GTA in den Fenstermodus 1024×768 / 60 FPS und
oben links auf den 2. Monitor – dann ist der Hauptmonitor frei. Beim Stopp zurück.

Umgestellt wird über GTAs Pausenmenü mit deinen Tastenfolgen (Lib\\timings.py, Seite Wartezeiten). Die
Folgen springen relativ (weiter/zurück), deshalb drückt der Hub sie nur aus dem Zustand, von dem aus
du sie aufgeschrieben hast: randloses Vollbild in der größten Auflösung mit 120 FPS. Sonst:
  - GTA ist schon ein Fenster (z. B. von Hand umgestellt) -> nur auf den 2. Monitor schieben
  - GTA ist ein randloses Fenster, das auf den 2. Monitor passt (vom Hub gestartet, 1920×1080)
    -> nur schieben
  - alles andere -> bleibt, wie es ist (steht im Protokoll)
Beim Stopp kommt das Fenster an seinen alten Platz; hat der Hub umgestellt, auch zurück ins
randlose Vollbild mit 120 FPS.

60 FPS (Regel 12.12.: alle Skripte außer Arena War mindestens 60 FPS): Bei 30 FPS reagieren die Menüs
zu träge und unzuverlässig. GTA rechnet auch minimiert/ohne Fokus mit voller Bildrate (gemessen) –
120 wäre doppelt so viel Strom wie 60.

Während das Fenster im Fenstermodus ist, liegt ein Marker (gtastart.MARKER): So übernimmt der Hub
1024×768 nicht als deine Einstellung, und geht GTA zu (Absturz), schreibt er deine settings.xml
zurück (gtastart.nach_gta_ende).

Hintergrundmodus (1.4.4, Wunsch 26.12.): dieselben Folgen über den virtuellen Controller (pad), GTA bleibt hinten. Es
rechnet auch dort mit voller Bildrate, die 60 FPS sparen also genauso.
"""
import ctypes
import os
import re
import time
from ctypes import wintypes

from Lib import phonecall, sendkeys, gta, gtascreen, paths, timings, winapi, clock
from Lib.log import protokoll

KEY = timings.TASTEN
HALTEN = 65                      # ms je Tastendruck (Leertaste/Enter beim Übernehmen; vorher 50 AHK)

# Die Tastenfolgen und ihre Zeiten stehen in Lib\timings.py (Seite Wartezeiten, je 60/120 FPS einstellbar):
#   fenster.anfang  – Rücktaste (Menüs zu), warten bis Esc wieder geht, Esc, 3x Q (Reiter Einstellungen),
#                     warten (Reiter lädt ~1 s), Enter (von der Reiterleiste in die Liste – W/S kommen dort
#                     nicht an), 6x S bis Grafik, Enter, 3x S bis Bildschirmtyp
#   fenster.rein    – 2x D Fenstermodus, S, D kleinste Auflösung (1024×768), S, 5x D FPS 120 -> 60
#   fenster.raus    – 2x A randloses Vollbild, S, 5x A FPS 60 -> 120
# Nach der Leertaste fragt GTA beim ersten Übernehmen in einem frisch geöffneten Esc-Menü erst „Achtung,
# es kann zu Verbindungsabbrüchen kommen …“ (Enter) – erst danach stellt es um und fragt ~0,5 s später
# „Einstellungen beibehalten?“ (Enter). Der Hub prüft, ob schon umgestellt ist (Nutzer 12.12.).
# Wie oft geprüft wird und wie lange GTA zum Umstellen brauchen darf: Systemzeiten fenster.sys_takt / sys_limit
# Hintergrundmodus: Taste der Folge -> Knopf am Controller. Esc öffnet das Menü mit Start, zurück geht es mit B (Start
# würde es nur wieder auf- und zumachen).
PADTASTE = {"BackSpace": "B", "Esc": "B", "q": "LB", "Enter": "A", "Space": "X", "w": "Up", "s": "Down", "a": "Left", "d": "Right"}
PAD_HALTEN = 100                 # wie Cashflow und GTA-Start
PAD_PAUSE = 1.5                  # im Hintergrund etwas mehr Luft: Hier hat es keiner eilig
MARKER_TEXT = "Cashflow: GTA im Fenstermodus"
# Sichtbare Größe des Fensters 1024×768 (mit Titelleiste, ohne Windows' unsichtbaren Rand) – am 12.12.
# gemessen: Fensterrechteck 1040×807, davon links/rechts/unten je 7 px unsichtbar
FENSTER_B, FENSTER_H = 1026, 800

# --- Zustand ---
hwnd = 0                         # das verschobene GTA-Fenster
alt_pos = None                   # (x, y) vorher
umgestellt = False               # per Tastenfolge in den Fenstermodus gebracht
laeuft = ""                      # "rein" / "raus" während einer Folge (Anzeige im Hub)
abbruch = False
pad = None                       # vigem.Pad = Hintergrundmodus (setzt der Aufrufer), None = Tastatur
_davor = 0                       # Hintergrundmodus: Fenster, das vor dem Umstellen vorne war
_davor_geparkt = False           # … und GTA stand dabei unsichtbar neben dem Bildschirm


_haupt = None                    # (b, h) des Hauptmonitors beim Einrichten


def haupt_da() -> bool:
    """1.1.63: Ist der Hauptmonitor so da wie beim Einrichten? Ausgeschaltet meldet Windows ihn am DisplayPort ab und
    nimmt einen anderen bzw. einen Ersatz mit kleiner Auflösung."""
    m = haupt_monitor()
    return _haupt is None or (m is not None and (m[2], m[3]) == _haupt)


def nachruecken() -> None:
    """1.1.63: Monitore waren aus und sind wieder da -> das Cashflow-Fenster zurück an seinen Platz."""
    zp = ziel()
    if not verschoben() or not zp or not haupt_da() or winapi.minimiert(hwnd):
        return
    dx, dy = _sichtbarer_rand(hwnd)
    schieben(hwnd, zp[0] - dx, zp[1] - dy)
    protokoll(f"GTA-Fenster: wieder an deinen Platz ({zp[0]}, {zp[1]})")


def verschoben() -> bool:
    """Liegt GTA gerade (von uns) auf dem 2. Monitor?"""
    return bool(hwnd) and hwnd == winapi.gta_fenster()


# ------------------------------------------------------------------------------
# Monitore + Fenster
# ------------------------------------------------------------------------------

class _MI(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT), ("rcWork", wintypes.RECT),
                ("dwFlags", wintypes.DWORD)]


def monitore() -> list:
    """[(x, y, b, h, haupt)] aller Monitore."""
    liste = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_int, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT),
                              wintypes.LPARAM)

    def cb(hm, _dc, _r, _lp):
        mi = _MI()
        mi.cbSize = ctypes.sizeof(_MI)
        if winapi.user32.GetMonitorInfoW(hm, ctypes.byref(mi)):
            r = mi.rcMonitor
            liste.append((r.left, r.top, r.right - r.left, r.bottom - r.top, bool(mi.dwFlags & 1)))
        return 1
    winapi.user32.EnumDisplayMonitors(None, None, proc(cb), 0)
    return liste


def haupt_monitor():
    return next((m for m in monitore() if m[4]), None)


def art(h) -> str:
    """"fenster" (mit Titelleiste), "vollbild" (randlos über den ganzen Monitor), "randlos" (randlos,
    kleiner als der Monitor) oder "" (unbekannt)."""
    r = winapi.platz(h)
    if not r:
        return ""
    if winapi.user32.GetWindowLongPtrW(h, -16) & 0x00C00000 == 0x00C00000:     # WS_CAPTION
        return "fenster"
    for x, y, b, hh, _ in monitore():
        if r == (x, y, b, hh):
            return "vollbild"
    return "randlos"


def _passt(h, mon) -> bool:
    r = winapi.innen_rechteck(h)
    return bool(r) and r[2] <= mon[2] and r[3] <= mon[3]


def _sichtbarer_rand(h):
    """Unsichtbarer Rahmen links/oben (Windows 10/11) – damit der sichtbare Rand genau in der Ecke sitzt."""
    r = winapi.fenster_rechteck(h)
    v = wintypes.RECT()
    if not r or winapi.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(v), ctypes.sizeof(v)) != 0:
        return 0, 0                                       # 9 = DWMWA_EXTENDED_FRAME_BOUNDS
    return v.left - r[0], v.top - r[1]


def gespeichert():
    """Wunschplatz aus Einstellungen -> Hub (oben links des sichtbaren Fensters) oder None."""
    from Lib import ini
    datei = paths.daten("hub.ini")
    try:
        return int(ini.lesen(datei, "Hub", "GTAFensterX", "x")), int(ini.lesen(datei, "Hub", "GTAFensterY", "x"))
    except ValueError:
        return None


def speichern(pos) -> None:
    from Lib import ini
    datei = paths.daten("hub.ini")
    ini.schreiben(datei, "Hub", "GTAFensterX", "" if pos is None else int(pos[0]))
    ini.schreiben(datei, "Hub", "GTAFensterY", "" if pos is None else int(pos[1]))


def standard_ziel(mons=None):
    """Ohne Wunschplatz: oben links auf dem 2. Monitor."""
    m = next((m for m in (mons if mons is not None else monitore()) if not m[4]), None)
    return (m[0], m[1]) if m else None


def ziel():
    """Wohin das Fenster kommt: dein Wunschplatz, solange seine linke obere Ecke auf einem angeschlossenen
    Monitor liegt, sonst oben links auf dem 2. Monitor. None = nirgends (dann bleibt GTA, wie es ist)."""
    mons = monitore()
    p = gespeichert()
    if p and any(m[0] <= p[0] < m[0] + m[2] and m[1] <= p[1] < m[1] + m[3] for m in mons):
        return p
    return standard_ziel(mons)


def schieben(h, x: int, y: int) -> None:
    if winapi.platz_setzen(h, x, y):                          # geparkt: dahin kommt es, wenn es wieder ins Bild darf
        return
    winapi.user32.SetWindowPos(h, None, x, y, 0, 0, 0x4015)   # ASYNC|NOACTIVATE|NOZORDER|NOSIZE


# ------------------------------------------------------------------------------
# settings.xml
# ------------------------------------------------------------------------------

WERTE = ("Windowed", "ScreenWidth", "ScreenHeight", "FrameLimit", "RefreshRate")


def xml_werte(datei: str = "") -> dict:
    try:
        with open(datei or paths.SETTINGS, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return {}
    return dict(re.findall(r'<(' + "|".join(WERTE) + r') value="([^"]*)"', text))


def afk_fenster(werte: dict) -> bool:
    """Steht da der AFK-Fenstermodus (Fenster, 1024×768)? Der ist nie deine normale Einstellung."""
    return (werte.get("Windowed"), werte.get("ScreenWidth"), werte.get("ScreenHeight")) == ("1", "1024", "768")


def arena_werte(werte: dict) -> bool:
    """Stehen da die Werte von Arena War (1920×1080, randlos, 30 FPS)?"""
    return (werte.get("Windowed"), werte.get("ScreenWidth"), werte.get("ScreenHeight"), werte.get("FrameLimit")) \
        == ("2", "1920", "1080", "30")


def hub_werte(werte: dict) -> bool:
    """Werte, die nur der Hub für ein Skript setzt – nie als deine Einstellung übernehmen."""
    return afk_fenster(werte) or arena_werte(werte)


def aufraeumen() -> None:
    """Alle 5 s im Hub: GTA ist zu, in settings.xml steht aber noch der AFK-Fenstermodus (z. B. von Hand
    umgestellt oder der Hub war zwischendurch weg) -> Bildschirmtyp, Auflösung und FPS aus deiner
    Hub-Kopie zurück. Mit Marker erledigt das schon gtastart.nach_gta_ende."""
    from Module import gtasettings, gtastart
    if gta.gta_da() or gtastart.laeuft or os.path.exists(gtastart.MARKER):
        return
    jetzt = xml_werte()
    if not hub_werte(jetzt):
        return
    from Module import arenawar
    if arena_werte(jetzt) and arenawar.laeuft():         # startet GTA gerade selbst neu
        return
    kopie = xml_werte(gtasettings.DATEI)
    if hub_werte(kopie) or not all(kopie.get(w) for w in WERTE):
        return
    for w in WERTE:
        gtastart.xml_wert(w, kopie[w])
    protokoll(f"GTA-Fenster: GTA ist zu, settings.xml stand noch auf {'Arena War' if arena_werte(jetzt) else 'Fenster 1024x768'} "
              f"-> deine Werte zurück "
              f"({kopie['ScreenWidth']}x{kopie['ScreenHeight']}, Bildschirmtyp {kopie['Windowed']}, "
              f"{kopie['FrameLimit']} FPS)")


def _marker_setzen() -> None:
    from Module import gtasettings, gtastart
    gtasettings.abgleichen()            # erst deine jetzigen Einstellungen in die Hub-Kopie
    paths.daten_anlegen()
    with open(gtastart.MARKER, "w", encoding="utf-8") as f:
        f.write(f"{MARKER_TEXT} (1024x768, 60 FPS) – deine Einstellungen kommen zurück, sobald GTA zu ist: "
                + time.strftime("%Y%m%d%H%M%S"))


def _marker_weg() -> None:
    """Nur unseren Marker – einen vom Hub-Start oder von „im Hub gespeichert“ nicht anfassen."""
    from Module import gtastart
    try:
        with open(gtastart.MARKER, encoding="utf-8") as f:
            unserer = f.read().startswith(MARKER_TEXT)
        if unserer:                           # erst nach dem Schließen (Windows löscht offene Dateien nicht)
            os.remove(gtastart.MARKER)
    except OSError:
        pass


# ------------------------------------------------------------------------------
# Folgen
# ------------------------------------------------------------------------------

def _sicht():
    from Lib import vision
    a = vision.fenster(winapi.gta_fenster())
    return gtascreen.Sicht(a.bgra if a is not None else None)


def _im_laden() -> bool:
    """Vor jedem Enter: Rockstar-Store offen (echtes Geld)? Dann wird nichts bestätigt (Live-Test 26.12.2026)."""
    if not gtascreen.laden(_sicht()):
        return False
    protokoll("GTA-Fenster: Der Rockstar-Store ist offen – nichts bestätigt, Menü zu")
    return True


def reiter_stimmt(s):
    """Ist im Pausenmenü der Reiter „Einstellungen“ markiert? None = nicht sicher zu lesen (fremde Schrift, oder die
    Texterkennung hat genau den weiß markierten Reiter ausgelassen – kommt vor)."""
    if s.markiert(EINSTELLUNGEN, 0, .35):
        return True
    if s.hat(r"^\W*(statist|stats)", 0, .35) and s.hat(r"^\W*(spiel|game|online)", 0, .35) \
            and not s.hat(EINSTELLUNGEN, 0, .35) and not s.markiert("", 0, .35):
        return None
    return False if s.hat(gtascreen.LESBAR, 0, .35) or not s.zeilen else None


def _folge_pad(folge: list, weiter, menue_auf: bool) -> bool:
    """Dieselbe Folge über den Controller, GTA bleibt hinten. Baut GTA sein Fenster gerade neu, wird kurz gewartet statt
    abgebrochen – sonst bliebe „Einstellungen beibehalten?“ unbeantwortet und GTA nähme alles zurück."""
    for name, mal, halten, pause in folge:
        for _ in range(mal):
            ende = clock.jetzt() + 4000
            while not winapi.gta_fenster() and clock.jetzt() < ende:
                clock.schlafen(100)
            h = winapi.gta_fenster()
            if abbruch or not weiter() or not h or winapi.minimiert(h) or (name == "Enter" and _im_laden()):
                return False
            if name:
                pad.tap("Start" if name == "Esc" and menue_auf else PADTASTE[name], max(halten, PAD_HALTEN))
            clock.schlafen(pause * PAD_PAUSE)
    return True


def _hinten_lassen() -> None:
    """Hintergrundmodus: Beim Umstellen baut GTA sein Fenster neu und holt sich dabei evtl. den Fokus -> gleich zurück."""
    h = winapi.gta_fenster()
    if pad and _davor and h and _davor != h and winapi.ist_aktiv(h) and winapi.existiert(_davor):
        winapi.aktivieren(_davor)
        if not (_davor_geparkt and winapi.parken(h)):
            winapi.ganz_hinten(h)
    elif pad and _davor_geparkt and h and not winapi.ist_aktiv(h):
        winapi.parken(h)                      # 1.4.8: das neu gebaute Fenster stellt GTA selbst mitten ins Bild -> gleich wieder raus


def _folge(folge: list, weiter, menue_auf: bool = False) -> bool:
    """Tastenfolge an GTA. weiter() = darf es weitergehen? GTA muss vorne sein (BlockInput hält der
    Aufrufer), außer im Hintergrundmodus. menue_auf: Esc öffnet hier das Menü. False = abgebrochen."""
    if pad:
        return _folge_pad(folge, weiter, menue_auf)
    for name, mal, halten, pause in folge:   # [Taste, Anzahl, Halten, Pause]; Taste "" = nur warten
        for _ in range(mal):
            if abbruch or not weiter() or not winapi.gta_aktiv() or (name == "Enter" and _im_laden()):
                return False
            if not name:
                clock.schlafen(pause)
                continue
            k = KEY[name]
            sendkeys.send(k, False)
            clock.schlafen(halten)
            sendkeys.send(k, True)
            clock.schlafen(pause)
    return True


EINSTELLUNGEN = r"einstellung|setting|param[eè]tr|ajust|impost|ustawien|configura"
_BILDSCHIRMTYP = re.compile(r"bildschirmtyp|screen\s*type", re.IGNORECASE)
_EINSTELLUNGEN = re.compile(r"einstellungen|settings", re.IGNORECASE)
_GRAFIKSEITE = re.compile(r"grafikspeicher|video memory|ausgabe-?\s*monitor|output monitor|vsync|bildwiederhol|refresh rate",
                          re.IGNORECASE)


def zeile_stimmt(bgra):
    """Ist im Pausenmenü „Bildschirmtyp“ markiert (weißer Balken)? True / False / None = nicht zu erkennen
    (kein Bild, keine Texterkennung, andere Spielsprache)."""
    import numpy as np
    from Lib import ocr
    zeilen = ocr.zeilen(bgra[:, :, :3].copy()) if bgra is not None else None
    if not zeilen:
        return None
    for text, x, y, b, h in zeilen:
        if _BILDSCHIRMTYP.search(text):
            feld = bgra[max(0, int(y)):int(y + h) + 1, max(0, int(x)):int(x + b) + 1, :3].min(axis=2)
            return bool(feld.size) and float(np.median(feld)) > 140
    if any(_GRAFIKSEITE.search(z[0]) for z in zeilen):
        return None                            # richtige Seite, nur die Zeile selbst ist nicht zu lesen
    return False if any(_EINSTELLUNGEN.search(z[0]) for z in zeilen) else None


def _zum_bildschirmtyp(satz: str, weiter) -> bool:
    """fenster.anfang drücken und nachsehen, ob wirklich „Bildschirmtyp“ markiert ist – sonst verstellten die
    nächsten Tasten etwas anderes (1.2.8, seit die Folge doppelt so schnell ist). Steht der Hub woanders (langsamer
    PC, verschluckte Taste): raus und einmal mit doppelten Pausen. False = abgebrochen oder zweimal daneben."""
    from Lib import vision
    folge = timings.folge("fenster.anfang", satz)
    phonecall.wegdruecken(winapi.gta_fenster(), lambda: _folge([["BackSpace", 1, HALTEN, 0]], weiter), weiter)
    for langsam in (1, 2):
        teil = [[n, m, h, p * langsam] for n, m, h, p in folge]
        bis = next((i for i, z in enumerate(teil) if z[0] == "Enter"), len(teil))
        if not _folge(teil[:bis], weiter, True):       # nur bis zum Reiter – erst nachsehen, dann Enter
            return False
        for _ in range(4):
            am_reiter = reiter_stimmt(_sicht())
            if am_reiter is not False:
                break
            clock.schlafen(200)
        if am_reiter is False:
            protokoll("GTA-Fenster: Der Reiter „Einstellungen“ ist nicht markiert – Menü zu, ohne Enter"
                      + (", nochmal langsamer" if langsam == 1 else ""))
            if not _folge(timings.folge("fenster.verwerfen", satz), weiter):
                return False
            continue
        if not _folge(teil[bis:], weiter):
            return False
        for _ in range(3):                     # der Balken ist evtl. noch unterwegs
            a = vision.fenster(winapi.gta_fenster())
            ok = zeile_stimmt(a.bgra if a is not None else None)
            if ok is not False:
                return True
            clock.schlafen(150)
        protokoll("GTA-Fenster: „Bildschirmtyp“ ist nicht markiert – Menü zu" + (", nochmal langsamer" if langsam == 1 else ""))
        if not _folge(timings.folge("fenster.verwerfen", satz), weiter):
            return False
    return False


def _warte_art(fertig, satz: str) -> str:
    """Nach der Leertaste: bis GTA umgestellt hat (fertig(art) wahr). -> die Art am Ende."""
    ende = clock.jetzt() + timings.wert("fenster.sys_limit", satz)
    takt = max(20, timings.wert("fenster.sys_takt", satz))
    while True:
        h = winapi.gta_fenster()
        a = art(h) if h else ""
        _hinten_lassen()
        if fertig(a) or clock.jetzt() >= ende:
            return a
        clock.schlafen(takt)


def _mit_zusehen(richtung: str, weiter):
    """Bis vor die Leertaste, am Bildschirm entlang (2.0): rund 3 s statt 11. True = bereit. None = GTA spricht weder Deutsch noch
    Englisch, dann übernimmt die feste Folge. False = ging nicht; das Menü ist wieder zu und nichts verstellt."""
    from . import menuwalk, pausewalk
    p = pausewalk.Pause(winapi.gta_fenster(), lambda: not abbruch and weiter())
    bekannt = None
    try:
        p.einstellungen(pausewalk.GRAFIK)
        p.zur_zeile(pausewalk.TYP)
        bekannt = False
        if richtung == "rein":
            p.stellen(lambda w: pausewalk.typ(w) == "fenster", "Right")
            p.zur_zeile(pausewalk.AUFLOESUNG)
            p.stellen(lambda w: re.sub(r"\D+", "x", w).strip("x") == "1024x768", "Right")
            p.zur_zeile(pausewalk.FPS)
            p.stellen(lambda w: w == "60", "Right")
        else:
            p.stellen(lambda w: pausewalk.typ(w) == "randlos", "Left")
            p.zur_zeile(pausewalk.FPS)
            p.stellen(lambda w: w == "120", "Left")
        return True
    except menuwalk.NichtDa as e:
        protokoll(f"GTA-Fenster: „{e}“ nicht gefunden" + (" – weiter mit der festen Folge" if bekannt is None else ", nichts verstellt"))
        try:
            p.schliessen()
        except menuwalk.Halt:
            pass
        return bekannt
    except menuwalk.Halt:
        return False


def _uebernehmen(fertig, weiter) -> str:
    """Leertaste, GTAs Fragen mit Enter beantworten, sobald sie da sind, und raus aus dem Menü -> Art am Ende"""
    from . import menuwalk, pausewalk
    p = pausewalk.Pause(winapi.gta_fenster(), lambda: not abbruch and weiter())
    a, ende = "", clock.jetzt() + timings.wert("fenster.sys_limit", "120")
    try:
        p.taste("Space", HALTEN, 0)
        beantwortet = False
        while clock.jetzt() < ende:
            h = winapi.gta_fenster()
            a = art(h) if h else ""
            if h and not winapi.ist_aktiv(h):            # beim Umstellen baut GTA sein Fenster neu
                winapi.aktivieren(h)
                clock.schlafen(100)
                continue
            p.g = h
            if p.frage():
                clock.schlafen(200)                      # gleich nach dem Aufgehen nimmt sie noch nichts an
                p.taste("Enter", HALTEN, 250)
                beantwortet = fertig(a)
            elif beantwortet:
                break                                    # umgestellt und „beibehalten“ bestätigt
            clock.schlafen(40)
        p.schliessen()
    except menuwalk.Halt:
        pass
    return a


def umstellen(richtung: str, fertig, weiter) -> str:
    """richtung "rein" (Fenster) / "raus" (Vollbild): Menü-Folge bis vor das Übernehmen, Leertaste, ggf.
    Hinweis bestätigen, warten bis GTA umgestellt hat, dann erst Enter („beibehalten“). Stellt GTA nicht
    um, nur raus mit der Rücktaste – ohne Enter, das im Grafikmenü sonst etwas anderes auslösen könnte.
    Zeiten: rein = 120-FPS-Satz (startet im Vollbild mit 120), raus = 60-FPS-Satz (startet im Fenster mit 60).
    -> Art am Ende ("" = abgebrochen)."""
    global _davor, _davor_geparkt
    _davor = winapi.vordergrund() if pad else 0
    _davor_geparkt = bool(pad) and winapi.geparkt(winapi.gta_fenster())
    satz = timings.FENSTER_SATZ[richtung]
    bereit = None if pad else _mit_zusehen(richtung, weiter)
    if bereit is not None:
        return _uebernehmen(fertig, weiter) if bereit else ""
    if not _zum_bildschirmtyp(satz, weiter) or not _folge(timings.folge("fenster." + richtung, satz), weiter):
        return ""
    if not _folge([["Space", 1, HALTEN, 0]], weiter):
        return ""
    clock.schlafen(timings.wert("fenster.warnung", satz))
    h = winapi.gta_fenster()
    if not fertig(art(h) if h else ""):       # noch nicht umgestellt -> der Hinweis steht: bestätigen
        _folge([["Enter", 1, HALTEN, 0]], weiter)
    a = _warte_art(fertig, satz)
    if not fertig(a):
        protokoll(f"GTA-Fenster: nach der Leertaste {timings.wert('fenster.sys_limit', satz) / 1000:g} s nicht umgestellt (Fenster: {a or '?'}, "
                  f"settings.xml {xml_werte()}) – Menü verlassen")
        _folge(timings.folge("fenster.verwerfen", satz), lambda: True)
        return a
    clock.schlafen(timings.wert("fenster.nach_umstellen", satz))
    if pad:
        _hinten_lassen()
    elif not winapi.gta_aktiv():              # das neu gebaute Fenster wieder nach vorne
        winapi.aktivieren(winapi.gta_fenster())
        clock.schlafen(timings.wert("fenster.sys_zurueck", satz))
    _folge(timings.folge("fenster.behalten", satz), lambda: True)
    _hinten_lassen()
    return a


def _ist_fenster(a: str) -> bool:
    return a in ("fenster", "randlos")


def ist_klein() -> bool:
    """Steht GTA gerade in einem Fenster statt im Vollbild? (für den Hinweis nach einem misslungenen Stopp)"""
    h = winapi.gta_fenster()
    return bool(h) and _ist_fenster(art(h))


def _ist_vollbild(a: str) -> bool:
    return a == "vollbild"


def einrichten(weiter=lambda: True, padd=None) -> bool:
    """Cashflow-Start (GTA vorne, Eingaben gesperrt – oder mit padd über den Controller im Hintergrund): ggf. Fenstermodus, dann auf den 2. Monitor.
    True = GTA liegt jetzt auf dem 2. Monitor."""
    global hwnd, alt_pos, umgestellt, laeuft, abbruch, _haupt, pad
    from Module import gtastart
    hwnd, alt_pos, umgestellt, abbruch, pad = 0, None, False, False, padd
    zp = ziel()
    h = winapi.gta_fenster()
    if not zp and h and winapi.geparkt(h):           # unsichtbar: Der Platz ist egal, also geht es auch mit einem Monitor
        hm = haupt_monitor()
        zp = (hm[0], hm[1]) if hm else None
    if not zp or not h:
        if not zp:
            protokoll("GTA-Fenster: kein 2. Monitor und kein Platz eingestellt – GTA bleibt, wie es ist")
        return False
    m = next((m for m in monitore() if m[0] <= zp[0] < m[0] + m[2] and m[1] <= zp[1] < m[1] + m[3]), None)
    # Platz ab deiner Ecke bis zum Rand dieses Monitors (für ein randloses Fenster vom Hub-Start, 1920×1080)
    mon = (zp[0], zp[1], m[0] + m[2] - zp[0], m[1] + m[3] - zp[1]) if m else (zp[0], zp[1], FENSTER_B, FENSTER_H)
    a = art(h)
    r = winapi.platz(h)
    x = xml_werte()
    if _ist_basis(h, x):
        protokoll("GTA-Fenster: randloses Vollbild -> Fenstermodus 1024x768, 60 FPS (Pausenmenü"
                  f"{', im Hintergrund' if pad else ''})")
        _marker_setzen()
        laeuft = "rein"
        try:
            a = umstellen("rein", _ist_fenster, weiter)
        finally:
            laeuft = ""
        h = winapi.gta_fenster() or h
        umgestellt = _ist_fenster(a)
        if not umgestellt:
            if not afk_fenster(xml_werte()):
                _marker_weg()                 # nichts umgestellt -> nichts zurückzuschreiben
            protokoll("GTA-Fenster: Fenstermodus hat nicht geklappt – GTA bleibt, wie es ist")
            return False
    elif a == "fenster" or (a == "randlos" and _passt(h, mon)):
        protokoll(f"GTA-Fenster: schon {'ein Fenster' if a == 'fenster' else 'randlos und klein genug'} -> nur verschieben")
    else:
        protokoll(f"GTA-Fenster: Zustand nicht bekannt ({a or '?'}, settings.xml {x}) – GTA bleibt, wie es ist")
        return False
    alt_pos = (r[0], r[1]) if r and not umgestellt else None   # umgestellt: vorher war es Vollbild
    dx, dy = _sichtbarer_rand(h)
    schieben(h, zp[0] - dx, zp[1] - dy)
    hwnd = h
    hm = haupt_monitor()
    _haupt = (hm[2], hm[3]) if hm else None
    protokoll(f"GTA-Fenster: an deinen Platz ({zp[0]}, {zp[1]})")
    return True


def vom_start(h) -> None:
    """GTA-Start (AFK): GTA kam gleich als Fenster 1024×768 hoch -> an deinen Platz, kein Umstellen über das Menü.
    Der Zustand ist derselbe wie nach einrichten(): Beim Stopp geht es zurück ins randlose Vollbild, wenn du sonst
    so spielst (nur von dort aus stimmen die Tastenfolgen)."""
    global hwnd, alt_pos, umgestellt, abbruch, _haupt
    from Module import gtastart
    k = xml_werte(gtastart.quelle())
    hm = haupt_monitor()
    hwnd, alt_pos, abbruch = h, None, False
    umgestellt = bool(hm) and k.get("Windowed") == "3" and k.get("FrameLimit") == "120" \
        and (k.get("ScreenWidth"), k.get("ScreenHeight")) == (str(hm[2]), str(hm[3]))
    _haupt = (hm[2], hm[3]) if hm else None
    if an_platz(h):
        zp = ziel()
        protokoll(f"GTA-Fenster: an deinen Platz ({zp[0]}, {zp[1]})")


def an_platz(h) -> bool:
    """Fenster an deinen Platz, falls es dort nicht liegt (GTA rückt es beim Hochfahren evtl. selbst). True = geschoben."""
    zp = ziel()
    r = winapi.platz(h)
    if not zp or not r or winapi.minimiert(h) or art(h) == "vollbild":
        return False
    dx, dy = _sichtbarer_rand(h)
    if abs(r[0] + dx - zp[0]) <= 2 and abs(r[1] + dy - zp[1]) <= 2:
        return False
    schieben(h, zp[0] - dx, zp[1] - dy)
    return True


def platz_einnehmen(h, auch_voll: bool = False) -> bool:
    """1.3.5 (Wunsch 25.12.: „alle AFK-Sachen sollen mit dieser Fensterposition arbeiten“): für Arena-Grind und Bot. Die
    stellen GTA nicht um, also nur schieben – und zwar so, dass das ganze Bild auf den Monitor deines Platzes passt (sonst
    findet die Bilderkennung nichts). Vollbild (außer auch_voll: der Arena-Grind stellt GTA selbst randlos auf 1920 × 1080,
    das füllt manchen Monitor genau) oder zu groß für den Monitor: bleibt, wo es ist."""
    zp, r = ziel(), winapi.platz(h) if h else None
    if not zp or not r or winapi.minimiert(h) or not (art(h) in ("fenster", "randlos") or auch_voll and art(h)):
        return False
    m = next((m for m in monitore() if m[0] <= zp[0] < m[0] + m[2] and m[1] <= zp[1] < m[1] + m[3]), None)
    dx, dy = _sichtbarer_rand(h)
    b, hoch = r[2] - 2 * dx, r[3] - dy - (dx if art(h) == "fenster" else 0)       # sichtbarer Teil
    if not m or b > m[2] or hoch > m[3]:
        return False
    x, y = min(zp[0], m[0] + m[2] - b), min(zp[1], m[1] + m[3] - hoch)
    if abs(r[0] + dx - x) <= 2 and abs(r[1] + dy - y) <= 2:
        return False
    schieben(h, x - dx, y - dy)
    protokoll(f"GTA-Fenster: an deinen Platz ({x}, {y})")
    return True


def zuruecksetzen(weiter=lambda: True, padd=None) -> bool:
    """Cashflow-Stopp (GTA vorne, Eingaben gesperrt – oder mit padd im Hintergrund): Fenster zurück an den alten Platz und – wenn der
    Hub umgestellt hat – zurück ins randlose Vollbild mit 120 FPS. True = erledigt, False = nichts
    verschoben oder das Zurückstellen hat nicht geklappt."""
    global hwnd, umgestellt, laeuft, abbruch, pad
    pad = padd
    if not verschoben():
        hwnd, umgestellt = 0, False
        return False
    h = hwnd
    hm = haupt_monitor()
    if alt_pos:
        schieben(h, *alt_pos)
    elif hm:                                  # war Vollbild: aufs Hauptmonitor, dann umstellen
        dx, dy = _sichtbarer_rand(h)
        schieben(h, hm[0] - dx, hm[1] - dy)
    ok = True
    if umgestellt and _ist_fenster(art(h)):
        clock.schlafen(timings.wert("fenster.sys_schieben", timings.FENSTER_SATZ["raus"]))   # SetWindowPos ist asynchron
        protokoll("GTA-Fenster: zurück ins randlose Vollbild, 120 FPS (Pausenmenü)")
        laeuft = "raus"
        try:
            a = umstellen("raus", _ist_vollbild, weiter)
        finally:
            laeuft = ""
        x = xml_werte()
        if _ist_vollbild(a) and x.get("Windowed") == "3" and x.get("FrameLimit") == "120":
            _marker_weg()
            protokoll("GTA-Fenster: wieder randloses Vollbild")
        else:
            ok = False
            protokoll("GTA-Fenster: zurück ins Vollbild hat nicht geklappt – bitte im Spiel umstellen "
                      "(deine Einstellungen kommen spätestens zurück, sobald GTA zu ist)")
    hwnd, umgestellt, abbruch = 0, False, False
    return ok


# ------------------------------------------------------------------------------
# Von Hand: Knöpfe „Vollbild“ / „Fenster“ in der Seitenleiste (Wunsch 12.12.)
# ------------------------------------------------------------------------------

def _ist_basis(h, x: dict) -> bool:
    """Dein Normalzustand, von dem aus fenster.rein stimmt: randloses Vollbild, volle Auflösung, 120 FPS."""
    from Module import gtastart
    hm = haupt_monitor()
    return (art(h) == "vollbild" and x.get("Windowed") == "3" and x.get("FrameLimit") == "120" and hm is not None
            and (x.get("ScreenWidth"), x.get("ScreenHeight")) == (str(hm[2]), str(hm[3]))
            and not os.path.exists(gtastart.MARKER))


def _ist_afk_fenster(h, x: dict) -> bool:
    """Der Zustand nach fenster.rein, von dem aus fenster.raus stimmt: Fenster 1024×768, 60 FPS."""
    return _ist_fenster(art(h)) and afk_fenster(x) and x.get("FrameLimit") == "60"


def von_hand(wohin: str, weiter=lambda: True) -> str:
    """wohin "fenster" oder "vollbild". GTA vorne, Eingaben gesperrt (macht der Aufrufer).
    -> "" = geklappt, sonst der Grund (für die Meldung im Hub)."""
    global laeuft, abbruch, hwnd, umgestellt, pad
    abbruch, pad = False, None                # der Knopf nimmt immer die Tastatur: Du sitzt ja davor
    h = winapi.gta_fenster()
    if not h:
        return "GTA läuft nicht"
    x = xml_werte()
    if wohin == "fenster":
        if _ist_afk_fenster(h, x):
            return "GTA ist schon im Fenster 1024×768"
        if not _ist_vollbild(art(h)):
            return "Das geht nur aus dem Vollbild"
        protokoll("GTA-Fenster (Knopf): randloses Vollbild -> Fenster 1024x768, 60 FPS")
        _marker_setzen()
        laeuft = "rein"
        try:
            a = umstellen("rein", _ist_fenster, weiter)
        finally:
            laeuft = ""
        if _ist_fenster(a):
            zp = ziel()                       # an deinen Platz (Einstellungen -> Hub)
            if zp:
                h = winapi.gta_fenster() or h
                dx, dy = _sichtbarer_rand(h)
                schieben(h, zp[0] - dx, zp[1] - dy)
            return ""
        if not afk_fenster(xml_werte()):
            _marker_weg()
        return "GTA hat nicht umgestellt – steht im Protokoll"
    if art(h) == "vollbild":
        return "GTA ist schon im Vollbild"
    hm = haupt_monitor()
    if hm:                                    # Vollbild landet auf dem Monitor, auf dem das Fenster liegt
        dx, dy = _sichtbarer_rand(h)
        schieben(h, hm[0] - dx, hm[1] - dy)
        clock.schlafen(timings.wert("fenster.sys_schieben", timings.FENSTER_SATZ["raus"]))
    protokoll("GTA-Fenster (Knopf): Fenster -> randloses Vollbild, 120 FPS")
    laeuft = "raus"
    try:
        a = umstellen("raus", _ist_vollbild, weiter)
    finally:
        laeuft = ""
    if _ist_vollbild(a):
        _marker_weg()
        hwnd, umgestellt = 0, False
        return ""
    return "GTA hat nicht umgestellt – steht im Protokoll"
