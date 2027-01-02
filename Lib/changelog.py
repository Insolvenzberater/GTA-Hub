"""„Was ist neu?“ – Changelog der letzten Versionen (1.1.78, Wunsch 22.12.: „den Knopf permanent, mit den letzten Patches“).

Die Texte liegen als Lib/changes.json bei (beim Veröffentlichen gebaut, Lib/build_changes.py) – öffnet sofort,
auch offline. Zeitstrahl links, je Version eine Karte; deine Version mit Verlaufsrahmen, alles seit dem letzten Update
mit „NEU“."""
import datetime
import html
import json
import os
import re
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import QDialog, QFrame, QLabel, QScrollArea, QVBoxLayout, QWidget

from . import ini, paths, language, update
from .cards import Knopf, logo_bild
from .language import ue
from .ui import A, F, Text, dunkel, schrift
from .version import VERSION

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "changes.json")
MONATE = {"de": ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober",
                 "November", "Dezember"),
          "en": ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
                 "November", "December")}
STRAHL = 11                                      # x des Zeitstrahls


def lesen() -> list:
    """[{"v", "tag", "de": […], "en": […]}] – neueste zuerst, nichts Neueres als die eigene Version."""
    try:
        with open(DATEI, encoding="utf-8") as f:
            return [e for e in json.load(f) if update.zahl(e["v"]) <= update.zahl(VERSION)]
    except (OSError, ValueError, KeyError, TypeError):
        return []


def gesehen_bis() -> str:
    return ini.lesen(paths.daten("hub.ini"), "Hub", "NeuGesehen", "")


def gesehen_setzen() -> None:
    try:
        paths.daten_anlegen()
        ini.schreiben(paths.daten("hub.ini"), "Hub", "NeuGesehen", VERSION)
    except OSError:
        pass


def tag_name(tag: str, heute: datetime.date | None = None) -> str:
    try:
        d = datetime.date.fromisoformat(tag)
    except ValueError:
        return ""
    n = ((heute or datetime.date.today()) - d).days
    if n in (0, 1):
        return ue("Heute") if n == 0 else ue("Gestern")
    m = MONATE["en" if language.aktiv == "en" else "de"][d.month - 1]
    return f"{m} {d.day}, {d.year}" if language.aktiv == "en" else f"{d.day}. {m} {d.year}"


def punkt_html(t: str) -> str:
    """„**Thema:** Text“ (ältere Texte: „Thema: Text“) -> Thema hell und fett. Alles andere wird entschärft."""
    if "**" not in t:
        t = re.sub(r"^([^.:!?]{3,48}:)(?=\s)", r"**\1**", t)
    t = html.escape(t, quote=False)
    return re.sub(r"\*\*(.+?)\*\*", rf'<span style="color:#{F.WEISS}; font-weight:600;">\1</span>', t).replace("**", "")


def _farbe(f: str, a: int = 255) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


class _Tag(QWidget):
    """Tages-Überschrift auf dem Zeitstrahl."""

    def __init__(self, name: str, erster: bool):
        super().__init__()
        self.name, self.erster = name, erster
        self.setFixedHeight(30 if erster else 42)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.erster:
            p.fillRect(QRectF(STRAHL - 0.75, 0, 1.5, self.height()), _farbe(A.H1, 60))
        p.setFont(schrift(8, 700))
        p.setPen(_farbe(F.LEISE))
        p.drawText(QRectF(30, 0, self.width() - 30, self.height() - 8),
                   int(Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignLeft), self.name.upper())
        p.end()


class _Version(QWidget):
    """Eine Version: Punkt auf dem Zeitstrahl, daneben die Karte mit den Neuerungen."""

    def __init__(self, e: dict, neu: bool, letzte: bool):
        super().__init__()
        self.v, self.neu, self.letzte = e["v"], neu, letzte
        self.eigen = e["v"] == VERSION
        lay = QVBoxLayout(self)
        lay.setContentsMargins(46, 42, 18, 24)
        lay.setSpacing(8)
        for t in e.get("en" if language.aktiv == "en" else "de") or e["de"]:
            z = QLabel(punkt_html(t))
            z.setTextFormat(Qt.TextFormat.RichText)
            z.setWordWrap(True)
            z.setFont(schrift(10))
            z.setStyleSheet(f"color: #{F.GEDIMMT}; background: transparent;")
            lay.addWidget(z)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        my = 25.0
        # Zeitstrahl + Punkt
        g = QLinearGradient(0, 0, 0, h)
        g.setColorAt(0, _farbe(A.H1, 60))
        g.setColorAt(1, _farbe(A.H1, 0 if self.letzte else 60))
        p.fillRect(QRectF(STRAHL - 0.75, 0, 1.5, h), QBrush(g))
        hell = self.eigen or self.neu
        p.setPen(Qt.PenStyle.NoPen)
        if hell:
            p.setBrush(_farbe(A.H1, 50))
            p.drawEllipse(QPointF(STRAHL, my), 9, 9)
        p.setBrush(_farbe(F.BG))
        p.drawEllipse(QPointF(STRAHL, my), 6, 6)
        p.setBrush(_farbe(A.H1 if hell else F.LEISE))
        p.drawEllipse(QPointF(STRAHL, my), 4, 4)
        # Karte
        r = QRectF(28.8, 4.8, w - 29.6 - 4, h - 14)
        glas = QLinearGradient(0, r.top(), 0, r.bottom())
        glas.setColorAt(0, _farbe(F.BG2))
        glas.setColorAt(1, _farbe(F.BG2))
        p.setBrush(QBrush(glas))
        if self.eigen:
            rand = QLinearGradient(r.left(), r.top(), r.right(), r.bottom())
            rand.setColorAt(0, _farbe(A.H1))
            rand.setColorAt(1, _farbe(A.H2))
            p.setPen(QPen(QBrush(rand), 1.6))
        else:
            p.setPen(QPen(_farbe(A.H1, 90) if self.neu else _farbe(F.LINIE), 1))
        p.drawRoundedRect(r, 12, 12)
        if self.eigen:                                   # leiser Schein von oben links
            s = QLinearGradient(r.left(), r.top(), r.left() + r.width() * 0.6, r.top() + 70)
            s.setColorAt(0, _farbe(A.H1, 34))
            s.setColorAt(1, _farbe(A.H2, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(s))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 11, 11)
        f = schrift(12, 700)
        p.setFont(f)
        p.setPen(_farbe(F.WEISS))
        zeile = QRectF(46, my - 12, w - 64, 24)
        mitte = int(Qt.AlignmentFlag.AlignVCenter)
        p.drawText(zeile, mitte, self.v)
        x = 46 + QFontMetricsF(f).horizontalAdvance(self.v) + 12
        for text, voll in ((ue("DEINE VERSION"), False),) * self.eigen + ((ue("NEU"), True),) * self.neu:
            fc = schrift(7, 700)
            b = QFontMetricsF(fc).horizontalAdvance(text) + 16
            c = QRectF(x, my - 9, b, 18)
            if voll:
                g = QLinearGradient(c.left(), 0, c.right(), 0)
                g.setColorAt(0, _farbe(A.H1))
                g.setColorAt(1, _farbe(A.H2))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
            else:
                p.setPen(QPen(_farbe(A.H1, 130), 1))
                p.setBrush(_farbe(A.H1, 26))
            p.drawRoundedRect(c, 9, 9)
            p.setFont(fc)
            p.setPen(_farbe("06231C") if voll else _farbe(A.H1))
            p.drawText(c, int(Qt.AlignmentFlag.AlignCenter), text)
            x += b + 6
        p.end()


class _Kopf(QWidget):
    """Linke Spalte: Logo, deine Version, ob sie aktuell ist, und ein Knopf zum Nachsehen"""
    BREIT = 250

    def __init__(self, eltern, h: int, fenster):
        super().__init__(eltern)
        self.setGeometry(0, 0, self.BREIT, h)
        self.fenster = fenster
        self.logo = logo_bild(112)
        y = 232
        self.version = Text(self, 20, y, self.BREIT - 40, None, VERSION, groesse=24, gewicht=800, fg=F.WEISS, ausrichtung="mitte")
        self.stand = Text(self, 20, y + 46, self.BREIT - 40, 40, "", groesse=9, fg=F.GEDIMMT, ausrichtung="mitte", umbruch=True)
        self.knopf = Knopf(self, 40, y + 98, self.BREIT - 80, 36, "", groesse=9.5, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                           ausrichtung="mitte", mitte=True)
        self.knopf.geklickt.connect(self._klick)
        self.uhr = QTimer(self)
        self.uhr.timeout.connect(self.akt)
        self.uhr.start(300)
        self.akt()

    def _klick(self) -> None:
        if update.stand in ("neu", "fertig") or update.stand == "fehler" and update.fehler_bei == "laden":
            self.fenster.hub.update_klick()
        else:
            self.fenster.update_nachsehen()
        self.akt()

    def akt(self) -> None:
        st = update.stand
        um = time.strftime("%H:%M", time.localtime(update.geprueft_um)) if update.geprueft_um else ""
        text, farbe, knopf = {
            "neu": (ue("{1} ist da", update.neueste), F.GELB, ue("Jetzt installieren")),
            "laedt": (ue("Lädt {1} …", update.neueste), F.TUERKIS, ""),
            "fertig": (ue("{1} ist installiert", update.neueste), F.GRUEN, ue("Neu starten")),
            "sucht": (ue("Sucht nach Updates …"), F.TUERKIS, ""),
            "fehler": (ue("Update ging nicht") if update.fehler_bei == "laden" else ue("Keine Verbindung"), F.ROT, ue("Nochmal versuchen")),
            "git": (ue("Entwickler-Ordner"), F.GEDIMMT, ""),
        }.get(st, (ue("Aktuell, geprüft um {1}", um) if um else ue("Aktuell"), F.GRUEN, ue("Nach Updates suchen")))
        self.stand.setzen(text)
        self.stand.farbe(farbe)
        self.knopf.setzen(knopf)
        self.knopf.setVisible(bool(knopf))

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, _farbe(A.H1, 34))
        g.setColorAt(0.6, _farbe(A.H2, 10))
        g.setColorAt(1, _farbe(A.H2, 0))
        p.fillRect(self.rect(), QBrush(g))
        s = QRadialGradient(QPointF(w / 2, 140), 130)
        s.setColorAt(0, _farbe(A.H2, 60))
        s.setColorAt(1, _farbe(A.H2, 0))
        p.fillRect(self.rect(), QBrush(s))
        p.drawImage(QRectF(w / 2 - 56, 84, 112, 112), self.logo)
        p.setPen(QPen(_farbe(F.LINIE), 1))
        p.drawLine(QPointF(w - 0.5, 0), QPointF(w - 0.5, h))
        p.end()


class ChangelogDialog(QDialog):
    offen = None

    def __init__(self, fenster, von: str = ""):
        """von = Version vor dem letzten Update: alles danach bekommt „NEU“."""
        super().__init__(fenster)
        ChangelogDialog.offen = self
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(ue("Was ist neu?"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        b = min(960, max(760, fenster.width() - 120)) if fenster is not None else 860
        h = min(820, max(520, fenster.height() - 80)) if fenster is not None else 700
        self.kopf = _Kopf(self, h, fenster)
        x = self.kopf.BREIT + 30
        liste = lesen()
        Text(self, x, 22, b - x - 24, None, ue("Was ist neu?"), groesse=17, gewicht=700, fg=F.WEISS)
        innen = QWidget()
        innen.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(innen)
        lay.setContentsMargins(0, 0, 6, 0)
        lay.setSpacing(0)
        tag = None
        for i, e in enumerate(liste):
            if e.get("tag") != tag:
                tag = e.get("tag")
                lay.addWidget(_Tag(tag_name(tag or ""), i == 0))
            lay.addWidget(_Version(e, bool(von) and update.zahl(e["v"]) > update.zahl(von), i == len(liste) - 1))
        if not liste:
            lay.addWidget(QLabel(ue("Der Hub ist jetzt auf {1}.", VERSION)))
        lay.addStretch(1)
        self.rolle = QScrollArea(self)
        self.rolle.setFrameShape(QFrame.Shape.NoFrame)
        self.rolle.setWidgetResizable(True)
        self.rolle.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.rolle.setStyleSheet("QScrollArea { background: transparent; }"
                                 "QScrollBar:vertical { background: transparent; width: 10px; margin: 0; }"
                                 "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
                                 "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
                                 f"QScrollBar::handle:vertical {{ background: #{F.LINIE}; border-radius: 3px; min-height: 40px; margin: 2px; }}"
                                 f"QScrollBar::handle:vertical:hover {{ background: #{F.LEISE}; }}")
        self.rolle.setWidget(innen)
        self.rolle.viewport().setAutoFillBackground(False)
        self.rolle.verticalScrollBar().setSingleStep(24)
        self.rolle.setGeometry(x, 62, b - x - 12, h - 62 - 14)
        self.setFixedSize(b, h)
        self.destroyed.connect(_weg)                     # mit dem Hub-Fenster verschwunden (andere Größe, Sprache)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)

    def closeEvent(self, e) -> None:
        ChangelogDialog.offen = None
        super().closeEvent(e)


def _weg() -> None:
    ChangelogDialog.offen = None


def zeigen(fenster, von: str = "") -> None:
    d = ChangelogDialog.offen
    if d is None:
        d = ChangelogDialog(fenster, von)
        d.show()
    d.raise_()
    d.activateWindow()
