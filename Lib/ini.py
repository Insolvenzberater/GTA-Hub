"""INI-Dateien über dieselbe Windows-Funktion wie AutoHotkeys IniRead/IniWrite.

So bleiben die Dateien 1:1 kompatibel (ARENA_AFK_<PC>.ini, arena-players.ini, hub.ini).
Neue Dateien werden wie bei AutoHotkey v2 als UTF-16 angelegt, damit auch Namen mit
Sonderzeichen sicher drinstehen.
"""
import ctypes
import os
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.GetPrivateProfileStringW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                          wintypes.LPWSTR, wintypes.DWORD, wintypes.LPCWSTR]
_k32.GetPrivateProfileStringW.restype = wintypes.DWORD
_k32.GetPrivateProfileSectionW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD, wintypes.LPCWSTR]
_k32.GetPrivateProfileSectionW.restype = wintypes.DWORD
_k32.WritePrivateProfileStringW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR]
_k32.WritePrivateProfileStringW.restype = wintypes.BOOL


def lesen(datei: str, abschnitt: str, schluessel: str, standard: str = "") -> str:
    if not os.path.exists(datei):
        return standard
    groesse = 4096
    while True:
        buf = ctypes.create_unicode_buffer(groesse)
        n = _k32.GetPrivateProfileStringW(abschnitt, schluessel, None, buf, groesse, datei)
        if n < groesse - 2:
            break
        groesse *= 4
    # Wie IniRead: fehlt der Schlüssel, kommt der Standardwert
    if n == 0 and not _hat_schluessel(datei, abschnitt, schluessel):
        return standard
    return buf.value


def _hat_schluessel(datei: str, abschnitt: str, schluessel: str) -> bool:
    return schluessel.lower() in (k.lower() for k in abschnitt_lesen(datei, abschnitt))


def abschnitt_lesen(datei: str, abschnitt: str) -> dict:
    """Ganzer Abschnitt als {Schlüssel: Wert} (Reihenfolge wie in der Datei)."""
    if not os.path.exists(datei):
        return {}
    groesse = 32768
    while True:
        buf = ctypes.create_unicode_buffer(groesse)
        n = _k32.GetPrivateProfileSectionW(abschnitt, buf, groesse, datei)
        if n < groesse - 2:
            break
        groesse *= 4
    zeilen = ctypes.wstring_at(ctypes.addressof(buf), n).split("\0")
    erg = {}
    for z in zeilen:
        if "=" in z:
            k, v = z.split("=", 1)
            erg[k] = v
    return erg


def abschnitte(datei: str) -> list:
    """Namen aller Abschnitte."""
    if not os.path.exists(datei):
        return []
    buf = ctypes.create_unicode_buffer(32768)
    n = _k32.GetPrivateProfileStringW(None, None, None, buf, 32768, datei)
    return [a for a in ctypes.wstring_at(ctypes.addressof(buf), n).split("\0") if a]


def schreiben(datei: str, abschnitt: str, schluessel: str, wert) -> None:
    if not os.path.exists(datei):
        os.makedirs(os.path.dirname(datei), exist_ok=True)
        with open(datei, "wb") as f:
            f.write(b"\xff\xfe")          # UTF-16 LE wie AutoHotkey v2
    if not _k32.WritePrivateProfileStringW(abschnitt, schluessel, str(wert), datei):
        raise OSError(ctypes.get_last_error(), f"INI nicht geschrieben: {datei}")


def loeschen(datei: str, abschnitt: str, schluessel: str) -> None:
    if os.path.exists(datei):
        _k32.WritePrivateProfileStringW(abschnitt, schluessel, None, datei)
