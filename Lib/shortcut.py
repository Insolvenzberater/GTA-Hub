"""Startmenü-Verknüpfung „GTA Hub“ mit Logo und Taskleisten-Kennung (Wunsch 15.12.).

Windows nimmt das Taskleisten-Symbol über die Kennung „GTAHub.Hub“ (siehe GTA-Hub.pyw) aus der passenden
Startmenü-Verknüpfung. Zeigt die ins Leere (z. B. ein gelöschter Testordner), kommt ein weißes Blatt.
Darum prüft der Hub bei jedem Start: Verknüpfung da, zeigt auf DIESEN Hub, hat Logo + Kennung – sonst neu schreiben.
1.7.0: Auch das Setup legt seine Verknüpfungen hierüber an (Aufruf: python -m Lib.shortcut <Datei> [Zusatz])."""
import ctypes
import os
import sys
from ctypes import wintypes

import comtypes
from comtypes import COMMETHOD, GUID, HRESULT, IUnknown
from comtypes.persist import IPersistFile

KENNUNG = "GTAHub.Hub"
NAME = "GTA Hub.lnk"


def _pfad() -> str:
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs", NAME)


def _soll():
    hier = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    return exe, f'"{os.path.join(hier, "GTA-Hub.pyw")}"', hier, os.path.join(hier, "Lib", "GTA-Hub-Triangle.ico")


# --- Verknüpfung lesen und schreiben (IShellLinkW: jeder Benutzername im Pfad geht) ---------------------------------
class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", GUID), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("pwsz", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]


class _Link(IUnknown):
    _iid_ = GUID("{000214F9-0000-0000-C000-000000000046}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetPath", (["in"], wintypes.LPWSTR), (["in"], ctypes.c_int), (["in"], ctypes.c_void_p), (["in"], wintypes.DWORD)),
        COMMETHOD([], HRESULT, "GetIDList", (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "SetIDList", (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "GetDescription", (["in"], wintypes.LPWSTR), (["in"], ctypes.c_int)),
        COMMETHOD([], HRESULT, "SetDescription", (["in"], wintypes.LPCWSTR)),
        COMMETHOD([], HRESULT, "GetWorkingDirectory", (["in"], wintypes.LPWSTR), (["in"], ctypes.c_int)),
        COMMETHOD([], HRESULT, "SetWorkingDirectory", (["in"], wintypes.LPCWSTR)),
        COMMETHOD([], HRESULT, "GetArguments", (["in"], wintypes.LPWSTR), (["in"], ctypes.c_int)),
        COMMETHOD([], HRESULT, "SetArguments", (["in"], wintypes.LPCWSTR)),
        COMMETHOD([], HRESULT, "GetHotkey", (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "SetHotkey", (["in"], wintypes.WORD)),
        COMMETHOD([], HRESULT, "GetShowCmd", (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "SetShowCmd", (["in"], ctypes.c_int)),
        COMMETHOD([], HRESULT, "GetIconLocation", (["in"], wintypes.LPWSTR), (["in"], ctypes.c_int), (["in"], ctypes.POINTER(ctypes.c_int))),
        COMMETHOD([], HRESULT, "SetIconLocation", (["in"], wintypes.LPCWSTR), (["in"], ctypes.c_int)),
        COMMETHOD([], HRESULT, "SetRelativePath", (["in"], wintypes.LPCWSTR), (["in"], wintypes.DWORD)),
        COMMETHOD([], HRESULT, "Resolve", (["in"], wintypes.HWND), (["in"], wintypes.DWORD)),
        COMMETHOD([], HRESULT, "SetPath", (["in"], wintypes.LPCWSTR))]


class _Eigenschaften(IUnknown):
    _iid_ = GUID("{886D8EEB-8CF2-4446-8D02-CDBA1DBDCF99}")
    _methods_ = [
        COMMETHOD([], HRESULT, "GetCount", (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "GetAt", (["in"], wintypes.DWORD), (["in"], ctypes.c_void_p)),
        COMMETHOD([], HRESULT, "GetValue", (["in"], ctypes.POINTER(_PROPERTYKEY)), (["in"], ctypes.POINTER(_PROPVARIANT))),
        COMMETHOD([], HRESULT, "SetValue", (["in"], ctypes.POINTER(_PROPERTYKEY)), (["in"], ctypes.POINTER(_PROPVARIANT))),
        COMMETHOD([], HRESULT, "Commit")]


_SCHLUESSEL = _PROPERTYKEY(GUID("{9F4C2855-9F79-4B39-A8D0-E1D42DE1D5F3}"), 5)       # System.AppUserModel.ID


def _neu():
    comtypes.CoInitialize()
    return comtypes.CoCreateInstance(GUID("{00021401-0000-0000-C000-000000000046}"), interface=_Link)


def lesen(datei: str) -> dict:
    """-> {"ziel", "zusatz", "symbol", "kennung"} oder {} (gibt es nicht)"""
    if not os.path.exists(datei):
        return {}
    l = _neu()
    l.QueryInterface(IPersistFile).Load(datei, 0)

    def text(hole) -> str:
        p = ctypes.create_unicode_buffer(2048)
        hole(p)
        return p.value
    nr, wert = ctypes.c_int(), _PROPVARIANT()
    symbol = text(lambda p: l.GetIconLocation(p, 2048, ctypes.byref(nr)))
    l.QueryInterface(_Eigenschaften).GetValue(ctypes.byref(_SCHLUESSEL), ctypes.byref(wert))
    kennung = wert.pwsz if wert.vt == 31 else ""
    ctypes.windll.ole32.PropVariantClear(ctypes.byref(wert))
    return {"ziel": text(lambda p: l.GetPath(p, 2048, None, 4)), "zusatz": text(lambda p: l.GetArguments(p, 2048)),
            "symbol": symbol, "kennung": kennung or ""}


def schreiben(datei: str, zusatz: str = "") -> bool:
    """Verknüpfung auf diesen Hub anlegen oder ersetzen. zusatz = Startoption, z. B. /hintergrund. -> steht sie richtig da?"""
    exe, args, hier, ico = _soll()
    args = f"{args} {zusatz}".strip()
    l = _neu()
    l.SetPath(exe)
    l.SetArguments(args)
    l.SetWorkingDirectory(hier)
    l.SetIconLocation(ico, 0)
    l.SetDescription("GTA Hub")
    e = l.QueryInterface(_Eigenschaften)
    e.SetValue(ctypes.byref(_SCHLUESSEL), ctypes.byref(_PROPVARIANT(31, 0, 0, 0, KENNUNG, None)))      # VT_LPWSTR
    e.Commit()
    os.makedirs(os.path.dirname(datei), exist_ok=True)
    l.QueryInterface(IPersistFile).Save(datei, True)
    return _stimmt(lesen(datei), args)


def _stimmt(da: dict, args: str) -> bool:
    exe, _args, _hier, ico = _soll()
    n = os.path.normcase
    return bool(da) and n(da["ziel"]) == n(exe) and da["zusatz"] == args and n(da["symbol"]) == n(ico) and da["kennung"] == KENNUNG


def _angeheftet() -> list:
    ordner = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar")
    try:
        return [os.path.join(ordner, x) for x in os.listdir(ordner) if x.lower().endswith(".lnk")]
    except OSError:
        return []


def _schreibtisch() -> str:
    """Der echte Desktop, auch wenn OneDrive ihn verlegt hat."""
    p = ctypes.create_unicode_buffer(300)
    return p.value if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, p) == 0 else os.path.join(os.path.expanduser("~"), "Desktop")


def _melden() -> None:
    ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)       # SHCNE_ASSOCCHANGED: Symbole neu zeichnen


def _im_ordner() -> None:
    """1.7.9 (Wunsch 31.12.: „im Ordner gibt es keine ausführbare Datei“): „GTA Hub“ mit Logo liegt auch im Hub-Ordner."""
    _exe, args, hier, _ico = _soll()
    datei = os.path.join(hier, NAME)
    try:
        if not _stimmt(lesen(datei), args):
            schreiben(datei)
    except (OSError, comtypes.COMError):
        pass                                     # Ordner schreibgeschützt: Startmenü und Desktop gibt es trotzdem


def pflegen() -> str:
    """-> "" (alles in Ordnung) oder kurz, was repariert wurde (fürs Protokoll)."""
    _im_ordner()
    lnk = os.path.normpath(_pfad())
    if not os.path.isdir(os.path.dirname(lnk)):
        return ""
    _exe, args, _hier, ico = _soll()
    # 1.1.8 / 1.1.43: Desktop und Taskleiste bekommen das neue Logo – dort holt Windows das Symbol her
    for pfad in [os.path.join(_schreibtisch(), NAME)] + _angeheftet():
        try:
            d = lesen(pfad)
            if d and "gta-hub.pyw" in d["zusatz"].lower() and os.path.normcase(d["symbol"]) != os.path.normcase(ico):
                schreiben(pfad, "/hintergrund" if "/hintergrund" in d["zusatz"] else "")
                _melden()
        except (OSError, comtypes.COMError):
            pass
    da = lesen(lnk)
    if _stimmt(da, args):
        return ""
    ok = schreiben(lnk)
    _melden()
    return ("repariert" if da else "angelegt") + ("" if ok else " (stimmt danach noch nicht)")


if __name__ == "__main__":
    sys.exit(0 if schreiben(sys.argv[1], *sys.argv[2:3]) else 1)
