"""Autos – eigene Garagen einlesen und Autos per Mechaniker anfordern (Wunsch 12./13.12.).

Scannen (13.12., live erkundet): Interaktionsmenü (M) -> Fahrzeuge verwalten -> Fahrzeugstandorte. Dort steht
„GARAGE AUSWÄHLEN  1 / 21“ und jede Garage zeigt ALLE Stellplätze, leere als „Leer“ – so stehen Plätze und
Positionen fest, ohne dass vorher etwas angelegt sein muss. Jede Garage: Enter, Liste „FAHRZEUG AUSWÄHLEN“ lesen
(11–20 Plätze mit Zähler „1 / 20“: oben lesen, einmal Hoch = die unteren 10; mehr -> durchblättern), zurück, Runter. Etagen („EBENE AUSWÄHLEN“ – Firmengaragen,
Nachtclub, Arena, Eclipse Blvd, Vinewood-Club; „IMMOBILIE AUSWÄHLEN“ – Villen) werden genauso durchgegangen.
Ganz leere Garagen sind grau („Diese Garage ist leer.“) und gehen nicht auf – die überspringt der Scan (1.1.79).
In Autolisten drückt der Scan NIE Enter (dort hieße Enter „Fahrzeug umparken“). Ergebnis je Steam-Konto in
data\\cars.json, nach jeder Garage gespeichert.

Anfordern: Mechaniker anrufen (dort fehlen die leeren Plätze, dafür steht der Terrorbyte drin), Garage und Etage
über den Namen suchen, das Auto über seine Position unter den belegten Plätzen. Vor jedem Enter prüft der Hub per
Texterkennung, dass wirklich das richtige Auto markiert ist – sonst bricht er ab („bitte neu scannen“).

Gelesen wird das GTA-Bild im Hintergrund (PrintWindow) mit der Windows-Texterkennung (Lib\\ocr.py).
Während des Ablaufs sind Maus und Tastatur gesperrt – Esc 1 s halten bricht ab.
"""
import difflib
import functools
import json
import os
import re
import threading

from Lib import phonecall, vision, files, sendkeys, gtascreen, ini, ocr, paths, timings, steamhold, winapi, clock
from Lib.log import protokoll
from Lib.language import ue
from Module import vehicles

KEY = timings.TASTEN
INI = paths.daten("hub.ini")
DATEI = paths.daten("cars.json")

# Menü-Raster (Anteile der Bildhöhe H; gleich wie die Spielerliste, gemessen 768 … 1440 px)
ZEILE_Y0, ZEILE_ABST = 0.0667, 0.03467
SICHTBAR = 10                    # so viele Einträge zeigt ein GTA-Menü auf einmal
KOPF_BIS = 0.05
MARKIER_X = (0.36, 0.42)         # rechts in der Zeile: weiß = markierte Zeile (Text reicht selten so weit)
TEXT_X = (0.035, 0.30)
RAND_X = 0.032                   # Menükasten beginnt bei 0,027, der Text bei 0,036
GRAU_AB = 110                    # markierte Zeile: graue Schrift ist mindestens ~150 hell, normale fast schwarz
AUTOS_MAX = 300                  # Sicherung beim Durchblättern einer Garage

_BESCHREIBUNG = re.compile(r"lieferung\s*anfordern|request\s*delivery|garage\s*ist\s*leer|garage\s*is\s*empty",
                           re.IGNORECASE)
# Hinweis „Diese Garage ist leer.“, auch halb gelesen („Garage i leer“)
_LEER = re.compile(r"(garage|ebene|etage|immobilie|floor|level|property)\W*\w{0,3}\s*(leer|empty)", re.IGNORECASE)
# Beschreibungsbox unter der Liste, auch halb gelesen („ieferun anfordern?“, 13.12.) – kein Auto hat ein „?“
_BOX = re.compile(r"anford|\?\s*$|request\s*deliv|ist\s*leer|is\s*empty|^\s*w[äa]hle\s|zum\s*umparken|u\s*parken|\baus\.\s*$|^\s*(select|choose)\s",
                  re.IGNORECASE)
_LEER_PLATZ = re.compile(r"(^|\s)(l\s?e\s?e?\s?r|empty)\s*$", re.IGNORECASE)   # freier Platz („- l. Leer“, „Le r“ gelesen)
_ZAEHLER = re.compile(r"(?:^|\s)([0-9Il|]{1,3})\s*/\s*([0-9Il|]{1,3})\s*$")   # „I / 21“ = 1 / 21
_VERLASSEN = re.compile(r"^\s*(verlassen|leave|exit)\s*$", re.IGNORECASE)   # letzter Eintrag mancher Garagen – kein Auto

laeuft = ""                      # "scan" / "anfordern" während eines Ablaufs
abbruch = False
meldung, meldung_art = "", "info"
fortschritt = ""                 # z. B. „Garage 4 / 19“
_lock = threading.Lock()


# ------------------------------------------------------------------------------
# Daten
# ------------------------------------------------------------------------------
def konto() -> str:
    try:
        from Module import accounts
        a = accounts.aktiv()
        return (a or {}).get("name") or ""
    except Exception:
        return ""


_datei_lock = threading.Lock()   # Seite liest, Scan schreibt – nie im selben Moment
_zuletzt = {}                    # letzter gelesener/geschriebener Stand, falls die Datei gerade gesperrt ist


def _lesen_datei() -> dict:
    """OSError, wenn die Datei da, aber gerade gesperrt ist – das heißt nicht „keine Garagen“."""
    global _zuletzt
    try:
        with _datei_lock, open(DATEI, encoding="utf-8") as f:
            d = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    _zuletzt = d if isinstance(d, dict) else {}
    return _zuletzt


def _alle() -> dict:
    try:
        return _lesen_datei()
    except OSError:
        return json.loads(json.dumps(_zuletzt))


def laden(name: str = None) -> dict:
    """Abbild des Kontos: {"zeit": "…", "anzahl": N, "garagen": [{"nr", "name", "leer", "autos": [...]}]} oder {}."""
    ab = _alle().get(konto() if name is None else name, {})
    for g in ab.get("garagen", []):               # früher gespeicherte Lesefehler („4 Hakuchou Drag“, „Leer&“)
        for d in list(g.get("etagen", [])) + [g]:
            if d.get("plaetze"):
                d["plaetze"] = [_platz_merken(x) for x in d["plaetze"]]
            if d.get("autos"):
                d["autos"] = [x for x in map(_platz_merken, d["autos"]) if x]
                if not d["autos"]:
                    d["leer"] = True
        if g.get("etagen") and g.get("gescannt"):
            g["leer"] = all(e.get("leer") for e in g["etagen"])
    return ab


@functools.lru_cache(maxsize=4096)
def _platz_merken(t) -> str:
    return platz_text(t)


PLAETZE = 10                     # normale Garage: 10 Stellplätze (Wunsch 13.12.)


def _leere_garage(nr: int, spez: dict = None) -> dict:
    g = {"nr": nr, "name": "", "leer": None, "autos": [], "gescannt": ""}
    if spez is not None:
        g["etagen"] = [{"nr": i + 1, "name": "", "leer": None, "autos": []} for i in range(len(spez.get("etagen", [])))]
    return g


def vorbereiten(ab: dict, n: int) -> dict:
    """Feste Liste (Wunsch 13.12.): n Garagen, jede mit ihren Plätzen (normal 10, Spezialgaragen laut ab["spezial"]),
    erst einmal leer/nicht gescannt. Gescannte Werte bleiben stehen. Der Scan füllt nur noch diese Felder."""
    ab.setdefault("plaetze", PLAETZE)
    spezial = ab.setdefault("spezial", {})
    alt = {x.get("nr"): x for x in ab.get("garagen", [])}
    neu = []
    for nr in range(1, n + 1):
        sp = spezial.get(str(nr))
        g = alt.get(nr) or _leere_garage(nr, sp)
        g.setdefault("gescannt", "")
        if sp is not None:                        # Etagen-Felder passend zum Plan
            et = g.get("etagen") or []
            g["etagen"] = [et[i] if i < len(et) else {"nr": i + 1, "name": "", "leer": None, "autos": []}
                           for i in range(max(len(sp.get("etagen", [])), len(et)))]
        neu.append(g)
    ab["anzahl"], ab["garagen"] = n, neu
    return ab


def plaetze(ab: dict, nr: int, etage: int = 0) -> int:
    """Stellplätze einer Garage (etage 0) bzw. einer Etage – gezählt beim Scan, sonst laut Plan."""
    g = next((x for x in ab.get("garagen", []) if x.get("nr") == nr), None)
    if g:
        d = g["etagen"][etage - 1] if etage and etage <= len(g.get("etagen", [])) else (g if not etage else None)
        if d and d.get("plaetze"):
            return len(d["plaetze"])
    sp = ab.get("spezial", {}).get(str(nr))
    if sp and etage:
        e = sp.get("etagen", [])
        return e[etage - 1] if etage <= len(e) else 10
    return ab.get("plaetze", PLAETZE)


plaetze_zahl = plaetze              # unter diesem Namen, wo „plaetze“ schon eine Liste ist


def anzeige() -> dict:
    return laden()


def speichern(abbild: dict, name: str = None) -> None:
    global _zuletzt
    paths.daten_anlegen()
    for versuch in range(50):                     # höchstens 1 s
        try:
            d = dict(_lesen_datei())
            break
        except OSError:                           # nie mit leerem Stand weiter: die anderen Konten wären weg
            if versuch == 49:
                raise
            clock.schlafen(20)
    d[konto() if name is None else name] = abbild
    text = json.dumps(d, ensure_ascii=False, indent=1)
    tmp = DATEI + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    files.tauschen(tmp, DATEI, sperre=_datei_lock)
    _zuletzt = json.loads(text)


def hoch() -> int:
    """Wie oft „Hoch“ in den Kontakten bis zum Mechaniker – steckt als Anzahl in der Folge autos.kontakt."""
    try:
        return int(timings.folge("autos.kontakt")[0][1])
    except (IndexError, ValueError, TypeError):
        return 3


def hoch_setzen(n: int) -> None:
    n = max(0, min(30, int(n)))
    for satz in timings.SAETZE:
        f = timings.folge("autos.kontakt", satz)
        if f:
            timings.schritt_setzen("autos.kontakt", satz, 0, n, f[0][2], f[0][3])


def _setzen(text: str, art: str = "info") -> None:
    global meldung, meldung_art
    meldung, meldung_art = text, art
    protokoll(f"Autos: {text}")


def abbrechen() -> None:
    global abbruch
    abbruch = True


# ------------------------------------------------------------------------------
# Menü lesen
# ------------------------------------------------------------------------------
def _zeile_y(H: int, k: int) -> int:
    return int((ZEILE_Y0 + k * ZEILE_ABST) * H)


def markiert(bgra):
    """Platz der markierten Zeile (weißer Hintergrund) oder None."""
    H = bgra.shape[0]
    x0, x1 = int(MARKIER_X[0] * H), int(MARKIER_X[1] * H)
    for k in range(SICHTBAR):
        y = _zeile_y(H, k)
        if y + 4 > H:
            break
        if float(bgra[y - 3:y + 4, x0:x1, :3].min(axis=2).mean()) > 120:
            return k
    return None


def grau(bgra, k: int, ist_markiert: bool) -> bool:
    """Grauer Eintrag = leere Garage. Markiert: grau auf weiß (kein dunkler Text); sonst: Text nicht weiß."""
    import numpy as np
    H = bgra.shape[0]
    y, r = _zeile_y(H, k), max(2, int(ZEILE_ABST * H * 0.3))
    feld = bgra[y - r:y + r, int(TEXT_X[0] * H):int(TEXT_X[1] * H), :3].min(axis=2)
    if ist_markiert:
        return int((feld < GRAU_AB).sum()) == 0
    return int(np.percentile(feld, 99.5)) < 200


def menue(bgra) -> dict:
    """GTA-Bild -> {"kopf", "zaehler" (i, n) | None, "zeilen" {platz: text}, "unten", "markiert", "grau"}."""
    import cv2
    H, W = bgra.shape[:2]
    aus = bgra[0:int(H * 0.5), 0:min(W, int(H * 0.45)), :3].copy()
    x0 = int(RAND_X * H)                         # 1.2.8: links neben dem Menü scheint das Spiel durch – daraus las die
    aus[:, :x0] = aus[:, x0:x0 + 1]              # Texterkennung Zeichen vor dem Namen („4 Hakuchou Drag“)
    mk = markiert(bgra)
    if mk is not None and grau(bgra, mk, True):  # 1.1.79: grau auf weiß („3 Alta St“ -> „3 st“) – Kontrast hoch
        y, r = _zeile_y(H, mk), int(ZEILE_ABST * H * 0.42)
        aus = aus.copy()
        aus[y - r:y + r] = ((aus[y - r:y + r].astype("float32") - 150) * (255 / 55)).clip(0, 255).astype("uint8")
    # 1.2.10: Der Kasten ist durchscheinend – ein helles Fenster dahinter verdarb einzelne Zeilen („urismo“, „Leeæ“, 24.12.).
    # Text ist in allen Farbkanälen hell (weiß 240, grau 155), der Hintergrund bleibt darunter: abziehen, Rest strecken
    a, e = _zeile_y(H, -0.5), _zeile_y(H, SICHTBAR - 0.5)
    mitte = ((aus[a:e].min(2).astype("float32") - 75) * (255 / 115)).clip(0, 255).astype("uint8")[:, :, None]
    if mk is not None:
        a2, e2 = max(a, _zeile_y(H, mk - 0.5)) - a, max(a, _zeile_y(H, mk + 0.5)) - a
        mitte = mitte.repeat(3, 2)
        mitte[a2:e2] = aus[a + a2:a + e2]        # markierte Zeile: dunkel auf weiß, bleibt wie sie ist
    aus[a:e] = mitte
    f = max(1.0, 1500 / H)                       # 1500 hoch liest am besten (Test 12.12.)
    kopf, zaehler, stuecke, unten, box_k = [], None, {}, [], None
    for t, x, y, b, h in ocr.zeilen(cv2.resize(aus, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)) or []:
        ym, xx = (y + h / 2) / f, x / f
        if ym < KOPF_BIS * H:
            m = _ZAEHLER.search(t)
            if m:
                zaehler = tuple(int(re.sub(r"[Il|]", "1", x)) for x in m.groups())
                t = t[:m.start()]
            if t.strip():
                kopf.append(t)
            continue
        kf = (ym / H - ZEILE_Y0) / ZEILE_ABST
        k = round(kf)
        if (_BOX.search(t) or _BESCHREIBUNG.search(t)) and kf > -0.5:
            box_k = kf if box_k is None else min(box_k, kf)      # Box steht direkt unter dem letzten Platz
        # Zeilen liegen höchstens 0,07 Zeilen neben dem Raster, die Box unter einer halbvollen Liste 0,2 darunter
        if (_BESCHREIBUNG.search(t) or _BOX.search(t) or not (0 <= k < SICHTBAR)
                or abs(ym - _zeile_y(H, k)) > ZEILE_ABST * H * 0.15):
            unten.append(t)
            continue
        stuecke.setdefault(k, []).append((xx, t.strip()))
    zeilen = {k: " ".join(t for _x, t in sorted(v)) for k, v in stuecke.items()}
    kopf_t = " ".join(kopf).upper()
    if ("FAHRZEUG" in kopf_t or "VEHICLE" in kopf_t) and zaehler is None and box_k is not None:
        # Graue „Leer“ liest die Texterkennung oft gar nicht (13.12. live) – die Plätze verrät die Box darunter
        for k in range(min(SICHTBAR, int(box_k + 0.05))):
            if k not in zeilen and grau(bgra, k, k == mk):
                zeilen[k] = "Leer"
    gr = {k: grau(bgra, k, k == mk) for k in zeilen}
    for k, t in zeilen.items():
        t = _sauber(t)
        if gr[k]:
            t = re.sub(r"^[Il1]\s+(?=\S)", "", t)      # graue Schrift: Rand wird gern als „I “ gelesen
        zeilen[k] = t.strip()
    return {"kopf": kopf_t.strip(), "zaehler": zaehler, "zeilen": zeilen, "unten": " ".join(unten),
            "markiert": mk, "grau": gr, "box_k": box_k}


def ist_leer(m: dict) -> bool:
    """Markierter Eintrag grau = leer. Die Farbe zählt; der Hinweis „Diese Garage ist leer.“ unten kann nach Runter
    noch vom vorigen Eintrag stehen (wie bei den Safes)."""
    k = m.get("markiert")
    return k is not None and m["grau"].get(k, False)


def sicher_leer(m: dict) -> bool:
    """1.1.79: grau UND der Hinweis steht da – so eine Garage öffnet GTA gar nicht, Enter wäre umsonst."""
    return ist_leer(m) and bool(_LEER.search(m["unten"]))


def _sauber(t: str) -> str:
    """Rand-Striche weg, die die Texterkennung gern dazuliest („— Toreador“, „Cyclone 11 -“, „- l. Leer“)."""
    t = re.sub(r"^[\s\-—–_|¦!.,:;'`~]+", "", t)
    t = re.sub(r"[;•·]+$", "", re.sub(r"\s+$", "", t))      # „Ardent;•“
    t = re.sub(r"\bB[lI|]\b", "B1", t)                     # „Arenawerkstatt Bl“ = B1
    return re.sub(r"[\s\-—–_|¦]+$", "", t).strip()


def auto_name(t: str) -> str:
    """Autoname ohne vorangestellte Ziffer („4 Entity MT“ -> „Entity MT“): kein Fahrzeug in GTA fängt mit Ziffer +
    Leerzeichen an (10F, 190z, 300R, 811, 8F, 9F schreiben sie zusammen). Garagen wie „3 Alta St“ schon."""
    return re.sub(r"^\d{1,2}\s+(?=\S{2})", "", _sauber(t))


def ist_leer_platz(t: str) -> bool:
    """„Leer“, auch verlesen: „Leer&“, „Leers.“, „Leeæ“, „Leerx“ (1.2.10; kein Auto heißt auch nur so ähnlich)."""
    t = t or ""
    if _LEER_PLATZ.search(t) and len(t) <= 14:
        return True
    w = re.sub(r"[^a-z]", "", t.lower().replace("æ", "er").replace("å", "e"))
    return len(t) <= 9 and 3 <= len(w) <= 6 and any(difflib.SequenceMatcher(None, w, x).ratio() >= 0.75 for x in ("leer", "empty"))


def platz_text(t: str) -> str:
    """Gelesener Stellplatz -> Autoname (Lesefehler verbessert) oder "" für frei. 1.3.6 (Wunsch 26.12.): ohne
    „(zerstört)“ – repariert steht das Auto ja wieder am selben Platz."""
    t = auto_name(t)
    return "" if not t or ist_leer_platz(t) else vehicles.ohne_zustand(vehicles.richtig(t)) or t


def markiert_text(m: dict) -> str:
    k = m.get("markiert")
    return m["zeilen"].get(k, "") if k is not None else ""


def _norm(t: str) -> str:
    t = t.lower().replace("ß", "ss")
    return re.sub(r"[^a-z0-9äöü]", "", t.replace("i", "l").replace("1", "l").replace("o", "0"))


def gleich(a: str, b: str) -> bool:
    """Gleicher Garagen-/Autoname trotz kleiner Lesefehler."""
    x, y = _norm(a), _norm(b)
    if re.findall(r"\d+", x) != re.findall(r"\d+", y):      # „Garage 9“ ≠ „Garage 10“, „Firmengarage 1“ ≠ „… 3“
        return False
    return bool(x) and bool(y) and (x == y or difflib.SequenceMatcher(None, x, y).ratio() >= 0.8)


def ist_mechaniker(m) -> bool:
    return bool(m) and "MECHANI" in m["kopf"] and m["zaehler"] is not None


def ist_autoliste(m) -> bool:
    return bool(m) and ("FAHRZEUG" in m["kopf"] or "VEHICLE" in m["kopf"])


def ist_garagenliste(m) -> bool:
    """Interaktionsmenü -> Fahrzeugstandorte: „GARAGE AUSWÄHLEN  1 / 21“."""
    return bool(m) and m["zaehler"] is not None and bool(re.search(r"GARAGE AUSW|(SELECT|CHOOSE) (A |YOUR )?GARAGE", m["kopf"]))


def ist_untermenue(m) -> bool:
    """Etagen-Menü einer Garage („EBENE AUSWÄHLEN“, „IMMOBILIE AUSWÄHLEN“, beim Mechaniker „FIRMENGARAGEN“ …):
    eigene Überschrift, weder Garagenliste noch Autoliste, mit Einträgen und einer markierten Zeile."""
    return bool(m) and bool(m["kopf"]) and not ist_mechaniker(m) and "MECHANI" not in m["kopf"] \
        and not ist_garagenliste(m) and not ist_autoliste(m) and bool(m["zeilen"]) and m["markiert"] is not None


# ------------------------------------------------------------------------------
# Tasten und Warten
# ------------------------------------------------------------------------------
# Hintergrundmodus (1.4.0): dieselben Menüs mit dem virtuellen Controller, GTA bleibt hinten (Lib\\steamhold.py)
PADTASTE = {"Up": "Up", "Down": "Down", "Left": "Left", "Right": "Right", "Enter": "A", "BackSpace": "B", "m": "Back"}
PAD_HALTEN = 60                  # ms, wie Cashflow: kürzere Tipper verschluckt Steam
PAD_MENUE = 700                  # ms: Interaktionsmenü = Ansicht-Taste gedrückt halten
_pad = None                      # gesetzt = dieser Ablauf läuft im Hintergrund


def _weiter() -> bool:
    return not abbruch and (_pad is not None or winapi.gta_aktiv())


def _folge(id_: str) -> bool:
    for name, mal, halten, pause in timings.folge(id_):
        for _ in range(mal):
            if not _weiter():
                return False
            if not name:
                clock.schlafen(pause)
                continue
            if _pad is not None:
                p = PADTASTE[name if len(name) > 1 else name.lower()]
                _pad.tap(p, PAD_MENUE if p == "Back" else max(PAD_HALTEN, halten))
                clock.schlafen(pause)
                continue
            k = KEY[name]
            sendkeys.send(k, False)
            clock.schlafen(halten)
            sendkeys.send(k, True)
            clock.schlafen(pause)
    return True


def _lesen(g):
    a = vision.fenster(g)
    return menue(a.bgra) if a is not None else None


def _warte(g, pruefen, limit_id: str):
    """Liest das Menü im Takt, bis pruefen(m) stimmt -> m, sonst None (Zeit um / Abbruch)."""
    ende = clock.jetzt() + timings.wert(limit_id)
    takt = max(20, timings.wert("autos.sys_takt"))
    while not abbruch:
        m = _lesen(g)
        if m and pruefen(m):
            if limit_id in ("autos.sys_menue", "autos.sys_anruf"):   # neues Menü: erst zur Ruhe kommen lassen
                clock.schlafen(timings.wert("autos.sys_ruhe"))
                m = _lesen(g) or m
            return m
        if clock.jetzt() >= ende:
            return None
        clock.schlafen(takt)
    return None


TIPP_VERSUCHE = 3                # 13.12.: ein 5-ms-Tipper kommt nicht immer an (kürzer als ein Bild) -> nachtippen


def _tippen(g, alt: dict, folge_id: str):
    """Runter/Hoch antippen, bis sich Markierung, Zähler oder Zeilen geändert haben -> neues Menü.
    Nichts bewegt nach autos.sys_tipp -> nochmal tippen (höchstens TIPP_VERSUCHE). Zu weit springen geht
    nicht: getippt wird erst wieder, wenn sich seit dem letzten Tipper nichts bewegt hat."""
    def anders(m):
        if m["kopf"] != alt["kopf"]:
            return False
        if alt["zaehler"]:          # Menü mit „2 / 19“: nur der erwartete nächste Zähler zählt (13.12.: flackernde
            i, n = alt["zaehler"]   # Texterkennung / falsch gelesene Zahl galt sonst schon als „bewegt“)
            soll = (i - 2) % n + 1 if folge_id in ("autos.hoch", "autos.s_hoch") else i % n + 1
            return m["zaehler"] == (soll, n)
        return m["markiert"] is not None and m["markiert"] != alt["markiert"]   # ohne Zähler: nur die Markierung
    for v in range(TIPP_VERSUCHE):
        if not _folge(folge_id):
            return None
        m = _warte(g, anders, "autos.sys_tipp" if v < TIPP_VERSUCHE - 1 else "autos.sys_navi")
        if m is not None or abbruch:
            return m
        protokoll(f"Autos: {'Hoch' if folge_id in ('autos.hoch', 'autos.s_hoch') else 'Runter'} nicht angekommen – nochmal")
    return None


modus = "mechaniker"             # "standorte" beim Scan (Interaktionsmenü), sonst Mechaniker


def _runter(g, alt: dict):
    """Eine Zeile runter -> neues Menü, sobald sich Markierung oder Zähler geändert haben."""
    return _tippen(g, alt, "autos.s_runter" if modus == "standorte" else "autos.runter")


def _hoch_eins(g, alt: dict):
    return _tippen(g, alt, "autos.s_hoch" if modus == "standorte" else "autos.hoch")


def _zum_zaehler(g, m: dict, ziel: int):
    """Liste mit Zähler „i / n“ (Mechaniker, lange Autolisten) bis Zähler == ziel. Ist „hoch“ kürzer (springt von
    oben ans Ende), geht er hoch. -> Menü oder None."""
    while m and m["zaehler"] and m["zaehler"][0] != ziel:
        i, n = m["zaehler"]
        runter = (ziel - i) % n
        m = _runter(g, m) if runter <= n - runter else _hoch_eins(g, m)
        if m is None or not m["zaehler"] or m["zaehler"][0] == i:
            return None
    return m


def _zum_platz(g, m: dict, ziel: int):
    """Liste ohne Zähler (bis 10 Einträge, Etagen): runter bis die markierte Zeile == ziel (ab 0)."""
    while m and m["markiert"] != ziel:
        alt = m["markiert"]
        m = _runter(g, m)
        if m is None or m["markiert"] == alt:
            return None
    return m


def _vor_enter(seit: float) -> None:
    """Kurz warten nach Runter (24.12. gemessen: Enter kommt schon nach 50 ms an, bis 1.2.7 waren es 1,5 s)."""
    rest = timings.wert("autos.vor_enter") - (clock.jetzt() - seit)
    if rest > 0:
        clock.schlafen(rest)


def _gta_holen(g) -> bool:
    if winapi.ist_aktiv(g):
        return True
    sendkeys.win_activate(g, timings.wert("autos.sys_aktivieren"))
    if not sendkeys.win_wait_active(g, 5, timings.wert("autos.sys_fokus")):
        return False
    clock.schlafen(timings.wert("autos.fokus"))
    return True


def _menues_zu(g) -> bool:
    """Alles schließen, auch einen Anruf: Solange einer läuft, geht weder das Handy noch ein Menü auf."""
    def weg():
        phonecall.wegdruecken(g, lambda: _folge("autos.zurueck"), _weiter)
    weg()
    if not _folge("autos.anfang"):
        return False
    weg()                                        # kam genau in dem Moment
    return _weiter()


def standorte(g):
    """Menüs zu, Interaktionsmenü -> Fahrzeuge verwalten -> Fahrzeugstandorte -> „GARAGE AUSWÄHLEN“ oder None."""
    if not _menues_zu(g) or not _folge("autos.interaktion"):
        return None
    return _warte(g, ist_garagenliste, "autos.sys_menue")


def anrufen(g):
    """Menüs zu, Handy, Kontakte, Mechaniker anrufen -> sein Menü (mit Zähler) oder None."""
    if not _menues_zu(g):
        return None
    for id_ in ("autos.handy", "autos.kontakt", "autos.anrufen"):
        if not _folge(id_):
            return None
    return _warte(g, ist_mechaniker, "autos.sys_anruf")


# ------------------------------------------------------------------------------
# Scannen
# ------------------------------------------------------------------------------
def autos_lesen(g, m: dict):
    """Offene Liste „FAHRZEUG AUSWÄHLEN“ -> [Autos] (in Menü-Reihenfolge) oder None (abgebrochen).
    Ohne Zähler: alles steht auf einer Seite (bis 10) – eintragen und fertig (13.12.: kein Prüf-Hoch mehr;
    mehr als 10 Autos zeigt GTA immer mit Zähler „1 / N“). Mit Zähler bis 20 (Wunsch 13.12.): oben 10 lesen,
    einmal Hoch -> Markierung springt auf den letzten Platz und GTA zeigt die unteren 10 (Plätze N-9 … N).
    Zugeordnet wird über die Platznummer, nicht über den Namen (3× „Vigilante“ bleibt 3×). Über 20: per Runter."""
    m = _stabil(g, m)                            # erst lesen, wenn zweimal hintereinander dasselbe dasteht
    if m is None:
        return None
    erste = [m["zeilen"][k] for k in sorted(m["zeilen"])]
    if m.get("zaehler"):                         # „1 / 14“: genau so viele, ab dem 11. durch Runter sichtbar
        n = m["zaehler"][1]
        autos, akt = erste[:n], m
        if n <= SICHTBAR:
            return autos
        if n <= 2 * SICHTBAR:                    # oben gelesen, einmal Hoch = unten
            u = _hoch_eins(g, m)
            u = u and _stabil(g, u)
            if u is None or u.get("zaehler") != (n, n):
                return None
            if u.get("markiert") not in (None, SICHTBAR - 1):
                protokoll(f"Autos: nach Hoch steht die Markierung nicht unten ({u.get('markiert')}) – Liste nicht sicher")
                return None
            unten = [u["zeilen"].get(k, "") for k in range(SICHTBAR)]
            return autos + unten[2 * SICHTBAR - n:]   # Platz n-9 … n; die ersten (20-n) hatten wir schon
        while akt["zaehler"][0] < SICHTBAR:      # Markierung bis zur letzten sichtbaren Zeile
            akt = _runter(g, akt)
            if akt is None or not akt["zaehler"]:
                return None
        while len(autos) < min(n, AUTOS_MAX):
            alt = akt["zaehler"][0]
            akt = _runter(g, akt)
            if akt is None or not akt["zaehler"] or akt["zaehler"][0] != alt + 1:
                return None
            autos.append(markiert_text(_stabil(g, akt) or akt))
        return autos
    return erste


verlassen_gesehen = False        # letzte gelesene Liste hatte unten „Verlassen“ (zählt im Zähler mit)


def _zusammen(bilder: list) -> tuple:
    """Mehrere Bilder desselben Menüs -> (Zeilen, sicher). Graue „Leer“ liest die Texterkennung oft gar nicht
    (13.12. live), die Anzahl der Plätze kommt deshalb aus der Lage der Box darunter (Mehrheit der Bilder);
    Autolisten mit Zähler zeigen immer 10. Fehlende Plätze darin = „Leer“. Text je Zeile = der häufigste
    (bei Gleichstand der längste). sicher = mindestens 3 Bilder und jede gelesene Zeile zweimal gleich."""
    from collections import Counter
    kopf, zaehler = bilder[-1]["kopf"], bilder[-1]["zaehler"]
    liste = "FAHRZEUG" in kopf or "VEHICLE" in kopf
    boxen = Counter(min(SICHTBAR, int(b["box_k"] + 0.05)) for b in bilder if b.get("box_k") is not None)
    if zaehler is None and boxen:
        plaetze = range(boxen.most_common(1)[0][0])
    elif zaehler is not None and liste:
        plaetze = range(min(SICHTBAR, zaehler[1]))
    else:
        alle = Counter(k for b in bilder for k in b["zeilen"])
        plaetze = sorted(k for k, n in alle.items() if n >= max(2, len(bilder) / 3))
    zeilen, sicher = {}, len(bilder) >= 3
    for k in plaetze:
        texte = Counter(b["zeilen"][k] for b in bilder if k in b["zeilen"])
        if not texte:
            zeilen[k] = "Leer" if liste else ""
            continue
        text, n = max(texte.items(), key=lambda x: (x[1], len(x[0])))
        zeilen[k] = text
        sicher &= n >= 2
    return zeilen, sicher


def _stabil(g, m: dict):
    """Menü sicher lesen (Wunsch 13.12.: „wenn die 10 Autos sicher erkannt wurden“). Hinter dem Menü läuft das
    Spielbild weiter, die Texterkennung liest eine Zeile deshalb mal ganz, mal halb („Scramjet“ / „jet“) oder graue
    „Leer“ gar nicht (live 13.12.). Darum zählt jede Zeile für sich (_zusammen), höchstens 8 Bilder.
    -> Menü (Zeilen zusammengeführt), None nur bei Abbruch."""
    bilder = [m]
    for _ in range(8):
        if abbruch:
            return None
        clock.schlafen(max(20, timings.wert("autos.sys_takt")))
        n = _lesen(g)
        if not n or n["kopf"] != m["kopf"] or n["zaehler"] != m["zaehler"]:
            continue
        bilder.append(n)
        zeilen, sicher = _zusammen(bilder)
        if sicher:
            return dict(n, zeilen=zeilen)
    if len(bilder) < 2:
        return m
    protokoll("Autos: Liste nicht ganz ruhig gelesen – je Zeile der häufigste Text")
    return dict(bilder[-1], zeilen=_zusammen(bilder)[0])


def _liste_lesen(g, a) -> list:
    """Autoliste a lesen und zurück -> Stellplätze [Name oder "" für „Leer“] (ohne „Verlassen“) oder None.
    Danach ist „zurück“ gedrückt."""
    global verlassen_gesehen
    roh = autos_lesen(g, a)
    if roh is None:
        return None
    roh = [auto_name(x) for x in roh]            # „Verlassen“ und die Box erkennt man nur am rohen Text
    verlassen_gesehen = any(_VERLASSEN.match(x) for x in roh)
    plaetze = [platz_text(x) for x in roh if not _VERLASSEN.match(x) and not _BOX.search(x)]
    if not _folge("autos.zurueck"):
        return None
    return plaetze


def _eintrag(nr: int, name: str, plaetze: list, **mehr) -> dict:
    autos = [x for x in plaetze if x]
    return dict({"nr": nr, "name": name, "leer": not autos, "autos": autos, "plaetze": plaetze,
                 "verlassen": verlassen_gesehen}, **mehr)


def _leer_eintrag(ab: dict, nr: int, name: str) -> dict:
    """Leere Garage, die GTA nicht öffnet (1.1.79): die Stellplätze bleiben so viele wie bisher bekannt."""
    alt = ab["garagen"][nr - 1]
    if alt.get("name") and not gleich(alt["name"], name):      # hier steht jetzt eine andere Garage
        alt = {}
    if alt.get("etagen"):
        et = [dict(e, leer=True, autos=[], plaetze=[""] * plaetze(ab, nr, i + 1)) for i, e in enumerate(alt["etagen"])]
        return {"nr": nr, "name": name, "leer": True, "autos": [], "etagen": et}
    return _eintrag(nr, name, [""] * (len(alt.get("plaetze") or []) or ab.get("plaetze", PLAETZE)), verlassen=False)


def _oeffnen_und_warten(g, seit: float, kopf_zurueck: str = "", versuche: int = 2):
    """Enter auf der markierten Garage/Etage -> Autoliste, Etagen-Menü oder None (nichts ging auf).
    Kam nach „Menü“-Zeit nichts, einmal nachdrücken (Enter verschluckt) – außer der Eintrag ist grau (leer)."""
    for versuch in range(versuche):
        _vor_enter(seit)
        if not _folge("autos.waehlen"):
            return None
        a = _warte(g, lambda x: ist_autoliste(x) or (ist_untermenue(x) and x["kopf"] != kopf_zurueck), "autos.sys_menue")
        if a is not None or abbruch:
            return a
        if versuch < versuche - 1:
            protokoll("Autos: Enter nicht angekommen – nochmal")
        seit = 0
    return None


def _garage_lesen(g, nr: int, name: str, seit: float, ab: dict, m: dict):
    """Markierte Garage öffnen und alle Plätze lesen -> Eintrag oder Fehlertext. Danach steht wieder die
    Garagenliste mit Zähler nr da."""
    global fortschritt
    leer = ist_leer(m)                           # grau, aber ohne Hinweis: einmal Enter, dann glauben
    a = None if sicher_leer(m) else _oeffnen_und_warten(g, seit, versuche=1 if leer else 2)
    if a is None:
        if abbruch:
            return ue("Abgebrochen")
        if leer:
            protokoll(f"Autos: Garage {nr} {name}: leer")
            return _leer_eintrag(ab, nr, name)
        return ue("Garage {1} ließ sich nicht öffnen", name or nr)
    zurueck = lambda: _warte(g, lambda x: ist_garagenliste(x) and x["zaehler"][0] == nr, "autos.sys_menue")
    if ist_autoliste(a):
        plaetze = _liste_lesen(g, a)
        if plaetze is None:
            return ue("Autos in {1} nicht lesbar", name)
        if zurueck() is None:
            return ue("Zurück zur Garagenliste hat nicht geklappt")
        e = _eintrag(nr, name, plaetze)
        protokoll(f"Autos: Garage {nr} {name}: {len(e['autos'])} / {len(plaetze)} – " + ", ".join(e["autos"]))
        return e
    # Etagen / Villen
    kopf, etagen, u = a["kopf"], [], _stabil(g, a) or a
    namen = [_sauber(u["zeilen"][k]) for k in sorted(u["zeilen"])]
    protokoll(f"Autos: Garage {nr} {name}: „{kopf}“ – " + ", ".join(namen))
    for i, en in enumerate(namen):
        if i:
            u = _zum_platz(g, u, i)
            if u is None:
                return ue("Weiter runter in den Etagen von {1} hat nicht geklappt", name)
        seit = clock.jetzt()
        fortschritt = ue("Garage {1} · {2}", nr, en)
        um = _stabil(g, u) or u
        leer = ist_leer(um)
        e = None if sicher_leer(um) else _oeffnen_und_warten(g, seit, kopf, versuche=1 if leer else 2)
        if e is None and leer and not abbruch:       # leere Etage: GTA öffnet sie nicht, wir stehen noch darauf
            etagen.append(_eintrag(i + 1, en, [""] * plaetze_zahl(ab, nr, i + 1), verlassen=False))
            protokoll(f"Autos: Garage {nr} {name} · {en}: leer")
            continue
        if e is None or not ist_autoliste(e):
            return ue("Abgebrochen") if abbruch else ue("Etage {1} ließ sich nicht öffnen", en)
        plaetze = _liste_lesen(g, e)
        if plaetze is None:
            return ue("Autos in {1} nicht lesbar", en)
        et = _eintrag(i + 1, en, plaetze)
        etagen.append(et)
        protokoll(f"Autos: Garage {nr} {name} · {en}: {len(et['autos'])} / {len(plaetze)} – " + ", ".join(et["autos"]))
        u = _warte(g, lambda x: x["kopf"] == kopf and x["markiert"] == i, "autos.sys_menue")
        if u is None:
            return ue("Zurück zu den Etagen hat nicht geklappt")
    if not _folge("autos.zurueck") or zurueck() is None:
        return ue("Zurück zur Garagenliste hat nicht geklappt")
    return {"nr": nr, "name": name, "leer": all(x["leer"] for x in etagen), "autos": [], "etagen": etagen}


def scannen() -> None:
    global laeuft, abbruch, fortschritt
    with _lock:
        if laeuft:
            return
        laeuft, abbruch, fortschritt = "scan", False, ""
    threading.Thread(target=_ablauf, args=(_scannen,), daemon=True).start()


def anfordern(garage_nr: int, etage_nr: int, auto_nr: int) -> None:
    """garage_nr, auto_nr ab 1 (Position im Menü); etage_nr ab 1, 0 = Garage ohne Etagen."""
    global laeuft, abbruch, fortschritt
    with _lock:
        if laeuft:
            return
        laeuft, abbruch, fortschritt = "anfordern", False, ""
    threading.Thread(target=_ablauf, args=(lambda g: _anfordern(g, garage_nr, etage_nr, auto_nr),), daemon=True).start()


def _hinten_ablauf(g, arbeit) -> bool:
    """Hintergrundmodus: nichts gesperrt, GTA kommt nicht nach vorne. False = kein Controller -> wie sonst."""
    global _pad
    from Module import cashflow
    if cashflow.modus != "controller" or winapi.ist_aktiv(g) or not cashflow.pad_verbinden():
        return False
    klein = winapi.minimiert(g)
    try:
        steamhold.festhalten("autos")
        if klein:                                # minimiert gibt es kein Bild zum Lesen
            winapi.parken(g)
            clock.schlafen(900)
        cashflow.uebergeben()
        _pad = cashflow.pad
        arbeit(g)
    finally:
        _pad = None
        try:
            cashflow.pad.reset()
        except Exception:
            pass
        steamhold.loslassen("autos")
        if klein and not winapi.ist_aktiv(g):
            winapi.gta_wegpacken()
    return True


def _ablauf(arbeit) -> None:
    """Gemeinsamer Rahmen: GTA vorne, Eingaben gesperrt (Esc 1 s = Abbruch), danach alles frei."""
    global laeuft, fortschritt
    from Lib import hotkeys
    gesperrt = False
    try:
        g = winapi.gta_fenster()
        if not g:
            _setzen(ue("GTA läuft nicht"), "fehler")
            return
        threading.Thread(target=ocr.starten, daemon=True).start()
        b = vision.fenster(g)
        if b is not None and gtascreen.rausgeworfen_bild(b.bgra):
            _setzen(ue("GTA hat dich wegen Untätigkeit rausgeworfen – erst in GTA mit Enter fortfahren"), "warn")
            return
        if _hinten_ablauf(g, arbeit):
            return
        hotkeys.kuerzel.sperren("autos", abbrechen)
        gesperrt = True
        if not _gta_holen(g):
            _setzen(ue("GTA kam nicht nach vorne"), "warn")
            return
        sendkeys.reset_all_keys()
        winapi.eingaben_sperren(True)
        arbeit(g)
    except Exception as e:
        _setzen(ue("Fehler: {1}", repr(e)), "fehler")
    finally:
        winapi.eingaben_sperren(False)
        if gesperrt:
            hotkeys.kuerzel.entsperren("autos")
        laeuft, fortschritt = "", ""
        try:
            from Lib import signals
            signals.aktualisieren()
        except Exception:
            pass


def _abgebrochen(text: str) -> None:
    _setzen(ue("Abgebrochen") if abbruch else text, "warn")


def _merken(ab: dict, eintrag: dict) -> bool:
    """Eine Garage in die vorbereitete Liste eintragen und gleich speichern (Abbruch: der Rest bleibt wie er war).
    False = nicht gespeichert; der Scan läuft weiter, die nächste Garage speichert alles bisherige mit."""
    nr = eintrag["nr"]
    g = ab["garagen"][nr - 1]
    g.update({k: v for k, v in eintrag.items() if k != "etagen"})
    if "etagen" in eintrag:
        g["etagen"] = eintrag["etagen"]
    else:
        g.pop("etagen", None)
    g["gescannt"] = zeit_text()
    ab["zeit"] = zeit_text()
    try:
        speichern(ab)
    except OSError as e:
        protokoll(f"Autos: Garage {nr} noch nicht gespeichert ({e!r}) – kommt mit der nächsten")
        return False
    from Lib import signals
    signals.aktualisieren()
    return True


def _spezial_merken(ab: dict, eintrag: dict) -> None:
    """Garage mit Etagen -> rechts bei den Spezialgaragen, mit den wirklich gezählten Plätzen je Etage."""
    nr = str(eintrag["nr"])
    if eintrag.get("etagen"):
        ab["spezial"][nr] = {"typ": ab["spezial"].get(nr, {}).get("typ") or eintrag["name"],
                             "etagen": [len(e.get("plaetze") or e["autos"]) or PLAETZE for e in eintrag["etagen"]]}
    else:
        ab["spezial"].pop(nr, None)


def _scannen(g) -> None:
    global fortschritt, modus
    modus = "standorte"
    try:
        _scan_ablauf(g)
        if meldung_art != "ok" and not abbruch:
            _folge("autos.anfang")                # bei einem Fehler nicht im Menü stehen bleiben
    finally:
        modus = "mechaniker"


def _scan_ablauf(g) -> None:
    global fortschritt
    _setzen(ue("Öffne Interaktionsmenü → Fahrzeugstandorte …"))
    m = standorte(g)
    if not m:
        return _abgebrochen(ue("Garagenliste nicht gefunden. Sie öffnet sich nur draußen: Verlass erst Garage, Unternehmen oder Villa."))
    n = m["zaehler"][1]                           # „1 / 21“ -> 21 Garagen
    ab = vorbereiten(laden(), n)
    speichern(ab)
    protokoll(f"Autos: {n} Garagen laut „Garage auswählen“")
    seit, fertig = clock.jetzt(), 0
    while True:
        m = _stabil(g, m) or m
        nr = m["zaehler"][0]
        name = _sauber(markiert_text(m))
        fortschritt = ue("Garage {1} / {2}", nr, n)
        eintrag = _garage_lesen(g, nr, name, seit, ab, m)
        if isinstance(eintrag, str):
            return _abgebrochen(eintrag + (" – " + ue("Garage 1–{1} sind gespeichert", fertig) if fertig else ""))
        _spezial_merken(ab, eintrag)
        if _merken(ab, eintrag):
            fertig = nr
        if nr >= n:
            break
        m = _lesen(g) or m
        neu = _runter(g, m)
        if neu is None or not ist_garagenliste(neu) or neu["zaehler"][0] != nr + 1:
            return _abgebrochen(ue("Weiter runter zur Garage {1} hat nicht geklappt", nr + 1) + " – " + ue("Garage 1–{1} sind gespeichert", fertig))
        m, seit = neu, clock.jetzt()
    _folge("autos.schliessen")
    if fertig < n:
        speichern(ab)                             # letzter Versuch; klappt auch der nicht, steht der Fehler da
    voll = [x for x in ab["garagen"] if not x["leer"]]
    _setzen(ue("{1} Garagen eingelesen, {2} mit Autos, {3} Autos", n, len(voll), sum(anzahl_autos(x) for x in voll)), "ok")


def anzahl_autos(gar: dict) -> int:
    return len(gar.get("autos", [])) + sum(len(e["autos"]) for e in gar.get("etagen", []))


def zeit_text() -> str:
    import time
    return time.strftime("%d.%m.%Y %H:%M")


# ------------------------------------------------------------------------------
# Anfordern
# ------------------------------------------------------------------------------
def _suchen(g, m: dict, nr: int, name: str):
    """Mechaniker-Garagenliste: Garage mit diesem Namen markieren. Beim Mechaniker steht zusätzlich der Terrorbyte,
    die Nummer kann sich also um eins verschieben – geprüft wird nr, nr+1, nr-1, nr+2, nr-2."""
    n = m["zaehler"][1]
    for ziel in (nr, nr + 1, nr - 1, nr + 2, nr - 2):
        if not 1 <= ziel <= n:
            continue
        m = _zum_zaehler(g, m, ziel)
        if m is None:
            return None
        if gleich(_sauber(markiert_text(m)), name):
            return m
    return None


def _anfordern(g, garage_nr: int, etage_nr: int, platz_nr: int) -> None:
    """platz_nr = Stellplatz laut Scan (mit leeren Plätzen); beim Mechaniker zählen nur die belegten."""
    global fortschritt
    ab = laden()
    gar = next((x for x in ab.get("garagen", []) if x["nr"] == garage_nr), None)
    et = next((x for x in (gar or {}).get("etagen", []) if x["nr"] == etage_nr), None) if etage_nr else None
    d = et if etage_nr else gar
    plaetze = (d or {}).get("plaetze") or (d or {}).get("autos", [])
    if not d or not (1 <= platz_nr <= len(plaetze)) or not plaetze[platz_nr - 1]:
        return _setzen(ue("Dieses Auto ist nicht im Abbild – bitte neu scannen"), "fehler")
    auto = plaetze[platz_nr - 1]
    belegt = [x for x in plaetze if x]
    auto_nr = sum(1 for x in plaetze[:platz_nr] if x)          # Position in der Mechaniker-Liste
    wo = gar["name"] + (f" · {et['name']}" if et else "")
    _setzen(ue("Fordere {1} aus {2} an …", auto, wo))
    fortschritt = ue("Anruf")
    m = anrufen(g)
    if not m:
        return _abgebrochen(ue("Mechaniker-Menü ist nicht erschienen"))
    fortschritt = ue("Garage {1}", gar["name"])
    m = _suchen(g, m, garage_nr, gar["name"])
    if m is None:
        _folge("autos.schliessen")
        return _abgebrochen(ue("Garage „{1}“ beim Mechaniker nicht gefunden – bitte neu scannen", gar["name"]))
    seit = clock.jetzt()
    _vor_enter(seit)
    if not _folge("autos.waehlen"):
        return _abgebrochen(ue("Abgebrochen"))
    if et:
        u = _warte(g, ist_untermenue, "autos.sys_menue")
        if u is None:
            return _abgebrochen(ue("Garage ließ sich nicht öffnen"))
        u = _stabil(g, u) or u
        fortschritt = ue("Etage {1}", et["name"])
        k = next((k for k in sorted(u["zeilen"]) if gleich(_sauber(u["zeilen"][k]), et["name"])), None)
        if k is None:
            _folge("autos.schliessen")
            return _setzen(ue("Etage „{1}“ beim Mechaniker nicht gefunden – bitte neu scannen", et["name"]), "warn")
        u = _zum_platz(g, u, k)
        if u is None:
            return _abgebrochen(ue("Weiter runter in den Etagen von {1} hat nicht geklappt", gar["name"]))
        seit = clock.jetzt()
        _vor_enter(seit)
        if not _folge("autos.waehlen"):
            return _abgebrochen(ue("Abgebrochen"))
    a = _warte(g, ist_autoliste, "autos.sys_menue")
    if a is None:
        return _abgebrochen(ue("Garage ließ sich nicht öffnen"))
    a = _stabil(g, a) or a
    fortschritt = ue("Auto {1}", auto)
    if a["zaehler"]:
        if a["zaehler"][1] not in (len(belegt), len(belegt) + 1):     # +1: „Verlassen“ zählt im Zähler mit
            _folge("autos.schliessen")
            return _setzen(ue("Dort stehen jetzt {1} statt {2} Autos – bitte neu scannen", a["zaehler"][1], len(belegt)), "warn")
        a = _zum_zaehler(g, a, auto_nr)
    else:
        a = _zum_platz(g, a, auto_nr - 1)
    if a is None:
        return _abgebrochen(ue("Weiter runter in der Autoliste hat nicht geklappt"))
    seit = clock.jetzt()
    a = _stabil(g, a) or a
    dort = platz_text(markiert_text(a))
    if not gleich(dort, auto):
        _folge("autos.schliessen")
        return _setzen(ue("An Platz {1} steht jetzt „{2}“ statt {3} – bitte neu scannen", auto_nr, markiert_text(a), auto), "warn")
    if vehicles.zustand(markiert_text(a)) == "zerstört":        # jetzt gerade gelesen, nicht vom letzten Scan
        _folge("autos.schliessen")
        return _setzen(ue("{1} ist zerstört – erst bei Mors Mutual Insurance zurückholen", dort), "warn")
    _vor_enter(seit)
    if not _folge("autos.waehlen"):
        return _abgebrochen(ue("Abgebrochen"))
    _setzen(ue("{1} angefordert – der Mechaniker bringt es", auto), "ok")
