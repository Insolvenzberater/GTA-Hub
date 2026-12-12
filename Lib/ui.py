"""Bausteine für die Oberfläche: Farben, Schriften, Text-Felder, Knöpfe, Listen, Meldungen.

Wie im alten Hub: Alles ist absolut positioniert, Knöpfe sind farbige Textflächen. Farben/Text
werden nur gesetzt, wenn sie sich ändern (kein Flackern).
Maßstab: Koordinaten und Schriftgrößen sind Entwurfs-Maße. Wer mit "with massstab(k):" baut, bekommt
alles k-mal so groß (Hub-Fenster + seine Dialoge); Overlays und Meldungen bauen mit 1.
"""
from contextlib import contextmanager

from PySide6.QtCore import QRegularExpression, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QFontMetrics, QPalette, QRegularExpressionValidator, QTextOption
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QProgressBar, QTreeWidget, QTreeWidgetItem, QWidget)

from . import winapi


class F:
    BG = "18181B"
    BG2 = "1F1F23"
    AKTIV = "2E2E36"
    LINIE = "27272A"
    TEXT = "E4E4E7"
    GEDIMMT = "8A8A93"
    LEISE = "71717A"
    AUS = "52525B"
    GRUEN = "4ADE80"
    GELB = "FBBF24"
    ROT = "F87171"
    GRAU = "A1A1AA"
    BTN_START = "15803D"
    BTN_STOPP = "7F1D1D"
    BTN_NORM = "3F3F46"
    BLAU, BLAU_BG, BLAU_HELL = "60A5FA", "1E3A5F", "BFDBFE"
    VIOLETT, VIOLETT_BG, VIOLETT_HELL = "A78BFA", "33295A", "DDD6FE"
    ORANGE, ORANGE_BG, ORANGE_HELL = "FB923C", "4A2A12", "FED7AA"
    BTN_BLAU = "1D4ED8"
    WEISS = "FFFFFF"


MASS = 1.0          # gilt für Bausteine, die gerade gebaut werden


@contextmanager
def massstab(k: float):
    global MASS
    alt, MASS = MASS, k
    try:
        yield
    finally:
        MASS = alt


def m(v) -> int:
    """Entwurfs-Maß -> Bildschirm-Pixel (im aktuellen Maßstab)."""
    return int(round(v * MASS))


def _geo(widget, x, y, w, h, k) -> None:
    widget.setGeometry(int(round(x * k)), int(round(y * k)), max(1, int(round(w * k))), max(1, int(round(h * k))))


GEWICHT = {400: QFont.Weight.Normal, 600: QFont.Weight.DemiBold, 700: QFont.Weight.Bold, 800: QFont.Weight.ExtraBold}


def schrift(groesse: float, gewicht: int = 400, familie: str = "Segoe UI") -> QFont:
    f = QFont(familie)
    f.setPointSizeF(groesse)
    f.setWeight(GEWICHT.get(gewicht, QFont.Weight.Normal))
    return f


def zeilenhoehe(f: QFont) -> int:
    return QFontMetrics(f).height()


GRUND_STIL = f"""
QWidget {{ color: #{F.TEXT}; }}
QLineEdit, QPlainTextEdit {{ background: #{F.BG2}; color: #{F.TEXT}; border: none; selection-background-color: #{F.BTN_NORM}; }}
QTreeWidget {{ background: #{F.BG2}; color: #{F.TEXT}; border: none; outline: none; }}
QTreeWidget::item {{ padding: 2px 0; }}
QTreeWidget::item:selected {{ background: #{F.AKTIV}; color: #{F.TEXT}; }}
QHeaderView::section {{ background: #{F.BG}; color: #{F.GEDIMMT}; border: none; border-right: 1px solid #{F.LINIE};
    padding: 3px 6px; }}
QScrollBar:vertical {{ background: #{F.BG2}; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #{F.BTN_NORM}; min-height: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar:horizontal {{ background: #{F.BG2}; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: #{F.BTN_NORM}; min-width: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QMenu {{ background: #{F.BG2}; color: #{F.TEXT}; border: 1px solid #{F.BTN_NORM}; padding: 4px; }}
QMenu::item {{ padding: 5px 24px 5px 14px; }}
QMenu::item:selected {{ background: #{F.AKTIV}; }}
QMenu::separator {{ height: 1px; background: #{F.LINIE}; margin: 4px 8px; }}
QMessageBox {{ background: #{F.BG}; }}
QMessageBox QLabel {{ color: #{F.TEXT}; }}
QPushButton {{ background: #{F.BTN_NORM}; color: #{F.TEXT}; border: none; padding: 6px 18px; min-width: 70px; }}
QPushButton:default {{ background: #{F.BTN_START}; color: #FFFFFF; }}
QPushButton:hover {{ background: #{F.AKTIV}; }}
QToolTip {{ background: #{F.BG2}; color: #{F.TEXT}; border: 1px solid #{F.BTN_NORM}; }}
"""


class Text(QLabel):
    """Wie ein AutoHotkey-Text-Control (auch als Knopf). h=None -> eine Zeile hoch."""
    geklickt = Signal()

    def __init__(self, eltern: QWidget, x, y, w, h, text="", groesse=9, gewicht=400, fg=F.TEXT, bg=None,
                 ausrichtung="links", mitte=False, umbruch=False, familie="Segoe UI", kuerzen=False):
        super().__init__(eltern)
        self._k = k = MASS
        self.setFont(schrift(groesse * k, gewicht, familie))
        if h is None:
            h = zeilenhoehe(self.font()) / k
        _geo(self, x, y, w, h, k)
        a = {"links": Qt.AlignmentFlag.AlignLeft, "mitte": Qt.AlignmentFlag.AlignHCenter,
             "rechts": Qt.AlignmentFlag.AlignRight}[ausrichtung]
        a |= Qt.AlignmentFlag.AlignVCenter if mitte else Qt.AlignmentFlag.AlignTop
        self.setAlignment(a)
        self.setWordWrap(umbruch)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._kuerzen = kuerzen
        self._roh = ""
        self._farbe = None
        self.farbe(fg, bg)
        self.setzen(text)

    def farbe(self, fg, bg=None) -> None:
        key = (fg, bg)
        if key == self._farbe:
            return
        self._farbe = key
        self.setStyleSheet(f"color: #{fg};" + (f" background: #{bg};" if bg else " background: transparent;"))

    def setzen(self, text: str) -> None:
        if text == self._roh:
            return
        self._roh = text
        if self._kuerzen:
            text = QFontMetrics(self.font()).elidedText(text, Qt.TextElideMode.ElideRight, self.width())
        self.setText(text)

    def wert(self) -> str:
        return self._roh

    def hoehe(self) -> int:
        """Höhe in Entwurfs-Maß (zum Weiterrechnen beim Bauen)."""
        return int(round(self.height() / self._k))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()
        super().mousePressEvent(e)


class Balken(QProgressBar):
    """Dünner Fortschrittsbalken (0–100)."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        _geo(self, x, y, w, h, MASS)
        self.setRange(0, 100)
        self.setTextVisible(False)
        self._farbe = None
        self.farbe(F.AUS)

    def farbe(self, fg) -> None:
        if fg == self._farbe:
            return
        self._farbe = fg
        self.setStyleSheet(f"QProgressBar {{ background: #{F.LINIE}; border: none; }}"
                           f"QProgressBar::chunk {{ background: #{fg}; }}")

    def wert(self, v: int) -> None:
        if self.value() != v:
            self.setValue(int(v))


class Feld(QLineEdit):
    def __init__(self, eltern, x, y, w, h, groesse=10, nur_zahlen=False):
        super().__init__(eltern)
        _geo(self, x, y, w, h, MASS)
        self.setFont(schrift(groesse * MASS))
        self.setTextMargins(m(8), 0, m(8), 0)
        if nur_zahlen:
            self.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d*"), self))


class StringFeld(QPlainTextEdit):
    """FindText-String: Umbruch nach jedem Zeichen (nicht an Wortgrenzen)."""

    def __init__(self, eltern, x, y, w, h, nur_lesen=True, groesse=8):
        super().__init__(eltern)
        _geo(self, x, y, w, h, MASS)
        self.setFont(schrift(groesse * MASS, 400, "Consolas"))
        self.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self.setReadOnly(nur_lesen)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if nur_lesen
                                        else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setStyleSheet(f"QPlainTextEdit {{ background: #{F.BG2}; color: #{F.VIOLETT_HELL}; border: none; "
                           f"padding: {m(4)}px; }}")
        self._roh = None

    def setzen(self, text: str) -> None:
        if text != self._roh:
            self._roh = text
            self.setPlainText(text)


class Liste(QTreeWidget):
    """Wie eine ListView im Report-Modus."""

    def __init__(self, eltern, x, y, w, h, spalten, breiten):
        super().__init__(eltern)
        _geo(self, x, y, w, h, MASS)
        self.setFont(schrift(9 * MASS))
        self.setColumnCount(len(spalten))
        self.setHeaderLabels(spalten)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.header().setStretchLastSection(True)
        self.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for i, b in enumerate(breiten):
            self.setColumnWidth(i, m(b))

    def fuellen(self, zeilen) -> None:
        self.setUpdatesEnabled(False)
        self.clear()
        for z in zeilen:
            self.addTopLevelItem(QTreeWidgetItem([str(s) for s in z]))
        self.setUpdatesEnabled(True)

    def auswahl_text(self, spalte: int = 0) -> str:
        it = self.currentItem()
        return it.text(spalte) if it and it.isSelected() else ""


def dunkel(widget: QWidget, rund: bool = True) -> None:
    """Dunkle Titelleiste (und unter Windows 11 runde Ecken)."""
    try:
        winapi.dunkle_titelleiste(int(widget.winId()), rund)
    except Exception:
        pass


def frage(eltern, titel: str, text: str, warnung: bool = False, nein_vorwahl: bool = False) -> bool:
    box = QMessageBox(eltern)
    box.setWindowTitle(titel)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if warnung else QMessageBox.Icon.Question)
    ja = box.addButton("Ja" if _de() else "Yes", QMessageBox.ButtonRole.YesRole)
    nein = box.addButton("Nein" if _de() else "No", QMessageBox.ButtonRole.NoRole)
    box.setDefaultButton(nein if nein_vorwahl else ja)
    box.setEscapeButton(nein)
    dunkel(box)
    box.exec()
    return box.clickedButton() is ja


def auswahl(eltern, titel: str, text: str, knoepfe: list, warnung: bool = False) -> int:
    """Rückfrage mit mehreren Knöpfen -> Index des geklickten (Esc/Schließen = letzter Knopf)."""
    box = QMessageBox(eltern)
    box.setWindowTitle(titel)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if warnung else QMessageBox.Icon.Question)
    kn = [box.addButton(t, QMessageBox.ButtonRole.ActionRole) for t in knoepfe]
    box.setDefaultButton(kn[0])
    box.setEscapeButton(kn[-1])
    dunkel(box)
    box.exec()
    return kn.index(box.clickedButton()) if box.clickedButton() in kn else len(kn) - 1


def hinweis(eltern, titel: str, text: str, warnung: bool = False) -> None:
    box = QMessageBox(eltern)
    box.setWindowTitle(titel)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if warnung else QMessageBox.Icon.Information)
    box.addButton("OK", QMessageBox.ButtonRole.AcceptRole)
    dunkel(box)
    box.exec()


def _de() -> bool:
    from . import sprache
    return sprache.aktiv != "en"


class InfoTipp(QLabel):
    """Wie AutoHotkeys ToolTip: kurzer Hinweis an der Maus, verschwindet nach ms."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.ToolTip | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFont(schrift(9))
        self.setStyleSheet(f"background: #{F.BG2}; color: #{F.TEXT}; border: 1px solid #{F.BTN_NORM}; padding: 5px 8px;")
        self.setTextFormat(Qt.TextFormat.PlainText)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def zeigen(self, text: str, ms: int = 2000) -> None:
        self.setText(text)
        self.adjustSize()
        p = QCursor.pos()
        self.move(p.x() + 16, p.y() + 16)
        self.show()
        self.raise_()
        self._timer.start(max(100, int(ms)))


def palette_dunkel(app) -> None:
    pal = QPalette()
    for rolle, farbe in ((QPalette.ColorRole.Window, F.BG), (QPalette.ColorRole.WindowText, F.TEXT),
                         (QPalette.ColorRole.Base, F.BG2), (QPalette.ColorRole.Text, F.TEXT),
                         (QPalette.ColorRole.Button, F.BTN_NORM), (QPalette.ColorRole.ButtonText, F.TEXT),
                         (QPalette.ColorRole.Highlight, F.AKTIV), (QPalette.ColorRole.HighlightedText, F.TEXT),
                         (QPalette.ColorRole.ToolTipBase, F.BG2), (QPalette.ColorRole.ToolTipText, F.TEXT)):
        pal.setColor(rolle, QColor("#" + farbe))
    app.setPalette(pal)
    app.setStyleSheet(GRUND_STIL)
