"""Anti-Save – GTA kann nicht speichern, solange es an ist (Heist-Finale nochmal spielen).

Wie dein Anti_Save.ahk: eine Windows-Firewall-Regel blockt ausgehend Rockstars Speicher-Server
192.81.241.171. Die Auszahlung kommt trotzdem an, aber der Heist wird nicht als erledigt
gespeichert – so lässt er sich nochmal spielen.
Stand Dezember 2026 (VaultOps gtao-heist-toolkit, r/gtaglitches): dieselbe IP wird weiter
benutzt, für Enhanced und Legacy. Seit einem Patch braucht es bei Cayo Perico, Diamond Casino und
Kortz Center einen längeren Ablauf – steht im Reiter "Anti-Save" im Hub.

Gegenüber dem AHK-Skript dazu:
  - eine Taste (F9) für an/aus, Rückmeldung per Ton (hoch = an, runter = aus, tief = Fehler) –
    über GTA wird nichts eingeblendet
  - prüft nach dem Setzen, ob die Regel wirklich da ist und ob die Windows-Firewall überhaupt an
    ist (sonst wirkt die Regel nicht)
  - geht von selbst aus, wenn GTA zu ist, wenn der Hub beendet wird, und beim Hub-Start, falls
    noch eine Regel vom letzten Mal da ist – sonst würde GTA danach nie mehr speichern
  - erinnert per Ton, wenn es länger als 10 min an ist (danach alle 5 min)
Braucht Adminrechte (hat der Hub).
"""
import subprocess
import threading
import time
import winsound

from Lib import gta, signale
from Lib.protokoll import protokoll

REGEL = "GTA-Hub-Anti-Save"
IP = "192.81.241.171"
ERINNERN_AB = 10 * 60            # s
ERINNERN_ALLE = 5 * 60           # s

seit = 0.0                       # time.time() beim Einschalten, 0 = aus
fehler = ""                      # letzter Fehler bzw. Warnung (für den Reiter)
_lock = threading.Lock()
_erinnert = 0.0


def aktiv() -> bool:
    return bool(seit)


# ==============================================================================
# FIREWALL
# ==============================================================================

def _netsh(*args) -> int:
    """netsh advfirewall firewall … unsichtbar ausführen -> Exit-Code (-1 = ging gar nicht)."""
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", *args], capture_output=True,
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)
        return r.returncode
    except (OSError, subprocess.SubprocessError) as e:
        protokoll(f"Anti-Save: netsh geht nicht: {e!r}")
        return -1


def regel_da() -> bool:
    return _netsh("show", "rule", f"name={REGEL}") == 0


def firewall_an():
    """Windows-Firewall in allen gerade aktiven Netzwerkprofilen an? None = unbekannt."""
    import comtypes
    import comtypes.client
    neu = False
    try:
        try:
            comtypes.CoInitialize()                    # eigener Thread -> COM selbst starten
            neu = True
        except OSError:
            pass                                       # Thread hat COM schon (anderer Modus)
        p = comtypes.client.CreateObject("HNetCfg.FwPolicy2", dynamic=True)
        typen = p.CurrentProfileTypes
        return all(p.FirewallEnabled(b) for b in (1, 2, 4) if typen & b)
    except Exception as e:
        protokoll(f"Anti-Save: Firewall-Zustand unbekannt: {e!r}")
        return None
    finally:
        if neu:
            comtypes.CoUninitialize()


# ==============================================================================
# AN / AUS
# ==============================================================================

def an() -> bool:
    global seit, fehler, _erinnert
    with _lock:
        if seit:
            return True
        _netsh("delete", "rule", f"name={REGEL}")     # Reste weg, sonst gäbe es sie doppelt
        code = _netsh("add", "rule", f"name={REGEL}", "dir=out", "action=block", f"remoteip={IP}")
        if code != 0 or not regel_da():
            fehler = "Firewall-Regel ließ sich nicht setzen (läuft der Hub als Admin?)"
            protokoll(f"Anti-Save: AN fehlgeschlagen (netsh {code})")
            return False
        fw = firewall_an()
        fehler = "Windows-Firewall ist aus – die Sperre wirkt so nicht" if fw is False else ""
        seit = _erinnert = time.time()
    protokoll(f"Anti-Save AN – {IP} geblockt" + (f" – WARNUNG: {fehler}" if fehler else ""))
    return True


def aus(grund: str = "") -> bool:
    global seit, fehler
    with _lock:
        war = bool(seit)
        _netsh("delete", "rule", f"name={REGEL}")
        if regel_da():
            fehler = "Firewall-Regel ließ sich nicht löschen (läuft der Hub als Admin?)"
            protokoll("Anti-Save: AUS fehlgeschlagen – Regel noch da")
            return False
        seit, fehler = 0.0, ""
    if war:
        protokoll("Anti-Save AUS" + (f" ({grund})" if grund else ""))
    return True


def umschalten() -> None:
    """Taste F9 (läuft im Thread des Tastenkürzels)."""
    if seit:
        ok = aus("Taste")
        _ton("aus" if ok else "fehler")
    else:
        ok = an()
        _ton("fehler" if not ok or fehler else "an")
    signale.aktualisieren()


def _ton(art: str) -> None:
    folge = {"an": ((660, 90), (990, 140)), "aus": ((990, 90), (660, 140)),
             "fehler": ((220, 180), (0, 60), (220, 180)), "erinnern": ((990, 80), (0, 80), (990, 80))}[art]
    try:
        for hz, ms in folge:
            if hz:
                winsound.Beep(hz, ms)
            else:
                time.sleep(ms / 1000)
    except RuntimeError:
        pass                                           # kein Tonausgang


# ==============================================================================
# AUFPASSEN (alle 5 s aus dem Hub) + START
# ==============================================================================

def pruefen() -> None:
    """GTA zu -> aus. Lange an -> erinnern. Läuft im Oberflächen-Thread, darum Arbeit im Thread."""
    global _erinnert
    if not seit:
        return
    if not gta.gta_da():
        threading.Thread(target=lambda: (aus("GTA ist zu"), signale.aktualisieren()),
                         name="Anti-Save aus", daemon=True).start()
        return
    jetzt = time.time()
    if jetzt - seit >= ERINNERN_AB and jetzt - _erinnert >= ERINNERN_ALLE:
        _erinnert = jetzt
        protokoll(f"Anti-Save: Erinnerung – seit {round((jetzt - seit) / 60)} min an")
        threading.Thread(target=_ton, args=("erinnern",), name="Anti-Save Ton", daemon=True).start()


def reste_weg() -> None:
    """Beim Hub-Start: Regel vom letzten Mal (Hub abgestürzt/abgeschaltet) wieder entfernen."""
    def lauf():
        if regel_da():
            protokoll("Anti-Save war noch an (vom letzten Mal) – wird ausgeschaltet")
            aus("Hub-Start")
    threading.Thread(target=lauf, name="Anti-Save Reste", daemon=True).start()
