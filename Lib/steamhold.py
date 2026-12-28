"""Hintergrundmodus: Controller-Eingaben kommen in GTA an, auch wenn ein anderes Fenster vorne ist (1.4.0, 26.12.2026).

WARUM ES DAS BRAUCHT
GTA selbst nimmt den Controller auch ohne Fokus an. Steam Input nimmt ihn GTA aber weg: Steam sieht laufend nach, welches
Fenster vorne ist, und lädt dazu eine Belegung. Nachzulesen in <Steam>\\logs\\controller_ui.txt:

  vorne ist …                         Eintrag im Protokoll                                      kommt in GTA etwas an?
  GTA                                 OnFocusWindowChanged to game window type: AppID 3240220   ja
  ein normales Programm               … k_nGameIDControllerConfigs_Desktop, AppID 413080        nein (Desktop-Belegung, oft leer)
  ein Programm mit Adminrechten       Lizard Mode: Privileged process                           ja (Steam hält sich heraus)

Der dritte Fall fiel zuerst auf: Der Hub läuft als Admin, deshalb ging der Controller bei offenem T-Chat weiter.

DER BEFEHL
  steam://forceinputappid/3240220     Belegung von GTA V Enhanced festhalten, egal was vorne ist
  steam://forceinputappid/0           zurück: Steam wählt wieder selbst
Im Protokoll steht dann „OnFocusWindowChanged URL Forcing to window type: k_EWindowTypeGame, 3240220“. Eine Anleitung von
Valve dazu gibt es nicht, andere Programme (z. B. Special K) benutzen ihn auch. Er gilt für ganz Steam und alle Controller,
darum MUSS er wieder zurück: festhalten() und loslassen() zählen mit, wer ihn gerade braucht, und eine Merkdatei räumt auf,
falls der Hub mittendrin abstürzt (aufraeumen() beim nächsten Start).

GEMESSEN (26.12.2026, virtueller Xbox-Controller über ViGEm, GTA nie vorne, Änderung im GTA-Bild; 0 = nichts passiert)
  GTA hinter anderen Fenstern, A, ohne den Befehl       0
  GTA hinter anderen Fenstern, A, mit dem Befehl      162   (GTA ging weiter zu GTA Online)
  GTA hinter anderen Fenstern, Kamera, mit Befehl      43   (ohne Drehen: 1)
  GTA minimiert, Kamera, mit Befehl                    43   (nur minimieren und wieder zeigen: 4)
Das Fenster, das vorne war, blieb jedes Mal vorne. Minimiert liefert GTA aber kein Bild: Wer Menüs lesen muss (Cashflow-Run,
Autos), stellt GTA vorher ohne Fokus neben die Bildschirme (winapi.parken). Auch AFK braucht das: 120 s minimiert = Rauswurf.

WAS ES BRAUCHT
  Steam Input für GTA an (Steam → GTA V Enhanced → Eigenschaften → Controller) und für Eingaben vom Hub den Treiber
  ViGEmBus (Lib\\vigem.py). Läuft GTA ohne Steam (Epic, Rockstar), mischt sich Steam nicht ein – dann schickt der Hub nichts.

EIGENER CONTROLLER
  „Eigener Hardware-Controller bleibt bei GTA“ ist seit 1.4.1 von Anfang an angehakt (Skripte-Seite): echt_takt hält dieselbe Belegung fest, solange GTA läuft. Du steuerst GTA mit deinem
  Controller weiter, während du nebenbei Browser oder Discord bedienst. Dafür braucht es keinen Treiber. Läuft ein Skript, kommt
  deiner nicht in GTA an (seit 1.5.15, Lib\\padbridge.py) und steuert nur, was sonst offen ist. Der Haken geht raus,
  wenn jemand neben GTA ein anderes Spiel mit dem Controller spielen will.
"""
import os
import threading

from . import gta, ini, paths, clock
from .log import protokoll

GTA_APP = "3240220"
MERKER = "steam-held.txt"
NACHLAUF = 1500                  # ms: so lange braucht Steam, bis die Belegung wirklich gilt

_lock = threading.RLock()
_wer = set()
_seit = 0.0
GESTARTET = 60000                # ms: beim Spielstart wählt Steam neu, danach einmal auffrischen
_echt_seit, _echt_frisch = 0.0, False
echt = ini.lesen(paths.daten("hub.ini"), "Hintergrund", "ControllerBleibt", "1") != "0"


def steam_da() -> bool:
    return gta.laeuft("steam.exe")


def _url(app: str) -> None:
    os.startfile(f"steam://forceinputappid/{app}")


def _merker() -> str:
    return paths.daten(MERKER)


def fest() -> bool:
    return bool(_wer)


def haelt(wer: str) -> bool:
    return wer in _wer


def festhalten(wer: str, warten: bool = True) -> bool:
    """wer = Kennung („cashflow“, „afk“, „pad“ …). Mehrere dürfen gleichzeitig, der erste schickt den Befehl."""
    global _seit
    with _lock:
        if not _wer:
            if not steam_da():           # der Befehl würde Steam erst starten – und ohne Steam stört auch keiner
                return False
            try:
                paths.daten_anlegen()
                with open(_merker(), "w", encoding="utf-8") as f:   # erst merken, dann schicken
                    f.write(wer)
                _url(GTA_APP)
            except OSError as e:
                protokoll(f"Hintergrundmodus: Steam nahm den Befehl nicht an ({e!r})")
                return False
            _seit = clock.jetzt()
            protokoll(f"Hintergrundmodus: Steam hält den Controller bei GTA fest ({wer})")
        _wer.add(wer)
        rest = _seit + NACHLAUF - clock.jetzt()
    if warten and rest > 0:
        clock.schlafen(rest)
    return True


def loslassen(wer: str) -> None:
    """Braucht ihn keiner mehr, wählt Steam wieder selbst."""
    with _lock:
        if wer not in _wer:
            return
        _wer.discard(wer)
        if not _wer:
            _zurueck()


def alles_los() -> None:
    """Beim Beenden des Hubs."""
    with _lock:
        if _wer:
            _wer.clear()
            _zurueck()


def echt_setzen(an: bool) -> None:
    global echt
    echt = bool(an)
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "Hintergrund", "ControllerBleibt", "1" if echt else "0")


def echt_takt(gta_laeuft: bool, vorne: bool = False) -> None:
    with _lock:                          # kommt aus zwei Threads: 5-s-Takt und Fokus-Wächter
        _echt_takt(gta_laeuft, vorne)


def _echt_takt(gta_laeuft: bool, vorne: bool) -> None:
    """Alle 5 s aus dem Hub und sofort, wenn GTA den Vordergrund verliert (1.5.9): mit dem Haken bleibt dein Controller bei GTA, solange es läuft. Geschickt wird nur, während GTA nicht vorne
    ist – vorher braucht man es nicht, und im Spiel soll nichts dazwischenfunken."""
    global _echt_seit, _echt_frisch
    if not gta_laeuft or not echt:
        _echt_seit, _echt_frisch = 0.0, False
        loslassen("echt")
        return
    _echt_seit = _echt_seit or clock.jetzt()
    if vorne:
        return
    alt = clock.jetzt() - _echt_seit >= GESTARTET
    if not haelt("echt"):
        neu = not fest()
        if festhalten("echt", False) and neu:
            _echt_frisch = alt
    if haelt("echt") and alt and not _echt_frisch:
        _echt_frisch = True
        try:
            _url(GTA_APP)
        except OSError as e:
            protokoll(f"Hintergrundmodus: Steam nahm den Befehl nicht an ({e!r})")


def _zurueck() -> None:
    try:
        if steam_da():
            _url("0")
        os.remove(_merker())
        protokoll("Hintergrundmodus: Steam wählt den Controller wieder selbst")
    except FileNotFoundError:
        pass
    except OSError as e:                 # Merkdatei bleibt liegen -> der nächste Start versucht es nochmal
        protokoll(f"Hintergrundmodus: Zurückstellen ging nicht ({e!r})")


def aufraeumen(steam_laeuft: bool) -> None:
    """Beim Start des Hubs: lag beim letzten Mal noch etwas fest (Absturz)? Ohne laufendes Steam gilt der Befehl nicht
    mehr – dann nur die Merkdatei weg, sonst ginge Steam dafür auf."""
    with _lock:
        if _wer or not os.path.isfile(_merker()):
            return
        if steam_laeuft:
            _zurueck()
        else:
            try:
                os.remove(_merker())
            except OSError:
                pass
