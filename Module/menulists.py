"""Auswahlfelder im Interaktionsmenü, zum Beispiel „Outfit < Scuba >“: einlesen, was zur Wahl steht, und eins davon nehmen (2.0).

  aircraft  – Fahrzeuge verwalten > Luftfahrzeug
  service   – Fahrzeuge verwalten > Spezialfahrzeug
  outfit    – Aussehen > Outfit

Das Eingelesene liegt je Konto in data\\menu-lists.json. Gewählt wird, was GTA gerade wirklich anzeigt: Der Hub blättert mit Pfeil rechts,
bis der Name dasteht, und drückt erst dann Enter."""
import json
import threading

from Lib import clock, files, gtalist, gtamenu, hotkeys, ocr, paths, sendkeys, signals, timings, winapi
from Lib.language import ue
from Lib.log import protokoll

from . import cars, menuwalk, vehicles

DATEI = paths.daten("menu-lists.json")
ARTEN = {"aircraft": (("vehicles", "aircraft"), ["Up", 9], ["Down", 1]), "service": (("vehicles", "service"), ["Up", 9], ["Down", 2]),
         "outfit": (("appearance", "outfit"), ["Up", 6], ["Down", 3])}
HOECHSTENS = 60                  # so viele Einträge blättert er durch
NAMENLOS = "•"                   # Outfit, dessen Name aus einem einzigen Zeichen besteht: das liest Windows nicht
RUHE = 250                       # ms: so lange darf ein neuer Name zum Erscheinen brauchen

laeuft = ""                      # Art, die gerade gelesen oder gewählt wird
abbruch = False
_lock = threading.Lock()
_stand = None


def _alle() -> dict:
    global _stand
    if _stand is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                _stand = json.load(f)
        except (OSError, ValueError):
            _stand = {}
    return _stand


def liste(art: str) -> list:
    return list(_alle().get(cars.konto(), {}).get(art, []))


def _merken(art: str, namen: list) -> None:
    d = _alle()
    d.setdefault(cars.konto(), {})[art] = namen
    paths.daten_anlegen()
    with open(DATEI + ".neu", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    files.tauschen(DATEI + ".neu", DATEI)


def stopp() -> None:
    global abbruch
    abbruch = True


# --- in GTA -------------------------------------------------------------------------------------------------------------
def _wert(gang, art: str) -> tuple:
    """(was gerade zwischen den Pfeilen steht, blass = gibt es gerade nicht)"""
    x = gtalist.bild(gang.g)
    t, blass = gtalist.wert(*x) if x else ("", False)
    return (vehicles.richtig(t.replace("owille", "oxville")) if art != "outfit" else t or NAMENLOS), blass


def _naechster(gang, art: str, jetzt: tuple, taste: str = "Right") -> tuple:
    """Einen weiter -> neuer Wert. Zweimal gleich gelesen, damit kein Zwischenbild zählt."""
    gang.taste(taste, 14, 40)
    ende, vorher = clock.jetzt() + RUHE, None
    while True:
        w = _wert(gang, art)
        if w == vorher and w != jetzt or clock.jetzt() > ende:
            return w
        vorher = w


def _gleich(a: str, b: str) -> bool:
    return a == b or NAMENLOS not in (a, b) and gtamenu.gleich(a, b) > .93


def _hin(gang, art: str) -> None:
    weg, oben, unten = ARTEN[art]
    gang.zu()
    gang.spielen([["M", 1, 14, 14], [*oben, 14, 14], ["Enter", 1, 14, 14], [*unten, 14, 14]], weg[:1])
    gang.auf_zeile(weg[1])


def _lesen(gang, art: str) -> str:
    _hin(gang, art)
    werte = [_wert(gang, art)]
    while len(werte) < HOECHSTENS:
        w = _naechster(gang, art, werte[-1])
        if any(_gleich(w[0], x[0]) for x in (werte[0], werte[-1])):
            break                                        # einmal rum, oder es geht nicht weiter
        werte.append(w)
    da = [n for n, blass in werte if n and not blass] or [n for n, _b in werte if n]      # blass: gehört dir nicht, oder gerade geht keins
    _merken(art, list(dict.fromkeys(da)))
    return ue("{1} eingelesen", len(da))


def _nehmen(gang, art: str, name: str) -> str:
    _hin(gang, art)
    w = erster = _wert(gang, art)
    for _ in range(HOECHSTENS):
        if w[0] == name or gtalist.passt(w[0], (name,)):
            break
        w = _naechster(gang, art, w)
        if _gleich(w[0], erster[0]):
            raise menuwalk.NichtDa(name)
    if w[1]:
        raise menuwalk.Gesperrt(gang.grund())
    gang.taste("Enter", 14, 60)
    return ue("{1} angefordert", name) if art != "outfit" else ue("{1} angezogen", name)


# --- Ablauf -------------------------------------------------------------------------------------------------------------
def einlesen(art: str) -> None:
    _starten(art, lambda gang: _lesen(gang, art))


def nehmen(art: str, name: str) -> None:
    _starten(art, lambda gang: _nehmen(gang, art, name))


def _starten(art: str, arbeit) -> None:
    global laeuft, abbruch
    with _lock:
        if laeuft:
            return
        laeuft, abbruch = art, False
    threading.Thread(target=_lauf, args=(arbeit,), name="Auswahlliste", daemon=True).start()


def _lauf(arbeit) -> None:
    global laeuft
    g = winapi.gta_fenster()
    hotkeys.kuerzel.sperren("makro", stopp, leise=True)
    try:
        if not g:
            return signals.info(ue("GTA läuft nicht"))
        if not winapi.ist_aktiv(g):
            sendkeys.win_activate(g, timings.wert("makro.sys_aktivieren", timings.MAKRO_SATZ))
        if not ocr.starten():
            return signals.info(ue("Die Texterkennung geht gerade nicht"))
        gang = menuwalk.Gang(g, lambda: not abbruch)
        try:
            text = arbeit(gang)
        except menuwalk.Gesperrt as e:
            text = str(e) or ue("Das geht in GTA gerade nicht")
        except menuwalk.NichtDa as e:
            text = ue("„{1}“ steht gerade nicht im Menü", str(e))
        gang.zu()
        protokoll(f"Auswahlliste {laeuft}: {text}")
        signals.info(text, 3000)
    except menuwalk.Halt:
        protokoll(f"Auswahlliste {laeuft}: abgebrochen")
    finally:
        hotkeys.kuerzel.entsperren("makro", leise=True)
        laeuft = ""
        signals.aktualisieren()
