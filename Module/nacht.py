"""Nachtmodus für AFK, Cashflow und Arena-Grind (Häkchen auf der jeweiligen Seite, je Skript eigen).

  luefter – FanControl mit deinem leisen Profil starten; beim Stoppen wieder zu (war es schon offen: Profil von vorher)
  licht   – Wallpaper Engine zu und SignalRGB starten (dein Effekt dort ist schwarz); beim Stoppen SignalRGB wieder zu
            (Wallpaper Engine startest du selbst)

Beides geht erst, wenn das Programm fertig eingerichtet ist (Module\\erweiterungen.py).
Was wirklich umgestellt wurde, steht in data\\hub.ini [Nacht] – so wird auch nach einem
Hub-Neustart genau das zurückgestellt (und nichts, was du nicht angehakt hattest).
Zurückgestellt wird erst, wenn kein laufendes Skript es mehr angehakt hat (Cashflow stoppen und
gleich Arena-Grind starten -> Lüfter/Licht bleiben einfach so).
"""
import os
import subprocess
import threading

import psutil

from Lib import ini, pfade, signale, zeit
from Lib.protokoll import protokoll
from Module import erweiterungen

INI = pfade.daten("hub.ini")
_lock = threading.Lock()
_halter = {}                     # laufende Skripte -> was sie beim Start angehakt hatten
TEST_MS = {"luefter": 20000, "licht": 25000}   # SignalRGB braucht zum Starten etwa 15 s
test = ""                        # läuft gerade ein Test? ("luefter"/"licht")
SKRIPTE = {"cashflow": "Cashflow", "arena": "Arena", "afk": "Afk"}        # Präfix in hub.ini [Nacht]


def _schluessel(wer: str, was: str) -> str:
    return SKRIPTE[wer] + ("Luefter" if was == "luefter" else "Licht")


def angehakt(wer: str, was: str) -> bool:
    # Vorgabe: die alte gemeinsame Einstellung (Luefter/Licht) – so bleibt, was schon angehakt war
    alt = ini.lesen(INI, "Nacht", "Luefter" if was == "luefter" else "Licht", "0")   # 19.12.: neu = aus
    return ini.lesen(INI, "Nacht", _schluessel(wer, was), alt) == "1"


def setzen(wer: str, was: str, an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(INI, "Nacht", _schluessel(wer, was), "1" if an else "0")


def _umgestellt(was: str) -> bool:
    return ini.lesen(INI, "Nacht", was + "Umgestellt", "0") == "1"


def _merken(was: str, an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(INI, "Nacht", was + "Umgestellt", "1" if an else "0")


def _starten(pfad: str, *argumente) -> None:
    """Minimiert und ohne Fokus starten – GTA bleibt vorne."""
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 7
    try:
        subprocess.Popen([pfad, *argumente], cwd=os.path.dirname(pfad), startupinfo=si, close_fds=True,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    except OSError as e:
        protokoll(f"Nacht: {os.path.basename(pfad)} startet nicht: {e}")


def _beenden(*namen) -> None:
    """Programme beenden, in dieser Reihenfolge (alle Prozesse mit dem Namen)."""
    for name in namen:
        for p in psutil.process_iter(["name"]):
            if (p.info.get("name") or "").lower() == name:
                try:
                    p.kill()
                except (psutil.Error, OSError):
                    pass


def _luefter_leise() -> bool:
    """-> True, wenn der Hub etwas umgestellt hat (nur dann stellt er es zurück)"""
    leise = erweiterungen.fc_profil()
    lief = erweiterungen.laeuft("luefter")
    vorher = erweiterungen.fc_aktuell() if lief else ""
    if lief and vorher == leise:
        protokoll("Nacht: FanControl läuft schon mit dem leisen Profil, bleibt so")
        return False
    ini.schreiben(INI, "Nacht", "LuefterVorher", vorher)
    _starten(erweiterungen.FC_EXE, "-c", leise, "-m")
    protokoll(f"Nacht: Lüfter leise (FanControl mit {leise})")
    return True


def _luefter_zurueck() -> None:
    if not os.path.exists(erweiterungen.FC_EXE):
        return
    if not erweiterungen.laeuft("luefter"):                    # PC war aus oder du hast es selbst geschlossen: „-e“ und
        protokoll("Nacht: FanControl ist schon zu")            # „-c“ würden es erst STARTEN (27.12. nach dem Hochfahren)
        return
    vorher = ini.lesen(INI, "Nacht", "LuefterVorher", "")
    if vorher:                                                 # war schon offen: dein Profil von vorher
        _starten(erweiterungen.FC_EXE, "-c", vorher, "-m")
        protokoll(f"Nacht: Lüfter zurück ({vorher})")
        return
    _starten(erweiterungen.FC_EXE, "-e")                       # sauber beenden: das BIOS regelt die Lüfter wieder
    protokoll("Nacht: Lüfter zurück (FanControl zu)")


def _licht_aus() -> bool:
    """-> True, wenn der Hub SignalRGB gestartet hat (nur dann schließt er es wieder)"""
    _beenden("wallpaper64.exe")
    if erweiterungen.laeuft("licht"):
        protokoll("Nacht: SignalRGB läuft schon, bleibt so")
        return False
    _starten(erweiterungen.SR_EXE, "--silent")                 # wie beim Autostart: ohne Fenster
    protokoll("Nacht: Licht aus (SignalRGB gestartet)")
    return True


def _licht_zurueck() -> None:
    _beenden("signalrgblauncher.exe", "signalrgb.exe")         # erst der Starter, sonst startet er es neu
    protokoll("Nacht: Licht zurück (SignalRGB zu)")


def _anwenden(wer: str) -> None:
    luefter, licht = (angehakt(wer, was) and erweiterungen.bereit(was) for was in ("luefter", "licht"))
    _halter[wer] = (luefter, licht)
    if luefter and not _umgestellt("Luefter") and _luefter_leise():
        _merken("Luefter", True)
    if licht and not _umgestellt("Licht") and _licht_aus():
        _merken("Licht", True)


def _zurueckstellen() -> None:
    """Alles zurück, was kein laufendes Skript mehr angehakt hat."""
    if _umgestellt("Luefter") and not any(lu for lu, _li in _halter.values()):
        _luefter_zurueck()
        _merken("Luefter", False)
    if _umgestellt("Licht") and not any(li for _lu, li in _halter.values()):
        _licht_zurueck()
        _merken("Licht", False)


def an(wer: str) -> None:
    """Beim Start eines Skripts (im Thread des Skripts)."""
    with _lock:
        _anwenden(wer)


def aktiv(wer: str) -> bool:
    """Läuft das Skript und hat schon umgestellt? Dann wirkt ein Klick auf den Haken sofort."""
    return wer in _halter


def nachziehen(wer: str) -> None:
    """Haken geändert, während das Skript läuft: gleich umstellen oder zurückstellen."""
    def lauf() -> None:
        with _lock:
            if wer in _halter:                           # inzwischen gestoppt? Dann hat aus() alles erledigt
                _anwenden(wer)
                _zurueckstellen()
    threading.Thread(target=lauf, name="Nacht Haken", daemon=True).start()


def aus(wer: str = "") -> None:
    """Beim Stoppen: nur zurückstellen, was an() wirklich umgestellt hat – und erst, wenn kein
    anderes laufendes Skript es noch angehakt hat. Ohne wer (Hub-Start/-Ende): auf jeden Fall."""
    with _lock:
        if wer:
            _halter.pop(wer, None)
        else:
            _halter.clear()
        _zurueckstellen()


def testen(was: str) -> str:
    """Knopf „Testen“: kurz umstellen und wieder zurück. -> "" oder warum es gerade nicht geht"""
    global test
    name = "Luefter" if was == "luefter" else "Licht"
    if test or _halter or _umgestellt(name):
        return "Gerade ist schon umgestellt – erst das Skript stoppen"
    if not erweiterungen.bereit(was):
        return "Erst alle Schritte erledigen"
    if erweiterungen.laeuft(was):
        return "Das Programm ist noch offen – beende es zuerst über das Symbol neben der Uhr"
    test = was

    def lauf() -> None:
        global test
        try:
            with _lock:                                  # während der Pause frei: Skript-Start und Hub-Ende warten nicht
                ok = _luefter_leise() if was == "luefter" else _licht_aus()
                _merken(name, ok)
            zeit.schlafen(TEST_MS[was])
            with _lock:                                  # inzwischen ein Skript gestartet? Dann stellt das zurück
                if _umgestellt(name) and not any(h[0 if was == "luefter" else 1] for h in _halter.values()):
                    (_luefter_zurueck if was == "luefter" else _licht_zurueck)()
                    _merken(name, False)
        except Exception as e:
            protokoll(f"Nacht: Test {was}: Fehler {e!r}")
        finally:
            test = ""
            signale.aktualisieren()
    threading.Thread(target=lauf, name="Nacht Test", daemon=True).start()
    return ""


def aus_im_hintergrund(wer: str = "") -> None:
    threading.Thread(target=aus, args=(wer,), name="Nacht aus", daemon=True).start()
