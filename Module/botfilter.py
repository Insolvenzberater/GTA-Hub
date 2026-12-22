"""1.1.81 (Wunsch 23.12.): überflüssige Bot-Nachrichten nicht im Chat zeigen – ohne feste Themenliste.

- Sitzungs-Karten („LIVE · Session 1“ / „UPDATED · Session 1“ mit Session ID und Party ID): aus der Zeit vor den
  Discord-Einladungen, im Chat nie nötig -> immer weg.
- Aushänge, die ein Bot immer wieder gleich postet (z. B. eine Spoiler-Erinnerung): der erste ist zu sehen, gleiche
  danach WIEDER_NACH lang nicht. Hört der Aushang auf oder kommt ein neuer, muss am Hub nichts geändert werden.
Alles andere von Bots bleibt: @everyone/@here, Commend-Karten, GTA-Einladungen, kurze Meldungen.
"""
import hashlib
import json
import os
import re
import threading

from Lib import pfade
from Lib.protokoll import protokoll

DATEI = pfade.daten("bot-aushaenge.json")
WIEDER_NACH = 7 * 24 * 3600 * 1000       # ms: so lange gilt derselbe Aushang als schon gezeigt
MERKEN = 300
LANG_AB, GESAMT_AB = 20, 100             # nur richtige Texte vergleichen, nie „2 commendations sent“ & Co.

APP = re.compile(r"\b(?:app|bot)\b", re.I)
SITZUNG = (re.compile(r"\bsession\s*id\b", re.I), re.compile(r"\bparty\s*id\b", re.I))
NIE = re.compile(r"@everyone|@here|commend|nur du sehen|only you can see|only visible to you", re.I)
_NEBENBEI = re.compile(r"reaktion|reaction", re.I)

_lock = threading.Lock()
_gezeigt = None                          # Fingerabdruck -> Nachrichten-ID des gezeigten Aushangs
_gemeldet = set()


def ist_sitzung(texte: list) -> bool:
    """Texte der Karte -> Sitzungs-Karte?"""
    alles = " ".join(texte)
    return all(m.search(alles) for m in SITZUNG)


def abdruck(texte: list) -> str:
    """Fingerabdruck eines Aushangs ("" = zu kurz oder soll nie weg). Zahlen, Zeiten und Reaktionen zählen nicht."""
    if any(NIE.search(t) for t in texte):
        return ""
    lang = sorted({re.sub(r"[\W\d_]+", " ", t).strip().lower() for t in texte
                   if len(t.strip()) >= LANG_AB and not _NEBENBEI.search(t)} - {""})
    if sum(len(t) for t in lang) < GESAMT_AB:
        return ""
    return hashlib.sha1("|".join(lang).encode("utf-8")).hexdigest()[:20]


def _laden() -> dict:
    global _gezeigt
    if _gezeigt is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                _gezeigt = {str(k): int(v) for k, v in json.load(f).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            _gezeigt = {}
    return _gezeigt


def _sichern() -> None:
    for k in sorted(_gezeigt, key=_gezeigt.get)[:-MERKEN]:
        del _gezeigt[k]
    try:
        os.makedirs(os.path.dirname(DATEI), exist_ok=True)
        with open(DATEI, "w", encoding="utf-8") as f:
            json.dump(_gezeigt, f)
    except OSError:
        pass


def markieren(nachrichten: list) -> None:
    """Setzt n["weg"] bei Nachrichten, die der Chat nicht zeigen soll (Reihenfolge alt -> neu)."""
    with _lock:
        neu = False
        for n in nachrichten:
            nid = n.get("id") or ""
            if not nid.isdigit():
                continue
            grund = ""
            if n.get("sitzung"):
                grund = "Sitzungs-Karte"
            elif n.get("aushang"):
                da, i = _laden().get(n["aushang"]), int(nid)
                # Discord-IDs sind Zeitstempel (obere Bits = ms)
                if da is None or (i >> 22) - (da >> 22) >= WIEDER_NACH:
                    _gezeigt[n["aushang"]] = i
                    neu = True
                elif i > da:
                    grund = "gleicher Aushang wie neulich"
            if grund:
                n["weg"] = True
                if nid not in _gemeldet:
                    _gemeldet.add(nid)
                    protokoll(f"Chat: Bot-Nachricht {n.get('zeit', '')} ausgeblendet ({grund})")
        if neu:
            _sichern()
