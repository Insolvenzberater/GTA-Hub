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
    Das Original wird beim ersten Mal in Daten\\konten-sicherung gesichert.
    Spielstände, cfg.dat, Caches usw. bleiben unberührt. Die Grafik (settings.xml) gilt eh für alle.
Hauptkonto (★): seine Steam-Einstellungen gelten für alle Konten:
  - Steam Input + Startoptionen für GTA (localconfig.vdf) – nur solange Steam zu ist
    (sonst überschreibt Steam es wieder): beim Wechsel, oder beim GTA-Start, wenn Steam noch zu ist.
Steam-Fenster: was beim Start neu aufgeht (Bibliothek nach der Anmeldung, Steam öffnet sein volles
Fenster, wenn es für den GTA-Start erst hochfährt), geht wieder zu wie mit dem X – Steam läuft im
Tray weiter (so von Valve gewollt). Direkt nach der Anmeldung und sobald das GTA-Fenster da ist; nie
dazwischen (da kann Steam Rückfragen zum Start zeigen). Fenster, die vorher schon offen waren, bleiben.
Welcher GTA-Profilordner zu welchem Konto gehört, lernt der Hub, während GTA läuft (alle 5 s) –
nie geraten (Steams "zuletzt gespielt" passt dafür nicht genau genug, 11.12. geprüft).
Namen, Hauptkonto, Vormerkung, Zähler: Daten\\hub.ini (nie im Repo).
"""
import base64
import json
import os
import re
import shutil
import struct
import subprocess
import threading
import time
import winreg

import psutil

from Lib import gta, ini, pfade, winapi
from Lib.protokoll import protokoll
from Lib.sprache import ue

REG = r"Software\Valve\Steam"
REG_AKTIV = r"Software\Valve\Steam\ActiveProcess"
STEAM_ID_BASIS = 76561197960265728
GTA_APP = "3240220"
TASTEN_DATEI = os.path.join("control", "user.xml")
STAND_DATEI = "gta-einstellungen.json"    # gemeinsamer Stand aller Profile (Daten\\)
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
    return pfade.daten("hub.ini")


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
    """Einmalige Sicherung einer Datei vor dem ersten Überschreiben (Daten\\konten-sicherung)."""
    ziel = os.path.join(pfade.daten("konten-sicherung"), name)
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
    return os.path.join(pfade.GTA_ORDNER, "Profiles")


def konten() -> list:
    """Alle in Steam gespeicherten Konten (Reihenfolge wie bei Steam)."""
    baum = _gelesen(_loginusers()) or []
    users = vdf_holen(baum, "users") or []
    haupt_login = haupt()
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
             "haupt": login == haupt_login,
             "gestartet": int(ini.lesen(_ini(), a, "Gestartet", "0") or 0),
             "runs": int(ini.lesen(_ini(), a, "Runs", "0") or 0),
             "profil": ini.lesen(_ini(), a, "Profilordner", "")}
        k["name"] = ini.lesen(_ini(), a, "Name", "") or k["persona"] or login
        k["arena"] = k["name"].lower() in spieler
        lc = _gelesen(_localconfig(id32))
        app = vdf_holen(lc, "UserLocalConfigStore", "Software", "Valve", "Steam", "apps", GTA_APP) if lc else None
        if app:
            k["gta_zuletzt"] = int(vdf_holen(app, "LastPlayed") or 0)
            k["gta_minuten"] = int(vdf_holen(app, "Playtime") or 0)
        erg.append(k)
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
    return ini.lesen(_ini(), "Konten", "Haupt", "")


def haupt_setzen(login: str) -> None:
    pfade.daten_anlegen()
    ini.schreiben(_ini(), "Konten", "Haupt", login)
    protokoll(f"Konten: Hauptkonto = {login}")


def naechstes() -> str:
    return ini.lesen(_ini(), "Konten", "Naechstes", "")


def vormerken(login: str) -> None:
    pfade.daten_anlegen()
    ini.schreiben(_ini(), "Konten", "Naechstes", login)
    protokoll(f"Konten: nächster GTA-Start mit {login} (bestätigt)")


def zuruecknehmen() -> None:
    if naechstes():
        ini.schreiben(_ini(), "Konten", "Naechstes", "")


def name_setzen(login: str, name: str) -> None:
    pfade.daten_anlegen()
    ini.schreiben(_ini(), _abschnitt(login), "Name", name.strip())


def _merken(login: str, schluessel: str, wert) -> None:
    pfade.daten_anlegen()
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
    except Exception as e:
        protokoll(f"Konten: Profil lernen ging nicht ({e!r})")


# ==============================================================================
# GTA-EINSTELLUNGEN FÜR ALLE PROFILE – was du irgendwo änderst, gilt überall
# ==============================================================================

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
        with open(pfade.daten(STAND_DATEI), encoding="utf-8") as f:
            s = json.load(f)
        return s if isinstance(s, dict) and "werte" in s else {}
    except (OSError, ValueError):
        return {}


def _stand_schreiben(s: dict) -> None:
    pfade.daten_anlegen()
    p = pfade.daten(STAND_DATEI)
    with open(p + ".hub-neu", "w", encoding="utf-8") as f:
        json.dump(s, f, indent=1)
    os.replace(p + ".hub-neu", p)


def gta_einstellungen_abgleichen() -> list:
    """GTA zu: was du in irgendeinem GTA-Profil an Menü-Einstellungen oder Tasten geändert hast, gilt
    danach für alle Profile. Der Hub merkt sich den gemeinsamen Stand (Daten\\gta-einstellungen.json);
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
    else:                                              # erstes Mal: Stand vom ★ Hauptkonto, sonst zuletzt gespielt
        h = haupt()
        start = ini.lesen(_ini(), _abschnitt(h), "Profilordner", "") if h else ""
        if werte_jetzt.get(start) is None:
            mit = [n for n in ordner if werte_jetzt[n] is not None]
            if not mit:
                return []
            start = max(mit, key=lambda n: zeit(n, "pc_settings.bin"))
        werte, tasten, bek_w, bek_t = dict(werte_jetzt[start]), tasten_jetzt[start], {start}, {start}
        protokoll(f"Konten: GTA-Einstellungen – Ausgangsstand aus Profil {start}")
    # 1) Änderungen des Spielers: abgeglichene Profile, die vom ALTEN Stand abweichen (älteste zuerst ->
    #    neueste gewinnt je Wert; verglichen wird immer mit dem alten Stand, nicht mit dem schon geänderten)
    alt_werte, alt_tasten = dict(werte), tasten
    quellen = []
    for n in sorted(ordner, key=lambda n: zeit(n, "pc_settings.bin")):
        w = werte_jetzt[n]
        if w is None:
            bek_w.discard(n)                           # weg/kaputt: wird von GTA neu angelegt -> nur Empfänger
        elif n in bek_w:
            anders = {k: v for k, v in w.items() if k in alt_werte and alt_werte[k] != v}
            if anders:
                werte.update(anders)
                quellen.append(n)
    for n in sorted(ordner, key=lambda n: zeit(n, TASTEN_DATEI)):
        if n in bek_t and tasten_jetzt[n] != alt_tasten:
            tasten = tasten_jetzt[n]
            quellen.append(n)
    if tasten != alt_tasten and alt_tasten is not None:    # vorige Belegung aufheben, falls die neue ein Versehen war
        pfade.daten_anlegen()
        os.makedirs(pfade.daten("konten-sicherung"), exist_ok=True)
        with open(os.path.join(pfade.daten("konten-sicherung"), "tasten-vorher.xml"), "wb") as f:
            f.write(alt_tasten)
    if quellen:
        protokoll(f"Konten: GTA-Einstellungen in Profil {', '.join(dict.fromkeys(quellen))} geändert -> gelten jetzt für alle")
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
        if neu:
            geaendert.append(n)
    if geaendert:
        protokoll(f"Konten: GTA-Einstellungen -> {', '.join(geaendert)}")
    stand = {"werte": {str(k): v for k, v in werte.items()},
             "tasten": base64.b64encode(tasten).decode() if tasten is not None else None,
             "bekannt_werte": sorted(bek_w & set(ordner)), "bekannt_tasten": sorted(bek_t & set(ordner))}
    if stand != alt:
        _stand_schreiben(stand)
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
    h = _finden(alle, haupt())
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


def _nach_start_aufraeumen(vorher: frozenset) -> None:
    """Thread nach einem GTA-Start über den Hub: sobald das GTA-Fenster da ist, Steam-Fenster, die beim
    Starten aufgegangen sind, wieder in den Hintergrund. Vorher nichts anfassen – zwischen Start und
    GTA-Fenster kann Steam Rückfragen zeigen (Cloud, Update), die darf niemand wegklicken."""
    if not _aufraeumer.acquire(blocking=False):
        return                                         # läuft schon einer
    try:
        bis = time.monotonic() + GTA_FENSTER_MAX
        while not winapi.gta_fenster():
            if time.monotonic() > bis:
                return
            _schlafen(1)
        bis = time.monotonic() + NACH_GTA_FENSTER
        zu = 0
        while time.monotonic() < bis:
            zu += steam_in_hintergrund(vorher)
            _schlafen(1)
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
            for _ in range(int(NACH_ANMELDUNG / 0.5)):    # dieselben 5 s – dabei die Bibliothek gleich weg
                if steam_in_hintergrund(vorher):
                    protokoll("Konten: Steam-Fenster nach der Anmeldung in den Hintergrund (Tray)")
                _schlafen(0.5)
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
    gewartet, bis etwas wirklich zu ist (alle 0,5 s nachsehen; Grenzen 30 s / 60 s 1:1 wie
    gtastart.alles_zu). -> False mit Grund in fehler."""
    global status, fehler
    from Module import gtastart, gtaton

    def schritt(text: str) -> None:                    # Anzeige; ins Protokoll schreibt _melden
        global status
        status = text
        if melden:
            melden(text)
    try:
        if gtastart.gta_prozesse() or gta.gta_da():
            _melden(schritt, ue("GTA wird geschlossen …"))
            gtaton.laut()                              # Windows merkt sich "stumm" sonst fürs nächste GTA
            gtastart.schliessen()
            bis = time.monotonic() + 30
            while gtastart.gta_prozesse() and time.monotonic() < bis:
                _schlafen(0.5)
                gtastart.schliessen()
            bis = time.monotonic() + 60
            while gtastart.steam_gta_laeuft():
                if time.monotonic() > bis:
                    fehler = ue("Steam führt GTA nach 60 s noch als laufend")
                    return False
                _schlafen(0.5)
            gta.frisch()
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
