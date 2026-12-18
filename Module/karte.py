"""Karte bei T (Wunsch 18.12.): eine Webseite (z. B. die GTA-Online-Karte von gtaweb.eu mit deinen Sammelobjekten)
geht mit dem T-Chat über GTA auf – scrollen, zoomen, abhaken wie im Browser. „📌 Anheften“ macht ein Bild davon
und zeigt es als kleine Minimap über GTA (die Seite selbst aktualisiert sich nicht mit deiner Position).

Technik wie beim Kanal-Spiegel: dein Chromium-Browser (Brave …) mit einem EIGENEN Profil nur für die Karte
(…/Brave-Browser-GTA-Hub-Karte), als App-Fenster. Dort meldest du dich einmal selbst an – der Login bleibt.
Solange T zu ist, steht das Fenster außerhalb aller Bildschirme, ohne Taskleisten-Knopf.
Kein Einbau in GTA (BattlEye): nur normale Fenster darüber – also nur in „Randloses Fenster“ sichtbar.
"""
import os
import subprocess
import tempfile
import threading


from Lib import ini, pfade, winapi, zeit
from Lib.protokoll import protokoll

from . import crew, webkanal

STANDARD_LINK = "https://gtaweb.eu/gtao-map/ls"
START_MAX = 20000            # ms: so lange darf der Browser bis zu seinem Fenster brauchen
RUHE_NACH = 60000            # ms nach GTA-Ende: Karten-Browser schließen (spart Leistung, wie der Spiegel)
BREITE, HOEHE = 1100, 800    # Größe, solange versteckt / zum Anmelden
LAGE = (0.012, 0.06, 0.44, 0.80)   # über GTA: links, oben, Breite, Höhe (Anteil des GTA-Bilds) – rechts ist der Chat
MINI = (0.012, 0.045, 0.21)  # Minimap: links, oben, Breite (Anteil) – Höhe nach Seitenverhältnis des Bilds

_lock = threading.RLock()
_hwnd = 0
offen = False                # gerade über GTA (T)
rechteck = None              # (x, y, b, h) der Karte über GTA – Mausrad dort geht an die Karte (Wunsch 18.12.)
angemeldet_zeigen = False    # gerade sichtbar zum Anmelden
_startet = False
_gta_weg_seit = 0.0


# --- Einstellungen ---------------------------------------------------------------------------------------------------
def an() -> bool:
    return ini.lesen(crew.INI, "Karte", "An", "0") == "1"


def an_setzen(wert: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "An", "1" if wert else "0")
    if not wert:
        threading.Thread(target=beenden, daemon=True).start()


def link() -> str:
    return ini.lesen(crew.INI, "Karte", "Link", "") or STANDARD_LINK


def link_setzen(text: str) -> bool:
    t = (text or "").strip()
    if t and not t.lower().startswith(("https://", "http://")):
        return False
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Link", t)
    return True


def minimap_datei() -> str:
    return os.path.join(pfade.DATEN, "Minimap.png")


def angeheftet() -> bool:
    return ini.lesen(crew.INI, "Karte", "Angeheftet", "0") == "1" and os.path.exists(minimap_datei())


def angeheftet_setzen(wert: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Angeheftet", "1" if wert else "0")


# --- Browser ---------------------------------------------------------------------------------------------------------
def profil() -> str:
    return webkanal.profil() + "-Karte"


def _prozesse() -> set:
    return webkanal.prozesse_mit_profil(profil())


def fenster() -> int:
    global _hwnd
    with _lock:
        if _hwnd and winapi.existiert(_hwnd) and winapi.fenster_klasse(_hwnd) == "Chrome_WidgetWin_1":
            return _hwnd
        _hwnd = 0
        pids = _prozesse()
        if not pids:
            return 0
        alle = [h for h in winapi.fenster_liste(nur_sichtbare=False)
                if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1"
                and not winapi.hat_besitzer(h) and winapi.fenster_titel(h)]
        _hwnd = alle[0] if alle else 0
        return _hwnd


def gehoert(h) -> bool:
    """Gehört dieses Fenster (oder ein Kind davon) zum Karten-Browser?"""
    k = fenster()
    if not k or not h:
        return False
    return h == k or winapi.fenster_pid(h) == winapi.fenster_pid(k)


def starten() -> int:
    """Karten-Browser unsichtbar starten (läuft er schon: nur sein Fenster). -> Fenster oder 0."""
    global _startet
    h = fenster()
    if h:
        return h
    name, exe = webkanal.browser()
    if not exe:
        return 0
    with _lock:
        if _startet:
            return 0
        _startet = True
    try:
        vorher = winapi.vordergrund()
        x, y = _versteck_lage()
        args = [f"--user-data-dir={profil()}", f"--app={link()}", f"--window-size={BREITE},{HOEHE}",
                f"--window-position={x},{y}", *webkanal.OPTIONEN]   # u. a.: zeichnet weiter, auch versteckt
        if winapi.ist_admin():                           # wie beim Spiegel: nie mit Adminrechten starten
            lnk = os.path.join(tempfile.gettempdir(), "GTA-Hub-Karte.lnk")
            webkanal._verknuepfung(lnk, exe, " ".join(webkanal._arg(a) for a in args))
            subprocess.Popen(["explorer.exe", lnk], creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 7                           # SW_SHOWMINNOACTIVE
            subprocess.Popen([exe, *args], startupinfo=si, close_fds=True)
        protokoll(f"Karte: starte {name} unsichtbar (eigenes Karten-Profil)")
        ende = zeit.jetzt() + START_MAX
        while zeit.jetzt() < ende:
            zeit.schlafen(250)
            h = fenster()
            if h:
                verstecken(h)
                v = winapi.vordergrund()
                if vorher and v != vorher and winapi.existiert(vorher) and gehoert(v):
                    winapi.aktivieren(vorher)            # Chromium holt sich beim Start den Fokus – zurückgeben
                return h
        protokoll(f"Karte: {name} hat kein Fenster geöffnet")
        return 0
    finally:
        _startet = False


def _versteck_lage() -> tuple:
    x, y, b, _h = winapi.bildschirm()
    return x + b + 200, y + 40


def verstecken(h=0) -> None:
    global offen, angemeldet_zeigen
    h = h or fenster()
    if not h:
        return
    global rechteck
    rechteck = None
    x, y = _versteck_lage()
    winapi.ausblenden(h)
    winapi.immer_oben(h, False)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) | 0x80) & ~0x40000)   # TOOLWINDOW, ohne APPWINDOW
    winapi.platzieren(h, x, y, BREITE, HOEHE, 4)
    offen = angemeldet_zeigen = False


def lage(r) -> tuple:
    """GTA-Innenbereich -> Lage der Karte (links, damit rechts der Chat frei bleibt)."""
    x, y, b, h = r
    return x + int(b * LAGE[0]), y + int(h * LAGE[1]), int(b * LAGE[2]), int(h * LAGE[3])


def ueber_gta(r) -> bool:
    """T geöffnet: Karte links über GTA, ganz oben, OHNE Fokus (der bleibt im Chat-Feld)."""
    global offen, rechteck
    h = fenster()
    if not h:
        return False
    x, y, b, hh = lage(r)
    winapi.platzieren(h, x, y, b, hh, 4)                 # SW_SHOWNOACTIVATE
    winapi.immer_oben(h, True)
    rechteck = winapi.fenster_rechteck(h) or (x, y, b, hh)
    offen = True
    return True


def unter_maus(x: int, y: int) -> bool:
    """Steht die Maus über der offenen Karte? (Maus-Hook: dann bekommt die Karte das Rad – zoomen/scrollen.)"""
    r = rechteck
    return bool(offen and r) and r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def anmelden() -> bool:
    """Zum Anmelden / Einrichten: mitten auf den Hauptbildschirm, mit Taskleisten-Knopf, nach vorne."""
    global angemeldet_zeigen
    h = fenster() or starten()
    if not h:
        return False
    bw, bh = winapi.hauptbildschirm()
    b, hh = min(BREITE, bw - 80), min(HOEHE, bh - 120)
    winapi.ausblenden(h)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) & ~0x80) | 0x40000)
    winapi.platzieren(h, (bw - b) // 2, (bh - hh) // 2, b, hh, 1)
    winapi.aktivieren(h)
    angemeldet_zeigen = True
    return True


def beenden() -> None:
    global _hwnd, offen, angemeldet_zeigen
    with _lock:
        pids = _prozesse()
        for h in winapi.fenster_liste(nur_sichtbare=False):
            if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1" \
                    and not winapi.hat_besitzer(h):
                winapi.schliessen(h)
        _hwnd = 0
        offen = angemeldet_zeigen = False
    if pids:
        protokoll("Karte: Browser geschlossen")


def ruhen(gta_da: bool) -> None:
    """Jeden Takt: läuft GTA und ist die Karte an, den Browser vorab unsichtbar starten (T soll sofort gehen);
    eine Minute nach GTA-Ende wieder schließen. Während du dich anmeldest, bleibt er."""
    global _gta_weg_seit
    if not an():
        return
    if gta_da:
        _gta_weg_seit = 0.0
        if not fenster() and not _startet:
            threading.Thread(target=starten, daemon=True, name="Karte-Start").start()
        return
    if angemeldet_zeigen:
        return
    if not _gta_weg_seit:
        _gta_weg_seit = zeit.jetzt()
    elif zeit.jetzt() - _gta_weg_seit > RUHE_NACH and fenster():
        threading.Thread(target=beenden, daemon=True).start()
        _gta_weg_seit = zeit.jetzt()


def bild():
    """Was gerade auf der Karte zu sehen ist (PrintWindow, auch verdeckt) -> BGRA-Array oder None."""
    from Lib import bild as b
    h = fenster()
    if not h:
        return None
    a = b.fenster(h)
    return a.bgra if a is not None else None
