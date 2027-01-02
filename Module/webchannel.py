"""Kanal-Spiegel ohne Bilderkennung (Wunsch 13.12.): eigener, unsichtbarer Browser + Windows-Bedienungshilfen.

- Browser: dein Standardbrowser, wenn er auf Chromium aufbaut (Brave, Chrome, Edge, Opera, Vivaldi …), sonst ein
  installierter davon. Er läuft mit einem eigenen Discord-Profil im Ordner des Browsers (z. B.
  AppData/Local/BraveSoftware/Brave-Browser-GTA-Hub – nichts im Hub-Ordner). Dein normales Profil bleibt genau
  wie es ist (Wunsch 13.12.: dort Cookies aus / Löschen beim Beenden – Discord bliebe nie angemeldet, und ein
  Hub-Fenster darin hielte deinen Browser am Laufen). Als App-Fenster im Crew-Kanal, außerhalb aller Bildschirme
  und ohne Taskleisten-Knopf; Startoptionen sorgen dafür, dass es auch so weiter lädt und stumm ist.
  Anmelden: einmal sichtbar (zeigen()), danach wieder weg.
- Lesen: über UI Automation (die Schnittstelle für Screenreader) – Discord gibt Name, Uhrzeit, Antworten,
  Einladungen und die Kanal-ID exakt heraus (Ids „chat-messages-<Kanal>-<Nachricht>“, „message-content-…“).
  Das geht genauso mit der Discord-App (Electron = Chromium).
- Senden: Fenster kurz nach vorne (es bleibt außerhalb des Bildschirms), Eingabefeld über die Bedienungshilfen
  fokussieren, tippen, prüfen, dass genau der Text drinsteht, Enter.
Kein Bot, kein Discord-Token, keine Fernsteuerung des Browsers – nur das, was ein Screenreader auch sieht.
"""
import os
import re
import subprocess
import tempfile
import threading
import winreg

import psutil
from _ctypes import COMError

from Lib import emojis, gifs, smileys, winapi, clock
from Lib.log import protokoll
from Module import botfilter

CHROMIUM = {"brave.exe": "Brave", "chrome.exe": "Chrome", "msedge.exe": "Edge", "vivaldi.exe": "Vivaldi",
            "opera.exe": "Opera", "launcher.exe": "Opera", "chromium.exe": "Chromium", "thorium.exe": "Thorium",
            "browser.exe": "Yandex"}
BEKANNTE = (r"%LOCALAPPDATA%\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"%PROGRAMFILES%\BraveSoftware\Brave-Browser\Application\brave.exe",
            r"%PROGRAMFILES%\Google\Chrome\Application\chrome.exe",
            r"%PROGRAMFILES(X86)%\Google\Chrome\Application\chrome.exe",
            r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe",
            r"%PROGRAMFILES(X86)%\Microsoft\Edge\Application\msedge.exe",
            r"%PROGRAMFILES%\Microsoft\Edge\Application\msedge.exe",
            r"%LOCALAPPDATA%\Vivaldi\Application\vivaldi.exe",
            r"%LOCALAPPDATA%\Programs\Opera\launcher.exe",
            r"%LOCALAPPDATA%\Programs\Opera GX\launcher.exe",
            r"%LOCALAPPDATA%\Chromium\Application\chrome.exe")
PROFIL_ENDE = "-GTA-Hub"     # …\BraveSoftware\Brave-Browser-GTA-Hub (neben dem normalen „Brave-Browser“)
VERSTECKT_STIL = 0x80        # WS_EX_TOOLWINDOW: kein Taskleisten-Knopf
BREITE, HOEHE = 1100, 860
START_MAX = 20000            # so lange darf der Browser bis zu seinem Fenster brauchen
OPTIONEN = ("--no-first-run", "--no-default-browser-check", "--mute-audio", "--force-renderer-accessibility",
            "--disable-backgrounding-occluded-windows", "--disable-renderer-backgrounding",
            "--disable-background-timer-throttling",
            # 1.1.66 (Wunsch 22.12.: „schön abgespeckt“): keine Erweiterungen, kein Abgleich, kein Übersetzen, keine Gerätesuche
            # 1.1.76 (22.12.: beim Bruder nur „📎 Anhang“ statt Bildern): immer 100 % – mit 125/150 % Windows-Skalierung
            # passte weniger Chat ins Fenster und Fotos sahen auf jedem PC anders aus
            "--force-device-scale-factor=1",
            "--disable-extensions", "--disable-sync", "--disable-default-apps", "--no-pings",
            "--disable-features=CalculateNativeWinOcclusion,Translate,MediaRouter,OptimizationHints")
CHROME_SEITE = "https://www.google.com/chrome/"
LISTE = re.compile(r"^(?:nachrichten\s+in|messages\s+in)\s+(.+)$", re.IGNORECASE)
EINGABE = re.compile(r"^\s*(?:nachricht\s+(?:an|in)|message)\s+(.+?)(?:\s+senden)?\s*$", re.IGNORECASE)
NACHRICHT_ID = re.compile(r"^chat-messages-(\d+)-(\d+)$")
URL_KANAL = re.compile(r"discord(?:app)?\.com/channels/(\d+|@me)/(\d+)", re.IGNORECASE)
ZEIT = re.compile(r"(\d{1,2})[:.](\d{2})(?:\s*(am|pm))?", re.IGNORECASE)
LEER = "﻿​\n\r\t "

gezeigt = False              # Fenster gerade sichtbar (zum Anmelden)
_hwnd = 0
_browser = None
_lock = threading.RLock()
_lokal = threading.local()
_uia = None


# --- Browser finden --------------------------------------------------------------------------------------------------
def _exe_aus_befehl(befehl: str) -> str:
    m = re.match(r'\s*"([^"]+)"|\s*(\S+)', befehl or "")
    return os.path.expandvars(m.group(1) or m.group(2)) if m else ""


def _standard_exe() -> str:
    prog = winapi.reg_lesen(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice", "ProgId", "")
    return _exe_aus_befehl(winapi.reg_lesen(winreg.HKEY_CLASSES_ROOT, prog + r"\shell\open\command", "", "")) if prog else ""


def _name(exe: str) -> str:
    n = CHROMIUM.get(os.path.basename(exe).lower(), "")
    if n == "Opera" and "opera gx" in exe.lower():
        return "Opera GX"
    return n


def browser_liste() -> list:
    """1.1.3: alle installierten Browser, die der Spiegel nutzen kann (Chromium): [(Name, Pfad)], Standard zuerst."""
    gesehen, erg = set(), []
    for exe in [_standard_exe()] + [os.path.expandvars(p) for p in BEKANNTE]:
        n = _name(exe)
        k = os.path.normcase(os.path.normpath(exe)) if exe else ""
        if n and k not in gesehen and os.path.isfile(exe):
            gesehen.add(k)
            erg.append((n, exe))
    return erg


def chrome_exe() -> str:
    """Pfad von Google Chrome oder ""."""
    return next((os.path.expandvars(p) for p in BEKANNTE if "\\Google\\Chrome\\" in p and os.path.isfile(os.path.expandvars(p))), "")


chrome_laedt = False


def chrome_installieren(fertig) -> bool:
    """1.1.66: Google Chrome still über Windows' Paketverwaltung holen (im Hintergrund). fertig(exe) – "" = ging nicht.
    False = läuft schon."""
    global chrome_laedt
    if chrome_laedt:
        return False
    chrome_laedt = True

    def lauf():
        global chrome_laedt, _browser
        exe = ""
        try:
            r = subprocess.run(["winget", "install", "--id", "Google.Chrome", "--exact", "--source", "winget", "--silent",
                                "--accept-source-agreements", "--accept-package-agreements", "--disable-interactivity"],
                               creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=600)
            exe = chrome_exe()
            _browser = None                              # neu suchen lassen
            protokoll(f"Kanal-Browser: Chrome-Installation {'fertig' if exe else 'ging nicht'} (Code {r.returncode})")
        except (OSError, subprocess.SubprocessError) as e:
            protokoll(f"Kanal-Browser: Chrome-Installation ging nicht ({e!r})")
        finally:
            chrome_laedt = False
        fertig(exe)
    threading.Thread(target=lauf, daemon=True, name="Chrome holen").start()
    return True


def _wahl() -> str:
    try:
        from Lib import ini, paths
        return ini.lesen(paths.daten("hub.ini"), "Crew", "Browser", "")
    except Exception:
        return ""


def _zuletzt_benutzt(exe: str) -> float:
    """Wann lief dieser Browser zuletzt mit dem Hub-Profil? 0 = noch nie."""
    try:
        return os.path.getmtime(os.path.join(profil(exe), "Local State"))
    except OSError:
        return 0.0


def browser() -> tuple:
    """(Name, Pfad) des Browsers für den Chat oder ("", "") – 1.1.67 (Wunsch 22.12.): entscheidet der Hub allein, der
    Nutzer sieht davon nichts. Reihenfolge: der bisher benutzte (dort ist man bei Discord angemeldet) -> der mit dem
    zuletzt benutzten Hub-Profil -> der Standardbrowser, wenn Chromium -> irgendein installierter (Windows bringt
    Edge mit). Gemessen unterscheiden sie sich kaum (Chrome 612 MB, Brave 634 MB) – ein schon vorhandener spart mehr."""
    global _browser
    if _browser is not None:
        return _browser
    w = _wahl()
    if w and _name(w) and os.path.isfile(w):
        _browser = (_name(w), w)
        return _browser
    liste = browser_liste()
    benutzt = [e for e in liste if _zuletzt_benutzt(e[1])]
    if benutzt:
        _browser = max(benutzt, key=lambda e: _zuletzt_benutzt(e[1]))
    elif liste:
        _browser = liste[0]
    else:
        return "", ""                                    # nicht merken: vielleicht wird gleich einer installiert
    return _browser


def profil(exe: str = "") -> str:
    """Ordner des eigenen Discord-Profils – beim Browser, nicht im Hub-Ordner:
    …/BraveSoftware/Brave-Browser/Application/brave.exe -> %LOCALAPPDATA%/BraveSoftware/Brave-Browser-GTA-Hub."""
    exe = exe or browser()[1]
    lokal = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    app = os.path.dirname(exe or "")
    if exe and os.path.basename(app).lower() == "application":
        produkt = os.path.dirname(app)
        teile = [os.path.basename(os.path.dirname(produkt)), os.path.basename(produkt)]
        if teile[0].lower() in ("program files", "program files (x86)", "local", "programs", ""):
            teile = teile[1:]
        if teile and teile[-1]:
            return os.path.normpath(os.path.join(lokal, *teile[:-1], teile[-1] + PROFIL_ENDE))
    return os.path.normpath(os.path.join(lokal, "GTA-Hub", "Kanal-Browser"))


def url(link: str) -> str:
    m = URL_KANAL.search(link or "")
    return f"https://discord.com/channels/{m.group(1)}/{m.group(2)}" if m else ""


def kanal_id(text: str) -> str:
    m = URL_KANAL.search(text or "")
    return m.group(2) if m else ""


# --- Fenster -----------------------------------------------------------------------------------------------------------
def prozesse_mit_profil(ordner: str) -> set:
    """Hauptprozess(e) eines Browsers mit GENAU diesem Profil-Ordner (--user-data-dir=…). Genau, nicht „enthält“:
    das Karten-Profil „…-GTA-Hub-Karte“ beginnt mit dem Discord-Profil „…-GTA-Hub“ (18.12.)."""
    ziel = "--user-data-dir=" + os.path.normcase(os.path.normpath(ordner))
    erg = set()
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            args = p.info["cmdline"] or []
        except (psutil.Error, TypeError):
            continue
        if any(a.startswith("--type=") for a in args):
            continue
        for a in args:
            if a.lower().startswith("--user-data-dir=") and \
                    "--user-data-dir=" + os.path.normcase(os.path.normpath(a.split("=", 1)[1].strip('"'))) == ziel:
                erg.add(p.info["pid"])
                break
    return erg


_gezaehmt = 0


def zaehmen(h) -> None:
    """1.2.4: Der Grafik-Prozess des Browsers stellt sich selbst über normale Programme – auch über GTA. Beim Fotografieren
    und Rollen drängelt er sich dann vor. Einmal je Browserfenster zurück auf „normal“ (nur unser eigener Browser)."""
    global _gezaehmt
    if not h or h == _gezaehmt:
        return
    _gezaehmt = h
    try:
        for p in psutil.Process(winapi.fenster_pid(h)).children(recursive=True):
            if p.nice() == psutil.ABOVE_NORMAL_PRIORITY_CLASS:
                p.nice(psutil.NORMAL_PRIORITY_CLASS)
    except (psutil.Error, OSError) as e:
        protokoll(f"Kanal-Browser: Vorrang ließ sich nicht senken ({e!r})")


def fremde_beenden() -> int:
    """1.1.67: Hub-Browser einer anderen Marke schließen (übrig vom früheren Umstellen der Quelle) – nur Fenster mit
    genau dem Hub-Profil, nie dein normaler Browser. -> Anzahl."""
    eigen = os.path.normcase(profil())
    n = 0
    for ordner in {os.path.normcase(profil(exe)) for _n, exe in browser_liste()} - {eigen}:
        pids = prozesse_mit_profil(ordner)
        for h in _hauptfenster(pids) if pids else ():
            winapi.schliessen(h)
            n += 1
    if n:
        protokoll(f"Kanal-Browser: {n} übrig gebliebene(s) Fenster eines anderen Browsers geschlossen")
    return n


def _prozesse() -> set:
    """Hauptprozess(e) unseres Browsers (am eigenen Profil-Ordner zu erkennen)."""
    return prozesse_mit_profil(profil())


def _hauptfenster(pids: set) -> list:
    """Eigenständige Fenster unseres Browsers (keine Menüs/Rückfragen), mit Titel."""
    return [h for h in winapi.fenster_liste(nur_sichtbare=False)
            if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1"
            and not winapi.hat_besitzer(h) and winapi.fenster_titel(h)]


def _ist_discord(h) -> bool:
    return "discord" in (winapi.fenster_titel(h) or "").lower()


def fenster() -> int:
    """App-Fenster unseres Browsers (0 = läuft nicht) – das mit Discord im Titel, sonst das erste."""
    global _hwnd
    with _lock:
        if _hwnd and winapi.existiert(_hwnd) and winapi.fenster_klasse(_hwnd) == "Chrome_WidgetWin_1":
            return _hwnd
        _hwnd = 0
        pids = _prozesse()
        if not pids:
            return 0
        alle = _hauptfenster(pids)
        h = next((w for w in alle if _ist_discord(w)), alle[0] if alle else 0)
        _hwnd = h
        return h


def _verknuepfung(datei: str, exe: str, argumente: str) -> None:
    import comtypes.client
    _com()
    sh = comtypes.client.CreateObject("WScript.Shell", dynamic=True)
    lnk = sh.CreateShortcut(datei)
    lnk.TargetPath = exe
    lnk.Arguments = argumente
    lnk.WorkingDirectory = os.path.dirname(exe)
    lnk.WindowStyle = 7                                  # minimiert, ohne Fokus
    lnk.Save()


def _arg(a: str) -> str:
    return f'"{a}"' if " " in a else a


START_SEITE = "https://discord.com/channels/@me"    # 1.1.67: Einrichten ohne Link – anmelden, dann Kanal anklicken


_startet_bis = 0.0                   # so lange nach dem Start auch Fenster prüfen, die noch nicht bekannt sind


def unsichtbar_vorne(h) -> bool:
    """1.2.12: Gehört h zu unserem Browser, während man ihn nicht sehen soll? (Lib/focus.py gibt den Fokus dann zurück)"""
    if gezeigt and clock.jetzt() >= _startet_bis:
        return False
    pid = winapi.fenster_pid(h)
    if _hwnd and pid == winapi.fenster_pid(_hwnd):
        return True
    return clock.jetzt() < _startet_bis and winapi.prozess_name(pid) == os.path.basename(browser()[1]).lower() \
        and pid in _prozesse()


def starten(link: str, einrichten: bool = False) -> int:
    """Browser unsichtbar mit dem Crew-Kanal starten (läuft er schon, nur sein Fenster holen). -> Fenster oder 0."""
    global gezeigt, _startet_bis
    h = fenster()
    if h:
        return h
    name, exe = browser()
    ziel = url(link) or (START_SEITE if einrichten else "")
    if not exe or not ziel:
        return 0
    vorher = winapi.vordergrund()
    _startet_bis = clock.jetzt() + (0 if einrichten else 15000)
    links, oben = _versteck_lage()
    args = [f"--user-data-dir={profil()}", f"--app={ziel}", f"--window-size={BREITE},{HOEHE}",
            f"--window-position={links},{oben}", *OPTIONEN]
    if winapi.ist_admin():
        # Der Hub läuft mit Adminrechten – den Browser NICHT so starten: über eine Verknüpfung und den Explorer
        # läuft er mit deinen normalen Rechten (wie per Doppelklick).
        lnk = os.path.join(tempfile.gettempdir(), "GTA-Hub-Kanal.lnk")
        _verknuepfung(lnk, exe, " ".join(_arg(a) for a in args))
        si = subprocess.STARTUPINFO()
        si.dwFlags |= 0x80                               # STARTF_FORCEOFFFEEDBACK: kein Ladekreis am Mauszeiger
        subprocess.Popen(["explorer.exe", lnk], creationflags=subprocess.CREATE_NO_WINDOW, startupinfo=si)
    else:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW | 0x80
        si.wShowWindow = 7                               # SW_SHOWMINNOACTIVE
        subprocess.Popen([exe, *args], startupinfo=si, close_fds=True)
    protokoll(f"Kanal-Browser: starte {name} unsichtbar (eigenes Discord-Profil)")
    ende = clock.jetzt() + START_MAX
    while clock.jetzt() < ende:
        clock.schlafen(250)
        h = fenster()
        if h:
            gezeigt = True                               # sicher verstecken
            verstecken(h)
            # Der Browser holt sich beim Start den Fokus (Chromium hält sich nicht an „minimiert“) – zurückgeben,
            # sonst gingen deine Tasten in ein Fenster, das du nicht siehst.
            v = winapi.vordergrund()
            if vorher and v != vorher and winapi.existiert(vorher) and (v == h or winapi.fenster_pid(v) in _prozesse()):
                winapi.aktivieren(vorher)
            return h
    protokoll(f"Kanal-Browser: {name} hat kein Fenster geöffnet")
    return 0


def _versteck_lage() -> tuple:
    x, y, b, _h = winapi.bildschirm()
    return x + b + 200, y + 40                           # rechts neben allen Monitoren


def versteckt(h) -> bool:
    r = winapi.fenster_rechteck(h)
    if not r:
        return True
    x, y, b, hh = winapi.bildschirm()
    return r[0] >= x + b or r[0] + r[2] <= x or r[1] >= y + hh or r[1] + r[3] <= y


def verstecken(h=0) -> None:
    """Außerhalb aller Bildschirme, ohne Taskleisten-Knopf – aber nicht „versteckt“ für den Browser (er lädt weiter)."""
    global gezeigt
    h = h or fenster()
    if not h:
        return
    links, oben = _versteck_lage()
    winapi.ausblenden(h)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) | VERSTECKT_STIL) & ~0x40000)   # TOOLWINDOW, ohne APPWINDOW
    winapi.platzieren(h, links, oben, BREITE, HOEHE, 4)                      # SW_SHOWNOACTIVATE
    gezeigt = False


def zeigen(h=0) -> bool:
    """Zum Anmelden: mitten auf den Hauptbildschirm, mit Taskleisten-Knopf, nach vorne."""
    global gezeigt
    h = h or fenster()
    if not h:
        return False
    global _startet_bis
    _startet_bis, gezeigt = 0.0, True                    # vor dem Aktivieren: jetzt ist es gewollt
    bw, bh = winapi.hauptbildschirm()
    b, hh = min(BREITE, bw - 80), min(HOEHE, bh - 120)
    winapi.ausblenden(h)
    winapi.ex_style_setzen(h, (winapi.ex_style(h) & ~VERSTECKT_STIL) | 0x40000)
    winapi.platzieren(h, (bw - b) // 2, (bh - hh) // 2, b, hh, 1)            # SW_SHOWNORMAL
    winapi.aktivieren(h)
    gezeigt = True
    return True


def aufraeumen(h=0) -> int:
    """Solange versteckt: Rückfragen des Browsers (z. B. „discord.com bittet Sie, Discord zu öffnen“) und weitere
    Fenster unseres Discord-Profils (z. B. ein „Neuer Tab“ beim Start) schließen – sie stünden sonst sichtbar am
    Bildschirmrand oder in der Taskleiste. Alles davon gehört zum eigenen Profil, nie zu deinem Browser. -> Anzahl."""
    if gezeigt:
        return 0
    h = h or fenster()
    if not h:
        return 0
    pids = _prozesse() | {winapi.fenster_pid(h)}
    n = 0
    for w in winapi.fenster_liste():
        if w == h or winapi.fenster_pid(w) not in pids or not winapi.fenster_titel(w):
            continue
        if winapi.hat_besitzer(w) or winapi.fenster_klasse(w) == "Chrome_WidgetWin_1":
            protokoll(f"Kanal-Browser: Fenster „{winapi.fenster_titel(w)[:40]}“ ({winapi.fenster_klasse(w)}) geschlossen")
            winapi.schliessen(w)
            n += 1
    return n


def frei_machen(h, hoechstens: int = 800) -> bool:
    """Blockiert ein eigenes Fenster (z. B. die Datei-Auswahl) den unsichtbaren Browser, es schließen und warten, bis er wieder
    Klicks und Tasten annimmt. -> nimmt er sie an?"""
    if winapi.bedienbar(h):
        return True
    aufraeumen(h)
    ende = clock.jetzt() + hoechstens
    while not winapi.bedienbar(h) and clock.jetzt() < ende:
        clock.schlafen(20)
    return winapi.bedienbar(h)


FRAGE_TITEL = re.compile(r"^(?:https?://)?discord\.com\s+(?:möchte|wants to)\b", re.IGNORECASE)


def rueckfragen_schliessen(h=0) -> int:
    """1.1.67: Beim allerersten Start fragt Chrome „discord.com möchte: … auf diesem Gerät zugreifen“ – das verwirrt beim
    Anmelden. Zumachen heißt: nicht erlaubt (der Chat braucht es nicht). Nur diese Rückfrage, nichts anderes. -> Anzahl."""
    h = h or fenster()
    if not h:
        return 0
    pids, n = _prozesse(), 0
    for w in winapi.fenster_liste():
        if w != h and winapi.hat_besitzer(w) and winapi.fenster_pid(w) in pids and FRAGE_TITEL.match(winapi.fenster_titel(w) or ""):
            winapi.schliessen(w)
            n += 1
    if n:
        protokoll("Kanal-Browser: Rückfrage des Browsers geschlossen (nichts erlaubt)")
    return n


def alte_reste() -> int:
    """Einmal beim Start: versteckte Discord-Fenster, die eine frühere Hub-Version in deinem NORMALEN Browser
    geöffnet hat (13.12., ohne eigenes Profil) – sie hielten deinen Browser unsichtbar am Laufen. Nur Fenster mit
    genau dem Hub-Muster: ohne Taskleisten-Knopf, Discord im Titel, außerhalb aller Bildschirme. -> Anzahl."""
    exe = os.path.basename(browser()[1]).lower()
    if not exe:
        return 0
    eigene = _prozesse()
    fremde = set()
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if (p.info["name"] or "").lower() == exe and p.info["pid"] not in eigene \
                    and "--type=" not in " ".join(p.info["cmdline"] or []):
                fremde.add(p.info["pid"])
        except (psutil.Error, TypeError):
            continue
    n = 0
    for h in _hauptfenster(fremde):
        if winapi.ex_style(h) & VERSTECKT_STIL and _ist_discord(h) and versteckt(h):
            winapi.schliessen(h)
            n += 1
    if n:
        protokoll(f"Kanal-Browser: {n} verstecktes Fenster einer früheren Version in deinem Browser geschlossen")
    return n


def beenden() -> None:
    """Unseren Browser schließen (Spiegel aus / Hub zu) – er soll nie unsichtbar weiterlaufen."""
    global _hwnd, gezeigt
    with _lock:
        pids = _prozesse()
        for h in winapi.fenster_liste(nur_sichtbare=False):
            if winapi.fenster_pid(h) in pids and winapi.fenster_klasse(h) == "Chrome_WidgetWin_1" \
                    and not winapi.hat_besitzer(h):
                winapi.schliessen(h)
        _hwnd = 0
        gezeigt = False
    if pids:
        protokoll("Kanal-Browser: geschlossen")


# --- Bedienungshilfen (UI Automation) ----------------------------------------------------------------------------------
def _com() -> None:
    if getattr(_lokal, "com", False):
        return
    import comtypes
    try:
        comtypes.CoInitializeEx(comtypes.COINIT_MULTITHREADED)
    except OSError:
        pass                                            # Thread hat schon ein anderes Modell – geht trotzdem
    _lokal.com = True


def _automation():
    global _uia
    _com()
    if _uia is None:
        import comtypes.client
        comtypes.client.GetModule("UIAutomationCore.dll")
        from comtypes.gen import UIAutomationClient as U
        _uia = comtypes.client.CreateObject(U.CUIAutomation, interface=U.IUIAutomation)
    return _uia


NAME, AUTO_ID, TYP, WERT, FOKUS = 30005, 30011, 30003, 30045, 30008
KLASSE = 30012                               # DOM-Klassen (z. B. „replyBar_…“)
UNTERWEGS = re.compile(r"(?:^|\s)is(?:Sending|Failed)_")    # am Text einer eigenen Nachricht, die noch nicht im Kanal steht
T_KNOPF, T_LINK, T_BILD, T_TEXT, T_EDIT, T_LISTE, T_DOKUMENT = 50000, 50005, 50006, 50020, 50004, 50008, 50030
T_LISTENEINTRAG, T_DIALOG, T_GRUPPE = 50007, 50032, 50026
PROFIL_ABSTAND = 170                         # px: so weit über/unter dem Klick auf einen Namen kein anderer Knopf
REAKTION_ABSTAND = 80                        # px: bei Reaktionen und Smileys reicht weniger
REAKTION = re.compile(r"^(reaction|emoji)")
# 1.2.6 (24.12.: Ränge fehlten beim Bruder): ein versehentlicher Klick hierauf richtet nichts an – fast jeder Name galt
# sonst als „nicht frei“, weil in der Nähe eine Antwort, eine @Erwähnung oder ein Rollen-Symbol stand
HARMLOS = re.compile(r"^(username|mention|repliedTextPreview|repliedMessageClickableSpine|clanTagChiplet|chipletContainer|avatar)")
# 1.3.7 (26.12.: ein Smiley und eine Spiele-Karte neben jedem Namen, der Rang kam nie): Steht der Chat ein Stück weiter
# oben, schiebt ihn keine neue Nachricht mehr hoch. Dann reicht weniger Abstand, und Smileys stören nicht.
FEST_ABSTAND = 70
FEST_REAKTION = 40
FEST_AB = 120                                # px über dem Ende
SMILEY = re.compile(r"^emoji")
AELTER_SEITEN = 8                            # so oft höchstens ältere Nachrichten nachladen, um jemanden zu finden
AELTER_WARTEN = 2500                         # ms je Seite
PROFIL_MAX = 3000                            # ms: so lange auf Profil und Rollen warten
# Bildlauf senkrecht: Stand in %, sichtbarer Anteil in %, scrollbar? (1.1.76: vorher 30053 = waagerecht, immer -1)
SCROLL_PROZENT, SCROLL_SICHT, SCROLL_V = 30055, 30056, 30058
LAGE_NACHLAUF = 400                          # ms: so lange hinkt die gemeldete Lage dem Bild höchstens hinterher
HINROLLEN_ROLLEN, HINROLLEN_FOTOS = 2, 2         # so oft je Versuch höchstens
HINROLLEN_PAUSE = 600                        # ms zwischen zwei Fotos
HINROLLEN_MAX = 2500                         # ms: so lange darf ein Bild brauchen, bis es in Sicht und geladen ist
M_INVOKE, M_SCROLL, M_SCROLLITEM = 10000, 10004, 10017            # Muster: Klicken, Bildlauf
UNTEN_AB = 99.5                              # ab hier gilt die Liste als „ganz unten“
# Discord unten: „Du liest ältere Nachrichten · Zu neuen Nachrichten springen“ / „Jump To Present“
SPRUNG = re.compile(r"neuen\s+nachrichten\s+springen|gegenwart\s+springen|jump\s+to\s+present", re.IGNORECASE)
ANTWORT_KNOPF = re.compile(r"^\s*(antworten|reply)\s*$", re.IGNORECASE)
# Leiste über dem Eingabefeld, sobald man antwortet: „Antwort an Max“ / „Replying to Max“ (+ Knopf zum Abbrechen)
ANTWORT_LEISTE = re.compile(r"^\s*(antwort(en|est|et)?\s+(an|auf)\b|du\s+antwortest\b|replying\s+to\b)"
                            r"|^\s*(antwort(en)?\s+abbrechen|cancel\s+reply)\s*$", re.IGNORECASE)
ANTWORT_KLASSE = re.compile(r"replyBar", re.IGNORECASE)   # Discords Leiste „Antwort an …“ über dem Feld
ANHANG_KLASSE = re.compile(r"(?:^|\s)upload_")
ANHANG_WEG = re.compile(r"^\s*(anhang entfernen|remove attachment)\s*$", re.IGNORECASE)
BEANTWORTET = re.compile(r"(?:^|\s)replying")   # Klasse der Nachricht, auf die gerade geantwortet wird
ANTWORT_MAX = 900                            # so lange darf Discord bis zur Antwort-Leiste brauchen
ANTWORTEN_MAX = 2500                     # danach kein weiterer Versuch über das Menü
STILL_TAKT, STILL_MAX = 60, 1500    # ms: Lage zweimal gleich = steht; länger warten wir nicht
# „(Bearbeitet)“ / „(edited)“ am Ende, dahinter Discords versteckter Datums-Tooltip (enthält eine Ziffer)
BEARBEITET = re.compile(r"\s*\((bearbeitet|edited)\)[ \t]*(?:[^\n]*\d[^\n]*)?\s*$", re.IGNORECASE)


def _anfrage(uia, baum: bool):
    cr = uia.CreateCacheRequest()
    for p in (NAME, AUTO_ID, TYP, WERT):
        cr.AddProperty(p)
    if baum:
        cr.AddProperty(KLASSE)                           # 1.2.3: „isSending_…“ = noch nicht im Kanal
        cr.TreeScope = 7                                 # Element + ganzer Unterbaum
        cr.TreeFilter = uia.RawViewCondition
    return cr


class Knoten:
    __slots__ = ("typ", "name", "aid", "wert", "kinder", "klasse")

    def __init__(self, typ, name, aid, wert, kinder, klasse=""):
        self.klasse = klasse or ""
        self.typ, self.name, self.aid, self.wert, self.kinder = typ, name or "", aid or "", wert or "", kinder

    def alle(self):
        yield self
        for k in self.kinder:
            yield from k.alle()

    def finde(self, praefix: str):
        return next((k for k in self.alle() if k.aid.startswith(praefix)), None)


def _knoten(e) -> Knoten:
    kids = e.GetCachedChildren()
    kinder = [_knoten(kids.GetElement(i)) for i in range(kids.Length)] if kids else []
    wert = e.GetCachedPropertyValue(WERT)
    klasse = e.GetCachedPropertyValue(KLASSE)
    return Knoten(e.CachedControlType, e.CachedName, e.CachedAutomationId, wert if isinstance(wert, str) else "", kinder,
                  klasse if isinstance(klasse, str) else "")


def name_fest(name: str) -> str:
    """Leerzeichen im Namen einer Erwähnung -> geschützte (U+00A0). So bleibt „@Night Rider“ überall ein Wort: im Text steht
    sonst nicht mehr, wo der Name aufhört. Discord liefert ihn als ein Stück, hier geht das noch sicher (1.9.4)."""
    return "\u00a0".join(name.split())


def _text(k: Knoten) -> str:
    """Sichtbarer Text eines Teilbaums: Text, Knöpfe (@Erwähnungen), Links und Emoji-Bilder in Reihenfolge."""
    if k.typ == T_KNOPF and k.name and len(k.kinder) == 1 and k.kinder[0].typ == T_BILD and k.kinder[0].name == k.name:
        return _text(k.kinder[0])                # Emoji-Knopf (Discord: Knopf mit dem Emoji-Bild darin)
    if k.typ in (T_TEXT, T_KNOPF, T_LINK) and k.name:
        return name_fest(k.name) if k.typ == T_KNOPF and k.name.startswith("@") else k.name
    if k.typ == T_BILD:
        if not 0 < len(k.name) <= 40:
            return ""
        if len(k.name) > 2 and k.name[0] == ":" and k.name[-1] == ":":
            # Server-Emoji (Bild): Name bleibt „:name:“ – das Overlay zeichnet das abfotografierte Bild (Wunsch 20.12.)
            # oder, solange es keins gibt, ein passendes echtes Smiley (Wunsch 18.12.)
            return k.name if emojis.MUSTER.fullmatch(k.name) else smileys.smiley(k.name)
        return k.name
    return "".join(_text(c) for c in k.kinder)


def _zeit(t: str) -> str:
    m = ZEIT.search(t or "")
    if not m:
        return (t or "").strip()
    h, mi, ampm = int(m.group(1)), m.group(2), (m.group(3) or "").lower()
    if ampm == "pm" and h < 12:
        h += 12
    elif ampm == "am" and h == 12:
        h = 0
    return f"{h:02d}:{mi}"


# Beschriftung einer Nachricht: „Name[ Server-Tag: X][Rollenicon, …] , Text , 21:48“
_LABEL_REST = re.compile(r"\s*(?:Server[- ]Tag:|Rollenicon|Role icon)|\s+(?:antwortet|replied to|replying to)\s", re.IGNORECASE)


def _label_autor(label: str) -> str:
    """Name vorne aus Discords Beschriftung einer Nachricht (für Folge-Nachrichten ohne eigenen Namen)."""
    kopf = (label or "").split(" , ", 1)[0]
    return _LABEL_REST.split(kopf, 1)[0].strip()


# Neue Einladungskarte (18.12.): „Spieleinladung“ + Spielname + Laufzeit + „17/32 Spieler“ – im Browser ohne
# „Beitreten“-Knopf in den Bedienungshilfen. Live ausgelesen 19.12., drei Zustände plus „lädt“:
#   offen      – „4/32 Spieler“ steht da (Discord zeigt „Beitreten“)
#   beendet    – „Spiel ist beendet. Neues Spiel starten?“ (Discord zeigt „Spiel starten“) – Lobby ist weg
#   abgelaufen – „Diese Einladung ist abgelaufen“
#   lädt       – nichts davon (noch): Discord füllt die Karte erst nach ein paar Sekunden (frisch gestarteter
#                Browser, gerade nachgeladene ältere Nachrichten). Bis 19.12. galt das fälschlich als „abgelaufen“.
SPIELEINLADUNG = {"spieleinladung", "gameinvite", "gameinvitation", "activityinvite", "einladungzumspiel"}
SPIELER_ZAHL = re.compile(r"\d+\s*/\s*\d+")
ABGELAUFEN = re.compile(r"abgelaufen|expired", re.IGNORECASE)
BEENDET = re.compile(r"beendet|neues\s+spiel\s+starten|ended|start\s+a\s+new|no\s+longer|vorbei", re.IGNORECASE)


# 1.1.30 (21.12.: Spotify-„Mithören“ wurde als GTA-Einladung geklickt): Karten mit eigenem „Beitreten“, die
# keine Spiel-Einladung sind – Spotify, Musik/Video gemeinsam, Aktivitäten. Solche zählen nie als Einladung.
FREMD = re.compile(r"spotify|mith[öo]ren|listen\s*along|zuh[öo]rer|listener|youtube|gemeinsam\s+(?:ansehen|anschauen)"
                   r"|watch\s+together|crunchyroll|twitch", re.IGNORECASE)


def fremde_karte(zubehoer: Knoten) -> bool:
    """True, wenn die angehängte Karte eine fremde Einladung ist (Spotify o. Ä.), keine GTA-Einladung."""
    return any(FREMD.search(k.name) for k in zubehoer.alle() if k.name)


def _spieleinladung(zubehoer: Knoten) -> tuple:
    """-> (art, spieler) für die neue Karte, sonst ("", ""). art: beitreten / beendet / abgelaufen / laedt."""
    namen = [k.name for k in zubehoer.alle() if k.typ == T_TEXT and k.name]
    if not any(re.sub(r"[^a-zäöü]", "", n.lower()) in SPIELEINLADUNG for n in namen):
        return "", ""
    if any(ABGELAUFEN.search(n) for n in namen):
        return "abgelaufen", ""
    if any(BEENDET.search(n) for n in namen):
        return "beendet", ""
    spieler = next((n for n in namen if SPIELER_ZAHL.match(n)), "")
    return ("beitreten", spieler) if spieler else ("laedt", "")


def nachricht(li: Knoten, knopf_arten: dict, texte: dict, vorher: str = "", bots=()) -> dict:
    """Ein Eintrag „chat-messages-…“ -> {"id","autor","zeit","text":[…],"antwort"[,"folge"]}.
    vorher = Autor der Nachricht davor: Schreibt jemand mehrmals hintereinander, zeigt Discord den Namen nur über
    der ersten – die folgenden bekommen ihn von dort („folge“: True)."""
    m = NACHRICHT_ID.match(li.aid)
    antwort_k = li.finde("message-reply-context-")
    antwort, zitat_id = _zitat(antwort_k) if antwort_k else ("", "")
    inhalt = next((k for k in li.alle() if k.aid.startswith("message-content-")
                   and not (antwort_k and any(k is x for x in antwort_k.alle()))), None)
    autor_k, zubehoer = li.finde("message-username-"), li.finde("message-accessories-")
    autor, folge = _autor(li, autor_k, vorher, bool(inhalt or zubehoer))
    text, bearbeitet = _inhalt_text(inhalt) if inhalt else ([], False)
    fremd = bool(zubehoer and fremde_karte(zubehoer))    # 1.1.30: Spotify & Co. – keine Einladung, nur Anhang
    if zubehoer:
        einladung = "" if fremd else _einladung_zeile(zubehoer, knopf_arten, texte)
        if einladung or not text:
            text.append(einladung or texte["anhang"])
    if not text and not autor and not antwort:
        artikel = li.kinder[0] if li.kinder else li
        if artikel.name:
            text.append(artikel.name)
    zeit_k = li.finde("message-timestamp-")
    erg = {"id": m.group(2) if m else li.aid, "kanal_id": m.group(1) if m else "", "autor": autor,
           "zeit": _zeit(_text(zeit_k)) if zeit_k else "", "text": text, "antwort": antwort}
    if zitat_id.isdigit():
        erg["antwort_id"] = zitat_id                     # 1.3.14: dieselben Smileys wie in der zitierten Nachricht
    if folge:
        erg["folge"] = True
    if inhalt and UNTERWEGS.search(inhalt.klasse):
        erg["unterwegs"] = True                          # 1.2.3: Discord schickt sie noch (vorläufige Nummer) oder es ging schief
    if fremd:
        erg["fremd"] = True                              # fertig geladen, nicht darauf warten
    if bearbeitet:
        erg["bearbeitet"] = True
    if zubehoer:
        _anhang_dazu(erg, zubehoer, fremd, texte["anhang"], ist_bot(autor_k) if autor_k else autor in bots)
    # 1.1.81: Bot-Aushänge erkennen (botfilter entscheidet, was der Chat davon nicht zeigt)
    if zubehoer or inhalt:
        karte = [k.name for k in zubehoer.alle() if k.typ == T_TEXT and k.name] if zubehoer else []
        if botfilter.ist_sitzung(karte):
            erg["sitzung"] = True
        elif autor_k and ist_bot(autor_k):
            abdruck = botfilter.abdruck(karte + text)
            if abdruck and not any(z.startswith("🎮") for z in text):
                erg["aushang"] = abdruck
    return erg


def _anhang_dazu(erg: dict, zubehoer: Knoten, fremd: bool, anhang: str, bot: bool) -> None:
    """Was unter dem Text hängt: Bilder (Wunsch 20.12., das Foto davon zeigt das Overlay), GIF, Link oder die Karte eines Bots"""
    text = erg["text"]
    bilder = sum(1 for k in zubehoer.alle() if k.typ == T_BILD and k.name in BILD_NAMEN)
    art = "link" if fremd else anhang_art(zubehoer)
    if art == "gif" and anhang not in text and not bilder:
        text.append(anhang)                              # Text und GIF: das GIF nicht verschweigen
    if anhang in text and art:
        erg["art"] = art
    if text != [anhang]:                                 # mit eigenem Text: nur die Bilder zählen
        if bilder:
            erg["bilder"] = bilder
        return
    # 28.12.: auch mit Bild darin (z. B. Foto rechts neben dem Text) – sonst kam nur das kleine Foto ohne den Kasten
    bot_karte = not fremd and bot \
        and sum(1 for k in zubehoer.alle() if k.typ == T_TEXT and re.search(r"[^\W\d]", k.name)) >= 2    # Zahlen: Reaktionen
    # 1.1.55 (Wunsch 21.12.): Karte eines Bots ohne eigenen Text (z. B. „✅ 2 commendations sent“) – statt „📎 Anhang“ die
    # ganze Karte abfotografieren und als Bild zeigen. Nur mit Inhalt (≥ 2 Texte), nie bei einer GTA-Einladung (die hat
    # schon ihre Zeile bekommen) – so wird keine halb geladene Karte zum Bild.
    if bilder and not bot_karte:
        erg["bilder"] = bilder
    elif bot_karte or erg.get("art") in (None, "link") and sum(1 for k in zubehoer.alle() if k.typ == T_TEXT and k.name) >= 2:
        erg["bilder"], erg["karte"] = 1, True
        erg.pop("art", None)                             # es ist die ganze Karte, nicht nur ihr Bild
        if bilder:
            erg["karte_bild"] = True
    elif not fremd and not erg.get("art"):
        erg["leer"] = True                               # 1.1.105: Discord hat (noch) nicht gesagt, was angehängt ist


def _zitat(k: Knoten) -> tuple:
    """Zeile über einer Antwort -> („@Name Text“, Nummer der zitierten Nachricht)"""
    wer = next((x.name for x in k.alle() if x.typ == T_KNOPF and x.name.startswith("@")), "")
    was = k.finde("message-content-")
    t = (name_fest(wer) + " " + (BEARBEITET.sub("", _text(was)) if was else "")).strip()
    return ANTWORT_ANHANG.sub("🖼 …", t), was.aid.rsplit("-", 1)[-1] if was else ""      # „Klicken, um Anhang anzusehen“


NAME_MAX = 32                            # länger darf ein Anzeigename in Discord nicht sein


def name_sauber(name: str) -> str:
    """Nur der Name: ohne Umbrüche und ohne das, was Discord dahinter vorliest (Server-Tag, Rollen, Text). "" = kein Name."""
    name = _LABEL_REST.split(" ".join((name or "").split()), 1)[0].strip()
    if len(name) > NAME_MAX:
        name = name.split(", ", 1)[0].strip()
    return name if len(name) <= NAME_MAX else ""


def _autor(li: Knoten, autor_k, vorher: str, hat_inhalt: bool) -> tuple:
    """(Name, gehört zur Nachricht davor)"""
    if autor_k:
        knopf = next((k.name for k in autor_k.alle() if k.typ == T_KNOPF and k.name), "")
        return name_sauber(knopf) or name_sauber(_text(autor_k)), False
    label = li.kinder[0].name if hat_inhalt and li.kinder else ""
    if vorher and label.startswith(vorher):
        return vorher, True
    autor = name_sauber(_label_autor(label)) if label else ""
    return autor, bool(autor)


def _inhalt_text(k: Knoten) -> tuple:
    """(Zeilen, bearbeitet). Wunsch 20.12.: Discord hängt „(Bearbeitet)“ / „(edited)“ an – samt verstecktem Datum („Sonntag,
    20. Dezember 2026 um 01:13“) dahinter. Beides raus aus dem Text; das Overlay setzt „(bearbeitet)“ eigen ab."""
    roh, n = BEARBEITET.subn("", _text(k))
    return [z.strip() for z in roh.split("\n") if z.strip()], bool(n)


def _einladung_zeile(zubehoer: Knoten, knopf_arten: dict, texte: dict) -> str:
    """„🎮 GTA-Einladung – beitreten · 4/32“ oder "" (keine Einladung)"""
    art, spieler = next((knopf_arten[n] for k in zubehoer.alle() if k.typ == T_KNOPF
                         if (n := re.sub(r"[^a-zäöü]", "", k.name.lower())) in knopf_arten), ""), ""
    if not art:
        art, spieler = _spieleinladung(zubehoer)
    if not art:
        return ""
    spieler = spieler or next((k.name for k in zubehoer.alle() if k.typ == T_TEXT and re.fullmatch(r"\d+/\d+.*", k.name)), "")
    return texte[art] + (f" · {spieler}" if spieler else "")


KARTE_WARTEN = 2500                          # ms: so lange darf ein Bild in einer Bot-Karte noch nachkommen
BILD_NAMEN = {"Bild", "Image", "Afbeelding", "Imagen", "Immagine"}
GRAU_SICHER = 4                              # so oft ohne Farbe gemessen = wirklich keine (nach dem Laden ist jeder kurz grau)
GIF_NAME = "GIF"                             # heißt in jeder Sprache so


VIDEO = re.compile(r"\.(mp4|mov|webm|mkv|avi)\b|\bvideo", re.IGNORECASE)
TON = re.compile(r"\.(mp3|ogg|wav|m4a|flac)\b|sprachnachricht|voice message", re.IGNORECASE)
DATEIGROESSE = re.compile(r"^\s*\d+([.,]\d+)?\s*(bytes?|[KMG]i?B)\s*$", re.IGNORECASE)
STICKER = re.compile(r"^\s*sticker\b", re.IGNORECASE)
ANTWORT_ANHANG = re.compile(r"\b(klick|click)\w*\b.*\b(anhang|anhänge|attachments?)\b.*", re.IGNORECASE)


def ist_bot(kopf: Knoten) -> bool:
    """Trägt der Name im Kopf der Nachricht Discords Schild „APP“?"""
    return any(k.typ == T_BILD and "," not in k.name and botfilter.APP.search(k.name) for k in kopf.alle())


def _ist_gif(k: Knoten) -> bool:
    """GIFs aus Discords Auswahl sind ein kleines Video – kein „Bild“, sondern ein Knopf „GIF“ mit einer Gruppe „GIF“
    darin. 1.2.0 (Wunsch 24.12.): kein Foto mehr davon – ein Standbild sieht nur komisch aus."""
    return any(x.name == GIF_NAME and x.typ in (T_KNOPF, T_GRUPPE) for x in k.alle())


def anhang_art(zubehoer: Knoten) -> str:
    """Was hängt an der Nachricht? gif / sticker / bild / ton / video / datei – „“ = nicht zu erkennen."""
    if _ist_gif(zubehoer):
        return "gif"
    alle = [k for k in zubehoer.alle() if k.name]
    if any(STICKER.search(k.name) for k in alle if k.typ in (T_BILD, T_KNOPF, T_GRUPPE)):
        return "sticker"
    if any(k.typ == T_BILD and k.name in BILD_NAMEN for k in alle):
        return "bild"
    # nur Beschriftungen von Bedienteilen und Dateinamen, keine Sätze aus einer Karte
    kurz = [k.name for k in alle if len(k.name) < 80]
    for art, muster in (("ton", TON), ("video", VIDEO), ("datei", DATEIGROESSE)):
        if any(muster.search(n) for n in kurz):
            return art
    return ""


def _rand_weg(bgra, rand: int = 6):
    """1.1.55: leeren Hintergrund rechts und unten abschneiden (Farbe wie in der Ecke unten rechts)."""
    import numpy as np
    b = bgra[:, :, :3].astype(np.int16)
    hg = b[-2, -2]
    anders = (np.abs(b - hg).max(axis=2) > 18)
    sp = np.where(anders.any(axis=0))[0]
    ze = np.where(anders.any(axis=1))[0]
    if not len(sp) or not len(ze):
        return bgra
    return bgra[:min(bgra.shape[0], ze[-1] + 1 + rand), :min(bgra.shape[1], sp[-1] + 1 + rand)]


NUR_DU = re.compile(r"nur du sehen|only you can see|nachricht verwerfen|dismiss message", re.I)


T_FARBE = 40008                              # UIA-Textattribut Vordergrundfarbe (0x00BBGGRR)
M_TEXT = 10014


def _hex(c: int) -> str:
    return f"{c & 0xFF:02X}{(c >> 8) & 0xFF:02X}{(c >> 16) & 0xFF:02X}"


def bunt(farbe: str) -> bool:
    """Echte Rollenfarbe? Discords Standardname ist grau-weiß (#DCDCDF / #F2F3F5) – das zählt nicht."""
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", farbe or ""):
        return False
    k = [int(farbe[i:i + 2], 16) for i in (0, 2, 4)]
    return max(k) - min(k) >= 40


def _name_knopf(e):
    """Im gecachten Eintrag: der Knopf mit dem Namen im Kopf („message-username-…“ -> erstes Kind Knopf)."""
    stapel = [e]
    while stapel:
        x = stapel.pop()
        if (x.CachedAutomationId or "").startswith("message-username-"):
            ch = x.GetCachedChildren()
            for i in range(ch.Length if ch else 0):
                c = ch.GetElement(i)
                if c.CachedControlType == T_KNOPF and c.CachedName:
                    return c
            return None
        ch = x.GetCachedChildren()
        for i in range(ch.Length if ch else 0):
            stapel.append(ch.GetElement(i))
    return None


def _farbe_nah(a: str, b: str, grenze: int) -> bool:
    if not a or not b:
        return a == b
    return max(abs(int(a[i:i + 2], 16) - int(b[i:i + 2], 16)) for i in (0, 2, 4)) <= grenze


def pixel_farbe(bgra, x0: int, y0: int, x1: int, y1: int):
    """Mittlere kräftige Farbe der Schrift im Rechteck (Nitro-Namen mit Farbverlauf). None = nicht im Bild,
    "" = keine (grau/weiß)."""
    import numpy as np
    hh, ww = bgra.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(ww, x1), min(hh, y1)
    if x1 - x0 < 6 or y1 - y0 < 6:
        return None
    feld = bgra[y0:y1, x0:x1, :3].astype(int)
    satt = feld.max(axis=2) - feld.min(axis=2) >= 40
    if (satt.mean(axis=1) > 0.85).any():         # 1.2.2 (24.12.: Name blau): Discords Balken „7 neue Nachrichten“ liegt drüber
        return None
    z = feld.reshape(-1, 3)
    hell_ = z[z.max(axis=1) > 100]
    if len(hell_) < 12:
        return None
    bunt_ = hell_[(hell_.max(axis=1) - hell_.min(axis=1)) >= 50]
    if len(bunt_) < max(8, len(hell_) * 0.25):
        return ""
    b, g, r_ = (int(v) for v in bunt_.mean(axis=0))
    return f"{r_:02X}{g:02X}{b:02X}"


SMILEY_BREITE = 22           # px im unsichtbaren Browser (immer 100 %): ein Smiley im Namen
VERLAUF_TEILE = 6
FARBE_VERSUCHE = 4           # so viele Nachrichten je Person ansehen, bis ihr Name im Bild steht


def _namensteil(name: str, x0: int, x1: int) -> tuple:
    """Der Teil des Namens ohne Smileys (deren Farben gehören nicht dazu) -> (x0, x1)."""
    import unicodedata
    z = ["s" if unicodedata.category(c) == "So" else "t" for c in name.strip() if unicodedata.category(c) not in ("Cf", "Mn")]
    if "t" not in z:
        return x0, x0
    vorn, hinten = z.index("t"), z[::-1].index("t")
    x0, x1 = x0 + vorn * SMILEY_BREITE, x1 - hinten * SMILEY_BREITE
    z = z[vorn:len(z) - hinten]
    if "s" in z:                                 # Smiley mittendrin: nur das Stück davor
        x1 = x0 + (x1 - x0) * z.index("s") // len(z)
    return x0, x1


def farbverlauf(bgra, x0: int, y0: int, x1: int, y1: int) -> tuple:
    """Die Farben eines Namens mit Farbverlauf, gleichmäßig von links nach rechts – () = einfarbig."""
    import numpy as np
    b = (x1 - x0) / VERLAUF_TEILE
    if b < 3 or x0 < 0 or y0 < 0:
        return ()
    erg = []
    for i in range(VERLAUF_TEILE):
        z = bgra[y0:y1, round(x0 + i * b):round(x0 + (i + 1) * b), :3].reshape(-1, 3).astype(int)
        if not len(z):
            return ()
        satt = z.max(axis=1) - z.min(axis=1)
        gut = z[(satt >= 50) & (z.max(axis=1) > 100) & (satt >= 0.8 * satt.max())]     # ohne die weichen Ränder der Schrift
        erg.append(tuple(int(v) for v in np.median(gut, axis=0)[::-1]) if len(gut) >= 2 else None)
    da = [i for i, f in enumerate(erg) if f]
    if len(da) < 4:
        return ()
    erg = [erg[min(da, key=lambda j: abs(j - i))] for i in range(VERLAUF_TEILE)]       # Lücke (z. B. „_“): Nachbar
    if max(abs(a - c) for f in erg for g in erg for a, c in zip(f, g)) <= 48:
        return ()
    return tuple("%02X%02X%02X" % f for f in erg)


class Leser:
    """Merkt sich Dokument, Nachrichtenliste und Eingabefeld eines Fensters (Suchen kostet, Nachlesen kaum)."""

    def __init__(self):
        self.h = 0
        self.doc = self.liste = self.feld = self.scroller = None
        self.tp = None
        self.farben = {}                         # Name -> Rollenfarbe "RRGGBB" ("" = keine)
        self.verlaeufe = {}                      # Name -> Farben seines Verlaufs von links nach rechts
        self.farb_proben = {}                    # Name -> letzte Messungen aus dem Bild (die Mehrheit gilt)
        self.farbe_um = {}                       # Name -> (Zahl, Zeitpunkt) der ungenauen Lesungen; None = steht fest
        self.ich = ""                            # eigener Discord-Name (Benutzerbereich unten links)
        self.emoji_zuletzt = -10 ** 9            # wann zuletzt Server-Smileys abfotografiert wurden
        self.anhang_zuletzt = -10 ** 9           # wann zuletzt Bilder in Nachrichten abfotografiert wurden
        self.anhang_neu = set()                  # Bild gerade erst entdeckt: erst die Nachricht zeigen, dann hinrollen
        self.eilig = lambda: False               # True = gerade wird geschrieben oder gesendet: nur lesen, keine Fotos
        self.zuord_versuche = {}                 # Nachrichten-ID -> so oft schon nach ihren Smileys gesehen
        self.bots = set()                        # Namen mit Schild „APP“
        self.foto_fertig = {}                    # Nachricht -> (Zahl ihrer Bilder beim Foto, ganze Karte?)
        self.karte_seit = {}                     # Nachricht -> wann zuerst als Karte gelesen
        self.karte_ohne = set()                  # Karten, deren Foto entstand, bevor ihr Bild da war -> dann nochmal
        self.letzte = ""                         # Kennung der untersten Nachricht beim letzten Lesen
        self.rollen_erlaubt = lambda: not gezeigt   # darf fürs Foto gerade gerollt werden? (channel.py setzt mehr)

    def _suchen(self, uia, root) -> None:
        cr = _anfrage(uia, False)
        self.doc = root.FindFirstBuildCache(4, uia.CreatePropertyCondition(TYP, T_DOKUMENT), cr)
        self.liste = self.feld = self.scroller = self.tp = None
        listen = root.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_LISTE), cr)
        for i in range(listen.Length if listen else 0):
            e = listen.GetElement(i)
            if LISTE.match(e.CachedName or ""):
                self.liste = e
                break
        felder = root.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_EDIT), cr)
        for i in range(felder.Length if felder else 0):
            e = felder.GetElement(i)
            if EINGABE.match(e.CachedName or ""):
                self.feld = e
                break
        if not self.ich:
            self.ich = self._ich_lesen(uia, root)

    @staticmethod
    def _ich_lesen(uia, root) -> str:
        """Eigener Discord-Name aus dem Benutzerbereich unten links (Klasse „accountPopoutButtonWrapper_…“,
        sprachunabhängig) – für den Chat-Ton bei @Erwähnung / Antwort an dich (Wunsch 20.12.)."""
        try:
            cr = uia.CreateCacheRequest()
            for p in (NAME, TYP, KLASSE):
                cr.AddProperty(p)
            gruppen = root.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, 50026), cr)
            for i in range(gruppen.Length if gruppen else 0):
                g = gruppen.GetElement(i)
                if not str(g.GetCachedPropertyValue(KLASSE) or "").startswith("accountPopoutButtonWrapper"):
                    continue
                texte = g.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_TEXT), _anfrage(uia, False))
                for j in range(texte.Length if texte else 0):
                    n = (texte.GetElement(j).CachedName or "").strip()
                    if n:
                        return n
        except (OSError, COMError, AttributeError, ValueError):
            pass
        return ""

    def _letzte_kennung(self) -> str:
        """Kennung der untersten Nachricht (~1 ms, das ganze Lesen dauert ~25 ms)."""
        lauf, cr = _automation().RawViewWalker, _anfrage(_automation(), False)
        e = lauf.GetLastChildElementBuildCache(self.liste, cr)
        for _ in range(4):                               # unter der letzten Nachricht steht manchmal noch ein Abstand
            if not e:
                break
            if NACHRICHT_ID.match(e.CachedAutomationId or ""):
                return e.CachedAutomationId
            e = lauf.GetPreviousSiblingElementBuildCache(e, cr)
        return ""

    def neues(self) -> bool:
        """1.7.0: Steht unten eine andere Nachricht als beim letzten Lesen? Im Zweifel nein, dann kommt das normale Lesen."""
        if self.liste is None:
            return False
        try:
            k = self._letzte_kennung()
        except (OSError, COMError, AttributeError, ValueError):
            return False
        return bool(k) and k != self.letzte

    def lesen(self, h, knopf_arten: dict, texte: dict, max_n: int = 40):
        """-> {"url","kanal","kanal_id","feld_frei","feld_text","nachrichten"} oder None (kein Baum / Fehler)."""
        uia = _automation()
        for versuch in range(2):
            try:
                if h != self.h or self.doc is None or versuch:
                    self.h = h
                    self._suchen(uia, uia.ElementFromHandle(h))
                if self.doc is None:
                    return None
                u = self.doc.GetCurrentPropertyValue(WERT) or ""
                erg = {"url": u if isinstance(u, str) else "", "kanal": "", "kanal_id": kanal_id(u if isinstance(u, str) else ""),
                       "feld_frei": None, "feld_text": "", "nachrichten": [], "liste": self.liste is not None}
                if self.liste is not None:
                    name = self.liste.GetCurrentPropertyValue(NAME) or ""
                    mk = LISTE.match(name)
                    if not mk:
                        raise LookupError("Liste geändert")
                    erg["kanal"] = mk.group(1).strip().strip('"#')
                    kids = self.liste.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, True))
                    n = kids.Length if kids else 0
                    vorher, ohne_farbe = "", []
                    for i in range(max(0, n - max_n - 5), n):
                        el = kids.GetElement(i)
                        k = _knoten(el)
                        if NACHRICHT_ID.match(k.aid):
                            m = nachricht(k, knopf_arten, texte, vorher, self.bots)
                            erg["nachrichten"].append(m)
                            vorher = m["autor"] or vorher
                            if m["autor"] and not m.get("folge") and m["autor"] not in self.bots \
                                    and any(ist_bot(x) for x in k.alle() if x.aid.startswith("message-username-")):
                                self.bots.add(m["autor"])
                            if m["autor"] and not m.get("folge") and self._farbe_faellig(m["autor"]):
                                ohne_farbe.append((el, m["autor"]))
                    erg["nachrichten"] = erg["nachrichten"][-max_n:]
                    self.letzte = self._letzte_kennung()
                    botfilter.markieren(erg["nachrichten"])
                    if not self.eilig():                 # 1.3.15: Fotos halten den Browser fest, das Senden müsste warten
                        if ohne_farbe:
                            self._farben_lesen(h, ohne_farbe)
                        self._smileys_pruefen(uia, h, erg["nachrichten"])
                        self._anhaenge_pruefen(uia, h, erg["nachrichten"])
                        self._gifs_pruefen(uia, h, erg["nachrichten"])
                    erg["farben"], erg["verlaeufe"] = dict(self.farben), dict(self.verlaeufe)
                    erg["grau"] = {a for a, p in self.farb_proben.items() if len(p) >= GRAU_SICHER and not any(p)
                                   and not self.farben.get(a) and a not in self.bots}
                    erg["ich"] = self.ich
                elif "/channels/" in erg["url"] and versuch == 0:
                    raise LookupError("Liste fehlt")           # vielleicht neu gezeichnet – einmal neu suchen
                if self.feld is not None:
                    t = self.feld.GetCurrentPropertyValue(WERT) or ""
                    t = t if isinstance(t, str) else ""
                    erg["feld_text"] = t.strip(LEER)
                    erg["feld_frei"] = not erg["feld_text"]
                    if not erg["kanal"]:
                        me = EINGABE.match(self.feld.GetCurrentPropertyValue(NAME) or "")
                        erg["kanal"] = me.group(1).strip().strip('"#') if me else ""
                return erg
            except (OSError, COMError, LookupError, AttributeError, ValueError):
                self.doc = None
                if versuch:
                    return None
        return None

    # --- Server-Smileys abfotografieren (Wunsch 20.12.) -----------------------------------------------------------
    def _smileys_pruefen(self, uia, h, nachrichten) -> None:
        """Gibt es in den Nachrichten Server-Smileys ohne (großes) Foto? Dann höchstens alle 3 s einmal die Bilder der
        Liste durchgehen und die sichtbaren abfotografieren – jedes Smiley nur einmal (größer ersetzt kleiner)."""
        if not emojis.an() or clock.jetzt() - self.emoji_zuletzt < 1500:
            return
        self._smileys_schaerfen()
        try:
            self._smileys_zuordnen(uia, h, nachrichten)
        except (OSError, COMError, AttributeError, ValueError) as e:
            protokoll(f"Smileys: Vergleich ging nicht ({e!r})")
        namen = {m for n in nachrichten for z in (n.get("text") or []) for m in emojis.MUSTER.findall(z)}
        if not any(emojis.sichere_groesse(x) < 40 and emojis.braucht(x, 40) for x in namen):
            return
        self.emoji_zuletzt = clock.jetzt()
        try:
            self._smileys_fotografieren(uia, h, namen)
        except (OSError, COMError, AttributeError, ValueError) as e:
            protokoll(f"Smileys: Foto ging nicht ({e!r})")

    def _smileys_zuordnen(self, uia, h, nachrichten) -> None:
        """1.3.14: Zeigt das Smiley dieser Nachricht wirklich das Bild, das der Hub unter dem Namen kennt? Einmal je
        Nachricht nachsehen – nur, was gerade ganz im Bild steht, ohne zu rollen; ein Foto für alle zusammen."""
        from Lib import vision
        offen = []
        for n in reversed(nachrichten[-25:]):
            nid = n.get("id", "")
            if not nid.isdigit() or n.get("weg") or self.zuord_versuche.get(nid, 0) >= 4:
                continue
            namen = {m for z in (n.get("text") or []) for m in emojis.MUSTER.findall(z)
                     if emojis.zeigbar(m) and not emojis.zugeordnet(nid, m)}
            if namen:
                offen.append((nid, namen))
        if not offen:
            return
        self.emoji_zuletzt = clock.jetzt()
        if len(self.zuord_versuche) > 500:
            self.zuord_versuche.clear()

        def lage(e):
            r = e.CurrentBoundingRectangle
            k = min(r.right - r.left, r.bottom - r.top)
            return r.left, r.top, k, k
        lr, da = self._sichtbar(uia), []
        for nid, namen in offen[:5]:
            self.zuord_versuche[nid] = self.zuord_versuche.get(nid, 0) + 1
            inhalt = self.liste.FindFirst(4, uia.CreatePropertyCondition(AUTO_ID, "message-content-" + nid))
            bilder = inhalt.FindAll(4, uia.CreatePropertyCondition(TYP, T_BILD)) if inhalt else None
            for i in range(bilder.Length if bilder else 0):
                e = bilder.GetElement(i)
                name = e.CurrentName or ""
                if name in namen and "emoji" in (e.CurrentClassName or "").split():
                    f = lage(e)
                    if f[2] >= 12 and self._ganz_da(f, lr):
                        namen.discard(name)
                        da.append((nid, name, e, f))
        aufnahme = vision.fenster(h) if da else None
        if aufnahme is None:
            return
        clock.schlafen(LAGE_NACHLAUF)
        fremd = 0
        for nid, name, e, f in da:
            if lage(e) != f:
                continue
            x, y, k = f[0] - aufnahme.x, f[1] - aufnahme.y, f[2]
            hg = emojis.hintergrund(aufnahme.bgra, x, y, x + k, y + k)
            if hg is not None:
                fremd += emojis.chat_foto(nid, name, aufnahme.bgra[y:y + k, x:x + k].copy(), hg) == "anders"
        if fremd:
            protokoll(f"Smileys: {fremd} von einem anderen Server mit gleichem Namen – im Chat steht jetzt das echte")

    # --- Bilder in Nachrichten abfotografieren (Wunsch 20.12.) -----------------------------------------------------
    def _anhaenge_pruefen(self, uia, h, nachrichten) -> None:
        """Nachrichten mit Bild ohne Foto? Höchstens alle 1,5 s die sichtbaren abfotografieren (jedes nur einmal)."""
        if not emojis.bilder_an():
            return
        # 1.1.105: dem Overlay sagen, wo noch ein Bild kommt (Ladeschnecke neben „📎 Anhang“)
        for n in nachrichten[-25:]:
            if n.get("id", "").isdigit() and not n.get("weg") and self.foto_fertig.get(n["id"]) is None:
                if n.get("bilder"):
                    if not emojis.anhang_pfade(n["id"], bool(n.get("karte")), True) and emojis.anhang_sucht(n["id"]):
                        self.anhang_neu.add(n["id"])
                elif n.get("leer"):
                    emojis.anhang_sucht(n["id"], emojis.ANHANG_LEER)
        if clock.jetzt() - self.anhang_zuletzt < 1500:
            return
        offen = [n for n in nachrichten[-25:] if n.get("bilder") and n.get("id", "").isdigit() and not n.get("weg")
                 and (n.get("karte_bild") and n["id"] in self.karte_ohne or
                      len(emojis.anhang_pfade(n["id"], bool(n.get("karte")))) < min(n["bilder"], emojis.ANHANG_PRO_NACHRICHT)
                      and self.foto_fertig.get(n["id"]) != (n["bilder"], bool(n.get("karte")))) and emojis.anhang_versuchen(n["id"])]
        # 1.1.81: Karte mit Bild darin – solange das Bild lädt, sieht sie wie eine reine Karte aus. Darum kurz warten,
        # sonst hängt es vom Moment des Lesens ab, ob die Karte oder das Bild im Chat landet.
        for n in offen:
            if n.get("karte"):
                self.karte_seit.setdefault(n["id"], clock.jetzt())
        offen = [n for n in offen if not n.get("karte") or clock.jetzt() - self.karte_seit[n["id"]] >= KARTE_WARTEN]
        if not offen:
            return
        self.anhang_zuletzt = clock.jetzt()
        try:
            self._anhaenge_fotografieren(uia, h, offen)
        except (OSError, COMError, AttributeError, ValueError) as e:
            protokoll(f"Bilder: Foto ging nicht ({e!r})")

    def _gifs_pruefen(self, uia, h, nachrichten) -> None:
        """1.3.8 (Wunsch 26.12.): bewegte GIFs. Das Video hat der Browser schon geladen, gifs.py sucht es im Hintergrund
        heraus. Hier nur: wie groß ist es (Seitenverhältnis) und – falls nicht eindeutig – ein Foto davon."""
        if not gifs.an():
            return
        alle = [n["id"] for n in nachrichten if n.get("art") == "gif" and n.get("id", "").isdigit()]
        for n in reversed(nachrichten[-25:]):            # je Durchgang eins, neueste zuerst
            if n.get("art") != "gif" or n.get("weg") or not gifs.faellig(n.get("id", "")):
                continue
            try:
                self._gif_holen(uia, h, dict(n, nur_gif=True), alle)
            except (OSError, COMError, AttributeError, ValueError) as e:
                protokoll(f"GIF: Lage nicht lesbar ({e!r})")
            return

    def _gif_holen(self, uia, h, n, alle) -> None:
        el = self.liste.FindFirst(4, uia.CreatePropertyCondition(AUTO_ID, f"chat-messages-{n.get('kanal_id', '')}-{n['id']}"))
        felder = self._felder(uia, el, n) if el else []
        if not felder:
            gifs.nicht_da(n["id"])
            return
        foto = None
        if gifs.will_foto(n["id"]) and self.rollen_erlaubt():
            from Lib import vision
            gifs.foto_gemacht(n["id"])
            if self._ganz_da(felder[0], self._sichtbar(uia)):
                aufnahme = vision.fenster(h)
                foto = self._ausschnitt(aufnahme, felder[0], False) if aufnahme else None
                if foto is not None and not self._unverrutscht(uia, el, n, felder):
                    foto = None
            else:
                try:
                    foto = self._hinrollen(uia, el, n, 0)
                finally:
                    self._rollen(100.0)
        gifs.holen(n["id"], felder[0][2] / felder[0][3], profil(), alle, foto)

    def _sichtbar(self, uia):
        """1.1.55: sichtbarer Ausschnitt der Nachrichtenliste. Die Liste selbst ist viel höher als das Fenster
        (Discord scrollt sie) – nur gegen sie geprüft, wurden halb rausgescrollte Bilder/Karten mit fotografiert."""
        lr = self.liste.CurrentBoundingRectangle
        oben, unten, links, rechts = lr.top, lr.bottom, lr.left, lr.right
        e, w = self.liste, uia.RawViewWalker
        for _ in range(8):
            e = w.GetParentElement(e)
            if not e:
                break
            r = e.CurrentBoundingRectangle
            if r.bottom - r.top <= 0:
                continue
            oben, unten = max(oben, r.top), min(unten, r.bottom)
            links, rechts = max(links, r.left), min(rechts, r.right)

        class _R:
            pass
        x = _R()
        x.top, x.bottom, x.left, x.right = oben, unten, links, rechts
        return x

    def _felder(self, uia, el, n) -> list:
        """Lage der Bilder einer Nachricht (bzw. der ganzen Bot-Karte) -> [(x, y, b, h)] in Discords Reihenfolge."""
        if n.get("nur_gif"):                             # Knopf „GIF“ um das kleine Video (nicht das Wort im Text)
            g = el.FindFirst(4, uia.CreateAndCondition(uia.CreatePropertyCondition(NAME, GIF_NAME),
                                                       uia.CreatePropertyCondition(TYP, T_KNOPF)))
            r = g.CurrentBoundingRectangle if g else None
            return [(r.left, r.top, r.right - r.left, r.bottom - r.top)] \
                if r and r.right - r.left >= 32 and r.bottom - r.top >= 32 else []
        if n.get("karte"):                               # 1.1.55: ganze Bot-Karte als ein Bild
            kr = uia.CreateCacheRequest()                # der Karten-Rahmen steht nur in der Roh-Ansicht
            kr.AddProperty(30011)
            kr.AddProperty(30001)
            kr.TreeFilter = uia.RawViewCondition
            kz = el.FindFirstBuildCache(4, uia.CreatePropertyCondition(AUTO_ID, f"message-accessories-{n['id']}"), kr)
            if not kz:
                return []
            r = kz.CachedBoundingRectangle
            unten = r.bottom
            kr2 = uia.CreateCacheRequest()               # „Diese Nachricht kannst nur du sehen · verwerfen“ nicht mit
            kr2.AddProperty(30005)
            kr2.AddProperty(30001)
            kr2.AddProperty(30003)
            kr2.TreeFilter = uia.RawViewCondition
            alle = el.FindAllBuildCache(4, uia.CreateTrueCondition(), kr2)
            for i in range(alle.Length if alle else 0):
                x = alle.GetElement(i)
                nm, xr = str(x.CachedName or ""), x.CachedBoundingRectangle
                oy = xr.top
                if len(nm) < 60 and oy > r.top + 24 and NUR_DU.search(nm):   # nicht die Beschriftung des Ganzen
                    unten = min(unten, oy - 4)
                # 1.1.59 (Wunsch 21.12.): Knopfzeile unter der Karte („Undo Commend“) nicht mit – die Karte reicht
                elif x.CachedControlType == T_KNOPF and oy > r.top + 24 and xr.bottom <= r.bottom + 2 \
                        and xr.bottom - oy >= 28 and xr.right - xr.left >= 40:   # @Namen sind ~20 px
                    unten = min(unten, oy - 4)
            if r.right - r.left < 48 or unten - r.top < 32:
                return []
            return [(r.left, r.top, r.right - r.left, unten - r.top)]
        cr = uia.CreateCacheRequest()
        for p in (KLASSE, 30001):
            cr.AddProperty(p)
        bilder = el.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_BILD), cr)
        kand = []
        for i in range(bilder.Length if bilder else 0):
            e = bilder.GetElement(i)
            kl = str(e.GetCachedPropertyValue(KLASSE) or "")
            if any(x in kl for x in ("emoji", "avatar", "roleIcon", "Avatar")):
                continue
            r = e.CachedBoundingRectangle
            b_, h_ = r.right - r.left, r.bottom - r.top
            if max(b_, h_) >= 48 and min(b_, h_) >= emojis.ANHANG_MIN:   # 1.4.0: auch flache Streifen (279×40)
                kand.append((r.left, r.top, b_, h_))
        # Wunsch 20.12.: alle Bilder der Nachricht (Discords Raster), nicht nur das größte. Verschachtelte
        # (Bild im Bild-Rahmen) zählen einmal – das größere bleibt.
        kand.sort(key=lambda k: -k[2] * k[3])
        felder = []
        for k in kand:
            if not any(k[0] >= f[0] - 2 and k[1] >= f[1] - 2 and k[0] + k[2] <= f[0] + f[2] + 2
                       and k[1] + k[3] <= f[1] + f[3] + 2 for f in felder):
                felder.append(k)
        return sorted(felder, key=lambda k: (round(k[1] / 24), k[0]))[:emojis.ANHANG_PRO_NACHRICHT]

    @staticmethod
    def _ganz_da(feld, lr) -> bool:
        x, y, b_, h_ = feld
        return y >= lr.top and y + h_ <= lr.bottom and x >= lr.left and x + b_ <= lr.right

    @staticmethod
    def _ausschnitt(aufnahme, feld, karte: bool):
        """Stück aus dem Foto des Fensters oder None (abgeschnitten / Bild noch nicht geladen)."""
        x, y, b_, h_ = feld
        x0, y0 = x - aufnahme.x, y - aufnahme.y
        st = aufnahme.bgra[max(0, y0):y0 + h_, max(0, x0):x0 + b_]
        if st.shape[0] < h_ - 2 or st.shape[1] < b_ - 2 or not emojis.anhang_geladen(st):
            return None
        return (_rand_weg(st) if karte else st).copy()   # Karte: rechts/unten leerer Discord-Hintergrund weg

    def _unverrutscht(self, uia, el, n, felder) -> bool:
        """Kam während des Fotos eine Nachricht dazu, passt der Ausschnitt nicht – die Lage dazu meldet der Browser
        erst kurz danach. Also nachsehen, ob alles noch da steht, wo es beim Foto stand."""
        clock.schlafen(LAGE_NACHLAUF)
        return self._felder(uia, el, n) == felder

    def _rollen(self, prozent: float) -> bool:
        from comtypes.gen import UIAutomationClient as U
        sc = self._scroller()
        if sc is None:
            return False
        # Chromium meldet die neue Lage bis zu 0,4 s später und verschluckt einen Bildlauf direkt nach dem vorigen –
        # warten, bis er wirklich da steht (sonst passten Lage und Foto nicht zusammen), notfalls nochmal schicken.
        for _ in range(3):
            sc.GetCurrentPattern(M_SCROLL).QueryInterface(U.IUIAutomationScrollPattern).SetScrollPercent(-1.0, prozent)
            ende = clock.jetzt() + 500
            while clock.jetzt() < ende:
                p = self.unten_prozent()
                if p is not None and abs(p - prozent) < 0.5:
                    return True
                clock.schlafen(40)
        return False

    def _hinrollen(self, uia, el, n, nr: int):
        """1.1.76: Das nr-te Bild ganz in Sicht rollen (unsichtbarer Browser, ohne Fokus) und fotografieren.
        -> Stück oder None. Vorher ging ein Bild nur, wenn die Nachricht zufällig ganz im Fenster stand – mit höherer
        Windows-Skalierung oder ein paar neuen Nachrichten darunter blieb es für immer bei „📎 Anhang“."""
        from Lib import vision
        ende, gerollt, fotos = clock.jetzt() + HINROLLEN_MAX, 0, 0
        # 1.2.4 (24.12.: GTA ruckelte, solange sich neben „Karte“ die Ladeschnecke drehte): Rollen und Foto müssen über die
        # Grafikkarte. Vorher ging das bei einer langsam ladenden Karte bis zu 2,5 s am Stück im Kreis, sechsmal fast ohne
        # Pause. Jetzt höchstens zweimal rollen und zwei Fotos, dann erst beim nächsten Versuch weiter.
        while clock.jetzt() < ende and self.rollen_erlaubt():
            felder, lr = self._felder(uia, el, n), self._sichtbar(uia)
            if nr >= len(felder):
                return None
            f = felder[nr]
            if f[3] > lr.bottom - lr.top or f[2] > lr.right - lr.left:
                return None                              # größer als das Fenster
            if not self._ganz_da(f, lr):
                if gerollt >= HINROLLEN_ROLLEN:
                    return None
                gerollt += 1
                sc = self._scroller()
                p, sicht = self.unten_prozent(), sc.GetCurrentPropertyValue(SCROLL_SICHT) if sc is not None else None
                if p is None or not isinstance(sicht, (int, float)) or not 0 < sicht < 100:
                    return None
                hoch = lr.bottom - lr.top                # Weg in px -> Prozent des Bildlaufs
                weg = (f[1] + f[3] / 2) - (lr.top + hoch / 2)
                strecke = hoch * 100.0 / sicht - hoch
                self._rollen(min(100.0, max(0.0, p + weg * 100.0 / strecke)))
                continue
            if fotos >= HINROLLEN_FOTOS:
                return None
            if fotos:
                clock.schlafen(HINROLLEN_PAUSE)           # Bild lädt noch
            fotos += 1
            aufnahme = vision.fenster(self.h)
            st = self._ausschnitt(aufnahme, f, bool(n.get("karte"))) if aufnahme else None
            if st is not None:
                if self._unverrutscht(uia, el, n, felder):
                    return st
        return None

    def _anhaenge_fotografieren(self, uia, h, offen) -> None:
        lr = self._sichtbar(uia)
        aufnahme, neu, gerollt = None, 0, False
        for n in reversed(offen):                        # neueste zuerst
            el = self.liste.FindFirst(4, uia.CreatePropertyCondition(AUTO_ID, f"chat-messages-{n.get('kanal_id', '')}-{n['id']}"))
            felder = self._felder(uia, el, n) if el else []
            if not felder:                               # 1.4.0: zählt mit – sonst sucht er still ohne Ende
                if el and emojis.anhang_fehlversuch(n["id"]) in (6, emojis.ANHANG_VERSUCHE):
                    protokoll("Bilder: Discord zeigt bei einer Nachricht ein Bild an, der Hub findet es dort aber nicht")
                continue
            if all(self._ganz_da(f, lr) for f in felder) and not gerollt:
                if aufnahme is None:
                    from Lib import vision
                    aufnahme = vision.fenster(h) or False
                if not aufnahme:
                    protokoll("Bilder: Fenster des unsichtbaren Browsers ließ sich nicht aufnehmen")
                    return
                stuecke = [self._ausschnitt(aufnahme, f, bool(n.get("karte"))) for f in felder]
                if all(s is not None for s in stuecke) and not self._unverrutscht(uia, el, n, felder):
                    return                               # gleich nochmal mit frischem Foto
            elif n["id"] in self.anhang_neu:             # Hinrollen dauert: erst mal die Nachricht selbst zeigen
                self.anhang_neu.discard(n["id"])
                self.anhang_zuletzt = -10 ** 9           # gleich beim nächsten Lesen
                continue
            elif self.rollen_erlaubt() and not gerollt:  # je Durchgang nur eine Nachricht
                gerollt = True
                stuecke = []
                try:
                    for nr in range(len(felder)):
                        stuecke.append(self._hinrollen(uia, el, n, nr))
                        if stuecke[-1] is None:
                            break
                finally:
                    self._rollen(100.0)                  # wieder ganz nach unten (neueste Nachricht)
            else:
                continue                                 # nicht alle ganz zu sehen -> später
            if any(s is None for s in stuecke):
                if gerollt and not self.rollen_erlaubt():
                    return                               # unterbrochen (du sendest/liest gerade) – zählt nicht
                if emojis.anhang_fehlversuch(n["id"]) in (6, emojis.ANHANG_VERSUCHE):
                    protokoll(f"Bilder: Bild einer Nachricht geht noch nicht (Bilder {[f[2:] for f in felder]}, "
                              f"sichtbar {lr.right - lr.left}×{lr.bottom - lr.top}, {'gerollt' if gerollt else 'im Fenster'})")
                continue
            for nr, st in enumerate(stuecke, 1):         # erst alle geladen, dann alle ablegen (nie halb)
                if emojis.anhang_speichern(n["id"], st, nr, bool(n.get("karte"))):
                    neu += 1
            self.foto_fertig[n["id"]] = (n["bilder"], bool(n.get("karte")))
            if n.get("karte") and not n.get("karte_bild"):
                self.karte_ohne.add(n["id"])
            else:
                self.karte_ohne.discard(n["id"])
        if neu:
            protokoll(f"Bilder: {neu} Bild(er) aus dem Chat abfotografiert")

    @staticmethod
    def _smileys_schaerfen() -> None:
        """Wunsch 20.12.: unscharfe Fotos durch die scharfe Fassung aus dem Browser-Zwischenspeicher ersetzen
        (im Hintergrund, höchstens einmal pro Minute – das Lesen des Chats wartet nie darauf)."""
        if emojis.clock.jetzt() - emojis._verbessert_um < 60000 or emojis._verbessern_laeuft:
            return
        if not any(k < emojis.HD for d in (emojis._laden(), emojis._andere_laden()) for k in list(d.values())):
            return

        def los():
            try:
                n = emojis.verbessern(profil())
                if n:
                    protokoll(f"Smileys: {n} Server-Smiley(s) in scharf ersetzt")
            except Exception as e:
                protokoll(f"Smileys: Schärfen ging nicht ({e!r})")
        threading.Thread(target=los, name="Smileys-schaerfen", daemon=True).start()

    def _smileys_fotografieren(self, uia, h, namen) -> None:
        """1.1.80: nur, was ganz im sichtbaren Teil der Liste steht, und mit Gegenprobe der Lage nach dem Foto. Vorher
        kam bei einem halb rausgescrollten Smiley die Discord-Kopfzeile mit aufs Bild – und blieb für immer. Steht
        keins ganz da, rollt der Hub das neueste kurz in Sicht (unsichtbarer Browser)."""
        from Lib import vision
        cr = uia.CreateCacheRequest()
        for p in (NAME, KLASSE, 30001):                  # Name, DOM-Klasse, Lage
            cr.AddProperty(p)

        def lage(e):
            r = e.CurrentBoundingRectangle
            k = min(r.right - r.left, r.bottom - r.top)
            return r.left, r.top, k, k
        bilder = self.liste.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_BILD), cr)
        offen = {}                                       # Name -> (Kante, Element): das größte, bei gleicher Größe das neueste
        for i in range(bilder.Length if bilder else 0):
            e = bilder.GetElement(i)
            name = e.CachedName or ""
            if name not in namen or "emoji" not in str(e.GetCachedPropertyValue(KLASSE) or "").split():
                continue
            r = e.CachedBoundingRectangle
            kante = min(r.right - r.left, r.bottom - r.top)
            if kante >= 12 and emojis.braucht(name, kante) and kante >= offen.get(name, (0,))[0]:
                offen[name] = (kante, e)
        if not offen:
            return
        gerollt, lr = False, self._sichtbar(uia)
        da = {n: (e, lage(e)) for n, (_k, e) in offen.items() if self._ganz_da(lage(e), lr)}
        if not da and self.rollen_erlaubt():
            name, (_k, e) = list(offen.items())[-1]
            f, sc = lage(e), self._scroller()
            p, sicht = self.unten_prozent(), sc.GetCurrentPropertyValue(SCROLL_SICHT) if sc is not None else None
            if p is not None and isinstance(sicht, (int, float)) and 0 < sicht < 100:
                hoch = lr.bottom - lr.top                # Weg in px -> Prozent des Bildlaufs (wie _hinrollen)
                weg = (f[1] + f[3] / 2) - (lr.top + hoch / 2)
                gerollt = True
                self._rollen(min(100.0, max(0.0, p + weg * 100.0 / (hoch * 100.0 / sicht - hoch))))
                clock.schlafen(LAGE_NACHLAUF)
                if self._ganz_da(lage(e), lr):
                    da = {name: (e, lage(e))}
        neu = 0
        try:
            aufnahme = vision.fenster(h) if da else None
            if aufnahme is not None and da:
                clock.schlafen(LAGE_NACHLAUF)             # die Lage hinkt dem Bild hinterher -> danach nochmal vergleichen
                for name, (e, f) in da.items():
                    if lage(e) != f:
                        continue                         # verrutscht: beim nächsten Mal
                    x0, y0 = f[0] - aufnahme.x, f[1] - aufnahme.y
                    hg = emojis.hintergrund(aufnahme.bgra, x0, y0, x0 + f[2], y0 + f[3])
                    if hg is None:                       # unruhiger Hintergrund -> später nochmal
                        emojis.fehlversuch(name)
                        continue
                    if emojis.speichern(name, aufnahme.bgra[y0:y0 + f[3], x0:x0 + f[2]].copy(), hg, True):
                        neu += 1
                    else:
                        emojis.fehlversuch(name)
            elif gerollt:
                emojis.fehlversuch(name)
        finally:
            if gerollt:
                self._rollen(100.0)                      # wieder ganz nach unten (neueste Nachricht)
        if neu:
            protokoll(f"Smileys: {neu} Server-Smiley(s) abfotografiert")

    # --- Rollenfarbe der Namen (wie in Discord) -------------------------------------------------------------------
    def _textmuster(self):
        if self.tp is None and self.doc is not None:
            from comtypes.gen import UIAutomationClient as U
            self.tp = self.doc.GetCurrentPattern(M_TEXT).QueryInterface(U.IUIAutomationTextPattern)
        return self.tp

    def _farbe_faellig(self, autor: str) -> bool:
        """1.1.92: Gleich nach dem Laden meldet Discord alle Namen grau, die Farbe kommt erst danach – bisher blieb so
        jemand bis zum Neustart grau. Fest steht nur die exakt gelesene Farbe; der Rest wird nachgesehen: am Anfang
        ein paarmal schnell, dann einmal pro Minute."""
        if autor not in self.farben:
            return True
        z = self.farbe_um.get(autor)
        return z is not None and clock.jetzt() - z[1] >= (2000 if z[0] < 5 else 60000)

    def _farbe_ungenau(self, autor: str, f: str, verlauf: tuple = ()) -> None:
        alt = self.farben.get(autor)
        self.farbe_um[autor] = ((self.farbe_um.get(autor) or (0, 0))[0] + 1, clock.jetzt())
        # 1.2.1: Trifft eine Messung etwas anderes, ändert das nichts – es gilt, was die meisten sagen. „Keine Farbe“ zählt
        # wenig, denn gleich nach dem Laden sind alle Namen kurz grau.
        p = self.farb_proben.setdefault(autor, [])
        p.append(f)
        del p[:-9]
        gemessen = f
        f = max(reversed(p), key=lambda x: (sum((1.0 if x else 0.3) for y in p if _farbe_nah(x, y, 40)),
                                            bool(alt) and _farbe_nah(x, alt, 40)))     # Gleichstand: die bisherige
        v = self.verlaeufe.get(autor)
        if not f:
            self.verlaeufe.pop(autor, None)
        elif verlauf and _farbe_nah(gemessen, f, 40) and not (v and all(_farbe_nah(a, b, 24) for a, b in zip(v, verlauf))):
            self.verlaeufe[autor] = verlauf
        if alt and f and _farbe_nah(alt, f, 16):
            return                                       # nur Messrauschen: Farbe nicht bei jeder Messung wackeln
        self.farben[autor] = f

    def _farben_lesen(self, h, eintraege) -> None:
        """Rollenfarbe je Name: Textfarbe des Namens über die Bedienungshilfen (exakt, ~0,3 ms). Nitro-Namen mit
        Farbverlauf melden dort nur Standardgrau -> Pixel im (versteckten) Fenster, aber nur, solange der Name zu
        sehen ist."""
        try:
            tp = self._textmuster()
        except (OSError, COMError, AttributeError):
            return
        if tp is None:
            return
        # 1.2.2 (24.12.: Name weiß): Die neueste Nachricht zuerst, denn nur die ist sicher zu sehen – bisher wurde die
        # älteste genommen, und die war längst aus dem Bild gescrollt.
        fertig, versuche = set(), {}
        for el, autor in reversed(eintraege):
            versuche[autor] = versuche.get(autor, 0) + 1
            if autor in fertig or versuche[autor] > FARBE_VERSUCHE:
                continue
            knopf = _name_knopf(el)
            if knopf is None:
                continue
            try:
                v = tp.RangeFromChild(knopf).GetAttributeValue(T_FARBE)
            except (OSError, COMError):
                continue
            if isinstance(v, int) and bunt(_hex(v)):
                self.farben[autor] = _hex(v)
                self.farbe_um[autor] = None
                self.verlaeufe.pop(autor, None)
                fertig.add(autor)
                continue
            try:
                r = knopf.CurrentBoundingRectangle
            except (OSError, COMError):
                continue
            lr = self._sichtbar(_automation())
            if r.top < lr.top or r.bottom > lr.bottom:
                continue                            # 1.1.76: unter Kopf-/Eingabeleiste – das wäre deren Farbe
            from Lib import vision
            aufnahme = vision.fenster(h)                   # je Name frisch: dazwischen könnte der Chat gerutscht sein
            if not aufnahme:
                return
            try:
                r2 = knopf.CurrentBoundingRectangle
            except (OSError, COMError):
                continue
            if (r2.left, r2.top, r2.right, r2.bottom) != (r.left, r.top, r.right, r.bottom):
                continue                                 # beim Fotografieren verrutscht -> später nochmal
            x0, x1 = _namensteil(autor, r.left - aufnahme.x, r.right - aufnahme.x)
            y0, y1 = r.top - aufnahme.y, r.bottom - aufnahme.y
            f = pixel_farbe(aufnahme.bgra, x0, y0, x1, y1)
            if f is not None:                       # None = gerade nicht im Bild -> später nochmal
                self._farbe_ungenau(autor, f, farbverlauf(aufnahme.bgra, x0, y0, x1, y1) if f else ())
                fertig.add(autor)

    # --- ganz unten bleiben (nur der eigene, unsichtbare Browser – deine Discord-App bleibt, wo du sie hinscrollst)
    def _scroller(self):
        """Der scrollbare Bereich um die Nachrichtenliste (Discord: „scroller“ um die Liste)."""
        if self.scroller is not None:
            return self.scroller
        if self.liste is None:
            return None
        uia = _automation()
        e, w = self.liste, uia.RawViewWalker
        for _ in range(6):
            try:
                if e.GetCurrentPropertyValue(SCROLL_V):
                    self.scroller = e
                    return e
                e = w.GetParentElement(e)
            except (OSError, COMError):
                return None
            if not e:
                return None
        return None

    def _sprung_knopf(self):
        """Knopf „Zu neuen Nachrichten springen“ – Discord zeigt ihn nur, wenn ältere Nachrichten geladen sind."""
        if self.doc is None:
            return None
        uia = _automation()
        knoepfe = self.doc.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_KNOPF), _anfrage(uia, False))
        for i in range(knoepfe.Length if knoepfe else 0):
            e = knoepfe.GetElement(i)
            if SPRUNG.search(e.CachedName or ""):
                return e
        return None

    def unten_prozent(self):
        sc = self._scroller()
        if sc is None:
            return None
        try:
            v = sc.GetCurrentPropertyValue(SCROLL_PROZENT)
        except (OSError, COMError):
            self.scroller = None
            return None
        return float(v) if isinstance(v, (int, float)) and v >= 0 else None

    def _ins_bild(self, erste: bool) -> bool:
        """Älteste (erste) bzw. neueste gelesene Nachricht in Sicht holen – ohne Fokus, ohne Maus. Oben angekommen
        lädt Discord ältere Nachrichten nach."""
        from comtypes.gen import UIAutomationClient as U
        if self.liste is None:
            return False
        uia = _automation()
        try:
            kids = self.liste.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, False))
            n = kids.Length if kids else 0
            reihe = range(n) if erste else range(n - 1, -1, -1)
            for i in reihe:
                e = kids.GetElement(i)
                if NACHRICHT_ID.match(e.CachedAutomationId or ""):
                    e.GetCurrentPattern(M_SCROLLITEM).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    return True
        except (OSError, COMError, AttributeError, ValueError):
            return False
        return False

    def nach_oben(self) -> bool:
        return self._ins_bild(True)

    def unten_halten(self, auch_ohne_bildlauf: bool = False, ans_ende: bool = False) -> str:
        """Steht die Liste nicht ganz unten (z. B. Discord öffnet bei der zuletzt gelesenen Stelle), dort gingen neue
        Nachrichten am Spiegel vorbei: erst „Zu neuen Nachrichten springen“, sonst per Bildlauf ans Ende – beides
        über die Bedienungshilfen, ohne Fokus, ohne Maus. ans_ende (nach dem Blättern im Verlauf): sonst die neueste
        Nachricht in Sicht holen. -> "" (schon unten), "sprung", "bildlauf", "ende"."""
        from comtypes.gen import UIAutomationClient as U
        p = self.unten_prozent()
        if p is not None and p >= UNTEN_AB and not auch_ohne_bildlauf:
            return ""
        try:
            k = self._sprung_knopf()
            if k is not None:
                k.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                return "sprung"
            sc = self._scroller()
            if sc is not None and p is not None and p < UNTEN_AB:
                sc.GetCurrentPattern(M_SCROLL).QueryInterface(U.IUIAutomationScrollPattern).SetScrollPercent(-1.0, 100.0)
                return "bildlauf"
            if ans_ende and self._ins_bild(False):
                return "ende"
        except (OSError, COMError, AttributeError, ValueError):
            self.scroller = None
        return ""

    # --- Antworten -----------------------------------------------------------------------------------------------
    def _eintrag(self, nid: str):
        if self.liste is None or not nid:
            return None
        uia = _automation()
        kids = self.liste.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, False))
        for i in range(kids.Length if kids else 0):
            e = kids.GetElement(i)
            m = NACHRICHT_ID.match(e.CachedAutomationId or "")
            if m and m.group(2) == nid:
                return e
        return None

    def _feld_neu(self) -> bool:
        """Eingabefeld neu suchen – Discord baut es z. B. beim Öffnen von „Antworten“ neu auf, das alte ist dann tot."""
        if self.doc is None:
            return False
        uia = _automation()
        try:
            felder = self.doc.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_EDIT), _anfrage(uia, False))
        except (OSError, COMError):
            return False
        for i in range(felder.Length if felder else 0):
            e = felder.GetElement(i)
            if EINGABE.match(e.CachedName or ""):
                self.feld = e
                return True
        return False

    def _feld_lebt(self) -> bool:
        if self.feld is not None:
            try:
                self.feld.GetCurrentPropertyValue(TYP)
                return True
            except (OSError, COMError):
                pass
        return self._feld_neu()

    def _bereiche(self) -> list:
        """Alles rund ums Eingabefeld (ohne die Nachrichtenliste): die Teile von Discords „chatContent“ außer der
        Liste – dort hängt die Antwort-Leiste. Ohne chatContent: das Formular um das Feld."""
        if not self._feld_lebt():
            return []
        uia = _automation()
        w = uia.RawViewWalker
        e, kette = self.feld, []
        for _ in range(7):
            e = w.GetParentElement(e)
            if not e:
                break
            kette.append(e)
            if "chatcontent" in (e.CurrentClassName or "").lower():
                teile, k = [], w.GetFirstChildElement(e)
                while k:
                    kl = (k.CurrentClassName or "").lower()
                    if "messageswrapper" not in kl and "scroller" not in kl:
                        teile.append(k)
                    k = w.GetNextSiblingElement(k)
                return teile
        return kette[3:4] or kette[-1:]

    def _bereich_knoten(self) -> list:
        """-> [(Klasse, Name)] aller Elemente rund ums Feld."""
        uia = _automation()
        cr = uia.CreateCacheRequest()
        for pr in (NAME, TYP, KLASSE):
            cr.AddProperty(pr)
        aus = []
        for b in self._bereiche():
            alle = b.FindAllBuildCache(4, uia.CreateTrueCondition(), cr)
            for i in range(alle.Length if alle else 0):
                el = alle.GetElement(i)
                aus.append((el.CachedClassName or "", el.CachedName or ""))
        return aus

    def anhaenge(self) -> int:
        """So viele Dateien hängen gerade am Eingabefeld (noch nicht verschickt)."""
        try:
            return sum(1 for kl, _name in self._bereich_knoten() if ANHANG_KLASSE.search(kl))
        except (OSError, COMError, AttributeError):
            return 0

    def anhaenge_weg(self) -> None:
        """Hängende Dateien wieder abnehmen (ohne Klick, ohne Fokus)."""
        from comtypes.gen import UIAutomationClient as U
        uia = _automation()
        for _ in range(10):
            knopf = None
            for b in self._bereiche():
                alle = b.FindAll(4, uia.CreatePropertyCondition(TYP, T_KNOPF))
                knopf = next((alle.GetElement(i) for i in range(alle.Length if alle else 0)
                              if ANHANG_WEG.match(alle.GetElement(i).CurrentName or "")), None)
                if knopf is not None:
                    break
            if knopf is None:
                return
            knopf.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
            clock.schlafen(120)

    def antwort_leiste(self) -> bool:
        """Steht über dem Eingabefeld „Antwort an …“? Erkannt an Discords Klasse „replyBar“ oder am Text."""
        try:
            for kl, name in self._bereich_knoten():
                if ANTWORT_KLASSE.search(kl) or ANTWORT_LEISTE.search(name):
                    return True
        except (OSError, COMError, AttributeError):
            return False
        return False

    def bereich_info(self, n: int = 40) -> str:
        """Kurzfassung rund ums Feld fürs Protokoll (wenn die Antwort-Leiste nicht erkannt wird)."""
        try:
            k = self._bereich_knoten()
        except (OSError, COMError, AttributeError):
            return "nicht lesbar"
        teile = []
        for kl, name in k[:n]:
            kl = kl.split(" ")[0].split("_")[0] if kl else ""
            if kl or name.strip():
                teile.append(f"{kl}:{name.strip()[:24]!r}" if name.strip() else kl)
        return " | ".join(teile)[:900] or "leer"

    def antworten(self, nid: str, r: int = 0) -> bool:
        """Discord „Antworten“ auf eine Nachricht. r = Zeichenfläche des unsichtbaren Browsers: über das Rechtsklick-Menü,
        ohne Fokus (1.3.5). Sonst (Discord-App, Fenster vorne): Nachricht fokussieren, ihren Knopf
        „Antworten“ drücken (sonst Taste R, Discords Tastenkürzel für eine markierte Nachricht) und prüfen, dass die
        Antwort-Leiste über dem Eingabefeld steht. Landet dabei ein „r“ im Feld, wird es wieder gelöscht."""
        from comtypes.gen import UIAutomationClient as U
        if r:
            return self._antworten_menue(nid, r)
        try:
            li = self._eintrag(nid)
            if li is None:
                return False
            uia = _automation()
            kids = li.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, False))
            ziel = kids.GetElement(0) if kids and kids.Length else li
            try:
                ziel.SetFocus()
            except (OSError, COMError):
                li.SetFocus()
            clock.schlafen(150)
            knopf = None
            alle = li.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_KNOPF), _anfrage(uia, False))
            for i in range(alle.Length if alle else 0):
                if ANTWORT_KNOPF.match(alle.GetElement(i).CachedName or ""):
                    knopf = alle.GetElement(i)
                    break
            if knopf is not None:
                knopf.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
            else:
                winapi.taste("r", False)
                clock.schlafen(30)
                winapi.taste("r", True)
            ende = clock.jetzt() + ANTWORT_MAX
            while clock.jetzt() < ende:
                if self.antwort_leiste():
                    self._feld_neu()
                    return True
                clock.schlafen(60)
            ok = self.antwort_leiste()
            self._feld_neu()                      # Feld ist evtl. neu aufgebaut – für Tippen/Prüfen frisch holen
            return ok
        except (OSError, COMError, AttributeError, ValueError):
            return False

    def _menue_punkt(self, kennung: str):
        """Eintrag eines offenen Discord-Menüs (z. B. „message-reply“) – sprachunabhängig über seine DOM-ID."""
        uia = _automation()
        return self.doc.FindFirst(4, uia.CreatePropertyCondition(AUTO_ID, kennung)) or None

    @staticmethod
    def _steht_still(el):
        """Lage eines Elements, sobald sie sich nicht mehr ändert (ein ladendes GIF schiebt den Chat). None = kommt nicht zur Ruhe."""
        alt, ende = None, clock.jetzt() + STILL_MAX
        while clock.jetzt() < ende:
            q = el.CurrentBoundingRectangle
            neu = (q.left, q.top, q.right, q.bottom)
            if neu == alt:
                return q
            alt = neu
            clock.schlafen(STILL_TAKT)
        return None

    def _antworten_menue(self, nid: str, r: int) -> bool:
        """1.3.5: Rechtsklick auf die Nachricht, „Antworten“ im Menü. Alles als Mausnachricht: SetFocus (der alte Weg)
        holte den Browser nach vorne und nahm GTA den Fokus. Rutscht der Chat dabei (ein GIF lädt), landet der Klick auf
        einer anderen Nachricht. Bei offenem Menü verrät Discord keine Lagen mehr (seit 29.12.), darum zählt, welche
        Nachricht es danach als beantwortet markiert."""
        spaetestens = clock.jetzt() + ANTWORTEN_MAX
        try:
            for anteil in (0.62, 0.35, 0.62):            # rechts vom Text ist meist frei; auf einem Namen käme ein anderes Menü
                if self._menue_antworten(nid, r, anteil) and self._beantwortet(nid):
                    return True
                winapi.taste_senden(r, 0x1B)             # Menü oder Antwort auf die falsche Nachricht verwerfen
                clock.schlafen(120)
                if clock.jetzt() > spaetestens:
                    break
            return False
        except (OSError, COMError, AttributeError, ValueError):
            winapi.taste_senden(r, 0x1B)
            clock.schlafen(80)
            return False
        finally:
            self._feld_neu()

    def _menue_antworten(self, nid: str, r: int, anteil: float) -> bool:
        """Ein Versuch: Menü der Nachricht öffnen, „Antworten“ klicken. -> steht die Antwort-Leiste?"""
        from comtypes.gen import UIAutomationClient as U
        uia = _automation()
        li = self._eintrag(nid)
        if li is None:                                   # ein offenes Menü macht die gemerkte Liste ungültig
            self._suchen(uia, uia.ElementFromHandle(self.h))
            li = self._eintrag(nid)
        q = self._steht_still(li) if li is not None else None
        if q is None:
            return False
        lr = self._sichtbar(uia)
        if q.top < lr.top or q.bottom > lr.bottom:       # nicht (ganz) im Bild
            li.GetCurrentPattern(M_SCROLLITEM).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
            clock.schlafen(LAGE_NACHLAUF)
            q = self._steht_still(li)
            if q is None:
                return False
        oben, unten = max(q.top, lr.top), min(q.bottom, lr.bottom)
        if unten - oben < 6:
            return False
        winapi.rechtsklick_senden(r, int(q.left + (q.right - q.left) * anteil), int(unten - min(10, (unten - oben) / 2)))
        punkt, ende = None, clock.jetzt() + ANTWORT_MAX
        while punkt is None and clock.jetzt() < ende:
            clock.schlafen(30)
            punkt = self._menue_punkt("message-reply")
        p = self._steht_still(punkt) if punkt is not None else None
        if p is None:
            return False
        winapi.klick_senden(r, (p.left + p.right) // 2, (p.top + p.bottom) // 2)
        ende = clock.jetzt() + ANTWORT_MAX
        while clock.jetzt() < ende:
            if self.antwort_leiste():
                return True
            clock.schlafen(30)
        return False

    def _markiert(self, li) -> bool:
        """Hat Discord diese Nachricht als „darauf wird geantwortet“ markiert?"""
        uia = _automation()
        alle = li.FindAll(2, uia.RawViewCondition)
        return any(BEANTWORTET.search(alle.GetElement(i).CurrentClassName or "") for i in range(alle.Length if alle else 0))

    def _beantwortet(self, nid: str) -> bool:
        """Gehört die offene Antwort-Leiste zu dieser Nachricht? Ja auch, wenn Discord gar keine Nachricht mehr markiert."""
        uia = _automation()
        self._suchen(uia, uia.ElementFromHandle(self.h))
        li = self._eintrag(nid)
        if li is not None and self._markiert(li):
            return True
        kids = self.liste.FindAll(2, uia.CreateTrueCondition()) if self.liste is not None else None
        return not any(self._markiert(kids.GetElement(i)) for i in range(kids.Length if kids else 0))

    # --- Slash-Befehle im Hintergrund (Wunsch 18.12.: /commend unsichtbar) -------------------------------------
    def menue(self) -> list:
        """Offene Discord-Vorschlagsliste (Befehle, Optionen, Mitglieder, Auswahl) -> [Name je Eintrag], oben zuerst."""
        uia = _automation()
        try:
            alle = self.doc.FindAll(4, uia.CreatePropertyCondition(TYP, 50007))       # MenuItem
        except (OSError, COMError, AttributeError):
            return []
        erg = []
        for i in range(alle.Length if alle else 0):
            e = alle.GetElement(i)
            try:
                a = e.CurrentAutomationId or ""
                m = re.fullmatch(r"autocomplete-(\d+)", a)
                if m:
                    erg.append((int(m.group(1)), e.CurrentName or ""))
            except (OSError, COMError):
                pass
        erg.sort()
        return [n for _i, n in erg]

    def einladung_druecken(self, h, nid: str, knopf_arten: dict, klick: bool = False, nur_sehen: bool = False) -> str:
        """1.1.44 (Wunsch 21.12.): „Beitreten“ an der Einladung mit der Nachrichten-Nummer nid direkt im versteckten
        Browser drücken – Bedienungshilfe (Invoke) bzw. klick=True als Mausnachricht an den Knopf, nie Fokus/Maus.
        -> "geklickt", die Art des Knopfs ("drin", "beendet" …), "weg" (Nachricht nicht geladen), "fehler" oder "" (kein Knopf).
        nur_sehen (1.1.65): nichts drücken – "beitreten", solange der Knopf noch da ist."""
        from comtypes.gen import UIAutomationClient as U
        uia = _automation()
        for versuch in range(2):
            try:
                if versuch or h != self.h or self.liste is None:
                    self.h = h
                    self._suchen(uia, uia.ElementFromHandle(h))
                if self.liste is None:
                    return "weg"
                kids = self.liste.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, False))
                ziel = None
                for i in range((kids.Length if kids else 0) - 1, -1, -1):
                    e = kids.GetElement(i)
                    m = NACHRICHT_ID.match(e.CachedAutomationId or "")
                    if m and m.group(2) == nid:
                        ziel = e
                        break
                if ziel is None:
                    return "weg"
                try:                                     # in Sicht holen: Chromium klickt nur, was gezeichnet ist
                    ziel.GetCurrentPattern(M_SCROLLITEM).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
                    clock.schlafen(120)
                except (OSError, COMError, AttributeError):
                    pass
                knoepfe = ziel.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_KNOPF), _anfrage(uia, False))
                for i in range(knoepfe.Length if knoepfe else 0):
                    k = knoepfe.GetElement(i)
                    art = knopf_arten.get(re.sub(r"[^a-zäöü]", "", (k.CachedName or "").lower()), "")
                    if not art:
                        continue
                    if art != "beitreten" or nur_sehen:
                        return art
                    if klick:
                        r = k.CurrentBoundingRectangle
                        if r.right <= r.left:
                            return ""
                        render = winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND") or h
                        winapi.klick_senden(render, (r.left + r.right) // 2, (r.top + r.bottom) // 2, langsam=True)
                    else:
                        try:
                            k.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                        except (OSError, COMError, AttributeError):
                            k.GetCurrentPattern(10018).QueryInterface(U.IUIAutomationLegacyIAccessiblePattern).DoDefaultAction()
                    return "geklickt"
                return ""
            except (OSError, COMError, AttributeError, ValueError):
                self.doc = None
                self.liste = None
        return "fehler"

    def fokus_im_feld(self):
        """Nur nachsehen, nichts setzen: Liegt der Tastatur-Fokus der Seite im Eingabefeld? Geht auch im Hintergrund.
        None = nicht lesbar."""
        if not self._feld_lebt() and not self._feld_neu():
            return None
        try:
            return bool(self.feld.GetCurrentPropertyValue(FOKUS))
        except (OSError, COMError):
            return None

    def feld_mitte(self):
        """Bildschirmpunkt in der Mitte des Eingabefelds (für den Klick im Hintergrund) oder None."""
        if not self._feld_lebt() and not self._feld_neu():
            return None
        try:
            r = self.feld.CurrentBoundingRectangle
            return (r.left + r.right) // 2, (r.top + r.bottom) // 2
        except (OSError, COMError):
            return None

    def kanal_oeffnen(self, kid: str, name: str = "") -> bool:
        """Kanal in der Seitenleiste per Bedienungshilfe anklicken (ohne Fokus). False = nicht in der Seitenleiste.
        1.1.67: Threads stehen dort nur als Knopf „ungelesen, <Name> (Thread)“ ohne Link – die gehen über den Namen."""
        from comtypes.gen import UIAutomationClient as U
        uia = _automation()
        try:
            links = self.doc.FindAll(4, uia.CreatePropertyCondition(TYP, T_LINK))
        except (OSError, COMError, AttributeError):
            return False
        for i in range(links.Length if links else 0):
            e = links.GetElement(i)
            try:
                v = e.GetCurrentPropertyValue(WERT)
                if isinstance(v, str) and re.search(rf"/channels/[^/]+/{kid}/?$", v):
                    try:
                        e.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                    except (OSError, COMError, AttributeError):
                        e.GetCurrentPattern(10018).QueryInterface(U.IUIAutomationLegacyIAccessiblePattern).DoDefaultAction()
                    return True
            except (OSError, COMError):
                pass
        if not name:
            return False
        muster = re.compile(rf"(?:^|,\s*){re.escape(name)}\s+\(thread\)\s*$", re.IGNORECASE)
        try:
            knoepfe = self.doc.FindAll(4, uia.CreatePropertyCondition(TYP, T_KNOPF))
            for i in range(knoepfe.Length if knoepfe else 0):
                e = knoepfe.GetElement(i)
                if muster.search(e.CurrentName or ""):
                    e.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                    return True
        except (OSError, COMError, AttributeError):
            pass
        return False

    def oberflaeche_da(self) -> bool:
        """Ist Discord fertig geladen (Server-/Kanalleiste mit Links)? Im Ladebildschirm gibt es noch keine."""
        try:
            return bool(self.doc.FindFirst(4, _automation().CreatePropertyCondition(TYP, T_LINK)))
        except (OSError, COMError, AttributeError, ValueError):
            return False

    def feld_fokus(self) -> bool:
        for versuch in range(2):
            if versuch and not self._feld_neu():
                return False
            if self.feld is None:
                continue
            try:
                self.feld.SetFocus()
                clock.schlafen(40)
                if self.feld.GetCurrentPropertyValue(FOKUS):
                    return True
            except (OSError, COMError):
                pass
        return False

    # --- 1.1.84: Discords eigene Smiley-Auswahl lesen (wer gehört zum Server der Crew?) ---------------------------
    def _smiley_knopf(self):
        """Mitte des Smiley-Knopfs – nur wenn genau einer direkt rechts neben dem Eingabefeld sitzt, sonst None (auch
        Reaktionen an Nachrichten heißen „emoji …“, die dürfen nie getroffen werden)."""
        if not self._feld_lebt():
            return None
        uia = _automation()
        f, e = self.feld.CurrentBoundingRectangle, self.feld
        for _ in range(5):
            e = uia.RawViewWalker.GetParentElement(e)
            if not e:
                return None
        kn, treffer = e.FindAll(4, uia.CreatePropertyCondition(TYP, 50000)), []
        for i in range(kn.Length):
            k = kn.GetElement(i)
            if any(c.startswith("emojiButton") for c in (k.CurrentClassName or "").split()):
                q = k.CurrentBoundingRectangle
                if q.left >= f.right - 4 and 0 < q.right - q.left < 60 \
                        and abs((q.top + q.bottom) - (f.top + f.bottom)) < 60:
                    treffer.append(((q.left + q.right) // 2, (q.top + q.bottom) // 2))
        return treffer[0] if len(treffer) == 1 else None

    def _nach_id(self, aid: str):
        try:
            e = self.doc.FindFirst(4, _automation().CreatePropertyCondition(AUTO_ID, aid))
            return e if e else None
        except (OSError, COMError, ValueError):
            return None

    def _liste_aufnehmen(self, h, gitter, offen, neu) -> int:
        """1.3.9 (Wunsch 26.12.): die sichtbaren Smileys aus Discords Auswahl abfotografieren. offen = {Name: Knopf}, was
        geklappt hat, fliegt raus. -> wie viele ganz zu sehen sind, aber noch nicht geladen waren."""
        from Lib import vision
        gr = gitter.CurrentBoundingRectangle
        kopf = 0

        gang = _automation().RawViewWalker

        def lage(e):
            q = e.CurrentBoundingRectangle
            k = min(q.right - q.left, q.bottom - q.top)
            b = gang.GetFirstChildElement(e)             # das Bild im Knopf (Knopf 48 px, Smiley 40 px)
            if b:
                f = b.CurrentBoundingRectangle
                kb = min(f.right - f.left, f.bottom - f.top)
                if k * 0.5 < kb <= k and q.left <= f.left and q.top <= f.top:
                    return f.left, f.top, kb
            i = round(k / 12)
            return q.left + i, q.top + i, k - 2 * i
        da = {}
        for n, e in offen.items():
            x, y, k = lage(e)
            kopf = round(k * 0.8)                        # die Überschrift klebt oben in der Liste
            if 20 <= k <= 120 and y - 3 >= gr.top + kopf and y + k + 3 <= gr.bottom:
                da[n] = (e, (x, y, k))
        aufnahme = vision.fenster(h) if da else None
        if aufnahme is None:
            return len(da)
        clock.schlafen(LAGE_NACHLAUF)                     # wie im Chat: nur nehmen, was sich inzwischen nicht bewegt hat
        for n, (e, f) in list(da.items()):
            if lage(e) != f:
                continue
            x, y, k = f[0] - aufnahme.x, f[1] - aufnahme.y, f[2]
            hg = emojis.hintergrund(aufnahme.bgra, x, y, x + k, y + k)
            schon = emojis.zeigbar(n)
            if hg is not None and emojis.liste_foto(n, aufnahme.bgra[y:y + k, x:x + k].copy(), hg):
                del da[n], offen[n]
                if not schon:
                    neu(n)
        return len(da)

    def server_smileys(self, klick, rad, esc, halt, neu=None) -> tuple:
        """Auswahl öffnen, zum Server dieses Kanals springen, durchblättern, wieder zu. -> ({Name: geht ohne Schloss},
        Nitro ja/nein/None). Leer = ging nicht. 1.1.104: Ohne Nitro trägt jeder fremde Server ein Schloss und jedes
        Smiley, das dieses Konto nicht verschicken darf (auch animierte des eigenen Servers). Mit Nitro gehen auch die
        der anderen eigenen Server: dann bis ans Ende blättern. neu(Name): 1.3.9 – was der Hub noch nicht hat und
        verschickt werden darf, nimmt er dabei gleich auf."""
        uia, namen, mit_nitro = _automation(), {}, None

        def schloss(e) -> bool:
            k = uia.RawViewWalker.GetLastChildElement(e)
            return bool(k) and "LockIcon" in (k.CurrentClassName or "")

        def warte(aid, da=True, ms=2500):
            ende = clock.jetzt() + ms
            while clock.jetzt() < ende and not (da and halt()):
                e = self._nach_id(aid)
                if bool(e) == da:
                    return e or True
                clock.schlafen(60)
            return None
        # „:kekw: von HeistTeams | …“ / „:kekw: from HeistTeams | …“
        titel = winapi.fenster_titel(fenster()) or ""
        p = self._smiley_knopf()
        if not p or halt() or self._nach_id("emoji-picker-grid"):
            return namen, None
        klick(p)
        try:
            gitter = warte("emoji-picker-grid")
            if not gitter:
                return namen, None
            clock.schlafen(250)
            tafel = self._nach_id("emoji-picker-tab-panel")
            ziel, server, erster = None, "", None
            li = tafel.FindAll(4, uia.CreatePropertyCondition(TYP, T_LISTENEINTRAG))
            for i in range(li.Length):
                k = li.GetElement(i)
                nm = (k.CurrentName or "").strip()
                if "categoryItemGuild" not in (k.CurrentClassName or "") or not nm:
                    continue
                if ziel is None and nm in titel:
                    ziel, server = k, nm             # Server dieses Kanals steht im Fenstertitel
                elif mit_nitro is not False:
                    mit_nitro = not schloss(k)       # ein einziger gesperrter Server = kein Nitro
                erster = erster or (k, nm)
            if halt() or not li.Length:
                return namen, None
            if ziel is None:                         # dieser Server hat keine eigenen: mit Nitro gehen die der anderen
                if not (mit_nitro and erster):
                    return namen, False
                ziel, server = erster
            q = ziel.CurrentBoundingRectangle
            klick(((q.left + q.right) // 2, (q.top + q.bottom) // 2))
            clock.schlafen(350)
            q = gitter.CurrentBoundingRectangle
            mitte, ohne = ((q.left + q.right) // 2, (q.top + q.bottom) // 2), 0
            for _ in range(150 if mit_nitro else 60):
                if halt():
                    return {}, None                  # halbe Liste zählt nicht
                g = self._nach_id("emoji-picker-grid")
                kn = g.FindAll(4, uia.CreatePropertyCondition(TYP, 50000)) if g else None
                vorher, hier, offen = len(namen), 0, {}
                for i in range(kn.Length if kn else 0):
                    e = kn.GetElement(i)
                    m = re.match(r"^(:[^:\s]+:)\s+\S+\s+(.+)$", e.CurrentName or "")
                    if m and (mit_nitro or m.group(2).startswith(server)):
                        zu = schloss(e)
                        namen[m.group(1)] = namen.get(m.group(1), True) and not zu
                        if zu:
                            mit_nitro = False
                        hier += 1
                    if m and neu and namen.get(m.group(1)) and emojis.GANZ.match(m.group(1)) \
                            and not (emojis.vom_server(m.group(1)) and emojis.sichere_groesse(m.group(1))):
                        offen[m.group(1)] = e
                for _v in range(4):                      # frisch gerollt: Discord lädt die Bilder erst nach
                    if not offen or halt() or not self._liste_aufnehmen(fenster(), g, offen, neu):
                        break
                    clock.schlafen(180)
                ohne = 0 if len(namen) > vorher else ohne + 1
                if ohne >= 3 or (namen and not hier):
                    break
                rad(mitte, -3 if mit_nitro and not neu else -2)
                clock.schlafen(220)
            return namen, mit_nitro
        except (OSError, COMError, AttributeError, ValueError):
            return {}, None
        finally:
            for versuch in range(3):
                esc()
                if warte("emoji-picker-grid", da=False, ms=700):
                    break
            else:
                klick(p)                             # Knopf nochmal = zu

    # --- 1.1.92: Rollen aus dem Profil lesen (wer eine Sonderfarbe hat, dessen Rang sieht man im Chat nicht) --------
    def _profil(self, name: str = ""):
        """Das offene Profil-Fenster von Discord (Dialog „Profil von …“) oder None."""
        try:
            e = self.doc.FindFirst(4, _automation().CreatePropertyCondition(TYP, T_DIALOG))
            return e if e and name in (e.CurrentName or "") else None
        except (OSError, COMError, ValueError):
            return None

    def _name_punkt(self, name: str, meiden):
        """Klickpunkt auf dem neuesten ganz sichtbaren Namen – nur, wenn in derselben Spalte darüber und darunter kein
        anderer Knopf liegt: schiebt eine neue Nachricht den Chat genau beim Klick hoch, darf nie eine Reaktion oder
        „Beitreten“ getroffen werden."""
        uia, fest = _automation(), meiden <= FEST_ABSTAND
        cr = uia.CreateCacheRequest()
        for p in (NAME, KLASSE, 30001):
            cr.AddProperty(p)
        lr, kn = self._sichtbar(uia), self.liste.FindAllBuildCache(4, uia.CreatePropertyCondition(TYP, T_KNOPF), cr)
        namen, andere = [], []
        for i in range(kn.Length if kn else 0):
            e = kn.GetElement(i)
            q = e.CachedBoundingRectangle
            if q.right <= q.left or q.bottom < lr.top - 60 or q.top > lr.bottom + 60:
                continue
            if any(c.startswith("username") for c in str(e.GetCachedPropertyValue(KLASSE) or "").split()):
                if e.CachedName == name and q.top >= lr.top + 4 and q.bottom <= lr.bottom - 4:
                    namen.append(q)
                continue
            kl = str(e.GetCachedPropertyValue(KLASSE) or "").split()
            if any(HARMLOS.match(c) for c in kl) or not kl and q.right - q.left <= 32 and q.bottom - q.top <= 28:
                continue                                 # ohne Klasse und so klein: Rollen-Symbol neben einem Namen
            if fest and any(SMILEY.match(c) for c in kl):
                continue
            andere.append((q, min(meiden, FEST_REAKTION if fest else REAKTION_ABSTAND)
                           if any(REAKTION.match(c) for c in kl) else meiden))
        for q in reversed(namen):
            y = (q.top + q.bottom) // 2
            for x in ((q.left + q.right) // 2, q.right - 5, q.left + 5):
                if not any(a.left - 6 <= x <= a.right + 6 and abs((a.top + a.bottom) / 2 - y) < weit for a, weit in andere):
                    return x, y
        return None

    def _strecke(self) -> float:
        """Wie viele Pixel lässt sich der Chat rollen? 0 = unbekannt."""
        sc = self._scroller()
        sicht = sc.GetCurrentPropertyValue(SCROLL_SICHT) if sc is not None else None
        if not isinstance(sicht, (int, float)) or not 0 < sicht < 100:
            return 0.0
        lr = self._sichtbar(_automation())
        return (lr.bottom - lr.top) * (100.0 / sicht - 1)

    def _name_frei(self, name: str):
        """Klickpunkt auf dem Namen – weiter oben im Chat, wo nichts mehr verrutscht, mit weniger Abstand."""
        p = self.unten_prozent()
        fest = p is not None and (100.0 - p) / 100 * self._strecke() >= FEST_AB
        return self._name_punkt(name, FEST_ABSTAND if fest else PROFIL_ABSTAND)

    def nachricht_suchen(self, ids, halt) -> bool:
        """1.3.7: Ist eine dieser Nachrichten geladen? Sonst seitenweise ältere nachladen (ohne Fokus, ohne Maus).
        False = nicht gefunden oder abgebrochen."""
        def geladen():
            uia = _automation()
            kids = self.liste.FindAllBuildCache(2, uia.CreateTrueCondition(), _anfrage(uia, False))
            m = [NACHRICHT_ID.match(kids.GetElement(i).CachedAutomationId or "") for i in range(kids.Length if kids else 0)]
            return {int(x.group(2)) for x in m if x}
        ziele = {int(i) for i in ids if str(i).isdigit()}
        try:
            for seite in range(AELTER_SEITEN + 1):
                da = geladen() if self.liste is not None else set()
                if da & ziele:
                    return True
                if not ziele or not da or min(da) < min(ziele) or seite == AELTER_SEITEN or halt() or not self.nach_oben():
                    return False
                ende, alt = clock.jetzt() + AELTER_WARTEN, min(da)
                while clock.jetzt() < ende and not halt() and min(geladen() or {alt}) >= alt:
                    clock.schlafen(120)
        except (OSError, COMError, AttributeError, ValueError):
            pass
        return False

    def _name_holen(self, name: str, ids, halt):
        """1.3.4: Der Name steht gerade nicht frei im Bild -> eine andere Nachricht der Person in Sicht scrollen (ohne
        Fokus, ohne Maus). -> Klickpunkt oder None."""
        uia = _automation()
        for nid in ids:
            if halt():
                return None
            e, p, strecke = self._eintrag(nid), self.unten_prozent(), self._strecke()
            if e is None or p is None or not strecke:
                continue
            lr = self._sichtbar(uia)
            hoch = lr.bottom - lr.top                    # Weg in px -> Prozent des Bildlaufs (wie _hinrollen)
            oben = e.CurrentBoundingRectangle.top
            ziel = min(100.0, max(0.0, p + (oben - (lr.top + hoch / 3)) * 100.0 / strecke))
            fest = 100.0 - (FEST_AB + 20) * 100.0 / strecke   # ein Stück über dem Ende, wenn der Name dann noch zu sehen ist
            if ziel > fest > 0 and oben + (p - fest) / 100 * strecke < lr.bottom - 90:
                ziel = fest
            self._rollen(ziel)
            clock.schlafen(LAGE_NACHLAUF)
            punkt = self._name_frei(name)
            if punkt is not None:
                return punkt
        return None

    def profil_rollen(self, name: str, klick, esc, halt, ids=()):
        """Profil öffnen, Rollen lesen, wieder zu. -> Liste der Rollen ([] = ließ sich nicht lesen); None = Name
        gerade nicht gut anklickbar oder abgebrochen – es wurde nichts angeklickt. ids: Nachrichten der Person, zu denen
        gescrollt werden darf; danach steht der Chat wieder ganz unten."""
        gerollt = [False]
        try:
            return self._profil_rollen(name, klick, esc, halt, ids, gerollt)
        finally:
            if gerollt[0]:
                try:
                    self._rollen(100.0)
                except (OSError, COMError, AttributeError, ValueError):
                    self.scroller = None                 # beim nächsten Lesen holt unten_halten ihn zurück

    def _profil_rollen(self, name: str, klick, esc, halt, ids, gerollt):
        from comtypes.gen import UIAutomationClient as U
        uia = _automation()

        def lesen(dlg):
            cr = uia.CreateCacheRequest()
            for p in (NAME, KLASSE, TYP):
                cr.AddProperty(p)
            al, rollen, mehr = dlg.FindAllBuildCache(4, uia.RawViewCondition, cr), [], None
            for i in range(al.Length if al else 0):
                e = al.GetElement(i)
                kl = str(e.GetCachedPropertyValue(KLASSE) or "")
                if e.CachedControlType == T_LISTENEINTRAG and "roleTag" in kl:
                    rollen.append(e.CachedName or "")
                elif "expandButton" in kl:
                    mehr = e
            return rollen, mehr
        try:
            if self._profil() is not None:
                esc()
                return None
            p = self._name_frei(name)
            if p is None and ids:
                gerollt[0] = True
                p = self._name_holen(name, ids, halt)
            if p is None:
                return None
            clock.schlafen(LAGE_NACHLAUF)                 # die Lage hinkt hinterher: nur klicken, wenn sie gleich bleibt
            if halt() or self._name_frei(name) != p:
                return None
        except (OSError, COMError, AttributeError, ValueError):
            return None
        klick(p)
        try:
            ende, vorher, geklappt = clock.jetzt() + PROFIL_MAX, None, False
            while clock.jetzt() < ende and not halt():
                clock.schlafen(60)
                dlg = self._profil(name)
                if dlg is None:
                    continue
                try:
                    rollen, mehr = lesen(dlg)
                    if mehr is not None and not geklappt:    # „+4“: der Rang kann dahinter stecken
                        mehr.GetCurrentPattern(M_INVOKE).QueryInterface(U.IUIAutomationInvokePattern).Invoke()
                        geklappt = True                  # danach steht dort „weniger anzeigen“
                        continue
                except (OSError, COMError, AttributeError, ValueError):
                    continue                             # baut sich gerade noch auf
                if rollen and rollen == vorher:          # zweimal dasselbe: fertig geladen
                    return rollen
                vorher = rollen
            return []
        finally:
            # Zu: nochmal auf den Namen. Esc nur als Ersatz – es kommt nicht an, wenn das Fenster den Fokus verloren hat
            for nr in range(4):
                if self._profil() is None:
                    break
                if nr % 2 == 0 and self._name_frei(name) == p:
                    klick(p)
                else:
                    esc()
                ende = clock.jetzt() + 600
                while self._profil() is not None and clock.jetzt() < ende:
                    clock.schlafen(40)

    def feld_text(self):
        for versuch in range(2):
            if versuch and not self._feld_neu():
                return None
            try:
                t = self.feld.GetCurrentPropertyValue(WERT) if self.feld is not None else None
            except (OSError, COMError):
                continue
            return t.strip(LEER) if isinstance(t, str) else None
        return None
