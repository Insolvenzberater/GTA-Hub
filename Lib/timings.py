"""Timings der Tastenfolgen – einstellbar auf der Seite Wartezeiten (Wunsch 12.12.).

Zwei Sätze: einer für GTA mit 60 FPS, einer für 120 FPS. Wo GTAs FPS feststehen, ist der Satz fest:
  Makros (F1–F6, M4) – immer 120: du spielst dabei selbst, GTA läuft mit deinen 120 FPS
  Ins Fenster        – 120: die Folge startet im randlosen Vollbild mit 120 FPS
  Zurück ins Vollbild – 60: die Folge startet im Fenster mit 60 FPS
Nur Cashflow nimmt den Satz, der zu GTAs FPS gerade passt (fps_jetzt).

Eine Folge ist eine Liste von Schritten [Taste, Anzahl, Halten ms, Pause ms]. Taste "" = nur warten
(Pause). Ein Wert ist eine einzelne Wartezeit in ms. Die Standardwerte stehen hier im Code (genau die
Zeiten von vorher); in data\\timings.json liegen nur deine Änderungen. Geändert wirkt sofort: jede
Folge holt sich ihre Zeiten beim Start neu.

Alle Zeiten sind echte Millisekunden: Halten = Taste runter bis hoch, Pause = Taste hoch bis zur nächsten.
"""
import copy
import json
import os
import threading

from . import files, custommacros, paths

DATEI = paths.daten("timings.json")
SAETZE = ("60", "120")

# Lesbare Tastennamen -> Tasten-Code (Scan-Codes wie in den Skripten)
TASTEN = {"Esc": "vk1Bsc001", "q": "vk51sc010", "w": "vk57sc011", "a": "vk41sc01E", "s": "vk53sc01F",
          "d": "vk44sc020", "Enter": "vk0Dsc01C", "Space": "vk20sc039", "BackSpace": "vk08sc00E",
          "Up": "vk26sc148", "Down": "vk28sc150", "Right": "vk27sc14D", "M": "vk4Dsc032", "F5": "vk74sc03F"}
# Weitere Tasten für die Seite Wartezeiten (Buchstaben/Zahlen ohne Scan-Code: Windows nimmt den deines Layouts)
for _c in "abcdefghijklmnopqrstuvwxyz":
    TASTEN.setdefault(_c, "vk%02X" % ord(_c.upper()))
TASTEN["m"] = TASTEN["M"]
for _i in range(10):
    TASTEN[str(_i)] = "vk%02X" % (0x30 + _i)
for _i, _sc in enumerate((0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0x40, 0x41, 0x42, 0x43, 0x44, 0x57, 0x58)):
    TASTEN.setdefault(f"F{_i + 1}", "vk%02Xsc%03X" % (0x70 + _i, _sc))
TASTEN.update({"Tab": "vk09sc00F", "Left": "vk25sc14B", "Shift": "vkA0sc02A", "Ctrl": "vkA2sc01D",
               "Alt": "vkA4sc038", "Linksklick": "lbutton", "Rechtsklick": "rbutton", "Mittelklick": "mbutton",
               "Maustaste 4": "xbutton1", "Maustaste 5": "xbutton2"})
# Auswahl im Tasten-Menü der Seite Wartezeiten
TASTEN_GRUPPEN = (
    ("Menü", ("Enter", "BackSpace", "Esc", "Space", "Tab")),
    ("Pfeile", ("Up", "Down", "Left", "Right")),
    ("Buchstaben", tuple("abcdefghijklmnopqrstuvwxyz")),
    ("Zahlen", tuple("0123456789")),
    ("F-Tasten", tuple(f"F{_i}" for _i in range(1, 13))),
    ("Sondertasten", ("Shift", "Ctrl", "Alt")),
    ("Maus", ("Linksklick", "Rechtsklick", "Mittelklick", "Maustaste 4", "Maustaste 5")),
)


def _w(ms):                    # nur warten
    return ["", 1, 0, ms]


# ------------------------------------------------------------------------------
# Standardwerte in echten ms. Bis 12.12. standen hier AutoHotkey-Zeiten (Sleep in 15,6-ms-Schritten
# plus 15,6 ms Tastenpause nach jedem Runter/Hoch). Umgerechnet auf die Dauer, die GTA wirklich bekam,
# auf 5 ms gerundet; Werte ab 1 s blieben (Unterschied unter 16 ms).
_H = 65                        # Fenster/Vollbild: Haltezeit je Taste (vorher 50 AHK)
# 24.12. in GTA gemessen (120 FPS, 1440p), kürzeste Zeit, die immer ankam -> hier mit Reserve:
#   nach dem Reintabben 0 ms (auch minimiert) · Handy hoch bis Rechts 460 · Vinewood-App offen nach 620–700
#   Hoch/Runter bis Enter 50–60 · Pausenmenü: Reiter 150, Einstellungen S 150 (100 verschluckt GTA)
_NAV, _VOR_OK = 250, 200       # Einstellungen im Pausenmenü (vorher 420 / 295)
_HANDY, _APP = 700, 1000       # Handy hochholen, App öffnen (vorher 1500)
_HG, _L, _A, _SAFE = 3000, 6000, 2000, 7000      # Cashflow: Hangar, Lager, Agent, Safe (Obergrenzen)
_MN = 400                      # Cashflow: Hoch/Runter/Menü-Enter (vorher 800). Verschluckte Runter/Enter
                               # erkennt der Hub per Markierung/Texterkennung und drückt nach.
_CH = 30                       # Cashflow: Haltezeit je Taste (vorher 20 AHK)


def _cashflow_run():
    s = [["Up", 1, _CH, _HANDY], ["Right", 1, _CH, _MN], ["Enter", 1, _CH, _APP], ["Up", 1, _CH, _MN], ["Enter", 1, _CH, _MN],
         ["Enter", 1, _CH, _HG],
         ["Down", 1, _CH, _MN], ["w", 1, 65, 115], ["Enter", 1, _CH, _MN], ["Enter", 1, _CH, _L]]
    for _ in range(4):
        s += [["Down", 1, _CH, _MN], ["w", 1, 65, 115], ["Enter", 1, _CH, _L]]
    s += [["BackSpace", 1, _CH, _MN], ["Down", 1, _CH, _MN], ["w", 1, 65, 115], ["Enter", 1, _CH, _MN],
          ["Enter", 1, _CH, _A], ["Down", 1, _CH, _MN], ["w", 1, 65, 115], ["Enter", 1, _CH, _A],
          ["BackSpace", 1, _CH, _MN], ["BackSpace", 1, _CH, _MN], ["BackSpace", 1, _CH, _MN], ["BackSpace", 1, _CH, 35]]
    return s


def _cashflow_safes():
    s = [_w(600), ["Up", 1, _CH, _HANDY], ["Right", 1, _CH, _MN], ["Enter", 1, _CH, _APP], ["Enter", 1, _CH, _MN],
         ["Enter", 1, _CH, _SAFE]]
    for _ in range(6):
        s += [["Down", 1, _CH, _MN], ["w", 1, 65, 115], ["Enter", 1, _CH, _SAFE]]
    s += [["BackSpace", 4, _CH, _MN]]
    return s


_TIPP = 5                        # Runter/Hoch im Mechaniker-Menü nur antippen (13.12.: 30 ms ließ die Markierung springen).
                                 # Handy-Tasten (autos.handy/kontakt) bleiben 30 ms – 5 ms verpasst das Handy (kürzer als ein Bild).

def _sonder(id_: str, name: str, *schritte) -> tuple:
    """Interaktionsmenü (11 Punkte) -> Sonderfahrzeuge (4.) -> dort weiter -> Menü zu. Bestellen steht überall ganz oben, darum reicht
    2x Enter, nur der Oppressor steckt im Terrorbyte zwei tiefer."""
    return "makro." + id_, name, "folge", [["BackSpace", 5, 30, 30], ["M", 1, 45, 30], ["Up", 8, 30, 30], ["Enter", 1, 30, 30],
                                           *([t, n, 30, 30] for t, n in schritte), ["BackSpace", 5, 30, 30]]


# Reihenfolge in GTA: Yacht, Mobile Kommandozentrale, Avenger, Terrorbyte, Kosatka, LSD-Labor – immer der kürzere Weg, von der Yacht aus
_SONDERFAHRZEUGE = (_sonder("mk2", "Oppressor Mk II bestellen", ("Down", 3), ("Enter", 1), ("Down", 2), ("Enter", 1)),
                    _sonder("terrorbyte", "Terrorbyte bestellen", ("Down", 3), ("Enter", 2)),
                    _sonder("moc", "Mobile Kommandozentrale bestellen", ("Down", 1), ("Enter", 2)),
                    _sonder("avenger", "Avenger bestellen", ("Down", 2), ("Enter", 2)),
                    _sonder("kosatka", "Kosatka bestellen", ("Up", 2), ("Enter", 2)),
                    _sonder("labor", "LSD-Labor bestellen", ("Up", 1), ("Enter", 2)))

# Bereich -> [(id, Name, Art, Standard)]  Art: "folge" oder "wert"
BEREICHE = {
    "allgemein": [
        ("fenster.anfang", "Vollbild/Fenster: Menü bis Bildschirmtyp", "folge", [
            ["BackSpace", 5, _H, 125], _w(600), ["Esc", 1, _H, 900], ["q", 3, _H, 300], _w(300),
            ["Enter", 1, _H, 600], ["s", 6, _H, _NAV], _w(_VOR_OK), ["Enter", 1, _H, 700], ["s", 3, _H, _NAV]]),
        ("fenster.rein", "Fenster: Bildschirmtyp, Auflösung, FPS 120 → 60", "folge", [
            ["d", 2, _H, _NAV], ["s", 1, _H, _NAV], ["d", 1, _H, _NAV], ["s", 1, _H, _NAV], ["d", 5, _H, _NAV],
            _w(_VOR_OK)]),
        ("fenster.raus", "Vollbild: Bildschirmtyp, FPS 60 → 120", "folge", [
            ["a", 2, _H, _NAV], ["s", 1, _H, _NAV], ["a", 5, _H, _NAV], _w(_VOR_OK)]),
        ("fenster.warnung", "Nach der Leertaste bis zum Hinweis „Verbindungsabbrüche“", "wert", 1500),
        ("fenster.nach_umstellen", "Nach dem Umstellen bis „Einstellungen beibehalten?“", "wert", 1500),
        ("fenster.behalten", "Beibehalten + raus aus dem Menü", "folge", [["Enter", 1, _H, 800], ["BackSpace", 3, _H, 450]]),
        ("fenster.verwerfen", "Nicht umgestellt: raus aus dem Menü", "folge", [["BackSpace", 3, _H, 450]]),
        # Systemzeiten (türkis auf der Seite Wartezeiten): Fenster-Befehle und Warten, keine Tasten
        ("fenster.sys_aktivieren", "Aktivieren", "wert", 110),
        ("fenster.sys_fokus", "Fokus", "wert", 110),
        ("fenster.sys_ankommen", "Ankommen", "wert", 150),
        ("fenster.sys_schieben", "Verschieben", "wert", 500),
        ("fenster.sys_takt", "Prüftakt", "wert", 250),
        ("fenster.sys_limit", "Zeitlimit", "wert", 10000),
        ("fenster.sys_zurueck", "Zurückholen", "wert", 500),
    ],
    "cashflow": [
        ("cashflow.anfang", "Vor jedem Run: Menüs zu", "folge", [["BackSpace", 5, _CH, 65]]),
        ("cashflow.run", "Run: Hangar, Lager 1–5, Agenten", "folge", _cashflow_run()),
        ("cashflow.safes", "Safes leeren (jeder 5. Run)", "folge", _cashflow_safes()),
        ("cashflow.afk", "Anti-AFK (Tastatur)", "folge", [["BackSpace", 3, _CH, 65], _w(110), ["w", 1, 515, 15],
                                                           ["s", 1, 515, 15]]),
        ("cashflow.fokus", "Nach dem Holen von GTA bis zur ersten Taste (Run)", "wert", 150),
        ("cashflow.fokus_minimiert", "… zusätzlich, wenn GTA minimiert war", "wert", 350),
        ("cashflow.afk_rein", "Nach dem Holen von GTA bis zur ersten Taste (Anti-AFK)", "wert", 110),
        ("cashflow.sys_aktivieren", "Aktivieren", "wert", 110),
        ("cashflow.sys_lesen", "Lesen", "wert", 1500),
        ("cashflow.sys_navi", "Navi", "wert", 600),
        ("cashflow.sys_leer", "Leer", "wert", 0),
        ("cashflow.sys_belegt", "Belegt", "wert", 0),
        ("cashflow.sys_fertig", "Fertig", "wert", 300),
        ("cashflow.sys_pruef", "Prüftakt", "wert", 100),
        ("cashflow.sys_nochmal", "Nochmal", "wert", 1500),
        ("cashflow.sys_fokus", "Fokus", "wert", 110),
    ],
    "autos": [
        ("autos.anfang", "Menüs zu", "folge", [["BackSpace", 5, _CH, 65]]),
        ("autos.handy", "Handy auf, zu den Kontakten", "folge", [["Up", 1, _CH, _HANDY], ["Right", 1, _CH, 300],
                                                                 ["Up", 1, _CH, 300], ["Enter", 1, _CH, 700]]),
        ("autos.kontakt", "Hoch bis zum Mechaniker (Anzahl = Seite Autos)", "folge", [["Up", 3, _CH, 300]]),
        ("autos.anrufen", "Mechaniker anrufen", "folge", [["Enter", 1, _CH, 0]]),
        # Scan (13.12., live erkundet): M -> 9× Hoch = „Fahrzeuge verwalten“ -> Enter -> 2× Hoch = „Fahrzeugstandorte“
        ("autos.interaktion", "Fahrzeugstandorte öffnen (Interaktionsmenü)", "folge",
         [["M", 1, _CH, 350], ["Up", 9, _CH, 120], ["Enter", 1, _CH, 700], ["Up", 2, _CH, 150], ["Enter", 1, _CH, 0]]),
        ("autos.runter", "Eine Zeile runter (Mechaniker)", "folge", [["Down", 1, _TIPP, 150]]),
        ("autos.hoch", "Eine Zeile hoch (Mechaniker, kürzerer Weg beim Anfordern)", "folge", [["Up", 1, _TIPP, 150]]),
        # Fahrzeugstandorte: 30 ms landen genau (13.12. live: 7, 6 und 11× Runter jeweils exakt)
        ("autos.s_runter", "Eine Zeile runter (Fahrzeugstandorte)", "folge", [["Down", 1, _CH, 150]]),
        ("autos.s_hoch", "Eine Zeile hoch (Fahrzeugstandorte, Listen über 10)", "folge", [["Up", 1, _CH, 150]]),
        ("autos.vor_enter", "Nach Runter bis Enter", "wert", 300),
        ("autos.waehlen", "Garage / Auto wählen", "folge", [["Enter", 1, _CH, 0]]),
        ("autos.zurueck", "Zurück zur Garagenliste", "folge", [["BackSpace", 1, _CH, 0]]),
        ("autos.schliessen", "Menü schließen", "folge", [["BackSpace", 3, _CH, 300]]),
        ("autos.fokus", "Nach dem Holen von GTA bis zur ersten Taste", "wert", 150),
        ("autos.sys_aktivieren", "Aktivieren", "wert", 110),
        ("autos.sys_fokus", "Fokus", "wert", 110),
        ("autos.sys_takt", "Prüftakt", "wert", 60),
        ("autos.sys_anruf", "Anruf", "wert", 20000),
        ("autos.sys_menue", "Menü", "wert", 4000),
        ("autos.sys_navi", "Navi", "wert", 1500),
        ("autos.sys_tipp", "Nachtippen", "wert", 500),
        ("autos.sys_ruhe", "Ruhe", "wert", 250),
    ],
    "makros": [
        ("makro.f1", "F1 Snack-Menü", "folge", [["BackSpace", 2, 30, 30], ["BackSpace", 1, 30, 65], ["M", 1, 125, 30],
                                                 ["Up", 7, 30, 30], ["Enter", 1, 30, 30], ["Down", 2, 30, 30],
                                                 ["Enter", 1, 30, 30]]),
        ("makro.f2", "F2 Panzerungs-Menü", "folge", [["BackSpace", 2, 30, 30], ["BackSpace", 1, 30, 65], ["M", 1, 45, 30],
                                                      ["Up", 7, 30, 30], ["Enter", 1, 30, 30], ["Down", 1, 30, 30],
                                                      ["Enter", 1, 30, 30], ["Up", 3, 30, 30]]),
        ("makro.f3", "F3 Auto einlagern", "folge", [["BackSpace", 3, 30, 30], ["M", 1, 45, 30], ["Up", 9, 30, 30],
                                                     ["Enter", 1, 30, 30], ["Up", 3, 30, 30], ["Enter", 1, 30, 30],
                                                     ["BackSpace", 3, 30, 30]]),
        ("makro.f5", "F5 Sparrow bestellen", "folge", [["BackSpace", 3, 30, 30], ["M", 1, 45, 30], ["Up", 8, 30, 30],
                                                        ["Enter", 1, 30, 30], ["Up", 2, 30, 30], ["Enter", 1, 30, 30],
                                                        ["Down", 1, 30, 30], ["Enter", 1, 30, 30]]),
        ("makro.f6", "F6 Sparrow einlagern", "folge", [["BackSpace", 3, 30, 30], ["M", 1, 45, 30], ["Up", 8, 30, 30],
                                                        ["Enter", 1, 30, 30], ["Up", 2, 30, 30], ["Enter", 1, 30, 30],
                                                        ["Down", 3, 30, 30], ["Enter", 1, 30, 30], ["Up", 2, 30, 30],
                                                        ["Enter", 1, 30, 30], ["BackSpace", 4, 30, 30]]),
        ("makro.tueren", "Alle Türen öffnen", "folge", [["BackSpace", 5, 30, 30], ["M", 1, 45, 30], ["Up", 9, 30, 30],
                                                         ["Enter", 1, 30, 30], ["Up", 1, 30, 30], ["Enter", 1, 30, 30],
                                                         ["Down", 2, 30, 30], ["Enter", 1, 30, 30], ["BackSpace", 5, 30, 30]]),
        *_SONDERFAHRZEUGE,
        ("makro.m3", "M3 GTA Instant Stop", "folge", [["F5", 1, 350, 115], ["Esc", 1, 82, 0]]),
        ("makro.sys_aktivieren", "Aktivieren", "wert", 110),
    ],
}
_EINTRAG = {e[0]: e for liste in BEREICHE.values() for e in liste}

# Was eine Systemzeit genau ist (Seite Wartezeiten: Tooltip und Statuszeile). Erkennbar an ".sys_" in der id.
SYSTEM_INFO = {
    "fenster.sys_aktivieren": "Nach dem Aktivieren von GTA – nur wenn GTA nicht schon vorne ist",
    "fenster.sys_fokus": "Nachdem GTA wirklich vorne ist – nur wenn es nicht schon vorne war",
    "fenster.sys_ankommen": "Bis GTA nach dem Holen Tasten annimmt – nur wenn es nicht schon vorne war",
    "fenster.sys_schieben": "Nach dem Schieben des Fensters auf den Hauptmonitor",
    "fenster.sys_takt": "So oft schaut der Hub, ob GTA umgestellt hat",
    "fenster.sys_limit": "So lange darf GTA zum Umstellen brauchen, sonst raus mit der Rücktaste",
    "fenster.sys_zurueck": "Nur falls GTA dabei den Fokus verliert: nach dem Zurückholen",
    "cashflow.sys_aktivieren": "Nach dem Aktivieren von GTA (holt es auch aus dem Minimieren)",
    "cashflow.sys_fokus": "Nachdem GTA wirklich vorne ist",
    "cashflow.sys_lesen": "Safes/Personal: So lange liest der Hub (Windows-Texterkennung), bevor er Enter drückt",
    "cashflow.sys_navi": "Safes/Personal: So lange wartet der Hub nach „Runter“ höchstens, bis die Markierung weiter ist. Meist sind es nur ein paar Bilder, dann liest er sofort.",
    "cashflow.sys_leer": "Safes: Steht „ist leer“ da, wartet der Hub nur so lange statt der langen Pause (Standard 0 = sofort weiter).",
    "cashflow.sys_fertig": "Safes/Personal: So lange wartet der Hub noch, nachdem „ist leer“ bzw. „erledigt gerade einen Job“ erschienen ist. Die Pause in der Liste ist nur die Obergrenze.",
    "cashflow.sys_nochmal": "Safes/Personal: Hat GTA so lange nach dem Enter nicht reagiert, drückt der Hub einmal nach.",
    "cashflow.sys_pruef": "Safes/Personal: So oft prüft der Hub nach dem Einsammeln oder Bestellen, ob es erledigt ist.",
    "cashflow.sys_belegt": "Personal: Steht „erledigt gerade einen Job“ da, wartet der Hub nur so lange statt der langen Pause (Standard 0 = sofort weiter).",
    "makro.sys_aktivieren": "Nach dem Aktivieren von GTA, vor der ersten Taste",
    "autos.sys_aktivieren": "Nach dem Aktivieren von GTA – nur wenn GTA nicht schon vorne ist",
    "autos.sys_fokus": "Nachdem GTA wirklich vorne ist – nur wenn es nicht schon vorne war",
    "autos.sys_takt": "So oft liest der Hub das Menü (Windows-Texterkennung), während er auf GTA wartet",
    "autos.sys_anruf": "So lange darf der Mechaniker zum Abheben brauchen, bis sein Menü da ist",
    "autos.sys_menue": "So lange darf ein Menü nach Enter/Zurück zum Aufgehen brauchen",
    "autos.sys_navi": "So lange darf GTA nach Runter/Hoch brauchen, bis die Markierung weiter ist (letzter Versuch)",
    "autos.sys_ruhe": "Ist ein neues Menü aufgegangen (Mechaniker, Autoliste, Etagen), wartet der Hub so lange, bevor er die erste Taste drückt.",
    "autos.sys_tipp": "Hat sich so lange nach einem Tastendruck nichts bewegt, drückt der Hub noch einmal (höchstens zweimal).",
}


def ist_system(id_: str) -> bool:
    return ".sys_" in id_
MAKRO_SATZ = "120"                       # Makros: immer bei deinen 120 FPS

# Die mitgebrachten auf der Seite Wartezeiten, jedes für sich (1.5.0): (Folge-id, Name, Zusatz), Tasten: Lib/hubkeys.py. Deine eigenen: Lib/custommacros.py
MAKROS = (("makro.f1", "Snack-Menü", ""), ("makro.f2", "Panzerungs-Menü", ""), ("makro.f3", "Auto einlagern", ""), ("makro.tueren", "Alle Türen öffnen", ""),
          ("makro.f5", "Sparrow bestellen", ""), ("makro.f6", "Sparrow einlagern", ""),
          ("makro.m3", "GTA Instant Stop", "am Controller die Home-Taste"))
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
    paths.daten_anlegen()
    tmp = DATEI + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(_daten, f, ensure_ascii=False, indent=1)
    files.tauschen(tmp, DATEI)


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
        with open(paths.SETTINGS, encoding="utf-8", errors="replace") as f:
            m = re.search(r'<FrameLimit value="(\d+)"', f.read())
        return "120" if m and int(m.group(1)) >= 100 else "60"
    except OSError:
        return "60"


def standard(id_: str):
    return copy.deepcopy(_EINTRAG[id_][3])


def holen(id_: str, satz: str = ""):
    """Aktuelle Zeiten (Folge = Liste von [Taste, Anzahl, Halten, Pause], Wert = ms)."""
    if custommacros.ist_eigenes(id_):                    # selbst gebautes Makro: ein Satz, kein Standard
        return custommacros.schritte(id_)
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
    if custommacros.ist_eigenes(id_):
        return False
    return id_ in _laden().get(satz, {})


def setzen(id_: str, satz: str, neu) -> None:
    if custommacros.ist_eigenes(id_):
        return custommacros.aendern(id_, steps=neu)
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


def dauer(f: list) -> int:
    """Ungefähre Dauer einer Folge in ms (ohne Tastenpausen der Senderoutine)."""
    return sum(n * (h + p) for _, n, h, p in f)
