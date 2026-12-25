"""Ränge von Leuten mit Sonderfarbe (1.1.92, Wunsch 23.12.): Booster & Co. verdecken im Chat die Farbe des Rangs. Im
Discord-Profil stehen aber alle Rollen – der Hub liest sie dort einmal nach (kanal.profil_schritt) und merkt sich hier
das Ergebnis je Name. Wer sich umbenennt, wird unter dem neuen Namen neu nachgesehen."""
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
NICHT_DA = 25                            # s: Name gerade nicht gut anklickbar -> bald nochmal, solange andere dran
FEHL_PAUSE = (60, 300, 1800, 7200)       # s: so lange nach dem 1./2./3. … Fehlversuch warten
_lock = threading.Lock()
_daten = None                            # Name -> [Rangname oder "", Zeitpunkt]
_kerne = [None, {}]                      # Name ohne Zeichen und Emojis -> Rangname
_fehl = {}                               # Name -> (Zahl, Zeitpunkt)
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


def faellig(name: str) -> bool:
    e, f = _laden().get(name), _fehl.get(name)
    if f and time.time() - f[1] < (FEHL_PAUSE[min(f[0], len(FEHL_PAUSE)) - 1] if f[0] else NICHT_DA):
        return False
    return e is None or time.time() - e[1] > FRISCH


def fehlversuch(name: str, zaehlt: bool = True) -> None:
    _fehl[name] = (_fehl.get(name, (0, 0))[0] + bool(zaehlt), time.time())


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
    return alt != r
