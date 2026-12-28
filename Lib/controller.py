"""Alle echten Controller ausschalten – Knopf „Controller aus“ in der GTA-Kachel (Wunsch 27.12.: „für alle Controller, die als
Hardware angeschlossen sind“).

Der Reihe nach, je Controller:
  1. richtig ausschalten  XInput #103 (Xbox über Funk-Empfänger) bzw. Bluetooth-Verbindung trennen (klassisches Bluetooth, z. B.
                          PlayStation). Danach ist er aus; anschalten wie immer am Controller.
  2. in Windows aus       geht das nicht (Kabel; Xbox über Bluetooth LE – beide Wege antworten dort 1167, gemessen 27.12.):
                          Gerät deaktivieren, wie im Geräte-Manager. GTA und alle anderen sehen ihn nicht mehr, bis derselbe
                          Knopf ihn wieder einschaltet.
                          Bluetooth: Ohne Verbindung geht der Controller nach ein paar Sekunden selbst ganz aus. Dann löst der
                          Hub die Sperre von allein, und die Xbox-Taste schaltet ihn wieder ganz normal ein (1.5.5; vorher
                          kam er bis zum nächsten Klick im Hub nicht zurück). Meldet er sich sofort wieder, war er noch an:
                          einmal nachfassen und länger warten. Das läuft unsichtbar mit, die Kachel zeigt gleich „Ausgeschaltet“ (1.5.11).
                          Gleich nach dem Verbinden liest Windows den Controller noch ein, dann hält ihn der Bluetooth-Dienst
                          fest (Code 23, gemessen 27.12.): kurz warten und mehrmals versuchen (_sperren, 1.5.9).
                          Kabel: gesperrt bis zum nächsten Klick – oder bis er abgezogen und wieder eingesteckt wird.
Sicherheit:
  · ohne CM_DISABLE_PERSIST: Ein Neustart des PCs macht ihn in jedem Fall wieder an
  · data\\controller-aus.json merkt sich die Geräte VOR dem Abschalten; der Hub schaltet sie beim Beenden und nach einem Absturz
    beim nächsten Start wieder ein
  · virtuelle Controller (hängen unter ROOT\\ – der vom Hub, Steam, reWASD …) sind keine Hardware und bleiben immer in Ruhe
  · Geräte, an denen auch Tastatur oder Maus hängt (manche Tastaturen melden sich zusätzlich als Gamecontroller), nie"""
import ctypes
import json
import os
import re
import threading
import time
from ctypes import wintypes

from . import paths
from .log import protokoll

DATEI = "controller-aus.json"
HID_KLASSE = "{745a17a0-74d3-11d0-b6fe-00a0c90f57da}"
SPIEL = "HID_DEVICE_SYSTEM_GAME"                     # so nennt Windows Gamepads, Joysticks und Lenkräder
TASTEN = ("HID_DEVICE_SYSTEM_KEYBOARD", "HID_DEVICE_SYSTEM_MOUSE")
VORHANDEN, KLASSE = 0x100, 0x200                     # CM_GETIDLIST_FILTER_PRESENT / _CLASS
HARDWARE_IDS, NAME, FREUNDLICH = 2, 1, 13            # CM_DRP_…
ZUGRIFF = 0x33                                       # CR_ACCESS_DENIED
VETO = 0x17                                          # CR_REMOVE_VETOED
OHNE_FENSTER, SOFORT = 4, 1                          # CM_DISABLE_UI_NOT_OK, CM_DISABLE_ABSOLUTE
FREI_NACH = (15.0, 25.0)                             # s: Bluetooth – so lange gesperrt lassen; zweiter Wert = Nachfassen
                                                     # Gemessen 27.12.: nach 8 s kam er von selbst wieder, nach 25 s blieb er aus
NOCH_AN = 6.0                                        # s: so schnell wieder da = er war gar nicht aus (läuft unsichtbar mit)
JUNG = 7.0                                           # s: so lange nach dem Verbinden lässt Windows ihn in Ruhe einlesen
NOCHMAL = (3.0, 5.0)                                 # s: Pausen vor dem 2. und 3. Versuch, wenn ihn jemand festhält
WARTEN = 1.5                                         # s: so lange darf ein Controller brauchen, bis er weg ist

_cm = ctypes.WinDLL("cfgmgr32")
_lock = threading.Lock()
_auftrag = 0                                         # zählt jeden Klick: ein alter „Sperre lösen“-Lauf hört dann auf
laeuft = False
_ausgang = False                                     # Bluetooth-Controller ist gesperrt, bis er ganz aus ist
_da_seit: dict = {}                                  # Gerät -> seit wann verbunden (time.monotonic)
_frei_um = 0.0                                       # wann die letzte Sperre gelöst wurde (nur fürs Protokoll)
_gezogen: set = set()                                # gesperrte Controller am Kabel, die inzwischen abgezogen wurden
bluetooth = False                                    # letztes Ausschalten: nur Bluetooth, die Sperre löst sich von selbst


# --- Geräte lesen --------------------------------------------------------------------------------------------------
def _knoten(id_: str):
    n = wintypes.DWORD()
    return n.value if _cm.CM_Locate_DevNodeW(ctypes.byref(n), ctypes.c_wchar_p(id_), 0) == 0 else None


def _id(n: int) -> str:
    b = ctypes.create_unicode_buffer(400)
    return b.value if _cm.CM_Get_Device_IDW(n, b, 400, 0) == 0 else ""


def _eltern(id_: str) -> str:
    n, e = _knoten(id_), wintypes.DWORD()
    return _id(e.value) if n is not None and _cm.CM_Get_Parent(ctypes.byref(e), n, 0) == 0 else ""


def _kinder(id_: str) -> list:
    n, k, erg = _knoten(id_), wintypes.DWORD(), []
    if n is None or _cm.CM_Get_Child(ctypes.byref(k), n, 0) != 0:
        return erg
    while True:
        erg.append(_id(k.value))
        if _cm.CM_Get_Sibling(ctypes.byref(k), k.value, 0) != 0:
            return erg


def _wert(id_: str, was: int) -> list:
    n, laenge = _knoten(id_), wintypes.ULONG(4096)
    b = ctypes.create_unicode_buffer(2048)
    if n is None or _cm.CM_Get_DevNode_Registry_PropertyW(n, was, None, b, ctypes.byref(laenge), 0) != 0:
        return []
    return [x for x in b[:laenge.value // 2].split("\0") if x]


class _Schluessel(ctypes.Structure):
    _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8), ("pid", wintypes.DWORD)]


# System.Devices.Connected: gekoppelte Bluetooth-Geräte kennt Windows auch, wenn sie aus sind – das hier sagt, ob verbunden
VERBUNDEN = _Schluessel(0x83DA6326, 0x97A6, 0x4088, (ctypes.c_ubyte * 8)(0x94, 0x53, 0xA1, 0x92, 0x3F, 0x57, 0x3B, 0x29), 15)


AKKU = _Schluessel(0x104EA319, 0x6EE2, 0x4701, (ctypes.c_ubyte * 8)(0xBD, 0x47, 0x8D, 0xDB, 0xF4, 0x25, 0xBB, 0xE5), 2)


def akku(geraete: list) -> str:
    """Zuletzt gemeldeter Akkustand (Bluetooth) fürs Protokoll, auch wenn sie schon weg sind. "" = unbekannt."""
    erg = []
    for g in geraete:
        n, art, w, laenge = _knoten(g), wintypes.ULONG(), ctypes.c_ubyte(0), wintypes.ULONG(1)
        if n is not None and _cm.CM_Get_DevNode_PropertyW(n, ctypes.byref(AKKU), ctypes.byref(art), ctypes.byref(w),
                                                          ctypes.byref(laenge), 0) == 0:
            erg.append(f"{w.value} %")
    return ", ".join(erg)


def _verbunden(geraet: str) -> bool:
    if not geraet.upper().startswith("BTH"):
        return True                                  # Kabel und Funk-Empfänger: da = da
    n, art, w, laenge = _knoten(geraet), wintypes.ULONG(), ctypes.c_byte(0), wintypes.ULONG(1)
    if n is None or _cm.CM_Get_DevNode_PropertyW(n, ctypes.byref(VERBUNDEN), ctypes.byref(art), ctypes.byref(w),
                                                 ctypes.byref(laenge), 0) != 0:
        return True                                  # Windows sagt es nicht: wie bisher
    return w.value != 0


def _hid_geraete() -> list:
    n, f = wintypes.ULONG(), VORHANDEN | KLASSE
    if _cm.CM_Get_Device_ID_List_SizeW(ctypes.byref(n), HID_KLASSE, f) != 0 or not n.value:
        return []
    b = ctypes.create_unicode_buffer(n.value)
    return [x for x in b[:n.value].split("\0") if x] if _cm.CM_Get_Device_ID_ListW(HID_KLASSE, b, n.value, f) == 0 else []


def _mit_tasten(id_: str, tiefe: int = 0) -> bool:
    """Hängt an diesem Gerät auch eine Tastatur oder Maus?"""
    if any(t in h for h in _wert(id_, HARDWARE_IDS) for t in TASTEN):
        return True
    return tiefe < 6 and any(_mit_tasten(k, tiefe + 1) for k in _kinder(id_))


def _geraet(hid: str) -> str:
    """Gamecontroller-Eintrag -> das Gerät dahinter (USB, Bluetooth …), das man abschaltet; "" = keine echte Hardware."""
    kette, x = [], hid
    while x and not x.upper().startswith(("PCI\\", "ACPI\\")):       # bis zum Mainboard
        if x.upper().startswith(("ROOT\\", "HTREE\\")) or len(kette) > 14:
            return ""                                # vorher schon am Ende: von einem Programm gemacht, also virtuell
        kette.append(x)
        x = _eltern(x)
    if not x:
        return ""
    oben = kette[1] if len(kette) > 1 else ""
    for k in kette[1:]:
        if k.upper().startswith("BTHLE\\DEV_"):      # Bluetooth LE: das ganze Gerät, nicht nur seinen HID-Dienst
            oben = k
    return "" if not oben or _mit_tasten(oben) else oben


def alle() -> list:
    """[(Gerät, Name)] der echten Controller, die gerade da sind."""
    erg = {}
    for hid in _hid_geraete():
        if any(SPIEL in h for h in _wert(hid, HARDWARE_IDS)):
            g = _geraet(hid)
            if g and g not in erg and _verbunden(g):
                erg[g] = next(iter(_wert(g, FREUNDLICH) or _wert(g, NAME) or _wert(hid, NAME)), "Controller")
    return list(erg.items())


def ohne_xinput() -> bool:
    """Gibt es einen echten Controller, den Windows nicht als Xbox-Controller führt (PlayStation, Switch, Lenkrad …)?"""
    return any("IG_" not in hid.upper() and "VID_045E" not in hid.upper() and "VID&02045E" not in hid.upper()
               for hid in _hid_geraete() if any(SPIEL in h for h in _wert(hid, HARDWARE_IDS)) and _verbunden(_geraet(hid)))


# --- ausschalten ---------------------------------------------------------------------------------------------------
class _Faehigkeiten(ctypes.Structure):
    _fields_ = [("caps", ctypes.c_byte * 20), ("vid", wintypes.WORD), ("pid", wintypes.WORD), ("rest", ctypes.c_byte * 8)]


def _xinput_aus(geraet: str) -> bool:
    """Xbox-Controller am Funk-Empfänger: der Ausschaltbefehl, den auch das alte Windows-Zubehör benutzt."""
    m = re.search(r"VID_([0-9A-F]{4})&PID_([0-9A-F]{4})", geraet, re.IGNORECASE)
    if not m:
        return False
    vid, pid, ging = int(m.group(1), 16), int(m.group(2), 16), False
    try:
        x = ctypes.WinDLL("xinput1_4")
        for i in range(4):
            f = _Faehigkeiten()
            if x[108](1, i, 0, ctypes.byref(f)) == 0 and (f.vid, f.pid) == (vid, pid):
                ging = x[103](i) == 0 or ging
    except (OSError, AttributeError):
        pass
    return ging


def _bluetooth_aus(geraet: str) -> bool:
    """Klassisches Bluetooth (PlayStation & Co.): Verbindung trennen, dann geht der Controller aus. Die Kopplung bleibt."""
    m = re.search(r"BTHENUM\\.*[&_]([0-9A-F]{12})_C[0-9A-F]+$", geraet, re.IGNORECASE)
    if not m:
        return False
    try:
        bt, k = ctypes.WinDLL("bthprops.cpl"), ctypes.WinDLL("kernel32")
        bt.BluetoothFindFirstRadio.restype = wintypes.HANDLE
        bt.BluetoothFindRadioClose.argtypes = [wintypes.HANDLE]
        k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                                      wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        h, n, adresse = wintypes.HANDLE(), wintypes.DWORD(), ctypes.c_ulonglong(int(m.group(1), 16))
        suche = bt.BluetoothFindFirstRadio(ctypes.byref(wintypes.DWORD(4)), ctypes.byref(h))
        if not suche:
            return False
        try:
            return bool(k.DeviceIoControl(h, 0x41000C, ctypes.byref(adresse), 8, None, 0, ctypes.byref(n), None))
        finally:
            k.CloseHandle(h)
            bt.BluetoothFindRadioClose(suche)
    except (OSError, AttributeError):
        return False


def _deaktivieren(geraet: str) -> int:
    n = _knoten(geraet)
    if n is None:
        return -1
    r = _cm.CM_Disable_DevNode(n, OHNE_FENSTER)          # ohne PERSIST: gilt höchstens bis zum Neustart
    if r == VETO:                                        # GTA oder Steam hält ihn offen -> wie Stecker ziehen
        r = _cm.CM_Disable_DevNode(n, OHNE_FENSTER | SOFORT)
    return r


def _sperren(geraet: str) -> int:
    """Abschalten, auch wenn ihn gerade jemand festhält: erst fertig einlesen lassen, dann bis zu drei Versuche."""
    pause = max(0.0, JUNG - (time.monotonic() - _da_seit.get(geraet, -1e9))) if geraet.upper().startswith("BTH") else 0.0
    for n, pause in enumerate((pause, *NOCHMAL)):
        time.sleep(pause)
        r = _deaktivieren(geraet)
        if r != VETO:
            return r
        protokoll(f"Controller: Windows hält ihn gerade fest (Versuch {n + 1})")
    return r


def _aktivieren(geraet: str) -> int:
    n = _knoten(geraet)
    return _cm.CM_Enable_DevNode(n, 0) if n is not None else -1


def _merker() -> str:
    return paths.daten(DATEI)


def gemerkt() -> list:
    """[(Gerät, Name)], die der Hub in Windows abgeschaltet hat."""
    try:
        with open(_merker(), encoding="utf-8") as f:
            return [(str(g), str(n)) for g, n in json.load(f)]
    except (OSError, ValueError, TypeError):
        return []


def _merken(liste: list) -> None:
    if liste:
        paths.daten_anlegen()
        with open(_merker(), "w", encoding="utf-8") as f:
            json.dump(liste, f, ensure_ascii=False)
    elif os.path.exists(_merker()):
        os.remove(_merker())


_stand, _stand_um = (0, 0), 0.0


def geht_aus() -> bool:
    """Bluetooth-Controller ist noch gesperrt, bis er ganz aus ist – die Sperre löst sich von selbst."""
    return _ausgang


def _merke_zeiten(da: dict) -> None:
    global _frei_um
    jetzt = time.monotonic()
    for g in [g for g in _da_seit if g not in da]:
        del _da_seit[g]
    for g, name in da.items():
        if g not in _da_seit:
            _da_seit[g] = jetzt
            if _frei_um and g.upper().startswith("BTH"):
                protokoll(f"Controller: {name} wieder verbunden, {jetzt - _frei_um:.0f} s nach dem Lösen der Sperre")
                _frei_um = 0.0


def _neu_eingesteckt(kabel: list) -> None:
    """Abgezogen und wieder eingesteckt heißt: Ich will ihn benutzen."""
    da = {g for g in kabel if _knoten(g) is not None}
    zurueck = list(da & _gezogen)
    _gezogen.clear()
    _gezogen.update(set(kabel) - da)
    if zurueck:
        threading.Thread(target=einschalten, args=("neu eingesteckt", zurueck, _auftrag), daemon=True, name="Controller an").start()


def stand() -> tuple:
    """-> (echte Controller, die gerade an sind, vom Hub in Windows abgeschaltete) – für die Kachel, höchstens 2x je Sekunde neu"""
    global _stand, _stand_um
    if not laeuft and time.monotonic() - _stand_um > 0.45:
        try:
            da, weg = alle(), gemerkt()
            _merke_zeiten(dict(da))
            if weg and not _lock.locked():           # wieder da (neu eingesteckt): gilt nicht mehr als abgeschaltet
                rest = [e for e in weg if e[0] not in dict(da)]
                if len(rest) < len(weg):
                    _merken(rest)
                    weg = rest
                _neu_eingesteckt([g for g, _n in weg if not g.upper().startswith("BTH")])
            _stand = len(da), len(weg)
        except OSError:
            pass
        _stand_um = time.monotonic()
    return _stand


def _weg(geraet: str) -> bool:
    ende = time.monotonic() + WARTEN
    while time.monotonic() < ende:
        if geraet not in dict(alle()):
            return True
        time.sleep(0.1)
    return False


def _sperre_loesen(geraete: list, nr: int, versuch: int = 0) -> None:
    global _ausgang
    try:
        _freigeben(geraete, nr, versuch)
    finally:
        if nr == _auftrag:                           # sonst läuft schon ein neuerer Auftrag
            _ausgang = False


def _freigeben(geraete: list, nr: int, versuch: int) -> None:
    """Bluetooth-Controller nach ein paar Sekunden wieder freigeben – dann sind sie aus und hören auf ihre eigene Taste."""
    global _frei_um, _ausgang
    ende = time.monotonic() + FREI_NACH[versuch]
    while time.monotonic() < ende:
        time.sleep(0.1)
        if nr != _auftrag:
            return                                   # inzwischen selbst geklickt
    if nr != _auftrag:
        return
    einschalten("Sperre gelöst, die Taste am Controller geht wieder", nur=geraete, nr=nr)
    _frei_um = time.monotonic()
    if nr == _auftrag:
        _ausgang = False                             # nur die Kontrolle danach läuft noch
    if versuch + 1 >= len(FREI_NACH):
        return
    ende = time.monotonic() + NOCH_AN
    while time.monotonic() < ende:
        time.sleep(0.1)
        if nr != _auftrag:
            return
        an = [g for g in geraete if g in dict(alle())]
        if an:
            protokoll("Controller: war noch nicht aus – nochmal, mit längerer Pause")
            ausschalten(versuch + 1, an)
            return


def ausschalten(versuch: int = 0, nur=None) -> tuple:
    """-> (richtig aus, in Windows aus, ging nicht) als Listen von Namen"""
    global laeuft, _stand_um, _auftrag, bluetooth, _ausgang
    with _lock:
        laeuft = True
        try:
            _auftrag += 1
            aus, windows, nicht, frei = [], [], [], []
            for geraet, name in alle():
                if nur is not None and geraet not in nur:
                    continue
                if (_xinput_aus(geraet) or _bluetooth_aus(geraet)) and _weg(geraet):
                    aus.append(name)
                    protokoll(f"Controller: {name} ausgeschaltet")
                    continue
                alt = gemerkt()
                _merken([e for e in alt if e[0] != geraet] + [(geraet, name)])      # erst merken, dann abschalten
                r = _sperren(geraet)
                if r == 0:
                    windows.append(name)
                    if geraet.upper().startswith("BTH"):
                        frei.append(geraet)
                    protokoll(f"Controller: {name} in Windows abgeschaltet")
                else:
                    _merken(alt)
                    nicht.append(name)
                    protokoll(f"Controller: {name} ließ sich nicht abschalten (Code {r})"
                              + (" – der Hub hat keine Admin-Rechte" if r == ZUGRIFF else ""))
            bluetooth = bool(frei) and len(frei) == len(windows)
            _ausgang = bool(frei)
            if frei:
                threading.Thread(target=_sperre_loesen, args=(frei, _auftrag, versuch), daemon=True, name="Controller frei").start()
            return aus, windows, nicht
        finally:
            laeuft, _stand_um = False, 0.0


def einschalten(grund: str = "", nur=None, nr=None) -> tuple:
    """Alle, die der Hub in Windows abgeschaltet hat, wieder an. -> (Namen, die an sind, Namen, bei denen es nicht ging)"""
    global laeuft, _stand_um, _auftrag, _ausgang
    with _lock:
        laeuft = True
        try:
            an, bleibt = [], []
            if nr is None:
                _auftrag += 1
                _ausgang = False
            elif nr != _auftrag:
                return an, bleibt
            for geraet, name in gemerkt():
                if nur is not None and geraet not in nur:
                    bleibt.append((geraet, name))
                    continue
                r = _aktivieren(geraet)
                if r in (0, -1):                     # -1: gibt es nicht mehr (abgezogen, entkoppelt)
                    an.append(name)
                    protokoll(f"Controller: {name} wieder eingeschaltet" + (f" ({grund})" if grund else ""))
                else:
                    bleibt.append((geraet, name))
                    protokoll(f"Controller: {name} ließ sich nicht einschalten (Code {r}) – ein Neustart des PCs hilft sicher")
            _merken(bleibt)
            return an, [n for _g, n in bleibt]
        finally:
            laeuft, _stand_um = False, 0.0
