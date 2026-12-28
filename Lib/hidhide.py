"""1.5.14 (27.12.): Der virtuelle Controller ist nur für GTA da, kein anderes Spiel sieht ihn.

Ein virtueller Xbox-Controller steckt für ganz Windows drin: Ein Spiel neben dem AFK bekam jede Bewegung ab, und dein echter
Controller war dort nur Spieler 2. HidHide (Treiber, github.com/nefarius/HidHide) versteckt Geräte vor allen Programmen,
die nicht freigegeben sind. Freigegeben werden Steam (reicht die Eingaben an GTA weiter) und GTA selbst (ohne Steam).

GEMESSEN (27.12.2026, XInputGetCapabilitiesEx aus einem fremden Programm)
  virtueller Controller, nichts versteckt          Platz 1
  versteckt, auch direkt beim Einstecken           kein Platz belegt
  versteckt, Programm freigegeben                  Platz 1
  versteckt, GTA im Hintergrund                    Menüs und Kamera reagieren, fremdes Programm sieht nichts
  versteckt, zweiter Controller danach             bleibt auf Platz 2 (Platz 1 bleibt belegt, wirkt für andere aber leer)
Die Kennung ist nach jedem Einstecken dieselbe. Darum wird VOR dem Einstecken versteckt, es gibt keinen offenen Moment.

REGELN
  Echte Controller werden nie versteckt: nur Geräte, die am ViGEm-Bus hängen.
  Eigene Einträge des Nutzers in HidHide bleiben, wie sie sind: Der Hub fügt nur hinzu und nimmt nur Eigenes wieder heraus.
  Ist HidHide aus und stehen dort eigene Einträge, bleibt es aus (sonst verschwänden plötzlich seine Geräte).
  Vor jeder Änderung steht sie in der Merkdatei: Stürzt der Hub ab, räumt der nächste Start auf."""
import ctypes
import json
import os
import threading
import winreg
from ctypes import wintypes

from . import clock, controller, paths, winapi
from .log import protokoll

MERKER = "hidden-pad.json"
FREI_LESEN, FREI_SETZEN, WEG_LESEN, WEG_SETZEN, AN_LESEN, AN_SETZEN, UMGEKEHRT_LESEN = range(2048, 2055)
VERSUCHE = 10                            # HidHides eigenes Fenster hält den Zugang manchmal kurz besetzt
USB = r"USB\VID_045E&PID_028E" + "\\"
DIENST = 5                               # CM_DRP_SERVICE

_k = ctypes.WinDLL("kernel32", use_last_error=True)
_k.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD,
                           wintypes.HANDLE]
_k.CreateFileW.restype = wintypes.HANDLE
_k.DeviceIoControl.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                               ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
_k.CloseHandle.argtypes = [wintypes.HANDLE]
_k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k.OpenProcess.restype = wintypes.HANDLE
_k.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
_UNGUELTIG = wintypes.HANDLE(-1).value

_lock = threading.RLock()
_aktiv = False                           # der Hub versteckt gerade seinen Controller
_vorher: set = set()                     # virtuelle Controller anderer Programme, vor dem Einstecken
_gemeldet = ""


# --- Zugang zum Treiber ---------------------------------------------------------------------------------------------
def _ruf(nummer: int, ein: bytes = b"", platz: int = 0) -> bytes:
    """platz = Länge der Antwort, -1 = erst nachfragen (Listen will der Treiber auf das Byte genau)."""
    for versuch in range(VERSUCHE):
        h = _k.CreateFileW(r"\\.\HidHide", 0x80000000, 7, None, 3, 0x80, None)
        if h not in (None, _UNGUELTIG):
            break
        fehler = ctypes.get_last_error()
        if fehler == 2 or versuch == VERSUCHE - 1:           # 2 = nicht installiert (oder noch kein Neustart)
            raise ctypes.WinError(fehler)
        clock.schlafen(100)
    try:
        code, n = (32769 << 16) | (1 << 14) | (nummer << 2), wintypes.DWORD()
        if platz < 0:
            if not _k.DeviceIoControl(h, code, None, 0, None, 0, ctypes.byref(n), None):
                raise ctypes.WinError(ctypes.get_last_error())
            platz = n.value
            if not platz:
                return b""
        aus = ctypes.create_string_buffer(platz) if platz else None
        if not _k.DeviceIoControl(h, code, ein or None, len(ein), aus, platz, ctypes.byref(n), None):
            raise ctypes.WinError(ctypes.get_last_error())
        return aus.raw[:n.value] if platz else b""
    finally:
        _k.CloseHandle(h)


def _liste(nummer: int) -> list:
    return [x for x in _ruf(nummer, platz=-1).decode("utf-16-le", "replace").split("\0") if x]


def _liste_setzen(nummer: int, werte: list) -> None:
    _ruf(nummer, ("\0".join(werte) + "\0\0").encode("utf-16-le"))


def _an() -> bool:
    return _ruf(AN_LESEN, platz=1)[:1] == b"\1"


# --- Merkdatei ------------------------------------------------------------------------------------------------------
def _lesen() -> dict:
    try:
        with open(paths.daten(MERKER), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _schreiben(d: dict) -> None:
    paths.daten_anlegen()
    p = paths.daten(MERKER)
    with open(p + ".neu", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".neu", p)


# --- was versteckt und freigegeben wird -----------------------------------------------------------------------------
def _virtuelle() -> set:
    """Virtuelle Xbox-Controller, die gerade stecken. Ein echter Xbox-360-Controller meldet dieselbe Nummer, hängt aber
    nicht am ViGEm-Bus."""
    return {USB + f"{n:02d}" for n in range(1, 17)
            if [x.lower() for x in controller._wert(controller._eltern(USB + f"{n:02d}"), DIENST)] == ["vigembus"]}


def _naechste() -> str:
    """Diese Kennung bekommt der nächste virtuelle Controller: die erste freie."""
    return next(USB + f"{n:02d}" for n in range(1, 100) if controller._knoten(USB + f"{n:02d}") is None)


def _samt_kindern(id_: str) -> list:
    raus = [id_]
    for k in controller._kinder(id_):
        raus += _samt_kindern(k)
    return raus


def _programme() -> list:
    """Steam und GTA, soweit sie laufen, in der Schreibweise des Treibers (\\Device\\HarddiskVolume3\\…)."""
    import psutil
    raus = []
    for p in psutil.process_iter(["name"]):
        if (p.info["name"] or "").lower() not in ("steam.exe", *winapi.GTA_EXE):
            continue
        h = _k.OpenProcess(0x1000, False, p.pid)             # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            b, n = ctypes.create_unicode_buffer(2048), wintypes.DWORD(2048)
            if _k.QueryFullProcessImageNameW(h, 1, b, ctypes.byref(n)):          # 1 = PROCESS_NAME_NATIVE
                raus.append(b.value)
        finally:
            _k.CloseHandle(h)
    return raus


def _ergaenzen(d: dict, was: str, neu: list) -> None:
    """was = "weg" (verstecken) oder "frei" (Programm darf ihn sehen). Erst merken, dann eintragen."""
    lesen, setzen = (WEG_LESEN, WEG_SETZEN) if was == "weg" else (FREI_LESEN, FREI_SETZEN)
    da_ = _liste(lesen)
    klein = {x.lower() for x in da_}
    fehlt = [x for x in dict.fromkeys(neu) if x.lower() not in klein]
    if fehlt:
        d[was] = list(dict.fromkeys(d.get(was, []) + fehlt))
        _schreiben(d)
        _liste_setzen(setzen, da_ + fehlt)


def _heraus(d: dict, was: str, alte: list) -> None:
    lesen, setzen = (WEG_LESEN, WEG_SETZEN) if was == "weg" else (FREI_LESEN, FREI_SETZEN)
    raus = {x.lower() for x in alte}
    da_ = _liste(lesen)
    bleibt = [x for x in da_ if x.lower() not in raus]
    if len(bleibt) != len(da_):
        _liste_setzen(setzen, bleibt)
    d[was] = [x for x in d.get(was, []) if x.lower() not in raus]


def _freigeben(d: dict) -> None:
    """Steam, GTA und was beim letzten Mal davon lief: So darf GTA schon beim Start hineinsehen."""
    bekannt = list(dict.fromkeys(_programme() + d.get("programme", [])))[:6]
    if bekannt != d.get("programme"):
        d["programme"] = bekannt
        _schreiben(d)
    _ergaenzen(d, "frei", bekannt)


def _melden(text: str) -> None:
    global _gemeldet
    if text != _gemeldet:
        _gemeldet = text
        protokoll("Virtueller Controller: " + text)


# --- für den Hub ----------------------------------------------------------------------------------------------------
def da() -> bool:
    """Installiert? Den Dienst kennt Windows schon vor dem Neustart."""
    return bool(winapi.reg_lesen(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\HidHide", "ImagePath", ""))


def geladen() -> bool:
    """Antwortet der Treiber? Nach der Installation erst nach einem Neustart. Kurz besetzt zählt als geladen."""
    try:
        _an()
        return True
    except FileNotFoundError:
        return False
    except OSError:
        return True


def vor_einstecken() -> bool:
    """Versteckt den Controller, bevor er da ist. False = geht nicht, dann sehen ihn auch andere Spiele."""
    global _aktiv, _vorher
    if not da():
        return False
    with _lock:
        try:
            d = _lesen()
            an = _an()
            fremd = [x for x in _liste(WEG_LESEN) if x not in d.get("weg", [])]
            if _ruf(UMGEKEHRT_LESEN, platz=1)[:1] == b"\1" or (fremd and not an):
                _melden("nicht versteckt – in HidHide ist etwas Eigenes eingestellt, das der Hub nicht verändert")
                return False
            _vorher = _virtuelle()
            usb = _naechste()
            _freigeben(d)
            _ergaenzen(d, "weg", [usb] + d.get("kennungen", {}).get(usb, []))
            if not an:
                d["angemacht"] = True
                _schreiben(d)
                _ruf(AN_SETZEN, b"\1")
            _aktiv = True
            return True
        except OSError as e:
            _melden(f"nicht versteckt – HidHide antwortet nicht ({e.strerror or e!r})")
            return False


def nach_einstecken() -> None:
    """Jetzt stehen die echten Kennungen fest: merken, Fehlendes nachtragen, falsch Geratenes heraus. Windows legt die
    Untergeräte erst nach und nach an, darum mehrmals (auch aus takt)."""
    if not _aktiv:
        return
    with _lock:
        try:
            unsere = sorted(_virtuelle() - _vorher)
            if not unsere:
                return
            d = _lesen()
            alle = [x for u in unsere for x in _samt_kindern(u)]
            _heraus(d, "weg", [x for x in d.get("weg", []) if x not in alle])
            _ergaenzen(d, "weg", alle)
            kennungen = {unsere[0]: _samt_kindern(unsere[0])[1:]}
            if kennungen != d.get("kennungen"):
                d["kennungen"] = kennungen
                _schreiben(d)
            _melden("versteckt – nur Steam und GTA sehen ihn")
        except OSError as e:
            _melden(f"nicht ganz versteckt ({e.strerror or e!r})")


def weiter() -> None:
    """Der Hub wurde neu gestartet, sein Controller steckt noch (padbridge): beim Verstecken weitermachen."""
    global _aktiv, _vorher
    with _lock:
        d = _lesen()
        _vorher = _virtuelle() - set(d.get("kennungen", {}))
        _aktiv = bool(d.get("weg"))


def takt() -> None:
    """Alle 5 s, solange er steckt: GTA oder Steam kam erst danach dazu."""
    if not _aktiv or not _lock.acquire(blocking=False):
        return
    try:
        _freigeben(_lesen())
        nach_einstecken()
    except OSError as e:
        _melden(f"Freigabe ging nicht ({e.strerror or e!r})")
    finally:
        _lock.release()


def aufraeumen() -> None:
    """Nach dem Ausstecken, beim Beenden und beim Start (Absturz): alles Eigene wieder aus HidHide heraus."""
    global _aktiv
    with _lock:
        d = _lesen()
        _aktiv = False
        if not (d.get("weg") or d.get("frei") or d.get("angemacht")):
            return
        if not da():                                         # inzwischen deinstalliert
            for k in ("weg", "frei", "angemacht"):
                d.pop(k, None)
            _schreiben(d)
            return
        try:
            _heraus(d, "weg", d.get("weg", []))
            _heraus(d, "frei", d.get("frei", []))
            if d.pop("angemacht", False) and not _liste(WEG_LESEN):      # sonst hat der Nutzer es inzwischen selbst in Gebrauch
                _ruf(AN_SETZEN, b"\0")
            _schreiben(d)
        except OSError as e:                                 # Merkdatei bleibt: der nächste Start versucht es nochmal
            _melden(f"HidHide ließ sich nicht aufräumen ({e.strerror or e!r})")
