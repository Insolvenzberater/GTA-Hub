"""Karte bei T (Wunsch 18.12.): eine Webseite (z. B. die GTA-Online-Karte von gtaweb.eu mit deinen Sammelobjekten)
geht mit dem T-Chat über GTA auf – scrollen, zoomen, abhaken wie im Browser. „📌 Anheften“ macht ein Bild davon
und zeigt es als kleine Minimap über GTA (die Seite selbst aktualisiert sich nicht mit deiner Position).

Technik wie beim Kanal-Spiegel: dein Chromium-Browser (Brave …) mit einem EIGENEN Profil nur für die Karte
(…/Brave-Browser-GTA-Hub-Karte), als App-Fenster. Dort meldest du dich einmal selbst an – der Login bleibt.
Solange T zu ist, steht das Fenster außerhalb aller Bildschirme, ohne Taskleisten-Knopf.
Kein Einbau in GTA (BattlEye): nur normale Fenster darüber – also nur in „Randloses Fenster“ sichtbar.
"""
import ctypes
import os
import subprocess
import tempfile
import threading


from Lib import ini, paths, winapi, clock
from Lib.log import protokoll

from . import crew, webchannel

STANDARD_LINK = "https://gtaweb.eu/gtao-map/ls"
START_MAX = 20000            # ms: so lange darf der Browser bis zu seinem Fenster brauchen
RUHE_NACH = 60000            # ms nach GTA-Ende: Karten-Browser schließen (spart Leistung, wie der Spiegel)
BREITE, HOEHE = 1100, 800    # Größe, solange versteckt / zum Anmelden
LAGE = (0.012, 0.06, 0.44, 0.80)   # über GTA: links, oben, Breite, Höhe (Anteil des GTA-Bilds) – rechts ist der Chat
MINI = (0.012, 0.045, 0.21)  # Minimap: links, oben, Breite (Anteil) – Höhe nach Seitenverhältnis des Bilds

# Wunsch 20.12. (Hub eingefroren): Diese Sperre nimmt NIE der Oberflächen-Thread. Früher hielt beenden() sie,
# während es die Karte aus dem Halter löste (SetParent braucht den Oberflächen-Thread) – und der wartete jeden Takt
# in fenster() auf dieselbe Sperre: beide warteten aufeinander, der ganze Hub stand.
_lock = threading.Lock()
_arbeit = ""                 # gerade: "startet" / "schliesst" / "anmelden" … (Knöpfe im Hub warten solange)
_hwnd = 0
offen = False                # gerade über GTA (T)
rechteck = None              # (x, y, b, h) der Karte über GTA – Mausrad dort geht an die Karte (Wunsch 18.12.)
voll = None                  # (x, y, b, h) des ganzen Fensters über GTA (größer als rechteck, wenn Ränder weg sind)
angemeldet_zeigen = False    # gerade sichtbar zum Anmelden
_startet = False
_gta_weg_seit = 0.0


# --- Einstellungen ---------------------------------------------------------------------------------------------------
def an() -> bool:
    return ini.lesen(crew.INI, "Karte", "An", "0") == "1"


def an_setzen(wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "An", "1" if wert else "0")
    if not wert:
        threading.Thread(target=beenden, daemon=True).start()


def link() -> str:
    return ini.lesen(crew.INI, "Karte", "Link", "") or STANDARD_LINK


def link_setzen(text: str) -> bool:
    t = (text or "").strip()
    if t and not t.lower().startswith(("https://", "http://")):
        return False
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Link", t)
    return True


def minimap_datei() -> str:
    return paths.daten("Minimap.png")


def angeheftet() -> bool:
    return ini.lesen(crew.INI, "Karte", "Angeheftet", "0") == "1" and os.path.exists(minimap_datei())


# Wunsch 18.12.: bei T nur die Karte zeigen – Titelleiste, Kopf und Fuß der Seite, Bildlaufleiste weg.
# Pixel bei 100 % (96 dpi): oben (Kopf der Seite – die Titelleiste fällt eingebettet ganz weg), unten (Fußzeile),
# links, rechts (Bildlaufleiste).
SCHNITT_STANDARD = (52, 58, 0, 17)


def schnitt() -> tuple:
    try:
        w = tuple(max(0, int(float(v))) for v in ini.lesen(crew.INI, "Karte", "Schnitt", "").split(","))
        return w if len(w) == 4 else SCHNITT_STANDARD
    except ValueError:
        return SCHNITT_STANDARD


def schnitt_setzen(oben: int, unten: int, links: int, rechts: int) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Schnitt", ",".join(str(max(0, int(round(v)))) for v in (oben, unten, links, rechts)))


def _skala(h) -> float:
    try:
        return (ctypes.windll.user32.GetDpiForWindow(h) or 96) / 96
    except Exception:
        return 1.0


# Brave setzt eine Fenster-Region sofort zurück (live geprüft 18.12.) – darum steckt die Karte bei T als
# Kind-Fenster in einem Halter des Hubs: der Halter ist so groß wie der sichtbare Teil und schneidet den Rest ab.
# Der Halter nimmt nie den Fokus (NOACTIVATE) – Maus geht an die Karte, die Tastatur bleibt im Chat-Feld.
halter = 0
_u = ctypes.WinDLL("user32")
_u.SetParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
_u.SetParent.restype = ctypes.c_void_p
_u.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
_u.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
_u.GetWindow.restype = ctypes.c_void_p
_u.GetParent.argtypes = [ctypes.c_void_p]
_u.GetParent.restype = ctypes.c_void_p
_u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
_u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
_u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
_u.SetWindowLongPtrW.restype = ctypes.c_ssize_t
_u.SetWindowPos.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                            ctypes.c_uint]
WS_CHILD, WS_POPUP, WS_CAPTION, WS_THICKFRAME, WS_VISIBLE = 0x40000000, 0x80000000, 0x00C00000, 0x00040000, 0x10000000
_alter_stil = None


def eingebettet(h) -> bool:
    return bool(h and halter and (_u.GetParent(h) or 0) == halter)


def einbetten(h) -> None:
    """Karte als Kind in den Halter (ohne Titelleiste/Rand)."""
    global _alter_stil
    if not halter or eingebettet(h):
        return
    for alt in _kinder_im_halter():                      # altes Fenster im Halter (z. B. nach dem Anmelden): weg damit,
        if alt != h:                                     # sonst liegt es über der richtigen Karte
            try:
                loesen(alt)
                winapi.schliessen(alt)
            except Exception:
                pass
    stil = _u.GetWindowLongPtrW(h, -16) & 0xFFFFFFFF
    _alter_stil = stil
    _u.SetWindowLongPtrW(h, -16, (stil & ~(WS_POPUP | WS_CAPTION | WS_THICKFRAME)) | WS_CHILD | WS_VISIBLE)
    _u.SetParent(h, halter)


def uebergeben() -> None:
    """Hub startet neu: Karte aus dem Halter holen und versteckt lassen – sonst stirbt sie mit dem alten Halter,
    und der neue Hub muss Brave noch einmal starten."""
    h = _hwnd
    if h and winapi.existiert(h) and eingebettet(h):
        loesen(h)
        verstecken(h)


def loesen(h) -> None:
    """Zurück als normales Fenster (zum Anmelden, Beenden)."""
    if not eingebettet(h):
        return
    stil = _alter_stil if _alter_stil is not None else ((_u.GetWindowLongPtrW(h, -16) & 0xFFFFFFFF) & ~WS_CHILD
                                                        | WS_POPUP | WS_CAPTION | WS_THICKFRAME)
    _u.SetWindowLongPtrW(h, -16, stil & ~WS_CHILD)        # erst Stil (kein Kind mehr), dann Eltern weg
    _u.SetParent(h, None)
    _u.SetWindowPos(h, None, 0, 0, 0, 0, 0x0027)     # NOSIZE|NOMOVE|NOZORDER|FRAMECHANGED


def _region(h, rechteck_im_fenster) -> None:
    """Rest der alten Lösung: nichts mehr zu tun (Brave ignoriert Regionen)."""


def ausschnitt() -> tuple:
    """Teil der Karte für die Minimap (Wunsch 18.12.): (x, y, b, h) als Anteil der Webseite, Standard = alles."""
    try:
        x, y, b, h = (float(v) for v in ini.lesen(crew.INI, "Karte", "Ausschnitt", "0,0,1,1").split(","))
    except ValueError:
        return 0.0, 0.0, 1.0, 1.0
    b, h = max(0.05, min(1.0, b)), max(0.05, min(1.0, h))
    return max(0.0, min(1 - b, x)), max(0.0, min(1 - h, y)), b, h


def ausschnitt_setzen(x: float, y: float, b: float, h: float) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Ausschnitt", ",".join(f"{v:.4f}" for v in (x, y, b, h)))


def zuschneiden(a, skala: float | None = None):
    """Bild der Webseite (BGRA) -> erst die Ränder weg (wie bei T), dann der Minimap-Ausschnitt davon."""
    if a is None:
        return None
    k = skala if skala is not None else _skala(fenster() or 0)
    o, u, l, rr = (int(round(v * k)) for v in schnitt())
    H, W = a.shape[:2]
    if o + u < H - 16 and l + rr < W - 16:
        a = a[o:H - u, l:W - rr]
    x, y, b, h = ausschnitt()
    H, W = a.shape[:2]
    x0, y0 = int(round(x * W)), int(round(y * H))
    x1, y1 = max(x0 + 8, int(round((x + b) * W))), max(y0 + 8, int(round((y + h) * H)))
    return a[y0:min(H, y1), x0:min(W, x1)]


def angeheftet_setzen(wert: bool) -> None:
    paths.daten_anlegen()
    ini.schreiben(crew.INI, "Karte", "Angeheftet", "1" if wert else "0")


# --- Browser ---------------------------------------------------------------------------------------------------------
def profil() -> str:
    return webchannel.profil() + "-Karte"


def _prozesse() -> set:
    return webchannel.prozesse_mit_profil(profil())


def beschaeftigt() -> bool:
    """Startet/schließt der Karten-Browser gerade? Dann warten die Knöpfe im Hub (nichts doppelt)."""
    return bool(_arbeit) or _startet


def fenster() -> int:
    """Fenster des Karten-Browsers (0 = keins). Ohne Sperre – darf aus dem Oberflächen-Thread kommen."""
    global _hwnd
    h = _hwnd
    if h and winapi.existiert(h) and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1":
        return h
    pids = _prozesse()
    if not pids:
        _hwnd = 0
        return 0
    alle = [h for h in winapi.fenster_liste(nur_sichtbare=False)
            if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1"
            and not winapi.hat_besitzer(h) and winapi.fenster_titel(h)]
    if not alle:                                         # steckt sie im Halter (bei T eingebettet)? Nicht verlieren –
        alle = [h for h in _kinder_im_halter() if winapi.fenster_pid(h) in pids]   # sonst startet ein zweiter
    if len(alle) > 1 and not angemeldet_zeigen:
        # Wunsch 20.12.: nie doppelte Karten-Fenster – die übrigen zu (beim Anmelden nicht: dort können Login-Popups
        # offen sein)
        for weg in alle[1:]:
            winapi.schliessen(weg)
        protokoll(f"Karte: {len(alle) - 1} doppelte(s) Fenster geschlossen")
    _hwnd = alle[0] if alle else 0
    return _hwnd


def _kinder_im_halter() -> list:
    """Brave-Fenster, die direkt im Halter stecken."""
    if not halter or not winapi.existiert(halter):
        return []
    kinder = []
    h = _u.GetWindow(halter, 5)                          # GW_CHILD
    while h:
        if winapi.fenster_klasse(h) == "Chrome_WidgetWin_1":
            kinder.append(h)
        h = _u.GetWindow(h, 2)                           # GW_HWNDNEXT
    return kinder


def gehoert(h) -> bool:
    """Gehört dieses Fenster (oder ein Kind davon) zum Karten-Browser?"""
    k = fenster()
    if not k or not h:
        return False
    return h == k or winapi.fenster_pid(h) == winapi.fenster_pid(k)


def unsichtbar_vorne(h) -> bool:
    """1.2.12: Drängelt sich der Karten-Browser vor, während die Karte gar nicht offen ist? (Lib/focus.py)"""
    if offen or angemeldet_zeigen or winapi.prozess_name(winapi.fenster_pid(h)) != os.path.basename(webchannel.browser()[1]).lower():
        return False
    return gehoert(h) or (_startet and winapi.fenster_pid(h) in _prozesse())


def starten() -> int:
    """Karten-Browser unsichtbar starten (läuft er schon: nur sein Fenster). -> Fenster oder 0."""
    global _startet
    h = fenster()
    if h:
        return h
    name, exe = webchannel.browser()
    if not exe:
        return 0
    with _lock:
        if _startet:
            return 0
        _startet = True
    try:
        if _prozesse():
            # Wunsch 20.12.: Läuft der Browser mit dem Karten-Profil schon (Fenster kommt gleich / wurde gerade zu),
            # nicht sofort nochmal starten – sonst gibt es zwei Fenster. Erst nach 4 s ohne Fenster neu öffnen.
            ende = clock.jetzt() + 4000
            while clock.jetzt() < ende:
                h = fenster()
                if h:
                    verstecken(h)
                    return h
                clock.schlafen(250)
        vorher = winapi.vordergrund()
        x, y = _versteck_lage()
        args = [f"--user-data-dir={profil()}", f"--app={link()}", f"--window-size={BREITE},{HOEHE}",
                f"--window-position={x},{y}", *webchannel.OPTIONEN]   # u. a.: zeichnet weiter, auch versteckt
        if winapi.ist_admin():                           # wie beim Spiegel: nie mit Adminrechten starten
            lnk = os.path.join(tempfile.gettempdir(), "GTA-Hub-Karte.lnk")
            webchannel._verknuepfung(lnk, exe, " ".join(webchannel._arg(a) for a in args))
            subprocess.Popen(["explorer.exe", lnk], creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            si = subprocess.STARTUPINFO()
            si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            si.wShowWindow = 7                           # SW_SHOWMINNOACTIVE
            subprocess.Popen([exe, *args], startupinfo=si, close_fds=True)
        protokoll(f"Karte: starte {name} unsichtbar (eigenes Karten-Profil)")
        ende = clock.jetzt() + START_MAX
        while clock.jetzt() < ende:
            clock.schlafen(250)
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
    global rechteck, voll
    rechteck = voll = None
    if eingebettet(h):                                   # eingebettet bleibt sie – nur der Halter geht weg
        # Wunsch 20.12. (Karte bleibt grau): den Halter NIE verstecken. Chromium zeichnet im eingehängten Fenster nach
        # Verstecken + wieder Zeigen gar nichts mehr – live geprüft: Größe ändern, Kind neu zeigen und Neuladen helfen
        # nicht. Sichtbar lassen und nur aus dem Bild schieben (hinter alle Monitore) – dann zeichnet sie weiter.
        px, py = _versteck_lage()
        winapi.immer_oben(halter, False)
        _u.SetWindowPos(halter, None, px, py, 0, 0, 0x0015)      # NOSIZE|NOZORDER|NOACTIVATE
        offen = angemeldet_zeigen = False
        return
    x, y = _versteck_lage()
    winapi.ausblenden(h)
    winapi.immer_oben(h, False)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) | 0x80) & ~0x40000)   # TOOLWINDOW, ohne APPWINDOW
    winapi.platzieren(h, x, y, BREITE, HOEHE, 4)
    offen = angemeldet_zeigen = False


_lage = None


def lage_anteil() -> tuple:
    """Wo die Karte bei T steht (Anteil des GTA-Bilds: x, y, b, h) – Wunsch 18.12.: verschieb- und ziehbar."""
    global _lage
    if _lage is None:
        try:
            w = tuple(float(v) for v in ini.lesen(crew.INI, "Karte", "Lage", "").split(","))
            _lage = w if len(w) == 4 else LAGE
        except ValueError:
            _lage = LAGE
    return _lage


def lage_setzen(r, x: int, y: int, b: int, h: int, speichern: bool = True) -> None:
    """Neue Lage in Pixeln (Bildschirm) -> als Anteil von r merken, immer ganz im GTA-Bild."""
    global _lage
    gx, gy, gb, gh = r
    b = max(320, min(gb, b))
    h = max(240, min(gh, h))
    x = max(gx, min(gx + gb - b, x))
    y = max(gy, min(gy + gh - h, y))
    _lage = ((x - gx) / gb, (y - gy) / gh, b / gb, h / gh)
    if speichern:
        paths.daten_anlegen()
        ini.schreiben(crew.INI, "Karte", "Lage", ",".join(f"{v:.4f}" for v in _lage))


def lage(r) -> tuple:
    """GTA-Innenbereich -> Lage der Karte (Standard links, damit rechts der Chat frei bleibt)."""
    x, y, b, h = r
    a = lage_anteil()
    return x + int(b * a[0]), y + int(h * a[1]), int(b * a[2]), int(h * a[3])


def ueber_gta(r, ganz: bool = False) -> bool:
    """T geöffnet: Karte links über GTA, ganz oben, OHNE Fokus (der bleibt im Chat-Feld).
    Ränder (Titelleiste, Kopf/Fuß der Seite) liegen außerhalb und werden per Fenster-Region weggeschnitten –
    die Karte selbst bleibt genau so groß wie die Lage. ganz=True: ohne Schnitt (zum Einstellen der Ränder)."""
    global offen, rechteck, voll
    h = fenster()
    if not h:
        return False
    x, y, b, hh = lage(r)
    if ganz:
        o = u = l = rr = 0
    else:
        k = _skala(h)
        o, u, l, rr = (int(round(v * k)) for v in schnitt())
    vx, vy, vb, vh = x - l, y - o, b + l + rr, hh + o + u
    neu_eingebettet = False
    if halter:
        try:
            neu_eingebettet = not eingebettet(h)
            einbetten(h)
        except Exception as e:
            protokoll(f"Karte: Einbetten ging nicht ({e!r})")
    if eingebettet(h):
        _u.ShowWindow(h, 8)                              # SW_SHOWNA: Brave darf sein Fenster nie unsichtbar lassen
        # Halter = sichtbarer Teil (bzw. ganze Seite beim Einstellen); Karte darin um die Ränder nach links/oben versetzt
        px, py = (0, 0) if ganz else (-l, -o)
        winapi.platzieren(halter, *((vx, vy, vb, vh) if ganz else (x, y, b, hh)), 4)
        if neu_eingebettet:
            # Wunsch 20.12. (Karte grau): nach dem Umhängen zeichnet Chromium manchmal nicht neu – einmal kurz um
            # 1 px größer und zurück zwingt es dazu
            _u.SetWindowPos(h, None, px, py, vb + 1, vh + 1, 0x0014)
        _u.SetWindowPos(h, None, px, py, vb, vh, 0x0014)                # NOZORDER|NOACTIVATE
        winapi.immer_oben(halter, True)
    else:                                               # ohne Halter (Test/alt): ganzes Fenster, Ränder sichtbar
        winapi.platzieren(h, x, y, b, hh, 4)              # SW_SHOWNOACTIVATE
        winapi.immer_oben(h, True)
        vx, vy, vb, vh = x, y, b, hh
    rechteck, voll = (x, y, b, hh), ((vx, vy, vb, vh) if ganz or eingebettet(h) else (x, y, b, hh))
    offen = True
    return True


def anstossen() -> None:
    """Wunsch 20.12. (erstes Zuschneiden kam bei T nicht an): Chromium ordnet die Seite nach dem Einhängen/Umstellen
    manchmal erst beim nächsten Größenwechsel neu an – dann stimmt der Ausschnitt nicht. Kurz 1 px größer und zurück
    erzwingt das (läuft kurz nach dem Öffnen noch zweimal)."""
    h = fenster()
    if not (offen and h and eingebettet(h) and rechteck):
        return
    try:
        _x, _y, b, hh = rechteck
        k = _skala(h)
        o, u, l, rr = (int(round(v * k)) for v in schnitt())
        vb, vh = b + l + rr, hh + o + u
        _u.SetWindowPos(h, None, -l, -o, vb + 1, vh + 1, 0x0014)
        _u.SetWindowPos(h, None, -l, -o, vb, vh, 0x0014)
    except Exception as e:
        protokoll(f"Karte: Anstoßen ging nicht ({e!r})")


LEER_STREUUNG = 4.0         # so gleichmäßig (Standardabweichung) = nichts gezeichnet (graue/schwarze Fläche)


def sichtbar_leer() -> bool:
    """Wunsch 20.12.: Zeigt die offene Karte gerade nur eine leere Fläche? (Bildschirmfoto der sichtbaren Karte –
    sie liegt dann ganz oben über GTA.)"""
    r = rechteck
    if not (offen and r) or r[2] < 40 or r[3] < 40:
        return False
    from Lib import vision as b
    a = b.bildschirm(r[0] + r[2] // 8, r[1] + r[3] // 8, r[2] * 3 // 4, r[3] * 3 // 4).bgra
    return a.size > 0 and float(a[::4, ::4, :3].std()) < LEER_STREUUNG


def neu_laden() -> int:
    """Karten-Browser neu starten (= Seite frisch geladen; ohne Entwickler-Zugang geht Neuladen nur so).
    Im Hintergrund aufrufen – nie aus dem Oberflächen-Thread."""
    if beschaeftigt():
        return 0
    protokoll("Karte: Seite zeigt nichts – lade neu")
    beenden()
    clock.schlafen(400)
    return starten()


def unter_maus(x: int, y: int) -> bool:
    """Steht die Maus über der offenen Karte? (Maus-Hook: dann bekommt die Karte das Rad – zoomen/scrollen.)"""
    r = rechteck
    return bool(offen and r) and r[0] <= x < r[0] + r[2] and r[1] <= y < r[1] + r[3]


def anmelden() -> bool:
    """Zum Anmelden / Einrichten: mitten auf den Hauptbildschirm, mit Taskleisten-Knopf, nach vorne.
    Fertig: im Hub „✓ Fertig“ (anmelden_fertig) – oder einfach den Browser schließen, das merkt ruhen()."""
    global angemeldet_zeigen
    h = fenster() or starten()
    if not h:
        return False
    bw, bh = winapi.hauptbildschirm()
    b, hh = min(BREITE, bw - 80), min(HOEHE, bh - 120)
    winapi.ausblenden(h)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) & ~0x80) | 0x40000)
    try:
        loesen(h)                                         # zum Anmelden wieder ein normales Fenster
        if halter:
            winapi.ausblenden(halter)
    except Exception:
        pass
    winapi.platzieren(h, (bw - b) // 2, (bh - hh) // 2, b, hh, 1)
    winapi.aktivieren(h)
    angemeldet_zeigen = True
    return True


def anmelden_fertig() -> None:
    """Wunsch 20.12.: „✓ Fertig“ im Hub nach dem Anmelden/Einrichten – die Seite bleibt geladen (kein Neustart),
    das Fenster geht nur wieder unsichtbar weg. War der Browser schon zu: unsichtbar neu starten."""
    global angemeldet_zeigen
    angemeldet_zeigen = False
    h = fenster()
    if h:
        verstecken(h)
        protokoll("Karte: Anmelden fertig – Karte läuft unsichtbar weiter")
    else:
        protokoll("Karte: Anmelden fertig – Browser war zu, starte unsichtbar neu")
        threading.Thread(target=starten, daemon=True, name="Karte-Start").start()


def beenden() -> None:
    """Karten-Browser zu. Hält dabei keine Sperre, die der Oberflächen-Thread braucht (siehe _lock)."""
    global _hwnd, offen, angemeldet_zeigen, _arbeit
    if _arbeit == "schliesst":
        return
    _arbeit = "schliesst"
    try:
        pids = _prozesse()
        try:
            for k in set(_kinder_im_halter()) | ({_hwnd} if _hwnd and eingebettet(_hwnd) else set()):
                loesen(k)                                # auch verwaiste Fenster im Halter
                winapi.schliessen(k)
            if halter:
                winapi.ausblenden(halter)
        except Exception:
            pass
        for h in winapi.fenster_liste(nur_sichtbare=False):
            if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1" \
                    and not winapi.hat_besitzer(h):
                winapi.schliessen(h)
        _hwnd = 0
        offen = angemeldet_zeigen = False
        if pids:                                         # warten, bis er wirklich zu ist (sonst startet gleich ein
            ende = clock.jetzt() + 5000                   # zweiter in denselben Prozess hinein)
            while _prozesse() and clock.jetzt() < ende:
                clock.schlafen(200)
            protokoll("Karte: Browser geschlossen")
    finally:
        _arbeit = ""


def ruhen(gta_da: bool) -> None:
    """Jeden Takt: läuft GTA und ist die Karte an, den Browser vorab unsichtbar starten (T soll sofort gehen);
    eine Minute nach GTA-Ende wieder schließen. Während du dich anmeldest, bleibt er."""
    global _gta_weg_seit
    global angemeldet_zeigen
    if not an():
        return
    if angemeldet_zeigen and not beschaeftigt() and not fenster():
        # Wunsch 20.12.: beim Anmelden einfach den Browser geschlossen -> als „fertig“ werten, nicht hängen bleiben
        angemeldet_zeigen = False
        protokoll("Karte: Anmelde-Fenster geschlossen – Karte startet unsichtbar neu")
    if gta_da:
        _gta_weg_seit = 0.0
        if not fenster() and not beschaeftigt():
            threading.Thread(target=starten, daemon=True, name="Karte-Start").start()
        return
    if angemeldet_zeigen:
        return
    if not _gta_weg_seit:
        _gta_weg_seit = clock.jetzt()
    elif clock.jetzt() - _gta_weg_seit > RUHE_NACH and fenster():
        threading.Thread(target=beenden, daemon=True).start()
        _gta_weg_seit = clock.jetzt()


# --- Einstellen im Hub (Wunsch 19.12.) -------------------------------------------------------------------------------
# Sichtbarer Bereich und Minimap-Ausschnitt stellst du nur noch im Hub ein – über einem Bild der ganzen Seite, in genau
# der Größe, die sie bei T hat (Webseiten ordnen sich je nach Breite anders an). Im Spiel gibt es dafür nichts mehr.
EINSTELLEN_WARTEN = 900      # ms: nach dem Umstellen der Größe zeichnet die Seite neu


def _gta_flaeche() -> tuple:
    """Fläche, auf der die Karte bei T steht: das GTA-Bild, sonst der Hauptbildschirm."""
    g = winapi.gta_fenster()
    r = winapi.innen_rechteck(g) if g else None
    if r and r[2] >= 400 and r[3] >= 300:
        return r
    bw, bh = winapi.hauptbildschirm()
    return 0, 0, bw, bh


def seiten_groesse(h=0) -> tuple:
    """(Breite, Höhe) der ganzen Seite bei T – sichtbarer Teil plus die abgeschnittenen Ränder."""
    _x, _y, b, hh = lage(_gta_flaeche())
    k = _skala(h or fenster() or 0)
    o, u, l, rr = (int(round(v * k)) for v in schnitt())
    return b + l + rr, hh + o + u


def bild_zum_einstellen():
    """Ganze Seite (ohne Schnitt) in der Größe bei T -> (BGRA, Skala) oder (None, Grund). Startet den Karten-Browser
    bei Bedarf (blockiert – im Hintergrund aufrufen). Nicht, solange die Karte gerade bei T offen ist."""
    if offen:
        return None, "offen"
    h = fenster() or starten()
    if not h:
        return None, "kein_browser"
    if angemeldet_zeigen:
        return None, "anmelden"
    if eingebettet(h):
        loesen(h)
    vb, vh = seiten_groesse(h)
    x, y = _versteck_lage()
    k = _skala(h)
    titel = _titel_hoehe(k)
    # Live-Test 19.12.: Eingebettet zeichnet Chromium versteckt nichts, als normales Fenster außerhalb der
    # Bildschirme schon (Start-Optionen). Also: normales Fenster, so groß wie die Seite bei T plus Chromiums eigene
    # Titelleiste (steckt im Innenbereich) – die schneiden wir vom Bild ab.
    alt = winapi.fenster_rechteck(h)
    try:
        winapi.platzieren(h, x, y, vb, vh + titel, 4)
        clock.schlafen(EINSTELLEN_WARTEN)
        a = _fertiges_bild()
    finally:
        if alt:
            winapi.platzieren(h, x, y, alt[2], alt[3], 4)
    if a is None:
        return None, "kein_bild"
    titel = _titel_im_bild(a, titel)
    return a[titel:].copy(), k


EINSTELLEN_LADEN = 20000     # ms: so lange auf eine fertig gezeichnete Seite warten (frisch gestarteter Browser)
EINSTELLEN_MIN = 1500        # ms: mindestens so lange nach dem Größe-Ändern warten (Karte zeichnet neu)
EINSTELLEN_RUHIG = 3         # so oft hintereinander (je 0,5 s) gezeichnet und unverändert = fertig


def _titel_hoehe(k: float) -> int:
    """Höhe von Chromiums Titelleiste im App-Fenster: Beschriftung + Rahmen (bei 100 % 23 + 4 + 4 = 31 px)."""
    dpi = int(round(96 * k))
    try:
        m = lambda i: _u.GetSystemMetricsForDpi(i, dpi)  # noqa: E731
        return int(m(4) + m(33) + m(92))                  # SM_CYCAPTION + SM_CYSIZEFRAME + SM_CXPADDEDBORDER
    except Exception:
        return int(round(31 * k))


def _titel_im_bild(a, soll: int) -> int:
    """Nachmessen: Die Titelleiste ist eine gleichmäßige Fläche – wo die erste unruhige Zeile kommt, beginnt die
    Seite. Nur nah am berechneten Wert, sonst der berechnete."""
    for y in range(max(1, soll - 6), min(a.shape[0], soll + 7)):
        if float(a[y, :, :3].std()) > 6 and float(a[y - 1, :, :3].std()) <= 6:
            return y
    return soll


def _fertiges_bild():
    """Bild erst nehmen, wenn die Seite wirklich gezeichnet ist: die Mitte ist nicht leer (kein grauer Ladekreis,
    keine schwarze Fläche) und das Bild bleibt ein paar Mal gleich. Schneeflocken & Co. stören kaum (verkleinert)."""
    import numpy as np
    start = clock.jetzt()
    ende, letztes, a, ruhig, bestes = start + EINSTELLEN_LADEN, None, None, 0, None
    while clock.jetzt() < ende:
        a = bild()
        if a is not None and a.size:
            hh, ww = a.shape[:2]
            mitte = a[hh // 4: 3 * hh // 4, ww // 4: 3 * ww // 4, :3]
            klein = a[::8, ::8, :3].astype("int16")
            gezeichnet = float(mitte.std()) > 20
            if gezeichnet:
                bestes = a
            if gezeichnet and clock.jetzt() - start >= EINSTELLEN_MIN and letztes is not None \
                    and letztes.shape == klein.shape and float(np.abs(klein - letztes).mean()) < 3:
                ruhig += 1
                if ruhig >= EINSTELLEN_RUHIG:
                    return a
            else:
                ruhig = 0
            letztes = klein
        clock.schlafen(500)
    return bestes if bestes is not None else a


def bild():
    """Was gerade auf der Karte zu sehen ist (PrintWindow, auch verdeckt) -> BGRA-Array oder None."""
    from Lib import vision as b
    h = fenster()
    if not h:
        return None
    a = b.fenster(h)
    return a.bgra if a is not None else None
