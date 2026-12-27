"""Erweiterungen (Wunsch 24.12.): fremde Programme, die der Hub mitbenutzt – freiwillig, jeder richtet sie selbst ein.

  FanControl – leises Lüfterprofil, solange Cashflow oder Arena-Grind läuft
  SignalRGB  – RGB-Licht aus, solange Cashflow oder Arena-Grind läuft

Hier wird nur nachgesehen, was schon eingerichtet ist (Dateien von FanControl, Einstellungen von SignalRGB) – der Hub
ändert in beiden Programmen nichts. Umgestellt wird in Module\\nightmode.py.
"""
import json
import os
import time
import winreg

import psutil

from Lib import ini, paths

FC_DIR = r"C:\Program Files (x86)\FanControl"
FC_EXE = os.path.join(FC_DIR, "FanControl.exe")
FC_PROFILE = os.path.join(FC_DIR, "Configurations")
DOTNET = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "dotnet", "shared",
                      "Microsoft.WindowsDesktop.App")          # FanControl braucht .NET 10
DOTNET_SEITE = "https://dotnet.microsoft.com/download/dotnet/10.0"
INI = paths.daten("hub.ini")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_OK = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"
SR_EXE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "VortxEngine", "SignalRgbLauncher.exe")
SR_KEY = r"Software\WhirlwindFX\SignalRgb"
SR_EFFEKT = "Solid Color"

NAMEN = {"luefter": "FanControl", "licht": "SignalRGB"}
SEITEN = {"luefter": "https://getfancontrol.com", "licht": "https://signalrgb.com"}
EXE = {"luefter": lambda: FC_EXE, "licht": lambda: SR_EXE}

# (Kennung, Überschrift, So geht's) – übersetzt wird beim Anzeigen
SCHRITTE = {
    "luefter": (
        ("da", "FanControl installieren", "Im vorgeschlagenen Ordner lassen."),
        ("dotnet", ".NET 10 installieren", "Die „Desktop Runtime“ von Microsoft. Ohne sie startet FanControl nicht."),
        ("leise", "Lüfter leise einstellen",
         "Grob: Pumpe und Gehäuse 20 %, Radiator 50 %, Grafikkarte nach Gefühl. Schau auf die Temperaturen, "
         "manche Pumpen brauchen mehr."),
        ("profil", "Speichern und hier auswählen", "Zum Beispiel als „Leise“.")),
    "licht": (
        ("da", "SignalRGB installieren", "Bedingungen annehmen und als Gast weiter, ein Konto brauchst du nicht."),
        ("luefter", "Lüfter dort ausgeschaltet lassen", "Einstellungen → Lüfter. Die macht FanControl besser."),
        ("schwarz", "Alles auf Schwarz stellen",
         "In der Bibliothek „Solid Color“ wählen und die Farbe auf #000000 stellen. SignalRGB merkt sich das."),
        ("autostart", "Autostart ausschalten",
         "Einstellungen → Windows. Den Rest macht der Hub: Er startet und schließt SignalRGB.")),
}
WOFUER = {
    "luefter": "Macht deine Lüfter leise, solange Cashflow oder Arena-Grind läuft. Danach schließt der Hub FanControl "
               "und alles ist wie vorher.",
    "licht": "Schaltet dein RGB-Licht aus, solange Cashflow oder Arena-Grind läuft. Danach schließt der Hub SignalRGB "
             "und alles ist wie vorher.",
}
_gemerkt = {}                    # was -> (Zeit, Ergebnis)
FRISCH = 1.5                     # s: so lange gilt ein Blick in Dateien/Einstellungen


def _json(pfad: str) -> dict:
    try:
        with open(pfad, encoding="utf-8-sig") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _regler_an(profil: str) -> bool:
    """Steuert dieses Profil wirklich etwas? (mindestens ein Lüfter an, mit Kurve oder festem Wert)"""
    fc = _json(os.path.join(FC_PROFILE, profil)).get("FanControl")
    regler = fc.get("Controls") if isinstance(fc, dict) else None
    return any(isinstance(r, dict) and r.get("Enable") and (r.get("SelectedFanCurve") or r.get("ManualControl"))
               for r in (regler or []))


def fc_aktuell() -> str:
    """Dateiname des Profils, das FanControl gerade benutzt ("" = unbekannt)."""
    return os.path.basename(str(_json(os.path.join(FC_PROFILE, "CACHE")).get("CurrentConfigFileName") or ""))


def profile() -> list:
    """Alle Profile, die wirklich etwas steuern (Dateinamen)."""
    try:
        namen = [n for n in os.listdir(FC_PROFILE) if n.lower().endswith(".json")]
    except OSError:
        return []
    return sorted((n for n in namen if _regler_an(n)), key=str.lower)


def fc_profil() -> str:
    """Das leise Profil: das gewählte, sonst eins, das so heißt, sonst das einzige ("" = noch nicht klar)."""
    alle = profile()
    wahl = ini.lesen(INI, "Nacht", "FanControlProfil", "")
    if wahl in alle:
        return wahl
    for wort in ("nachtmodus", "leise", "quiet", "silent", "nacht", "night"):
        for n in alle:
            if wort in n.lower():
                return n
    return alle[0] if len(alle) == 1 else ""


def profil_waehlen(name: str) -> None:
    paths.daten_anlegen()
    ini.schreiben(INI, "Nacht", "FanControlProfil", name)
    _gemerkt.pop("luefter", None)


def profil_name(datei: str) -> str:
    return os.path.splitext(datei)[0]


def _dotnet() -> bool:
    try:
        return any(n.startswith("10.") for n in os.listdir(DOTNET))
    except OSError:
        return False


def _reg(unter: str, name: str) -> str:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SR_KEY + ("\\" + unter if unter else "")) as h:
            return str(winreg.QueryValueEx(h, name)[0]).strip().lower()
    except OSError:
        return ""


def _schwarz(wert) -> bool:
    """Ist diese gespeicherte Farbe ganz schwarz? SignalRGB speichert „#000000“ oder – im Farbfeld gewählt – Qts
    QColor als „@Variant(…)“: 4 Byte Typ (67), 1 Byte Farbmodell, dann je 2 Byte Deckkraft und Werte."""
    if isinstance(wert, bytes):
        wert = wert.decode("utf-16-le", "ignore")
    wert = str(wert or "").strip("\0")
    if wert.startswith("#"):
        return len(wert) >= 7 and set(wert[-6:]) == {"0"}
    if not wert.startswith("@Variant("):
        return False
    b = wert[9:].encode("latin-1", "replace")
    if len(b) < 13 or b[:4] != b"\0\0\0\x43":
        return False
    modell, w = b[4], [b[i] << 8 | b[i + 1] for i in range(7, 13, 2)]
    if modell == 1:                                      # RGB
        return not any(w)
    return modell in (2, 4) and w[2] == 0                # HSV: Helligkeit 0, HSL: Helligkeit 0


def _farbe():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SR_KEY + r"\effects\Solid Color.html") as h:
            return winreg.QueryValueEx(h, "color")[0]
    except OSError:
        return ""


def _hat_geraete() -> bool:
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SR_KEY + r"\devices") as h:
            return winreg.QueryInfoKey(h)[0] > 0
    except OSError:
        return False


def _autostart() -> bool:
    """Startet SignalRGB mit Windows? (auch im Task-Manager abgeschaltet zählt als aus)"""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as h:
            winreg.QueryValueEx(h, "SignalRgb")
    except OSError:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_OK) as h:
            wert = winreg.QueryValueEx(h, "SignalRgb")[0]
        return not (wert and wert[0] & 1)                # ungerade = abgeschaltet
    except (OSError, TypeError, IndexError):
        return True


def _sehen(was: str) -> dict:
    if was == "luefter":
        da = os.path.exists(FC_EXE)
        return {"da": da, "dotnet": _dotnet(), "leise": da and bool(profile()), "profil": da and bool(fc_profil())}
    da = os.path.exists(SR_EXE) and _hat_geraete()
    schwarz = _reg(r"effects\selected", "name") == SR_EFFEKT.lower() and _schwarz(_farbe())
    return {"da": da, "luefter": da and _reg(r"Monitoring\Fans", "Disabled") in ("true", "1"),
            "schwarz": da and schwarz, "autostart": da and not _autostart()}


def stand(was: str) -> dict:
    """-> {Kennung des Schritts: erledigt}"""
    alt = _gemerkt.get(was)
    if alt and time.monotonic() - alt[0] < FRISCH:
        return alt[1]
    st = _sehen(was)
    _gemerkt[was] = (time.monotonic(), st)
    return st


def bereit(was: str) -> bool:
    return all(stand(was).values())


def offen(was: str) -> int:
    return sum(not ok for ok in stand(was).values())


def installiert(was: str) -> bool:
    return os.path.exists(EXE[was]())


def laeuft(was: str) -> bool:
    name = "fancontrol.exe" if was == "luefter" else "signalrgb.exe"
    for p in psutil.process_iter(["name"]):
        if (p.info.get("name") or "").lower() == name:
            return True
    return False


def naechster(was: str) -> tuple:
    """-> (Beschriftung, Ziel) für den linken Knopf: herunterladen, was fehlt, sonst das Programm öffnen"""
    if not installiert(was):
        return NAMEN[was] + " herunterladen", SEITEN[was]
    if was == "luefter" and not stand(was)["dotnet"]:
        return ".NET 10 herunterladen", DOTNET_SEITE
    return NAMEN[was] + " öffnen", EXE[was]()
