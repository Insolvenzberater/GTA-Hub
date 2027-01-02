"""Alle Tasten des Hubs an einer Stelle (Wunsch 29.12.: „in Hotkeys die Tasten einstellen, verknüpft mit Makros und GTA-Tasten“).

Hier steht, was der Hub kann und auf welcher Taste es von Haus aus liegt. Geänderte Tasten stehen in hub.ini, Abschnitt
„Tasten“ (kommt mit in die Sicherung). Hotkeys-Tab, GTA-Tastatur und die Texte fragen alle hier nach,
abgefangen werden die Tasten in Lib/hotkeys.py. Eigene Makros (Lib/custommacros.py) laufen über dieselben Funktionen.
Liegt auf einer Taste schon etwas, ist das nur eine Info: Verboten ist nur, was Windows oder das Tippen kaputt machen würde."""
import os
import re

from . import custommacros, ini, paths, unlock
from .language import ue
from .log import protokoll

M3 = 0x04                                                  # mittlere Maustaste, nur für Instant Stop
_F = 0x6F                                                  # F1 = 0x70
# Kennung: (Gruppe, Text, Taste, Zusatztasten, nur in GTA)
TASTEN = {
    "f1": ("makros", "Snack-Menü", _F + 1, (), True), "f2": ("makros", "Panzerungs-Menü", _F + 2, (), True),
    "f3": ("makros", "Auto einlagern", _F + 3, (), True), "tueren": ("makros", "Alle Türen öffnen", _F + 4, (), True),   # Alt+F4 bleibt frei
    "f5": ("makros", "Sparrow bestellen", _F + 5, (), True),
    "f6": ("makros", "Sparrow einlagern", _F + 6, (), True), "m3": ("makros", "GTA Instant Stop", M3, (), True),
    "chat": ("overlay", "Overlay öffnen", ord("T"), (), True), "overlay": ("overlay", "Chat-Overlay ein/aus", _F + 7, (), True),
    "beitreten": ("overlay", "Crew-Lobby beitreten", _F + 10, (), True), "commend": ("overlay", "Crew commenden", _F + 11, (), True),
    "cashflow": ("hub", "Cashflow einmal einsammeln", _F + 8, (), True), "antisave": ("hub", "Anti-Save ausschalten", _F + 9, (), False),
    "jobwarp": ("hub", "Job-Warp", 0x23, (), True),           # Ende
    "panik": ("hub", "GTA sofort schließen", 0, (), True),      # von Haus aus keine Taste
    "zeigen": ("hub", "Hub zeigen / zurück zu GTA", _F + 11, ("shift",), False),
    "neustart": ("hub", "Hub neu starten + Update", _F + 12, ("shift",), False)}
# Was die festen Funktionen der Reihe nach tun (Hotkeys-Seite, an derselben Stelle wie die Schritte eines Makros)
ABLAUF = {
    "chat": ("Öffnet, was du eingerichtet hast: Chat, Karte und Teleporter", "Mit Chat: Enter schickt die Nachricht in den Crew-Chat", "Esc schließt alles wieder"),
    "overlay": ("Klappt das Chat-Overlay ein oder wieder aus",),
    "beitreten": ("Sucht die neueste offene Einladung im Crew-Chat", "Drückt in Discord auf „Beitreten“, ohne Discord zu öffnen", "Bestätigt die Frage in GTA"),
    "commend": ("Liest die Spielerliste in GTA", "Findet alle aus deiner CEO oder deinem MC", "Schickt den Commend in den Crew-Chat"),
    "cashflow": ("Schaut nach, ob Cashflow schon fällig ist", "Sammelt einmal ein, sonst erinnert dich der Hub später"),
    "antisave": ("Schaltet Anti-Save aus, wenn es an ist",),
    "jobwarp": ("Nur in einem Job drücken", "Tritt über Steam dem ersten Bot aus deiner Liste bei, der in GTA ist", "GTA setzt dich dort ab, wo der Job ist"),
    "panik": ("Beendet GTA im selben Moment, ohne Nachfrage", "Geht auch, während ein Skript läuft", "Was GTA noch nicht gespeichert hat, ist weg"),
    "zeigen": ("Holt den Hub nach vorne", "Nochmal drücken: zurück zu GTA"),
    "neustart": ("Holt ein neues Update, wenn es eins gibt", "Startet den Hub neu")}
SKRIPTE = ("cashflow", "antisave", "jobwarp")                         # nur da, wenn die Skripte aktiviert sind
CREW = ("beitreten", "commend")                                       # nur da, wenn du in der HTPC-Crew bist
MENUE_MAKROS = ("f1", "f2", "f3", "tueren", "f5", "f6")    # Tastenfolgen im Interaktionsmenü (Module/macros.py)
MAKROS = (*MENUE_MAKROS, "m3")
_ABSCHNITT = "Tasten"
_NIE = {0x08, 0x0D, 0x1B, 0x14, 0x90, 0x91, 0x2C, 0x5B, 0x5C}  # Rück, Enter, Esc (Menüs), Feststell-/Num-/Rollen-Taste, Druck, Win
_geaendert = None                                          # {Kennung: (vk, mods)}
_bel = (None, {})                                          # GTAs Belegung, gemerkt bis sich ihre Dateien ändern


def _laden() -> dict:
    global _geaendert
    if _geaendert is None:
        aus = {}
        for k, w in ini.abschnitt_lesen(paths.daten("hub.ini"), _ABSCHNITT).items():
            vk, _, mods = w.partition(" ")
            if k in TASTEN and vk.isdigit() and int(vk) < 256:
                aus[k] = int(vk), tuple(m for m in custommacros.MODS if m in mods.split("+"))
        _geaendert = aus
    return _geaendert


def neu_laden() -> None:
    global _geaendert
    _geaendert = None


def taste(id_: str) -> tuple:
    """(vk, Zusatztasten); vk 0 = keine Taste"""
    if id_ not in TASTEN:
        m = custommacros.holen(id_)
        return (m["vk"], tuple(m["mods"])) if m else (0, ())
    return _laden().get(id_) or TASTEN[id_][2:4]


def text(id_: str) -> str:
    return custommacros.taste_text(*taste(id_))


def name(id_: str) -> str:
    if id_ in TASTEN:
        return ue(TASTEN[id_][1])
    m = custommacros.holen(id_)
    return m["name"] if m else id_


def geaendert(id_: str) -> bool:
    return id_ in TASTEN and taste(id_) != TASTEN[id_][2:4]


def da(id_: str) -> bool:
    """Gibt es diese Funktion gerade?"""
    if id_ in CREW:
        from Module import crew
        return crew.htpc()
    return id_ not in SKRIPTE or unlock.an()


def liste(gruppe: str) -> list:
    """Kennungen einer Gruppe, wie sie im Hotkeys-Tab stehen; eigene Makros hinter den mitgebrachten"""
    aus = [k for k, t in TASTEN.items() if t[0] == gruppe and da(k)]
    return aus + ([m["id"] for m in custommacros.alle()] if gruppe == "makros" else [])


def alle() -> list:
    return [k for g in ("makros", "overlay", "hub") for k in liste(g)]


def tippt(vk: int, mods=()) -> bool:
    """Schreibt man mit dieser Taste? Dann darf der Hub sie außerhalb von GTA nie wegnehmen."""
    return not ({"ctrl", "alt"} & set(mods)) and not (0x70 <= vk <= 0x87 or vk in (M3, 0x13, 0x2D, 0x5D))


def griff(id_: str) -> tuple:
    """(vk, Zusatztasten, nur mit GTA vorne) für den Tastatur-Hook"""
    vk, mods = taste(id_)
    return vk, mods, tippt(vk, mods)


def setzen(id_: str, vk: int, mods=()) -> None:
    """Gilt sofort. vk 0 = keine Taste"""
    from . import hotkeys
    mods = tuple(m for m in custommacros.MODS if m in mods)
    if id_ in TASTEN:
        if (vk, mods) == TASTEN[id_][2:4]:
            _laden().pop(id_, None)
            ini.loeschen(paths.daten("hub.ini"), _ABSCHNITT, id_)
        else:
            _laden()[id_] = vk, mods
            paths.daten_anlegen()
            ini.schreiben(paths.daten("hub.ini"), _ABSCHNITT, id_, f"{vk} {'+'.join(mods)}".strip())
        hotkeys.kuerzel.umlegen()
    else:
        from Module import macros
        custommacros.aendern(id_, vk=vk, mods=list(mods))
        macros.eigene_anmelden()
    protokoll(f"Hotkeys: {id_} liegt jetzt auf {text(id_) or 'keiner Taste'}")


def standard(id_: str) -> None:
    if id_ in TASTEN:
        setzen(id_, *TASTEN[id_][2:4])


# --- Was liegt sonst noch auf der Taste? (nur Info) --------------------------------------------------------------------
def gta_belegung() -> dict:
    global _bel
    from Module import accounts, gtakeys

    def zeit(p):
        try:
            return os.stat(p).st_mtime_ns if p else 0
        except OSError:
            return 0
    try:
        stand = zeit(accounts._neueste(accounts.TASTEN_DATEI)), zeit(paths.daten(gtakeys.WUNSCH_DATEI))
        if stand != _bel[0]:
            _bel = stand, gtakeys.belegung()
    except Exception as e:                                 # GTAs Tastendatei nicht lesbar: dann ohne Hinweis
        protokoll(f"Hotkeys: GTA-Belegung nicht lesbar ({e!r})")
        _bel = (None, {})
    return _bel[1]


def von_gta() -> set:
    """Tasten, auf denen in GTA selbst etwas liegt"""
    from Module import gtakeys
    b = gta_belegung()
    return {t for t in {*gtakeys.SCAN.values(), "MOUSE_LEFT", "MOUSE_RIGHT", "MOUSE_MIDDLE", "MOUSE_EXTRABTN1", "MOUSE_EXTRABTN2", *gtakeys.RAD}
            if gtakeys.auf_taste(b, t)} | {"KEY_GRAVE", "KEY_HOME", "KEY_ESCAPE"} if b else set()      # die letzten drei fest in GTA


def gta_text(t: str) -> list:
    """Das liegt in GTA auf dieser Taste (Hinweis im Tastatur-Bild)"""
    from Module import gtakeys
    namen = list(dict.fromkeys(gtakeys.text(a) for a in gtakeys.auf_taste(gta_belegung(), t)))
    if not namen and t in ("KEY_GRAVE", "KEY_HOME"):
        namen = [gtakeys._de(gtakeys.FEST[t])]
    return ["GTA: " + ", ".join(namen[:4]) + (" …" if len(namen) > 4 else "")] if namen else []


def pruefen(vk: int, mods, id_: str) -> str:
    """"" = geht, sonst warum diese Taste nicht geht"""
    mods = tuple(m for m in custommacros.MODS if m in mods)
    t = custommacros.taste_text(vk, mods)
    if vk in _NIE or (vk, mods) in ((0x73, ("alt",)), (0x09, ("alt",)), (0x2E, ("ctrl", "alt"))):
        return ue("{1} ist für Windows und die Menüs reserviert, nimm eine andere Taste", t)
    if id_ in TASTEN and not TASTEN[id_][4] and tippt(vk, mods):
        return ue("„{1}“ geht auch außerhalb von GTA. Nimm eine F-Taste oder {2} mit Strg oder Alt, sonst fehlt sie dir beim Tippen", name(id_), t)
    return ""


def in_gta() -> dict:
    """{GTA-Taste: wofür} – diese Tasten fängt der Hub in GTA gerade ab, dort kommen sie nicht an."""
    from Module import antisave, teleport
    aus = {}
    for k in alle():
        if k == "chat" and not teleport.t_menue() \
                or k == "antisave" and not antisave.aktiv():
            continue
        vk, mods = taste(k)
        g = custommacros.gta_taste(vk) if vk and not mods else ""
        if g:
            aus[g] = f"{aus[g]}, {name(k)}" if g in aus else name(k)
    return aus


# --- Texte -------------------------------------------------------------------------------------------------------------
_IM_TEXT = {"F7": "overlay", "F8": "cashflow", "F9": "antisave", "F10": "beitreten", "F11": "commend",
            "Umschalt+F12": "neustart", "Shift+F12": "neustart"}
_SUCHE = re.compile(r"(?<![\w+])(" + "|".join(re.escape(k) for k in sorted(_IM_TEXT, key=len, reverse=True)) + r")(?!\w)")


def mit_tasten(t: str) -> str:
    """„F10 bricht ab“ -> die Taste, die wirklich eingestellt ist"""
    def neu(m):
        k = _IM_TEXT[m.group(1)]
        return (text(k) or ue("(keine Taste)")) if geaendert(k) else m.group(1)
    return _SUCHE.sub(neu, t)
