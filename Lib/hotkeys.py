"""Globale Tastenkürzel und die Eingabe-Sperre – über eigene Low-Level-Hooks.

Tastenkürzel (wie AutoHotkeys #UseHook):
- Ein Kürzel greift nur ohne zusätzliche Umschalt-/Strg-/Alt-/Win-Taste (wie "F1::"). Ausnahme: F1–F8
  gehen in GTA auch mit gehaltener Umschalttaste – damit sprintet man (Wunsch 02.01.: „Shift+W, dann geht F4 nicht“).
  Auf F9–F12 bleiben „mit“ und „ohne“ Umschalt getrennt, dort liegt jeweils etwas anderes.
- Mit Bedingung (wie #HotIf): ist sie nicht erfüllt, geht die Taste ganz normal weiter.
- Eigene, vom Hub gesendete Tasten werden übergangen.
- GTA (BattlEye) hängt einen eigenen Hook ein, der die F-Tasten schluckt. Windows fragt
  den zuletzt eingehängten Hook zuerst – deshalb hängt sich der Hub neu ein, sobald GTA
  aktiv wird (neu_einhaengen, aufgerufen von der Hook-Wache) und sobald gesperrt wird.

Eingabe-Sperre (solange Cashflow im Tastatur-Modus, ein GTA-Start oder Arena-Grind läuft):
- Jede echte Taste und jede Mausbewegung/-taste wird geschluckt – nichts kommt irgendwo an.
  Nur was der Hub selbst schickt (markiert mit winapi.MARKE), geht durch.
- Esc 1 Sekunde gedrückt halten = Abbruch (ruft die Abbruch-Funktion des Skripts auf).
- Der Maus-Hook hängt nur während der Sperre und solange GTA vorne ist (für M3, die mittlere Maustaste;
  1.0.26–1.1.6 war es Maustaste 4) – sonst läuft die Maus nie über Python. Außerhalb von GTA bleibt M3
  ein normaler Klick; in GTA gehört M3 dem Hub.
- Zusätzlich sperrt das Skript selbst per BlockInput, während es Tasten schickt
  (Windows-eigene Sperre; die Hooks sehen die Tasten trotzdem). Strg+Alt+Entf geht immer.

1.1.34/1.1.35 – Eingabe-Helfer (Lib/mousehelper.py, eigener Mini-Prozess): Normalerweise hängen die Hooks für M3 und
die Tastenkürzel NICHT im Hub, sondern dort. Der Hub schickt ihm eine Tabelle (welches Kürzel ist gerade frei, welches
nur mit GTA vorne) und bekommt nur die gedrückten Kürzel gemeldet – kein Tastendruck wartet mehr auf Python im Hub.
Der eigene Tastatur-Hook des Hubs hängt nur noch während der Sperre (die bleibt ganz im Hub) und als Rückfall, falls
der Helfer nicht läuft.
"""
import ctypes
import os
import subprocess
import sys
import threading
import time
from ctypes import wintypes

from . import textinput, winapi
from .log import protokoll

user32 = winapi.user32
LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
winapi.kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
winapi.kernel32.GetModuleHandleW.restype = wintypes.HMODULE


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("vkCode", wintypes.DWORD), ("scanCode", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


WM_APP_NEU = 0x8000 + 1
WM_APP_MAUS_AN = 0x8000 + 2
WM_APP_MAUS_AUS = 0x8000 + 3
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_XBUTTONDOWN, WM_XBUTTONUP = 0x020B, 0x020C
XBUTTON1 = 1                        # Maustaste 4 (seitlich, „zurück“); 2 wäre Maustaste 5
WM_MOUSEWHEEL = 0x020A
ESC = 0x1B
ABBRUCH_HALTEN = 1.0          # s – Esc so lange halten = Skript abbrechen
MODS_BIT = {"shift": 1, "ctrl": 2, "alt": 4, "win": 8}       # wie im Helfer
VK = {f"F{i}": 0x6F + i for i in range(1, 25)}
VK.update({c: ord(c) for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"})   # Buchstaben (z. B. T = Crew-Chat)


def _modifikatoren() -> frozenset:
    g = winapi.taste_gedrueckt
    m = set()
    if g(0x10):
        m.add("shift")
    if g(0x11):
        m.add("ctrl")
    if g(0x12):
        m.add("alt")
    if g(0x5B) or g(0x5C):
        m.add("win")
    return frozenset(m)


class Kuerzel:
    def __init__(self):
        self.liste = []            # [(vk, mods, aktion, bedingung, gta, melden)]
        self.geschluckt = set()    # vk, deren Loslassen auch geschluckt wird
        self.hook = None
        self.maus_hook = None
        self.thread_id = 0
        self._proc = HOOKPROC(self._rueckruf)          # Referenzen halten!
        self._maus_proc = HOOKPROC(self._maus_rueckruf)
        self._bereit = threading.Event()
        self._sperr_lock = threading.Lock()
        self.sperren_wegen = {}    # Grund -> Abbruch-Funktion
        self.gesperrt = False
        self._esc_seit = 0.0
        self._abbruch_lief = False
        self.m3 = None             # (aktion, gehoert_uns, bedingung) – M3 (mittlere Maustaste)
        self.gta_vorne = False     # von der Hook-Wache gesetzt (Maus-Hook nur dann)
        self._m3_unten = False
        self.rad = None            # aktion(delta) – Mausrad, solange rad_an (Crew-Eingabe offen)
        self.rad_an = False
        self.rad_frei = None       # rad_frei(x, y) -> True: Rad NICHT abfangen (z. B. Maus über der Karte bei T)
        # 1.1.34 (Wunsch 22.12.: ruckelig): M3 im eigenen Mini-Prozess (Lib/mousehelper.py) – sonst lief jede
        # Mausbewegung in GTA durch Python im Hub und wartete, wenn der Hub gerade rechnete
        self._helfer = None        # subprocess.Popen
        self._helfer_bereit = False
        self._helfer_an = None     # zuletzt an den Helfer gemeldet: Makros an?
        self._helfer_starts = 0
        self._helfer_lock = threading.Lock()
        self._helfer_schreib = threading.Lock()
        self._helfer_tabelle = None   # zuletzt an den Helfer geschickte Kürzel-Tabelle
        self._helfer_sperre = None
        self._ids = {}                # Kennung aus Lib/hubkeys.py -> (Nummer in liste, nur mit GTA vorne)
        self.m3_maus = True           # Instant Stop liegt auf der mittleren Maustaste
        self._eigene = 0              # so viele Einträge in liste sind eigene Makros, sie stehen hinter den mitgebrachten
        self._sprint = 0              # so viele ganz hinten sind F1–F8 mit Umschalt (_mit_sprint)
        self.notaus = 0, frozenset(), None    # (vk, Zusatztasten, Aktion) – geht auch während der Sperre
        self.pausiert = False         # der Hub wartet auf eine neue Taste: solange gehört dem Hub keine

    def eigene_setzen(self, eintraege: list, bedingung) -> None:
        """Eigene Makros [(vk, mods, aktion)] – nur mit GTA vorne. Gilt sofort, auch im laufenden Betrieb: die Liste wird
        in einem Rutsch getauscht, die mitgebrachten Kürzel davor behalten ihre Nummern."""
        fest = self.liste[:len(self.liste) - self._sprint - self._eigene]
        self._eigene = len(eintraege)
        self._mit_sprint(fest + [(vk, frozenset(mods), aktion, bedingung, True, None) for vk, mods, aktion in eintraege])
        self.zustand_pruefen()

    @staticmethod
    def _sprintet(vk: int, mods) -> bool:
        """Liegt etwas auf dieser Taste, das auch mit gehaltener Umschalttaste gehen soll?"""
        return VK["F1"] <= vk <= VK["F8"] and not mods

    def _mit_sprint(self, l: list) -> None:
        """l übernehmen und alles auf F1–F8 nochmal mit Umschalt anhängen, nur mit GTA vorne (sonst fehlte z. B. Umschalt+F5
        im Browser). Ganz hinten: liegt auf Umschalt+Taste schon etwas anderes, kommt das zuerst dran."""
        dazu = [(vk, frozenset({"shift"}), aktion, bedingung, True, None) for vk, mods, aktion, bedingung, _g, _m in l
                if self._sprintet(vk, mods)]
        self.liste, self._sprint = l + dazu, len(dazu)

    def pausieren(self, an: bool) -> None:
        """Während man eine Taste für ein Makro drückt, darf keine ein Makro auslösen."""
        self.pausiert = an
        self.zustand_pruefen()

    def neu(self, taste: str, aktion, bedingung=None, mods=(), gta=False, melden=None) -> None:
        """taste z. B. "F1" oder "T", mods z. B. ("shift",). aktion läuft in einem eigenen Thread.
        Nur genau diese Modifikatoren: „T“ ohne Umschalt/Strg/Alt (Umschalt+T geht normal durch).
        gta=True: nur, solange GTA vorne ist (prüft der Helfer selbst, sofort). bedingung: alles andere – der Hub
        rechnet sie laufend aus (zustand_pruefen) und prüft beim Auslösen nochmal; sie darf nichts protokollieren.
        melden: wird aufgerufen, wenn das Kürzel gedrückt wurde, aber gerade nicht frei war (z. B. Protokoll)."""
        self.liste.append((VK[taste], frozenset(mods), aktion, bedingung, gta, melden))

    def hub(self, id_: str, aktion, bedingung=None, gta=False, melden=None) -> None:
        """Wie neu(), die Taste steht aber in Lib/hubkeys.py und lässt sich im Hub ändern."""
        self._ids[id_] = len(self.liste), gta
        self.liste.append((0, frozenset(), aktion, bedingung, gta, melden))

    def umlegen(self) -> None:
        """Tasten aus Lib/hubkeys.py übernehmen: beim Start und nach jeder Änderung, gilt sofort."""
        from . import hubkeys
        l = self.liste[:len(self.liste) - self._sprint]
        for id_, (nr, gta) in self._ids.items():
            vk, mods, nur_gta = hubkeys.griff(id_)
            l[nr] = (vk, frozenset(mods), *l[nr][2:4], gta or nur_gta, l[nr][5])
        self._mit_sprint(l)
        if "panik" in self._ids:
            vk, mods, aktion = l[self._ids["panik"][0]][:3]
            self.notaus = vk, mods, aktion
        maus = hubkeys.taste("m3")[0] == hubkeys.M3
        if maus != self.m3_maus:
            self.m3_maus = maus
            self.m3_an_setzen(self._makros_an)
            self._posten(WM_APP_MAUS_AN)
        self.zustand_pruefen()

    def maus_m3(self, aktion, gehoert_uns, bedingung=None) -> None:
        """M3 (mittlere Maustaste): gehoert_uns() (z. B. GTA vorne) -> M3 wird
        geschluckt und aktion läuft, wenn bedingung() stimmt. Sonst geht der Klick ganz normal weiter."""
        self.m3 = (aktion, gehoert_uns, bedingung)

    def maus_rad(self, aktion) -> None:
        """Mausrad: solange rad_setzen(True) gilt, wird es geschluckt und aktion(delta) bekommt es (120 = eine Raste).
        Für die Crew-Eingabe – GTA hält den Mauszeiger in der Bildmitte, sonst bekäme GTA das Rad."""
        self.rad = aktion

    def rad_setzen(self, an: bool) -> None:
        if an != self.rad_an:
            self.rad_an = an
            self._posten(WM_APP_MAUS_AN)

    def gta_vorne_setzen(self, an: bool) -> None:
        """Hook-Wache: GTA ist vorne bzw. nicht mehr -> Maus-Hook (für M3) ein- bzw. aushängen."""
        if an != self.gta_vorne:
            self.gta_vorne = an
            self._posten(WM_APP_MAUS_AN)

    def _maus_noetig(self) -> bool:
        return self.gesperrt or (self.gta_vorne and self.m3 is not None and self.m3_maus and not self._helfer_bereit) \
            or (self.rad_an and self.rad is not None)

    def _tasten_noetig(self) -> bool:
        """1.1.35: eigener Tastatur-Hook nur während der Sperre oder ohne Helfer."""
        return self.gesperrt or not self._helfer_bereit

    # --- 1.1.34: M3-Helfer (eigener Prozess) -------------------------------------------------------------------
    HELFER_STARTS_MAX = 5

    def helfer_starten(self) -> bool:
        """Mini-Prozess für M3 starten. False = ging nicht -> der Hook im Hub übernimmt wie bisher."""
        with self._helfer_lock:
            if self._helfer is not None and self._helfer.poll() is None:
                return True
            if self._helfer_starts >= self.HELFER_STARTS_MAX:
                return False
            self._helfer_starts += 1
            exe = sys.executable
            if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
                exe = exe[:-10] + "pythonw.exe"
            skript = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mousehelper.py")
            try:
                self._helfer = subprocess.Popen([exe, "-I", "-S", skript, hex(winapi.MARKE)], stdin=subprocess.PIPE,
                                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                                creationflags=subprocess.CREATE_NO_WINDOW, close_fds=True)
            except OSError as e:
                protokoll(f"Maus-Helfer: Start ging nicht ({e!r}) – M3 läuft wie bisher im Hub")
                self._helfer = None
                return False
            self._helfer_an = None
            threading.Thread(target=self._helfer_lesen, args=(self._helfer,), name="Maus-Helfer", daemon=True).start()
            return True

    def _helfer_lesen(self, proc) -> None:
        try:
            for zeile in proc.stdout:
                t = zeile.decode("utf-8", "replace").strip()
                if t.startswith("taste "):
                    self._taste_gemeldet(t[6:])
                elif t == "m3":
                    self._m3_gedrueckt()
                elif t.startswith("vorbei "):
                    self._vorbei_gemeldet(t[7:])
                elif t == "bereit":
                    self._helfer_an = self._helfer_tabelle = self._helfer_sperre = None
                    self._helfer_bereit = True
                    self.m3_an_setzen(self._makros_an)
                    self._sperre_melden()
                    self.zustand_pruefen()                     # erst die Tabelle, dann den eigenen Hook aus
                    self._posten(WM_APP_MAUS_AN)               # Hub-eigene Hooks für M3/Kürzel aushängen
                    protokoll(f"Eingabe-Helfer bereit (PID {proc.pid}) – M3 und Tastenkürzel laufen außerhalb "
                              f"des Hubs")
                elif t == "hookfehler":
                    protokoll("Eingabe-Helfer: Windows lässt keinen Hook zu – der Hub übernimmt wieder selbst")
                    self._helfer_starts = self.HELFER_STARTS_MAX
                    try:
                        proc.kill()
                    except OSError:
                        pass
        except Exception:
            pass
        if self._helfer is proc:                               # Helfer weg: Hub übernimmt wieder
            self._helfer_bereit = False
            self._posten(WM_APP_MAUS_AN)
            if not getattr(self, "_endet", False):
                protokoll("Eingabe-Helfer beendet – M3 und Tastenkürzel laufen wieder im Hub")
                threading.Timer(3.0, self.helfer_starten).start()

    def _an_helfer(self, text: str) -> bool:
        p = self._helfer
        if p is None or not self._helfer_bereit:
            return False
        with self._helfer_schreib:
            try:
                p.stdin.write((text + "\n").encode("utf-8"))
                p.stdin.flush()
                return True
            except (OSError, ValueError):
                return False

    def zustand_pruefen(self) -> None:
        """1.1.35: Welche Kürzel gerade frei sind -> als Tabelle an den Helfer (nur, wenn sich etwas geändert hat).
        Läuft alle 400 ms und sofort bei Änderungen (Makros an/aus …). Jede Bedingung wird einmal ausgerechnet."""
        if not self._helfer_bereit:
            return
        werte, teile = {}, []
        for nr, (vk, mods, _a, bedingung, gta, melden) in enumerate(self.liste):
            if self.pausiert or textinput.gehoert_gta(vk):
                frei, melden = False, None
            elif bedingung is None:
                frei = True
            else:
                frei = werte.get(id(bedingung))
                if frei is None:
                    try:
                        frei = bool(bedingung())
                    except Exception:
                        frei = False
                    werte[id(bedingung)] = frei
            bits = sum(MODS_BIT[m] for m in mods)
            teile.append(f"{nr},{vk},{bits},{int(bool(gta))},{int(frei)},{int(melden is not None)}")
        tab = ";".join(teile)
        if tab != self._helfer_tabelle and self._an_helfer("tasten " + tab):
            self._helfer_tabelle = tab

    def _sperre_melden(self) -> None:
        if self._helfer_sperre != self.gesperrt and self._an_helfer("sperre 1" if self.gesperrt else "sperre 0"):
            self._helfer_sperre = self.gesperrt

    def _taste_gemeldet(self, nr_text: str) -> None:
        """Der Helfer hat ein Kürzel geschluckt: Bedingung nochmal prüfen (die Tabelle kann ~0,4 s alt sein)."""
        try:
            vk, _m, aktion, bedingung, _g, _me = self.liste[int(nr_text)]
        except (ValueError, IndexError):
            return
        if self.gesperrt:
            return
        try:
            frei = bedingung is None or bedingung()
        except Exception:
            frei = False
        if frei:
            threading.Thread(target=self._ausfuehren, args=(aktion,), daemon=True).start()
        else:
            protokoll(f"Taste {vk:#x}: übersprungen – Zustand hat sich gerade geändert")
            self.zustand_pruefen()

    def _vorbei_gemeldet(self, nr_text: str) -> None:
        try:
            melden = self.liste[int(nr_text)][5]
        except (ValueError, IndexError):
            return
        if melden is not None:
            threading.Thread(target=self._ausfuehren, args=(melden,), daemon=True).start()

    _m3_an_wunsch = _makros_an = False

    def m3_an_setzen(self, an: bool) -> None:
        """Makros an/aus an den Helfer melden (er nimmt M3 nur dann und nur mit GTA vorne)."""
        self._makros_an = bool(an)
        self._m3_an_wunsch = self._makros_an and self.m3 is not None and self.m3_maus
        if self._helfer_an != self._m3_an_wunsch and self._an_helfer("an 1" if self._m3_an_wunsch else "an 0"):
            self._helfer_an = self._m3_an_wunsch

    def _m3_gedrueckt(self) -> None:
        if not self.m3 or self.gesperrt:
            return
        aktion, _g, bedingung = self.m3
        try:
            frei = bedingung is None or bedingung()
        except Exception:
            frei = False
        if frei:
            threading.Thread(target=self._ausfuehren, args=(aktion,), name="M3", daemon=True).start()
        else:
            protokoll("M3: übersprungen – ein Skript läuft gerade")

    def starten(self) -> None:
        threading.Thread(target=self._schleife, name="Tastatur-Hook", daemon=True).start()
        self._bereit.wait(3)
        self.helfer_starten()                                  # 1.1.35: auch für die Tastenkürzel

    def neu_einhaengen(self) -> None:
        self._posten(WM_APP_NEU)

    def beenden(self) -> None:
        self._endet = True
        p = self._helfer
        if p is not None:
            try:
                p.stdin.close()                                    # Helfer beendet sich, sobald seine Eingabe endet
            except OSError:
                pass
        self._posten(0x0012)                                       # WM_QUIT

    def _posten(self, msg: int) -> None:
        if self.thread_id:
            user32.PostThreadMessageW(self.thread_id, msg, 0, 0)

    # --- Sperre -------------------------------------------------------------------------
    def sperren(self, grund: str, abbruch, leise: bool = False) -> None:
        """Ab jetzt kommt keine echte Eingabe mehr an (bis alle Gründe entsperrt sind)."""
        with self._sperr_lock:
            neu = not self.sperren_wegen
            self.sperren_wegen[grund] = abbruch
            if neu:
                self._esc_seit, self._abbruch_lief = 0.0, False
                self.gesperrt = True
        if neu:
            if not leise:                                          # Cashflow: bei jedem Run/Anti-AFK
                protokoll(f"Eingaben gesperrt ({grund}) – Esc 1 s halten = Abbruch")
            self._posten(WM_APP_MAUS_AN)
            self._posten(WM_APP_NEU)                               # als Erster in der Kette
            self._sperre_melden()                                  # Helfer hängt sich ganz aus

    def entsperren(self, grund: str, leise: bool = False) -> None:
        with self._sperr_lock:
            if grund not in self.sperren_wegen:
                return
            del self.sperren_wegen[grund]
            frei = not self.sperren_wegen
            if frei:
                self.gesperrt = False
        if frei:
            if not leise:
                protokoll(f"Eingaben wieder frei ({grund})")
            self._sperre_melden()                                  # erst der Helfer wieder rein, dann Hub raus
            self._posten(WM_APP_MAUS_AUS)

    def _abbruch_ausloesen(self) -> None:
        if self._abbruch_lief:
            return
        self._abbruch_lief = True
        with self._sperr_lock:
            fns = list(self.sperren_wegen.items())
        protokoll("Esc gehalten -> Abbruch: " + ", ".join(g for g, _ in fns))
        for grund, fn in fns:
            threading.Thread(target=self._ausfuehren, args=(fn,), name="Abbruch " + grund, daemon=True).start()

    # --- Hook-Thread --------------------------------------------------------------------
    def _einhaengen(self, an: bool = True, neu: bool = True) -> None:
        """Eigener Tastatur-Hook: an/aus; neu = neu einhängen (zuerst der neue, dann der alte weg – keine Lücke)."""
        alt = self.hook
        if not an:
            if alt:
                user32.UnhookWindowsHookEx(alt)
            self.hook = None
            self.geschluckt.clear()
            return
        if alt and not neu:
            return
        self.hook = user32.SetWindowsHookExW(13, self._proc, winapi.kernel32.GetModuleHandleW(None), 0)
        if alt:
            user32.UnhookWindowsHookEx(alt)

    def _maus(self, an: bool) -> None:
        if self.maus_hook:
            user32.UnhookWindowsHookEx(self.maus_hook)
            self.maus_hook = None
        if an:
            self.maus_hook = user32.SetWindowsHookExW(14, self._maus_proc,
                                                      winapi.kernel32.GetModuleHandleW(None), 0)

    def _schleife(self) -> None:
        self.thread_id = winapi.kernel32.GetCurrentThreadId()
        self._einhaengen()                                      # bis der Helfer bereit ist: wie bisher im Hub
        self._bereit.set()
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_APP_NEU:
                self._einhaengen(self._tasten_noetig(), neu=True)
                if self._maus_noetig():
                    self._maus(True)                            # auch die Maus wieder zuerst dran
            elif msg.message in (WM_APP_MAUS_AN, WM_APP_MAUS_AUS):
                self._maus(self._maus_noetig())
                self._einhaengen(self._tasten_noetig(), neu=False)
        self._maus(False)
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)
            self.hook = None

    def _rueckruf(self, code, wparam, lparam):
        try:
            if code == 0:
                kb = _KBDLLHOOKSTRUCT.from_address(lparam)
                if kb.dwExtraInfo != winapi.MARKE:
                    vk = kb.vkCode
                    unten = wparam in (0x0100, 0x0104)          # WM_KEYDOWN, WM_SYSKEYDOWN
                    if self.gesperrt:
                        return self._gesperrt(vk, unten)
                    if not unten:
                        if vk in self.geschluckt:
                            self.geschluckt.discard(vk)
                            return 1
                    elif not self.pausiert and not textinput.gehoert_gta(vk):
                        mods = None
                        for t_vk, t_mods, aktion, bedingung, gta, melden in self.liste:
                            if t_vk != vk:
                                continue
                            if mods is None:
                                mods = _modifikatoren()
                            if mods != t_mods or (gta and not winapi.gta_aktiv()):
                                continue
                            if bedingung is not None and not bedingung():
                                if melden is not None:
                                    threading.Thread(target=self._ausfuehren, args=(melden,), daemon=True).start()
                                continue
                            self.geschluckt.add(vk)
                            threading.Thread(target=self._ausfuehren, args=(aktion,), daemon=True).start()
                            return 1
        except Exception as e:                                   # der Hook darf nie hängen
            protokoll(f"Tastatur-Hook: Fehler {e!r}")
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _gesperrt(self, vk: int, unten: bool) -> int:
        """Gesperrt: alles schlucken. Esc halten = Abbruch, „GTA sofort schließen“ geht durch."""
        if unten and vk and vk == self.notaus[0] and self.notaus[2] and (
                _modifikatoren() - ({"shift"} if self._sprintet(vk, self.notaus[1]) else set()) == self.notaus[1]):
            threading.Thread(target=self._ausfuehren, args=(self.notaus[2],), name="Notaus", daemon=True).start()
            return 1
        if vk == ESC:
            jetzt = time.monotonic()
            if unten:
                if not self._esc_seit:
                    self._esc_seit = jetzt
                elif jetzt - self._esc_seit >= ABBRUCH_HALTEN:
                    self._abbruch_ausloesen()
            else:
                if self._esc_seit and jetzt - self._esc_seit >= ABBRUCH_HALTEN:
                    self._abbruch_ausloesen()
                self._esc_seit = 0.0
            return 1
        return 1

    def _maus_rueckruf(self, code, wparam, lparam):
        try:
            info = _MSLLHOOKSTRUCT.from_address(lparam) if code == 0 else None
            if info is not None and info.dwExtraInfo != winapi.MARKE:
                if self.gesperrt:
                    return 1
                if wparam == WM_MOUSEWHEEL and self.rad_an and self.rad is not None and not (
                        self.rad_frei is not None and self.rad_frei(info.pt.x, info.pt.y)):
                    self.rad(ctypes.c_short((info.mouseData >> 16) & 0xFFFF).value)
                    return 1
                # Wunsch 21.12.: Instant Stop wieder auf M3 (mittlere Maustaste) – Maustaste 4 ist wieder frei
                x1 = wparam in (WM_MBUTTONDOWN, WM_MBUTTONUP) and not self._helfer_bereit   # sonst: Helfer
                if x1 and wparam == WM_MBUTTONDOWN and self.m3 and self.m3_maus and self.m3[1]():
                    aktion, _g, bedingung = self.m3
                    self._m3_unten = True
                    if bedingung is None or bedingung():
                        threading.Thread(target=self._ausfuehren, args=(aktion,), name="M3", daemon=True).start()
                    else:
                        threading.Thread(target=protokoll, args=("M3: übersprungen – ein Skript läuft gerade",),
                                         daemon=True).start()
                    return 1
                if x1 and wparam == WM_MBUTTONUP and self._m3_unten:   # zum geschluckten Drücken
                    self._m3_unten = False
                    return 1
        except Exception as e:
            protokoll(f"Maus-Hook: Fehler {e!r}")
        return user32.CallNextHookEx(None, code, wparam, lparam)

    @staticmethod
    def _ausfuehren(aktion) -> None:
        try:
            aktion()
        except Exception as e:
            protokoll(f"Tastenkürzel: Fehler {e!r}")


kuerzel = Kuerzel()
