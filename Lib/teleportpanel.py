"""Fenster links bei T (Wunsch 01.01.: „nicht im Chat, ein eigenes Fenster links“): Teleport-Ziele und seit 1.9.0 die eigenen Autos,
jedes in seinem Reiter. Klick = los, Mausrad blättert, am Kopf lässt es sich verschieben. Teleport gibt es nur mit freigeschalteten Skripten, Autos ab
dem ersten Scan oder ebenfalls mit Skripten. Es nimmt nie
den Fokus – geschrieben wird weiter im Chat.
1.8.7 (Wunsch 01.01.: „Überschriften hervorheben, richtig geiles Design“): jede Kategorie mit Abzeichen, darunter Kacheln zu zweit.
1.8.11 (Wunsch 01.01.: „leicht wie der Chat“, „Hovern sicher und stabil“): Schrift mit Kontur und ein Verlauf.
In beiden Themen gleich. Die Maus fragt das Fenster selbst ab, statt auf Windows-Meldungen zu warten (die über GTA
ausbleiben), und gezeichnet wird aus drei fertigen Bildern: Grund, Kacheln, leuchtende Kacheln.
1.9.7 (Wunsch 02.01.: „das ganze Menü sieht man kaum“, „die Farben gefallen mir noch nicht“): fast deckend. 1.9.8: schwarz und edel, mit Weiß und Silber."""
from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QCursor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QWidget

from Lib import clock, ini, language, teleporticons, unlock
from Lib.chatoverlay import _T, _Zeiger, farbe_a, gta_schrift, text_malen
from Lib.language import ue
from Module import cars, macros, teleport, vehicles

LAGE = (.014, .1)                                        # links oben, Anteil des GTA-Bilds; die Minimap unten bleibt frei
BREIT, HOCH = 350, .64                                   # Breite bei 1080 Zeilen, größte Höhe als Anteil
KOPF, KATEGORIE, KACHEL, LUECKE, LUFT = 50, 30, 42, 6, 9   # Höhen bei 1080 Zeilen; LUFT = Abstand vor der nächsten Kategorie
HELL, SILBER = "FFFFFF", "AEB4BD"                        # Wunsch 02.01.: „lieber schwarz und edel“ – Schwarz, Weiß und Silber, keine Farbe
SONDER_ZEICHEN = {"terrorbyte": "#LKW", "moc": "#LKW", "avenger": "#FLUGZEUG", "kosatka": "#UBOOT", "labor": "#LABOR"}
AN, AUS, GLEITEN = 70, 160, 90                           # ms: Kachel leuchtet auf, klingt ab; das Blättern gleitet


PAAR = ("mk2", "terrorbyte")                             # gehören zusammen: der Oppressor steht im Terrorbyte (Wunsch 02.01.: eine Kachel)


def _form(r: QRectF, rund: float, seite: int) -> QPainterPath:
    """Kachel; seite -1 / 1 = linke / rechte Hälfte eines Paars, innen gerade"""
    p = QPainterPath()
    p.addRoundedRect(r, rund, rund)
    if seite:
        innen = QPainterPath()
        innen.addRect(r.adjusted(rund if seite < 0 else 0, 0, -rund if seite > 0 else 0, 0))
        p = p.united(innen)
    return p


def _verlauf(x0: float, x1: float, a: int = 255) -> QBrush:
    """Weiß – Silber"""
    g = QLinearGradient(x0, 0, x1, 0)
    g.setColorAt(0, farbe_a(HELL, a))
    g.setColorAt(1, farbe_a(SILBER, a))
    return QBrush(g)


def _schreiben(p: QPainter, x: float, y: float, text: str, schrift, farbe: str, s: float, verlauf=None, kontur: float = .75) -> None:
    text_malen(p, _T(x, y, text, schrift, farbe, verlauf=verlauf), s, kontur)


def _gruppiert(ziele: list) -> list:
    """Gleiche Art beieinander („MC - …“, „CEO - …“), sonst in der Reihenfolge aus GTA. Was keine Art hat, kommt zuletzt."""
    arten = list(dict.fromkeys(teleport.gruppe(z) for z in ziele))
    return sorted(ziele, key=lambda z: (not teleport.gruppe(z), arten.index(teleport.gruppe(z))))


# Ein Eintrag: (Kategorie, Name, zweite Zeile, was beim Klick gemeint ist[, (Zeichen, Sitze)]). Kategorie None = Kachel ohne Überschrift
def reiter_da() -> list:
    """Was es gerade zu zeigen gibt"""
    return ([("teleport", ue("TELEPORT"))] if unlock.an() else []) + ([("autos", ue("FAHRZEUGE"))] if unlock.an() or cars.laden().get("garagen") else [])


def _garagen(leere: bool) -> list:
    """Übersicht: eine Kachel je Garage. Leere stehen nur auf Wunsch da, bestellen kann man dort ja nichts."""
    alle = cars.laden().get("garagen", [])
    voll = [g for g in alle if cars.anzahl_autos(g)]
    leer = [g for g in alle if not cars.anzahl_autos(g) and g.get("name")]
    name = lambda g: g.get("name") or ue("Garage {1}", g["nr"])
    aus = [(ue("SONDERFAHRZEUGE"), ue(name), ue("jetzt bestellen"), ("sonder", k), (SONDER_ZEICHEN[k], 0) if k in SONDER_ZEICHEN else _art(name))
           for k, name in macros.SONDERFAHRZEUGE.items()]                  # Wunsch 02.01.: immer ganz oben
    aus += [(ue("GARAGEN"), name(g), ue("1 Auto") if cars.anzahl_autos(g) == 1 else ue("{1} Autos", cars.anzahl_autos(g)), ("garage", g["nr"])) for g in voll]
    if leere:
        aus += [(ue("LEER"), name(g), ue("keine Autos"), ("garage", g["nr"])) for g in leer]
    if leer and voll:
        aus.append((None, ue("Leere ausblenden") if leere else ue("Leere Garagen zeigen"), ue("{1} ohne Auto", len(leer)), ("leere", 0)))
    return aus


def _art(name: str) -> tuple:
    """(Zeichen, Sitze) fürs Auto, "" und 0 = nicht bekannt (Wunsch 02.01.: Motorrad oder Auto, dazu die Sitzplätze)"""
    e = vehicles.finde(name)
    return ({"Motorcycles": "#MOTORRAD", "Cycles": "#FAHRRAD"}.get(e["k"], "#AUTO"), e.get("s", 0)) if e else ("", 0)


def _autos(nr: int) -> list:
    """Eine Garage: ihre Autos, nach Etagen getrennt"""
    g = next((x for x in cars.laden().get("garagen", []) if x["nr"] == nr), None)
    aus = [(None, ue("‹  Alle Garagen"), ue("zurück zur Übersicht"), ("garage", 0))]
    for e in (g or {}).get("etagen") or ([dict(g, nr=0)] if g else []):
        kopf = (g["name"] if not e["nr"] else e.get("name") or ue("Etage {1}", e["nr"])) or ue("Garage {1}", nr)
        for i, a in enumerate(e.get("plaetze") or e.get("autos", [])):
            if a:
                aus.append((kopf, vehicles.ohne_zustand(a), ue("zerstört") if vehicles.zustand(a) == "zerstört" else ue("Platz {1}", i + 1), ("auto", (nr, e["nr"], i + 1)), _art(a)))
    return aus


class OrtTafel(_Zeiger, QWidget):
    def __init__(self, gewaehlt, auto=lambda ziel: None):
        """gewaehlt(Ziel): dorthin teleportieren, None = Jobliste neu einlesen. auto((Garage, Etage, Platz)) oder auto("kosatka" …): bestellen, None = Garagen scannen"""
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("GTA Hub Teleporter")
        self.setMouseTracking(True)
        self._gewaehlt, self._auto, self._ziele, self._s, self._ab, self._drauf = gewaehlt, auto, [], 1.0, 0.0, None
        self._reiter, self._wo, self._garage, self._leere = [], "", 0, False
        self._gta, self._zug = (0, 0, 1920, 1080), None
        self._koepfe, self._kacheln, self._inhalt = [], [], 0.0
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
        self._wo = zuletzt if zuletzt in dict(self._reiter) else self._reiter[0][0] if self._reiter else ""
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
        """Inhalt des Reiters (bei Autos: Übersicht oder eine Garage), wieder von oben"""
        if self._wo == "autos":
            self._ziele = _autos(self._garage) if self._garage else _garagen(self._leere)
        else:
            self._ziele = [(teleport.gruppe(z), teleport.name(z), z["area"], z) for z in _gruppiert(teleport.ziele())]
        self._ab = self._ziel_ab = 0.0
        self._drauf, self._bilder = None, None
        self._licht.clear()
        self._legen()
        self.resize(round(BREIT * self._s), round(min(self._kopf() + max(96 * self._s, self._inhalt + (96 * self._s if self._fehlt() else 0)) + 12 * self._s, self._gta[3] * HOCH)))
        self.update()

    def _fehlt(self) -> bool:
        """Noch nichts eingelesen: dann steht da, wie es geht"""
        return not [z for z in self._ziele if self._wo != "autos" or z[3][0] != "sonder"]

    def _wechseln(self, k: str) -> None:
        self._garage = 0
        if k != self._wo:
            self._wo = k
            ini.schreiben(language.INI, "Teleporter", "Reiter", k)
        self._fuellen()
        self._hin(self.x(), self.y())                    # wird es höher, bleibt es trotzdem ganz im Bild

    def _klick(self, d) -> None:
        if d == "lesen":
            return (self._auto if self._wo == "autos" else self._gewaehlt)(None)
        if isinstance(d, tuple):
            return self._wechseln(d[1])
        ziel = self._ziele[d][3]
        if self._wo != "autos":
            return self._gewaehlt(ziel)
        art, wert = ziel
        if art == "auto":
            return self._auto(wert)
        if art == "sonder":
            return self._auto(wert)
        if art == "leere":
            self._leere = not self._leere
        else:
            self._garage = wert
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
        """Mausrad aus dem Maus-Hook: True, wenn die Maus über der Tafel steht"""
        if not self.isVisible() or not self.geometry().contains(QCursor.pos()):
            return False
        self.rollen(-delta / 120 * (KACHEL + LUECKE) * self._s)
        return True

    def rollen(self, px: float) -> None:
        self._ziel_ab = max(0.0, min(self._inhalt - self._sicht().height(), self._ziel_ab + px))

    # --- Lage
    def _kopf(self) -> float:
        return KOPF * self._s

    def _sicht(self) -> QRectF:
        return QRectF(12 * self._s, self._kopf(), self.width() - 24 * self._s, self.height() - self._kopf() - 12 * self._s)

    def _legen(self) -> None:
        """Kategorien und Kacheln anordnen: zu zweit nebeneinander, eine übrige nimmt die ganze Breite"""
        s, b, y = self._s, (BREIT - 24) * self._s, 0.0
        self._koepfe, self._kacheln = [], []
        gruppen = {}
        for z in self._ziele:
            gruppen.setdefault(z[0], []).append(z)
        halb = (b - LUECKE * s) / 2
        for g, ziele in gruppen.items():
            y += LUFT * s if y else 0
            if g or g is not None and len(gruppen) > 1:
                self._koepfe.append((QRectF(0, y, b, KATEGORIE * s), g, len(ziele)))
                y += KATEGORIE * s
            for i in range(len(ziele)):
                allein = i % 2 == 0 and i == len(ziele) - 1
                self._kacheln.append(QRectF((halb + LUECKE * s) * (i % 2), y, b if allein else halb, KACHEL * s))
                if i % 2 or allein:
                    y += (KACHEL + LUECKE) * s
            y -= LUECKE * s
        self._inhalt = y
        for i in range(len(self._ziele) - 1):            # Paar: ohne Lücke, beide Hälften treffen sich in der Mitte
            if self._seite(i) < 0:
                a, c = self._kacheln[i], self._kacheln[i + 1]
                a.setRight((a.right() + c.left()) / 2)
                c.setLeft(a.right())

    @staticmethod
    def _oeffnet(z: tuple) -> bool:
        """Geht hier etwas auf? Nur dann ein Pfeil (Wunsch 02.01.: bei Autos wirkte er, als hinge ein Menü dran)"""
        return isinstance(z[3], tuple) and z[3][0] == "garage" and z[3][1] > 0

    def _seite(self, i: int) -> int:
        """-1 / 1 = linke / rechte Hälfte der gemeinsamen Kachel, 0 = eigene Kachel"""
        z = self._ziele[i][3]
        return {("sonder", PAAR[0]): -1, ("sonder", PAAR[1]): 1}.get(z, 0) if self._wo == "autos" else 0

    def _hier(self, r: QRectF) -> QRectF:
        sicht = self._sicht()
        return r.translated(sicht.x(), sicht.y() - self._ab)

    def feld(self, i: int) -> QRectF:
        return self._hier(self._kacheln[i])

    def lesen_feld(self) -> QRectF:
        b = QFontMetricsF(gta_schrift(13 * self._s)).horizontalAdvance(self._lesen_text()) + 20 * self._s
        return QRectF(self.width() - b - 12 * self._s, 13 * self._s, b, 25 * self._s)

    def _lesen_text(self) -> str:
        return ue("Neu scannen") if self._wo == "autos" else ue("Neu einlesen")

    def _reiter_schrift(self):
        """Etwas kleiner, falls die Reiter sonst an den Knopf stoßen (andere Sprache, andere Schrift)"""
        s, f = self._s, gta_schrift(24 * self._s, "kopf")
        breit = sum(QFontMetricsF(f).horizontalAdvance(t) for _k, t in self._reiter)
        platz = self.lesen_feld().x() - 24 * s - 16 * s * max(0, len(self._reiter) - 1)
        return f if breit <= platz else gta_schrift(23.5 * s * platz / breit, "kopf")

    def reiter_felder(self) -> list:
        """[(Kennung, Text, Feld)] der Reiter am Kopf"""
        fm, x, aus = QFontMetricsF(self._reiter_schrift()), 14 * self._s, []
        for k, text in self._reiter:
            b = fm.horizontalAdvance(text)
            aus.append((k, text, QRectF(x, 8 * self._s, b, 36 * self._s)))
            x += b + 16 * self._s
        return aus

    def _bei(self, pos):
        """Was liegt hier? Die Lücken zwischen den Kacheln gehören je zur Hälfte dazu, sonst flackert es beim Hinüberfahren."""
        if self.lesen_feld().contains(pos):
            return "lesen"
        for k, _t, r in self.reiter_felder():
            if k != self._wo and r.adjusted(-6 * self._s, 0, 6 * self._s, 0).contains(pos):
                return "reiter", k
        if not self._sicht().contains(pos):
            return None
        k = (LUECKE / 2 + .5) * self._s
        return next((i for i in range(len(self._ziele)) if self.feld(i).adjusted(-k, -k, k, k).contains(pos)), None)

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
                self.update(QRectF(0, 0, self.width(), self._kopf()).toAlignedRect())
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
        self._reiter_malen(p)
        self._knopf(p)
        if kacheln is None:
            return
        sicht, dpr = self._sicht(), self.devicePixelRatioF()
        oben = QPointF(0, sicht.y() - self._ab)
        p.setClipRect(QRectF(0, sicht.y(), self.width(), sicht.height()), Qt.ClipOperation.IntersectClip)
        p.drawPixmap(oben, kacheln)
        for i, v in self._licht.items():
            r = self._kacheln[i].translated(sicht.x(), 0).adjusted(-2, -2, 2, 2)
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
        s = self._s
        grund, p = self._leer(self.height())
        self._glas(p)
        if self._fehlt():
            p.setFont(gta_schrift(15 * s))
            p.setPen(QColor("#E2E3E6"))
            p.drawText(self._sicht().adjusted(2 * s, self._inhalt + (10 if self._inhalt else 4) * s, -2 * s, 0), int(Qt.TextFlag.TextWordWrap),
                       ue("Noch keine Autos. Stell dich in GTA nach draußen und klick auf „Neu scannen“: Der Hub geht deine Garagen einmal durch.")
                       if self._wo == "autos" else ue("Noch keine Ziele. Der Hub liest sie aus GTA: deine eigenen Captures und die, die du gespeichert hast. Klick auf „Neu einlesen“."))
        p.end()
        if not self._ziele:
            return grund, None, None
        x = self._sicht().x()
        kacheln, p = self._leer(self._inhalt + 2)
        for r, g, zahl in self._koepfe:
            self._kategorie(p, r.translated(x, 0), g, zahl)
        for i, (r, z) in enumerate(zip(self._kacheln, self._ziele)):
            if self._seite(i) < 0:
                self._paar_grund(p, r.united(self._kacheln[i + 1]).translated(x, 0))
            self._kachel(p, r.translated(x, 0), z, False, self._seite(i))
        p.end()
        hell, p = self._leer(self._inhalt + 2)
        for i, (r, z) in enumerate(zip(self._kacheln, self._ziele)):
            self._kachel(p, r.translated(x, 0), z, True, self._seite(i))
        p.end()
        return grund, kacheln, hell

    def _glas(self, p: QPainter) -> None:
        """Dunkles Glas, GTA scheint nur noch leicht durch (Wunsch 02.01.: auch beim Laufen gut zu erkennen)."""
        s, r = self._s, QRectF(self.rect()).adjusted(1, 1, -1, -1)
        g = QLinearGradient(0, 0, 0, r.height())
        g.setColorAt(0, QColor(18, 18, 20, 246))
        g.setColorAt(1, QColor(6, 6, 8, 246))
        p.setBrush(QBrush(g))
        p.setPen(QPen(_verlauf(r.left(), r.right(), 95), max(1.0, 1.2 * s)))
        p.drawRoundedRect(r, 14 * s, 14 * s)

    def _reiter_malen(self, p: QPainter) -> None:
        """Der offene Reiter trägt den Verlauf, die anderen sind grau und hellen unter der Maus auf"""
        s, f = self._s, self._reiter_schrift()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for k, text, r in self.reiter_felder():
            if k == self._wo:
                _schreiben(p, r.x(), 34 * s, text, f, HELL, s, SILBER)
                if len(self._reiter) > 1:
                    p.fillRect(QRectF(r.x(), 41 * s, r.width(), max(1.5, 2 * s)), _verlauf(r.left(), r.right(), 220))
            else:
                _schreiben(p, r.x(), 34 * s, text, f, "FFFFFF" if self._drauf == ("reiter", k) else "909296", s)

    def _knopf(self, p: QPainter) -> None:
        s, r, an = self._s, self.lesen_feld(), self._drauf == "lesen"
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(_verlauf(r.left(), r.right()) if an else QColor(255, 255, 255, 60), max(1.0, 1.2 * s)))
        p.setBrush(QColor(255, 255, 255, 30 if an else 12))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(gta_schrift(13 * s))
        p.setPen(QColor("#FFFFFF" if an else "#CDCFD3"))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._lesen_text())

    def _kategorie(self, p: QPainter, r: QRectF, g: str, zahl: int) -> None:
        """Abzeichen, großer Name, zarte Linie und wie viele Ziele es sind"""
        s, y = self._s, r.top() + 13 * self._s
        zeichen = QRectF(r.x() + 1 * s, y - 10 * s, 20 * s, 20 * s)
        teleporticons.malen(p, zeichen.translated(0, 1.2 * s), g, QColor(0, 0, 0, 150))
        teleporticons.malen(p, zeichen, g, farbe_a(HELL, 255))
        f, fz = gta_schrift(21 * s, "kopf"), gta_schrift(14 * s, "fett")
        bz = QFontMetricsF(fz).horizontalAdvance(str(zahl))
        name = QFontMetricsF(f).elidedText(g or ue("ANDERE"), Qt.TextElideMode.ElideRight, r.width() - 60 * s - bz)
        x = zeichen.right() + 8 * s
        _schreiben(p, x, y + 7.5 * s, name, f, "FFFFFF", s)
        _schreiben(p, r.right() - bz - 2 * s, y + 5 * s, str(zahl), fz, "CDCFD3", s, kontur=.5)
        x += QFontMetricsF(f).horizontalAdvance(name) + 10 * s
        ende = r.right() - bz - 11 * s
        if ende > x:
            g2 = QLinearGradient(x, 0, ende, 0)
            g2.setColorAt(0, farbe_a(HELL, 130))
            g2.setColorAt(1, farbe_a(SILBER, 0))
            p.fillRect(QRectF(x, y - .75 * s, ende - x, max(1.0, 1.5 * s)), QBrush(g2))

    def _paar_grund(self, p: QPainter, r: QRectF) -> None:
        """Eine Kachel für zwei: sieht aus wie jede andere, nur mit einer feinen Linie in der Mitte (Wunsch 02.01.: nichts Besonderes)"""
        s = self._s
        self._rahmen(p)
        p.drawRoundedRect(r.adjusted(.75, .75, -.75, -.75), 10 * s, 10 * s)
        p.fillRect(QRectF(r.center().x() - .5 * s, r.y() + 10 * s, max(1.0, s), r.height() - 20 * s), QColor(255, 255, 255, 40))

    @staticmethod
    def _rahmen(p: QPainter) -> None:
        """Rand und Fläche einer Kachel, die nicht leuchtet"""
        p.setPen(QPen(QColor(255, 255, 255, 34), 1))
        p.setBrush(QColor(255, 255, 255, 18))

    def _kachel(self, p: QPainter, r: QRectF, z: tuple, hell: bool, seite: int = 0) -> None:
        s, innen = self._s, r.adjusted(.75, .75, -.75, -.75)
        form = _form(innen, 10 * s, seite)
        if hell:                                         # dunkler Grund, damit die Schrift darunter nicht durchscheint
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(22, 22, 25, 255))
            p.drawPath(form)
            g = QLinearGradient(innen.topLeft(), innen.topRight())
            g.setColorAt(0, QColor(255, 255, 255, 74))
            g.setColorAt(1, QColor(255, 255, 255, 34))
            p.setPen(QPen(_verlauf(r.left(), r.right()), 1.6 * s))
            p.setBrush(QBrush(g))
            p.drawPath(form)
        elif not seite:                                  # ein Paar hat seinen gemeinsamen Grund schon
            self._rahmen(p)
            p.drawPath(form)
        pfeil = hell and self._oeffnet(z)
        x, b = r.x() + 11 * s, r.width() - (36 if pfeil else 20) * s
        f1, f2 = gta_schrift(16 * s, "fett"), gta_schrift(12.5 * s)
        _schreiben(p, x, r.y() + 18.5 * s, QFontMetricsF(f1).elidedText(z[1], Qt.TextElideMode.ElideRight, b), f1, "FFFFFF", s)
        farbe, y, fm = "FFFFFF" if hell else "B4B8BF", r.y() + 33.5 * s, QFontMetricsF(f2)
        zeichen, sitze = z[4] if len(z) > 4 else ("", 0)
        if zeichen:
            self._zeichen(p, x, y, 15, zeichen, farbe)
            x, b = x + 20 * s, b - 20 * s
        text = fm.elidedText(z[2], Qt.TextElideMode.ElideRight, b)
        _schreiben(p, x, y, text, f2, farbe, s, kontur=.4)
        if sitze:                                        # gleich hinter dem Platz, so springt es beim Aufleuchten nicht
            x += fm.horizontalAdvance(text) + 10 * s
            self._zeichen(p, x, y, 12, "#SITZE", farbe)
            _schreiben(p, x + 14 * s, y, str(sitze), f2, farbe, s, kontur=.4)
        if pfeil:
            m = QPointF(r.right() - 14 * s, r.center().y())
            p.setPen(QPen(QColor("#FFFFFF"), 2.2 * s, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline([m + QPointF(-3 * s, -5 * s), m + QPointF(2 * s, 0), m + QPointF(-3 * s, 5 * s)])

    def _zeichen(self, p: QPainter, x: float, y: float, gr: float, art: str, farbe: str) -> None:
        """Kleines Zeichen auf der Textzeile y, mit Schatten wie an den Kategorien"""
        s = self._s
        r = QRectF(x, y - 4.5 * s - gr / 2 * s, gr * s, gr * s)
        teleporticons.malen(p, r.translated(0, .8 * s), art, QColor(0, 0, 0, 150))
        teleporticons.malen(p, r, art, QColor("#" + farbe))

    def _rollbalken(self, p: QPainter, sicht: QRectF) -> None:
        """Nur wenn nicht alles hineinpasst: schmaler Balken am Rand"""
        if self._inhalt <= sicht.height() + 1:
            return
        s = self._s
        h = max(24 * s, sicht.height() * sicht.height() / self._inhalt)
        y = sicht.top() + (sicht.height() - h) * self._ab / (self._inhalt - sicht.height())
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(farbe_a(HELL, 150))
        p.drawRoundedRect(QRectF(sicht.right() + 4 * s, y, 3 * s, h), 1.5 * s, 1.5 * s)
