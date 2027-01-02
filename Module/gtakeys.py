"""GTA-Hotkeys und Menü-Einstellungen im Hub (Wunsch 25.12.: Tasten nicht mehr umständlich im Spiel ändern).

Tasten: control\\user.xml im GTA-Profil enthält nur Abweichungen; was dort fehlt, hat GTAs Standardtaste. Aktionen, Standard
und GTAs eigene Konfliktregeln stehen in Lib\\gtakeys.json. KEY_… meint die STELLE auf der US-Tastatur, nicht den Buchstaben
(KEY_Z ist auf der deutschen Tastatur die Taste Y) – angezeigt wird immer, was auf deiner Tastatur steht.
Menü-Werte (Maus, Kamera, Anzeige, Ton, Controller): pc_settings.bin, Nummer -> Wert.

Geschrieben wird nur bei geschlossenem GTA und immer über den gemeinsamen Stand aller Profile (accounts.gta_einstellungen_
abgleichen). Bis dahin stehen die Änderungen als Wünsche in data\\gta-pending.json.
"""
import ctypes
import json
import os
import re
import threading
import xml.etree.ElementTree as ET

from Lib import gta, paths, language
from Lib.log import protokoll

DATEI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Lib", "gtakeys.json")
WUNSCH_DATEI = "gta-pending.json"
with open(DATEI, encoding="utf-8") as _f:
    _D = json.load(_f)
AKTION = {a["i"]: a for a in _D["aktionen"]}
GRUPPEN = _D["gruppen"]                                   # [(kennung, deutsch, englisch)]
_PAARE = {(a, b) for l in _D["konflikte"] for a in l for b in l}
_AUSNAHMEN = {frozenset((a, b)) for l in _D["ausnahmen"] for a in l for b in l if a != b}

TOT = tuple(f"KEY_F{i}" for i in range(13, 25))           # gibt es auf normalen Tastaturen nicht: kommen nie aus Versehen
# von GTA oder Windows fest belegt – nicht wählbar
FEST = {"KEY_ESCAPE": ("Pausenmenü, fest von GTA", "Pause menu, fixed by GTA"),
        "KEY_GRAVE": ("Cheat-Eingabe, fest von GTA", "Cheat console, fixed by GTA"),
        "KEY_HOME": ("Social Club, fest von GTA", "Social Club, fixed by GTA"),
        "KEY_LWIN": ("gehört Windows", "belongs to Windows"), "KEY_RWIN": ("gehört Windows", "belongs to Windows"),
        "KEY_SNAPSHOT": ("gehört Windows", "belongs to Windows"), "KEY_NUMLOCK": ("gehört Windows", "belongs to Windows"),
        "KEY_PAUSE": ("nimmt GTA nicht an, für den Hub geht sie", "not accepted by GTA, but it works for the hub")}
# Diese Tasten drücken die Skripte des Hubs: sie bleiben immer als eine der zwei Tasten der Aktion erhalten
BRAUCHT = {"PHONE": "KEY_UP", "CELLPHONE_UP": "KEY_UP", "CELLPHONE_DOWN": "KEY_DOWN", "CELLPHONE_LEFT": "KEY_LEFT",
           "CELLPHONE_RIGHT": "KEY_RIGHT", "CELLPHONE_SELECT": "KEY_RETURN", "CELLPHONE_CANCEL": "KEY_BACK",
           "INTERACTION_MENU": "KEY_M", "HUD_SPECIAL": "KEY_Z", "MOVE_UP_ONLY": "KEY_W"}
RAD = ("IOM_WHEEL_UP", "IOM_WHEEL_DOWN")
MAUS = ("MOUSE_LEFT", "MOUSE_RIGHT", "MOUSE_MIDDLE", "MOUSE_EXTRABTN1", "MOUSE_EXTRABTN2") + RAD

# Scan-Code (0x100 = erweiterte Taste, wie Qt) -> Stelle auf der US-Tastatur
SCAN = {0x01: "ESCAPE", 0x0C: "MINUS", 0x0D: "PLUS", 0x0E: "BACK", 0x0F: "TAB", 0x1A: "LBRACKET", 0x1B: "RBRACKET",
        0x1C: "RETURN", 0x1D: "LCONTROL", 0x27: "SEMICOLON", 0x28: "APOSTROPHE", 0x29: "GRAVE", 0x2A: "LSHIFT",
        0x2B: "BACKSLASH", 0x33: "COMMA", 0x34: "PERIOD", 0x35: "SLASH", 0x36: "RSHIFT", 0x37: "MULTIPLY", 0x38: "LMENU",
        0x39: "SPACE", 0x3A: "CAPITAL", 0x45: "PAUSE", 0x145: "NUMLOCK", 0x46: "SCROLL", 0x4A: "SUBTRACT", 0x4E: "ADD", 0x53: "DECIMAL", 0x56: "OEM_102",
        0x57: "F11", 0x58: "F12", 0x76: "F24", 0x11C: "NUMPADENTER", 0x11D: "RCONTROL", 0x135: "DIVIDE", 0x137: "SNAPSHOT",
        0x138: "RMENU", 0x147: "HOME", 0x148: "UP", 0x149: "PAGEUP", 0x14B: "LEFT", 0x14D: "RIGHT", 0x14F: "END",
        0x150: "DOWN", 0x151: "PAGEDOWN", 0x152: "INSERT", 0x153: "DELETE", 0x15B: "LWIN", 0x15C: "RWIN", 0x15D: "APPS"}
for _start, _reihe in ((0x02, "1234567890"), (0x10, "QWERTYUIOP"), (0x1E, "ASDFGHJKL"), (0x2C, "ZXCVBNM")):
    SCAN.update({_start + _i: _c for _i, _c in enumerate(_reihe)})
SCAN.update({0x3B + _i: f"F{_i + 1}" for _i in range(10)})
SCAN.update({0x64 + _i: f"F{_i + 13}" for _i in range(11)})
SCAN.update({_s: f"NUMPAD{_n}" for _s, _n in zip((0x52, 0x4F, 0x50, 0x51, 0x4B, 0x4C, 0x4D, 0x47, 0x48, 0x49), range(10))})
SCAN = {s: "KEY_" + n for s, n in SCAN.items()}
_SC_VON = {n: s for s, n in SCAN.items()}
_NAMEN = {"ESCAPE": ("Esc", "Esc"), "BACK": ("Rück", "Back"), "TAB": ("Tab", "Tab"), "RETURN": ("Enter", "Enter"),
          "LCONTROL": ("Strg", "Ctrl"), "RCONTROL": ("Strg rechts", "Right Ctrl"), "LSHIFT": ("Umschalt", "Shift"),
          "RSHIFT": ("Umschalt rechts", "Right Shift"), "LMENU": ("Alt", "Alt"), "RMENU": ("Alt Gr", "Right Alt"),
          "SPACE": ("Leertaste", "Space"), "CAPITAL": ("Feststell", "Caps"), "SCROLL": ("Rollen", "Scroll"),
          "PAUSE": ("Pause", "Pause"), "NUMLOCK": ("Num", "Num"), "SNAPSHOT": ("Druck", "Print"), "HOME": ("Pos1", "Home"), "END": ("Ende", "End"),
          "UP": ("↑", "↑"), "DOWN": ("↓", "↓"), "LEFT": ("←", "←"), "RIGHT": ("→", "→"), "PAGEUP": ("Bild ↑", "PgUp"),
          "PAGEDOWN": ("Bild ↓", "PgDn"), "INSERT": ("Einfg", "Ins"), "DELETE": ("Entf", "Del"), "LWIN": ("Win", "Win"),
          "RWIN": ("Win", "Win"), "APPS": ("Menü", "Menu"), "MULTIPLY": ("Num *", "Num *"), "ADD": ("Num +", "Num +"),
          "SUBTRACT": ("Num -", "Num -"), "DIVIDE": ("Num /", "Num /"), "DECIMAL": ("Num ,", "Num ."),
          "NUMPADENTER": ("Num Enter", "Num Enter"), "EQUALS": ("+", "=")}
_MAUS_NAMEN = {"MOUSE_LEFT": ("Linke Maustaste", "Left mouse"), "MOUSE_RIGHT": ("Rechte Maustaste", "Right mouse"),
               "MOUSE_MIDDLE": ("Mittlere Maustaste", "Middle mouse"), "MOUSE_EXTRABTN1": ("Maustaste 4", "Mouse 4"),
               "MOUSE_EXTRABTN2": ("Maustaste 5", "Mouse 5"), "IOM_WHEEL_UP": ("Mausrad hoch", "Wheel up"),
               "IOM_WHEEL_DOWN": ("Mausrad runter", "Wheel down")}
_US = {"MINUS": "-", "PLUS": "=", "LBRACKET": "[", "RBRACKET": "]", "SEMICOLON": ";", "APOSTROPHE": "'", "GRAVE": "`",
       "BACKSLASH": "\\", "COMMA": ",", "PERIOD": ".", "SLASH": "/", "OEM_102": "<"}

# Beschriftung deutscher Tastaturen an den Stellen, die auf der US-Tastatur anders heißen
_QWERTZ = {"Y": "Z", "Z": "Y", "MINUS": "ß", "PLUS": "´", "LBRACKET": "Ü", "RBRACKET": "+", "SEMICOLON": "Ö", "APOSTROPHE": "Ä", "GRAVE": "^",
           "BACKSLASH": "#", "COMMA": ",", "PERIOD": ".", "SLASH": "-", "OEM_102": "<"}
_tastatur = None                                           # "qwertz" | "qwerty" | "" (so, wie Windows sie kennt, z. B. AZERTY)

lock = threading.RLock()


def tastatur() -> str:
    """Welche Beschriftung gilt: gewählt, sonst wie in Windows eingestellt"""
    global _tastatur
    if _tastatur is None:
        from Lib import ini
        w = ini.lesen(paths.daten("hub.ini"), "Hub", "Tastatur", "")
        if w not in ("qwertz", "qwerty"):
            w = {"ZY": "qwertz", "YZ": "qwerty"}.get(_windows_name("KEY_Y") + _windows_name("KEY_Z"), "")
        _tastatur = w
    return _tastatur


def tastatur_setzen(w: str) -> None:
    global _tastatur
    from Lib import ini
    _tastatur = w
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "Hub", "Tastatur", w)


def _windows_name(t: str, hkl: int = 0) -> str:
    """Zeichen an dieser Stelle im eingestellten Windows-Layout, "" = keins"""
    sc = _SC_VON.get(t)
    if not sc:
        return ""
    u = ctypes.windll.user32
    u.GetKeyboardLayout.restype = ctypes.c_void_p
    u.MapVirtualKeyExW.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    hkl = hkl or u.GetKeyboardLayout(0)
    c = u.MapVirtualKeyExW(u.MapVirtualKeyExW(sc, 3, hkl), 2, hkl) & 0x7FFF
    return "" if c <= 32 else chr(c) if chr(c) == "ß" else chr(c).upper()


def _de(paar) -> str:
    return paar[1] if language.aktiv == "en" else paar[0]


def text(aktion: str) -> str:
    a = AKTION[aktion]
    return a["en"] if language.aktiv == "en" else a["de"]


def gruppe(kennung: str) -> str:
    return next(_de(g[1:]) for g in GRUPPEN if g[0] == kennung)


def taste_text(t: str, hkl: int = 0) -> str:
    """So heißt die Taste auf DEINER Tastatur (KEY_SEMICOLON = Ö)."""
    if t in _MAUS_NAMEN:
        return _de(_MAUS_NAMEN[t])
    n = t.removeprefix("KEY_")
    if n in _NAMEN:
        return _de(_NAMEN[n])
    if n.startswith("NUMPAD"):
        return "Num " + n[6:]
    if re.match(r"F\d+$", n):
        return n
    wie = "" if hkl else tastatur()
    if wie:
        return (_QWERTZ if wie == "qwertz" else _US).get(n, n)
    if n == "OEM_102" and not hkl and taste_text("KEY_BACKSLASH") == "\\":
        return "<"                                         # Taste neben der linken Umschalttaste, sonst hießen zwei gleich
    if z := _windows_name(t, hkl):
        return z
    return _US.get(n, n)


# --- user.xml ---------------------------------------------------------------------------------------------------------
_BLOCK = re.compile(rb"[ \t]*<Item>\s*<Input>\s*INPUT_(\w+)\s*</Input>.*?</Parameters>\s*</Item>[ \t]*\r?\n?", re.S)
_LEER = (b'<?xml version="1.0" encoding="UTF-8"?>\r\n\r\n<rage__ControlInput__ControlSettings>\r\n  <Mappings>\r\n'
         b'  </Mappings>\r\n</rage__ControlInput__ControlSettings>')


def lesen(roh) -> dict:
    """user.xml -> {aktion: [tasten]} (nur Abweichungen); None/kaputt = {}"""
    aus = {}
    try:
        wurzel = ET.fromstring(roh) if roh else None
    except ET.ParseError:
        wurzel = None
    for it in wurzel.iter("Item") if wurzel is not None else ():
        i, p = it.findtext("Input"), it.find("Parameters")
        if i and p is not None:
            aus.setdefault(i.strip().removeprefix("INPUT_"), []).extend((x.text or "").strip() for x in p)
    return aus


def _quelle(t: str) -> str:
    return "IOMS_MOUSE_WHEEL" if t in RAD else "IOMS_MOUSE_BUTTON" if t.startswith("MOUSE_") else "IOMS_KEYBOARD"


def aendern(roh, wunsch: dict):
    """Nur die gewünschten Aktionen ersetzen (None = GTA-Standard), alles andere bleibt Byte für Byte.
    -> neue Datei als Bytes; None = Format unbekannt, dann nichts anfassen."""
    roh = roh or _LEER
    if roh.count(b"</Mappings>") != 1:
        return None
    nl = b"\r\n" if b"\r\n" in roh else b"\n"
    vorher = lesen(roh)
    roh = _BLOCK.sub(lambda m: b"" if m.group(1).decode() in wunsch else m.group(0), roh)
    neu = b""
    for a, tasten in wunsch.items():
        for t in tasten or ():
            neu += nl.join(z.encode() for z in (
                "    <Item>", f"      <Input>INPUT_{a}</Input>", f"      <Source>{_quelle(t)}</Source>", "      <Parameters>",
                f"        <Item>{t}</Item>", "      </Parameters>", "    </Item>", ""))
    kopf, ende = roh.split(b"</Mappings>")
    einzug = kopf[len(kopf.rstrip(b" \t")):]
    aus = kopf[:len(kopf) - len(einzug)] + neu + einzug + b"</Mappings>" + ende
    soll = {k: v for k, v in vorher.items() if k not in wunsch}
    soll.update({k: list(v) for k, v in wunsch.items() if v})
    return aus if lesen(aus) == soll else None                 # Gegenprobe: genau das, was gewollt war


# --- Wünsche: gelten, sobald GTA zu ist ---------------------------------------------------------------------------------
def wuensche() -> dict:
    with lock:
        try:
            with open(paths.daten(WUNSCH_DATEI), encoding="utf-8") as f:
                w = json.load(f)
            return {"tasten": {k: v for k, v in w["tasten"].items() if k in AKTION},
                    "werte": {int(k): int(v) for k, v in w["werte"].items()}}
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            return {"tasten": {}, "werte": {}}


def _schreiben(w: dict) -> None:
    p = paths.daten(WUNSCH_DATEI)
    if not w["tasten"] and not w["werte"] and not os.path.exists(p):
        return                                             # sonst leer schreiben statt löschen: die Cloud-Sicherung löscht nie
    paths.daten_anlegen()
    with open(p + ".hub-neu", "w", encoding="utf-8") as f:
        json.dump(w, f, indent=1)
    os.replace(p + ".hub-neu", p)


def merken(tasten: dict = None, werte: dict = None) -> None:
    """Änderung vormerken; ist GTA zu, steht sie kurz darauf in allen Profilen."""
    with lock:
        w = wuensche()
        for a, t in (tasten or {}).items():
            w["tasten"][a] = None if t is None or list(t) == AKTION[a]["std"] else list(t)
        w["werte"].update(werte or {})
        _schreiben(w)
    if not gta.gta_da():
        from Module import accounts
        threading.Thread(target=accounts.pruefen, daemon=True).start()


def erledigt(w: dict) -> None:
    """Nach dem Schreiben: genau diese Wünsche streichen (was inzwischen neu dazukam, bleibt)."""
    with lock:
        jetzt = wuensche()
        for art in ("tasten", "werte"):
            jetzt[art] = {k: v for k, v in jetzt[art].items() if k not in w[art] or w[art][k] != v}
        _schreiben(jetzt)
    if w["tasten"] or w["werte"]:
        protokoll(f"GTA-Hotkeys: {len(w['tasten'])} Aktionen, {len(w['werte'])} Menü-Werte in GTA übernommen")


def offen() -> int:
    w = wuensche()
    return len(w["tasten"]) + len(w["werte"])


def belegung(roh=None) -> dict:
    """{aktion: [tasten]} – so ist (bzw. wird, sobald GTA zu ist) alles belegt."""
    if roh is None:
        from Module import accounts
        roh = accounts.tasten_jetzt()
    bel = {a: list(d["std"]) for a, d in AKTION.items()}
    bel.update({a: t for a, t in lesen(roh).items() if a in AKTION})
    bel.update({a: list(AKTION[a]["std"] if t is None else t) for a, t in wuensche()["tasten"].items()})
    return bel


# --- Konflikte ----------------------------------------------------------------------------------------------------------
def stoert(a: str, b: str) -> bool:
    """Dürfen zwei Aktionen nicht auf derselben Taste liegen? (GTAs eigene Regeln: nur, was in derselben Lage gilt)"""
    return a != b and (AKTION[a]["k"], AKTION[b]["k"]) in _PAARE and frozenset((a, b)) not in _AUSNAHMEN


def auf_taste(bel: dict, t: str) -> list:
    return [a for a, ts in bel.items() if t in ts]


def konflikte(bel: dict, aktion: str, t: str) -> list:
    return [a for a in auf_taste(bel, t) if stoert(aktion, a)]


def erlaubt(aktion: str, t: str) -> bool:
    if t in FEST:
        return t == "KEY_HOME" and aktion == "FRONTEND_SOCIAL_CLUB_SECONDARY"
    return t not in RAD or AKTION[aktion]["g"] == "waffen" or any(s in RAD for s in AKTION[aktion]["std"])


def tote_frei(bel: dict, aktion: str) -> list:
    return [t for t in TOT if not auf_taste(bel, t)] or [t for t in TOT if not konflikte(bel, aktion, t)]


def wechsel(bel: dict, aktion: str, platz: int, t: str):
    """aktion bekommt t auf Platz 0/1. -> (änderungen {aktion: tasten}, folgen [(aktion, neue taste oder None)], hindernis)
    Lag dort schon etwas aus derselben Lage, bekommt das die bisherige Taste, sonst eine tote."""
    ist = list(bel[aktion])
    if not erlaubt(aktion, t):
        return {}, [], "fest"
    if t in ist and ist.index(t) != platz:                     # nur die Plätze tauschen
        ist.reverse()
        return {aktion: ist}, [], None
    frei_wird = ist[platz] if platz < len(ist) else None
    neu = ist[:platz] + [t] + ist[platz + 1:]
    muss = BRAUCHT.get(aktion)
    if muss and muss in ist and muss not in neu:               # der Hub drückt diese Taste: sie bleibt als zweite
        neu, frei_wird = [t, muss], next((x for x in ist if x != muss), None)
    danach = {**bel, aktion: neu}
    aus, folgen = {aktion: neu}, []
    for b in konflikte(bel, aktion, t):
        if BRAUCHT.get(b) == t:
            return {}, [(b, None)], "hub"
        rest = [x for x in danach[b] if x != t]
        ersatz = None
        if not rest:
            if frei_wird and frei_wird not in neu and erlaubt(b, frei_wird) and not konflikte(danach, b, frei_wird):
                ersatz = frei_wird
            else:
                ersatz = tote_frei(danach, b)[0]
            rest = [ersatz]
        danach[b] = aus[b] = rest
        folgen.append((b, ersatz))
    return aus, folgen, None


def ohne(bel: dict, aktion: str, platz: int):
    """Taste von einem Platz nehmen. Die letzte wird zu einer toten (dann ist die Aktion stillgelegt)."""
    ist = list(bel[aktion])
    if platz >= len(ist) or BRAUCHT.get(aktion) == ist[platz]:
        return None
    rest = ist[:platz] + ist[platz + 1:]
    return rest or [tote_frei({**bel, aktion: []}, aktion)[0]]


# --- Menü-Einstellungen (pc_settings.bin) -------------------------------------------------------------------------------
# Nummern: docs.fivem.net/docs/game-references/profile-settings. Art: "an" = aus/an, (…) = Auswahl, Zahl = Regler 0…n,
# -n = Auswahl 0…n in der Reihenfolge des GTA-Menüs (Namen nicht gesichert, darum nur die Zahl)
WERT_GRUPPEN = [("maus", "Maus", "Mouse"), ("kamera", "Kamera", "Camera"), ("anzeige", "Anzeige", "Display"),
                ("ton", "Ton", "Audio"), ("sprach", "Sprachchat", "Voice chat"), ("pad", "Controller", "Controller")]
# Reihenfolge und Zahl der Möglichkeiten wie in GTAs eigener Menü-Datei (pausemenu.xml, Enhanced), 1.4.11
_MAUS = (("Kamera", "Camera"), ("Fahrzeug", "Vehicle"), ("Nichts", "Off"))
_PAD = tuple((d + z, e + z2) for z, z2 in (("", ""), (" (Shooter)", " (FPS)"), (" (Shooter 2)", " (FPS 2)"))
             for d, e in (("Standard", "Standard"), ("Alternativ", "Alternate"), ("Linkshänder", "Southpaw"),
                          ("Linkshänder alternativ", "Alternate southpaw")))
WERTE = [(n, g, (de, en), art) for g, liste in {
    "maus": [(754, "Maus-Empfindlichkeit", "Mouse sensitivity", 200),
             (755, "Empfindlichkeit beim Fahren", "Sensitivity while driving", 100),
             (756, "Empfindlichkeit im Flugzeug", "Sensitivity in planes", 100),
             (757, "Empfindlichkeit im Hubschrauber", "Sensitivity in helicopters", 100),
             (760, "Empfindlichkeit im U-Boot", "Sensitivity in submarines", 100),
             (761, "Maus glätten", "Mouse smoothing", 10), (750, "Maus-Eingabe", "Mouse input method", (("Direkt (Raw Input)", "Raw input"), ("Über Windows", "Windows"))),
             (758, "Zielen", "Aiming", (("Taste halten", "Hold"), ("Umschalten", "Toggle"))),
             (762, "Feines Zielen", "Fine aiming control", "an"), (15, "Maus umkehren", "Invert mouse look", "an"),
             (21, "Maus umkehren beim Fliegen", "Invert mouse when flying", "an"),
             (22, "Maus umkehren im U-Boot", "Invert mouse in submarines", "an"),
             (23, "Maus zentrieren im Auto", "Auto-center mouse in cars", 10),
             (24, "Maus zentrieren auf dem Motorrad", "Auto-center mouse on bikes", 10),
             (25, "Maus zentrieren im Flugzeug", "Auto-center mouse in aircraft", 10),
             (752, "Maus steuert beim Fahren", "Mouse controls while driving", _MAUS),
             (753, "Maus steuert beim Fliegen", "Mouse controls while flying", _MAUS),
             (751, "Maus steuert im U-Boot", "Mouse controls in submarines", _MAUS)],
    "kamera": [(231, "Sichtfeld in der Ego-Sicht", "First person field of view", 10),
               (220, "Kamerahöhe im Fahrzeug", "Vehicle camera height", (("Niedrig", "Low"), ("Hoch", "High"))),
               (230, "Eigene Kamera je Fahrzeugart", "Independent camera modes", "an"),
               (236, "Ego-Sicht: Kopfwackeln", "First person: head bobbing", "an"),
               (234, "Ego-Sicht: beim Stürzen", "First person: ragdoll", "an"),
               (235, "Ego-Sicht: Kampfrolle", "First person: combat roll", "an"),
               (237, "Deckung in Außenansicht", "Third person cover", "an"),
               (242, "Ego-Sicht: Kamera ausrichten", "First person: auto level camera", "an"),
               (243, "Ego-Sicht: Motorhaube zeigen", "First person: vehicle hood", "an"),
               (244, "Ego-Sicht: im Auto zentrieren", "First person: vehicle auto-center", "an"),
               (245, "Ego-Sicht: Zielen folgt dem Auto", "First person: driveby relative to vehicle", "an")],
    "anzeige": [(204, "Radar", "Radar", (("Aus", "Off"), ("An", "On"), ("Nur Symbole", "Blips"))),
                (221, "Großes Radar", "Expanded radar", "an"), (205, "HUD", "HUD", "an"),
                (207, "GPS-Route", "GPS route", "an"), (203, "Untertitel", "Subtitles", "an"),
                (213, "Helligkeit", "Brightness", 20), (212, "Sicherheitszone", "Safe zone size", 10),
                (227, "Maßeinheit", "Measurement system", (("Meilen", "Miles"), ("Kilometer", "Kilometers"))),
                (412, "Fadenkreuz", "Weapon target", (("Einfach", "Simple"), ("Ausführlich", "Complex"))), (415, "Fadenkreuz-Größe", "Reticule size", 10),
                (226, "Effekt bei Abschüssen", "Screen kill effects", "an"),
                (222, "Namen über Spielern", "Player overhead display", "an"),
                (710, "Grafik-Grenzen ignorieren", "Ignore suggested limits", "an")],
    "ton": [(300, "Effekte", "SFX volume", 10), (306, "Musik", "Music volume", 10),
            (308, "Dialoge lauter", "Dialogue boost", 10), (305, "Ausgabe", "Output", (("Fernseher", "TV"), ("Lautsprecher", "Speakers"), ("Kopfhörer", "Headphones"),
                                              ("Funk-Headset", "Wireless headset"))),
            (316, "Eigenes Radio", "Self radio mode", (("Wie ein Sender", "Radio"), ("Der Reihe nach", "Sequential"), ("Zufällig", "Random"))), (317, "Eigene Musik automatisch suchen", "Auto-scan for music", "an"),
            (318, "Stumm, wenn GTA im Hintergrund ist", "Mute on focus loss", "an")],
    "sprach": [(720, "Sprachchat", "Voice chat", "an"), (723, "Mikrofon", "Microphone", "an"),
               (722, "Lautstärke Sprachchat", "Voice chat volume", 10), (726, "Lautstärke Mikrofon", "Microphone volume", 10),
               (727, "Empfindlichkeit Mikrofon", "Microphone sensitivity", 10), (725, "Sprechen", "Voice chat mode", (("Von selbst", "Voice activated"), ("Auf Taste", "Push-to-talk"))),
               (728, "Effekte beim Sprechen", "SFX during voice chat", 10),
               (729, "Musik beim Sprechen", "Music during voice chat", 10)],
    "pad": [(0, "Zielhilfe", "Targeting mode", (("Voll", "Full"), ("Teilweise", "Partial"), ("Frei mit Hilfe", "Free assisted"),
                                               ("Frei", "Free aim"))),
            (1, "Blick umkehren", "Inverted look", "an"), (2, "Vibration", "Vibration", "an"),
            (14, "Blick-Empfindlichkeit", "Look sensitivity", 14), (13, "Ziel-Empfindlichkeit", "Aiming sensitivity", 14),
            (240, "Totzone", "Deadzone", 14), (241, "Beschleunigung", "Acceleration", 14),
            (232, "Ego-Sicht: Blick-Empfindlichkeit", "First person: look sensitivity", 14),
            (233, "Ego-Sicht: Ziel-Empfindlichkeit", "First person: aiming sensitivity", 14),
            (238, "Ego-Sicht: Totzone", "First person: deadzone", 14),
            (239, "Ego-Sicht: Beschleunigung", "First person: acceleration", 14),
            (17, "Gehen beim Zoomen", "Move when zoomed", "an"),
            (223, "Handbremse und Ducken tauschen", "Swap handbrake and duck", "an"),
            (12, "Steuerung Außenansicht", "Third person controls", _PAD), (20, "Steuerung Ego-Sicht", "First person controls", _PAD),
            (225, "Zielen im Fahrzeug", "Driveby controls", (("Nur schießen", "Fire"), ("Zielen und schießen", "Aim + fire"))), (19, "Rennen", "Sprint mode", (("Taste tippen", "Tap"), ("Taste halten", "Hold")))],
}.items() for n, de, en, art in liste]
WERT = {w[0]: w for w in WERTE}
# 1.4.1: Reihenfolge und Zwischenüberschriften in der Liste
ABSCHNITTE = {
    "maus": [("Empfindlichkeit", "Sensitivity", (754, 755, 756, 757, 760, 761)), ("Zielen", "Aiming", (758, 762)),
             ("Umkehren", "Invert", (15, 21, 22)), ("Von selbst zentrieren", "Auto-center", (23, 24, 25)),
             ("Steuerung", "Controls", (752, 753, 751, 750))],
    "kamera": [("Außenansicht", "Third person", (220, 230)), ("Ego-Sicht", "First person", (231, 236, 234, 235, 237, 242)),
               ("Ego-Sicht im Fahrzeug", "First person in vehicles", (243, 244, 245))],
    "anzeige": [("Karte und Spieler", "Map and players", (204, 221, 207, 222)), ("Bildschirm", "Screen", (205, 203, 213, 212, 227, 226)),
                ("Fadenkreuz", "Reticule", (412, 415)), ("Grafik", "Graphics", (710,))],
    "ton": [("Lautstärke", "Volume", (300, 306, 308)), ("Radio", "Radio", (316, 317)), ("Ausgabe", "Output", (305, 318))],
    "sprach": [("Sprachchat", "Voice chat", (720, 725, 722)), ("Mikrofon", "Microphone", (723, 726, 727)),
               ("Während gesprochen wird", "While talking", (728, 729))],
    "pad": [("Zielen", "Aiming", (0, 225)), ("Empfindlichkeit", "Sensitivity", (14, 13, 240, 241)),
            ("Ego-Sicht", "First person", (232, 233, 238, 239)), ("Tasten", "Buttons", (12, 20, 19, 223)),
            ("Sonstiges", "Other", (1, 2, 17))]}
# Hier steckt Eingewöhnung drin (Zielgefühl, Steuerung): nie ohne Rückfrage ersetzen (Wunsch 26.12.)
SENSIBEL = {754, 755, 756, 757, 760, 761, 758, 762, 15, 21, 22, 23, 24, 25, 750, 751, 752, 753, 231, 212, 710,
            0, 1, 12, 13, 14, 19, 20, 223, 225, 232, 233, 238, 239, 240, 241}
_LAHM, _LAUT, _KLEIN = ("langsam", "slow", "schnell", "fast"), ("aus", "off", "laut", "loud"), ("klein", "small", "groß", "large")
ENDEN = {**{n: _LAHM for n in (754, 755, 756, 757, 760, 13, 14, 232, 233)}, **{n: _LAUT for n in (300, 306, 722, 726, 728, 729)},
         **{n: _KLEIN for n in (212, 415, 238, 240)}, 231: ("eng", "narrow", "weit", "wide"), 213: ("dunkel", "dark", "hell", "bright"),
         **{n: ("aus", "off", "stark", "strong") for n in (761, 23, 24, 25, 308)},
         **{n: ("sanft", "smooth", "direkt", "direct") for n in (239, 241)}, 727: ("leise", "low", "empfindlich", "sensitive")}
HILFE = {754: ("Zu Fuß, beim Umsehen und Zielen", "On foot, looking around and aiming"),
         761: ("Bewegung wird runder, reagiert dafür etwas später", "Smoother movement, but reacts a little later"),
         762: ("Langsamer Mausweg beim Zielen für kleine Korrekturen", "Slower mouse while aiming for small corrections"),
         758: ("Rechte Maustaste gedrückt halten oder einmal drücken", "Hold the right mouse button or press it once"),
         23: ("Kamera dreht nach der Mausbewegung wieder nach vorne", "The camera turns back to the front after moving the mouse"),
         15: ("Maus nach vorne schaut nach unten", "Moving the mouse forward looks down"),
         231: ("Wie viel du links und rechts siehst, mehr kostet FPS", "How much you see left and right, more costs FPS"),
         230: ("Merkt sich die Ansicht für Autos, Motorräder, Flugzeuge … einzeln", "Remembers the view for cars, bikes, planes … separately"),
         237: ("Schaltet in Deckung auf die Außenansicht", "Switches to third person while in cover"),
         212: ("Abstand der Anzeigen vom Bildschirmrand", "Distance of the display from the screen edge"),
         221: ("Karte unten links größer", "Bigger map at the bottom left"),
         226: ("Bild färbt sich kurz, wenn du jemanden ausschaltest", "The picture tints briefly when you take someone out"),
         710: ("Erlaubt mehr, als GTA deiner Grafikkarte zutraut – kann abstürzen", "Allows more than GTA thinks your graphics card can do – may crash"),
         308: ("Hebt Gespräche über Musik und Effekte", "Raises speech above music and effects"),
         318: ("Beim Tabben ist GTA still", "GTA is silent when you tab out"),
         317: ("Sucht neue Lieder im Ordner „User Music“", "Looks for new songs in the “User Music” folder"),
         0: ("Wie stark GTA beim Zielen mit dem Controller hilft", "How much GTA helps you aim with the controller"),
         240: ("So weit lässt sich der Stick bewegen, ohne dass etwas passiert", "How far the stick moves before anything happens"),
         241: ("Wie schnell die Kamera Fahrt aufnimmt", "How quickly the camera picks up speed"),
         17: ("Laufen, während du durchs Zielfernrohr schaust", "Walk while looking through the scope"),
         750: ("Direkt ist am genauesten, über Windows gilt auch die Mausbeschleunigung", "Raw input is the most precise, Windows also applies its mouse acceleration"),
         752: ("Was passiert, wenn du die Maus im Auto bewegst", "What moving the mouse does in a car"),
         753: ("Was passiert, wenn du die Maus beim Fliegen bewegst", "What moving the mouse does while flying"),
         751: ("Was passiert, wenn du die Maus im U-Boot bewegst", "What moving the mouse does in a submarine"),
         220: ("Wie hoch die Kamera hinter dem Fahrzeug steht", "How high the camera sits behind the vehicle"),
         222: ("Name und Balken über anderen Spielern", "Name and bars above other players"),
         412: ("Einfach ist nur ein Punkt, ausführlich zeigt auch die Streuung", "Simple is just a dot, complex also shows the spread"),
         305: ("GTA zeigt diese Einstellung nur auf Konsolen", "GTA only shows this setting on consoles"),
         316: ("So spielt der Sender mit deinen eigenen Liedern", "How the station plays your own songs"),
         725: ("Mikrofon geht beim Reden von selbst an oder nur auf Tastendruck", "The microphone opens when you talk or only while you press a key"),
         12: ("Belegung des Controllers, die Shooter-Varianten zielen auf den Schultertasten", "Controller layout, the FPS versions aim with the triggers"),
         20: ("Belegung des Controllers, die Shooter-Varianten zielen auf den Schultertasten", "Controller layout, the FPS versions aim with the triggers"),
         225: ("Schießt sofort oder zielt erst", "Fires at once or aims first"),
         19: ("Zum Rennen immer wieder tippen oder gedrückt halten", "Keep tapping to sprint or hold the key")}


def abschnitte(g: str) -> list:
    """[(Überschrift, [Nummern])] – was in keinem Abschnitt steht, kommt ans Ende."""
    aus = [(_de(a[:2]), list(a[2])) for a in ABSCHNITTE.get(g, [])]
    rest = [w[0] for w in WERTE if w[1] == g and not any(w[0] in l for _, l in aus)]
    return aus + ([(_de(("Sonstiges", "Other")), rest)] if rest else [])


def enden(n: int, von: int, bis: int) -> tuple:
    e = ENDEN.get(n)
    return (_de(e[:2]), _de(e[2:])) if e else (str(von), str(bis))


def hilfe(n: int) -> str:
    return _de(HILFE[n]) if n in HILFE else ""


def wert_name(n: int) -> str:
    return _de(WERT[n][2])


def stufen(n: int, jetzt: int = 0):
    """-> (kleinster, größter Wert, Namen oder None)"""
    art = WERT[n][3]
    if art == "an":
        return 0, 1, [_de(("Aus", "Off")), _de(("An", "On"))]
    if isinstance(art, tuple):
        namen = [_de(x) for x in art]
        namen += [str(i + 1) for i in range(len(art), (jetzt or 0) + 1)]     # unbekannter Wert: nie still ersetzen
        return 0, len(namen) - 1, namen
    return 0, max(abs(art), jetzt), None


def werte() -> dict:
    """{nummer: wert} aus dem zuletzt benutzten Profil, Wünsche schon drin."""
    from Module import accounts
    w = dict(accounts.werte_jetzt())
    w.update(wuensche()["werte"])
    return w
