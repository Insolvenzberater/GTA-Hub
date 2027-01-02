"""GTAs Garagenlisten lesen und darin gehen: Fahrzeugstandorte im Interaktionsmenü und das Menü des Mechanikers.

Eine Seite zeigt zehn Zeilen. Der Hub liest sie auf einmal (rund 25 ms) und so oft, bis jede Zeile zweimal gleich war: Hinter dem
durchscheinenden Menü läuft das Spiel weiter, ein einzelnes Bild liest schon mal „jet“ statt „Scramjet“. Beim Gehen
zählt der Zähler „4 / 21“ oder die markierte Zeile, nicht die Zahl der Tasten. Vor jedem Enter steht fest, wo er ist."""
import difflib
import re
from collections import Counter

import cv2
import numpy as np

from Lib import clock, gtalist, ocr, phonecall, sendkeys, timings
from Lib.language import ue
from Lib.log import protokoll

from . import menuwalk, phonecontacts, vehicles

# Menü-Raster (Anteile der Bildhöhe H; gleich wie die Spielerliste, gemessen 768 … 1440 px)
ZEILE_Y0, ZEILE_ABST = 0.0667, 0.03467
SICHTBAR = 10                    # so viele Einträge zeigt ein GTA-Menü auf einmal
KOPF_BIS = 0.05
TEXT_X = (0.035, 0.30)
GRAU_AB = 110                    # markierte Zeile: graue Schrift ist mindestens ~150 hell, normale fast schwarz

_BESCHREIBUNG = re.compile(r"lieferung\s*anfordern|request\s*delivery|(garage|villa|ebene|etage|immobilie)\s*ist\s*leer|(garage|floor|property|mansion)\s*is\s*empty",
                           re.IGNORECASE)
# Beschreibungsbox unter der Liste, auch halb gelesen („ieferun anfordern?“, 13.12.) – kein Auto hat ein „?“
_BOX = re.compile(r"anford|\?\s*$|request\s*deliv|ist\s*leer|is\s*empty|^\s*w[äa]hle\s|zum\s*umparken|u\s*parken|\baus\.\s*$|^\s*(select|choose)\s",
                  re.IGNORECASE)
_LEER_PLATZ = re.compile(r"(^|\s)(l\s?e\s?e?\s?r|empty)\s*$", re.IGNORECASE)   # freier Platz („- l. Leer“, „Le r“ gelesen)
_ZAEHLER = re.compile(r"(?:^|\s)([0-9Il|]{1,3})\s*/\s*([0-9Il|]{1,3})\s*$")   # „I / 21“ = 1 / 21
_VERLASSEN = re.compile(r"^\s*(verlassen|leave|exit)\s*$", re.IGNORECASE)   # letzter Eintrag mancher Garagen – kein Auto
TAKT = 12                        # ms je Taste runter und hoch (Lib/gta-index.json: ab 9 ms kommt jede an)
SCHRITT = 200                    # ms: schneller geht GTA in diesen Listen nicht weiter
MENUE_MAX = 4000                 # ms: so lange darf ein Menü zum Aufgehen brauchen
ANRUF_MAX = 20000                # ms: bis der Mechaniker abhebt
# Ab welcher Bildhöhe welcher Kontrast (weiße Schrift, blasse Schrift). Im kleinen Fenster sind die Striche so dünn, dass sie nicht mehr ganz
# weiß werden: gemessen an 27 Seiten mit 148 Namen, hart 130 richtig, weich alle.
KONTRAST = ((1300, (125, 230), (105, 155)), (1000, (90, 230), (80, 155)), (0, (30, 240), (40, 165)))
BILDER_MAX = 10                  # so viele Bilder einer Seite höchstens, bis jede Zeile sicher ist


class Fehler(Exception):
    """Es geht nicht weiter; der Text ist für den Nutzer"""


def _zeile_y(H: int, k: int) -> int:
    return int((ZEILE_Y0 + k * ZEILE_ABST) * H)


def markiert(b, H: int):
    """Platz der markierten Zeile (weißer Balken) oder None"""
    y = gtalist.balken(b, H)
    k = None if y is None else round((y / H - ZEILE_Y0) / ZEILE_ABST)
    return k if k is not None and 0 <= k < SICHTBAR else None


def grau(b, H: int, k: int, ist_markiert: bool) -> bool:
    """Grauer Eintrag = leere Garage. Markiert: grau auf weiß (kein dunkler Text); sonst: Text nicht weiß."""
    y, r = _zeile_y(H, k), max(2, int(ZEILE_ABST * H * 0.3))
    feld = b[y - r:y + r, int(TEXT_X[0] * H):int(TEXT_X[1] * H), :3].min(axis=2)
    if ist_markiert:
        return int((feld < GRAU_AB).sum()) == 0
    return int(np.percentile(feld, 99.5)) < 200


def kopfzeile(b, H: int) -> tuple:
    """(Überschrift, (i, n) oder None). Für sich und größer: Auf der ganzen Seite liest Windows „1 / 21“ gern als „I 21“."""
    q = b[int(.018 * H):int(.048 * H), int(gtalist.LINKS * H):int(gtalist.RECHTS * H)].min(axis=2)
    f = 2160 / H
    q = cv2.resize(q, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    t = (ocr.text(cv2.copyMakeBorder(q, 20, 20, 20, 20, cv2.BORDER_REPLICATE)) or "").replace(" | ", " ")
    z = _ZAEHLER.search(t)
    return (t[:z.start()] if z else t).upper().strip(), tuple(int(re.sub(r"[Il|]", "1", v)) for v in z.groups()) if z else None


def menue(b, H: int) -> dict:
    """GTA-Bild -> {"kopf", "zaehler" (i, n) | None, "zeilen" {platz: text}, "unten", "markiert", "grau"}."""
    # Der Kasten ist durchscheinend: Ein Zaun oder der Himmel dahinter verdarb einzelne Zeilen („••••Kautionsbüro“). GTAs Schrift hat
    # aber immer genau zwei Töne, weiß 240 und blass 155, alles andere darunter ist Spielbild. Je Zeile fällt es weg (2.0).
    aus = b[:int(H * 0.5), int(gtalist.LINKS * H):int(gtalist.RECHTS * H)].min(axis=2)
    mk, gr = markiert(b, H), {}
    weiss, blass = next(v for ab_hoehe, *v in KONTRAST if H >= ab_hoehe)
    for k in range(SICHTBAR):
        y, r = _zeile_y(H, k), int(ZEILE_ABST * H * 0.5)
        gr[k] = grau(b, H, k, k == mk)
        ab, bis = ((150, 205) if gr[k] else (0, 255)) if k == mk else blass if gr[k] else weiss
        aus[y - r:y + r] = cv2.convertScaleAbs(cv2.subtract(aus[y - r:y + r], ab), alpha=255 / (bis - ab))
    f = max(1.0, 1400 / H)                       # kleiner liest Windows nicht mehr sicher
    if f > 1.02:
        aus = cv2.resize(aus, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    (kopf, zaehler), stuecke, unten, box_k = kopfzeile(b, H), {}, [], None
    for t, x, y, _br, h in ocr.zeilen(np.ascontiguousarray(aus)) or []:
        ym, xx = (y + h / 2) / f, x / f
        if ym < KOPF_BIS * H:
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
    if ("FAHRZEUG" in kopf or "VEHICLE" in kopf) and zaehler is None and box_k is not None:
        # Graue „Leer“ liest die Texterkennung oft gar nicht (13.12. live) – die Plätze verrät die Box darunter
        for k in range(min(SICHTBAR, int(box_k + 0.05))):
            if k not in zeilen and gr[k]:
                zeilen[k] = "Leer"
    for k, t in zeilen.items():
        t = sauber(t)
        if gr[k]:
            t = re.sub(r"^[Il1]\s+(?=\S)", "", t)      # graue Schrift: Rand wird gern als „I “ gelesen
        zeilen[k] = t.strip()
    return {"kopf": kopf, "zaehler": zaehler, "zeilen": zeilen, "unten": " ".join(unten),
            "markiert": mk, "grau": gr, "box_k": box_k}


def sauber(t: str) -> str:
    """Rand-Striche weg, die die Texterkennung gern dazuliest („— Toreador“, „Cyclone 11 -“, „- l. Leer“)."""
    t = re.sub(r"^[\s\-—–_|¦!.,:;'`~]+", "", t)
    t = re.sub(r"[;•·]+$", "", re.sub(r"\s+$", "", t))      # „Ardent;•“
    t = re.sub(r"\bB[lI|]\b", "B1", t)                     # „Arenawerkstatt Bl“ = B1
    return re.sub(r"[\s\-—–_|¦]+$", "", t).strip()


def garagen_name(t: str) -> str:
    """„Firmengarage I“ -> „Firmengarage 1“, „Eclipse Towers. Penthouse 1“ -> „Eclipse Towers, Penthouse 1“"""
    t = re.sub(r"(?<=\s)[Il|]$", "1", sauber(t))
    return re.sub(r"(?<=\w{2})[.;:](?=\s\d)|(?<=\w{3})[.;](?=\s)", ",", t)        # „3 Alta St. 57“, „Weazel Plaza: 70“


def auto_name(t: str) -> str:
    """Autoname ohne vorangestellte Ziffer („4 Entity MT“ -> „Entity MT“): kein Fahrzeug in GTA fängt mit Ziffer +
    Leerzeichen an (10F, 190z, 300R, 811, 8F, 9F schreiben sie zusammen). Garagen wie „3 Alta St“ schon."""
    return re.sub(r"^\d{1,2}\s+(?=\S{2})", "", sauber(t)).replace("[", "l").replace("]", "l")


def ist_leer_platz(t: str) -> bool:
    """„Leer“, auch verlesen: „Leer&“, „Leers.“, „Leeæ“, „Leerx“ (1.2.10; kein Auto heißt auch nur so ähnlich)."""
    t = t or ""
    if _LEER_PLATZ.search(t) and len(t) <= 14:
        return True
    w = re.sub(r"[^a-z]", "", t.lower().replace("æ", "er").replace("å", "e").replace("rn", "m"))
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
        and not ist_garagenliste(m) and not ist_autoliste(m) and m["markiert"] is not None


def ist_verlassen(t: str) -> bool:
    """Letzter Eintrag mancher Garagen, kein Auto"""
    return bool(_VERLASSEN.match(t))


def ist_box(t: str) -> bool:
    return bool(_BOX.search(t))


def erste(m: dict) -> int:
    """Nummer der obersten sichtbaren Zeile einer Liste mit Zähler"""
    return m["zaehler"][0] - (m["markiert"] or 0)


def zusammen(bilder: list) -> tuple:
    """Mehrere Bilder derselben Seite -> ({Platz: Text}, {Platz: blass}, sicher). Blasse „Leer“ liest die Texterkennung oft gar nicht,
    die Anzahl der Plätze kommt deshalb aus der Lage der Box darunter; Autolisten mit Zähler zeigen immer zehn. Text je Zeile = der
    häufigste. sicher = mindestens drei Bilder und jede Zeile zweimal gleich gelesen."""
    letztes = bilder[-1]
    zaehler, liste = letztes["zaehler"], ist_autoliste(letztes)
    boxen = Counter(min(SICHTBAR, int(x["box_k"] + 0.05)) for x in bilder if x.get("box_k") is not None)
    if zaehler is not None:
        plaetze = range(min(SICHTBAR, zaehler[1]))
    elif boxen:
        plaetze = range(boxen.most_common(1)[0][0])
    else:
        alle = Counter(k for x in bilder for k in x["zeilen"])
        plaetze = sorted(k for k, n in alle.items() if n >= max(2, len(bilder) / 3))
    zeilen, blass, sicher = {}, {}, len(bilder) >= 3
    for k in plaetze:
        texte = Counter(x["zeilen"][k] for x in bilder if k in x["zeilen"])
        blass[k] = sum(x["grau"].get(k, False) for x in bilder) * 2 > sum(k in x["grau"] for x in bilder)
        if not texte:                                    # nicht lesbar: leer ist der Platz nur, wenn er auch blass ist
            zeilen[k] = "Leer" if liste and blass[k] else ""
            sicher &= bool(zeilen[k])
            continue
        text, n = max(texte.items(), key=lambda x: (x[1], len(x[0])))
        zeilen[k] = text
        sicher &= n >= 2
    return zeilen, blass, sicher


class Liste(menuwalk.Gang):
    """Ein offenes Listenmenü; m ist immer das, was zuletzt sicher zu sehen war"""

    def __init__(self, g, weiter):
        super().__init__(g, weiter)
        self.sieht = True                                # ohne Texterkennung geht hier gar nichts
        if not ocr.starten():
            raise Fehler(ue("Die Texterkennung geht gerade nicht"))

    def lesen(self) -> dict:
        x = gtalist.bild(self.g)
        if x is None:
            raise menuwalk.Halt
        return menue(*x)

    def warten(self, pruefung, ms: float = MENUE_MAX, ruhig: bool = True) -> dict:
        """Bis pruefung(Menü) stimmt -> Menü, None = Zeit um. ruhig: danach in Ruhe lesen, bis jede Zeile sicher ist"""
        ende = clock.jetzt() + ms
        while True:
            self.pruefen()
            m = self.blick()
            if pruefung(m):
                return self.ruhig(pruefung) if ruhig else m
            if clock.jetzt() >= ende:
                return None
            clock.schlafen(4)

    def ruhig(self, pruefung) -> dict:
        m = self.lesen()
        self._nachlesen(m)
        bilder = [m]
        for _ in range(BILDER_MAX):
            self.pruefen()
            n = self.lesen()
            if not pruefung(n) or n["zaehler"] != m["zaehler"] or n["kopf"] != m["kopf"]:
                if pruefung(n):
                    bilder, m = [n], n                   # war noch in Bewegung: von vorn
                continue
            self._nachlesen(n)
            bilder.append(n)
            zeilen, blass, sicher = zusammen(bilder)
            if sicher:
                break
        else:
            zeilen, blass, _ = zusammen(bilder)
            protokoll("Autos: Seite nicht ganz ruhig gelesen, je Zeile der häufigste Text")
        return dict(bilder[-1], zeilen=zeilen, grau=blass)

    def _nachlesen(self, n: dict) -> None:
        """Kurze Namen („Reever“, „Hermes“) übergeht die Texterkennung auf der ganzen Seite manchmal. Fehlt eine Zeile, die nicht blass
        ist, liest er sie einzeln und größer."""
        x = gtalist.bild(self.g)
        for k in range(max((*n["zeilen"], -1)) + 1):
            if k not in n["zeilen"] and x is not None and not grau(*x, k, k == n["markiert"]):
                t = gtalist.zeile(*x, _zeile_y(x[1], k)).replace(" | ", " ")
                if t:
                    n["zeilen"][k], n["grau"][k] = sauber(t), False

    # --- Gehen --------------------------------------------------------------------------------------------------------
    def blick(self) -> dict:
        """Nur Überschrift, Zähler und markierte Zeile, ohne Namen: 10 ms statt 40, schnell genug fürs Zusehen und Warten"""
        x = gtalist.bild(self.g)
        if x is None:
            raise menuwalk.Halt
        kopf, zaehler = kopfzeile(*x)
        return {"kopf": kopf, "zaehler": zaehler, "zeilen": {}, "grau": {}, "unten": "", "markiert": markiert(*x), "box_k": None}

    def gehe(self, m: dict, ziel: int, ruhig: bool = False) -> dict:
        """Markierung auf Nummer ziel (Liste mit Zähler, ab 1) oder Zeile ziel (ohne Zähler, ab 0), immer den kürzeren Weg.
        GTA macht hier höchstens alle 200 ms einen Schritt, egal wie schnell man tippt. Gehalten kommt jeder Schritt: Der Hub hält die
        Pfeiltaste und lässt los, sobald er die Zeile sieht. Bis zum nächsten Schritt ist dafür reichlich Zeit."""
        mit_zaehler, kopf_ = m["zaehler"] is not None, m["kopf"]
        n = m["zaehler"][1] if mit_zaehler else max(len(m["zeilen"]), 1)

        def da(x):
            return x["kopf"] == kopf_ and (x["zaehler"] == (ziel, n) if mit_zaehler else x["markiert"] == ziel)
        def stelle():
            x = self.blick()
            return (x["zaehler"] or (None,))[0] if mit_zaehler else x["markiert"]
        ist = m["zaehler"][0] if mit_zaehler else m["markiert"]
        for _ in range(5):
            if ist is not None and ist != ziel:
                runter = (ziel - ist) % n
                self._halten("Down" if runter <= n - runter else "Up", min(runter, n - runter), lambda: stelle() == ziel)
            neu = self.warten(da, 500, ruhig)
            if neu:
                return neu
            ist = stelle()
        raise Fehler(ue("GTA reagiert im Menü nicht"))

    def _halten(self, name: str, schritte: int, angekommen) -> None:
        if schritte == 1:
            self.taste(name, 20, 0)
            return
        t = timings.TASTEN[name]
        ende = clock.jetzt() + schritte * SCHRITT + 400
        self.pruefen()
        sendkeys.send(t, False)
        try:
            while not angekommen() and clock.jetzt() < ende:
                self.pruefen()
                clock.schlafen(4)
        finally:
            sendkeys.send(t, True)

    def oeffnen(self, name: str) -> dict:
        """Enter auf der markierten Zeile -> Autoliste oder Etagen"""
        alt = self.blick()["kopf"]
        for _ in range(3):
            self.taste("Enter", TAKT, 0)
            m = self.warten(lambda x: (ist_autoliste(x) or ist_untermenue(x)) and x["kopf"] != alt, 1200)
            if m:
                return m
        raise Fehler(ue("Garage {1} ließ sich nicht öffnen", name))

    def zurueck(self, pruefung) -> dict:
        for _ in range(3):
            self.taste("BackSpace", TAKT, 0)
            m = self.warten(pruefung, 1200, ruhig=False)
            if m:
                return m
        raise Fehler(ue("Zurück zur Garagenliste hat nicht geklappt"))

    # --- Seiten -------------------------------------------------------------------------------------------------------
    def seite(self, m: dict) -> list:
        """[(Nummer, Name, blass)] der sichtbaren Zeilen einer Liste mit Zähler"""
        ab = erste(m)
        return [(ab + k, garagen_name(t) if ist_garagenliste(m) or ist_mechaniker(m) else sauber(t), m["grau"].get(k, False)) for k, t in sorted(m["zeilen"].items())]

    def namen(self, m: dict) -> list:
        return [(sauber if ist_autoliste(m) else garagen_name)(m["zeilen"][k]) for k in sorted(m["zeilen"])]

    def ganze_liste(self, m: dict) -> list:
        """Alle Einträge einer Autoliste. Einmal hoch springt ans Ende und zeigt die letzten zehn; was dazwischen fehlt (über 20), holt
        der Hub einzeln. Zugeordnet wird über die Nummer, nicht über den Namen: Drei gleiche Autos bleiben drei."""
        if m["zaehler"] is None:
            return self.namen(m)
        n = m["zaehler"][1]
        da = {nr: name for nr, name, _b in self.seite(m)}
        for nr in (n, *range(1, n + 1)):
            if nr not in da:
                m = self.gehe(m, nr, ruhig=True)
                da.update({i: name for i, name, _b in self.seite(m)})
        return [da[i] for i in range(1, n + 1)]

    # --- Wege ---------------------------------------------------------------------------------------------------------
    def frei(self) -> None:
        """Anruf wegdrücken, Menüs und Handy zu"""
        phonecall.wegdruecken(self.g, lambda: self.taste("BackSpace", 30, 0), self._weiter)
        self.zu()

    def standorte(self) -> dict:
        """Interaktionsmenü -> Fahrzeuge verwalten -> Fahrzeugstandorte -> „GARAGE AUSWÄHLEN“"""
        self.frei()
        try:
            self.spielen([["M", 1, TAKT, TAKT], ["Up", 9, TAKT, TAKT], ["Enter", 1, TAKT, TAKT], ["Up", 2, TAKT, TAKT], ["Enter", 1, TAKT, TAKT]],
                         ("vehicles", "locations"))
        except (menuwalk.NichtDa, menuwalk.Gesperrt) as e:
            protokoll(f"Autos: Fahrzeugstandorte gehen nicht auf ({e})")
            m = None
        else:
            m = self.warten(ist_garagenliste)
        if not m:
            raise Fehler(ue("Garagenliste nicht gefunden. Sie öffnet sich nur draußen: Verlass erst Garage, Unternehmen oder Villa."))
        return m

    def anrufen(self) -> dict:
        """Handy, Kontakte, Mechaniker -> sein Menü"""
        self.frei()
        if not phonecontacts.anrufen(self):
            raise Fehler(ue("Der Mechaniker steht nicht in deinen Kontakten"))
        m = self.warten(ist_mechaniker, ANRUF_MAX)
        if not m:
            raise Fehler(ue("Mechaniker-Menü ist nicht erschienen"))
        return m
