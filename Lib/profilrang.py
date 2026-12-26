"""Ränge von Leuten mit Sonderfarbe (1.1.92, Wunsch 23.12.): Booster & Co. verdecken im Chat die Farbe des Rangs. Im
Discord-Profil stehen aber alle Rollen – der Hub liest sie dort einmal nach (kanal.profil_schritt) und merkt sich hier
das Ergebnis je Name. Wer sich umbenennt, wird unter dem neuen Namen neu nachgesehen.

1.3.7 (Wunsch 26.12.): Namen ohne bekannten Rang werden gesammelt (auch über einen Neustart), samt der Nachrichten, bei
denen man sie anklicken kann. Abgearbeitet wird die Liste nur in ruhigen Momenten."""
import json
import os
import threading
import time

from . import pfade, raenge
from .dateien import tauschen
from .protokoll import protokoll

DATEI = pfade.daten("raenge.json")
FRISCH = 3 * 86400                       # s: danach nochmal nachsehen (inzwischen aufgestiegen?)
MAX = 400
OFFEN_DATEI = pfade.daten("raenge-offen.json")
OFFEN_MAX = 40                           # so viele Namen warten höchstens
OFFEN_ALT = 24 * 3600                    # s: ältere Nachrichten sind zu weit oben
OFFEN_IDS = 4                            # Nachrichten je Name
OFFEN_TAKT = 20                          # s: höchstens so oft speichern
NICHT_DA = (8, 8, 20, 60, 300)           # s: Name gerade nicht gut anklickbar -> bald nochmal, dann immer seltener
FEHL_PAUSE = (60, 300, 1800, 7200)       # s: so lange nach dem 1./2./3. … Fehlversuch warten
_lock = threading.Lock()
_daten = None                            # Name -> [Rangname oder "", Zeitpunkt]
_kerne = [None, {}]                      # Name ohne Zeichen und Emojis -> Rangname
_fehl = {}                               # Name -> (Fehlversuche, Zeitpunkt, wie oft nicht anklickbar)
_offen = None                            # Name -> [Nachrichten-IDs (neueste zuerst), Zeitpunkt]
_offen_stand = [False, 0.0]              # geändert? wann zuletzt gespeichert
_nach_name = {r.name: r for r in raenge.RAENGE.values()}


def _laden() -> dict:
    global _daten
    if _daten is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                d = json.load(f)
            _daten = {str(k): [str(v[0]), float(v[1])] for k, v in d.items()}
        except (OSError, ValueError, TypeError, AttributeError, IndexError):
            _daten = {}
    return _daten


def _kern(name: str) -> str:
    return "".join(c for c in name.casefold() if c.isalnum())


def rang(name: str):
    e = _laden().get(name)
    if e:
        return _nach_name.get(e[0])
    # 1.3.4: „Name 🎄“ und „Name“ sind dieselbe Person – der bekannte Rang gilt, bis das neue Profil gelesen ist
    k = _kern(name)
    if len(k) < 4:
        return None
    d = _laden()
    if _kerne[0] != (id(d), len(d)):
        _kerne[:] = [(id(d), len(d)), {_kern(n): v[0] for n, v in sorted(list(d.items()), key=lambda x: x[1][1])}]
    return _nach_name.get(_kerne[1].get(k))


def unbekannt(name: str) -> bool:
    e = _laden().get(name)
    return e is None or time.time() - e[1] > FRISCH


def faellig(name: str) -> bool:
    f = _fehl.get(name)
    if f and time.time() - f[1] < (FEHL_PAUSE[min(f[0], len(FEHL_PAUSE)) - 1] if f[0]
                                   else NICHT_DA[min(f[2], len(NICHT_DA)) - 1]):
        return False
    return unbekannt(name)


def _offen_laden() -> dict:
    global _offen
    if _offen is None:
        try:
            with open(OFFEN_DATEI, encoding="utf-8") as f:
                _offen = {str(k): [[str(i) for i in v[0] if str(i).isdigit()], float(v[1])] for k, v in json.load(f).items()}
        except (OSError, ValueError, TypeError, AttributeError, IndexError):
            _offen = {}
    return _offen


def vormerken(name: str, ids) -> None:
    """Der Rang fehlt noch: für einen ruhigen Moment merken. ids = Nachrichten der Person."""
    d = _offen_laden()
    alt = d.get(name, [[], 0.0])[0]
    neu = sorted(set(alt) | {i for i in ids if i.isdigit()}, key=int, reverse=True)[:OFFEN_IDS]
    if neu and neu != alt:
        d[name] = [neu, time.time()]
        _offen_stand[0] = True


def vergessen(name: str) -> None:
    if _offen_laden().pop(name, None) is not None:
        _offen_stand[0] = True


def offene() -> dict:
    """Wartende Namen -> Nachrichten-IDs, die neuesten zuerst."""
    d, jetzt = _offen_laden(), time.time()
    for n in [n for n, v in d.items() if jetzt - v[1] > OFFEN_ALT or not unbekannt(n)]:
        vergessen(n)
    for n in sorted(d, key=lambda n: d[n][1])[:max(0, len(d) - OFFEN_MAX)]:
        vergessen(n)
    return {n: list(d[n][0]) for n in sorted(d, key=lambda n: d[n][1], reverse=True)}


def offene_speichern(sofort: bool = False) -> None:
    if not _offen_stand[0] or not sofort and time.time() - _offen_stand[1] < OFFEN_TAKT:
        return
    _offen_stand[:] = [False, time.time()]
    try:
        with open(OFFEN_DATEI + ".neu", "w", encoding="utf-8") as f:
            json.dump(_offen_laden(), f, ensure_ascii=False, indent=1)
        tauschen(OFFEN_DATEI + ".neu", OFFEN_DATEI)
    except OSError as e:
        protokoll(f"Ränge: Warteliste speichern ging nicht ({e!r})")


def fehlversuch(name: str, zaehlt: bool = True) -> None:
    f = _fehl.get(name, (0, 0, 0))
    _fehl[name] = (f[0] + bool(zaehlt), time.time(), f[2] + (not zaehlt))


def merken(name: str, r) -> bool:
    """r = Rang oder None (hat keinen). -> True, wenn sich die Anzeige ändert."""
    alt = rang(name)
    with _lock:
        d = _laden()
        d[name] = [r.name if r else "", time.time()]
        for k in sorted(d, key=lambda x: d[x][1])[:max(0, len(d) - MAX)]:
            del d[k]
        _kerne[0] = None
        text = json.dumps(d, ensure_ascii=False, indent=1)
        _fehl.pop(name, None)
        try:
            with open(DATEI + ".neu", "w", encoding="utf-8") as f:
                f.write(text)
            tauschen(DATEI + ".neu", DATEI)
        except OSError as e:
            protokoll(f"Ränge: Speichern ging nicht ({e!r})")
    vergessen(name)
    return alt != r
