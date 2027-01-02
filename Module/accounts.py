"""Konten – deine Steam-Konten im Überblick + Wechsel beim nächsten GTA-Start.

Das GTA-Konto (Rockstar) hängt fest am Steam-Konto -> Wechseln heißt: Steam auf ein anderes
Konto umstellen. Wie der TcNo-Kontowechsler: Steam beenden, AutoLoginUser (Registry) und
"AutoLogin" in config\\loginusers.vdf auf das Konto, Steam neu starten. Kein Passwort – geht
nur mit Konten, die Steam mit "Angemeldet bleiben" gespeichert hat.

Gewechselt wird nie beim Anschauen: nur ein vorher bestätigtes Konto, und zwar entweder
"Jetzt neu starten" (GTA zu, Steam umstellen, GTA NUR starten – danach steuerst du selbst) oder
"Später" = beim nächsten GTA-Start über den Hub (GTA starten, GTA + Cashflow, Neustart nach
Absturz, Arena-Grind). Danach ist die Vormerkung weg.

GTA-Einstellungen gelten für alle Profile: was du in irgendeinem Profil im Spiel änderst, übernimmt
der Hub in alle anderen, sobald GTA zu ist (alle 5 s geprüft, egal wie GTA gestartet wurde; und direkt
vor jedem GTA-Start über den Hub). Kein Profil ist "das Original" (Wunsch 11.12.); nur der allererste
Stand kommt vom ★ Hauptkonto. Angefasst werden NUR:
      pc_settings.bin: NUR die Werte der echten Menü-Einstellungen (EINSTELLUNGEN) in die EIGENE
        Datei des Kontos. Die Datei ist eine Liste (Nummer, Wert) und enthält auch Zeitstempel,
        Prüfwerte und Cloud-Stand des Kontos – die ganze Datei zu kopieren führt in GTA zu
        "Dein Spielstand konnte nicht von den Rockstar-Cloud-Servern heruntergeladen werden"
        (11.12. passiert, bekannter Fehler). Fehlt die Datei, legt GTA sie selbst an.
      control\\user.xml (Tastenbelegung, reine Tasten-XML): ganz.
    Das Original wird beim ersten Mal in data\\account-backup gesichert.
    Spielstände, cfg.dat, Caches usw. bleiben unberührt. Die Grafik (settings.xml) gilt eh für alle.
Hauptkonto (★): seine Steam-Einstellungen gelten für alle Konten:
  - Steam Input + Startoptionen für GTA (localconfig.vdf) – nur solange Steam zu ist
    (sonst überschreibt Steam es wieder): beim Wechsel, oder beim GTA-Start, wenn Steam noch zu ist.
Steam-Fenster: was beim Start neu aufgeht (Bibliothek nach der Anmeldung, Steam öffnet sein volles
Fenster, wenn es für den GTA-Start erst hochfährt), geht wieder zu wie mit dem X – Steam läuft im
Tray weiter (so von Valve gewollt). Direkt nach der Anmeldung und sobald das GTA-Fenster da ist; nie
dazwischen (da kann Steam Rückfragen zum Start zeigen). Fenster, die vorher schon offen waren, bleiben.
Profil leeren (nach Anti-Save, F9 aus -> „GTA schließen“): ist GTA ganz zu, wird der Profilordner des
angemeldeten Kontos ganz gelöscht – nie der des ★ Hauptkontos. Hinein kommen nur die Einstellungen des
Hauptkontos: die Menü-Werte als neue, kleine pc_settings.bin (nur Einstellungen, nichts Kontoeigenes) und seine
Tastenbelegung. Das frische Profil ist danach nur Empfänger, bis GTA einmal darin geschrieben hat.
Welcher GTA-Profilordner zu welchem Konto gehört, lernt der Hub, während GTA läuft (alle 5 s) –
nie geraten (Steams "zuletzt gespielt" passt dafür nicht genau genug, 11.12. geprüft).
Namen, Hauptkonto, Vormerkung, Zähler: data\\hub.ini (nie im Repo).
"""
import base64
import json
import os
import re
import shutil
import stat
import struct
import subprocess
import threading
import time
import winreg

import psutil

from Lib import gta, ini, paths, winapi
from Lib.log import protokoll
from Lib.language import ue

REG = r"Software\Valve\Steam"
REG_AKTIV = r"Software\Valve\Steam\ActiveProcess"
STEAM_ID_BASIS = 76561197960265728
GTA_APP = "3240220"
TASTEN_DATEI = os.path.join("control", "user.xml")
STAND_DATEI = "gta-settings.json"    # gemeinsamer Stand aller Profile (data\\)
_abgleich_sperre = threading.Lock()
# Echte Menü-Einstellungen in pc_settings.bin = die benannten Nummern der FiveM-Liste der Profil-
# Einstellungen (docs.fivem.net/docs/game-references/profile-settings, 11.12. gelesen): Steuerung,
# Anzeige, Kamera, Audio, Voice-Chat, Maus. Alles andere gehört dem Konto und wird nie angefasst.
EINSTELLUNGEN = frozenset([0, 1, 2, 12, 13, 14, 15, 17, 19, *range(20, 27),
                           *range(202, 208), 212, 213, *range(220, 224), *range(225, 246),
                           300, 305, 306, 308, 316, 317, 318, 412, 415, 710,
                           *range(720, 730), *range(750, 759), 760, 761, 762])
# Zeiten (neu, nicht aus altem Code):
BEENDEN_MAX = 40          # s – "steam -shutdown" braucht meist 5–15 s; danach erst hart beenden
START_MAX = 15            # s – so lange darf Steam brauchen, bis steam.exe überhaupt läuft
ANMELDEN_MAX = 120        # s – Steam-Start + Anmeldung (lädt beim Start manchmal ein Update)
NACH_ANMELDUNG = 5        # s – Vorsicht: Steam lädt danach noch die Bibliothek, erst dann GTA
GTA_FENSTER_MAX = 180     # s – so lange nach dem Start auf das GTA-Fenster warten (lädt meist < 1 min)
NACH_GTA_FENSTER = 30     # s – danach noch aufpassen: Steam öffnet manchmal erst spät sein Fenster
STEAM_WEG_TAKT = 0.25     # s – so oft nach Steam-Fenstern sehen (Fenster aufzählen kostet < 1 ms): sichtbar höchstens ¼ s
SPIEL_GESTARTET = ("playgtav.exe", "launcher.exe")   # neu da = Steam hat GTA gestartet, seine Rückfragen sind vorbei
# Wunsch 20.12.: der Rockstar-Name (nicht der Steam-Name) ist dein Name in GTA. Der Rockstar Launcher schreibt bei
# jeder Anmeldung eine Zeile wie  Gamer:"Name"[handle=SC 123] SIGNED IN  in sein Log – daraus lernt der Hub ihn,
# solange GTA läuft, und merkt ihn sich beim angemeldeten Steam-Konto (das Rockstar-Konto hängt fest daran).
LAUNCHER_LOG = os.path.join(paths.dokumente(), "Rockstar Games", "Launcher", "launcher.log")
LOG_ENDE = 512 * 1024     # Bytes – nur das Ende des Logs lesen
_ANMELDUNG = re.compile(r'^\[(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)[^\]]*\].*?Gamer:"([^"]+)"\[handle=SC \d+\] SIGNED (IN|OUT)',
                        re.M)
STEAM_FENSTER_EXE = ("steamwebhelper.exe", "steam.exe")    # Steam-Fenster: Klasse SDL_app (11.12. geprüft)

fehler = ""
status = ""                       # "Jetzt neu starten" läuft: was gerade passiert (Anzeige), sonst ""
_lock = threading.Lock()
_popen = subprocess.Popen         # Tests ersetzen diese vier
_schlafen = time.sleep
_startfile = os.startfile
_thread = lambda ziel, *args: threading.Thread(target=ziel, args=args, name="Steam aufräumen",  # noqa: E731
                                               daemon=True).start()
_aufraeumer = threading.Lock()   # nur ein Aufräum-Thread gleichzeitig
_cache = {}


def _ini() -> str:
    return paths.daten("hub.ini")


def _abschnitt(login: str) -> str:
    return "Konto " + login


# ==============================================================================
# VDF (Valves Textformat) – lesen/schreiben ohne etwas zu verändern, was wir nicht anfassen
# ==============================================================================

_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}])')


def vdf_lesen(text: str) -> list:
    """-> [[schluessel, wert], …], wert = str oder wieder so eine Liste (Reihenfolge bleibt)."""
    stapel = [[]]
    schluessel = None
    for m in _TOKEN.finditer(text):
        wort, klammer = m.group(1), m.group(2)
        if klammer == "{":
            neu = []
            stapel[-1].append([schluessel, neu])
            stapel.append(neu)
            schluessel = None
        elif klammer == "}":
            stapel.pop()
        elif schluessel is None:
            schluessel = wort
        else:
            stapel[-1].append([schluessel, wort])
            schluessel = None
    return stapel[0]


def vdf_schreiben(knoten: list, tiefe: int = 0) -> str:
    """Wie Steam selbst: Tabs, Schlüssel und Wert durch zwei Tabs getrennt."""
    tab = "\t" * tiefe
    teile = []
    for k, w in knoten:
        if isinstance(w, list):
            teile.append(f'{tab}"{k}"\n{tab}{{\n{vdf_schreiben(w, tiefe + 1)}{tab}}}\n')
        else:
            teile.append(f'{tab}"{k}"\t\t"{w}"\n')
    return "".join(teile)


def vdf_holen(knoten, *pfad):
    for teil in pfad:
        if not isinstance(knoten, list):
            return None
        knoten = next((w for k, w in knoten if k.lower() == teil.lower()), None)
    return knoten


def vdf_setzen(knoten: list, pfad: tuple, wert) -> None:
    """Setzt knoten[pfad] = wert und legt fehlende Zwischenknoten an."""
    for teil in pfad[:-1]:
        unter = next((w for k, w in knoten if k.lower() == teil.lower() and isinstance(w, list)), None)
        if unter is None:
            unter = []
            knoten.append([teil, unter])
        knoten = unter
    for paar in knoten:
        if paar[0].lower() == pfad[-1].lower():
            paar[1] = wert
            return
    knoten.append([pfad[-1], wert])


def _datei_lesen(pfad: str) -> str:
    with open(pfad, encoding="utf-8", errors="surrogateescape") as f:
        return f.read()


def _datei_schreiben(pfad: str, text: str) -> None:
    """Erst neben die Datei schreiben, prüfen, dann tauschen – nie eine halbe Steam-Datei."""
    tmp = pfad + ".hub-neu"
    with open(tmp, "w", encoding="utf-8", errors="surrogateescape", newline="\n") as f:
        f.write(text)
    vdf_lesen(_datei_lesen(tmp))
    os.replace(tmp, pfad)


def _sichern(quelle: str, name: str) -> None:
    """Einmalige Sicherung einer Datei vor dem ersten Überschreiben (data\\account-backup)."""
    ziel = os.path.join(paths.daten("account-backup"), name)
    if os.path.exists(quelle) and not os.path.exists(ziel):
        os.makedirs(os.path.dirname(ziel), exist_ok=True)
        shutil.copy2(quelle, ziel)


# ==============================================================================
# STEAM LESEN
# ==============================================================================

def _reg_lesen(pfad: str, name: str, standard=None):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, pfad) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return standard


def _reg_schreiben(name: str, wert) -> None:
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG) as k:
        if isinstance(wert, int):
            winreg.SetValueEx(k, name, 0, winreg.REG_DWORD, wert)
        else:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, wert)


def steam_ordner() -> str:
    return os.path.normpath(_reg_lesen(REG, "SteamPath") or r"C:\Program Files (x86)\Steam")


def steam_exe() -> str:
    return os.path.normpath(_reg_lesen(REG, "SteamExe") or os.path.join(steam_ordner(), "steam.exe"))


def _loginusers() -> str:
    return os.path.join(steam_ordner(), "config", "loginusers.vdf")


def _localconfig(id32: int) -> str:
    return os.path.join(steam_ordner(), "userdata", str(id32), "config", "localconfig.vdf")


def _gelesen(pfad: str):
    """VDF-Datei lesen, solange sie sich nicht ändert aus dem Zwischenspeicher."""
    try:
        mt = os.path.getmtime(pfad)
    except OSError:
        return None
    alt = _cache.get(pfad)
    if alt and alt[0] == mt:
        return alt[1]
    baum = vdf_lesen(_datei_lesen(pfad))
    _cache[pfad] = (mt, baum)
    return baum


def _profile_ordner() -> str:
    return os.path.join(paths.GTA_ORDNER, "Profiles")


def konten() -> list:
    """Alle in Steam gespeicherten Konten (Reihenfolge wie bei Steam)."""
    baum = _gelesen(_loginusers()) or []
    users = vdf_holen(baum, "users") or []
    spieler = {}
    try:
        from Module import arenagrind
        spieler = {n.lower() for n in arenagrind.spieler_liste()}
    except Exception:
        pass
    erg = []
    for sid, f in users:
        if not isinstance(f, list) or not sid.isdigit():
            continue
        login = vdf_holen(f, "AccountName") or ""
        if not login:
            continue
        id32 = int(sid) - STEAM_ID_BASIS
        a = _abschnitt(login)
        k = {"login": login, "sid": sid, "id32": id32,
             "persona": vdf_holen(f, "PersonaName") or "",
             "gemerkt": vdf_holen(f, "RememberPassword") == "1",
             "gta_zuletzt": 0, "gta_minuten": 0,
             "haupt": False,
             "gestartet": int(ini.lesen(_ini(), a, "Gestartet", "0") or 0),
             "runs": int(ini.lesen(_ini(), a, "Runs", "0") or 0),
             "profil": ini.lesen(_ini(), a, "Profilordner", ""),
             "rockstar": ini.lesen(_ini(), a, "Rockstar", "")}
        k["name"] = ini.lesen(_ini(), a, "Name", "") or k["rockstar"] or k["persona"] or login
        k["anzeige"] = k["rockstar"] or k["name"]          # oben links + Kartentitel: der Rockstar-Name zuerst
        k["arena"] = k["name"].lower() in spieler or k["rockstar"].lower() in spieler
        lc = _gelesen(_localconfig(id32))
        app = vdf_holen(lc, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps", GTA_APP) if lc else None
        if app:
            k["gta_zuletzt"] = int(vdf_holen(app, "LastPlayed") or 0)
            k["gta_minuten"] = int(vdf_holen(app, "Playtime") or 0)
        erg.append(k)
    if erg:
        h = ini.lesen(_ini(), "Konten", "Haupt", "")       # bis 1.9.9 von Hand gewählt: das gilt weiter
        (_finden(erg, h) or max(erg, key=lambda k: k["gta_minuten"]))["haupt"] = True
    return erg


def _finden(alle: list, login: str):
    return next((k for k in alle if k["login"] == login), None)


def steam_laeuft() -> bool:
    """Schnell über die PID, die Steam selbst in die Registry schreibt (die Anzeige fragt oft)."""
    pid = int(_reg_lesen(REG_AKTIV, "pid", 0) or 0)
    if pid:
        try:
            return psutil.Process(pid).name().lower() == "steam.exe"
        except psutil.Error:
            return False
    return bool(_steam_prozesse())


def _steam_prozesse() -> list:
    erg = []
    for p in psutil.process_iter(["name"]):
        if (p.info.get("name") or "").lower() == "steam.exe":
            erg.append(p)
    return erg


def aktiv_id32() -> int:
    """Angemeldetes Steam-Konto (0 = Steam zu oder niemand angemeldet)."""
    return int(_reg_lesen(REG_AKTIV, "ActiveUser", 0) or 0)


def aktiv(alle: list = None):
    i = aktiv_id32()
    if not i:
        return None
    return next((k for k in (alle if alle is not None else konten()) if k["id32"] == i), None)


def auto_login() -> str:
    """Konto, mit dem Steam beim nächsten Start anmeldet."""
    return _reg_lesen(REG, "AutoLoginUser", "") or ""


# ==============================================================================
# EINSTELLUNGEN (Hub)
# ==============================================================================

def haupt() -> str:
    """Dein Hauptkonto: das mit den meisten Spielstunden. Seine Steam-Input-Einstellungen gelten für alle, sein GTA-Profil wird nie geleert."""
    return next((k["login"] for k in konten() if k["haupt"]), "")


def naechstes() -> str:
    return ini.lesen(_ini(), "Konten", "Naechstes", "")


def vormerken(login: str) -> None:
    paths.daten_anlegen()
    ini.schreiben(_ini(), "Konten", "Naechstes", login)
    protokoll(f"Konten: nächster GTA-Start mit {login} (bestätigt)")


def zuruecknehmen() -> None:
    if naechstes():
        ini.schreiben(_ini(), "Konten", "Naechstes", "")


def name_setzen(login: str, name: str) -> None:
    paths.daten_anlegen()
    ini.schreiben(_ini(), _abschnitt(login), "Name", name.strip())


def _merken(login: str, schluessel: str, wert) -> None:
    paths.daten_anlegen()
    ini.schreiben(_ini(), _abschnitt(login), schluessel, wert)


def wechsel_offen(alle: list = None) -> bool:
    """Ist ein Konto vorgemerkt, das gerade NICHT in Steam angemeldet ist?"""
    n = naechstes()
    if not n:
        return False
    k = _finden(alle if alle is not None else konten(), n)
    return bool(k) and not (steam_laeuft() and aktiv_id32() == k["id32"])


def run_gezaehlt(utc: str = "") -> bool:
    """Cashflow: ein Run fertig -> beim angemeldeten Konto mitzählen und merken, wann (UTC) zuletzt
    eingesammelt wurde (Cooldown je Charakter). False = kein Konto erkannt."""
    try:
        k = aktiv()
        if k:
            _merken(k["login"], "Runs", k["runs"] + 1)
            if utc:
                _merken(k["login"], "LetzterRunUTC", utc)
            return True
    except Exception as e:
        protokoll(f"Konten: Run nicht gezählt ({e!r})")
    return False


def letzter_run_utc():
    """UTC-Zeit des letzten Cashflow-Runs beim angemeldeten Konto. "" = keiner gemerkt,
    None = kein Konto erkannt (dann nimmt Cashflow den Wert ohne Konto)."""
    try:
        k = aktiv()
        if k:
            return ini.lesen(_ini(), _abschnitt(k["login"]), "LetzterRunUTC", "") or ""
    except Exception as e:
        protokoll(f"Konten: letzter Run nicht lesbar ({e!r})")
    return None


def profil_lernen() -> None:
    """Alle 5 s, solange GTA läuft: in welchen Profilordner schreibt GTA gerade? Der gehört zum
    angemeldeten Steam-Konto."""
    try:
        gp = [p for p in psutil.process_iter(["name", "create_time"])
              if (p.info.get("name") or "").lower() in winapi.GTA_EXE]
        if not gp:
            return
        seit = min(p.info["create_time"] for p in gp)
        alle = konten()
        k = aktiv(alle)
        if not k:
            return
        neu, neu_mt = "", 0.0
        for name in os.listdir(_profile_ordner()):
            for datei in ("cfg.dat", "pc_settings.bin"):
                p = os.path.join(_profile_ordner(), name, datei)
                if os.path.exists(p) and os.path.getmtime(p) > neu_mt:
                    neu, neu_mt = name, os.path.getmtime(p)
        if neu and neu_mt >= seit and ini.lesen(_ini(), _abschnitt(k["login"]), "Profilordner", "") != neu:
            for andere in alle:                        # ein Ordner gehört nur einem Konto
                if andere["login"] != k["login"] and ini.lesen(_ini(), _abschnitt(andere["login"]), "Profilordner", "") == neu:
                    _merken(andere["login"], "Profilordner", "")
            _merken(k["login"], "Profilordner", neu)
            protokoll(f"Konten: GTA-Profil {neu} gehört zu {k['name']}")
        rockstar_lernen(alle, k)
    except Exception as e:
        protokoll(f"Konten: Profil lernen ging nicht ({e!r})")


_log_stand = (None, None)     # ((mtime, Größe), Ergebnis) – das Log nur neu lesen, wenn es sich geändert hat


def rockstar_angemeldet():
    """Wer ist im Rockstar Launcher angemeldet? -> (Name, Zeitpunkt der Anmeldung) oder None (abgemeldet/unbekannt)."""
    global _log_stand
    try:
        st = os.stat(LAUNCHER_LOG)
        sig = (st.st_mtime, st.st_size)
        if _log_stand[0] == sig:
            return _log_stand[1]
        with open(LAUNCHER_LOG, "rb") as f:
            f.seek(max(0, st.st_size - LOG_ENDE))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return None
    letzte = None
    for letzte in _ANMELDUNG.finditer(text):
        pass
    erg = None
    if letzte and letzte.group(3) == "IN":
        try:
            erg = (letzte.group(2).strip(), time.mktime(time.strptime(letzte.group(1), "%Y-%m-%d %H:%M:%S")))
        except ValueError:
            erg = None
    _log_stand = (sig, erg)
    return erg


def _launcher_seit() -> float:
    """Startzeit des laufenden Rockstar Launchers (0 = läuft nicht)."""
    for p in psutil.process_iter(["name", "create_time"]):
        if (p.info.get("name") or "").lower() != "launcher.exe":
            continue
        try:
            if "\\rockstar games\\" in (p.exe() or "").lower():
                return p.info.get("create_time") or 0.0
        except (psutil.Error, OSError):
            continue
    return 0.0


def rockstar_lernen(alle: list, k: dict) -> None:
    """GTA läuft mit Steam-Konto k: die Anmeldung im Launcher (seit er läuft) gehört zu k."""
    r = rockstar_angemeldet()
    if not r:
        return
    name, um = r
    seit = _launcher_seit()
    if not seit or um < seit - 5:                      # Anmeldung von einem früheren Launcher – zählt nicht
        return
    if ini.lesen(_ini(), _abschnitt(k["login"]), "Rockstar", "") == name:
        return
    for andere in alle:                                # ein Rockstar-Konto gehört nur zu einem Steam-Konto
        if andere["login"] != k["login"] and ini.lesen(_ini(), _abschnitt(andere["login"]), "Rockstar", "") == name:
            _merken(andere["login"], "Rockstar", "")
    _merken(k["login"], "Rockstar", name)
    protokoll(f"Konten: Rockstar-Name {name} gehört zu Steam-Konto {k['login']}")


# ==============================================================================
# GTA-EINSTELLUNGEN FÜR ALLE PROFILE – was du irgendwo änderst, gilt überall
# ==============================================================================

# ==============================================================================
# PROFIL LEEREN (nach Anti-Save) – nie das Hauptkonto
# ==============================================================================

_PROFIL_NAME = re.compile(r"^[0-9A-Fa-f]{8}$")      # GTA-Profilordner heißen wie die Rockstar-ID (8 Hex-Zeichen)


def leeren_moeglich(k) -> str:
    """'' = Profil von k darf geleert werden, sonst der Grund (für die Rückfrage)."""
    if not k:
        return ue("kein Steam-Konto angemeldet")
    if k["haupt"]:
        return ue("{1} ist dein meistgespieltes Konto, sein Profil bleibt", k["name"])
    if not _PROFIL_NAME.match(k.get("profil") or ""):
        return ue("GTA-Profilordner von {1} noch unbekannt", k["name"])
    return ""


def _haupt_einstellungen():
    """Einstellungen des ★ Hauptkontos aus seinem Profil -> (Menü-Werte, Tasten); fehlt etwas: gemeinsamer Stand."""
    h = next((k for k in konten() if k["haupt"]), None)
    werte = tasten = None
    if h and _PROFIL_NAME.match(h["profil"] or ""):
        ordner = os.path.join(_profile_ordner(), h["profil"])
        werte = _werte(os.path.join(ordner, "pc_settings.bin"))
        tasten = _tasten(os.path.join(ordner, TASTEN_DATEI))
        if werte is not None:
            return werte, tasten
    s = _stand_lesen()
    if s:
        return ({int(n): int(v) for n, v in s["werte"].items()},
                base64.b64decode(s["tasten"]) if s.get("tasten") else None)
    return {}, None


def _schreibbar(pfad: str) -> None:
    """Schreibschutz-Attribut weg (Windows setzt es gern auf Ordner unter Dokumente)."""
    try:
        os.chmod(pfad, stat.S_IWRITE | stat.S_IREAD | (stat.S_IEXEC if os.path.isdir(pfad) else 0))
    except OSError:
        pass


def _weg(pfad: str) -> None:
    """Datei bzw. Ordner samt Inhalt löschen, auch schreibgeschützte."""
    if os.path.isdir(pfad) and not os.path.islink(pfad):
        for e in os.listdir(pfad):
            _weg(os.path.join(pfad, e))
        _schreibbar(pfad)
        os.rmdir(pfad)
    else:
        _schreibbar(pfad)
        os.remove(pfad)


def profil_leeren(k: dict) -> str:
    """GTA ganz zu: im Profilordner von k bleiben nur die Einstellungen des Hauptkontos (pc_settings.bin nur mit
    Menü-Werten + control\\user.xml), alles andere wird gelöscht. Reihenfolge, damit nie etwas halb ist: erst die
    beiden Dateien ersetzen (je daneben schreiben, dann tauschen), das Profil als „frisch“ merken (gibt nichts
    weiter), dann der Rest. Der Ordner selbst und control\\ bleiben (oft schreibgeschützt).
    -> '' = erledigt, sonst der Grund."""
    grund = leeren_moeglich(k)
    if grund:
        return grund
    if gta.gta_da():
        return ue("GTA läuft noch")
    name = k["profil"]
    ordner = os.path.join(_profile_ordner(), name)
    neu, rest = [], []
    try:
        werte, tasten = _haupt_einstellungen()
        werte = {n: w for n, w in werte.items() if n in EINSTELLUNGEN}
        os.makedirs(ordner, exist_ok=True)
        behalten = set()
        if werte:
            z = os.path.join(ordner, "pc_settings.bin")
            if os.path.exists(z):
                _schreibbar(z)
            with open(z + ".hub-neu", "wb") as f:      # nur Menü-Werte – nichts Kontoeigenes, kein Cloud-Stand
                f.write(b"".join(struct.pack("<II", n, werte[n]) for n in sorted(werte)))
            os.replace(z + ".hub-neu", z)
            neu.append("pc_settings.bin")
            behalten.add(os.path.normcase(z))
        if tasten is not None:
            z = os.path.join(ordner, TASTEN_DATEI)
            os.makedirs(os.path.dirname(z), exist_ok=True)
            if os.path.exists(z):
                _schreibbar(z)
            with open(z + ".hub-neu", "wb") as f:
                f.write(tasten)
            os.replace(z + ".hub-neu", z)
            neu.append(TASTEN_DATEI)
            behalten.add(os.path.normcase(z))
        stand = _stand_lesen()
        if stand:                                      # bis GTA einmal darin schreibt: nur Empfänger
            pc = os.path.join(ordner, "pc_settings.bin")
            stand.setdefault("frisch", {})[name] = os.path.getmtime(pc) if os.path.exists(pc) else 0
            for schl in ("bekannt_werte", "bekannt_tasten"):
                stand[schl] = [n for n in stand.get(schl, []) if n != name]
            _stand_schreiben(stand)
        steuerung = os.path.normcase(os.path.join(ordner, os.path.dirname(TASTEN_DATEI)))
        for wurzel, dirs, dateien in os.walk(ordner, topdown=True):
            for d in list(dirs):
                p = os.path.join(wurzel, d)
                if os.path.normcase(p) != steuerung:   # control\ bleibt, nur sein Inhalt wird geprüft
                    dirs.remove(d)
                    try:
                        _weg(p)
                    except OSError as e:
                        rest.append(f"{os.path.relpath(p, ordner)} ({e.strerror or e})")
            for d in dateien:
                p = os.path.join(wurzel, d)
                if os.path.normcase(p) not in behalten:
                    try:
                        _weg(p)
                    except OSError as e:
                        rest.append(f"{os.path.relpath(p, ordner)} ({e.strerror or e})")
    except OSError as e:
        protokoll(f"Konten: GTA-Profil von {k['name']} nicht geleert ({e!r})")
        return ue("Profil ließ sich nicht leeren: {1}", str(e))
    if rest:
        protokoll(f"Konten: GTA-Profil von {k['name']} nur teilweise geleert – blieb: {', '.join(rest)}")
        return ue("Profil nur teilweise geleert: {1}", ", ".join(rest))
    protokoll(f"Konten: GTA-Profil von {k['name']} geleert – neu nur mit den Einstellungen des Hauptkontos"
              f" ({', '.join(neu) or 'GTA legt alles neu an'})")
    return ""


def _paare(pfad: str):
    """pc_settings.bin -> [[nummer, wert], …] (je 8 Byte: uint32, uint32), None = kein gültiges Format."""
    with open(pfad, "rb") as f:
        d = f.read()
    if not d or len(d) % 8:
        return None
    return [list(struct.unpack_from("<II", d, i)) for i in range(0, len(d), 8)]


def _werte(pfad: str):
    """Nur die Menü-Einstellungen aus pc_settings.bin -> {nummer: wert}; None = fehlt/unbekanntes Format."""
    if not os.path.isfile(pfad):
        return None
    p = _paare(pfad)
    return None if p is None else {n: w for n, w in p if n in EINSTELLUNGEN}


def _tasten(pfad: str):
    """control\\user.xml als Bytes; None = keine (= GTA-Standardbelegung)."""
    if not os.path.isfile(pfad):
        return None
    with open(pfad, "rb") as f:
        return f.read()


def einstellungen_schreiben(ziel: str, soll: dict) -> bool:
    """pc_settings.bin: nur die Werte aus 'soll' (Menü-Einstellungen) in die eigene Datei des Profils
    (fehlt dort eine, kommt sie hinten dran). Alles andere bleibt Byte für Byte, die Änderungszeit auch
    (Profil lernen hält es sonst für "GTA hat hier geschrieben"). -> True = geändert."""
    z = _paare(ziel)
    if z is None:
        return False
    da = {n for n, _ in z}
    neu = False
    for paar in z:
        if paar[0] in soll and paar[1] != soll[paar[0]]:
            paar[1] = soll[paar[0]]
            neu = True
    for n, w in soll.items():
        if n not in da:
            z.append([n, w])
            neu = True
    if not neu:
        return False
    zeit = os.stat(ziel)
    with open(ziel + ".hub-neu", "wb") as f:                 # erst daneben, dann tauschen: nie halb
        f.write(b"".join(struct.pack("<II", n, w) for n, w in z))
    os.replace(ziel + ".hub-neu", ziel)
    os.utime(ziel, ns=(zeit.st_atime_ns, zeit.st_mtime_ns))
    return True


def _stand_lesen() -> dict:
    try:
        with open(paths.daten(STAND_DATEI), encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) and "werte" in s else {}
    except (OSError, ValueError):
        return {}


def _stand_schreiben(s: dict) -> None:
    paths.daten_anlegen()
    p = paths.daten(STAND_DATEI)
    with open(p + ".hub-neu", "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    os.replace(p + ".hub-neu", p)


def _neueste(datei: str) -> str:
    """Die Datei des zuletzt benutzten GTA-Profils ("" = keine)."""
    try:
        w = _profile_ordner()
        da = [p for p in (os.path.join(w, n, datei) for n in os.listdir(w)) if os.path.isfile(p)]
        return max(da, key=os.path.getmtime) if da else ""
    except OSError:
        return ""


def tasten_jetzt():
    """Aktuelle Tastenbelegung (user.xml als Bytes) für die Seite „GTA-Hotkeys“; None = GTA-Standard."""
    p = _neueste(TASTEN_DATEI)
    return _tasten(p) if p else None


def werte_jetzt() -> dict:
    p = _neueste("pc_settings.bin")
    return (_werte(p) if p else None) or {}


def gta_einstellungen_abgleichen() -> list:
    with _abgleich_sperre:                             # Takt und Seite „GTA-Hotkeys“ nie gleichzeitig
        return _abgleichen()


def _aenderungen_sammeln(zeit, ordner, werte_jetzt, tasten_jetzt, werte, tasten, bek_w, bek_t, frisch):
    """1) Änderungen des Spielers: abgeglichene Profile, die vom ALTEN Stand abweichen (älteste zuerst -> neueste gewinnt je Wert)"""
    # 1) Änderungen des Spielers: abgeglichene Profile, die vom ALTEN Stand abweichen (älteste zuerst ->
    #    neueste gewinnt je Wert; verglichen wird immer mit dem alten Stand, nicht mit dem schon geänderten)
    alt_werte, alt_tasten = dict(werte), tasten
    quellen = []
    for n in sorted(ordner, key=lambda n: zeit(n, "pc_settings.bin")):
        w = werte_jetzt[n]
        if w is None:
            bek_w.discard(n)                           # weg/kaputt: wird von GTA neu angelegt -> nur Empfänger
        elif n in bek_w and n not in frisch:
            anders = {k: v for k, v in w.items() if k in alt_werte and alt_werte[k] != v}
            if anders:
                werte.update(anders)
                quellen.append(n)
    for n in sorted(ordner, key=lambda n: zeit(n, TASTEN_DATEI)):
        # fehlt die Datei, hat sie etwas anderes gelöscht (nie „Belegung geändert“) -> bekommt den Stand
        if n in bek_t and n not in frisch and tasten_jetzt[n] is not None and tasten_jetzt[n] != alt_tasten:
            tasten = tasten_jetzt[n]
            quellen.append(n)
    # 1b) Wünsche von der Seite „GTA-Hotkeys“ (25.12.) kommen obendrauf
    from Module import gtakeys
    wunsch = gtakeys.wuensche()
    werte.update({n: w for n, w in wunsch["werte"].items() if n in EINSTELLUNGEN})
    if wunsch["tasten"]:
        neu = gtakeys.aendern(tasten, wunsch["tasten"])
        if neu is None:
            protokoll("GTA-Hotkeys: Format von user.xml unbekannt – Tasten nicht geändert")
        else:
            tasten = neu
    if tasten != alt_tasten and alt_tasten is not None:    # vorige Belegung aufheben, falls die neue ein Versehen war
        paths.daten_anlegen()
        os.makedirs(paths.daten("account-backup"), exist_ok=True)
        with open(os.path.join(paths.daten("account-backup"), "keys-before.xml"), "wb") as f:
            f.write(alt_tasten)
    if quellen:
        protokoll(f"Konten: GTA-Einstellungen in Profil {', '.join(dict.fromkeys(quellen))} geändert -> gelten jetzt für alle")
    return tasten, gtakeys, wunsch


def _verteilen(pfad, zeit, ordner, werte_jetzt, tasten_jetzt, werte, tasten, bek_w, bek_t, frisch):
    """2) Stand in alle Profile"""
    # 2) Stand in alle Profile
    geaendert = []
    for n in ordner:
        neu = False
        z = pfad(n, "pc_settings.bin")
        if werte_jetzt[n] is not None:
            _sichern(z, os.path.join("gta-" + n, "pc_settings.bin"))
            neu = einstellungen_schreiben(z, werte)
            bek_w.add(n)
        z = pfad(n, TASTEN_DATEI)
        if tasten_jetzt[n] != tasten:
            _sichern(z, os.path.join("gta-" + n, TASTEN_DATEI))
            if tasten is not None:
                os.makedirs(os.path.dirname(z), exist_ok=True)
                with open(z + ".hub-neu", "wb") as f:  # erst daneben, dann tauschen: nie halb
                    f.write(tasten)
                os.replace(z + ".hub-neu", z)
            else:                                      # Standardbelegung
                os.remove(z)
            neu = True
        bek_t.add(n)
        if n in frisch and zeit(n, "pc_settings.bin") != frisch[n]:
            del frisch[n]                              # GTA hat darin geschrieben -> ab jetzt normal
        if neu:
            geaendert.append(n)
    return geaendert


def _abgleichen() -> list:
    """GTA zu: was du in irgendeinem GTA-Profil an Menü-Einstellungen oder Tasten geändert hast, gilt
    danach für alle Profile. Der Hub merkt sich den gemeinsamen Stand (data\\gta-settings.json);
    ein Profil, das schon abgeglichen war und jetzt anders ist, hat der Spieler geändert -> neuer Stand.
    Neue Profile und frisch von GTA angelegte Dateien (Standardwerte) bekommen nur den Stand, ändern ihn
    nie. Haben mehrere Profile geändert (Hub war aus), gewinnt je Wert die neueste Datei.
    -> Liste der Profile, in die geschrieben wurde."""
    if gta.gta_da():                                   # nie unter laufendem GTA
        return []
    wurzel = _profile_ordner()
    pfad = lambda n, d: os.path.join(wurzel, n, d)     # noqa: E731
    zeit = lambda n, d: os.path.getmtime(pfad(n, d)) if os.path.exists(pfad(n, d)) else 0.0   # noqa: E731
    ordner = [n for n in sorted(os.listdir(wurzel))
              if any(os.path.isfile(pfad(n, d)) for d in ("cfg.dat", "pc_settings.bin"))]
    werte_jetzt = {n: _werte(pfad(n, "pc_settings.bin")) for n in ordner}
    tasten_jetzt = {n: _tasten(pfad(n, TASTEN_DATEI)) for n in ordner}
    alt = _stand_lesen()
    if alt:
        werte = {int(k): v for k, v in alt["werte"].items()}
        tasten = base64.b64decode(alt["tasten"]) if alt.get("tasten") else None
        bek_w, bek_t = set(alt.get("bekannt_werte", [])), set(alt.get("bekannt_tasten", []))
        frisch = dict(alt.get("frisch") or {})
    else:                                              # erstes Mal: Stand vom ★ Hauptkonto, sonst zuletzt gespielt
        h = haupt()
        start = ini.lesen(_ini(), _abschnitt(h), "Profilordner", "") if h else ""
        if werte_jetzt.get(start) is None:
            mit = [n for n in ordner if werte_jetzt[n] is not None]
            if not mit:
                return []
            start = max(mit, key=lambda n: zeit(n, "pc_settings.bin"))
        werte, tasten, bek_w, bek_t = dict(werte_jetzt[start]), tasten_jetzt[start], {start}, {start}
        frisch = {}
        protokoll(f"Konten: GTA-Einstellungen – Ausgangsstand aus Profil {start}")
    tasten, gtakeys, wunsch = _aenderungen_sammeln(zeit, ordner, werte_jetzt, tasten_jetzt, werte, tasten, bek_w, bek_t, frisch)
    geaendert = _verteilen(pfad, zeit, ordner, werte_jetzt, tasten_jetzt, werte, tasten, bek_w, bek_t, frisch)
    if geaendert:
        protokoll(f"Konten: GTA-Einstellungen -> {', '.join(geaendert)}")
    stand = {"werte": {str(k): v for k, v in werte.items()},
             "tasten": base64.b64encode(tasten).decode() if tasten is not None else None,
             "bekannt_werte": sorted(bek_w & set(ordner)), "bekannt_tasten": sorted(bek_t & set(ordner))}
    frisch = {n: z for n, z in frisch.items() if n in ordner}
    if frisch:
        stand["frisch"] = frisch
    if stand != alt:
        _stand_schreiben(stand)
    if wunsch["tasten"] or wunsch["werte"]:
        gtakeys.erledigt(wunsch)
    return geaendert


def pruefen() -> None:
    """Alle 5 s: GTA läuft -> Profilordner lernen, GTA zu -> GTA-Einstellungen für alle abgleichen."""
    try:
        if gta.gta_da():
            profil_lernen()
        else:
            gta_einstellungen_abgleichen()
    except Exception as e:
        protokoll(f"Konten: Prüfen ging nicht ({e!r})")


def steam_einstellungen_angleichen(k: dict, alle: list) -> str:
    """Steam ist zu. Steam Input + Startoptionen für GTA vom Hauptkonto in localconfig.vdf von k."""
    h = next((x for x in alle if x["haupt"]), None)
    if not h or h["login"] == k["login"]:
        return ""
    quelle, ziel = _gelesen(_localconfig(h["id32"])), _localconfig(k["id32"])
    if not quelle or not os.path.exists(ziel):
        return ""
    baum = vdf_lesen(_datei_lesen(ziel))
    geaendert = False
    steuerung = vdf_holen(quelle, "UserLocalConfigStore", "apps", GTA_APP)          # Steam Input
    if isinstance(steuerung, list):
        vdf_setzen(baum, ("UserLocalConfigStore", "apps", GTA_APP), [list(p) for p in steuerung])
        geaendert = True
    start = vdf_holen(quelle, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps", GTA_APP, "LaunchOptions")
    alt = vdf_holen(baum, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps", GTA_APP, "LaunchOptions")
    if isinstance(start, str) and (start or alt):
        vdf_setzen(baum, ("UserLocalConfigStore", "Software", "Valve", "Steam", "apps", GTA_APP, "LaunchOptions"), start)
        geaendert = True
    if not geaendert:
        return ""
    _sichern(ziel, os.path.join(f"steam-{k['id32']}", "localconfig.vdf"))
    _datei_schreiben(ziel, vdf_schreiben(baum))
    return f"Steam Input/Startoptionen für GTA vom Hauptkonto -> {k['name']}"


# ==============================================================================
# WECHSEL (nur aus vor_gta_start)
# ==============================================================================

def steam_fenster() -> list:
    """Sichtbare Steam-Hauptfenster (Bibliothek, Freunde, Angebote …) – keine Menüs, nichts Minimiertes."""
    return [h for h in winapi.fenster_liste()
            if winapi.fenster_klasse(h) == "SDL_app" and not winapi.minimiert(h) and not winapi.hat_besitzer(h)
            and winapi.prozess_name(winapi.fenster_pid(h)) in STEAM_FENSTER_EXE]


def steam_in_hintergrund(ausser=frozenset()) -> int:
    """Steam-Fenster zu wie mit dem X (Steam läuft im Tray weiter). Nicht die aus 'ausser'
    (= waren schon vor dem Start offen). -> wie viele."""
    n = 0
    for h in steam_fenster():
        if h not in ausser:
            winapi.schliessen(h)
            n += 1
    return n


def _spiel_gestartet(seit: float) -> bool:
    """Steam hat GTA wirklich gestartet: PlayGTAV.exe oder der Rockstar Launcher ist seit 'seit' neu da
    (ein Launcher von vorher im Tray zählt nicht), oder das GTA-Fenster ist schon da."""
    if winapi.gta_fenster():
        return True
    for p in psutil.process_iter(["name", "create_time"]):
        n = (p.info.get("name") or "").lower()
        if n not in SPIEL_GESTARTET or (p.info.get("create_time") or 0) < seit:
            continue
        if n == "launcher.exe":                        # "Launcher.exe" heißen auch andere – nur der von Rockstar
            try:
                if "\\rockstar games\\" not in (p.exe() or "").lower():
                    continue
            except (psutil.Error, OSError):
                continue
        return True
    return False


def _nach_start_aufraeumen(vorher: frozenset) -> None:
    """Thread nach einem GTA-Start über den Hub: sobald Steam GTA wirklich gestartet hat (Rockstar Launcher
    bzw. PlayGTAV.exe da), Steam-Fenster, die beim Starten aufgegangen sind, sofort wieder in den
    Hintergrund – bis 30 s nach dem GTA-Fenster. Vorher nichts anfassen – zwischen Start-Befehl und
    Launcher kann Steam Rückfragen zeigen (Cloud, Update), die darf niemand wegklicken."""
    if not _aufraeumer.acquire(blocking=False):
        return                                         # läuft schon einer
    try:
        seit = time.time() - 1
        bis = time.monotonic() + GTA_FENSTER_MAX
        while not _spiel_gestartet(seit):
            if time.monotonic() > bis:
                return
            _schlafen(0.5)
        zu = 0
        gta_bis = 0.0
        while True:
            zu += steam_in_hintergrund(vorher)
            jetzt = time.monotonic()
            if not gta_bis and winapi.gta_fenster():
                gta_bis = jetzt + NACH_GTA_FENSTER
            if (gta_bis and jetzt >= gta_bis) or (not gta_bis and jetzt > bis):
                break
            _schlafen(STEAM_WEG_TAKT)
        if zu:
            protokoll(f"Konten: {zu} Steam-Fenster nach dem GTA-Start in den Hintergrund (Tray)")
    except Exception as e:
        protokoll(f"Konten: Steam aufräumen ging nicht ({e!r})")
    finally:
        _aufraeumer.release()


def _melden(melden, text: str) -> None:
    protokoll("Konten: " + text)
    if melden:
        try:
            melden(text)
        except Exception:
            pass


def _warten(bis_wahr, sekunden: float, halt) -> bool:
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bis_wahr():
            return True
        if halt and halt():
            return False
        _schlafen(0.5)
    return bis_wahr()


def _steam_beenden(halt) -> bool:
    if not _steam_prozesse():
        return True
    _popen([steam_exe(), "-shutdown"], creationflags=subprocess.CREATE_NO_WINDOW)
    if _warten(lambda: not _steam_prozesse(), BEENDEN_MAX, halt):
        return True
    if halt and halt():
        return False
    protokoll("Konten: Steam reagiert nicht auf -shutdown -> hart beenden")
    for p in _steam_prozesse():
        try:
            p.kill()
        except psutil.Error:
            pass
    return _warten(lambda: not _steam_prozesse(), 5, None)


def _umstellen(k: dict) -> None:
    """Steam ist zu: beim nächsten Start mit k anmelden (wie Steam selbst es einträgt)."""
    _reg_schreiben("AutoLoginUser", k["login"])
    _reg_schreiben("RememberPassword", 1)
    pfad = _loginusers()
    baum = vdf_lesen(_datei_lesen(pfad))
    for sid, f in vdf_holen(baum, "users") or []:
        if isinstance(f, list) and vdf_holen(f, "AutoLogin") is not None:
            vdf_setzen(f, ("AutoLogin",), "1" if sid == k["sid"] else "0")
    _sichern(pfad, os.path.join("steam", "loginusers.vdf"))
    _datei_schreiben(pfad, vdf_schreiben(baum))


def _steam_starten() -> None:
    """Über den Explorer: so läuft Steam als normaler Benutzer, nicht als Admin wie der Hub."""
    try:
        _popen(["explorer.exe", steam_exe()])
    except OSError as e:
        protokoll(f"Konten: Steam über Explorer ging nicht ({e!r})")
    if not _warten(steam_laeuft, START_MAX, None):
        protokoll("Konten: Steam startet nicht über den Explorer -> direkt (läuft dann als Admin)")
        _popen([steam_exe()])


def vor_gta_start(melden=None, halt=None) -> bool:
    """Vor jedem GTA-Start über den Hub (GTA ist dann zu). Ohne Vormerkung kein Wechsel – nur die
    Einstellungen des Hauptkontos. -> False nur, wenn ein bestätigter Wechsel nicht geklappt hat
    (Grund in fehler); GTA dann nicht starten."""
    global fehler
    with _lock:
        fehler = ""
        try:
            vorher = frozenset(steam_fenster())        # was schon offen ist, bleibt offen
        except Exception:
            vorher = frozenset()
        alle = konten()
        ziel = None
        if naechstes():
            ziel = _finden(alle, naechstes())
            if not ziel:
                protokoll(f"Konten: vorgemerktes Konto {naechstes()} gibt es in Steam nicht mehr")
                zuruecknehmen()
        if ziel and not (steam_laeuft() and aktiv_id32() == ziel["id32"]):
            if not ziel["gemerkt"]:
                fehler = ue("{1} ist in Steam nicht gespeichert – einmal selbst in Steam anmelden "
                            "(„Angemeldet bleiben“)", ziel["name"])
                return False
            if gta.gta_da():
                fehler = ue("GTA läuft noch – Steam lässt sich so nicht umstellen")
                return False
            _melden(melden, ue("Steam wechselt zu {1} …", ziel["name"]))
            if not _steam_beenden(halt):
                fehler = ue("Steam ließ sich nicht beenden")
                return False
            try:
                _umstellen(ziel)
                t = steam_einstellungen_angleichen(ziel, alle)
                if t:
                    protokoll("Konten: " + t)
            except Exception as e:
                protokoll(f"Konten: Umstellen ging nicht ({e!r})")
                fehler = ue("Steam ließ sich nicht umstellen: {1}", str(e))
                _steam_starten()
                return False
            _steam_starten()
            if not _warten(lambda: aktiv_id32() == ziel["id32"], ANMELDEN_MAX, halt):
                fehler = ue("Steam hat sich nicht als {1} angemeldet – vielleicht will Steam das "
                            "Passwort: einmal selbst anmelden", ziel["name"])
                return False
            for _ in range(round(NACH_ANMELDUNG / STEAM_WEG_TAKT)):   # dieselben 5 s – Bibliothek gleich weg
                if steam_in_hintergrund(vorher):
                    protokoll("Konten: Steam-Fenster nach der Anmeldung in den Hintergrund (Tray)")
                _schlafen(STEAM_WEG_TAKT)
            _melden(melden, ue("Steam ist jetzt {1}", ziel["name"]))
        if naechstes():
            zuruecknehmen()
        spielt = ziel or aktiv(alle) or _finden(alle, auto_login())
        if spielt and not ziel and not steam_laeuft():     # Steam zu: Steam Input gefahrlos angleichen
            try:
                t = steam_einstellungen_angleichen(spielt, alle)
                if t:
                    protokoll("Konten: " + t)
            except Exception as e:
                protokoll(f"Konten: Steam Input nicht angeglichen ({e!r})")
        try:
            gta_einstellungen_abgleichen()
        except Exception as e:
            protokoll(f"Konten: GTA-Einstellungen nicht geklont ({e!r})")
        if spielt:
            _merken(spielt["login"], "Gestartet", int(time.time()))
        _thread(_nach_start_aufraeumen, vorher)        # GTA startet gleich -> danach Steam weg
        return True


def jetzt_neu_starten(melden=None) -> bool:
    """„Jetzt neu starten“ beim Kontowechsel: alles von GTA zu (wie die Restart-Routine), Steam auf
    das vorgemerkte Konto umstellen, GTA über Steam starten – sonst nichts: keine Tasten, keine
    Sperre, keine Hub-Einstellungen. Danach steuerst du selbst. So schnell wie möglich: es wird nur
    gewartet, bis etwas wirklich zu ist (gtastart.zu_machen, normal 3 s). -> False mit Grund in fehler."""
    global status, fehler
    from Module import gtastart

    def schritt(text: str) -> None:                    # Anzeige; ins Protokoll schreibt _melden
        global status
        status = text
        if melden:
            melden(text)
    try:
        if gtastart.offen() or gta.gta_da():
            _melden(schritt, ue("GTA wird geschlossen …"))
            grund = gtastart.zu_machen(False, lambda ms: _schlafen(ms / 1000))
            if grund:
                fehler = grund
                return False
            gtastart.nach_gta_ende()                   # vom Hub gesetzte AFK-Grafik zurück – du spielst selbst
        if not vor_gta_start(melden=schritt):
            return False
        _melden(schritt, ue("GTA startet über Steam …"))
        _startfile(f"steam://rungameid/{GTA_APP}")
        protokoll("Konten: GTA gestartet (Jetzt neu starten) – ab hier steuerst du")
        return True
    except Exception as e:
        fehler = str(e)
        protokoll(f"Konten: Jetzt neu starten ging nicht ({e!r})")
        return False
    finally:
        status = ""


# ==============================================================================
# ANZEIGE
# ==============================================================================

def datum(t: float, mit_uhrzeit: bool = False) -> str:
    if not t:
        return ""
    return time.strftime("%d.%m.%Y %H:%M" if mit_uhrzeit else "%d.%m.%Y", time.localtime(t))
