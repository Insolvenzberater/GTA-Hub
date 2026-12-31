"""Bausteine für die Oberfläche: Farben, Schriften, Text-Felder, Knöpfe, Listen, Meldungen.

Wie im alten Hub: Alles ist absolut positioniert (Fenster 860 x 620), Knöpfe sind farbige
Textflächen. Farben/Text werden nur gesetzt, wenn sie sich ändern (kein Flackern).
"""
from PySide6.QtCore import QRectF, QRegularExpression, Qt, QTimer, Signal
from PySide6.QtGui import (QColor, QCursor, QFont, QFontMetrics, QPainter, QPalette, QPen, QRegularExpressionValidator,
                           QTextOption)
from PySide6.QtWidgets import (QAbstractItemView, QHeaderView, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
                               QProgressBar, QTreeWidget, QTreeWidgetItem, QWidget)

from . import winapi


def _ue(text: str) -> str:
    from .language import ue                 # spät: sprache lädt ui nicht mit
    return ue(text)


class F:
    BG = "0C0F13"
    BG2 = "161A21"
    AKTIV = "2A303B"
    LINIE = "1D222B"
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
    BTN_NORM = "39404D"
    BLAU, BLAU_BG, BLAU_HELL = "60A5FA", "1E3A5F", "BFDBFE"
    VIOLETT, VIOLETT_BG, VIOLETT_HELL = "A78BFA", "33295A", "DDD6FE"
    ORANGE, ORANGE_BG, ORANGE_HELL = "FB923C", "4A2A12", "FED7AA"
    BTN_BLAU = "1D4ED8"
    GRUEN_BG, ROT_BG = "1A3324", "3B1D21"     # dezent hinterlegt (Seite Wartezeiten)
    TUERKIS, TUERKIS_BG = "22D3EE", "0F2A31"  # feste Systemzeiten (Seite Wartezeiten)
    WEISS = "FFFFFF"


def _akzent() -> str:
    """1.1.8: Farbwelt der Karten (hub.ini [Hub] Akzent): nacht (Standard seit 1.1.11: Nachtgrün, OLED-Schwarz), blau."""
    import os
    w = os.environ.get("HUB_THEMA", "")
    if not w:
        try:
            from . import ini, paths
            w = ini.lesen(paths.daten("hub.ini"), "Hub", "Akzent", "nacht")
        except Exception:
            w = "nacht"
    return w if w in ("blau", "gruen", "nacht") else "nacht"


AKZENT_WAHL = _akzent()
if AKZENT_WAHL == "nacht":                     # Nachtgrün: neutrales Tiefschwarz mit Grünstich statt Blaustich
    F.BG, F.BG2, F.LINIE, F.AKTIV = "000306", "02100F", "0A2124", "08302C"   # 1.1.26: Petrol-Schwarz
    F.BTN_NORM = "1C2726"
    # 1.1.14: Akzente auf Nachtgrün statt Hellblau/Türkis/Braun (Warnfarben Orange/Rot/Gelb bleiben)
    F.TUERKIS, F.TUERKIS_BG = "15EBC6", "05312C"
    F.BLAU, F.BLAU_BG, F.BLAU_HELL = "4FD8BC", "085248", "A8EEE2"
    F.BTN_BLAU = "0D8D6E"
    F.ORANGE_BG, F.ORANGE_HELL = "085248", "A8EEE2"
    F.GEDIMMT, F.LEISE, F.AUS = "8AA5A0", "6A8580", "47605C"
    F.TEXT = "E4EFEC"
elif AKZENT_WAHL == "blau":                    # 1.1.29: Blau wie die Töne-Karte – tiefes Nachtblau, Türkis -> Blau
    F.BG, F.BG2, F.LINIE, F.AKTIV = "05070C", "0B0F18", "151C2A", "18233A"
    F.BTN_NORM = "22262E"   # wenig Sättigung: neutrale Knöpfe bleiben schwarz statt „gewählt“
    F.TUERKIS, F.TUERKIS_BG = "22D3EE", "0B2A3A"
    F.BLAU, F.BLAU_BG, F.BLAU_HELL = "60A5FA", "112A4E", "BAE6FD"
    F.BTN_BLAU = "1D4ED8"
    F.ORANGE_BG, F.ORANGE_HELL = "112A4E", "BAE6FD"      # gewählte Felder blau statt braun
    F.GEDIMMT, F.LEISE, F.AUS = "8C96A8", "6B7589", "485164"
    F.TEXT = "E5E9F1"

MODERN = AKZENT_WAHL in ("nacht", "blau")     # 1.1.29: beide aktuellen Themen teilen Aufbau und Stil, nur die Farben


class A:
    """1.1.29: Akzentfarben der modernen Themen. nacht = Petrol-Smaragd, blau = Türkis -> Blau (wie die Töne-Karte)."""
    if AKZENT_WAHL == "blau":
        H1, H2 = "22D3EE", "3B82F6"                       # hell / zweite Farbe (Verläufe, Abzeichen, Ringe)
        RGB = (34, 211, 238)                              # H1 als Zahlen (feine Ränder, Hover-Hauch)
        TEXT_HELL = "BAE6FD"                              # Schrift auf gewählten/edlen Knöpfen
        WAHL, WAHL_H = ((13, 38, 72), (5, 14, 32)), ((18, 50, 92), (8, 20, 44))     # Füllung gewählter Knöpfe
        OLED, OLED_H = (2, 5, 10), (8, 16, 32)                                       # neutrale Knöpfe
        CHAT = ((8, 17, 32), (1, 3, 8))                                              # Chat-Fläche im Hub
        HINWEIS = ((14, 24, 42), (4, 7, 14))                                         # Hover-Hinweise
        BALKEN = "stop:0 #22D3EE, stop:0.5 #38BDF8, stop:1 #3B82F6"
    else:
        H1, H2 = "6EE7A0", "22D3EE"                       # 1.1.34: Mint -> Türkis wie Logo und Konto-Karte
        RGB = (72, 221, 199)
        TEXT_HELL = "B4F5DC"
        WAHL, WAHL_H = ((5, 49, 44), (2, 22, 24)), ((8, 62, 56), (3, 30, 30))
        OLED, OLED_H = (1, 6, 8), (4, 24, 24)
        CHAT = ((4, 22, 21), (0, 3, 5))
        HINWEIS = ((6, 34, 32), (1, 8, 10))
        BALKEN = "stop:0 #6EE7A0, stop:1 #22D3EE"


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
QLineEdit {{ background: #1E2128; color: #{F.TEXT}; border: 1px solid #33363F; border-radius: 9px; padding: 0 4px;
    selection-background-color: #0E5566; }}
QLineEdit:hover {{ border: 1px solid #3F6F86; }}
QLineEdit:focus {{ border: 1px solid #{F.TUERKIS}; background: #18232A; }}
QPlainTextEdit {{ background: #{F.BG2}; color: #{F.TEXT}; border: none; selection-background-color: #{F.BTN_NORM}; }}
QTreeWidget {{ background: #191B21; color: #{F.TEXT}; border: 1px solid #262931; border-radius: 12px; outline: none; }}
QTreeWidget::item {{ padding: 2px 0; }}
QTreeWidget::item:selected {{ background: #{F.AKTIV}; color: #{F.TEXT}; }}
QHeaderView::section {{ background: #{F.BG}; color: #{F.GEDIMMT}; border: none; border-right: 1px solid #{F.LINIE};
    padding: 3px 6px; }}
QScrollBar:vertical {{ background: #{F.BG2}; width: 12px; margin: 0; }}
QScrollBar::handle:vertical {{ background: #{F.BTN_NORM}; min-height: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar:horizontal {{ background: #{F.BG2}; height: 12px; margin: 0; }}
QScrollBar::handle:horizontal {{ background: #{F.BTN_NORM}; min-width: 24px; border-radius: 4px; margin: 2px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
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
NACHT_ERSATZ = (("#1E2128", "#030605"), ("#33363F", "#18261F"), ("#3F6F86", "#2F6B52"), ("#18232A", "#04100B"),
                ("#191B21", "#030605"), ("#262931", "#16221D"))
BLAU_ERSATZ = (("#1E2128", "#04060B"), ("#33363F", "#1A2335"), ("#3F6F86", "#2F5C8A"), ("#18232A", "#060B16"),
               ("#191B21", "#04060B"), ("#262931", "#182030"))


def nacht_stil(stil: str) -> str:
    """OLED-Nachtgrün: graue Felder in Stilvorlagen schwarz, Rahmen mit Hauch Grün (sonst unverändert)."""
    if MODERN:
        for _alt, _neu in (NACHT_ERSATZ if AKZENT_WAHL == "nacht" else BLAU_ERSATZ):
            stil = stil.replace(_alt, _neu)
    return stil


GRUND_STIL = nacht_stil(GRUND_STIL)
GRUND_STIL += ("QLineEdit:disabled { color: #3E4844; background: #050807; border: 1px dashed rgba(255, 255, 255, 30); }"
               if AKZENT_WAHL == "nacht" else
               "QLineEdit:disabled { color: #414A5C; background: #05070C; border: 1px dashed rgba(255, 255, 255, 30); }"
               if AKZENT_WAHL == "blau" else
               "QLineEdit:disabled { color: #4A515C; background: #15181E; border: 1px dashed rgba(255, 255, 255, 30); }")


def chat_hintergrund() -> str:
    """1.1.12: Fläche des Crew-Chats im Hub – bei Nachtgrün fast schwarz mit sanftem Verlauf und feinem Rand."""
    if MODERN:
        r, g, b = A.RGB
        return f"background: transparent; border: 1.5px solid rgba({r}, {g}, {b}, 140); border-radius: 14px;"
    return f"background: #{F.BG2}; border: none; border-radius: 6px;"


class Text(QLabel):
    """Wie ein AutoHotkey-Text-Control (auch als Knopf). h=None -> eine Zeile hoch."""
    geklickt = Signal()

    def __init__(self, eltern: QWidget, x, y, w, h, text="", groesse=9, gewicht=400, fg=F.TEXT, bg=None,
                 ausrichtung="links", mitte=False, umbruch=False, familie="Segoe UI", kuerzen=False):
        super().__init__(eltern)
        self.setFont(schrift(groesse, gewicht, familie))
        if h is None:
            h = zeilenhoehe(self.font())
        self.setGeometry(int(x), int(y), int(w), int(h))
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

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()
        super().mousePressEvent(e)


class Balken(QProgressBar):
    """Dünner Fortschrittsbalken (0–100)."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setRange(0, 10000)                  # 0,01 %-Schritte: flüssig (Cashflow nach Zeit)
        self.setTextVisible(False)
        self._farbe = None
        self.farbe(F.AUS)

    def farbe(self, fg) -> None:
        if fg == self._farbe:
            return
        self._farbe = fg
        self.setStyleSheet(f"QProgressBar {{ background: #{F.LINIE}; border: none; }}"
                           f"QProgressBar::chunk {{ background: #{fg}; }}")

    def wert(self, v: float) -> None:
        """v in Prozent (0–100, auch mit Nachkommastellen)."""
        v = int(round(max(0.0, min(100.0, v)) * 100))
        if self.value() != v:
            self.setValue(v)


class Feld(QLineEdit):
    def __init__(self, eltern, x, y, w, h, groesse=10, nur_zahlen=False):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setFont(schrift(groesse))
        self.setTextMargins(8, 0, 8, 0)
        if nur_zahlen:
            self.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d*"), self))


class StringFeld(QPlainTextEdit):
    """FindText-String: Umbruch nach jedem Zeichen (nicht an Wortgrenzen)."""

    def __init__(self, eltern, x, y, w, h, nur_lesen=True, groesse=8):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setFont(schrift(groesse, 400, "Consolas"))
        self.setWordWrapMode(QTextOption.WrapMode.WrapAnywhere)
        self.setReadOnly(nur_lesen)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff if nur_lesen
                                        else Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setStyleSheet(f"QPlainTextEdit {{ background: #{F.BG2}; color: #{F.VIOLETT_HELL}; border: none; "
                           f"padding: 4px; }}")
        self._roh = None

    def setzen(self, text: str) -> None:
        if text != self._roh:
            self._roh = text
            self.setPlainText(text)


class Liste(QTreeWidget):
    """Wie eine ListView im Report-Modus."""

    def __init__(self, eltern, x, y, w, h, spalten, breiten):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setFont(schrift(9))
        self.setColumnCount(len(spalten))
        self.setHeaderLabels(spalten)
        self.setRootIsDecorated(False)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.header().setStretchLastSection(True)
        self.header().setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for i, b in enumerate(breiten):
            self.setColumnWidth(i, b)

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


def _bildschirm_von(hwnd):
    """QScreen, auf dem das Fenster liegt (Qt-Bildschirme beginnen an derselben Ecke wie die von Windows)."""
    m = winapi.monitor_von(hwnd)
    if not m:
        return None
    from PySide6.QtCore import QPoint
    from PySide6.QtWidgets import QApplication
    for s in QApplication.screens():
        if (s.geometry().x(), s.geometry().y()) == (m[0], m[1]):
            return s
    return QApplication.screenAt(QPoint(m[0] + m[2] // 2, m[1] + m[3] // 2))


def _mittig(box, bildschirm) -> None:
    g = bildschirm.availableGeometry()
    box.move(g.x() + (g.width() - box.width()) // 2, g.y() + (g.height() - box.height()) // 2)


def auswahl(eltern, titel: str, text: str, knoepfe: list, warnung: bool = False, vorwahl: int = 0,
            oben: bool = False, auf_fenster: int = 0) -> int:
    """Rückfrage mit mehreren Knöpfen -> Index des geklickten (Esc/Schließen = letzter Knopf).
    oben: immer im Vordergrund und nach vorne geholt (z. B. über GTA nach einer Taste im Spiel).
    auf_fenster: mittig auf dem Monitor dieses Fensters (z. B. dem von GTA)."""
    box = QMessageBox(eltern)
    box.setWindowTitle(titel)
    box.setText(text)
    box.setIcon(QMessageBox.Icon.Warning if warnung else QMessageBox.Icon.Question)
    kn = [box.addButton(t, QMessageBox.ButtonRole.ActionRole) for t in knoepfe]
    box.setDefaultButton(kn[vorwahl])
    box.setEscapeButton(kn[-1])
    dunkel(box)
    bs = _bildschirm_von(auf_fenster) if auf_fenster else None
    if bs:
        box.adjustSize()
        _mittig(box, bs)                               # gleich dort aufgehen, nicht erst springen
        QTimer.singleShot(0, lambda: _mittig(box, bs))  # echte Größe steht erst nach dem Anzeigen fest
    if oben:
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        QTimer.singleShot(60, lambda: winapi.aktivieren(int(box.winId())))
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
    from . import language
    return language.aktiv != "en"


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


class MonitorAnsicht(QWidget):
    """Deine Monitore verkleinert nebeneinander + ein Rechteck in der Größe des GTA-Fensters, das man
    mit der Maus auf jeden Monitor ziehen kann (Einstellungen -> Hub, Wunsch 12.12.). Rastet an Monitor-
    kanten ein. Beim Loslassen: verschoben(x, y) in echten Bildschirm-Koordinaten."""
    verschoben = Signal(int, int)
    RAND, RAST = 10, 14                       # px Abstand ringsum / Einrasten (in der Ansicht)

    def __init__(self, eltern: QWidget, x, y, w, h, fb: int, fh: int):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setMouseTracking(True)
        self.fb, self.fh = fb, fh
        self.mons, self.pos = [], None
        self._greif = None
        self.setCursor(Qt.CursorShape.ArrowCursor)

    def setzen(self, mons: list, pos) -> None:
        self.mons, self.pos = list(mons), pos
        self.update()

    # --- Umrechnung echt <-> Ansicht ---
    def _rahmen(self):
        if not self.mons:
            return 0, 0, 1, 1
        x0 = min(m[0] for m in self.mons); y0 = min(m[1] for m in self.mons)
        x1 = max(m[0] + m[2] for m in self.mons); y1 = max(m[1] + m[3] for m in self.mons)
        return x0, y0, x1, y1

    def _mass(self):
        x0, y0, x1, y1 = self._rahmen()
        f = min((self.width() - 2 * self.RAND) / max(1, x1 - x0), (self.height() - 2 * self.RAND) / max(1, y1 - y0))
        ox = (self.width() - (x1 - x0) * f) / 2 - x0 * f
        oy = (self.height() - (y1 - y0) * f) / 2 - y0 * f
        return f, ox, oy

    def _fenster_rechteck(self):
        if not self.pos:
            return None
        f, ox, oy = self._mass()
        return QRectF(ox + self.pos[0] * f, oy + self.pos[1] * f, self.fb * f, self.fh * f)

    # --- Zeichnen ---
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        f, ox, oy = self._mass()
        for i, (x, y, w, h, haupt) in enumerate(self.mons, 1):
            r = QRectF(ox + x * f, oy + y * f, w * f, h * f).adjusted(1, 1, -1, -1)
            p.setPen(QPen(QColor("#" + (F.GRAU if haupt else F.AUS)), 1.5))
            p.setBrush(QColor("#" + F.BG2))
            p.drawRoundedRect(r, 6, 6)
            p.setPen(QColor("#" + F.LEISE))
            p.setFont(schrift(9, 700))
            p.drawText(r.adjusted(10, 8, -10, -8), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom,
                       f"{i}{'  · ' + _ue('Haupt') if haupt else ''}" + (f"\n{w} × {h}" if r.width() > 120 else ""))
        fr = self._fenster_rechteck()
        if fr:
            p.setPen(QPen(QColor("#" + F.BLAU), 2))
            p.setBrush(QColor("#" + F.BLAU_BG))
            p.drawRoundedRect(fr.adjusted(1, 1, -1, -1), 6, 6)     # 1.1.72: ohne Titelleiste, rund wie die Monitore
            p.setPen(QColor("#" + F.BLAU_HELL))
            p.setFont(schrift(8, 700))
            p.drawText(fr, Qt.AlignmentFlag.AlignCenter, "GTA\n1024 × 768")
        p.end()

    # --- Ziehen ---
    def mousePressEvent(self, e):
        fr = self._fenster_rechteck()
        if e.button() == Qt.MouseButton.LeftButton and fr and fr.contains(e.position()):
            self._greif = (e.position().x() - fr.x(), e.position().y() - fr.y())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        fr = self._fenster_rechteck()
        if self._greif is None:
            self.setCursor(Qt.CursorShape.OpenHandCursor if fr and fr.contains(e.position())
                           else Qt.CursorShape.ArrowCursor)
            return
        f, ox, oy = self._mass()
        x = (e.position().x() - self._greif[0] - ox) / f
        y = (e.position().y() - self._greif[1] - oy) / f
        self.pos = self._einrasten(x, y, self.RAST / f)
        self.update()

    def mouseReleaseEvent(self, e):
        if self._greif is not None:
            self._greif = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            if self.pos:
                self.verschoben.emit(int(self.pos[0]), int(self.pos[1]))

    def _einrasten(self, x: float, y: float, rast: float):
        """An Monitorkanten einrasten, im Gesamtbereich halten, linke obere Ecke auf einem Monitor."""
        xs = [m[0] for m in self.mons] + [m[0] + m[2] - self.fb for m in self.mons]
        ys = [m[1] for m in self.mons] + [m[1] + m[3] - self.fh for m in self.mons]
        bx = min(xs, key=lambda k: abs(k - x)); x = bx if abs(bx - x) <= rast else x
        by = min(ys, key=lambda k: abs(k - y)); y = by if abs(by - y) <= rast else y
        x0, y0, x1, y1 = self._rahmen()
        x = max(x0, min(x, x1 - self.fb)); y = max(y0, min(y, y1 - self.fh))
        x, y = round(x), round(y)
        if not any(m[0] <= x < m[0] + m[2] and m[1] <= y < m[1] + m[3] for m in self.mons):
            m = min(self.mons, key=lambda m: abs(m[0] + m[2] / 2 - x) + abs(m[1] + m[3] / 2 - y))
            x = max(m[0], min(x, m[0] + m[2] - 1)); y = max(m[1], min(y, m[1] + m[3] - 1))
        return x, y


def sicherung_frage(eltern, ordner: str, text: str) -> str:
    """Vor dem Zurückholen fragen -> Pfad der Sicherung, "" = nein. Liegen mehrere PCs im Ordner, wählt man einen aus."""
    from Lib import backup
    from Lib.language import ue
    da = backup.quellen(ordner)
    if len(da) < 2:
        return (da[0][1] if da else ordner) if frage(eltern, "GTA Hub", text) else ""
    n = auswahl(eltern, "GTA Hub", text + "\n\n" + ue("In dem Ordner liegen mehrere PCs. Von welchem?"),
                [name or ue("Ältere Sicherung") for name, _d in da] + [ue("Abbrechen")])
    return da[n][1] if n < len(da) else ""
