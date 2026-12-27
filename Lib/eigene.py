"""Eigene Makros (Wunsch 27.12.: „man kann auch neue Makros erstellen“): Name, Taste und Schritte liegen in
data\\macros.json (kommt mit in die Sicherung). Gebaut werden sie auf der Seite Debug, Reiter „Makros“; ihre Schritte
gehen dort durch dieselben Knöpfe wie die mitgebrachten (Lib/timings.py fragt für „makro.e…“ hier nach).
Ausführen: Module/makros.py, die Taste fängt Lib/tasten.py ab – nur, solange GTA vorne ist."""
import copy
import ctypes
import json
import threading

from . import dateien, pfade
from .protokoll import protokoll
from .sprache import ue

DATEI = pfade.daten("macros.json")
VORSATZ = "makro.e"
HOECHSTENS = 12
MODS = ("ctrl", "alt", "shift")                            # Reihenfolge in der Anzeige
_START = [["M", 1, 65, 420]]                               # erster Schritt eines neuen Makros: Interaktionsmenü

_lock = threading.RLock()
_liste = None                                              # [{"id", "name", "vk", "mods", "steps"}]


def ist_eigenes(id_: str) -> bool:
    return id_.startswith(VORSATZ) and id_[len(VORSATZ):].isdigit()


def _schritte(roh) -> list:
    """Nur, was die Senderoutine sicher versteht (die Datei kann von Hand geändert sein)."""
    from . import timings
    aus = []
    for s in roh if isinstance(roh, list) else []:
        try:
            taste, n, halten, pause = str(s[0]), int(s[1]), int(s[2]), int(s[3])
        except (TypeError, ValueError, IndexError, KeyError):
            continue
        if not taste or taste in timings.TASTEN:
            aus.append([taste, max(1, min(50, n)), max(0, min(120000, halten)), max(0, min(120000, pause))])
    return aus


def _laden() -> list:
    global _liste
    with _lock:
        if _liste is None:
            try:
                with open(DATEI, encoding="utf-8") as f:
                    roh = json.load(f)
                roh = roh.get("macros", []) if isinstance(roh, dict) else []
            except (OSError, ValueError):
                roh = []
            _liste = []
            for m in roh if isinstance(roh, list) else []:
                if isinstance(m, dict) and ist_eigenes(str(m.get("id", ""))) and len(_liste) < HOECHSTENS:
                    vk = m.get("vk", 0)
                    _liste.append({"id": m["id"], "name": str(m.get("name", ""))[:40],
                                   "vk": vk if isinstance(vk, int) and 0 < vk < 256 else 0,
                                   "mods": [x for x in MODS if x in (m.get("mods") or ())], "steps": _schritte(m.get("steps"))})
        return _liste


def _speichern() -> None:
    pfade.daten_anlegen()
    tmp = DATEI + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"macros": _liste}, f, ensure_ascii=False, indent=1)
    dateien.tauschen(tmp, DATEI)


def neu_laden() -> None:
    global _liste
    with _lock:
        _liste = None


def alle() -> list:
    with _lock:
        return copy.deepcopy(_laden())


def holen(id_: str):
    return next((m for m in alle() if m["id"] == id_), None)


def neu() -> str:
    """Legt ein Makro mit einem ersten Schritt an -> id, "" = voll"""
    with _lock:
        l = _laden()
        if len(l) >= HOECHSTENS:
            return ""
        nr = max([int(m["id"][len(VORSATZ):]) for m in l], default=0) + 1
        namen = {m["name"] for m in l}
        name = next(n for n in [ue("Mein Makro")] + [ue("Mein Makro") + f" {i}" for i in range(2, 99)] if n not in namen)
        l.append({"id": VORSATZ + str(nr), "name": name, "vk": 0, "mods": [], "steps": copy.deepcopy(_START)})
        _speichern()
        return l[-1]["id"]


def aendern(id_: str, **werte) -> None:
    """name=…, vk=…, mods=…, steps=…"""
    with _lock:
        for m in _laden():
            if m["id"] == id_ and any(m[k] != v for k, v in werte.items()):
                m.update(copy.deepcopy(werte))
                _speichern()


def loeschen(id_: str) -> None:
    global _liste
    with _lock:
        _liste = [m for m in _laden() if m["id"] != id_]
        _speichern()


def schritte(id_: str) -> list:
    m = holen(id_)
    return m["steps"] if m else []


# --- Tasten --------------------------------------------------------------------------------------------------
_VK = {0x13: "PAUSE", 0x21: "PAGEUP", 0x22: "PAGEDOWN", 0x23: "END", 0x24: "HOME", 0x25: "LEFT", 0x26: "UP", 0x27: "RIGHT",
       0x28: "DOWN", 0x2C: "SNAPSHOT", 0x2D: "INSERT", 0x2E: "DELETE", 0x5D: "APPS"}
NUR_MODS = {0x10, 0x11, 0x12, 0xA0, 0xA1, 0xA2, 0xA3, 0xA4, 0xA5}
_NIE = {0x08, 0x0D, 0x1B, 0x14, 0x90, 0x91, 0x2C, 0x5B, 0x5C}  # Rück, Enter, Esc (Menüs), Feststell-/Num-/Rollen-Taste, Druck, Win


def gta_taste(vk: int) -> str:
    """So heißt die Taste in GTAs Tastenliste (KEY_X), "" = kennt GTA nicht"""
    from Module import gtatasten
    if vk in _VK:
        return "KEY_" + _VK[vk]
    sc = ctypes.windll.user32.MapVirtualKeyW(vk, 4)        # MAPVK_VK_TO_VSC_EX: 0xE0.. = erweiterte Taste
    return gtatasten.SCAN.get((sc & 0xFF) | (0x100 if sc >> 8 else 0), "") if sc else ""


def taste_text(vk: int, mods=()) -> str:
    """„Strg + F5“, "" = keine Taste gewählt"""
    if not vk:
        return ""
    from Module import gtatasten
    t = gta_taste(vk)
    name = gtatasten.taste_text(t) if t else ue("Taste {1}", vk)
    return " + ".join([{"ctrl": ue("Strg"), "alt": "Alt", "shift": "Shift"}[m] for m in MODS if m in mods] + [name])


def _hub_tasten() -> dict:
    """{(vk, mods): wofür} – vergeben, auch wenn die Funktion gerade aus ist"""
    from Module import makros
    from .tasten import VK
    aus = {(VK[n], ()): ue(t) for n, t in makros.LISTE if n in VK}
    aus.update({(VK["T"], ()): ue("Chat schreiben + Karte"), (VK["F7"], ()): ue("Chat-Overlay ein/aus"),
                (VK["F8"], ()): ue("Cashflow einmal einsammeln"), (VK["F9"], ()): "Anti-Save",
                (VK["F10"], ()): ue("Crew-Lobby beitreten"), (VK["F11"], ()): ue("Crew commenden"),
                (VK["F11"], ("shift",)): ue("Hub zeigen / zurück zu GTA"), (VK["F12"], ("shift",)): ue("Hub neu starten + Update")})
    return aus


def pruefen(vk: int, mods, id_: str = "") -> tuple:
    """Darf diese Taste ein Makro starten? -> ("fehler", warum) | ("warn", was in GTA dann nicht mehr geht) | ("", "")"""
    mods = tuple(m for m in MODS if m in mods)
    t = taste_text(vk, mods)
    if vk in _NIE or (vk, mods) in ((0x73, ("alt",)), (0x09, ("alt",)), (0x2E, ("ctrl", "alt"))):
        return "fehler", ue("{1} ist für Windows und die Menüs reserviert, nimm eine andere Taste", t)
    if (vk, mods) in _hub_tasten():
        return "fehler", ue("{1} gehört schon „{2}“, nimm eine andere Taste", t, _hub_tasten()[(vk, mods)])
    for m in alle():
        if m["id"] != id_ and (m["vk"], tuple(m["mods"])) == (vk, mods):
            return "fehler", ue("{1} gehört schon „{2}“, nimm eine andere Taste", t, m["name"])
    g = gta_taste(vk)
    if g and not mods:
        from Module import gtatasten
        try:
            da = gtatasten.auf_taste(gtatasten.belegung(), g)
        except Exception as e:                             # GTAs Tastendatei nicht lesbar: dann ohne Hinweis
            protokoll(f"Eigenes Makro: GTA-Belegung nicht lesbar ({e!r})")
            da = []
        if da:
            return "warn", ue("Gespeichert. In GTA macht {1} dann nicht mehr „{2}“", t, gtatasten.text(da[0]))
    return "", ""
