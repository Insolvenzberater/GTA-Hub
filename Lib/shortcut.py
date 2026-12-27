"""Startmenü-Verknüpfung „GTA Hub“ mit Logo und Taskleisten-Kennung (Wunsch 15.12.).

Windows nimmt das Taskleisten-Symbol über die Kennung „GTAHub.Hub“ (siehe GTA-Hub.pyw) aus der passenden
Startmenü-Verknüpfung. Zeigt die ins Leere (z. B. ein gelöschter Testordner), kommt ein weißes Blatt.
Darum prüft der Hub bei jedem Start: Verknüpfung da, zeigt auf DIESEN Hub, hat Logo + Kennung – sonst neu schreiben.
"""
import ctypes
import os
import sys
from ctypes import wintypes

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


# --- Kennung (System.AppUserModel.ID) in die Verknüpfung schreiben -------------------------------------------------
class _PROPERTYKEY(ctypes.Structure):
    _fields_ = [("fmtid", ctypes.c_byte * 16), ("pid", wintypes.DWORD)]


class _PROPVARIANT(ctypes.Structure):
    _fields_ = [("vt", ctypes.c_ushort), ("r1", ctypes.c_ushort), ("r2", ctypes.c_ushort), ("r3", ctypes.c_ushort),
                ("pwsz", ctypes.c_wchar_p), ("pad", ctypes.c_void_p)]


def _guid(text: str) -> bytes:
    import uuid
    return uuid.UUID(text).bytes_le


def _kennung_setzen(lnk: str) -> bool:
    ole32, shell32 = ctypes.windll.ole32, ctypes.windll.shell32
    ole32.CoInitialize(None)
    iid = (ctypes.c_byte * 16).from_buffer_copy(_guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"))   # IID_IPropertyStore
    ps = ctypes.c_void_p()
    shell32.SHGetPropertyStoreFromParsingName.argtypes = [ctypes.c_wchar_p, ctypes.c_void_p, ctypes.c_int,
                                                          ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
    lnk = os.path.normpath(lnk)
    if shell32.SHGetPropertyStoreFromParsingName(lnk, None, 2, ctypes.byref(iid), ctypes.byref(ps)) != 0 or not ps:
        return False                                          # GPS_READWRITE
    vtbl = ctypes.cast(ctypes.cast(ps, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    proto = ctypes.WINFUNCTYPE
    release = proto(ctypes.c_ulong, ctypes.c_void_p)(vtbl[2])
    set_value = proto(ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT))(vtbl[6])
    commit = proto(ctypes.c_long, ctypes.c_void_p)(vtbl[7])
    try:
        key = _PROPERTYKEY((ctypes.c_byte * 16).from_buffer_copy(_guid("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3")), 5)
        wert = _PROPVARIANT(31, 0, 0, 0, KENNUNG, None)       # VT_LPWSTR
        return set_value(ps, ctypes.byref(key), ctypes.byref(wert)) == 0 and commit(ps) == 0
    finally:
        release(ps)


def _kennung_lesen(lnk: str) -> str:
    try:
        import comtypes.client
        sh = comtypes.client.CreateObject("Shell.Application", dynamic=True)
        ordner = sh.NameSpace(os.path.dirname(lnk))
        item = ordner.ParseName(os.path.basename(lnk))
        return str(item.ExtendedProperty("System.AppUserModel.ID") or "")
    except Exception:
        return ""


def pflegen() -> str:
    """-> "" (alles in Ordnung) oder kurz, was repariert wurde (fürs Protokoll)."""
    import comtypes.client
    lnk = os.path.normpath(_pfad())
    if not os.path.isdir(os.path.dirname(lnk)):
        return ""
    exe, args, hier, ico = _soll()
    sh = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
    l = sh.CreateShortcut(lnk)
    da = os.path.exists(lnk)
    stimmt = da and os.path.normcase(l.TargetPath) == os.path.normcase(exe) and l.Arguments == args \
        and os.path.normcase(l.IconLocation) == os.path.normcase(ico + ",0")
    # 1.1.8: Desktop-Verknüpfung bekommt das neue Logo. 1.1.43: auch die an die Taskleiste angeheftete – dort holt
    # Windows das Symbol her, solange der Hub angeheftet ist
    angeheftet = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Internet Explorer\Quick Launch\User Pinned\TaskBar")
    andere = [os.path.join(os.path.expanduser("~"), "Desktop", NAME)]
    try:
        andere += [os.path.join(angeheftet, x) for x in os.listdir(angeheftet) if x.lower().endswith(".lnk")]
    except OSError:
        pass
    for pfad in andere:
        if not os.path.exists(pfad):
            continue
        try:
            d = sh.CreateShortcut(pfad)
            if "gta-hub.pyw" not in (d.Arguments or "").lower() and os.path.basename(pfad) != NAME:
                continue                                  # fremdes Programm
            if os.path.normcase(d.IconLocation) != os.path.normcase(ico + ",0"):
                d.IconLocation = ico + ",0"
                d.Save()
                ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
        except Exception:
            pass
    if stimmt and _kennung_lesen(lnk) == KENNUNG:
        return ""
    l.TargetPath, l.Arguments, l.WorkingDirectory = exe, args, hier
    l.IconLocation, l.Description = ico + ",0", "GTA Hub"
    l.Save()
    ok = _kennung_lesen(lnk) == KENNUNG or _kennung_setzen(lnk)
    try:                                          # Taskleiste/Explorer: neues Symbol sofort übernehmen
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)    # SHCNE_ASSOCCHANGED
    except Exception:
        pass
    return ("repariert" if da else "angelegt") + ("" if ok else " (ohne Kennung)")
