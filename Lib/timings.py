"""Timings der Tastenfolgen – einstellbar auf der Seite „Debug“ (Wunsch 12.12.).

Zwei Sätze: einer für GTA mit 60 FPS, einer für 120 FPS. Wo GTAs FPS feststehen, ist der Satz fest:
  Makros (F1–F6, M3) – immer 120: du spielst dabei selbst, GTA läuft mit deinen 120 FPS
  Ins Fenster        – 120: die Folge startet im randlosen Vollbild mit 120 FPS
  Zurück ins Vollbild – 60: die Folge startet im Fenster mit 60 FPS
Nur Cashflow nimmt den Satz, der zu GTAs FPS gerade passt (fps_jetzt).

Eine Folge ist eine Liste von Schritten [Taste, Anzahl, Halten ms, Pause ms]. Taste "" = nur warten
(Pause). Ein Wert ist eine einzelne Wartezeit in ms. Die Standardwerte stehen hier im Code (genau die
Zeiten von vorher); in Daten\\timings.json liegen nur deine Änderungen. Geändert wirkt sofort: jede
Folge holt sich ihre Zeiten beim Start neu.

Makros: AutoHotkey-Zeiten wie im alten Hub (1 ms Sleep ≈ 15,6 ms echt, siehe Lib\\zeit.py).
"""
import copy
import json
import os
import threading

from . import pfade

DATEI = pfade.daten("timings.json")
SAETZE = ("60", "120")

# Lesbare Tastennamen -> Tasten-Code (Scan-Codes wie in den Skripten)
TASTEN = {"Esc": "vk1Bsc001", "q": "vk51sc010", "w": "vk57sc011", "a": "vk41sc01E", "s": "vk53sc01F",
          "d": "vk44sc020", "Enter": "vk0Dsc01C", "Space": "vk20sc039", "BackSpace": "vk08sc00E",
          "Up": "vk26sc148", "Down": "vk28sc150", "Right": "vk27sc14D", "M": "vk4Dsc032", "F5": "vk74sc03F"}


def _w(ms):                    # nur warten
    return ["", 1, 0, ms]


# ------------------------------------------------------------------------------
# Standardwerte (= die Zeiten im Code bis 12.12.)
# ------------------------------------------------------------------------------
_H = 50                        # Fenster/Vollbild: Haltezeit je Taste
_NAV, _VOR_OK = 400, 300
_M, _HG, _L, _A, _SAFE = 1500, 3000, 6000, 2000, 7000      # Cashflow: Menü, Hangar, Lager, Agent, Safe


def _cashflow_run():
    s = [["Up", 1, 20, _M], ["Right", 1, 20, _M], ["Enter", 1, 20, _M], ["Up", 1, 20, _M], ["Enter", 1, 20, _M],
         ["Enter", 1, 20, _HG],
         ["Down", 1, 20, _M], ["w", 1, 50, 100], ["Enter", 1, 20, _M], ["Enter", 1, 20, _L]]
    for _ in range(4):
        s += [["Down", 1, 20, _M], ["w", 1, 50, 100], ["Enter", 1, 20, _L]]
    s += [["BackSpace", 1, 20, _M], ["Down", 1, 20, _M], ["w", 1, 50, 100], ["Enter", 1, 20, _M],
          ["Enter", 1, 20, _A], ["Down", 1, 20, _M], ["w", 1, 50, 100], ["Enter", 1, 20, _A],
          ["BackSpace", 1, 20, _M], ["BackSpace", 1, 20, _M], ["BackSpace", 1, 20, _M], ["BackSpace", 1, 20, 20]]
    return s


def _cashflow_safes():
    s = [_w(2000), ["Up", 1, 20, _M], ["Right", 1, 20, _M], ["Enter", 1, 20, _M], ["Enter", 1, 20, _M],
         ["Enter", 1, 20, _SAFE]]
    for _ in range(6):
        s += [["Down", 1, 20, _M], ["w", 1, 50, 100], ["Enter", 1, 20, _SAFE]]
    s += [["BackSpace", 4, 20, _M]]
    return s


# Bereich -> [(id, Name, Art, Standard)]  Art: "folge" oder "wert"
BEREICHE = {
    "allgemein": [
        ("fenster.anfang", "Vollbild/Fenster: Menü bis Bildschirmtyp", "folge", [
            ["BackSpace", 5, _H, 100], _w(3000), ["Esc", 1, _H, 2000], ["q", 3, _H, 600], _w(1200),
            ["Enter", 1, _H, 800], ["s", 6, _H, _NAV], _w(_VOR_OK), ["Enter", 1, _H, 1200], ["s", 3, _H, _NAV]]),
        ("fenster.rein", "Fenster: Bildschirmtyp, Auflösung, FPS 120 → 60", "folge", [
            ["d", 2, _H, _NAV], ["s", 1, _H, _NAV], ["d", 1, _H, _NAV], ["s", 1, _H, _NAV], ["d", 5, _H, _NAV],
            _w(_VOR_OK)]),
        ("fenster.raus", "Vollbild: Bildschirmtyp, FPS 60 → 120", "folge", [
            ["a", 2, _H, _NAV], ["s", 1, _H, _NAV], ["a", 5, _H, _NAV], _w(_VOR_OK)]),
        ("fenster.warnung", "Nach der Leertaste bis zum Hinweis „Verbindungsabbrüche“", "wert", 1500),
        ("fenster.nach_umstellen", "Nach dem Umstellen bis „Einstellungen beibehalten?“", "wert", 1500),
        ("fenster.behalten", "Beibehalten + raus aus dem Menü", "folge", [["Enter", 1, _H, 1200], ["Esc", 3, _H, 700]]),
        ("fenster.verwerfen", "Nicht umgestellt: raus aus dem Menü", "folge", [["Esc", 3, _H, 700]]),
    ],
    "cashflow": [
        ("cashflow.anfang", "Vor jedem Run: Menüs zu", "folge", [["BackSpace", 5, 20, 50]]),
        ("cashflow.run", "Run: Hangar, Lager 1–5, Agenten", "folge", _cashflow_run()),
        ("cashflow.safes", "Safes leeren (jeder 5. Run)", "folge", _cashflow_safes()),
        ("cashflow.afk", "Anti-AFK (Tastatur)", "folge", [["BackSpace", 3, 20, 50], _w(100), ["w", 1, 500, 0],
                                                           ["s", 1, 500, 0]]),
        ("cashflow.fokus", "Nach dem Holen von GTA bis zur ersten Taste (Run)", "wert", 500),
        ("cashflow.fokus_minimiert", "… zusätzlich, wenn GTA minimiert war", "wert", 1500),
        ("cashflow.afk_rein", "Nach dem Holen von GTA bis zur ersten Taste (Anti-AFK)", "wert", 100),
    ],
    "makros": [
        ("makro.f1", "F1 Snack-Menü", "folge", [["BackSpace", 2, 1, 1], ["BackSpace", 1, 1, 50], ["M", 1, 100, 1],
                                                 ["Up", 7, 1, 1], ["Enter", 1, 1, 1], ["Down", 2, 1, 1],
                                                 ["Enter", 1, 1, 1]]),
        ("makro.f2", "F2 Panzerungs-Menü", "folge", [["BackSpace", 2, 1, 1], ["BackSpace", 1, 1, 50], ["M", 1, 30, 1],
                                                      ["Up", 7, 1, 1], ["Enter", 1, 1, 1], ["Down", 1, 1, 1],
                                                      ["Enter", 1, 1, 1], ["Up", 3, 1, 1]]),
        ("makro.f3", "F3 Auto einlagern", "folge", [["BackSpace", 3, 1, 1], ["M", 1, 30, 1], ["Up", 9, 1, 1],
                                                     ["Enter", 1, 1, 1], ["Up", 3, 1, 1], ["Enter", 1, 1, 1],
                                                     ["BackSpace", 3, 1, 1]]),
        ("makro.f5", "F5 Sparrow bestellen", "folge", [["BackSpace", 3, 1, 1], ["M", 1, 30, 1], ["Up", 8, 1, 1],
                                                        ["Enter", 1, 1, 1], ["Up", 2, 1, 1], ["Enter", 1, 1, 1],
                                                        ["Down", 1, 1, 1], ["Enter", 1, 1, 1]]),
        ("makro.f6", "F6 Sparrow einlagern", "folge", [["BackSpace", 3, 1, 1], ["M", 1, 30, 1], ["Up", 8, 1, 1],
                                                        ["Enter", 1, 1, 1], ["Up", 2, 1, 1], ["Enter", 1, 1, 1],
                                                        ["Down", 3, 1, 1], ["Enter", 1, 1, 1], ["Up", 2, 1, 1],
                                                        ["Enter", 1, 1, 1], ["BackSpace", 4, 1, 1]]),
        ("makro.m3", "M3 GTA Instant Stop (echte ms)", "folge", [["F5", 1, 350, 115], ["Esc", 1, 82, 0]]),
    ],
}
_EINTRAG = {e[0]: e for liste in BEREICHE.values() for e in liste}
MAKRO_SATZ = "120"                       # Makros: immer bei deinen 120 FPS

# Makros auf der Seite Debug: je Eintrag ein Punkt unter „Makros“ im Dropdown, darin Untergruppen.
# Neues Makro: Folge oben in BEREICHE["makros"] eintragen und hier in einen Reiter (oder einen neuen) –
# dann steht es automatisch auf der Seite Debug.
#   (Schlüssel, Name im Dropdown, ((Überschrift, Zusatz, (Folge-ids …)), …))
MAKRO_REITER = (
    ("interaktion", "Interaktionsmenü", (
        ("Inventar", "F1 und F2", ("makro.f1", "makro.f2")),
        ("Fahrzeuge", "F3, F5 und F6", ("makro.f3", "makro.f5", "makro.f6")))),
    ("instantstop", "Instant Stop", (
        ("Instant Stop", "mittlere Maustaste – echte Millisekunden, keine AutoHotkey-Zeiten", ("makro.m3",)),)),
)
FENSTER_SATZ = {"rein": "120", "raus": "60"}   # ins Fenster startet bei 120, zurück bei 60

_lock = threading.RLock()
_daten = None                  # {"60": {id: wert}, "120": {...}} – nur Änderungen


def _laden() -> dict:
    global _daten
    with _lock:
        if _daten is None:
            try:
                with open(DATEI, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                d = {}
            _daten = {s: dict(d.get(s, {})) for s in SAETZE}
        return _daten


def _speichern() -> None:
    pfade.daten_anlegen()
    tmp = DATEI + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_daten, f, ensure_ascii=False, indent=1)
    os.replace(tmp, DATEI)


def neu_laden() -> None:
    global _daten
    with _lock:
        _daten = None


def fps_jetzt() -> str:
    """Welcher Satz zu GTA gerade passt: "120" bei 120 FPS (oder mehr), sonst "60". Vom Hub gestartetes GTA
    läuft mit 60 (settings.xml zeigt dann schon wieder deine Werte)."""
    import re
    from Module import gtastart
    try:
        with open(gtastart.MARKER, encoding="utf-8") as f:
            m = f.read()
        if m.startswith("GTA wurde vom Hub") or m.startswith("Cashflow: GTA im Fenstermodus"):
            return "60"                  # vom Hub gestartet bzw. im AFK-Fenster: 60 FPS
    except OSError:
        pass
    try:
        with open(pfade.SETTINGS, encoding="utf-8", errors="replace") as f:
            m = re.search(r'<FrameLimit value="(\d+)"', f.read())
        return "120" if m and int(m.group(1)) >= 100 else "60"
    except OSError:
        return "60"


def standard(id_: str):
    return copy.deepcopy(_EINTRAG[id_][3])


def holen(id_: str, satz: str = ""):
    """Aktuelle Zeiten (Folge = Liste von [Taste, Anzahl, Halten, Pause], Wert = ms)."""
    satz = satz or fps_jetzt()
    d = _laden()
    with _lock:
        if id_ in d.get(satz, {}):
            return copy.deepcopy(d[satz][id_])
    return standard(id_)


def folge(id_: str, satz: str = "") -> list:
    return holen(id_, satz)


def wert(id_: str, satz: str = "") -> int:
    return int(holen(id_, satz))


def geaendert(id_: str, satz: str) -> bool:
    return id_ in _laden().get(satz, {})


def setzen(id_: str, satz: str, neu) -> None:
    d = _laden()
    with _lock:
        if neu == standard(id_):
            d[satz].pop(id_, None)
        else:
            d[satz][id_] = copy.deepcopy(neu)
        _speichern()


def schritt_setzen(id_: str, satz: str, i: int, anzahl: int, halten: int, pause: int) -> None:
    f = holen(id_, satz)
    f[i][1:] = [max(1, int(anzahl)), max(0, int(halten)), max(0, int(pause))]
    setzen(id_, satz, f)


def zuruecksetzen(id_: str, satz: str) -> None:
    d = _laden()
    with _lock:
        d[satz].pop(id_, None)
        _speichern()


def alle_zuruecksetzen(satz: str) -> None:
    d = _laden()
    with _lock:
        d[satz] = {}
        _speichern()


def dauer(f: list) -> int:
    """Ungefähre Dauer einer Folge in ms (ohne Tastenpausen der Senderoutine)."""
    return sum(n * (h + p) for _, n, h, p in f)
