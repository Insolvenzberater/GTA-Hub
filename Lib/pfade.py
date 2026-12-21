"""Pfade des Hubs: Programmordner, Daten-Ordner, GTA-Dateien."""
import os
import sys

# Programmordner (neben GTA-Hub.pyw). Als .exe (PyInstaller): Ordner der .exe.
if getattr(sys, "frozen", False):
    HUB = os.path.dirname(sys.executable)
else:
    HUB = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LIB = os.path.join(HUB, "Lib")
DATEN = os.path.join(HUB, "Daten")
# Der alte AutoHotkey-Hub (nur für den einmaligen Import deiner Daten beim ersten Start):
# neben diesem Ordner – oder schon ins Archiv verschoben
ALT_HUB = next((p for p in (os.path.join(os.path.dirname(HUB), "GTA-Hub"),
                            os.path.join(os.path.dirname(HUB), "_Archiv", "GTA", "GTA-Hub-AutoHotkey"))
                if os.path.isdir(p)), os.path.join(os.path.dirname(HUB), "GTA-Hub"))

DLL = os.path.join(LIB, "ViGEmClient.dll")
TREIBER_MSI = os.path.join(LIB, "ViGEmBusSetup_x64.msi")
ICON = os.path.join(LIB, "GTA-Hub-Dreieck.ico")   # neuer Dateiname bei jedem neuen Logo (1.1.8, 1.1.43, 1.1.45, 1.1.46, 1.1.50): Windows
# merkt sich Symbole je Pfad – am alten Pfad zeigen Taskleiste und Verknüpfungen sonst ewig das alte Bild


def dokumente() -> str:
    """Eigener Dokumente-Ordner (wie A_MyDocuments, auch wenn er verschoben wurde)."""
    import ctypes
    from ctypes import wintypes
    buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:   # CSIDL_PERSONAL
        return buf.value
    return os.path.join(os.path.expanduser("~"), "Documents")


GTA_ORDNER = os.path.join(dokumente(), "Rockstar Games", "GTAV Enhanced")
SETTINGS = os.path.join(GTA_ORDNER, "settings.xml")


def daten(name: str) -> str:
    return os.path.join(DATEN, name)


def daten_anlegen() -> None:
    os.makedirs(DATEN, exist_ok=True)
