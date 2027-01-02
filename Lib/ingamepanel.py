"""Das Fenster links in GTA (Taste „Overlay öffnen“): Fahrzeuge bestellen, Garagen, Outfits und Teleport, jedes in seinem Reiter.
Klick = los, Mausrad blättert, am Kopf lässt es sich verschieben. Es nimmt nie den Fokus, geschrieben wird weiter im Chat.

Schwarzes Glas, und jede Art hat ihre eigene leise Farbe im Zeichen. Die Maus fragt das Fenster selbst ab, statt auf Windows-Meldungen zu
warten (die über GTA ausbleiben), und gezeichnet wird aus drei fertigen Bildern: Grund, Kacheln, leuchtende Kacheln."""
from dataclasses import dataclass, field

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QCursor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QWidget

from Lib import clock, ini, language, teleporticons, unlock
from Lib.chatoverlay import _T, _Zeiger, farbe_a, gta_schrift, text_malen
from Lib.language import ue
from Module import cars, macros, menulists, teleport, vehicles

LAGE = (.014, .1)                                        # links oben, Anteil des GTA-Bilds; die Minimap unten bleibt frei
BREIT, HOCH = 372, .66                                   # Breite bei 1080 Zeilen, größte Höhe als Anteil
KOPF, KATEGORIE, LUECKE, LUFT, RAND = 54, 30, 6, 11, 12  # Höhen bei 1080 Zeilen; LUFT = Abstand vor der nächsten Kategorie
GROSS, ZEILE, ZWEI = 88, 46, 60                          # Kachelhöhen: großes Zeichen, eine Zeile, zwei Zeilen Name
WEISS, GRAU = "FFFFFF", "A9AFB8"
GOLD, BLAU, MINT, ROSE, FLIEDER, EIS, ROT = "E6C88E", "9CC6EE", "98DEC4", "EBA3B8", "C4B2F2", "93D6E0", "F08A8A"
AN, AUS, GLEITEN = 70, 160, 90                           # ms: Kachel leuchtet auf, klingt ab; das Blättern gleitet
SONDER = {"mk2": ("#MOTORRAD", ROSE), "terrorbyte": ("#LKW", MINT), "moc": ("#LKW", GOLD), "avenger": ("#FLUGZEUG", BLAU), "kosatka": ("#UBOOT", EIS),
          "labor": ("#LABOR", FLIEDER)}
PAAR = ("mk2", "terrorbyte")                             # gehören zusammen: der Oppressor steht im Terrorbyte
REITER = {"autos": ("#AUTO", BLAU), "garagen": ("#GARAGE", GOLD), "outfit": ("#KLEID", FLIEDER), "teleport": ("#MARKE", MINT)}
LISTEN = {"aircraft": ("#HELI", BLAU), "service": ("#LKW", GOLD)}
ORTE = (MINT, GOLD, BLAU, ROSE, FLIEDER, EIS)            # Teleport: jede Kategorie die nächste Farbe


@dataclass
class Kachel:
    name: str
    ziel: tuple                                          # (was, womit)
    art: str = "text"                                    # "gross" | "garage" | "auto" | "text" | "knopf"
    zeichen: str = ""
    farbe: str = WEISS
    sitze: int = 0
    kaputt: bool = False
    etagen: tuple = ()                                   # Garage: je Etage eine Reihe aus True (belegt) und False
    breit: int = 2                                       # so viele davon passen nebeneinander


@dataclass
class Abschnitt:
    titel: str                                           # "" = ohne Überschrift
    kacheln: list
    zeichen: str = ""
    farbe: str = WEISS
    knopf: tuple = ()                                    # (Text, ziel) rechts in der Überschrift
    leer: str = ""                                       # steht da, solange es nichts gibt
    felder: list = field(default_factory=list)


# --- Was in den Reitern steht -------------------------------------------------------------------------------------------
def reiter_da() -> list:
    """[(Kennung, Text)], Teleport nur mit aktivierten Skripten"""
    return [("autos", ue("FAHRZEUGE")), ("garagen", ue("GARAGEN")), ("outfit", ue("OUTFITS"))] + ([("teleport", ue("TELEPORT"))] if unlock.an() else [])


def _fahrzeuge() -> list:
    aus = [Abschnitt(ue("SONDERFAHRZEUGE"), [Kachel(ue(name), ("sonder", k), "gross", *SONDER[k], breit=3) for k, name in macros.SONDERFAHRZEUGE.items()],
                     "#LKW", GOLD)]
    for art, titel in (("aircraft", ue("LUFTFAHRZEUGE")), ("service", ue("SPEZIALFAHRZEUGE"))):
        da, (zeichen, farbe) = menulists.liste(art), LISTEN[art]
        aus.append(Abschnitt(titel, [Kachel(n, ("liste", (art, n)), "text") for n in da] or [Kachel(ue("Einlesen"), ("liste", (art, None)), "knopf", "#NEU", farbe, breit=1)],
                             zeichen, farbe, (ue("Neu einlesen"), ("liste", (art, None))) if da else ()))
    return aus


def _outfits() -> list:
    da, (zeichen, farbe) = menulists.liste("outfit"), REITER["outfit"]
    return [Abschnitt(ue("DEINE OUTFITS"), [Kachel(n, ("liste", ("outfit", n)), "text") for n in da] or [Kachel(ue("Einlesen"), ("liste", ("outfit", None)), "knopf", "#NEU", farbe, breit=1)],
                      zeichen, farbe, (ue("Neu einlesen"), ("liste", ("outfit", None))) if da else ())]


def _plaetze(g: dict) -> tuple:
    """Je Etage eine Reihe: welche Plätze belegt sind"""
    return tuple(tuple(bool(a) for a in e.get("plaetze") or e.get("autos", [])) for e in g.get("etagen") or [g])


def _garagen(leere: bool) -> list:
    alle = cars.laden().get("garagen", [])
    _z, farbe = REITER["garagen"]
    scan = ("scan", None)
    if not alle:
        return [Abschnitt("", [Kachel(ue("Garagen scannen"), scan, "knopf", "#NEU", farbe, breit=1)], leer=ue("Stell dich in GTA vorher nach draußen."))]
    voll = [g for g in alle if cars.anzahl_autos(g)]
    leer = [g for g in alle if not cars.anzahl_autos(g) and g.get("name")]
    name = lambda g: g.get("name") or ue("Garage {1}", g["nr"])
    k = lambda g: Kachel(name(g), ("garage", g["nr"]), "garage", farbe=farbe if cars.anzahl_autos(g) else GRAU, etagen=_plaetze(g), breit=1)
    aus = [Abschnitt(ue("DEINE GARAGEN"), [k(g) for g in voll], "#GARAGE", farbe, (ue("Garagen scannen"), scan))]
    if leer:
        aus.append(Abschnitt(ue("LEER") if leere else "", [k(g) for g in leer] if leere else [Kachel(ue("{1} leere zeigen", len(leer)), ("leere", 1), "text", breit=1)], "#GARAGE", GRAU,
                             (ue("Ausblenden"), ("leere", 0)) if leere else ()))
    return aus


def auto_art(name: str) -> tuple:
    """(Zeichen, Farbe, Sitze) eines Autos"""
    e = vehicles.finde(name)
    if not e:
        return "#AUTO", GRAU, 0
    z, farbe = {"Motorcycles": ("#MOTORRAD", ROSE), "Cycles": ("#FAHRRAD", MINT), "Super": ("#AUTO", GOLD), "Sports": ("#AUTO", BLAU),
                "Sports Classics": ("#AUTO", FLIEDER)}.get(e["k"], ("#AUTO", EIS))
    return z, farbe, e.get("s", 0)


def _autos(nr: int) -> list:
    """Eine Garage von innen, Etage für Etage"""
    g = next((x for x in cars.laden().get("garagen", []) if x["nr"] == nr), None)
    if not g:
        return []
    name, mehr = (g.get("name") or ue("Garage {1}", nr)), bool(g.get("etagen"))
    aus = [Abschnitt(name, [], "#GARAGE", GOLD)] if mehr else []
    for e in g.get("etagen") or [dict(g, nr=0)]:
        l = []
        for i, a in enumerate(e.get("plaetze") or e.get("autos", [])):
            if a:
                z, farbe, sitze = auto_art(vehicles.ohne_zustand(a))
                weg = vehicles.zustand(a) == "zerstört"
                l.append(Kachel(vehicles.ohne_zustand(a), ("auto", (nr, e["nr"], i + 1)), "auto", z, ROT if weg else farbe, 0 if weg else sitze, weg))
        if l:
            aus.append(Abschnitt((e.get("name") or ue("Etage {1}", e["nr"])).upper(), l, "#ETAGE", EIS) if mehr else Abschnitt(name, l, "#GARAGE", GOLD))
    return aus


def _gruppiert(ziele: list) -> list:
    """Gleiche Art beieinander („MC - …“, „CEO - …“), sonst in der Reihenfolge aus GTA. Was keine Art hat, kommt zuletzt."""
    arten = list(dict.fromkeys(teleport.gruppe(z) for z in ziele))
    return sorted(ziele, key=lambda z: (not teleport.gruppe(z), arten.index(teleport.gruppe(z))))


def _ziele() -> list:
    aus, lesen = [], ("teleport", None)
    for z in _gruppiert(teleport.ziele()):
        g = teleport.gruppe(z)
        if not aus or aus[-1].titel != (g or ue("ANDERE")):
            aus.append(Abschnitt(g or ue("ANDERE"), [], g or "#MARKE", ORTE[len(aus) % len(ORTE)]))
        aus[-1].kacheln.append(Kachel(teleport.name(z), ("teleport", z), "text"))
    if not aus:
        return [Abschnitt("", [Kachel(ue("Ziele einlesen"), lesen, "knopf", "#NEU", MINT, breit=1)], leer=ue("Der Hub liest deine eigenen und gespeicherten Captures aus GTA."))]
    aus[0].knopf = (ue("Neu einlesen"), lesen)
    return aus


# --- Hilfen zum Zeichnen ------------------------------------------------------------------------------------------------
def _form(r: QRectF, rund: float, seite: int) -> QPainterPath:
    """Kachel; seite -1 / 1 = linke / rechte Hälfte eines Paars, innen gerade"""
    p = QPainterPath()
    p.addRoundedRect(r, rund, rund)
    if seite:
        innen = QPainterPath()
        innen.addRect(r.adjusted(rund if seite < 0 else 0, 0, -rund if seite > 0 else 0, 0))
        p = p.united(innen)
    return p


def _verlauf(x0: float, x1: float, farbe: str, a: int = 255, b: int = 255) -> QBrush:
    g = QLinearGradient(x0, 0, x1, 0)
    g.setColorAt(0, farbe_a(WEISS, a))
    g.setColorAt(1, farbe_a(farbe, b))
    return QBrush(g)


def _schreiben(p: QPainter, x: float, y: float, text: str, schrift, farbe: str, s: float, verlauf=None, kontur: float = .75) -> None:
    text_malen(p, _T(x, y, text, schrift, farbe, verlauf=verlauf), s, kontur)


def passend(text: str, breite: float, gr: float, art: str = "fett", kleinst: float = .8) -> tuple:
    """(Schrift, [Zeilen]): eine Zeile, wenn es mit etwas kleinerer Schrift passt, sonst zwei. Abgeschnitten wird nie."""
    for k in (1.0, .94, .88):
        f = gta_schrift(gr * k, art)
        if QFontMetricsF(f).horizontalAdvance(text) <= breite:
            return f, [text]
    k = .94
    while True:
        f = gta_schrift(gr * k, art)
        fm, worte = QFontMetricsF(f), text.split(" ")
        teilungen = [(" ".join(worte[:i]), " ".join(worte[i:])) for i in range(1, len(worte))] or [(text[:len(text) // 2] + "-", text[len(text) // 2:])]
        a, b = min(teilungen, key=lambda z: max(fm.horizontalAdvance(z[0]), fm.horizontalAdvance(z[1])))
        if max(fm.horizontalAdvance(a), fm.horizontalAdvance(b)) <= breite or k <= .5:
            return f, [a, b]
        k -= .05


class OrtTafel(_Zeiger, QWidget):
    def __init__(self, los):
        """los(was, womit): ("sonder", "mk2"), ("auto", (Garage, Etage, Platz)), ("scan", None), ("teleport", Ziel oder None = einlesen),
        ("liste", (Art, Name oder None = einlesen))"""
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("GTA Hub Overlay")
        self.setMouseTracking(True)
        self._los, self._teile, self._s, self._ab, self._drauf = los, [], 1.0, 0.0, None
        self._reiter, self._wo, self._garage, self._leere = [], "", 0, False
        self._gta, self._zug = (0, 0, 1920, 1080), None
        self._kacheln, self._lagen, self._knoepfe, self._inhalt = [], [], [], 0.0      # Kacheln und ihre Felder, der Reihe nach
        self._licht, self._zuletzt, self._ziel_ab = {}, 0.0, 0.0   # Kachel -> 0…1, wie hell sie gerade leuchtet
        self._bilder = None                              # (Grund, Kacheln, leuchtende Kacheln)
        self._uhr = QTimer(self)
        self._uhr.setTimerType(Qt.TimerType.PreciseTimer)
        self._uhr.timeout.connect(self._tick)
        self._blende = QPropertyAnimation(self, b"windowOpacity", self)
        self._blende.setDuration(120)
        self._blende.setEasingCurve(QEasingCurve.Type.OutCubic)

    def auf(self, r, s: float) -> None:
        """r = GTA-Bild (x, y, b, h)"""
        self._s, self._gta, self._garage = s, r, 0
        self._reiter = reiter_da()
        zuletzt = ini.lesen(language.INI, "Teleporter", "Reiter", "")
        self._wo = zuletzt if zuletzt in dict(self._reiter) else self._reiter[0][0]
        self._fuellen()
        ax, ay = self._lage()
        self._hin(r[0] + ax * r[2], r[1] + ay * r[3])
        self._blende.stop()
        self.setWindowOpacity(0.0)
        self.show()
        self.raise_()
        self._blende.setStartValue(0.0)
        self._blende.setEndValue(1.0)
        self._blende.start()
        self._zuletzt = clock.jetzt()
        self._uhr.start(max(4, round(1000 / max(60.0, self.screen().refreshRate()))))

    def _fuellen(self) -> None:
        """Inhalt des Reiters (bei Garagen: Übersicht oder eine davon), wieder von oben"""
        self._teile = (_fahrzeuge() if self._wo == "autos" else _outfits() if self._wo == "outfit" else _ziele() if self._wo == "teleport"
                       else _autos(self._garage) if self._garage else _garagen(self._leere))
        self._ab = self._ziel_ab = 0.0
        self._drauf, self._bilder = None, None
        self._licht.clear()
        self._legen()
        self.resize(round(BREIT * self._s), round(min(self._kopf() + self._inhalt + RAND * self._s, self._gta[3] * HOCH)))
        self.update()

    def _wechseln(self, k: str) -> None:
        self._garage = 0
        if k != self._wo:
            self._wo = k
            ini.schreiben(language.INI, "Teleporter", "Reiter", k)
        self._fuellen()
        self._hin(self.x(), self.y())                    # wird es höher, bleibt es trotzdem ganz im Bild

    def _klick(self, d) -> None:
        was, womit = self._kacheln[d].ziel if isinstance(d, int) else d
        if was == "reiter":
            return self._wechseln(womit)
        if was not in ("garage", "leere"):
            return self._los(was, womit)
        if was == "leere":
            self._leere = bool(womit)
        else:
            self._garage = womit
        self._fuellen()
        self._hin(self.x(), self.y())

    @staticmethod
    def _lage() -> tuple:
        try:
            x, y = (float(v) for v in ini.lesen(language.INI, "Teleporter", "Lage", "").split(","))
            return x, y
        except ValueError:
            return LAGE

    def _hin(self, x: float, y: float) -> None:
        """Immer ganz im GTA-Bild"""
        gx, gy, gb, gh = self._gta
        self.move(round(max(gx, min(gx + gb - self.width(), x))), round(max(gy, min(gy + gh - self.height(), y))))

    def zu(self) -> None:
        self._blende.stop()
        self._uhr.stop()
        self.hide()

    def rad(self, delta: int) -> bool:
        """Mausrad aus dem Maus-Hook: True, wenn die Maus über dem Fenster steht"""
        if not self.isVisible() or not self.geometry().contains(QCursor.pos()):
            return False
        self.rollen(-delta / 120 * (ZEILE + LUECKE) * 1.3 * self._s)
        return True

    def rollen(self, px: float) -> None:
        self._ziel_ab = max(0.0, min(self._inhalt - self._sicht().height(), self._ziel_ab + px))

    # --- Lage
    def _kopf(self) -> float:
        return KOPF * self._s

    def _sicht(self) -> QRectF:
        s = self._s
        return QRectF(RAND * s, self._kopf(), self.width() - 2 * RAND * s, self.height() - self._kopf() - RAND * s)

    def _hoehe(self, k: Kachel, b: float) -> float:
        """So hoch wird eine Kachel: lange Namen bekommen zwei Zeilen, Garagen mit vielen Etagen mehr Platz"""
        if k.art == "gross":
            return GROSS
        if k.art == "garage":
            return max(ZEILE + 4, 18 + 9 * len(k.etagen))
        if k.art == "knopf":
            return 44
        return ZWEI if len(passend(k.name, self._textbreite(k, b), 16 * self._s)[1]) > 1 else ZEILE if k.art == "auto" else ZEILE - 6

    def _textbreite(self, k: Kachel, b: float) -> float:
        return b - (20 + (34 if k.art == "auto" else 0) + (26 if k.sitze else 46 if k.kaputt else 0)) * self._s

    def _legen(self) -> None:
        """Abschnitte und Kacheln anordnen; was in einer Reihe steht, ist gleich hoch"""
        s, b, y = self._s, (BREIT - 2 * RAND) * self._s, 0.0
        self._kacheln, self._lagen, self._knoepfe = [], [], []
        for a in self._teile:
            y += LUFT * s if y else 0
            a.felder = [y]
            if a.titel:
                if a.knopf:
                    kb = QFontMetricsF(gta_schrift(13 * s)).horizontalAdvance(a.knopf[0]) + 20 * s
                    self._knoepfe.append((a.knopf, QRectF(b - kb, y + 1 * s, kb, 23 * s)))
                y += KATEGORIE * s
            i = 0
            while i < len(a.kacheln):
                n = a.kacheln[i].breit
                reihe = a.kacheln[i:i + n]
                if len(reihe) < n and n == 2:            # eine übrige nimmt die ganze Breite
                    n = 1
                kb = (b - (n - 1) * LUECKE * s) / n
                h = max(self._hoehe(k, kb) for k in reihe) * s
                for j, k in enumerate(reihe):
                    self._kacheln.append(k)
                    self._lagen.append(QRectF(j * (kb + LUECKE * s), y, kb, h))
                y += h + LUECKE * s
                i += len(reihe)
            if a.leer:
                f = gta_schrift(14 * s)
                h = QFontMetricsF(f).boundingRect(QRectF(0, 0, b, 400), int(Qt.TextFlag.TextWordWrap), a.leer).height()
                a.felder.append(QRectF(2 * s, y, b - 4 * s, h + 4 * s))
                y += h + 8 * s
            y -= LUECKE * s
        self._inhalt = y
        for i in range(len(self._kacheln) - 1):          # Paar: ohne Lücke, beide Hälften treffen sich in der Mitte
            if self._seite(i) < 0:
                a, c = self._lagen[i], self._lagen[i + 1]
                a.setRight((a.right() + c.left()) / 2)
                c.setLeft(a.right())

    def _seite(self, i: int) -> int:
        """-1 / 1 = linke / rechte Hälfte der gemeinsamen Kachel, 0 = eigene Kachel"""
        return {("sonder", PAAR[0]): -1, ("sonder", PAAR[1]): 1}.get(self._kacheln[i].ziel, 0) if self._kacheln[i].art == "gross" else 0

    def _hier(self, r: QRectF) -> QRectF:
        sicht = self._sicht()
        return r.translated(sicht.x(), sicht.y() - self._ab)

    def feld(self, i: int) -> QRectF:
        return self._hier(self._lagen[i])

    def _akzent(self) -> str:
        return REITER[self._wo][1]

    def _kopf_schrift(self):
        return gta_schrift(23 * self._s, "kopf")

    def reiter_felder(self) -> list:
        """[(Kennung, Text, Feld)]: der offene Reiter zeigt Zeichen und Namen, die anderen nur ihr Zeichen"""
        s, x, aus = self._s, RAND * self._s, []
        fm = QFontMetricsF(self._kopf_schrift())
        for k, text in self._reiter:
            b = (52 * s + fm.horizontalAdvance(text)) if k == self._wo else 42 * s
            aus.append((k, text, QRectF(x, 9 * s, b, 36 * s)))
            x += b + 5 * s
        return aus

    def zurueck_feld(self) -> QRectF:
        """In einer Garage: rechts oben zurück zur Übersicht"""
        s = self._s
        return QRectF(self.width() - RAND * s - 36 * s, 9 * s, 36 * s, 36 * s)

    def _bei(self, pos):
        """Was liegt hier? Die Lücken zwischen den Kacheln gehören je zur Hälfte dazu, sonst flackert es beim Hinüberfahren."""
        if self._garage and self.zurueck_feld().contains(pos):
            return "garage", 0
        for k, _t, r in self.reiter_felder():
            if r.contains(pos):
                return None if k == self._wo and not self._garage else ("reiter", k)
        if not self._sicht().contains(pos):
            return None
        for (_text, ziel), r in self._knoepfe:
            if self._hier(r).adjusted(-3, -3, 3, 3).contains(pos):
                return ziel
        k = (LUECKE / 2 + .5) * self._s
        return next((i for i in range(len(self._kacheln)) if self.feld(i).adjusted(-k, -k, k, k).contains(pos)), None)

    # --- Maus
    def _tick(self) -> None:
        """Läuft, solange das Fenster offen ist. Gezeichnet wird nur, wenn sich etwas ändert."""
        jetzt = clock.jetzt()
        ms, self._zuletzt = min(50.0, jetzt - self._zuletzt), jetzt
        if self._zug is None:
            self._maus(QPointF(self.mapFromGlobal(QCursor.pos())))
        if self._ab != self._ziel_ab:
            rest = self._ziel_ab - self._ab
            self._ab = self._ziel_ab if abs(rest) < .5 else self._ab + rest * min(1.0, ms / GLEITEN * 2.2)
            self.update()
        for i in {*self._licht, *([self._drauf] if isinstance(self._drauf, int) else [])}:
            alt = self._licht.get(i, 0.0)
            neu = min(1.0, max(.45, alt) + ms / AN) if i == self._drauf else alt - ms / AUS
            if neu != alt:
                self._licht[i] = neu
                self.update(self.feld(i).adjusted(-3, -3, 3, 3).toAlignedRect())
            if neu <= 0:
                del self._licht[i]

    def _maus(self, pos: QPointF) -> None:
        d = self._bei(pos)
        if d != self._drauf:
            if not all(isinstance(x, int) or x is None for x in (d, self._drauf)):
                self.update()
            self._drauf = d
            self.setCursor(Qt.CursorShape.ArrowCursor if d is None else Qt.CursorShape.PointingHandCursor)

    def mouseMoveEvent(self, e) -> None:
        if self._zug is not None:
            p = e.globalPosition() - self._zug
            self._hin(p.x(), p.y())

    def mousePressEvent(self, e) -> None:
        d = self._bei(e.position())
        if e.button() != Qt.MouseButton.LeftButton:
            return
        if d is not None:
            self._klick(d)
        elif e.position().y() < self._kopf():            # am Kopf ziehen
            self._zug = e.globalPosition() - QPointF(self.pos())

    def mouseReleaseEvent(self, e) -> None:
        if self._zug is not None:
            self._zug = None
            gx, gy, gb, gh = self._gta
            ini.schreiben(language.INI, "Teleporter", "Lage", f"{(self.x() - gx) / gb:.4f},{(self.y() - gy) / gh:.4f}")

    # --- Bild
    def paintEvent(self, e) -> None:
        if self._bilder is None:
            self._bilder = self._malen()
        grund, kacheln, hell = self._bilder
        p = QPainter(self)
        p.drawPixmap(0, 0, grund)
        self._kopf_malen(p)
        sicht, dpr = self._sicht(), self.devicePixelRatioF()
        oben = QPointF(0, sicht.y() - self._ab)
        p.setClipRect(QRectF(0, sicht.y(), self.width(), sicht.height()), Qt.ClipOperation.IntersectClip)
        p.drawPixmap(oben, kacheln)
        for (text, ziel), r in self._knoepfe:
            self._knopf(p, self._hier(r), text, self._drauf == ziel)
        for i, v in self._licht.items():
            r = self._lagen[i].translated(sicht.x(), 0).adjusted(-2, -2, 2, 2)
            p.setOpacity(v)
            p.drawPixmap(r.translated(oben), hell, QRectF(r.topLeft() * dpr, r.size() * dpr))
        p.setOpacity(1.0)
        p.setClipping(False)
        self._rollbalken(p, sicht)

    def _leer(self, hoch: float) -> tuple:
        """-> (Bild, Maler darauf)"""
        dpr = self.devicePixelRatioF()
        bild = QPixmap(round(self.width() * dpr), max(1, round(hoch * dpr)))
        bild.setDevicePixelRatio(dpr)
        bild.fill(Qt.GlobalColor.transparent)
        p = QPainter(bild)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        return bild, p

    def _malen(self) -> tuple:
        grund, p = self._leer(self.height())
        self._glas(p)
        p.end()
        x = self._sicht().x()
        kacheln, p = self._leer(self._inhalt + 2)
        for a in self._teile:
            if a.titel:
                self._kategorie(p, QRectF(x, a.felder[0], (BREIT - 2 * RAND) * self._s, KATEGORIE * self._s), a)
            if a.leer:
                p.setFont(gta_schrift(14 * self._s))
                p.setPen(QColor("#B9BEC6"))
                p.drawText(a.felder[1].translated(x, 0), int(Qt.TextFlag.TextWordWrap), a.leer)
        for i, (r, k) in enumerate(zip(self._lagen, self._kacheln)):
            if self._seite(i) < 0:
                self._paar_grund(p, r.united(self._lagen[i + 1]).translated(x, 0))
            self._kachel(p, r.translated(x, 0), k, False, self._seite(i))
        p.end()
        hell, p = self._leer(self._inhalt + 2)
        for i, (r, k) in enumerate(zip(self._lagen, self._kacheln)):
            self._kachel(p, r.translated(x, 0), k, True, self._seite(i))
        p.end()
        return grund, kacheln, hell

    def _glas(self, p: QPainter) -> None:
        """Schwarzes Glas mit einem Hauch der Farbe des offenen Reiters, GTA scheint nur noch leicht durch"""
        s, r = self._s, QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, QColor(20, 20, 23, 247))
        g.setColorAt(1, QColor(7, 7, 9, 247))
        p.setBrush(QBrush(g))
        p.setPen(QPen(_verlauf(r.left(), r.right(), self._akzent(), 60, 120), max(1.0, 1.2 * s)))
        p.drawRoundedRect(r, 14 * s, 14 * s)
        h = QRadialGradient(QPointF(r.x() + 70 * s, 0), 230 * s)
        h.setColorAt(0, farbe_a(self._akzent(), 46))
        h.setColorAt(1, farbe_a(self._akzent(), 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(h)
        p.drawRoundedRect(r, 14 * s, 14 * s)

    def _kopf_malen(self, p: QPainter) -> None:
        s = self._s
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k, text, r in self.reiter_felder():
            zeichen, farbe = REITER[k]
            an, drauf = k == self._wo, self._drauf == ("reiter", k)
            p.setPen(QPen(farbe_a(farbe, 130 if an else 90 if drauf else 0), max(1.0, 1.1 * s)) if an or drauf else Qt.PenStyle.NoPen)
            p.setBrush(farbe_a(farbe, 44) if an else QColor(255, 255, 255, 26 if drauf else 12))
            p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), 10 * s, 10 * s)
            d = 22 * s
            z = QRectF(r.x() + (11 if an else 10) * s, r.center().y() - d / 2, d, d)
            teleporticons.malen(p, z, zeichen, farbe_a(farbe if an or drauf else GRAU, 255))
            if an:
                _schreiben(p, z.right() + 9 * s, r.center().y() + 8.2 * s, text, self._kopf_schrift(), WEISS, s)
        if self._garage:
            r, an = self.zurueck_feld(), self._drauf == ("garage", 0)
            p.setPen(QPen(QColor(255, 255, 255, 90 if an else 40), 1))
            p.setBrush(QColor(255, 255, 255, 40 if an else 16))
            p.drawRoundedRect(r, 10 * s, 10 * s)
            m = r.center()
            p.setPen(QPen(QColor("#FFFFFF"), 2.4 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline([m + QPointF(3 * s, -6 * s), m + QPointF(-3.5 * s, 0), m + QPointF(3 * s, 6 * s)])

    def _knopf(self, p: QPainter, r: QRectF, text: str, an: bool) -> None:
        s, farbe = self._s, self._akzent()
        p.setPen(QPen(farbe_a(farbe, 220 if an else 80), max(1.0, 1.1 * s)))
        p.setBrush(farbe_a(farbe, 50) if an else QColor(22, 22, 25, 255))
        p.drawRoundedRect(r.adjusted(.5, .5, -.5, -.5), r.height() / 2, r.height() / 2)
        p.setFont(gta_schrift(13 * s))
        p.setPen(QColor("#FFFFFF" if an else "#CDCFD3"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    def _kategorie(self, p: QPainter, r: QRectF, a: Abschnitt) -> None:
        """Zeichen in seiner Farbe, großer Name, zarte Linie"""
        s, y = self._s, r.top() + 13 * self._s
        zeichen = QRectF(r.x() + 1 * s, y - 11 * s, 22 * s, 22 * s)
        teleporticons.malen(p, zeichen, a.zeichen, farbe_a(a.farbe, 255))
        x = zeichen.right() + 8 * s
        f = gta_schrift(20 * s, "kopf")
        platz = next((q.x() + r.x() - 8 * s for k, q in self._knoepfe if k is a.knopf), r.right()) - x
        if (b := QFontMetricsF(f).horizontalAdvance(a.titel)) > platz:       # langer Garagenname: kleiner statt abgeschnitten
            f = gta_schrift(19.5 * s * platz / b, "kopf")
        _schreiben(p, x, y + 7.2 * s, a.titel, f, WEISS, s)
        x += QFontMetricsF(f).horizontalAdvance(a.titel) + 10 * s
        ende = next((q.x() + r.x() - 8 * s for k, q in self._knoepfe if k is a.knopf), r.right())
        if ende > x:
            g = QLinearGradient(x, 0, ende, 0)
            g.setColorAt(0, farbe_a(a.farbe, 150))
            g.setColorAt(1, farbe_a(a.farbe, 0))
            p.fillRect(QRectF(x, y - .75 * s, ende - x, max(1.0, 1.5 * s)), QBrush(g))

    def _paar_grund(self, p: QPainter, r: QRectF) -> None:
        """Eine Kachel für zwei, nur mit einer feinen Linie in der Mitte"""
        s = self._s
        self._rahmen(p)
        p.drawRoundedRect(r.adjusted(.75, .75, -.75, -.75), 11 * s, 11 * s)
        p.fillRect(QRectF(r.center().x() - .5 * s, r.y() + 14 * s, max(1.0, s), r.height() - 28 * s), QColor(255, 255, 255, 40))

    @staticmethod
    def _rahmen(p: QPainter) -> None:
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.setBrush(QColor(255, 255, 255, 15))

    def _kachel(self, p: QPainter, r: QRectF, k: Kachel, hell: bool, seite: int = 0) -> None:
        s, innen = self._s, r.adjusted(.75, .75, -.75, -.75)
        form = _form(innen, 11 * s, seite)
        farbe = k.farbe if k.farbe != WEISS else self._akzent()
        if hell:                                         # dunkler Grund, damit die Schrift darunter nicht durchscheint
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(23, 23, 27, 255))
            p.drawPath(form)
            g = QLinearGradient(innen.topLeft(), innen.bottomRight())
            g.setColorAt(0, farbe_a(farbe, 92))
            g.setColorAt(1, farbe_a(farbe, 30))
            p.setPen(QPen(farbe_a(farbe, 235), 1.6 * s))
            p.setBrush(QBrush(g))
            p.drawPath(form)
        elif not seite:                                  # ein Paar hat seinen gemeinsamen Grund schon
            self._rahmen(p)
            p.drawPath(form)
        {"gross": self._gross, "garage": self._garage_malen, "knopf": self._grosser_knopf}.get(k.art, self._zeile)(p, r, k, farbe)

    def _schein(self, p: QPainter, m: QPointF, radius: float, farbe: str) -> None:
        g = QRadialGradient(m, radius)
        g.setColorAt(0, farbe_a(farbe, 62))
        g.setColorAt(1, farbe_a(farbe, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(m, radius, radius)

    def _mittig(self, p: QPainter, r: QRectF, y: float, zeilen: list, f, farbe: str) -> None:
        fm = QFontMetricsF(f)
        for z in zeilen:
            _schreiben(p, r.center().x() - fm.horizontalAdvance(z) / 2, y, z, f, farbe, self._s)
            y += f.pixelSize() * 1.05

    def _gross(self, p, r: QRectF, k: Kachel, farbe: str) -> None:
        """Großes Zeichen, Name darunter"""
        s, d = self._s, 40 * self._s
        m = QPointF(r.center().x(), r.y() + 33 * s)
        self._schein(p, m, 38 * s, farbe)
        teleporticons.malen(p, QRectF(m.x() - d / 2, m.y() - d / 2, d, d), k.zeichen, farbe_a(farbe, 255))
        f, zeilen = passend(k.name, r.width() - 12 * s, 15 * s)
        self._mittig(p, r, r.y() + (74 if len(zeilen) == 1 else 68) * s, zeilen, f, WEISS)

    def _grosser_knopf(self, p, r: QRectF, k: Kachel, farbe: str) -> None:
        s, d = self._s, 20 * self._s
        f = gta_schrift(17 * s, "fett")
        b = QFontMetricsF(f).horizontalAdvance(k.name)
        x = r.center().x() - (b + d + 9 * s) / 2
        teleporticons.malen(p, QRectF(x, r.center().y() - d / 2, d, d), k.zeichen, farbe_a(farbe, 255))
        _schreiben(p, x + d + 9 * s, r.center().y() + 6 * s, k.name, f, WEISS, s)

    def _zeile(self, p, r: QRectF, k: Kachel, farbe: str) -> None:
        """Ein Name, bei Autos mit Zeichen davor und den Sitzen rechts"""
        s, x = self._s, r.x() + 11 * self._s
        if k.zeichen:
            d = 26 * s
            m = QPointF(r.x() + 23 * s, r.center().y())
            self._schein(p, m, 22 * s, farbe)
            teleporticons.malen(p, QRectF(m.x() - d / 2, m.y() - d / 2, d, d), k.zeichen, farbe_a(farbe, 255))
            x = r.x() + 42 * s
        f, zeilen = passend(k.name, self._textbreite(k, r.width()), 16 * s)
        h = f.pixelSize() * 1.06
        y = r.center().y() - len(zeilen) * h / 2 + f.pixelSize() * .86
        for z in zeilen:
            _schreiben(p, x, y, z, f, ROT if k.kaputt else WEISS, s)
            y += h
        if k.kaputt:
            fz = gta_schrift(12 * s)
            t = ue("zerstört")
            _schreiben(p, r.right() - 9 * s - QFontMetricsF(fz).horizontalAdvance(t), r.center().y() + 4.2 * s, t, fz, ROT, s, kontur=.4)
        if k.sitze:
            fz = gta_schrift(13 * s)
            t = str(k.sitze)
            x = r.right() - 9 * s - QFontMetricsF(fz).horizontalAdvance(t)
            _schreiben(p, x, r.center().y() + 4.6 * s, t, fz, "C9CDD4", s, kontur=.4)
            teleporticons.malen(p, QRectF(x - 14 * s, r.center().y() - 6.4 * s, 12 * s, 12 * s), "#SITZE", farbe_a("C9CDD4", 255))

    def _garage_malen(self, p, r: QRectF, k: Kachel, farbe: str) -> None:
        """Links der Name, rechts die Garage von der Seite: jede Etage ein Regal, belegte Plätze leuchten"""
        s, bb = self._s, 112 * self._s
        n = len(k.etagen)
        eh = min(9.0, (r.height() / s - 16) / max(1, n)) * s
        bx, y = r.right() - bb - 30 * s, r.center().y() - n * eh / 2
        p.setPen(Qt.PenStyle.NoPen)
        for i, reihe in enumerate(k.etagen):
            plaetze = reihe or (False,) * 10
            w = min(10.0 * s, bb / len(plaetze))
            ey = y + (n - 1 - i) * eh                    # Etage 1 steht unten
            for j, voll in enumerate(plaetze):
                p.setBrush(farbe_a(farbe, 240) if voll else QColor(255, 255, 255, 34))
                p.drawRoundedRect(QRectF(bx + j * w, ey + .8 * s, max(1.5, w - 2 * s), eh - 2.6 * s), 1.4 * s, 1.4 * s)
            if n > 1:
                p.setBrush(QColor(255, 255, 255, 60))
                p.drawRect(QRectF(bx - 3 * s, ey + eh - 1.2 * s, len(plaetze) * w + 4 * s, .9 * s))
        f, zeilen = passend(k.name, bx - r.x() - 24 * s, 16 * s)
        h = f.pixelSize() * 1.06
        y = r.center().y() - len(zeilen) * h / 2 + f.pixelSize() * .86
        for z in zeilen:
            _schreiben(p, r.x() + 12 * s, y, z, f, WEISS if any(any(e) for e in k.etagen) else GRAU, s)
            y += h
        m = QPointF(r.right() - 15 * s, r.center().y())
        p.setPen(QPen(QColor(255, 255, 255, 170), 2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPolyline([m + QPointF(-3 * s, -5 * s), m + QPointF(2 * s, 0), m + QPointF(-3 * s, 5 * s)])

    def _rollbalken(self, p: QPainter, sicht: QRectF) -> None:
        """Nur wenn nicht alles hineinpasst: schmaler Balken am Rand"""
        if self._inhalt <= sicht.height() + 1:
            return
        s = self._s
        h = max(24 * s, sicht.height() * sicht.height() / self._inhalt)
        y = sicht.top() + (sicht.height() - h) * self._ab / (self._inhalt - sicht.height())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a(self._akzent(), 170))
        p.drawRoundedRect(QRectF(sicht.right() + 4 * s, y, 3 * s, h), 1.5 * s, 1.5 * s)
