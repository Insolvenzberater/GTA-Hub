"""Das Hub-Fenster, das Mini-Overlay und das Tray-Symbol.

Aufbau wie im alten Hub, Größe wählbar (860 x 620, 1600 x 900, 1920 x 1080 – siehe GROESSEN): links Steam-Konto und
Navigation, rechts die Seiten (Cashflow, Arena-Grind, Makros, Anti-Save, Konten, Einstellungen). Alle 500 ms wird die Anzeige aus dem
Zustand der Module neu gesetzt. Die Module laufen in eigenen Threads und hängen nicht am
Fenster – Sprachwechsel baut das Fenster einfach neu.
"""
import collections
import os
import threading
import time

from PySide6.QtCore import QEvent, QObject, QPoint, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QFontMetricsF, QIcon, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import QApplication, QFileDialog, QInputDialog, QLineEdit, QMenu, QSystemTrayIcon, QWidget

from Module import (antisave, arenagrind, arenawar, cars, menulists, bot, cashflow, crew, extensions, gtasettings, gtawindow, gtastart, jobwarp,
                    teleport, gtasound, channel, webmap, accounts, macros, nightmode, webchannel)
from . import (background, changelog, controller, gta, gtastate, hubkeys, ini, sounds, paths, backup, signals, language, steamhold, timings,
               unlock, update, winapi, clock)
from . import layout
from .layout import AKZENT, GROESSEN, MIN_B, MIN_H, TB, Seite, groesse_passt, groesse_text, je
from .version import VERSION
from .chatoverlay import CommendMeldung, InfoMeldung, KartenGriff, KartenHalter, ChatEingabe, ChatOverlay, KartenLeiste, Minimap
from .gtakeyboard import grund, hoch
from .transition import Uebergang, aufnehmen
from . import ocr, ocrsetup
from .heistpage import HeistSeite
from .overlaypage import OverlaySeite
from .notifypage import BenachrichtigungsSeite
from .accountspage import KontenSeite
from .scriptspage import SkriptSeite
from .settingspage import EinstellungsSeite, IndexSeite
from .stepeditor import SchrittEditor, dropdown_zeigen, dropdown_zu_gerade
from .sidebar import ChatTonKnopf, PadKnopf, UpdateStreifen, VersionsPlakette
from .dialogs import HintergrundDialog, PlatzDialog, SpielerDialog
from .carspage import AutosSeite
from .arenapage import ArenaSeite
from .ingamepanel import OrtTafel
from .hubkeys import mit_tasten
from .log import protokoll
from .language import ue
from .danger import SkripteDialog
from .cards import (Auswahlknopf, CloudKachel, Griff, HubBanner, Karte, Kachel, Knopf, Navigation, ProfilKarte, ReiterFeld, Schalter, Taste,
                    Titelleiste, beschriften)
from .startparts import Ablauf, Chip, Gruppe, Klein, NachtChip
from .ui import A, MODERN
from .ui import F, AKZENT_WAHL, Balken, Feld, Liste, Text, auswahl, dunkel, hinweis, frage, schrift, sicherung_frage

# Die Maße aus layout.py, hier unter kurzem Namen; _masse_holen setzt sie
GROESSE = BREITE = HOEHE = CX = CW = SP = GW = X1 = X2 = X3 = HALB = XH = BY = OBEN = None


def _masse_holen() -> None:
    globals().update({n: getattr(layout, n) for n in ("GROESSE", "BREITE", "HOEHE", "CX", "CW", "SP", "GW", "X1", "X2", "X3", "HALB", "XH", "BY", "OBEN")})


def masse_setzen(name: str, masse: tuple = None) -> None:
    layout.masse_setzen(name, masse)
    _masse_holen()


def groesse_laden() -> None:
    layout.groesse_laden()
    _masse_holen()


masse_setzen("mittel")


UPDATE_ERSTE = 2            # s nach dem Start: erste Suche (bis 1.1.69: 30 – so lange stand „prüft …“ da)
NEUSTART_NOCHMAL = 20       # s: läuft der alte Hub nach einem Update dann noch, versucht er den Neustart wieder
NEUSTART_MAX = 3            # danach nur noch per Klick
BALKEN_AUSLAUF = 1100       # ms: so lange darf der Ladebalken volllaufen, bevor der Hub neu startet
SUCHE_MIN = 0.9             # s: nach einem Klick dreht die Ladeschnecke mindestens so lange (sonst blitzt sie nur)
UPDATE_NOCHMAL = 3600       # s: danach jede Stunde (Wunsch 20.12., war 6 h) – GitHub erlaubt 60 Anfragen/h
UPDATE_FEHLER = 30 * 60     # s: nach einem Fehler (z. B. kein Internet) in 30 Minuten nochmal
UPDATE_REIN = 10 * 60       # s: 1.1.0 – beim Reintabben in den Hub höchstens so oft nachsehen

class Bote(QObject):
    """Von Hintergrund-Threads in den Oberflächen-Thread."""
    info = Signal(str, int)
    meldung = Signal(str, str)
    aktualisieren = Signal()
    umschalten = Signal()
    neu_laden = Signal()
    chat_neu = Signal()              # Kanal-Spiegel: neue Nachricht, das Overlay zeigt sie sofort
    chat_eingabe = Signal()          # T in GTA: Eingabe für den Crew-Kanal
    chat_rad = Signal(int)           # Mausrad bei offener Eingabe (vom Maus-Hook)
    antisave_frage = Signal()        # F9 bei Anti-Save an: GTA schließen?
    overlay_taste = Signal()         # F7 in GTA: Chat-Overlay ein/aus (Wunsch 18.12.)
    beitreten_taste = Signal()       # F10 in GTA: Crew-Lobby beitreten (Wunsch 18.12.)
    update_fertig = Signal()         # Update entpackt -> neu starten
    minimap_neu = Signal()           # 1.1.57: Minimap-Bild im Hintergrund gespeichert -> anzeigen
    neustart_ohne_update = Signal()  # Umschalt+F12: nachgesehen, kein Update -> normal neu starten
    commend_taste = Signal()         # F11 in GTA: Crew commenden (Wunsch 18.12.)
    jobwarp_taste = Signal()         # Ende in GTA: Job-Warp (Wunsch 01.01.)
    jobwarp_ergebnis = Signal(bool, str, str)
    teleport_ergebnis = Signal(bool, str, str)
    autos_ergebnis = Signal(bool, str)
    gta_zustand = Signal()           # 1.9.0: GTA ist jetzt woanders (Lib/gtastate.py)
    jobwarp_liste = Signal(str)      # Profil-Links eingefügt: Meldung
    cashflow_taste = Signal()        # F8 in GTA: Cashflow einmal einsammeln (Wunsch 20.12.)
    commend_ergebnis = Signal(bool, str, str)   # Commend fertig: (gesendet, Titel, Text) -> Ton + Karte über GTA
    beitreten_ergebnis = Signal(bool, str, str)  # 1.1.5: Beitreten fertig -> Ton + Karte über GTA
    standbild = Signal()             # 1.1.68: Standbild von Discord zeigen/wegnehmen – der Auftrag liegt in StandBild.auftraege
    platz_wartet = Signal()          # 1.1.103: Sitzung voll, Warteschlange abgelehnt -> Karte mit Ladeschnecke
    platz_frei = Signal()            # … Platz ist frei -> Ton + neuer Versuch
    controller_fertig = Signal(str)  # 1.5.4: Knopf „Controller aus“ ist durch
    einladung_fragen = Signal()      # 1.1.36: Beitreten per Knopf fand keine Einladung -> im Chat fragen?


def holen_zeiten(id_: str, satz: str) -> tuple:
    """Systemzeiten, mit denen GTA nach vorne geholt wird – je nach Bereich der Folge:
    (nach dem Aktivieren, nachdem es vorne ist, bis es Tasten nimmt)."""
    w = timings.wert
    if id_.startswith("cashflow."):
        return w("cashflow.sys_aktivieren", satz), w("cashflow.sys_fokus", satz), w("cashflow.fokus", satz)
    if id_.startswith("makro."):
        return w("makro.sys_aktivieren", timings.MAKRO_SATZ), 0, 0
    return w("fenster.sys_aktivieren", satz), w("fenster.sys_fokus", satz), w("fenster.sys_ankommen", satz)


class StandBild(QWidget):
    """1.1.68: Bild der Discord-App genau an ihrem Platz und in ihrer Ebene, solange sie dahinter unsichtbar den Kanal
    wechselt. Nimmt keinen Fokus und keine Klicks; nach STAND_MAX geht es auf jeden Fall wieder weg."""
    STAND_MAX = 25000

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowDoesNotAcceptFocus | Qt.WindowType.WindowTransparentForInput
                         | Qt.WindowType.NoDropShadowWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.bild = None
        self._uhr = QTimer(self)
        self._uhr.setSingleShot(True)
        self._uhr.timeout.connect(self._weg)
        # 1.1.69: Absturz beim zweiten F10. QTimer.singleShot(…, event.set) hält das Event nicht fest – räumte der wartende
        # Thread es im selben Moment weg, griff Qt auf freigegebenen Speicher zu. Darum: eigener Timer, eigene Methode,
        # und zwischen den Threads geht nur ein leeres Signal, nie ein Python-Objekt.
        self.auftraege = collections.deque()
        self._fertig = None
        self._da = QTimer(self)
        self._da.setSingleShot(True)
        self._da.timeout.connect(self._ist_da)

    def _ist_da(self) -> None:
        if self._fertig is not None:
            self._fertig.set()

    def paintEvent(self, _e) -> None:
        if self.bild is not None:
            QPainter(self).drawImage(self.rect(), self.bild)

    def _weg(self) -> None:
        self._uhr.stop()
        self._da.stop()
        self.hide()
        self.bild = None

    def auftrag(self) -> None:
        while self.auftraege:
            self._ausfuehren(self.auftraege.popleft())

    def _ausfuehren(self, was) -> None:
        if was is None:
            self._weg()
            return
        from PySide6.QtGui import QImage
        a, ueber, self._fertig = was
        self.bild = QImage(a.bgra.tobytes(), a.w, a.h, a.w * 4, QImage.Format.Format_RGB32).copy()
        h = int(self.winId())
        winapi.ecken_eckig(h)
        winapi.lage_setzen(h, a.x, a.y, a.w, a.h, ueber)     # erst an den Platz, dann zeigen – sonst blitzt es woanders auf
        self.show()
        winapi.lage_setzen(h, a.x, a.y, a.w, a.h, ueber)     # Bildpunkte, auch bei anderer Skalierung des Monitors
        self.repaint()
        self._uhr.start(self.STAND_MAX)
        self._da.start(50)                                   # drei Bilder später ist es sicher auf dem Schirm


def standbild_haken(standbild, wecken) -> tuple:
    """(zeigen, weg) für Module/crew.py – laufen im Beitreten-Thread, gezeichnet wird in der Oberfläche."""
    def zeigen(a, ueber) -> bool:
        fertig = threading.Event()
        standbild.auftraege.append((a, ueber, fertig))
        wecken()
        if fertig.wait(0.6):
            return True
        weg()                                    # Oberfläche hing: nicht nachträglich noch auftauchen lassen
        return False

    def weg() -> None:
        standbild.auftraege.append(None)
        wecken()
    return zeigen, weg


class EinrichtLeiste(QWidget):
    """1.1.67: schmale Leiste über dem Discord-Fenster beim Einrichten – sagt, was dran ist, und hat den zweiten Knopf
    („Diesen Kanal nehmen“). Läuft mit dem Fenster mit und nimmt ihm nie den Fokus (man tippt dort sein Passwort)."""
    B, H = 660, 58

    def __init__(self, hub, fertig):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedSize(self.B, self.H)
        self.fertig = fertig
        self.schritt = Text(self, 20, 9, 380, None, "", groesse=8, gewicht=700, fg=F.TUERKIS)
        self.text = Text(self, 20, 27, 380, None, "", groesse=10, gewicht=600, fg=F.TEXT, kuerzen=True)
        self.knopf = Knopf(self, 412, 11, 194, 36, "", groesse=10, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                           ausrichtung="mitte", mitte=True, kuerzen=True)
        self.knopf.geklickt.connect(self._nehmen)
        self.zu = Text(self, 614, 11, 32, 36, "✕", groesse=10, fg=F.GEDIMMT, ausrichtung="mitte", mitte=True)
        self.zu.geklickt.connect(lambda: channel.einrichten_abbrechen())
        self._ok = False
        self._uhr = QTimer(self)
        self._uhr.timeout.connect(self._takt)
        self._uhr.start(100)
        self._takt()

    def paintEvent(self, _e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, self.width(), 0)
        g.setColorAt(0, QColor("#6EE7A0"))
        g.setColorAt(1, QColor("#22D3EE"))
        p.setPen(QPen(g, 1.6))
        p.setBrush(QColor(f"#{F.BG}"))
        p.drawRoundedRect(QRectF(1, 1, self.width() - 2, self.height() - 2), 12, 12)

    def zeigen_schritt(self, e: dict) -> None:
        s = e["schritt"]
        self.schritt.setzen({1: ue("SCHRITT 1 VON 2"), 2: ue("SCHRITT 2 VON 2"), 3: ue("SCHRITT 2 VON 2")}.get(s, ue("CREW-CHAT EINRICHTEN")))
        self.text.setzen({1: ue("Bei Discord anmelden, am einfachsten per QR-Code"),
                          2: ue("Links Kanal, Gruppe oder Direktnachricht anklicken") if crew.link()
                          else ue("Links deinen Server und den Crew-Kanal anklicken"),
                          3: ue("Gefunden: {1}", ("" if crew.direkt(e["link"]) else "# ") + e["kanal"])}.get(s, ue("Discord lädt …")))
        self.knopf.setVisible(s == 3)
        if s == 3:
            self.knopf.setzen(ue("Diesen Chat nehmen") if crew.direkt(e["link"]) else ue("Diesen Kanal nehmen"))

    def _takt(self) -> None:
        e = dict(channel.einrichten)
        if self._ok or not e["an"]:
            self._uhr.stop()
            self.hide()
            self.deleteLater()
            self.fertig(self._ok)
            return
        self.zeigen_schritt(e)
        h = webchannel.fenster() if webchannel.gezeigt else 0
        r = winapi.fenster_rechteck(h) if h and not winapi.weg(h) else None
        if not r:
            self.hide()
            return
        if not self.isVisible():
            self.show()
        f = self.devicePixelRatioF()
        b, hh = round(self.B * f), round(self.H * f)
        x, y = r[0] + (r[2] - b) // 2, max(0, r[1] - hh - 6)
        if (x, y, b, hh) != winapi.fenster_rechteck(int(self.winId())):
            winapi.verschieben(int(self.winId()), x, y)

    def _nehmen(self) -> None:
        self._ok = channel.einrichten_nehmen()


# ==============================================================================
# HUB-FENSTER
# ==============================================================================

class HubHinweis(QWidget):
    """Wunsch 20.12.: Hinweise im Hub-Fenster statt am Mauszeiger – unten mittig eine kleine Glas-Karte mit
    Verlaufsrahmen (Stil der Commend-Meldung). Meldungen blenden ein und nach ms wieder aus; Hover-Texte der Knöpfe
    stehen dort, solange die Maus darauf ist (ruhiger, ohne Abzeichen)."""
    EIN, AUS = 160, 300

    def __init__(self, eltern: QWidget):
        super().__init__(eltern)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.text, self.hover, self._seit, self._stehen, self._a = "", False, 0.0, 2000, 0.0
        self._uhr = QTimer(self)
        self._uhr.timeout.connect(self._tick)
        self.hide()

    def zeigen(self, text: str, ms: int = 2000, hover: bool = False, oben: bool = False) -> None:
        if hover and self.isVisible() and not self.hover and self._a > 0.05:
            return                                       # eine Meldung läuft gerade – Hover-Text wartet
        self.text, self.hover = str(text), hover
        self._stehen = 10 ** 9 if hover else max(900, int(ms))
        f = schrift(9.5 if not hover else 9)
        fm = QFontMetricsF(f)
        self._font = f
        eltern = self.parentWidget()
        platz = int(eltern.width() * 0.78)
        r = fm.boundingRect(QRectF(0, 0, platz - 56, 400), int(Qt.TextFlag.TextWordWrap), self.text)
        b = int(min(platz, r.width() + (64 if not hover else 36)))
        h = int(r.height() + 22)
        self.setGeometry((eltern.width() - b) // 2, 16 if oben else eltern.height() - h - 16, b, h)
        if not self.isVisible() or self._a < 0.05:
            self._seit = clock.jetzt()
        else:
            self._seit = clock.jetzt() - self.EIN          # schon da: nur Text tauschen, nicht neu einblenden
        self.show()
        self.raise_()
        self._uhr.start(16)
        self.update()

    def weg(self) -> None:
        """Maus hat den Knopf verlassen: Hover-Text ausblenden."""
        if self.hover and self.isVisible():
            self._stehen = max(0, clock.jetzt() - self._seit - self.EIN)

    def _tick(self) -> None:
        t = clock.jetzt() - self._seit
        if t < self.EIN:
            a = 1 - (1 - t / self.EIN) ** 3
        elif t < self.EIN + self._stehen:
            a = 1.0
        elif t < self.EIN + self._stehen + self.AUS:
            a = 1 - (t - self.EIN - self._stehen) / self.AUS
        else:
            self._uhr.stop()
            self._a = 0.0
            self.hide()
            return
        self._a = a
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setOpacity(self._a)
        r = QRectF(1.5, 1.5, self.width() - 3, self.height() - 3)
        rund = min(12.0, r.height() / 2)
        g = QLinearGradient(0, r.top(), 0, r.bottom())
        nacht = MODERN                                   # 1.1.29: Farben des Themas (Nachtgrün oder Blau)
        g.setColorAt(0, QColor(*A.HINWEIS[0], 248) if nacht else QColor(32, 38, 49, 246))
        g.setColorAt(1, QColor(*A.HINWEIS[1], 250) if nacht else QColor(16, 19, 26, 248))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QBrush(g))
        p.drawRoundedRect(r, rund, rund)
        rg = QLinearGradient(r.left(), 0, r.right(), 0)
        a1, a2 = (230, 170) if not self.hover else (120, 80)
        c1, c2 = QColor("#" + (A.H1 if nacht else "22D3EE")), QColor("#" + (A.H2 if nacht else "3B82F6"))
        c1.setAlpha(a1)
        c2.setAlpha(a2)
        rg.setColorAt(0, c1)
        rg.setColorAt(1, c2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QBrush(rg), 1.6))
        p.drawRoundedRect(r, rund, rund)
        links = 14
        if not self.hover:                               # kleines „i“-Abzeichen
            d = 18
            k = QRectF(12, (self.height() - d) / 2, d, d)
            kg = QLinearGradient(k.topLeft(), k.bottomRight())
            kg.setColorAt(0, QColor("#" + (A.H1 if MODERN else "22D3EE")))
            kg.setColorAt(1, QColor("#" + (A.H2 if MODERN else "3B82F6")))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(kg))
            p.drawEllipse(k)
            p.setPen(QPen(QColor("#FFFFFF"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            cx, cy = k.center().x(), k.center().y()
            p.drawLine(QPointF(cx, cy - 0.5), QPointF(cx, cy + 4.5))
            p.drawPoint(QPointF(cx, cy - 4.5))
            links = 40
        p.setFont(self._font)
        p.setPen(QColor("#E6EBF1" if not self.hover else "#C9D1DB"))
        p.drawText(QRectF(links, 0, self.width() - links - 14, self.height()),
                   int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft) | int(Qt.TextFlag.TextWordWrap),
                   self.text)
        p.end()


class TippFilter(QObject):
    """Wunsch 20.12.: keine Texte am Mauszeiger – Hover-Texte (setToolTip) erscheinen unten im Hub-Fenster.
    1.6.11: Ein Klick neben ein Textfeld verlässt es, auch wenn dort nichts zum Anklicken ist."""

    def __init__(self, hub: "Hub"):
        super().__init__()
        self.hub = hub

    def eventFilter(self, obj, ev) -> bool:
        from PySide6.QtCore import QEvent
        typ = ev.type()
        if typ == QEvent.Type.ToolTip:
            try:
                text = obj.toolTip() if hasattr(obj, "toolTip") else ""
                f = getattr(self.hub, "fenster", None)
                if text and f is not None and isinstance(obj, QWidget) and obj.window() is f:
                    mitte = obj.mapTo(f, obj.rect().center()).y()
                    f.hinweis(text, hover=True, oben=mitte > f.height() * 0.7)   # nie über dem Knopf selbst
            except RuntimeError:
                pass
            return True                                  # nie das Windows-Tooltip an der Maus
        if typ == QEvent.Type.MouseButtonPress and isinstance(obj, QWidget):
            feld = QApplication.focusWidget()
            if isinstance(feld, QLineEdit) and obj is not feld and feld.window() is getattr(self.hub, "fenster", None) is obj.window():
                feld.clearFocus()
        if typ == QEvent.Type.Leave:
            f = getattr(self.hub, "fenster", None)
            if f is not None and isinstance(obj, QWidget) and obj.toolTip() and obj.window() is f:
                f.hinweis_weg()
        return False


class HubFenster(QWidget):
    def __init__(self, hub: "Hub", seite: str = ""):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowMinimizeButtonHint)
        self.hub = hub
        self.setWindowTitle("GTA Hub")
        self.setWindowIcon(hub.icon)
        winapi.logo_setzen(int(self.winId()), paths.ICON)     # Taskleiste: Logo statt Python-Symbol
        self.resize(BREITE, HOEHE + TB)                  # 1.1.0: frei ziehbar – baut sich beim Loslassen neu auf
        self.setMinimumSize(MIN_B, MIN_H + TB)
        self._rahmen_stil()
        self._groesse_uhr = QTimer(self)
        self._groesse_uhr.setSingleShot(True)
        self._groesse_uhr.setInterval(120)
        self._groesse_uhr.timeout.connect(self._groesse_fertig)
        self._hinweis = None
        self.setStyleSheet(f"HubFenster {{ background: #{F.BG}; }}")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.seite = ""
        self.seiten = {}
        self.nacht_felder = []           # (skript, was, Feld) – Nachtmodus auf Cashflow + Arena
        self.konto_runs = 0              # Cashflow-Runs des angemeldeten Kontos
        self._seitenleiste()
        self.ov = self.seiten["crew"] = OverlaySeite(self)
        self.seiten["toene"] = BenachrichtigungsSeite(self)
        self.sk = self.seiten["skripte"] = SkriptSeite(self)
        self.aw = self._im_feld("arena", ArenaSeite)
        self._seite_makros()
        self.au = self.seiten["autos"] = AutosSeite(self)
        self.seiten["heist"] = HeistSeite(self)
        self.seiten["konten"] = KontenSeite(self)
        es = self.seiten["einstellungen"] = EinstellungsSeite(self)
        self.gt = es.gt
        self.seiten["index"] = IndexSeite(self)
        self._seite_zeiten()
        self._titel_bauen()
        # Wunsch 14.12.: beim allerersten Start die Konten-Übersicht, danach die zuletzt offene Seite
        if not seite:
            seite = ini.lesen(paths.daten("hub.ini"), "Fenster", "Seite", "konten")
        seite = {"gtatasten": "einstellungen", "erweiterungen": "einstellungen", "debug": "makros"}.get(seite, seite)   # frühere Seiten
        self.seite_zeigen(seite if seite in self.seiten and self._frei(seite) else "konten")

    # --------------------------------------------------------------------------
    # SEITENLEISTE
    # --------------------------------------------------------------------------
    NAV = (("crew", "Overlay", "💬"), ("toene", "Benachrichtigungen", "🔔"), ("makros", "Hotkeys", "⌨️"), ("autos", "Autos", "🚗"), ("heist", "Heists", "💸"),
           ("skripte", "Skripte", "⚡"), None, ("einstellungen", "Einstellungen", "⚙️"))
    NAV_ZU = {"cashflow": "skripte", "arena": "skripte", "antisave": "heist", "bot": "skripte", "zeiten": "einstellungen", "index": "einstellungen"}   # Unterseiten -> Eintrag

    def _frei(self, seite: str) -> bool:
        """Gehört die Seite zu den Skripten, muss sie freigeschaltet sein (Lib\\unlock.py)."""
        return unlock.an() or self.NAV_ZU.get(seite, seite) != "skripte"

    def _rahmen_stil(self) -> None:
        """Ohne Windows-Rahmen: trotzdem Minimieren über die Taskleiste, Win+Pfeiltasten und runde Ecken (Win 11)."""
        try:
            import ctypes
            h = int(self.winId())
            u = ctypes.windll.user32
            st = u.GetWindowLongW(h, -16)
            u.SetWindowLongW(h, -16, st | 0x00020000 | 0x00010000)        # WS_MINIMIZEBOX | WS_MAXIMIZEBOX
            ctypes.windll.dwmapi.DwmSetWindowAttribute(h, 33, ctypes.byref(ctypes.c_int(2)), 4)
        except Exception:
            pass

    def _titel_bauen(self) -> None:
        """1.1.1: alles um die Titelleiste nach unten, oben — ▢ ✕ und links das Banner (ersetzt die Windows-Leiste)."""
        for w in self.findChildren(QWidget, "", Qt.FindChildOption.FindDirectChildrenOnly):
            w.move(w.x(), w.y() + TB)
        self.titelleiste = Titelleiste(self, TB)
        self.banner = HubBanner(self, 12, 10, 160, 52)    # 1.1.82: ragt aus der Titelleiste in die Seitenleiste
        self.griffe = [Griff(self, a) for a in ("l", "r", "o", "u", "lo", "ro", "lu", "ru")]
        Griff.legen(self.griffe, self.width(), self.height(), not self.isMaximized())

    def _seitenleiste(self) -> None:
        """1.1.0: Marke, Konto-Karte (Klick = Konten), Navigation, GTA-Karte, Version, kleine Schalter."""
        d = je(0, 12)
        ky = 40 + d                                        # darüber: HubBanner
        self.ko_box = ProfilKarte(self, 12, ky, 160, 60)          # 1.1.6: Profil als Hingucker
        self.ko_box.geklickt.connect(lambda: self.seite_zeigen("konten"))
        self.navi = Navigation(self, 12, ky + 72, 160, [(e[0], ue(e[1]), e[2]) if e else None for e in self.NAV
                                                          if not e or self._frei(e[0])],
                               je(31, 40))   # 1.1.31: Namen übersetzt (vorher stand „Autos“/„Skripte“ auch auf Englisch)
        self.navi.gewaehlt.connect(self.seite_zeigen)
        Text(self, 184, 0, 1, HOEHE, "", bg=F.LINIE)                    # Trennlinie

        # GTA: starten / schließen / Fenster-Modus – als eine Karte
        gy = HOEHE - 262
        self.gta_karte = Karte(self, 12, gy, 160, 172, rund=12)
        self.gta_karte.verlauf = True
        beschriften(self.gta_karte, 12, 9, 60, None, "GTA", groesse=7, gewicht=700, fg=F.LEISE)
        self.gta_status = beschriften(self.gta_karte, 60, 8, 88, None, "", groesse=8, gewicht=700, fg=F.LEISE,
                                      ausrichtung="rechts")
        kh, kx, kw, hw = 28, 24, 101, 65                   # 1.5.17: alle Reihen an denselben Kanten
        self.gta_an = Knopf(self, kx, gy + 30, kw, kh, ue("▶  Starten"), groesse=9, gewicht=700, fg=F.AUS, bg=F.BG2,
                            ausrichtung="mitte", mitte=True)
        self.gta_an.geklickt.connect(self.hub.gta_starten_klick)
        self.gta_min = Knopf(self, kx + kw + 6, gy + 30, 29, kh, "🗕", groesse=10, fg=F.AUS, bg=F.BG2,
                             ausrichtung="mitte", mitte=True)
        self.gta_min.setToolTip(ue("GTA minimieren"))
        self.gta_min.geklickt.connect(self.hub.gta_minimieren_klick)
        self.gta_zu = Knopf(self, kx, gy + 30 + kh + 6, hw, kh, ue("Schließen"), groesse=8.5, gewicht=700,
                            fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_zu.geklickt.connect(self.hub.gta_schliessen_klick)
        self.gta_ton = Knopf(self, kx + hw + 6, gy + 30 + kh + 6, 30, kh, "🔊", groesse=10, fg=F.GEDIMMT, bg=F.BG2,
                             ausrichtung="mitte", mitte=True)
        self.gta_ton.geklickt.connect(self.hub.gta_ton_klick)
        self.chat_ton = ChatTonKnopf(self, kx + kw + 6, gy + 30 + kh + 6, 29, kh, "💬", groesse=10, fg=F.GEDIMMT, bg=F.BG2,
                                     ausrichtung="mitte", mitte=True)
        self.chat_ton.geklickt.connect(self.hub.chat_ton_klick)
        yv = gy + 30 + 2 * (kh + 6)
        self.gta_voll = Knopf(self, kx, yv, hw, kh, ue("Vollbild"), groesse=9, gewicht=700, fg=F.AUS, bg=F.BG2,
                              ausrichtung="mitte", mitte=True)
        self.gta_voll.setToolTip(ue("GTA zurück ins randlose Vollbild mit 120 FPS"))
        self.gta_voll.geklickt.connect(lambda: self.hub.gta_modus_klick("vollbild"))
        self.gta_fen = Knopf(self, kx + hw + 6, yv, 136 - hw - 6, kh, ue("Fenster"), groesse=9, gewicht=700,
                             fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_fen.setToolTip(ue("GTA ins Fenster 1024×768 mit 60 FPS"))
        self.gta_fen.geklickt.connect(lambda: self.hub.gta_modus_klick("fenster"))
        self.pad_knopf = PadKnopf(self, kx, yv + kh + 6, 136, kh, "", groesse=8.5, gewicht=700, fg=F.AUS, bg=F.BG2,
                                  ausrichtung="mitte", mitte=True)
        self.pad_knopf.geklickt.connect(self.hub.controller_klick)
        self.pad_uhr = QTimer(self)                        # merkt schnell, wenn der Controller wieder an ist (kostet unter 1 ms)
        self.pad_uhr.timeout.connect(lambda: self.isVisible() and self.pad_nachsehen())
        self.pad_uhr.start(500)

        # Version: grün = aktuell, gelb = Update da. Klick öffnet das Versionsfenster (Lib/changelog.py)
        yv = HOEHE - 80
        self.version_plakette = VersionsPlakette(self, 12, yv, 124, 30)
        self.version_plakette.klick.connect(self.hub._was_ist_neu)
        self.cloud = CloudKachel(self, 142, yv, 30, 30)   # 1.1.6: Cloud-Sicherung als Kachel daneben
        self.cloud.geklickt.connect(self.hub.sicherung_zeigen)
        # 1.2.6 (Wunsch 24.12.): Ein Update bekommt seinen eigenen goldenen Knopf genau dort, wo sonst die Version steht
        self.update_streifen = UpdateStreifen(self, 12, yv, 124, 30)
        self.update_streifen.klick.connect(self.hub.update_klick)
        self.update_streifen.auf.connect(lambda v: self.version_plakette.setVisible(v < 0.5))
        self._suche_bis = 0.0                             # selbst geklickt: so lange dreht die Schnecke mindestens
        self._upd_anzeige = "aus"                         # letzter fertiger Stand (während „sucht“ stehen lassen)
        self.oben = Knopf(self, 12, yv + 37, 104, 26, "", groesse=8, gewicht=600, fg=F.GEDIMMT, bg=F.BG2,
                          ausrichtung="mitte", mitte=True)
        self.oben.geklickt.connect(self.oben_klick)
        self.sprache_knopf = Auswahlknopf(self, 122, yv + 37, 50, 26)
        self.sprache_knopf.geklickt.connect(self.sprache_menue)

    SPRACHEN = (("de", "Deutsch"), ("en", "English"))

    def sprache_menue(self) -> None:
        if dropdown_zu_gerade("sprache"):
            return
        m = QMenu(self)
        for k, n in self.SPRACHEN:
            a = m.addAction(f"{k.upper()}   {n}")
            a.setCheckable(True)
            a.setChecked(k == language.aktiv)
            a.triggered.connect(lambda _c=False, s=k: self.hub.sprache_wechseln(s))
        dropdown_zeigen("sprache", m, self.sprache_knopf, oben=True)

    def update_nachsehen(self) -> None:
        """1.1.73 (Wunsch 22.12.: „nur suchen, nicht in die Einstellungen wechseln“): nachsehen, Schnecke dreht, fertig."""
        if update.stand in ("sucht", "laedt", "fertig") or time.monotonic() < self._suche_bis:
            return
        self._suche_bis = time.monotonic() + SUCHE_MIN
        self.hub._update_suchen()
        self.version_plakette.setzen("sucht", update.neueste, ue("Sucht nach Updates …"))
        QTimer.singleShot(int(SUCHE_MIN * 1000) + 30, self.aktualisieren)

    def pad_nachsehen(self) -> None:
        if controller.laeuft:                            # schaltet gerade: stehen lassen, was der Klick gezeigt hat
            return
        da, weg = controller.stand()
        self.pad_zeigen("aus" if weg else "an" if da else "kein")

    def pad_zeigen(self, zustand: str) -> None:
        """Controller-Kachel: an · geht · kommt · aus (vom Hub abgeschaltet) · kein"""
        text, tipp = {
            "an": (ue("Verbunden"), ue("Alle angeschlossenen Controller ausschalten. Der virtuelle vom Hub (AFK) läuft weiter.")),
            "geht": (ue("Geht aus …"), ""),
            "kommt": (ue("Geht an …"), ""),
            "aus": (ue("Ausgeschaltet"), ue("Gleich geht er wieder mit seiner eigenen Taste an. Sofort einschalten: hier klicken") if controller.geht_aus()
                    else ue("Am Kabel: klicken oder neu einstecken schaltet ihn wieder ein")),
        }.get(zustand, (ue("Nicht verbunden"), ue("Gerade ist kein Controller an. Sobald du einen einschaltest, steht es hier.")))
        self.pad_knopf.zeigen(zustand, text)
        self.pad_knopf.farbe(F.TEXT, {"an": F.BLAU_BG, "kein": F.BG2}.get(zustand, F.BTN_NORM))    # an: wie „Vollbild“
        self.pad_knopf.setToolTip(tipp)

    def _update_streifen_setzen(self) -> None:
        st, h = update.stand, self.hub
        if st == "sucht":                                # während der Suche stehen lassen – sonst klappt er kurz zu
            st = self._upd_anzeige
        art, text, anteil, tipp = "", "", 0.0, ""
        if st == "neu" and not update.git_ordner():
            art, text = "gold", "↓  " + ue("Update {1}", update.neueste)
            tipp = ue("{1} installieren – der Hub startet dabei kurz neu, deine Einstellungen bleiben", update.neueste)
        elif st == "laedt":
            art, anteil = "laedt", update.fortschritt
        elif st == "fertig" and not h.neustart_versuche:
            art, anteil = "laedt", 1.0                   # Balken läuft noch voll, dann startet er neu
        elif st == "fertig":
            art, text = "gruen", ue("Startet neu …") if h.neustart_versuche < NEUSTART_MAX else ue("Klick: neu starten")
            tipp = ue("{1} ist installiert und läuft nach dem Neustart", update.neueste)
        elif st == "fehler" and update.fehler_bei == "laden":
            art, text = "rot", ue("Erneut versuchen")
            tipp = ue("Update fehlgeschlagen: {1}. Deine Version ist unverändert.", update.fehler)
        self.update_streifen.unter = ue("installiert: {1}", VERSION) if text else ""
        self.update_streifen.setzen(art, text, anteil, tipp)
        if self.version_plakette.frisch != bool(h.neu_hinweis):
            self.version_plakette.frisch = bool(h.neu_hinweis)
            self.version_plakette.update()

    def nacht_zeile(self, s, wer: str, y: int) -> None:
        """Nachtmodus (FanControl / SignalRGB, je Skript eigen, Module\\nightmode.py): zwei Chips, so groß wie ihr Text."""
        h, x = je(28, 32), CX + 90
        s.text(CX, y, 84, h, ue("Extras"), groesse=je(9, 10), gewicht=700, fg=F.TEXT, mitte=True)
        for was, symbol, titel in (("luefter", "❄", ue("Lüfter leise")), ("licht", "💡", ue("RGB-Licht aus"))):
            c = NachtChip(s, x - s.OX, y, h, titel, symbol=symbol, gr=je(8.5, 9.5))
            c.geklickt.connect(lambda w=was: self.hub.nacht_klick(wer, w))
            self.nacht_felder.append((wer, was, c))
            x += c.width() + 8

    def taste_zeigen(self, id_: str) -> None:
        """Seite Hotkeys, diese Funktion gewählt"""
        self.seite_zeigen("makros")
        self.mk.db_gruppe_setzen(id_)

    # --------------------------------------------------------------------------
    # SEITE: Autos (Garagen über den Mechaniker)
    # --------------------------------------------------------------------------
    # --- 1.1.106 (Wunsch 24.12.): dieselben Autos nach Fahrzeugklasse statt nach Garage, mit Werten zum Sortieren
    # --- 1.2.9 (Wunsch 24.12.): Suche nach Auto, Marke oder Garage
    def _im_feld(self, name: str, bauen) -> None:
        """1.9.1: auch die Unterseiten der Skripte liegen in einem Feld wie Hotkeys, Autos und Overlay. Der Inhalt rückt dafür ein."""
        layout.einruecken(je(12, 18))
        _masse_holen()
        try:
            s = self.seiten[name] = bauen(self)
        finally:
            layout.einruecken(0)
            _masse_holen()
        y = je(70, 102)
        s.karte(CX, y, GW, HOEHE - y - je(12, 26)).lower()
        return s

    # --------------------------------------------------------------------------
    # SEITE: Arena-Grind
    # --------------------------------------------------------------------------
    def _akt_konto_feld(self) -> None:
        """Karte oben links: wer ist angemeldet, was ist für den nächsten GTA-Start vorgemerkt."""
        alle = accounts.konten()
        laeuft = accounts.steam_laeuft()
        a = accounts.aktiv(alle) if laeuft else None
        nk = next((k for k in alle if k["login"] == accounts.naechstes()), None)
        offen = bool(nk) and not (a and a["login"] == nk["login"])
        if a:
            k, punkt, pf = a, "●", F.GRUEN
        elif laeuft:
            k, punkt, pf = None, "●", F.GELB
        else:
            k, punkt, pf = next((x for x in alle if x["login"] == accounts.auto_login()), None), "○", F.GEDIMMT
        tipp = ue("Klicken: Konten ansehen und wechseln")
        if k and k["rockstar"]:                          # Rockstar-Name oben, Steam im Tooltip
            tipp = ue("Rockstar: {1}  ·  Steam: {2}", k["rockstar"], k["persona"] or k["login"]) + "\n" + tipp
        label = ue("Rockstar") if k and k["rockstar"] else ue("Steam-Konto")
        if accounts.status:
            zeile, zf = accounts.status, F.GELB
        elif offen:
            zeile, zf = "→ " + nk["name"], F.BLAU
            tipp = ue("Nächster GTA-Start über den Hub: {1}", nk["name"]) + "\n" + tipp
        elif not laeuft:
            zeile, zf = ue("Steam ist zu"), F.LEISE
        elif k and k["gta_zuletzt"]:
            zeile, zf = ue("{1} Stunden", k["gta_minuten"] // 60), F.LEISE
        else:
            zeile, zf = "", F.LEISE
        self.konto_runs = a["runs"] if a else 0
        self.ko_box.setzen(aktiv=self.seite == "konten")
        self.ko_box.profil(label, k["anzeige"] if k else ue("Niemand angemeldet"), zeile, zf,
                           pf if punkt == "●" else None)
        if self.ko_box.toolTip() != tipp:
            self.ko_box.setToolTip(tipp)

    # --------------------------------------------------------------------------
    # SEITE: Makros
    # --------------------------------------------------------------------------
    def _seite_makros(self) -> None:
        """29.12.: Makros und die Funktionen des Hubs in einer Liste mit einer Tastatur – sie belegen dieselben Tasten."""
        s = self.seiten["makros"] = Seite(self)
        s.titel(ue("Hotkeys"), akzent=AKZENT["makros"])
        y0, ende = je(60, 92), HOEHE - je(16, 30)
        ReiterFeld(s, CX - s.OX, y0, CW, ende - y0, [])
        self.mk = SchrittEditor(self, s, ("makros",), y0, ende)
        self.mk.show()

    @staticmethod
    def hk_geht(vk: int, mods, id_: str) -> bool:
        return (vk != hubkeys.M3 or id_ == "m3") and not hubkeys.pruefen(vk, mods, id_)

    @staticmethod
    def _tasten_pause(an: bool) -> None:
        """Während man eine neue Taste drückt, darf keine ein Makro auslösen."""
        from . import hotkeys
        hotkeys.kuerzel.pausieren(an)

    # --------------------------------------------------------------------------
    # SEITE: Wartezeiten (Einstellungen -> Hub)
    # --------------------------------------------------------------------------
    ZT_REITER = (("cashflow", "AFK"), ("allgemein", "GTA-Fenster"))

    def _seite_zeiten(self) -> None:
        s = self.seiten["zeiten"] = Seite(self)
        s.titel(ue("Wartezeiten"), akzent=AKZENT["einstellungen"], zurueck=
                (ue("Einstellungen"), "einstellungen"))
        reiter = [(k, ue(n)) for k, n in self.ZT_REITER if k != "cashflow" or unlock.an()]
        y0, th, ende = je(74, 122, 132), je(30, 38), HOEHE - je(16, 30)
        self.zt_reiter = ReiterFeld(s, CX - s.OX, y0, CW, ende - y0, reiter, th, je(9, 10.5))
        self.zt = SchrittEditor(self, s, tuple(k for k, _ in reiter), y0 + th, ende)
        self.zt.show()
        self.zt_reiter.gewaehlt.connect(self.zt_oeffnen)

    def zt_oeffnen(self, k: str) -> None:
        self.zt_reiter.setzen(k)
        self.zt.db_oeffnen(k)

    def einstellungen_zeigen(self, k: str) -> None:
        """Seite Einstellungen mit diesem Reiter öffnen."""
        self.gt.reiter_setzen(k)
        self.seite_zeigen("einstellungen")

    def erweiterungen_zeigen(self) -> None:
        self.einstellungen_zeigen("erweiterungen")

    # --------------------------------------------------------------------------
    # SEITENWECHSEL + EINSTELLUNGEN
    # --------------------------------------------------------------------------
    def mousePressEvent(self, e) -> None:
        """Hier kommt nur an, was sonst niemand braucht: ein Klick ins Leere hebt jede angefangene Tastenwahl auf."""
        self._tastenwahl_weg()
        super().mousePressEvent(e)

    def _tastenwahl_weg(self) -> None:
        self.gt.loslassen()
        self.mk.db_bild.clearFocus()

    def seite_zeigen(self, name: str) -> None:
        if name not in self.seiten:                          # gemerkt von einer älteren Version
            name = self.NAV_ZU.get(name, "konten")
        if not self._frei(name):
            name = "konten"
        for k, w in self.seiten.items():
            w.setVisible(k == name)
        if name != getattr(self, "seite", None) and name in self.seiten:
            try:
                ini.schreiben(paths.daten("hub.ini"), "Fenster", "Seite", name)
            except OSError:
                pass
        war, self.seite = getattr(self, "seite", ""), name
        if name == "arena":
            self.aw.arena_liste_fuellen()
        if name in ("makros", "zeiten"):
            (self.mk if name == "makros" else self.zt).db_fuellen()
        if war != name and war in ("makros", "einstellungen"):     # wartet dort noch etwas auf eine Taste: Schluss damit
            self._tastenwahl_weg()
        if name == "autos":
            self.au.au_baum_fuellen()
        if name == "einstellungen":
            self.gt.zeigen()
        elif war == "einstellungen" and self.gt.anzahl():
            self.hub.info(ue("Deine Änderungen an GTA sind noch nicht gespeichert"), 4000)
        self.aktualisieren()

    # --------------------------------------------------------------------------
    # FENSTER
    # --------------------------------------------------------------------------
    def oben_klick(self) -> None:
        h = int(self.winId())
        winapi.immer_oben(h, not winapi.ist_immer_oben(h))
        self.aktualisieren()

    def hinweis(self, text: str, ms: int = 2000, hover: bool = False, oben: bool = False) -> None:
        """Hinweis unten im Fenster (Wunsch 20.12.: nie am Mauszeiger)."""
        if self._hinweis is None:
            self._hinweis = HubHinweis(self)
        self._hinweis.zeigen(text, ms, hover, oben)

    def hinweis_weg(self) -> None:
        if self._hinweis is not None:
            self._hinweis.weg()

    def resizeEvent(self, e) -> None:
        super().resizeEvent(e)
        if hasattr(self, "titelleiste"):
            self.titelleiste.setGeometry(0, 0, self.width(), TB)
            Griff.legen(self.griffe, self.width(), self.height(), not self.isMaximized())
        if (self.width(), self.height() - TB) != (BREITE, HOEHE) and not self.isMinimized():
            self._groesse_uhr.start()

    def _groesse_fertig(self) -> None:
        if QApplication.mouseButtons() != Qt.MouseButton.NoButton:   # zieht noch am Rand
            self._groesse_uhr.start(120)
            return
        if (self.width(), self.height() - TB) != (BREITE, HOEHE) and not self.isMinimized():
            self.hub.groesse_frei(self.width(), self.height() - TB)

    def changeEvent(self, e) -> None:
        super().changeEvent(e)
        if e.type() == QEvent.Type.ActivationChange and self.isActiveWindow():
            self.hub.update_reinschauen()                # 1.1.0: beim Reintabben nach neuer Version sehen
        if e.type() == QEvent.Type.WindowStateChange and hasattr(self, "titelleiste"):
            self.titelleiste.update()
            Griff.legen(self.griffe, self.width(), self.height(), not self.isMaximized())
            self._groesse_uhr.setInterval(30)            # Win + Pfeil, Andocken: nicht erst warten

    def weiter_wie(self, alt: "HubFenster") -> None:
        """Neu gebaut (andere Größe, Sprache): dieselbe Stelle auf der Seite wie vorher."""
        for neu, war in ((self.mk, alt.mk), (self.zt, alt.zt)):
            neu.db_gruppe, neu.db_satz = dict(war.db_gruppe), war.db_satz
        if alt.zt.db_bereich in self.zt_reiter.felder:
            self.zt_oeffnen(alt.zt.db_bereich)
        if self.seite in ("makros", "zeiten"):
            (self.mk if self.seite == "makros" else self.zt).db_fuellen()
        if self.seite == "autos":
            self.au._autos_weiter(alt.au)
        self.gt.entwurf = alt.gt.entwurf                 # noch nicht gespeicherte GTA-Werte überleben den Umbau
        self.gt.aktualisieren()

    def moveEvent(self, e) -> None:
        """Wunsch 20.12.: Stelle merken (verzögert – beim Ziehen kommen viele Bewegungen)."""
        super().moveEvent(e)
        if not hasattr(self, "_lage_uhr"):
            self._lage_uhr = QTimer(self)
            self._lage_uhr.setSingleShot(True)
            self._lage_uhr.timeout.connect(self.hub.lage_merken)
        self._lage_uhr.start(600)

    def closeEvent(self, e) -> None:
        """X am Fenster: nur ausblenden – der Hub läuft im Tray weiter."""
        if self.hub.beendet:
            e.accept()
            return
        e.ignore()
        self.hide()
        if not self.hub.tray_gesagt:
            self.hub.tray_gesagt = True
            self.hub.tray.showMessage("GTA Hub", ue("Läuft im Hintergrund weiter. Öffnen: Klick aufs Tray-Symbol, "
                                                    "beenden: Rechtsklick."), QSystemTrayIcon.MessageIcon.Information)

    # --------------------------------------------------------------------------
    # ANZEIGE
    # --------------------------------------------------------------------------
    def gta_zustand_zeigen(self, laeuft=None) -> None:
        """Rechts oben in der GTA-Kachel: wo GTA gerade ist"""
        laeuft = gta.gta_da() if laeuft is None else laeuft
        self.gta_status.setzen("●  " + (ue("läuft") if gtastate.ort == "aus" else gtastate.text()) if laeuft else ue("aus"))
        self.gta_status.farbe(F.GRUEN if laeuft else F.LEISE)

    def aktualisieren(self) -> None:
        self.hub.platz_zurueck()
        punkte = {}
        for key in ("crew", "autos", "einstellungen", "cashflow", "arena", "antisave", "bot"):
            st = self.hub.modul_status(key)
            if st[2]:
                punkte.setdefault(self.NAV_ZU.get(key, key), st[1])
        self.navi.setzen(self.NAV_ZU.get(self.seite, self.seite), punkte)

        self._akt_konto_feld()
        {"crew": self.ov.akt, "toene": self.seiten["toene"].akt, "skripte": self.sk.akt, "makros": self._akt_makros, "arena": self.aw.akt,
         "autos": self.au.akt, "heist": self.seiten["heist"].akt,
         "konten": self.seiten["konten"].akt,
         "einstellungen": self.seiten["einstellungen"].akt, "index": self.seiten["index"].akt, "zeiten": self.zt.akt}[self.seite]()

        laeuft = gta.gta_da()
        self.gta_zustand_zeigen(laeuft)
        self.gta_an.edel = MODERN and not laeuft
        self.gta_an.farbe(F.AUS if laeuft else (A.TEXT_HELL if MODERN else F.WEISS),
                          F.BG2 if laeuft else F.BTN_START)
        ist_nacht = MODERN
        self.gta_zu.kraeftig = laeuft and not ist_nacht       # 1.1.18 Nachtgrün: dunkel mit scharfem rotem Rand
        self.gta_zu.scharf = laeuft and ist_nacht
        self.gta_zu.farbe(("FCA5A5" if ist_nacht else F.WEISS) if laeuft else F.AUS, ("9F2B33" if ist_nacht else "DC2626") if laeuft
                          else F.BG2)                     # 1.1.15: tiefes Weinrot statt grellem Rot
        mini = self.hub.gta_minimieren_geht() == ""
        self.gta_min.farbe(F.TEXT if mini else F.AUS, F.BTN_NORM if mini else F.BG2)
        stumm = gtasound.von_hand
        self.gta_ton.setzen("🔇" if stumm else "🔊")
        self.gta_ton.farbe(F.ROT if stumm else F.GEDIMMT, F.ROT_BG if stumm else F.BTN_NORM)
        self.gta_ton.setToolTip(ue("GTA ist stumm (nur GTA, im Windows-Lautstärkemixer) – klicken: Ton wieder an")
                                if stumm else ue("GTA stumm schalten – nur GTA, im Windows-Lautstärkemixer "
                                                 "(im Hintergrund ist GTA ohnehin stumm)"))
        self.chat_ton.stumm = still = not channel.ton_an()
        self.chat_ton.farbe(F.ROT if still else F.GEDIMMT, F.ROT_BG if still else F.BTN_NORM)
        self.chat_ton.setToolTip(ue("Chat ist stumm (nur die Töne, Nachrichten kommen weiter) – klicken: Töne wieder an")
                                 if still else ue("Chat stumm schalten – nur die Chat-Töne, GTA bleibt laut"))
        self.chat_ton.update()
        self.pad_nachsehen()
        voll, fen = self.hub.gta_modus_moeglich()
        # 1.1.19: der aktuelle Modus ist „gewählt“ (grün), der andere ein normaler Knopf zum Wechseln
        for k, wechselbar, aktuell in ((self.gta_voll, voll, fen and not voll), (self.gta_fen, fen, voll and not fen)):
            if wechselbar:
                k.farbe(F.TEXT, F.BTN_NORM)
            elif aktuell:
                k.farbe(F.BLAU_HELL, F.BLAU_BG)
            else:
                k.farbe(F.AUS, F.BG2)
        for wer, was, feld in self.nacht_felder:
            geht = extensions.bereit(was)
            an = geht and nightmode.angehakt(wer, was)
            name = extensions.NAMEN[was]
            feld.setzen(geht, an, ue("mit {1}", name) if geht else ue("Braucht {1}", name), ue("So geht's"))
        oben = winapi.ist_immer_oben(int(self.winId()))
        self.oben.farbe(F.TUERKIS if oben else F.GEDIMMT, F.TUERKIS_BG if oben else F.BG2)
        self.oben.setzen("📌  " + ue("Oben"))
        self.sprache_knopf.setzen(language.aktiv.upper())
        sz = backup.zustand()
        self.cloud.setzen(sz or "")
        self.cloud.setToolTip({"ok": ue("Alle Einstellungen liegen aktuell im Drive"),
                               "offen": ue("Änderungen noch nicht im Drive – wird gleich gesichert"),
                               "sichert": ue("Sichert gerade in den Drive-Ordner …"),
                               "fehler": ue("Sicherung fehlgeschlagen: {1}", ue(backup.fehler))}.get(
            sz, ue("Cloud-Sicherung ist aus – Klick: einrichten")))
        st = update.stand
        if st != "sucht" or self._upd_anzeige == "aus":   # stündliche Prüfung: alten Stand stehen lassen
            self._upd_anzeige = st
        anz = self._upd_anzeige
        um = time.strftime("%H:%M", time.localtime(update.geprueft_um)) if update.geprueft_um else ""
        tipp = {"aktuell": ue("GTA Hub {1} ist aktuell · zuletzt nachgesehen {2}", VERSION, um),
                "neu": ue("Du hast {1}, neu ist {2}", VERSION, update.neueste),
                "laedt": ue("Lädt {1} …", update.neueste),
                "fertig": ue("{1} installiert – der Hub startet neu …", update.neueste),
                "fehler": ue("Konnte nicht nach Updates suchen: {1} · nächster Versuch in 30 Minuten", update.fehler),
                "git": ue("Entwickler-Ordner (Git) – Updates über git pull")}.get(anz, ue("Sucht nach Updates …"))
        if anz == "fehler" and update.fehler_bei == "laden":
            tipp = ue("Update fehlgeschlagen: {1}. Deine Version ist unverändert.", update.fehler)
        if time.monotonic() < self._suche_bis or (st == "sucht" and self._suche_bis):
            self.version_plakette.setzen("sucht", update.neueste, ue("Sucht nach Updates …"))   # selbst geklickt
            self._update_streifen_setzen()
            return
        self._suche_bis = 0.0
        self.version_plakette.setzen("neu" if anz == "fehler" and update.fehler_bei == "laden" else anz, update.neueste, tipp)
        self._update_streifen_setzen()

    def _akt_makros(self) -> None:
        self.mk.akt()

# ==============================================================================
# MINI-OVERLAY
# ==============================================================================

class MiniOverlay(QWidget):
    """Kleines Statusfenster, immer im Vordergrund, verschiebbar. Über GTA nur sichtbar, wenn
    GTA im Modus "Randloses Fenster" läuft."""
    BREITE = 280

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"MiniOverlay {{ background: #{F.BG}; }}")
        self.setWindowTitle("GTA Hub Overlay")
        innen, x, y = self.BREITE - 32, 16, 14
        self.kopf = t = Text(self, x, y, innen, None, "CASHFLOW", groesse=8, gewicht=700, fg=F.LEISE)
        y += t.height() + 4
        self.status = Text(self, x, y, innen, None, ue("● Bereit"), groesse=12, gewicht=700, fg=F.GEDIMMT)
        y += self.status.height() + 8
        self.prog = Balken(self, x, y, innen, 5)
        y += 5
        self.labels = []

        def zeile(label):
            nonlocal y
            y += 9
            lb = Text(self, x, y, 110, None, ue(label), groesse=10, fg=F.GEDIMMT)
            w = Text(self, x + 110, y, innen - 110, None, "–", groesse=10, gewicht=600, fg=F.TEXT,
                     ausrichtung="rechts")
            self.labels.append((lb, label))
            y += lb.height()
            return w
        self.letzter = zeile("Letzter")
        self.naechster = zeile("Nächster")
        self.noch = zeile("Noch")
        self.setFixedSize(self.BREITE, y + 14)
        self._erstes_mal = True

    def zeigen(self) -> None:
        if self._erstes_mal:
            self._erstes_mal = False
            geo = QApplication.primaryScreen().geometry()
            self.move(geo.x() + geo.width() - self.BREITE - 24, geo.y() + 24)
        self.show()
        dunkel(self, True)
        self.aktualisieren()

    def beschriften(self) -> None:
        for lb, label in self.labels:
            lb.setzen(ue(label))
        self.aktualisieren()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def aktualisieren(self) -> None:
        if not self.isVisible():
            return
        an = antisave.aktiv()
        self.kopf.farbe(F.ROT if an else F.LEISE)
        self.kopf.setzen("CASHFLOW   ·   ⛔ ANTI-SAVE AN" if an else "CASHFLOW")
        text, farbe, pct, kurz = cashflow.status_info()
        self.status.farbe(farbe)
        self.status.setzen(kurz or text)                 # Overlay ist schmal -> Kurztext
        self.prog.farbe(farbe)
        self.prog.wert(pct)
        w = cashflow.werte()
        self.letzter.setzen(w["letzter"])
        self.naechster.setzen(w["naechster"])
        self.noch.setzen(w["noch"])


class AntiSaveOverlay(QWidget):
    """Klein und rot, immer im Vordergrund, solange Anti-Save an ist (F9) – damit man es nicht
    vergisst. Nimmt nie den Fokus (GTA bleibt vorne, auch beim Anklicken). Verschiebbar, die Stelle
    wird gemerkt. Über GTA sichtbar in „Randlos Vollbild“ / „Randloses Fenster“."""
    BREITE = 250

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"AntiSaveOverlay {{ background: #{F.BG}; }}")
        self.setWindowTitle("GTA Hub Anti-Save")
        innen, x, y = self.BREITE - 32, 18, 9
        self.kopf = Text(self, x, y, innen, None, "", groesse=11, gewicht=800, fg=F.ROT)
        y += self.kopf.height() + 1
        self.zeile = Text(self, x, y, innen, None, "", groesse=9, fg=F.TEXT)
        y += self.zeile.height() + 1
        self.fuss = Text(self, x, y, innen, None, "", groesse=8, fg=F.LEISE, kuerzen=True)
        y += self.fuss.height()
        self.setFixedSize(self.BREITE, y + 9)
        Text(self, 0, 0, 5, y + 9, "", bg=F.ROT)                # roter Balken links wie bei den Seitentiteln

    def _ini(self) -> str:
        return paths.daten("hub.ini")

    def zeigen(self) -> None:
        """Gemerkte Stelle, sonst oben in der Mitte (oben rechts zeigt GTA das Geld)."""
        x, y = -1, -1
        try:
            x, y = (int(v) for v in ini.lesen(self._ini(), "Anti-Save", "OverlayPos", "").split(","))
        except ValueError:
            pass
        if QApplication.screenAt(QPoint(x + 20, y + 20)) is None:
            geo = QApplication.primaryScreen().geometry()
            x, y = geo.x() + (geo.width() - self.BREITE) // 2, geo.y() + 12
        self.move(x, y)
        self.aktualisieren()
        self.show()

    def verstecken(self) -> None:
        if self.isVisible():
            try:
                paths.daten_anlegen()
                ini.schreiben(self._ini(), "Anti-Save", "OverlayPos", f"{self.x()},{self.y()}")
            except OSError:
                pass
        self.hide()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.windowHandle():
            self.windowHandle().startSystemMove()

    def aktualisieren(self) -> None:
        dauer = time.time() - antisave.seit if antisave.seit else 0
        lange = dauer >= antisave.ERINNERN_AB
        self.kopf.setzen("⛔  " + ue("ANTI-SAVE AN"))
        self.zeile.farbe(F.GELB if lange else F.TEXT)
        self.zeile.setzen(ue("GTA speichert nicht  ·  seit {1}", clock.dauer(dauer * 1000)))
        if antisave.fehler:
            self.fuss.farbe(F.GELB)
            self.fuss.setzen("⚠ " + ue(antisave.fehler))
        else:
            self.fuss.farbe(F.GELB if lange else F.LEISE)
            self.fuss.setzen(mit_tasten(ue("Lange an – F9 = aus")) if lange else mit_tasten(ue("F9 = aus")))


# ==============================================================================
# HUB (Steuerung: Fenster, Tray, Aktionen)
# ==============================================================================

class Hub(QObject):
    def __init__(self, app: QApplication, versteckt: bool, neu_starten, war_vorne: bool = False):
        super().__init__()
        self.app = app
        self.neu_starten = neu_starten          # Funktion aus GTA-Hub.pyw (Umschalt+F12)
        self.beendet = False
        self.tray_gesagt = False
        self.vorher = None                      # Fenster-Zustand vor einem GTA-Start (Tastatur)
        self.letzter_gta_start = 0.0
        self._as_frage = False
        self.gta_modus_laeuft = False     # Knopf Vollbild/Fenster: Tastenfolge läuft
        self.db_test_laeuft = False       # Seite Wartezeiten: angekreuzte Folgen werden an GTA geschickt
        self.db_test_abbruch = False
        self.db_test_runde = ""           # "2/5" während einer Wiederholung
        self.db_test_jetzt = None         # (Runde, id, Schritt, Taste) – was gerade an GTA geht
        self.db_test_ende = None          # (Text, Art) – Ergebnis für die Statuszeile der Seite Wartezeiten
        self.db_test_start, self.db_test_gesamt = 0.0, 1.0    # für den Ladebalken (ms)
        self.db_test_marken = []          # Anteile, an denen ein neuer Schritt beginnen sollte
        self.db_test_system = []          # (von, bis) Anteile mit fester Systemzeit (GTA nach vorne holen)
        self._paket = (0.0, False)
        self.neustart_versuche, self._neustart_naechste = 0, float("inf")
        # „Aktualisiert · Was ist neu?“: neuer als die Version, bei der der Changelog zuletzt offen war (neu_von)
        self.neu_von = changelog.gesehen_bis() or update.gerade_aktualisiert().get("von", "")
        if not self.neu_von:                      # frisch eingerichtet: alles „gesehen“
            changelog.gesehen_setzen()
        self.neu_hinweis = {"von": self.neu_von, "auf": VERSION} \
            if self.neu_von and update.zahl(self.neu_von) < update.zahl(VERSION) else {}
        self.icon = QIcon(paths.ICON) if os.path.exists(paths.ICON) else QIcon()
        self.info_karte = InfoMeldung()           # Wunsch 20.12.: Hinweise in GTA als Karte, nie am Mauszeiger
        self.tipp_filter = TippFilter(self)        # Wunsch 20.12.: Hover-Texte unten im Hub statt an der Maus
        QApplication.instance().installEventFilter(self.tipp_filter)
        self._boten_verbinden()
        self._overlays_bauen()
        self._chat_starten()
        self._tray_bauen()
        cashflow.erinnerung_laden()               # gestellte „wieder fällig“-Erinnerung wieder aufnehmen
        if not versteckt:
            # 1.2.1: Wer gerade spielt, wird nie gestört – dann geht das Fenster still hinter GTA auf
            self.zeigen(still=not war_vorne and winapi.gta_aktiv())

        self.takt = QTimer(self)
        self.takt.timeout.connect(self._takt)
        self.takt.start(500)
        self._upd_naechste = time.monotonic() + UPDATE_ERSTE
        self.bote.update_fertig.connect(self._update_eingespielt)
        self.bote.neustart_ohne_update.connect(lambda: self.neu_laden(nachgesehen=True))

    def _boten_verbinden(self) -> None:
        """Was andere Threads melden, kommt hier im Thread der Oberfläche an"""

        self.bote = Bote()
        self.bote.info.connect(self.info)
        self.bote.meldung.connect(lambda t, x: self.tray.showMessage(t, x, QSystemTrayIcon.MessageIcon.Information))
        self.bote.aktualisieren.connect(lambda: (self.fenster.aktualisieren(), self.antisave_overlay()))
        self.bote.umschalten.connect(self.umschalten)
        self.bote.neu_laden.connect(self.neu_laden)
        self.bote.chat_eingabe.connect(self.chat_eingabe_oeffnen)
        self.bote.chat_neu.connect(self.kanal_overlay)
        channel.neu_da = self.bote.chat_neu.emit
        self.bote.antisave_frage.connect(self.antisave_frage)
        self.bote.overlay_taste.connect(self.overlay_taste)
        self.bote.beitreten_taste.connect(self.beitreten_taste)
        self.bote.commend_taste.connect(self.commend_taste)
        self.bote.cashflow_taste.connect(self.cashflow_taste)
        self.bote.jobwarp_taste.connect(self.jobwarp_klick)
        self.bote.jobwarp_ergebnis.connect(self.jobwarp_ergebnis)
        self.bote.jobwarp_liste.connect(self.jobwarp_eingefuegt)
        jobwarp.rueckmeldung = self.bote.jobwarp_ergebnis.emit
        self.bote.teleport_ergebnis.connect(self.gta_karte)
        teleport.rueckmeldung = self.bote.teleport_ergebnis.emit
        self.bote.autos_ergebnis.connect(self.autos_ergebnis)
        cars.rueckmeldung = self.bote.autos_ergebnis.emit
        self.bote.gta_zustand.connect(lambda: self.fenster.gta_zustand_zeigen())
        gtastate.geaendert = self.bote.gta_zustand.emit
        gtastate.bei_einladung = lambda: bot.an or sounds.melden("einladung")      # der Bot nimmt sie selbst an
        self.bote.commend_ergebnis.connect(self.commend_ergebnis)
        crew.commend_rueckmeldung = self.bote.commend_ergebnis.emit
        self.bote.beitreten_ergebnis.connect(self.beitreten_ergebnis)     # gleiche Karte, eigener weicher Ton (1.1.31)
        crew.beitreten_rueckmeldung = self.bote.beitreten_ergebnis.emit
        self.standbild = StandBild()
        self.bote.standbild.connect(self.standbild.auftrag)
        crew.standbild_zeigen, crew.standbild_weg = standbild_haken(self.standbild, self.bote.standbild.emit)
        self.bote.einladung_fragen.connect(self.einladung_fragen_dialog)
        self.bote.controller_fertig.connect(self._controller_fertig)
        crew.einladung_fragen = self.bote.einladung_fragen.emit
        self.bote.platz_wartet.connect(self.platz_wartet)
        self.bote.platz_frei.connect(self.platz_frei)
        crew.platz_wartet, crew.platz_frei = self.bote.platz_wartet.emit, self.bote.platz_frei.emit
        signals.bote.info = self.bote.info.emit
        signals.bote.meldung = self.bote.meldung.emit
        signals.bote.aktualisieren = self.bote.aktualisieren.emit

    def _overlays_bauen(self) -> None:
        """Alles, was über GTA liegt: Chat, Karten, Meldungen"""

        self.overlay = MiniOverlay()                     # Knopf dafür vorerst raus (Wunsch 11.12.)
        self.as_overlay = AntiSaveOverlay()
        self.chat_overlay = ChatOverlay()
        self.commend_karte = CommendMeldung()        # Wunsch 20.12.: Commend-Ergebnis über GTA
        self.chat_eingabe = ChatEingabe(self.chat_overlay)
        self.orte = self.chat_eingabe.orte = OrtTafel(self.ingame_klick)   # bei T links: Fahrzeuge, Garagen, Outfits, Teleport
        self.bote.chat_rad.connect(self.chat_overlay.rad)       # Mausrad bei offener Eingabe (Maus-Hook)
        # Karte bei T (Wunsch 18.12.)
        self.karten_leiste = KartenLeiste(self.karte_klick)
        self.karten_leiste.ziehen = self.karte_ziehen        # Leiste ziehen = Karte verschieben (Wunsch 18.12.)
        self.karten_griff = KartenGriff(self.karte_ziehen)   # Ecke ziehen = Karte größer/kleiner
        self.minimap = Minimap()
        from .mapsetup import KartenRahmen
        self.karten_rahmen = KartenRahmen()                # Wunsch 20.12.: Minimap-Ausschnitt bei T einstellen
        self.karten_halter = KartenHalter()
        webmap.halter = self.karten_halter.hwnd()          # Karte bei T steckt hier drin (Ränder abgeschnitten)
        if webmap.angeheftet():
            self.minimap.laden(webmap.minimap_datei())
        self.chat_eingabe.erlaubt = self.karte_erlaubt
        self.chat_eingabe.bei_zu = self.t_zu
        self.bote.minimap_neu.connect(lambda: self.minimap.laden(webmap.minimap_datei()))
        gtasound.auch_vorne = lambda: self.chat_eingabe.ist_offen   # 1.1.57: beim Chatten GTA nicht stumm schalten

    def _chat_starten(self) -> None:
        """Wann der Chat ruht, und los"""
        channel.pause_wenn = lambda: (cashflow.sequenz_aktiv or arenagrind.laeuft() or arenawar.laeuft() or bool(cars.laeuft)
                                    or bool(gtawindow.laeuft) or gtastart.laeuft or (crew.laeuft and not crew.sucht_im_chat) or crew.commend_laeuft
                                    or self.gta_modus_laeuft or self.db_test_laeuft)
        channel.eingabe_offen = lambda: self.chat_eingabe.ist_offen
        channel.afk = lambda: cashflow.afk_laeuft() or arenagrind.laeuft() or bot.an   # Chat pausiert (Wunsch 25.12.)
        cashflow.vor_rueckweg = channel.nach_afk_warten
        if channel.an():
            channel.starten()
        if not (channel.an() and channel.quelle() == "browser"):
            threading.Thread(target=webchannel.beenden, daemon=True).start()   # übrig gebliebenen Browser schließen
        groesse_laden()
        self.fenster = HubFenster(self)
        backup.lage = self.lage

    def _tray_bauen(self) -> None:
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("GTA Hub")
        self.tray.activated.connect(self._tray_klick)
        self.tray_menue_bauen()
        self.tray.show()

    # --- Anzeige ---------------------------------------------------------------
    def _takt(self) -> None:
        try:
            tipp = "GTA Hub – Anti-Save AN" if antisave.aktiv() else "GTA Hub"
            if self.tray.toolTip() != tipp:
                self.tray.setToolTip(tipp)
            if self.fenster.isVisible():
                self.fenster.aktualisieren()
            else:
                self.platz_zurueck()
            self.overlay.aktualisieren()
            self.antisave_overlay()
            self.kanal_overlay()
            self.minimap_takt()
            self.update_takt()
            self.park_takt()
            backup.takt()                     # Wunsch 19.12.: Daten in den Drive-Ordner spiegeln
        except Exception as e:
            protokoll(f"Anzeige: Fehler {e!r}")

    def park_takt(self) -> None:
        """1.4.6: GTA steht nur so lange neben dem Bildschirm, wie ein Skript es im Hintergrund braucht – danach wieder minimiert."""
        from Module import cars, bot
        if winapi.geparkt_da() and not (cashflow.aktiv() or cashflow.raeumt_auf or bot.an or cars.laeuft or gtastart.laeuft or gtawindow.laeuft):
            winapi.park_ende()

    # --- Cloud-Sicherung (Wunsch 19.12.) --------------------------------------------
    @staticmethod
    def lage() -> dict:
        """Was dieser Hub gerade macht – für status.json neben der Sicherung (Wunsch 31.12.: alle PCs auf einmal sehen)."""
        k = accounts.aktiv() or {}
        return {"version": VERSION, "konto": k.get("rockstar") or k.get("name") or "", "gta": bool(winapi.gta_fenster()),
                "cashflow": cashflow.aktiv(), "autos": cars.laeuft,
                "bot": {"an": bot.an, "zustand": bot.zustand, "letzte": bot.letzte, "gezaehlt": dict(bot.zaehler),
                        "aufgaben": {m: bool(v) for m, v in bot.module.items()}}}

    def sicherung_zeigen(self) -> None:
        self.fenster.einstellungen_zeigen("sicherung")
        if backup.zustand() in ("offen", "fehler"):
            threading.Thread(target=lambda: backup.sichern(True), daemon=True, name="Sicherung").start()

    def sicherung_ordner_klick(self) -> None:
        start = backup.ordner() or backup.vorschlag() or os.path.expanduser("~")
        p = QFileDialog.getExistingDirectory(self.fenster, ue("Ordner für die Sicherung (z. B. in Google Drive)"),
                                             os.path.dirname(start) if not os.path.isdir(start) else start)
        if not p:
            return
        p = os.path.normpath(p)
        if os.path.basename(os.path.dirname(p)).lower() == "gta-hub":      # den Ordner eines PCs angeklickt
            p = os.path.dirname(p)
        if os.path.basename(p).lower() != "gta-hub" and not any(os.path.isdir(os.path.join(p, n)) for n in (paths.ORDNER, paths.ORDNER_ALT)):
            p = os.path.join(p, "GTA-Hub")              # eigener Unterordner, damit nichts anderes drin landet
        backup.setzen(p, True)
        protokoll(f"Sicherung: Ordner gesetzt ({p})")
        threading.Thread(target=lambda: backup.sichern(True), daemon=True, name="Sicherung").start()
        self.fenster.aktualisieren()

    def sicherung_an_klick(self) -> None:
        o = backup.ordner() or backup.vorschlag()
        if not o:
            self.sicherung_ordner_klick()
            return
        an = not backup.an()
        backup.setzen(o, an)
        protokoll("Sicherung " + ("eingeschaltet" if an else "ausgeschaltet") + f" ({o})")
        if an:
            threading.Thread(target=lambda: backup.sichern(True), daemon=True, name="Sicherung").start()
        self.fenster.aktualisieren()

    def sicherung_zurueck_klick(self) -> None:
        o = backup.ordner() or backup.finden()
        if not o:
            self.info(ue("Keine Sicherung gefunden – erst einen Ordner wählen"), 3000)
            return
        if not self.update_darf():
            self.info(ue("Zurückholen geht erst, wenn kein Skript mehr läuft"), 3000)
            return
        von = sicherung_frage(self.fenster, o, ue("Deine Daten aus der Sicherung zurückholen?\n\n{1}\n\nDer jetzige "
                                                  "Stand wird vorher nach „data-before“ gelegt. Danach startet der Hub neu.", o))
        if not von:
            return
        n = backup.wiederherstellen(o, von if von != o else "")
        if n < 0:
            self.info(ue("Zurückholen fehlgeschlagen: {1}", ue(backup.fehler)), 4000)
            return
        self.info(ue("{1} Datei(en) zurückgeholt – Hub startet neu", n), 3000)
        self.update_neustart()

    # --- Updates (Wunsch 18.12.) ----------------------------------------------------
    def ungespeichert(self) -> bool:
        """Liegen in den Einstellungen Änderungen an GTA, die noch nicht gespeichert sind?"""
        f = getattr(self, "fenster", None)
        return gtasettings.geaendert or bool(f and f.gt.anzahl())

    def update_darf(self) -> bool:
        """Darf der Hub jetzt kurz neu starten? (auch mit offenem GTA, nur nicht mitten in etwas Laufendem)"""
        return not (cashflow.aktiv() or gtastart.laeuft or macros.laeuft or arenagrind.laeuft()
                    or antisave.aktiv() or self.ungespeichert() or crew.laeuft or crew.wartet_auf_platz or channel.sendet
                    or cashflow.hochfahren or self.chat_eingabe.isVisible())    # 1.1.70: nicht mitten im Tippen (T)

    def update_takt(self) -> None:
        jetzt = time.monotonic()
        if jetzt >= self._upd_naechste and update.stand not in ("sucht", "laedt", "fertig"):
            self._upd_naechste = jetzt + UPDATE_NOCHMAL
            self._update_suchen()
        # 1.2.1 (Wunsch 24.12.): Eine neue Version wird nur angezeigt. Installiert wird ausschließlich auf Klick oder mit
        # Umschalt+F12 – „Automatisch“ gibt es nicht mehr, es riss Leute mitten aus dem Spiel.
        elif update.stand == "fertig" and jetzt >= self._neustart_naechste and self.neustart_versuche < NEUSTART_MAX \
                and self.update_darf():
            # 1.1.70: Der neue Hub fragt den alten, ob er übernehmen darf. War der gerade beschäftigt, ging der neue wieder
            # zu und der alte blieb für immer auf „Neustart …“ stehen – jetzt nochmal
            protokoll("Update: Der neue Hub konnte nicht übernehmen – Neustart nochmal")
            self.update_neustart()

    def _update_suchen(self, installieren: bool = False) -> None:
        """Im Hintergrund nachsehen; gibt es etwas Neues, gleich still laden – der Klick braucht dann nur Sekunden.
        installieren = auf „Nochmal versuchen“ geklickt: dann auch gleich einspielen."""
        def los():
            if update.pruefen() == "neu":
                if installieren:
                    if update.installieren():
                        self.bote.update_fertig.emit()
                    return
                update.vorladen()
            elif update.stand == "fehler":
                self._upd_naechste = time.monotonic() + UPDATE_FEHLER
        threading.Thread(target=los, daemon=True, name="Update-Suche").start()

    def update_klick(self) -> None:
        if update.stand == "neu":
            if self.update_darf():
                self._update_starten()
            else:
                self.info(ue("Update geht erst, wenn nichts mehr läuft – dann nochmal klicken"), 3500)
        elif update.stand == "fertig":
            if self.update_darf():
                self.neustart_versuche = 0
                self.update_neustart()
            else:
                self.info(ue("Neustart geht erst, wenn nichts mehr läuft"), 3000)
        elif update.stand == "fehler" and update.fehler_bei == "laden":
            if self.update_darf():
                self._update_suchen(installieren=True)
            else:
                self.info(ue("Update geht erst, wenn nichts mehr läuft – dann nochmal klicken"), 3500)
        elif update.stand not in ("sucht", "laedt", "git"):
            self._update_suchen()
        self.fenster.aktualisieren()

    def _was_ist_neu(self) -> None:
        if self.neu_hinweis:                             # „NEU“ bleibt bis zum nächsten Start an den neuen stehen
            self.neu_hinweis = {}
            changelog.gesehen_setzen()
            update.gesehen()
        self.fenster.aktualisieren()
        changelog.zeigen(self.fenster, self.neu_von)

    def _update_starten(self) -> None:
        def los():
            if update.installieren():
                self.bote.update_fertig.emit()
        threading.Thread(target=los, daemon=True, name="Update").start()

    def _update_eingespielt(self) -> None:
        """Den Ladebalken noch sichtbar volllaufen lassen, dann neu starten. Hub zu oder im Tray: sofort."""
        self.fenster.aktualisieren()
        if self.fenster.isVisible():
            QTimer.singleShot(BALKEN_AUSLAUF, self.update_neustart)
        else:
            self.update_neustart()

    def update_neustart(self) -> None:
        self._neustart_naechste = time.monotonic() + NEUSTART_NOCHMAL
        self.neustart_versuche += 1
        fehler = self.neu_starten(not self.fenster.isVisible())
        if fehler:
            update.fehler_bei = "laden" if update.stand == "fertig" else ""
            update.stand, update.fehler = "fehler", ue("Neustart: Fehler im Code – ") + fehler.replace("\n", " ")
            protokoll("Update: Neustart abgebrochen – " + fehler.replace("\n", " | "))
        else:
            protokoll(f"Update: Hub startet neu ({update.neueste})")

    def kanal_overlay(self) -> None:
        """Crew-Kanal über GTA: nur wenn eingeschaltet, GTA (oder die T-Eingabe) vorne ist und kein Skript freie
        Sicht auf GTA braucht (platz_machen)."""
        soll = channel.an() and channel.overlay_an() and not self.bildschirm_wird_gelesen()
        g = 0
        if soll:
            vorne = winapi.vordergrund()
            if self.chat_eingabe.isVisible() and (vorne == int(self.chat_eingabe.winId()) or self.karte_erlaubt(vorne) or (
                    self.chat_overlay.isVisible() and vorne == int(self.chat_overlay.winId()))):
                g = self.chat_eingabe.gta                # Eingabe offen (auch: gerade aufs Overlay geklickt)
            elif winapi.gta_aktiv():
                g = vorne
            elif self.chat_overlay.isVisible() or self._chat_raus_pruefen():
                # Wunsch 20.12.: auch beim Raustabben stehen lassen – weg nur, wenn GTA minimiert ist oder ein
                # anderes Fenster über der Chat-Fläche liegt
                g = winapi.gta_fenster()
                r0 = winapi.innen_rechteck(g) if g else None
                if not g or not r0 or winapi.weg(g):
                    g = 0
                elif winapi.verdeckt(g, self.chat_overlay.flaeche(r0), self._eigene_overlays()):
                    # kurz aufpoppende Fenster (Tooltip, Benachrichtigung) lassen den Chat nicht flackern
                    seit = getattr(self, "_verdeckt_seit", 0) or clock.jetzt()
                    self._verdeckt_seit = seit
                    if clock.jetzt() - seit >= 350 or not self.chat_overlay.isVisible():
                        g = 0
                else:
                    self._verdeckt_seit = 0
            soll = bool(g) and winapi.existiert(g) and not winapi.weg(g)
            if g and g == winapi.vordergrund():
                # Wunsch 18.12.: exklusives Vollbild -> Windows zeigt nichts darüber; Hinweis auf der Seite Crew
                self.gta_exklusiv = winapi.vollbild_exklusiv()
        r = winapi.innen_rechteck(g) if soll else None
        if not r and channel.an() and channel.overlay_an() and self.chat_eingabe.isVisible():
            # T-Eingabe offen, GTA aber minimiert (Vollbild verliert den Fokus): Nachrichten trotzdem über der Eingabe
            r = getattr(self.chat_eingabe, "gta_rechteck", None)
        if not r or r[2] < 400 or r[3] < 300:
            if self.chat_overlay.isVisible():
                self.chat_overlay.hide()
            return
        self.chat_overlay.platzieren(r)
        self.chat_overlay.inhalt((channel.daten["stand"], channel.sendet))
        if not self.chat_overlay.isVisible():
            self.chat_overlay.show()

    def _chat_raus_pruefen(self) -> bool:
        """Chat unsichtbar und GTA nicht vorne: nur ab und zu nachsehen, ob er (wieder) frei stehen darf."""
        jetzt = clock.jetzt()
        if jetzt - getattr(self, "_raus_zuletzt", 0) < 400:
            return False
        self._raus_zuletzt = jetzt
        return True

    def _eigene_overlays(self) -> set:
        """Fenster des Hubs, die über GTA liegen dürfen, ohne den Chat zu „verdecken“ (das Hub-Fenster selbst zählt)."""
        ws = [self.chat_overlay, self.chat_eingabe, self.chat_eingabe.tafel, self.orte, getattr(self, "minimap", None), getattr(self, "overlay", None),
              getattr(self, "karten_leiste", None), getattr(self, "karten_griff", None),
              getattr(self, "commend_karte", None), getattr(self, "as_overlay", None),
              getattr(self, "karten_halter", None), getattr(self, "karten_rahmen", None)]
        erg = set()
        for w in ws:
            try:
                if w is not None and w.isVisible():
                    erg.add(int(w.winId()))
            except RuntimeError:
                pass
        return erg

    def chat_eingabe_oeffnen(self) -> None:
        """T in GTA: was eingerichtet ist, geht auf – Schreibfeld (Chat an), Karte, Teleporter (Skripte aktiviert)."""
        g = winapi.vordergrund()
        if not winapi.gta_aktiv():
            return
        r = winapi.innen_rechteck(g)
        if r and r[2] >= 400:
            self.chat_eingabe.oeffnen(g, r, chat=channel.an())
            self.karte_auf(r)
            self.orte.auf(r, max(0.6, r[3] / 1080))
            winapi.immer_oben(int(self.orte.winId()), True)

    def t_zu(self) -> None:
        self.orte.zu()
        self.karte_zu()

    # --- Karte bei T (Wunsch 18.12., 19.12.: Einstellen nur noch im Hub – Lib\\mapsetup.py) --------------------
    def karte_erlaubt(self, h) -> bool:
        return bool(h) and (webmap.gehoert(h) or h in (int(self.karten_leiste.winId()), int(self.karten_griff.winId()),
                                                       int(self.karten_rahmen.winId()), webmap.halter))

    def _karte_vorne(self) -> None:
        """Leiste und Griff über der Karte halten – ein Klick in die Karte schiebt sonst deren Halter darüber."""
        for w in (self.karten_rahmen, self.karten_leiste, self.karten_griff):
            if w.isVisible():
                winapi.immer_oben(int(w.winId()), True)
                w.raise_()

    def karte_auf(self, r) -> None:
        """T: Karte links über GTA (ohne Fokus) + Leiste darüber. Läuft der Karten-Browser noch nicht: starten."""
        if not webmap.an():
            return
        if not webmap.fenster():
            if not webmap.beschaeftigt():
                threading.Thread(target=webmap.starten, daemon=True, name="Karte-Start").start()
            return
        if webmap.angemeldet_zeigen or webmap.beschaeftigt():
            return                                       # Wunsch 20.12.: beim Anmelden/Starten nicht über GTA ziehen
        self._karte_r = r
        webmap.halter = self.karten_halter.hwnd()          # Qt kann das Fenster neu anlegen – immer das aktuelle
        if webmap.ueber_gta(r):
            self.karten_leiste.minimap_an = webmap.angeheftet()
            self.karten_leiste.hinweis = ""
            self._karte_beiwerk(r)
            if self.minimap.isVisible():
                self.minimap.hide()
            # Wunsch 20.12.: Seite kurz nach dem Öffnen neu anordnen lassen (sonst stimmt der Ausschnitt manchmal erst
            # beim zweiten Mal)
            for ms in (350, 1200):
                QTimer.singleShot(ms, webmap.anstossen)
            # Wunsch 20.12.: zeigt die Karte nach dem Öffnen nur eine leere Fläche -> Seite neu laden
            if not getattr(self, "_karte_neu_geladen", False):
                QTimer.singleShot(2500, self._karte_pruefen)

    def _karte_pruefen(self) -> None:
        """2,5 s nach T: Karte leer (grau/schwarz)? Dann einmal pro T-Öffnen neu laden und wieder zeigen."""
        if not webmap.offen or not self.chat_eingabe.isVisible() or not webmap.sichtbar_leer():
            return
        self._karte_neu_geladen = True
        self.karten_leiste.hinweis = ue("Karte wird neu geladen …")
        self.karten_leiste.update()
        threading.Thread(target=webmap.neu_laden, daemon=True, name="Karte-Neu").start()
        QTimer.singleShot(6000, self._karte_wieder)

    def _karte_wieder(self) -> None:
        r = getattr(self, "_karte_r", None)
        if r and self.chat_eingabe.isVisible():
            self.karte_auf(r)

    def _karte_beiwerk(self, r) -> None:
        """Leiste über der Karte und Griff an ihrer Ecke an die aktuelle Lage setzen."""
        x, y, b, h = webmap.lage(r)
        s = max(0.75, r[3] / 1080)
        self.karten_leiste.ueber(x, y, b, s)
        self.karten_griff.an_ecke(x, y, b, h, s)
        for w in (self.karten_leiste, self.karten_griff):
            if not w.isVisible():
                w.show()
            winapi.immer_oben(int(w.winId()), True)

    def karte_ziehen(self, art: str, dx: int, dy: int) -> None:
        """Leiste ziehen = verschieben, Ecke ziehen = größer/kleiner. Live, gespeichert beim Loslassen."""
        r = getattr(self, "_karte_r", None)
        if not r or not webmap.offen:
            return
        if art == "start":
            self._zug_lage = webmap.lage(r)
            return
        if art == "ende":
            x, y, b, h = webmap.lage(r)
            webmap.lage_setzen(r, x, y, b, h)             # jetzt erst in die ini
            self._zug_lage = None
            return
        if not getattr(self, "_zug_lage", None):
            return
        x, y, b, h = self._zug_lage
        if art == "bewegen":
            webmap.lage_setzen(r, x + dx, y + dy, b, h, speichern=False)
        else:
            webmap.lage_setzen(r, x, y, b + dx, h + dy, speichern=False)
        webmap.ueber_gta(r)
        self._karte_beiwerk(r)
        if self.karten_rahmen.isVisible() and webmap.rechteck:
            self.karten_rahmen.zeigen(webmap.rechteck, self.karten_rahmen.a)

    def karte_aus(self) -> None:
        """Wunsch 20.12.: Karten-Overlay im Hub ausgeschaltet -> alles weg, auch die angeheftete Minimap."""
        self.karte_zu()
        self.minimap.hide()

    def _rahmen_zu(self) -> None:
        self.karten_leiste.ausschnitt_an = False
        if self.karten_rahmen.isVisible():
            self.karten_rahmen.hide()

    def karte_zu(self) -> None:
        """1.1.57 (Bruder: beim Schließen von T keine Schrumpf-Animation, blasse Nachricht kommt spät): Foto der
        Karte für die Minimap, Speichern und Zurückholen von GTA liefen hier im Oberflächen-Thread – so lange konnte
        der Hub nichts zeichnen (nur mit Karte/Minimap, darum nicht bei jedem). Jetzt alles im Hintergrund."""
        self._karte_neu_geladen = False                  # beim nächsten T darf wieder einmal neu geladen werden
        self._rahmen_zu()
        mit_bild = webmap.offen and webmap.angeheftet()    # Minimap an: was du zuletzt gesehen hast, wird die Minimap
        war_offen = webmap.offen
        if self.karten_leiste.isVisible():
            self.karten_leiste.hide()
        if self.karten_griff.isVisible():
            self.karten_griff.hide()
        g = self.chat_eingabe.gta
        zurueck = bool(g and winapi.existiert(g) and webmap.gehoert(winapi.vordergrund()))

        def hinten() -> None:
            if mit_bild and self._minimap_speichern():
                self.bote.minimap_neu.emit()
            if war_offen:
                webmap.verstecken()
            if zurueck:
                winapi.aktivieren(g)                     # aus der Karte heraus geschlossen: zurück in GTA
        if mit_bild or war_offen or zurueck:
            threading.Thread(target=hinten, name="Karte-zu", daemon=True).start()

    @staticmethod
    def _minimap_speichern() -> bool:
        """Ausschnitt der Karte als Minimap-Datei ablegen (ohne Qt – läuft auch im Hintergrund)."""
        import cv2
        a = webmap.zuschneiden(webmap.bild())                # nur der im Hub gewählte Ausschnitt
        if a is None or not a.size:
            return False
        if float(a[::4, ::4, :3].std()) < webmap.LEER_STREUUNG:
            return False                                 # Wunsch 20.12.: graue/leere Karte nie zur Minimap machen
        paths.daten_anlegen()
        cv2.imwrite(webmap.minimap_datei(), cv2.cvtColor(a, cv2.COLOR_BGRA2BGR))
        return True

    def _minimap_bild(self) -> bool:
        if not self._minimap_speichern():
            return False
        self.minimap.laden(webmap.minimap_datei())
        return True

    def karte_klick(self, was: str) -> None:
        """Wunsch 18.12.: EIN Schalter. An = Bild jetzt + bei jedem T-Schließen neu (was du zuletzt gesehen hast).
        Aus = Minimap weg. Bereich/Ausschnitt gibt es im Spiel nicht mehr (19.12.: nur im Hub einstellen)."""
        if was == "zu":
            self.chat_eingabe.abbrechen()
            return
        if was in ("aus", "abbr"):
            self._ausschnitt_klick(was)
            return
        if was != "pin":
            return
        if webmap.angeheftet():
            webmap.angeheftet_setzen(False)
            self.minimap.hide()
            self.karten_leiste.minimap_an = False
            self.karten_leiste.hinweis = ue("Minimap aus")
            protokoll("Karte: Minimap gelöst")
        elif self._minimap_bild():
            webmap.angeheftet_setzen(True)
            self.karten_leiste.minimap_an = True
            self.karten_leiste.hinweis = ue("✓ Bleibt als Minimap über GTA")
            protokoll("Karte: Minimap angeheftet")
        else:
            self.karten_leiste.hinweis = ue("Kein Bild – Karte lädt noch?")
        self.karten_leiste.update()

    def _ausschnitt_klick(self, was: str) -> None:
        """Wunsch 20.12.: ✂ = Rahmen über der Karte (Minimap-Ausschnitt), ✓ = übernehmen, ✕ = verwerfen."""
        if was == "abbr":
            self._rahmen_zu()
            self.karten_leiste.hinweis = ""
        elif not self.karten_rahmen.isVisible():
            if not webmap.offen or not webmap.rechteck:
                return
            self.karten_rahmen.zeigen(webmap.rechteck, webmap.ausschnitt())
            self.karten_leiste.ausschnitt_an = True
            self.karten_leiste.hinweis = ue("Rahmen ziehen = Minimap-Ausschnitt")
            self._karte_vorne()
        else:
            webmap.ausschnitt_setzen(*self.karten_rahmen.a)
            protokoll(f"Karte: Minimap-Ausschnitt bei T eingestellt {tuple(round(v, 3) for v in self.karten_rahmen.a)}")
            self._rahmen_zu()
            if webmap.angeheftet():
                self._minimap_bild()                     # Minimap gleich mit dem neuen Ausschnitt
            self.karten_leiste.hinweis = ue("✓ Minimap-Ausschnitt gespeichert")
        self.karten_leiste.update()

    def minimap_takt(self) -> None:
        """Angeheftete Karte über GTA – nur wenn GTA vorne ist, T zu und kein Skript freie Sicht braucht."""
        webmap.ruhen(gta.gta_da())
        if webmap.offen:
            self._karte_vorne()
        soll = webmap.an() and webmap.angeheftet() and self.minimap.bild is not None and not self.vorher \
            and not webmap.offen \
            and not self.chat_eingabe.isVisible() and winapi.gta_aktiv()
        r = winapi.innen_rechteck(winapi.vordergrund()) if soll else None
        if not r or r[2] < 400 or r[3] < 300:
            if self.minimap.isVisible():
                self.minimap.hide()
            return
        self.minimap.platzieren(r, webmap.MINI)
        if not self.minimap.isVisible():
            self.minimap.show()

    def antisave_overlay(self) -> None:
        """Solange Anti-Save an ist: kleines rotes Overlay. Außer ein Skript braucht freie Sicht auf
        GTA (Bilderkennung, siehe platz_machen) – dann erinnert nur der Ton."""
        soll = antisave.aktiv() and not self.vorher
        if soll != self.as_overlay.isVisible():
            if soll:
                self.as_overlay.zeigen()
            else:
                self.as_overlay.verstecken()
        elif soll:
            self.as_overlay.aktualisieren()

    def info(self, text: str, ms: int = 2000) -> None:
        """Wunsch 20.12.: Hinweise nie am Mauszeiger. GTA vorne (oder die T-Eingabe offen) -> Karte über GTA im Stil
        der Commend-Meldung; sonst unten im Hub-Fenster."""
        g = self.chat_eingabe.gta if self.chat_eingabe.isVisible() else (winapi.vordergrund() if winapi.gta_aktiv() else 0)
        r = winapi.innen_rechteck(g) if g and winapi.existiert(g) and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            unter = self.commend_karte.height() + 10 if self.commend_karte.isVisible() else 0
            self.info_karte.zeigen(r, text, ms, unter)
            return
        self.fenster.hinweis(text, ms)

    def paket_da(self) -> bool:
        """ViGEmBus und HidHide installiert? (Registry, alle 5 s neu gelesen)"""
        t, wert = self._paket
        if not t or time.monotonic() - t > 5:
            wert = background.da()
            self._paket = (time.monotonic(), wert)
        return wert

    def modul_status(self, key: str) -> tuple:
        """Status-Punkt je Modul in der Navigation: (Text, Farbe, Zeichen)"""
        if key == "crew":
            if crew.laeuft or crew.wartet_auf_platz:
                return "", F.TUERKIS, "●"
        elif key == "cashflow":
            if cashflow.status in ("pad_fehler", "kein_gta", "start_fehler"):
                return cashflow.status_info()[0], F.ROT, "●"
            if cashflow.hochfahren or cashflow.sequenz_aktiv or cashflow.stoppt() or (cashflow.gestartet and cashflow.pausiert):
                return "", F.GELB, "●"
            if cashflow.gestartet:
                return "", F.BLAU if cashflow.skip_wartet else F.GRUEN, "●"
        elif key == "arena":
            if arenagrind.laeuft():
                return "", F.VIOLETT, "●"
        elif key == "autos":
            if cars.laeuft:
                return "", F.ORANGE, "●"
        elif key == "antisave":
            if antisave.aktiv():
                return "", F.ROT, "●"
        elif key == "bot":
            if bot.an:
                return "", F.TUERKIS, "●"
        elif key == "einstellungen":
            if self.ungespeichert():
                return "", F.ORANGE, "●"
        return "", F.GEDIMMT, ""

    # --- Fenster / Tray --------------------------------------------------------
    def zeigen(self, still: bool = False) -> None:
        """still = ohne nach vorne zu kommen: hinter allen Fenstern, das Spiel behält den Fokus."""
        f = self.fenster
        if not getattr(f, "_platziert", False):         # Wunsch 20.12.: gemerkte Stelle, sonst Mitte des GTA-Bildschirms
            self._fenster_platzieren(f)
        if still:
            f.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
            winapi.nach_hinten(int(f.winId()))
            f.show()
            winapi.nach_hinten(int(f.winId()))
            f.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, False)
            dunkel(f, False)
            f.aktualisieren()
            return
        f.show()
        f.setWindowState(f.windowState() & ~Qt.WindowState.WindowMinimized)
        dunkel(f, False)                         # normale Fenster sind unter Win 11 schon rund
        winapi.aktivieren(int(f.winId()))
        f.aktualisieren()

    def umschalten(self) -> None:
        """Umschalt+F11: Hub vorne -> ausblenden und zurück zu GTA, sonst Hub nach vorne."""
        h = int(self.fenster.winId())
        if self.fenster.isVisible() and winapi.ist_aktiv(h):
            self.fenster.hide()
            g = winapi.gta_fenster()
            if g:
                winapi.aktivieren(g)
            return
        self.zeigen()

    def _tray_klick(self, grund) -> None:
        if grund in (QSystemTrayIcon.ActivationReason.Trigger, QSystemTrayIcon.ActivationReason.DoubleClick):
            self.zeigen()

    def tray_menue_bauen(self) -> None:
        m = QMenu()
        a = QAction(ue("GTA Hub öffnen"), m)
        f = a.font()
        f.setBold(True)
        a.setFont(f)
        a.triggered.connect(self.zeigen)
        m.addAction(a)
        m.addSeparator()
        b = QAction(ue("Beenden"), m)
        b.triggered.connect(self.beenden)
        m.addAction(b)
        self._tray_menue = m
        self.tray.setContextMenu(m)

    def beitreten_taste(self) -> None:
        """F10 in GTA: wie der Knopf „Crew-Lobby beitreten“ (nochmal F10 = abbrechen) – Meldungen nur auf der Seite
        Crew bzw. im Overlay, nie ein Fenster über GTA."""
        if self.discord_fehlt():
            return
        self.fenster.ov.beitreten_klick(aus_gta=True)   # 1.1.4: derselbe Ablauf wie der Knopf (Wunsch 21.12.)

    def discord_fehlt(self) -> bool:
        """F7, F10 und F11 brauchen Discord: Ist kein Kanal eingerichtet, sagt das eine Karte über GTA"""
        if crew.link():
            return False
        self.gta_karte(False, ue("Discord ist nicht eingerichtet"), ue("Geht im Hub auf der Seite Overlay"))
        return True

    def overlay_taste(self) -> None:
        """F7 in GTA (Wunsch 18.12.): Chat auf/zu – zu heißt nur ein dezenter Punkt, der bei Neuem aufleuchtet.
        Ist der Spiegel aus, schaltet F7 ihn (aufgeklappt) ein."""
        if self.discord_fehlt():
            return
        if not channel.an():
            channel.an_setzen(True)
            zu = False
        else:
            zu = not self.chat_overlay.eingeklappt
        channel.eingeklappt_setzen(zu)
        self.chat_overlay.einklappen(zu)
        self.fenster.aktualisieren()

    def commend_taste(self) -> None:
        """F11 in GTA: Spielerliste lesen und /commend unsichtbar schicken – Meldungen nur auf der Seite Crew."""
        if crew.commend_laeuft or channel._commend:
            return                                   # läuft schon – die Karte mit der Schnecke steht
        if self.discord_fehlt():
            return
        # 1.1.36: Geht es gerade nicht, sagt eine Karte über GTA warum – vorher stand das nur auf der Seite Crew,
        # in GTA sah es aus, als täte F11 nichts
        grund = ue("die Lobby-Suche läuft noch") if crew.laeuft else self.skript_grund()
        if grund:
            protokoll(f"F11: übersprungen – {grund}")
            crew._c_setzen(ue("Geht gerade nicht – {1}", grund), "warn")
            self.info(ue("Geht gerade nicht – {1}", grund), 3500)
            return
        if crew.commend(True):
            self.commend_laeuft_zeigen()
        self.fenster.aktualisieren()

    # --- 1.1.103 (Wunsch 23.12.): Sitzung voll -> Warteschlange abgelehnt, mit Ladeschnecke auf einen Platz warten ------
    def platz_wartet(self) -> None:
        if not hasattr(self, "_platz_uhr"):
            self._platz_uhr = QTimer(self)
            self._platz_uhr.timeout.connect(self._platz_tick)
        self._platz_karte()
        self._platz_uhr.start(500)
        self.fenster.aktualisieren()

    def _platz_laeuft(self) -> bool:
        return crew.wartet_auf_platz

    def _platz_karte(self) -> None:
        self.karte_laden(crew.platz_titel, crew.platz_text, lambda: crew.platz_text, self._platz_laeuft, ohne_ende=True)

    def _platz_tick(self) -> None:
        """Karte nur, solange GTA vorne ist (es kann Minuten dauern); nach einer anderen Karte (Commend …) kommt sie wieder."""
        if not crew.wartet_auf_platz:
            self._platz_uhr.stop()
            self.fenster.aktualisieren()
            return
        k = self.commend_karte
        vorne = winapi.gta_aktiv() or self.chat_eingabe.isVisible()
        if vorne and not k.isVisible():
            self._platz_karte()
        elif not vorne and k.isVisible() and k.ok is None and k._laeuft == self._platz_laeuft:
            k.weg()

    def platz_frei(self) -> None:
        """Weniger als 30 Spieler: Ton und neuer Versuch. Tippst du gerade oder läuft ein Skript, fragt crew gleich nochmal."""
        if not crew.wartet_auf_platz or crew.laeuft or crew.commend_laeuft or channel.sendet or channel._commend \
                or self.chat_eingabe.isVisible() or self.skript_grund():
            return
        haengt = crew._haengt
        if crew.beitreten(True, auto=True):
            protokoll("Crew: " + ("Discord gibt „Beitreten“ frei" if haengt else "Platz ist frei") + " – neuer Versuch")
            sounds.beitreten(True)
            self.karte_laden(ue("„Beitreten“ ist frei") if haengt else ue("Platz ist frei"), ue("Trete der Lobby bei …"), lambda: crew.meldung, lambda: crew.laeuft)
        self.fenster.aktualisieren()

    def karte_laden(self, titel: str, text: str, quelle, laeuft, ohne_ende: bool = False) -> None:
        """1.1.5: Karte mit Ladeschnecke oben über GTA (Commenden, Lobby beitreten) – das Ergebnis ersetzt sie."""
        g = winapi.gta_fenster()
        r = winapi.innen_rechteck(g) if g and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            self.commend_karte.laden(r, titel, text, quelle, laeuft, ohne_ende)

    def commend_laeuft_zeigen(self) -> None:
        """Wunsch 21.12.: gleich beim Start die Commend-Karte mit Ladeschnecke – das Ergebnis ersetzt sie."""
        g = winapi.gta_fenster()
        r = winapi.innen_rechteck(g) if g and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            self.commend_karte.laden(r, ue("Commende …"), ue("Spielerliste wird gelesen"),
                                     lambda: (crew.commend_meldung or "").lstrip("✓ ").strip(),
                                     lambda: crew.commend_laeuft)

    def jobwarp_klick(self) -> None:
        """Taste oder Knopf (Wunsch 01.01.); während es läuft: abbrechen"""
        g = self.skript_grund() or (ue("der Hub tritt gerade der Crew-Lobby bei") if crew.laeuft else "")
        if g and not jobwarp.laeuft:
            return self.jobwarp_ergebnis(False, ue("Kein Job-Warp"), ue("Gerade nicht: {1}", g))
        lief = jobwarp.laeuft
        jobwarp.starten()
        if not lief:
            self.karte_laden("Job-Warp", ue("Suche einen Bot …"), lambda: jobwarp.meldung, lambda: jobwarp.laeuft)
        self.fenster.aktualisieren()

    def teleport_klick(self, ziel) -> None:
        """Ziel im Fenster links angeklickt; None = Jobliste neu einlesen"""
        g = self.skript_grund() or (ue("der Hub tritt gerade der Crew-Lobby bei") if crew.laeuft else "") or gtastate.nicht_online()
        if g:
            self.gta_karte(False, ue("Teleporter"), ue("Gerade nicht: {1}", g))
            return
        self.chat_eingabe.abbrechen()                    # T zu, GTA nach vorne
        teleport.starten(ziel)
        self.karte_laden(ziel["title"] if ziel else ue("Teleporter"), ue("Suche einen Bot …") if ziel else ue("Öffne deine Jobliste …"), lambda: teleport.meldung, lambda: teleport.laeuft)

    def ingame_klick(self, was: str, womit) -> None:
        """Klick im Fenster links in GTA (Lib/ingamepanel.py)"""
        if was == "teleport":
            return self.teleport_klick(womit)
        g = self.skript_grund() or (ue("der Hub tritt gerade der Crew-Lobby bei") if crew.laeuft else "") or gtastate.nicht_online()
        if not g and was != "sonder" and ocr.sprache_fehlt():
            g = ue("die Texterkennung fehlt, der Reiter Autos im Hub installiert sie")
        if g:
            return self.gta_karte(False, "GTA Hub", ue("Gerade nicht: {1}", g))
        self.chat_eingabe.abbrechen()                    # Fenster zu, GTA nach vorne
        if was == "sonder":
            macros.sonderfahrzeug(womit)
        elif was == "liste":
            art, name = womit
            menulists.nehmen(art, name) if name else menulists.einlesen(art)
        else:
            cars.anfordern(*womit) if was == "auto" else cars.scannen()
            self.autos_karte(was == "auto")

    def autos_karte(self, bestellt: bool) -> None:
        """Was die Autos gerade machen, steht auch über GTA. Das Ergebnis ersetzt die Karte (autos_ergebnis)."""
        self.karte_laden(ue("Auto bestellen") if bestellt else ue("Garagen scannen"), ue("Esc 1 s halten = Abbruch"),
                         lambda: cars.meldung if bestellt else cars.fortschritt or cars.meldung, lambda: bool(cars.laeuft))

    def autos_ergebnis(self, ok: bool, text: str) -> None:
        self.gta_karte(ok, ue("Autos"), text)
        if self.fenster.isVisible() and not winapi.gta_aktiv():
            self.info(text, 4000)                        # steht kurz da und verschwindet wieder
        self.fenster.aktualisieren()

    def jobwarp_ergebnis(self, ok: bool, titel: str, text: str) -> None:
        self.gta_karte(ok, titel, text)
        jobwarp.meldung = text
        self.fenster.aktualisieren()

    def jobwarp_einfuegen(self) -> None:
        """Die Zwischenablage wird nur bei diesem Klick gelesen."""
        text = QApplication.clipboard().text()
        if not jobwarp.links(text):
            return self.jobwarp_eingefuegt(ue("Kein Steam-Profil kopiert. Die Adresse beginnt mit steamcommunity.com"))
        self.jobwarp_eingefuegt(ue("Lese die Profile …"))

        def lauf():
            neu, alt, weg = jobwarp.hinzufuegen(text)
            self.bote.jobwarp_liste.emit("  ·  ".join(t for n, t in ((neu, ue("{1} hinzugefügt", neu)), (alt, ue("{1} schon drin oder Liste voll", alt)),
                                                                  (weg, ue("{1} nicht gefunden", weg))) if n))
        threading.Thread(target=lauf, daemon=True, name="Job-Warp-Profile").start()

    def jobwarp_eingefuegt(self, text: str) -> None:
        jobwarp.meldung = text
        self.fenster.aktualisieren()

    def cashflow_taste(self) -> None:
        """F8 in GTA (Wunsch 20.12.): wie „Einmal einsammeln“ – Rückmeldung per Ton, weil man in GTA den Hub nicht
        sieht: hoch = geht los, doppelt = noch nicht fällig (Erinnerung gestellt), tief = geht gerade nicht."""
        def ton(art: str) -> None:
            threading.Thread(target=antisave._ton, args=(art,), name="F8-Ton", daemon=True).start()
        if cashflow.aktiv() or arenagrind.laeuft() or gtastart.laeuft or gtawindow.laeuft or macros.laeuft \
                or crew.laeuft or cars.laeuft:
            protokoll("F8: übersprungen – ein Skript läuft gerade")
            return ton("fehler")
        rest = cashflow.bis_cooldown_um()
        if rest and rest > 60000:
            protokoll(f"F8: Cashflow noch nicht fällig (noch {clock.dauer(rest)})")
            ton("erinnern")
        else:
            protokoll("F8: Cashflow einmal einsammeln")
            ton("an")
        self.start_modus_klick("einmal")

    def skript_grund(self) -> str:
        """1.1.36: Was gerade Tasten an GTA schickt (F10/F11 warten dann) – "" = nichts."""
        if cashflow.sequenz_aktiv:
            return ue("der Cashflow läuft")
        if arenagrind.laeuft():
            return ue("der Arena-Grind läuft")
        if gtastart.laeuft:
            return ue("der GTA-Start läuft noch")
        if gtawindow.laeuft:
            return ue("das Fenster wird umgeschaltet")
        if macros.laeuft:
            return ue("ein Makro läuft")
        if jobwarp.laeuft:
            return ue("der Job-Warp läuft")
        if teleport.laeuft:
            return ue("der Teleporter läuft")
        if cars.laeuft:
            return ue("die Autos werden gerade gelesen")
        return ""

    def gta_karte(self, ok: bool, titel: str, text: str) -> bool:
        """Karte über GTA (Stil der Commend-Meldung). False = GTA nicht sichtbar."""
        g = winapi.gta_fenster()
        r = winapi.innen_rechteck(g) if g and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            self.commend_karte.zeigen(r, ok, titel, text)
            return True
        return False

    # --- 1.1.36 (Wunsch 21.12.): keine Einladung -> im Chat höflich fragen, dann auf eine neue achten -------------
    def einladung_fragen_dialog(self) -> None:
        """Beitreten per Knopf fand keine Einladung: Ja/Nein im Hub."""
        if crew.schon_gefragt() or crew.laeuft:
            return
        if not frage(self.fenster, ue("Keine Einladung"),
                     ue("Im Crew-Chat höflich fragen, ob jemand eine Einladung zur aktuellen Sitzung postet?\n\n"
                        "„{1}“", crew.FRAGE_TEXT)):
            return
        self.einladung_erfragen()

    def einladung_erfragen(self) -> None:
        if crew.schon_gefragt():                       # höchstens alle 3 Minuten – nie nach Spam aussehen
            if not self.gta_karte(False, ue("Schon gefragt"), ue("Kommt eine Einladung, meldet sich der Hub")):
                self.info(ue("Schon im Chat gefragt – kommt eine, meldet sich der Hub"), 3000)
            return
        if not crew.einladung_erfragen():
            if not self.gta_karte(False, ue("Nicht gefragt"), ue("Der Chat kann gerade nicht senden")):
                self.info(ue("Die Frage ließ sich nicht senden"), 3000)
            return
        crew._setzen(ue("Im Chat nach einer Einladung gefragt – kommt eine, meldet sich der Hub"))
        karte = self.gta_karte(True, ue("Im Chat gefragt"), ue("Kommt eine Einladung, meldet sich der Hub"))
        # 1.1.80 (Wunsch 23.12.): die Nachricht gleitet vom grünen Kasten nach rechts unten in den Chat
        self.chat_overlay.fliegen(crew.FRAGE_TEXT, self.commend_karte if karte else None)
        if not karte:
            self.info(ue("Im Chat gefragt – kommt eine Einladung, meldet sich der Hub"), 3500)
        self._einladung_ab = channel.letzte_nr()
        self._einladung_bis = clock.jetzt() + crew.EINLADUNG_WARTEN
        if not hasattr(self, "_einladung_uhr"):
            self._einladung_uhr = QTimer(self)
            self._einladung_uhr.timeout.connect(self._einladung_tick)
        self._einladung_uhr.start(1000)               # nur Speicher lesen, kein Browser – kostet nichts
        self.fenster.aktualisieren()

    def _einladung_tick(self) -> None:
        if crew.laeuft or crew.wartet_auf_platz:       # inzwischen selbst beigetreten (F10 / Knopf)
            self._einladung_uhr.stop()
            return
        if clock.jetzt() > self._einladung_bis:
            self._einladung_uhr.stop()
            protokoll("Crew: nach dem Fragen kam keine Einladung (5 Min.)")
            return
        if not channel.einladung_neuer_als(self._einladung_ab):
            return
        self._einladung_uhr.stop()
        protokoll("Crew: Einladung ist da (nach dem Fragen im Chat)")
        crew._setzen(mit_tasten(ue("Einladung ist da – F10 in GTA oder „Crew-Lobby beitreten“")), "ok")
        sounds.beitreten(True)
        if not self.gta_karte(True, ue("Einladung ist da"), mit_tasten(ue("F10: beitreten"))):
            self.info(ue("Einladung ist da – „Crew-Lobby beitreten“"), 4000)
        self.fenster.aktualisieren()

    def beitreten_ergebnis(self, ok: bool, titel: str, text: str) -> None:
        """1.1.31: wie commend_ergebnis, aber mit dem weichen Beitritts-Ton. 1.1.44: Bietet die Karte „F10 nochmal:
        im Chat fragen“ an, läuft im Abzeichen ein Ring herunter; danach ist der Lobby-Beitritt abgebrochen."""
        frist = 0.0
        if crew.frage_offen():
            marke = crew.frage_bis
            frist = marke - clock.jetzt()
            QTimer.singleShot(int(frist) + 60, lambda: (crew.frage_ablaufen(marke), self.fenster.aktualisieren()))
        self.commend_ergebnis(ok, titel, text, ton=sounds.beitreten, frist=frist)

    def commend_ergebnis(self, ok: bool, titel: str, text: str, ton=None, frist: float = 0.0) -> None:
        """Commend fertig (F11 / Knopf): sanft-freudiger Ton bei Erfolg, sonst neutral – und eine Karte mit Rahmen
        über GTA (Wunsch 20.12.). Ist GTA minimiert oder zu, bleibt es beim Ton und der Meldung auf der Seite Crew."""
        (ton or sounds.commend)(ok)
        g = winapi.gta_fenster()
        r = winapi.innen_rechteck(g) if g and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            self.commend_karte.zeigen(r, ok, titel, text, frist)
        self.fenster.aktualisieren()

    def sprache_wechseln(self, s: str) -> None:
        """Fenster sofort neu aufbauen – Cashflow & Co. laufen weiter."""
        if s == language.aktiv:
            return
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or macros.laeuft:
            self.info(ue("Sprache wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        language.setzen(s)
        self.fenster_neu_bauen()
        self.overlay.beschriften()
        self.tray_menue_bauen()
        protokoll("Sprache: " + ("English" if s == "en" else "Deutsch"))

    def _groesse_geht(self) -> bool:
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or macros.laeuft:
            self.info(ue("Größe wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return False
        return True

    def groesse_frei(self, b: int, h: int) -> None:
        """1.1.0: am Rand gezogen oder von Windows angedockt -> in genau dieser Größe neu aufbauen."""
        if not self._groesse_geht():
            if not self.fenster.isMaximized():
                self.fenster.resize(BREITE, HOEHE + TB)
            return
        if not self.fenster.isMaximized():               # maximiert: nicht als Startgröße merken
            self._masse_merken(b, h)
        masse_setzen("", (b, h))
        self.fenster_neu_bauen()

    @staticmethod
    def _masse_merken(b: int, h: int) -> None:
        paths.daten_anlegen()
        ini.schreiben(language.INI, "Hub", "Fenstermasse", f"{b},{h}")

    def max_umschalten(self) -> None:
        """Maximieren bzw. zurück. Das Fenster entsteht gleich in der neuen Größe, das alte bleibt bis dahin stehen (29.12.)."""
        f = self.fenster
        if not self._groesse_geht():
            return
        if f.isMaximized():
            pos, b, h = getattr(self, "_vor_max", None) or (None, GROESSEN["mittel"][0], GROESSEN["mittel"][1] + TB)
            masse_setzen("", (b, h - TB))
            self.fenster_neu_bauen(maxi=False, pos=pos)
        else:
            self._vor_max = f.pos(), f.width(), f.height()
            geo = f.screen().availableGeometry()
            masse_setzen("", (geo.width(), geo.height() - TB))
            self.fenster_neu_bauen(maxi=True, pos=geo.topLeft())

    def update_reinschauen(self) -> None:
        """Beim Reintabben: höchstens alle 10 min bei GitHub nachsehen (eine kleine Anfrage)."""
        if update.git_ordner() or update.stand in ("sucht", "laedt", "fertig"):
            return
        if time.time() - (update.geprueft_um or 0) < UPDATE_REIN:
            return
        self._upd_naechste = time.monotonic() + UPDATE_NOCHMAL
        self._update_suchen()

    def thema_gemerkt(self) -> str:
        """Farbe, die in hub.ini steht (gilt ab dem nächsten Start)."""
        try:
            return ini.lesen(paths.daten("hub.ini"), "Hub", "Akzent", AKZENT_WAHL)
        except Exception:
            return AKZENT_WAHL

    def thema_wechseln(self, name: str) -> None:
        """1.1.29: Farbe Nachtgrün/Blau merken und den Hub neu starten (die Farben werden beim Start geladen).
        1.1.34 (21.12.: „bei ihm geht das Farbe wechseln nicht“): Läuft gerade Cashflow & Co., darf der Hub nicht neu
        starten – vorher stand dann nur kurz ein Hinweis da und es sah aus, als ginge es nicht. Jetzt: gemerkt, der Knopf
        zeigt „beim Neustart“. 1.2.1: Von selbst startet er dafür nicht mehr neu."""
        paths.daten_anlegen()
        ini.schreiben(paths.daten("hub.ini"), "Hub", "Akzent", name)
        if name == AKZENT_WAHL:                          # zurück zur laufenden Farbe: nichts zu tun
            self.fenster.aktualisieren()
            return
        if not self._neustart_frei():
            protokoll(f"Farbe gewählt: {name} – gilt ab dem nächsten Neustart")
            self.info(mit_tasten(ue("Farbe gemerkt – sie gilt ab dem nächsten Neustart (Umschalt+F12)")), 4000)
            self.fenster.aktualisieren()
            return
        protokoll(f"Farbe gewechselt: {name} – Hub startet neu")
        self.info(ue("Farbe gewechselt – Hub startet neu …"), 2500)
        self.neu_laden(nachgesehen=True)

    def _neustart_frei(self) -> bool:
        return not (cashflow.aktiv() or gtastart.laeuft or macros.laeuft or arenagrind.laeuft() or antisave.aktiv()
                    or self.ungespeichert() or crew.laeuft or crew.wartet_auf_platz
                    or channel.sendet)

    def groesse_wechseln(self, name: str) -> None:
        """Einstellungen -> Hub: Fenster in der neuen Größe neu aufbauen – Cashflow & Co. laufen weiter."""
        if GROESSEN[name] == (BREITE, HOEHE):
            return
        if not groesse_passt(name):
            self.info(ue("Diese Größe passt nicht auf deinen Bildschirm"), 3000)
            return
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or macros.laeuft:
            self.info(ue("Größe wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        paths.daten_anlegen()
        ini.schreiben(language.INI, "Hub", "Fenstergroesse", name)
        ini.schreiben(language.INI, "Hub", "Fenstermasse", "")
        masse_setzen(name)
        self.fenster_neu_bauen()
        protokoll("Fenstergröße: " + groesse_text(name))

    def skripte_frei_klick(self) -> None:
        """Einstellungen -> Hub: Seite „Skripte“ aktivieren (erst nach der Warnung) oder wieder ausblenden."""
        frei = not unlock.an()
        if cashflow.aktiv() or cashflow.hochfahren or gtastart.laeuft or macros.laeuft or arenagrind.laeuft() or bot.an or antisave.aktiv():
            self.info(ue("Geht, sobald kein Skript mehr läuft"), 3000)
            return
        if frei and not SkripteDialog(self.fenster).exec():
            return
        unlock.setzen(frei)
        protokoll("Skripte: " + ("aktiviert" if frei else "ausgeblendet"))
        self.fenster_neu_bauen()
        if frei:
            self.fenster.seite_zeigen("skripte")

    def _fenster_platzieren(self, f) -> None:
        """Wunsch 20.12.: Nach Umschalt+F12 / Neustart an derselben Stelle wie zuletzt. Ohne gemerkte Stelle (oder liegt
        sie auf keinem Bildschirm mehr): mittig auf dem Bildschirm, auf dem GTA läuft (sonst Hauptbildschirm)."""
        f._platziert = True
        pos = None
        try:
            x, y = (int(v) for v in ini.lesen(paths.daten("hub.ini"), "Hub", "Lage", "").split(","))
            sc = QApplication.screenAt(QPoint(x + f.width() // 2, y + 20))
            if sc is not None:                           # Titelleiste muss erreichbar sein
                geo = sc.availableGeometry()
                pos = QPoint(max(geo.left(), min(x, geo.right() + 1 - f.width())),
                             max(geo.top(), min(y, geo.bottom() + 1 - min(f.height(), geo.height()))))
        except ValueError:
            pass
        if pos is None:
            sc = None
            m = winapi.monitor_von(winapi.gta_fenster())  # Monitor von GTA (echte Pixel) -> passender Qt-Bildschirm
            if m:
                sc = next((q for q in QApplication.screens()
                           if (q.geometry().x(), q.geometry().y()) == (m[0], m[1])), None) \
                    or QApplication.screenAt(QPoint(m[0] + 20, m[1] + 20))
            geo = (sc or QApplication.primaryScreen()).availableGeometry()
            pos = QPoint(geo.x() + (geo.width() - f.width()) // 2, geo.y() + max(0, (geo.height() - f.height() - 32) // 2))
        f.move(pos)

    def lage_merken(self) -> None:
        """Stelle des Hub-Fensters merken (nach dem Verschieben, kurz verzögert)."""
        f = self.fenster
        if not getattr(f, "_platziert", False) or not f.isVisible() or f.isMinimized():
            return
        try:
            paths.daten_anlegen()
            ini.schreiben(paths.daten("hub.ini"), "Hub", "Lage", f"{f.x()},{f.y()}")
        except OSError:
            pass

    def fenster_neu_bauen(self, maxi: bool = None, pos: QPoint = None) -> None:
        """Gleiche Seite, gleiche Stelle (aber ganz auf dem Bildschirm), „Immer oben“ bleibt. Das alte Fenster geht erst weg,
        wenn das neue davor steht, und die Inhalte gleiten an ihren neuen Platz (Lib\\transition.py)."""
        alt = self.fenster
        maxi = alt.isMaximized() if maxi is None else maxi
        pos = pos or alt.pos()
        oben = winapi.ist_immer_oben(int(alt.winId()))
        sanft = alt.isVisible() and not alt.isMinimized()
        teile = aufnehmen(alt, Seite, (Griff, HubHinweis)) if sanft else {}
        neu = HubFenster(self, alt.seite)
        neu.weiter_wie(alt)
        self.fenster = neu
        geo = (QApplication.screenAt(pos + QPoint(20, 20)) or QApplication.primaryScreen()).availableGeometry()
        neu.move(max(geo.left(), min(pos.x(), geo.right() + 1 - neu.width())),
                 max(geo.top(), min(pos.y(), geo.bottom() + 1 - neu.height())))
        neu._platziert = True
        if maxi:
            neu.setWindowState(neu.windowState() | Qt.WindowState.WindowMaximized)
        gleiten = None
        if sanft:
            neu.aktualisieren()
            winapi.fenster_animation(int(neu.winId()), False)      # sonst zoomt Windows es zusätzlich herein
            gleiten = Uebergang(neu, teile, aufnehmen(neu, Seite, (Griff, HubHinweis)), alt.pos() - neu.pos())
        self.zeigen()
        if oben:
            winapi.immer_oben(int(neu.winId()), True)
        if gleiten:
            gleiten.setGeometry(neu.rect())
            gleiten.repaint()
            gleiten.los()
            QTimer.singleShot(400, lambda h=int(neu.winId()): winapi.fenster_animation(h, True))
        alt.hide()
        alt.deleteLater()

    # --- Cashflow ----------------------------------------------------------------
    def start_modus_klick(self, modus: str) -> None:
        """afk = dauerhaft (GTA zu: erst GTA starten) · einmal = ein Run, dann frei + Erinnerung ·
        selbst = nur die Zeit merken. Gesammelt wird erst, wenn 50 min seit dem letzten Einsammeln um sind."""
        if cashflow.aktiv():
            return
        if modus == "selbst":
            cashflow.selbst_gemacht()
            self.info(ue("✋ Gemerkt – der Hub erinnert dich um {1} Uhr",
                         time.strftime("%H:%M", time.localtime(cashflow.erinnerung))), 3000)
            self.fenster.aktualisieren()
            return
        if not winapi.gta_fenster() and (modus == "einmal" or gta.gta_da()):
            self.info(ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist") if gta.gta_da()
                      else ue("GTA ist zu – „Einmal einsammeln“ braucht ein laufendes GTA"))
            return
        if modus == "einmal":
            rest = cashflow.bis_cooldown_um()
            if rest and rest > 60000:                  # noch nicht fällig: nur erinnern, nichts drücken
                cashflow.erinnerung_stellen(cashflow.letzter_lauf + cashflow.INTERVALL / 1000)
                self.info(ue("Noch nicht fällig (noch {1}) – der Hub erinnert dich um {2} Uhr", clock.dauer(rest),
                             time.strftime("%H:%M", time.localtime(cashflow.erinnerung))), 3500)
                self.fenster.aktualisieren()
                return
        self.cashflow_starten(einmal=modus == "einmal")

    def fenster_afk_klick(self) -> None:
        """Chip „Strom sparen“"""
        if cashflow.aktiv():
            return
        cashflow.fenster_setzen(not cashflow.fenster_beim_afk)
        if cashflow.fenster_beim_afk and cashflow.wo() == "vorne":
            self._platz_da()
        self.fenster.aktualisieren()

    def _platz_da(self) -> None:
        """Nur ein Monitor und noch kein Platz gewählt: oben links, dann lässt er sich verschieben."""
        hm = gtawindow.haupt_monitor()
        if not gtawindow.ziel() and hm:
            gtawindow.speichern((hm[0], hm[1]))

    def wo_klick(self, wo: str) -> None:
        """Wo ist GTA beim AFK: "unsichtbar" | "fenster" | "vorne" (Tastatur, braucht keine Programme)."""
        if cashflow.aktiv() or cars.laeuft:
            self.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return
        if wo == "vorne":
            cashflow.set_modus("tastatur")
        elif not self.hintergrund_da():
            self.fenster.aktualisieren()
            return
        elif cashflow.modus == "controller" or cashflow.set_modus("controller"):
            cashflow.sichtbar_setzen(wo == "fenster")
            if wo == "fenster":
                self._platz_da()
        self.fenster.aktualisieren()

    def platz_klick(self) -> None:
        PlatzDialog(self).exec()
        self.fenster.aktualisieren()

    def cashflow_abbr_klick(self) -> None:
        """Linker Knopf unten: pausiert -> Fortsetzen, sonst laufenden Run abbrechen."""
        if cashflow.pausiert and cashflow.gestartet:
            if not cashflow.fortsetzen():
                self.info(ue("Der abgebrochene Run wird noch beendet. Versuch es gleich noch einmal."))
        else:
            cashflow.abbrechen()
        self.fenster.aktualisieren()

    def manuell_klick(self, art: str) -> None:
        """Knöpfe „Personal bestellen“ / „Safes leeren“: nur dieser Teil, sofort, dann frei (12.12.)."""
        if cashflow.aktiv():
            return
        if not winapi.gta_fenster():
            self.info(ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist") if gta.gta_da()
                      else ue("GTA ist zu – dafür muss GTA laufen"))
            return
        self.cashflow_starten(nur=art)

    def afk_klick(self) -> None:
        """Reiter „AFK“: nur online bleiben, ohne Runs (geht ohne GTA+). GTA zu -> startet es gleich mit."""
        if cashflow.aktiv():
            if cashflow.nur_afk and cashflow.pausiert:
                self.cashflow_abbr_klick()
            return
        if not winapi.gta_fenster() and gta.gta_da():
            self.info(ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist"))
            return
        self.cashflow_starten(ohne_runs=True)

    def afk_dauer_klick(self, stunden: int) -> None:
        if cashflow.aktiv() and cashflow.nur_afk:
            self.info(ue("Erst AFK stoppen"))
            return
        cashflow.afk_einstellen(stunden=stunden)
        self.fenster.aktualisieren()

    def afk_gta_zu_klick(self, an: bool) -> None:
        cashflow.afk_einstellen(gta_zu=an)

    def controller_bleibt_klick(self, an: bool) -> None:
        steamhold.echt_setzen(an)
        steamhold.echt_takt(gta.gta_laeuft(), winapi.gta_aktiv())
        self.info(ue("Dein Controller bleibt bei GTA, auch wenn ein anderes Fenster vorne ist") if an
                  else ue("Dein Controller geht jetzt an das Spiel, das vorne ist"), 3500)

    def cashflow_starten(self, einmal: bool = False, nur: str = "", ohne_runs: bool = False) -> None:
        if arenagrind.laeuft():
            self.info(ue("Arena-Grind läuft gerade – erst beenden"))
            return
        if not gta.gta_da() and gtastart.laeuft:
            self.info(ue("Der letzte GTA-Start wird noch beendet. Versuch es gleich noch einmal."))
            return
        if cashflow.stoppt() and cashflow.stopp_phase != "monitor":
            self.info(ue("GTA wird noch zurückgestellt. Versuch es gleich noch einmal."))
            return
        if cashflow.modus == "controller" and not self.hintergrund_da():
            self.fenster.aktualisieren()
            return
        if cashflow.modus == "tastatur":                 # GTA bleibt vorne – nichts vom Hub darüber
            self.platz_machen()
        if not cashflow.start(nur_einmal=einmal, nur=nur, ohne_runs=ohne_runs) and cashflow.status == "pad_fehler":
            self.controller_hilfe()
        self.fenster.aktualisieren()

    def platz_machen(self) -> None:
        """Skript mit Tastatur (Cashflow, Arena-Grind): GTA bleibt vorne, die Bilderkennung schaut
        auf den Bildschirm -> nichts darf über GTA liegen. "Immer oben" und Overlay solange weg."""
        if self.vorher:                                  # schon Platz gemacht (Cashflow -> Arena)
            return
        h = int(self.fenster.winId())
        self.vorher = {"oben": winapi.ist_immer_oben(h), "overlay": self.overlay.isVisible()}
        if self.vorher["oben"]:
            winapi.immer_oben(h, False)
        if self.vorher["overlay"]:
            self.overlay.hide()
        self.antisave_overlay()

    def bildschirm_wird_gelesen(self) -> bool:
        """Wunsch 20.12.: Der Chat stört den Cashflow nicht – dessen Texterkennung fotografiert das GTA-Fenster selbst
        (PrintWindow), nicht den Bildschirm; der GTA-Start seit 25.12. auch. Weg muss der Chat nur, wenn wirklich der
        Bildschirm gelesen wird: im Arena War."""
        return bool(self.vorher) and arenagrind.laeuft()

    def platz_zurueck(self) -> None:
        if not self.vorher or cashflow.aktiv() or arenagrind.laeuft():
            return
        if self.vorher["oben"]:
            winapi.immer_oben(int(self.fenster.winId()), True)
        if self.vorher["overlay"]:
            self.overlay.zeigen()
        self.vorher = None

    # --- Arena-Grind -------------------------------------------------------------
    def arena_segment_klick(self, gruppe, wert) -> None:
        arenagrind.form[gruppe] = wert
        arenagrind.geaendert = True
        self.fenster.aktualisieren()

    def arena_spieler_menue(self, slot: int) -> None:
        liste = arenagrind.spieler_liste()
        m = QMenu(self.fenster)
        for name, st in liste.items():
            m.addAction(name).triggered.connect(lambda _=False, n=name, s=st: self.arena_spieler_waehlen(slot, n, s))
        if liste:
            m.addSeparator()
        m.addAction(ue("+  Neuer Spieler …")).triggered.connect(lambda: self.spieler_dialog("", slot))
        from PySide6.QtGui import QCursor
        m.exec(QCursor.pos())

    def arena_spieler_waehlen(self, slot: int, name: str, st: str) -> None:
        f = arenagrind.form
        if slot == 1:
            f["h1_name"], f["h1_string"] = name, st
        else:
            f["h2_name"], f["h2_string"] = name, st
        arenagrind.geaendert = True
        self.fenster.aw.arena_liste_fuellen()
        self.fenster.aktualisieren()

    def arena_liste_aktion(self, was: str) -> None:
        name = self.fenster.aw.aw_liste.auswahl_text(0)
        if not name:
            self.info(ue("Erst einen Spieler in der Liste anklicken"))
            return
        if was == "bearbeiten":
            return self.spieler_dialog(name)
        if was in ("helper", "winner2"):
            return self.arena_spieler_waehlen(1 if was == "helper" else 2, name,
                                              arenagrind.spieler_liste().get(name, ""))
        if was == "loeschen":
            if not frage(self.fenster, ue("Arena-Grind"), ue("Spieler „{1}“ aus der Liste löschen?", name),
                         nein_vorwahl=True):
                return
            arenagrind.spieler_loeschen(name)
            self.fenster.aw.arena_liste_fuellen()
            self.info(ue("Gelöscht"))

    def arena_liste_kontext(self, pos) -> None:
        lv = self.fenster.aw.aw_liste
        it = lv.itemAt(pos)
        if not it:
            return
        lv.setCurrentItem(it)
        m = QMenu(lv)
        m.addAction(ue("Als Helper einsetzen")).triggered.connect(lambda: self.arena_liste_aktion("helper"))
        m.addAction(ue("Als Winner 2 einsetzen")).triggered.connect(lambda: self.arena_liste_aktion("winner2"))
        m.addSeparator()
        m.addAction(ue("Bearbeiten …")).triggered.connect(lambda: self.arena_liste_aktion("bearbeiten"))
        m.addAction(ue("Löschen")).triggered.connect(lambda: self.arena_liste_aktion("loeschen"))
        m.exec(lv.viewport().mapToGlobal(pos))

    def spieler_dialog(self, alt_name: str = "", slot: int = 0) -> None:
        SpielerDialog(self, alt_name, slot).show()

    def findtext_oeffnen(self) -> None:
        fehlt = arenagrind.findtext_oeffnen()
        if fehlt:
            hinweis(self.fenster, "GTA Hub", ue("FindText nicht gefunden:\n{1}", fehlt) + "\n\n"
                    + ue("(Das Werkzeug braucht AutoHotkey v1.)"), True)

    def arena_speichern_klick(self) -> None:
        arenagrind.speichern(dict(arenagrind.form))
        self.info(ue("Gespeichert – gilt ab dem nächsten Start") if arenagrind.laeuft() else ue("Gespeichert"))
        self.fenster.aktualisieren()

    def arena_start_klick(self) -> None:
        if arenagrind.laeuft():
            return
        e = dict(arenagrind.form)
        fehler = arenagrind.pruefe(e)
        if fehler:
            self.fenster.seite_zeigen("arena")
            hinweis(self.fenster, ue("Arena-Grind"), ue(fehler), True)
            return
        arenagrind.speichern(e)
        if cashflow.aktiv():
            if not frage(self.fenster, "GTA Hub", ue("Cashflow läuft noch und würde Arena-Grind stören.\n"
                                                     "Cashflow jetzt stoppen und Arena-Grind starten?")):
                return
            cashflow.stopp()
        self.platz_machen()
        arenagrind.starten()
        self.fenster.aktualisieren()

    # --- GTA starten / schließen ----------------------------------------------
    def gta_starten_klick(self) -> None:
        """GTA einfach starten, wie aus Steam bzw. Epic – ohne Cashflow, ohne Einstellungen.
        Doppelklick-Schutz: 60 s nach dem Klick nicht nochmal."""
        if gta.gta_da() or gtastart.laeuft or cashflow.hochfahren:
            self.info(ue("GTA läuft schon"))
            return
        if self.letzter_gta_start and time.monotonic() - self.letzter_gta_start < 60:
            self.info(ue("GTA startet schon …"))
            return
        epic = arenagrind.form["launcher"] == 1
        self.letzter_gta_start = time.monotonic()
        threading.Thread(target=self._gta_starten_los, args=(epic, "Knopf im Hub"), name="GTA starten", daemon=True).start()
        self.info(ue("GTA startet über {1} …", "Epic" if epic else "Steam"), 3000)

    def _gta_starten_los(self, epic: bool, wer: str) -> None:
        """Thread: ein vorgemerkter Steam-Wechsel dauert bis ~2 min, dann GTA über Steam bzw. Epic."""
        if not epic and not accounts.vor_gta_start(melden=lambda t: signals.info(t, 4000)):
            signals.info(ue("GTA nicht gestartet – {1}", accounts.fehler), 6000)
            protokoll(f"GTA-Start ({wer}) abgebrochen: " + accounts.fehler)
            return
        if "PlayGTAV.exe" in gtastart.offen():        # Reste nach einem Absturz: Steam meint sonst, GTA läuft noch
            grund = gtastart.zu_machen(epic)
            if grund:
                signals.info(ue("GTA nicht gestartet – {1}", grund), 6000)
                return
        try:
            os.startfile(gtastart.EPIC_URL if epic else f"steam://rungameid/{gtastart.STEAM_APP}")
        except OSError as e:
            signals.info(ue("GTA ließ sich nicht starten: {1}", str(e)), 4000)
            return
        protokoll(f"GTA gestartet über {'Epic' if epic else 'Steam'} ({wer})")

    # --- GTA Vollbild / Fenster (Knöpfe in der Seitenleiste) ---------------------
    def gta_modus_moeglich(self) -> tuple:
        """-> (Vollbild geht, Fenster geht) – erkannt am GTA-Fenster selbst (Rahmen/Größe)."""
        h = winapi.gta_fenster()
        if not h or self.gta_modus_laeuft or self.db_test_laeuft or cashflow.aktiv() or arenagrind.laeuft() \
                or macros.laeuft or gtastart.laeuft or winapi.weg(h):
            return False, False
        a = gtawindow.art(h)
        return a in ("fenster", "randlos"), a == "vollbild"

    def gta_modus_klick(self, ziel: str) -> None:
        voll, fen = self.gta_modus_moeglich()
        if not (voll if ziel == "vollbild" else fen):
            if self.gta_modus_laeuft:
                self.info(ue("GTA wird gerade umgestellt …"))
            elif not winapi.gta_fenster():
                self.info(ue("GTA läuft nicht"))
            elif cashflow.aktiv() or arenagrind.laeuft() or macros.laeuft or gtastart.laeuft:
                self.info(ue("Geht nicht, solange ein Skript läuft"))
            else:
                self.info(ue("GTA ist schon im Vollbild") if ziel == "vollbild" else ue("GTA ist schon im Fenster"))
            return
        self.gta_modus_laeuft = True
        self.fenster.aktualisieren()

        def lauf():
            from Lib import sendkeys, hotkeys
            grund = ""
            hotkeys.kuerzel.sperren("gtafenster", lambda: setattr(gtawindow, "abbruch", True))
            try:
                h = winapi.gta_fenster()
                if h and not winapi.ist_aktiv(h):
                    akt, fok, ank = holen_zeiten("fenster.", timings.FENSTER_SATZ["rein" if ziel == "fenster" else "raus"])
                    sendkeys.win_activate(h, akt)
                    if not sendkeys.win_wait_active(h, 5, fok):
                        grund = "GTA kam nicht nach vorne"
                    clock.schlafen(ank)
                if not grund:
                    sendkeys.reset_all_keys()
                    winapi.eingaben_sperren(True)
                    grund = gtawindow.von_hand(ziel)
            except Exception as e:
                grund = repr(e)
                protokoll(f"GTA-Fenster (Knopf): Fehler {e!r}")
            finally:
                winapi.eingaben_sperren(False)
                hotkeys.kuerzel.entsperren("gtafenster")
                self.gta_modus_laeuft = False
            if grund:
                signals.info(ue(grund), 5000)
            signals.aktualisieren()
        threading.Thread(target=lauf, name="GTA umschalten", daemon=True).start()
        self.info(ue("GTA wird umgestellt – Maus und Tastatur kurz gesperrt (Esc 1 s halten = abbrechen)"), 4000)

    # --- Seite Wartezeiten: angekreuzte Folgen testen ----------------------------------
    def folgen_testen(self, folgen: list, mal: int = 1) -> str:
        """Angekreuztes [(id, Satz, Schritte | None)] der Reihe nach an GTA – genau mit den Zeiten aus der Liste.
        Wie die Knöpfe Vollbild/Fenster: GTA nach vorne, Maus/Tastatur gesperrt, Esc 1 s = Abbruch."""
        if self.db_test_laeuft or self.gta_modus_laeuft:
            return ue("Läuft schon …")
        h = winapi.gta_fenster()
        if not h:
            return ue("GTA läuft nicht")
        if cashflow.aktiv() or arenagrind.laeuft() or macros.laeuft or gtastart.laeuft or gtawindow.laeuft:
            return ue("Geht nicht, solange ein Skript läuft")
        holen = holen_zeiten(folgen[0][0], folgen[0][1]) if folgen else (0, 0, 0)
        self._test_plan(folgen, mal, sum(holen) if not winapi.ist_aktiv(h) else 0)
        self.db_test_start = clock.jetzt()
        self.db_test_laeuft, self.db_test_abbruch, self.db_test_jetzt = True, False, None
        self.fenster.aktualisieren()
        protokoll(f"Debug: teste {mal}x " + ", ".join(f"{i} ({z}){'' if x is None else ' Schritte ' + ','.join(str(j + 1) for j in x)}"
                                              for i, z, x in folgen))
        threading.Thread(target=self._test_lauf, args=(h, folgen, mal, holen), name="Debug-Test", daemon=True).start()
        return ""

    def _test_plan(self, folgen: list, mal: int, vorlauf: float) -> None:
        """Für den Ladebalken: erwartete Dauer und wo jeder Schritt anfängt. vorlauf = GTA nach vorne holen (System)"""
        dauern = []                                       # je Schritt, eine Runde
        for id_, satz, auswahl in folgen:
            w = timings.holen(id_, satz)
            if isinstance(w, int):
                dauern.append(w + (2 * gtawindow.HALTEN if id_ == "fenster.warnung" else 0))
            else:
                dauern += [st[1] * (st[2] + st[3]) for j, st in enumerate(w) if auswahl is None or j in auswahl]
        gesamt = max(1, sum(dauern) * mal + vorlauf)
        marken, t = [], vorlauf
        for d in dauern * mal:
            marken.append(t / gesamt)
            t += d
        self.db_test_gesamt, self.db_test_marken = gesamt, marken if vorlauf else marken[1:]
        self.db_test_system = [(0.0, vorlauf / gesamt)] if vorlauf else []

    def _test_warte(self, ms: float) -> bool:
        ende = clock.jetzt() + ms
        while clock.jetzt() < ende:
            if self.db_test_abbruch:
                return False
            clock.schlafen(min(50, ende - clock.jetzt()))
        return True

    def _test_taste(self, taste: str, halten: float) -> None:
        from Lib import sendkeys
        sendkeys.send(timings.TASTEN[taste], False)
        self._test_warte(halten)
        sendkeys.send(timings.TASTEN[taste], True)

    def _test_lauf(self, h: int, folgen: list, mal: int, holen: tuple) -> None:
        """Eigener Thread. Endet er vorzeitig, steht der Grund in der Statuszeile."""
        from Lib import hotkeys, sendkeys
        hotkeys.kuerzel.sperren("debugtest", lambda: setattr(self, "db_test_abbruch", True))
        try:
            grund = self._test_nach_vorne(h, holen)
            if not grund:
                sendkeys.reset_all_keys()
                winapi.eingaben_sperren(True)
            for runde in range(mal):
                if grund:
                    break
                if mal > 1:
                    self.db_test_runde = f"{runde + 1}/{mal}"
                    signals.aktualisieren()
                grund = next((g for f in folgen if (g := self._test_folge(h, *f))), "")
        except Exception as e:
            grund = repr(e)
            protokoll(f"Debug: Test-Fehler {e!r}")
        finally:
            winapi.eingaben_sperren(False)
            hotkeys.kuerzel.entsperren("debugtest")
            self.db_test_laeuft = False
            self.db_test_runde = ""
            self.db_test_jetzt = None
        protokoll(f"Debug: Test {'fertig' if not grund else 'beendet: ' + grund}")
        self.db_test_ende = (ue(grund), "fehler" if grund != "Abgebrochen" else "warn") if grund else (
            ue("Fertig: {1}× gesendet", mal), "ok")
        signals.aktualisieren()

    def _test_nach_vorne(self, h: int, holen: tuple) -> str:
        """System: Aktivieren + bis vorne + Fokus + Ankommen (je Bereich) -> "" oder warum es nicht ging"""
        from Lib import sendkeys
        if winapi.ist_aktiv(h):
            return ""
        self.db_test_jetzt = ("", "system", None, "")
        signals.aktualisieren()
        sendkeys.win_activate(h, holen[0])
        da = sendkeys.win_wait_active(h, 5, holen[1])
        clock.schlafen(holen[2])
        return "" if da else "GTA kam nicht nach vorne"

    def _test_folge(self, h: int, id_: str, satz: str, auswahl) -> str:
        """Eine Folge abspielen -> "" oder warum sie abgebrochen ist"""
        w = timings.holen(id_, satz)
        if id_ == "fenster.warnung":                      # wie im echten Ablauf: Leertaste, warten, Hinweis bestätigen
            vorher = gtawindow.art(h)
            grund = self._test_schritte(id_, [["Space", 1, gtawindow.HALTEN, w]], None)
            hh = winapi.gta_fenster()
            if not grund and hh and gtawindow.art(hh) == vorher and winapi.gta_aktiv():     # noch nicht umgestellt: Enter
                self._test_taste("Enter", gtawindow.HALTEN)
            return grund
        if isinstance(w, int):
            return "" if self._test_warte(w) else "Abgebrochen"
        if auswahl is not None:                           # nur die angekreuzten Schritte
            w = [w[j] for j in auswahl if j < len(w)]
        return self._test_schritte(id_, w, auswahl)

    def _test_schritte(self, id_: str, schritte: list, auswahl) -> str:
        for si, (taste, n, halten, pause) in enumerate(schritte):
            self.db_test_jetzt = (self.db_test_runde, id_, auswahl[si] if auswahl is not None and si < len(auswahl) else si, taste)
            signals.aktualisieren()
            for _ in range(n):
                if self.db_test_abbruch:
                    return "Abgebrochen"
                if not winapi.gta_aktiv():
                    return "GTA ist nicht mehr vorne – abgebrochen"
                if taste:
                    self._test_taste(taste, halten)
                if not self._test_warte(pause):
                    return "Abgebrochen"
        return ""

    # --- Platz des GTA-Fensters (Einstellungen -> Hub) ---------------------------
    def gta_platz_setzen(self, x: int, y: int) -> None:
        gtawindow.speichern((x, y))
        protokoll(f"GTA-Fenster: neuer Platz ({x}, {y})")
        if gtawindow.verschoben():              # Cashflow läuft und GTA liegt schon draußen -> gleich hin
            h = gtawindow.hwnd
            dx, dy = gtawindow._sichtbarer_rand(h)
            gtawindow.schieben(h, x - dx, y - dy)

    def gta_platz_zuruecksetzen(self) -> None:
        if not gtawindow.gespeichert():
            return
        gtawindow.speichern(None)
        protokoll("GTA-Fenster: Platz zurückgesetzt (Standard: oben links auf dem 2. Monitor)")

    # --- Konten ---------------------------------------------------------------------
    def konto_klick(self, login: str, was: str) -> None:
        """Karte auf der Seite Konten: umbenennen oder wechseln (mit Rückfrage)."""
        alle = accounts.konten()
        k = next((x for x in alle if x["login"] == login), None)
        if not k:
            return
        if was == "name":
            neu, ok = QInputDialog.getText(self.fenster, ue("Konto umbenennen"),
                                           ue("Name im Hub (z. B. dein GTA-Name):"), text=k["name"])
            if ok and neu.strip():
                accounts.name_setzen(login, neu)
        else:
            self.konto_waehlen(login, umschalten=True)
            return
        self.fenster.aktualisieren()

    def konto_zuruecknehmen(self) -> None:
        accounts.zuruecknehmen()
        self.info(ue("Kein Kontowechsel mehr vorgemerkt"))
        self.fenster.aktualisieren()

    def konto_waehlen(self, login: str, umschalten: bool = False) -> None:
        """Konto wählen – immer erst nach Rückfrage: „Jetzt (neu) starten“ / „Später“ / „Abbrechen“.
        umschalten (Knopf auf der Karte): Vorgemerktes nochmal = zurücknehmen."""
        alle = accounts.konten()
        k = next((x for x in alle if x["login"] == login), None)
        if not k:
            return
        a = accounts.aktiv(alle) if accounts.steam_laeuft() else None
        n = accounts.naechstes()
        if a and a["login"] == login:              # angemeldetes Konto = Hierbleiben
            if n:
                self.konto_zuruecknehmen()
            return
        if n == login and umschalten:              # Knopf auf der Karte: Vorgemerktes nochmal = zurücknehmen
            self.konto_zuruecknehmen()
            return
        if not k["gemerkt"]:
            hinweis(self.fenster, ue("Konto in Steam anmelden"), ue(
                "Steam öffnen → oben links „Steam“ → „Konto wechseln …“ → „Konto hinzufügen“ → mit Passwort "
                "anmelden und „Angemeldet bleiben“ anhaken. Danach ist das Konto hier bereit."))
        else:
            laeuft = gta.gta_da()
            extra = ""
            if cashflow.aktiv():
                extra += "\n  •  " + ue("Cashflow wird gestoppt")
            if arenagrind.laeuft():
                extra += "\n  •  " + ue("Arena-Grind wird beendet (sonst startet es GTA gleich wieder)")
            jetzt = ue("Jetzt neu starten") if laeuft else ue("Jetzt starten")
            text = (ue("Mit „{1}“ spielen?", k["name"]) + "\n\n"
                    + (ue("„Jetzt neu starten“: GTA wird geschlossen, Steam auf dieses Konto umgestellt und GTA "
                          "gestartet – danach steuerst du selbst.") if laeuft else
                       ue("„Jetzt starten“: Steam wird auf dieses Konto umgestellt und GTA gestartet – danach "
                          "steuerst du selbst."))
                    + "\n" + ue("„Später“: gewechselt wird beim nächsten GTA-Start über den Hub.")
                    + ("\n\n" + ue("Wird beim Neustart beendet:") + extra if extra and laeuft else ""))
            wahl = auswahl(self.fenster, ue("Konto wechseln"), text, [jetzt, ue("Später"), ue("Abbrechen")])
            if wahl == 0:
                accounts.vormerken(login)
                self.konto_jetzt()
            elif wahl == 1:
                accounts.vormerken(login)
                self.info(ue("Nächster GTA-Start: {1}", k["name"]), 3000)
        self.fenster.aktualisieren()

    def konto_jetzt(self) -> None:
        """„Jetzt (neu) starten“: was an GTA hängt stoppen, dann im Thread GTA zu, Steam umstellen,
        GTA nur starten (Module\\accounts.py jetzt_neu_starten)."""
        if accounts.status or gtastart.laeuft or cashflow.hochfahren:
            self.info(ue("GTA startet gerade schon – das Konto kommt beim nächsten Start dran"), 4000)
            return
        if cashflow.aktiv():
            cashflow.stopp()
        if arenagrind.laeuft():
            arenagrind.beenden()
        self.letzter_gta_start = time.monotonic()

        def lauf():
            if not accounts.jetzt_neu_starten(melden=lambda t: signals.info(t, 4000)):
                signals.info(ue("GTA nicht gestartet – {1}", accounts.fehler), 6000)
            signals.aktualisieren()
        threading.Thread(target=lauf, name="Konto jetzt", daemon=True).start()

    def gta_minimieren_geht(self) -> str:
        """"" = GTA lässt sich jetzt minimieren, sonst warum nicht."""
        h = winapi.gta_fenster()
        if not h:
            return ue("GTA läuft nicht")
        if winapi.weg(h):
            return ue("GTA ist schon minimiert")
        if (cashflow.sequenz_aktiv or arenagrind.laeuft() or macros.laeuft or gtastart.laeuft or gtawindow.laeuft
                or getattr(self, "gta_modus_laeuft", False) or getattr(self, "db_test_laeuft", False)):
            return ue("Geht nicht, solange ein Skript Tasten schickt")
        return ""

    def gta_minimieren_klick(self) -> None:
        grund = self.gta_minimieren_geht()
        if grund:
            self.info(grund, 2000)
            return
        winapi.minimieren(winapi.gta_fenster())
        protokoll("GTA von Hand minimiert (Knopf)")
        self.fenster.aktualisieren()

    def gta_ton_klick(self) -> None:
        stumm = gtasound.umschalten()
        self.info(ue("🔇 GTA stumm") if stumm else ue("🔊 GTA-Ton wieder an"), 1500)
        self.fenster.aktualisieren()

    def chat_ton_klick(self) -> None:
        """Derselbe Schalter wie „Töne“ auf der Seite Overlay, nur schneller zu erreichen."""
        an = not channel.ton_an()
        channel.ton_setzen(an)
        protokoll("Chat-Töne: " + ("an" if an else "stumm"))
        if an:
            from Lib import sounds
            sounds.chat_neu()
        self.info(ue("🔊 Chat-Töne wieder an") if an else ue("🔇 Chat stumm"), 1500)
        self.fenster.aktualisieren()

    def controller_klick(self) -> None:
        """1.5.4: alle echten Controller aus – oder die in Windows abgeschalteten wieder an."""
        da, weg = controller.stand()
        ausgehend = controller.geht_aus()
        if controller.laeuft:
            return
        if not da and not weg and not ausgehend:
            self.info(ue("Gerade ist kein Controller angeschlossen"), 2000)
            return

        def lauf():
            try:
                if weg or ausgehend:
                    an, nicht = controller.einschalten()
                    text = (ue("Einschalten fehlgeschlagen. Nach einem Neustart des PCs ist er wieder an.") if nicht else
                            ue("Controller ist wieder frei – ist er schon aus, drück seine Taste") if ausgehend else
                            ue("Controller wieder an"))
                else:
                    aus, windows, nicht = controller.ausschalten()
                    text = (ue("Windows gibt den Controller gerade nicht frei. Versuch es gleich noch einmal.") if nicht else
                            ue("Controller aus – in ein paar Sekunden geht er wieder mit seiner eigenen Taste an")
                            if windows and controller.bluetooth else
                            ue("Controller aus – klicken oder neu einstecken schaltet ihn wieder ein") if windows else
                            ue("Controller ausgeschaltet"))
            except Exception as e:                       # nie den Hub mitreißen
                protokoll(f"Controller: Fehler {e!r}")
                text = ue("Ausschalten fehlgeschlagen, Details stehen im Protokoll")
            self.bote.controller_fertig.emit(text)
        threading.Thread(target=lauf, daemon=True, name="Controller aus").start()
        self.fenster.pad_zeigen("kommt" if weg or ausgehend else "geht")

    def _controller_fertig(self, text: str) -> None:
        self.info(text, 4000)
        self.fenster.aktualisieren()

    def gta_schliessen_klick(self) -> None:
        if not gta.gta_da():
            self.info(ue("GTA läuft gerade nicht"))
            return
        extra = ""
        if cashflow.aktiv():
            extra += "\n  •  " + ue("Cashflow wird gestoppt")
        if arenagrind.laeuft():
            extra += "\n  •  " + ue("Arena-Grind wird beendet (sonst startet es GTA gleich wieder)")
        text = ue("GTA und alles, was dazugehört, jetzt schließen?\n(Rockstar Launcher, Social Club, Epic-Launcher)") + ("\n" + extra if extra else "")
        if not frage(self.fenster, ue("GTA schließen"), text, warnung=True, nein_vorwahl=True):
            return
        if cashflow.aktiv():
            cashflow.stopp()
        if arenagrind.laeuft():
            arenagrind.beenden()
        gtastart.schliessen()
        self.info(ue("GTA wird geschlossen …"))
        QTimer.singleShot(3000, gtastart.nach_gta_ende)   # Einstellungen gleich zurück
        self.fenster.aktualisieren()

    # --- Anti-Save -------------------------------------------------------------
    def antisave_frage(self) -> None:
        """F9, während Anti-Save an ist (GTA läuft): GTA jetzt schließen – danach neu starten oder aus? Die Sperre
        bleibt an, bis GTA zu ist (GTA kann beim Beenden nichts speichern). Beim Schließen wird das GTA-Profil des
        angemeldeten Kontos geleert – nie das meistgespielte; hinein kommen nur dessen Einstellungen."""
        if self._as_frage or not antisave.aktiv():
            return
        self._as_frage = True
        try:
            alle = accounts.konten() if accounts.steam_laeuft() else []
            k = accounts.aktiv(alle) if alle else None
            h = next((x for x in alle if x["haupt"]), None)
            grund = accounts.leeren_moeglich(k)
            text = ue("Anti-Save ausschalten – GTA jetzt schließen?") + "\n\n"
            if grund:
                text += ue("GTA-Profil wird nicht geleert: {1}", grund)
            else:
                text += ue("Beim Schließen wird das GTA-Profil von {1} geleert – hinein kommen nur die Einstellungen "
                           "von {2} (Pausenmenü + Tasten).", k["name"], h["name"] if h else ue("deinem meistgespielten Konto"))
            text += "\n" + ue("Die Sperre bleibt an, bis GTA zu ist – dann geht Anti-Save aus.")
            text += "\n" + ue("Ablauf: erst schließen, wenn der Story-Modus geladen ist (Schritt 3).")
            if cashflow.aktiv():
                text += "\n  •  " + ue("Cashflow wird gestoppt")
            if arenagrind.laeuft():
                text += "\n  •  " + ue("Arena-Grind wird beendet (sonst startet es GTA gleich wieder)")
            wahl = auswahl(self.fenster, ue("Anti-Save aus"), text,
                           [ue("Schließen + neu starten"), ue("Schließen – GTA bleibt aus"), ue("Nicht schließen")],
                           warnung=True, vorwahl=2, oben=True, auf_fenster=winapi.gta_fenster())
        finally:
            self._as_frage = False
        if wahl == 2:                                  # nur ausschalten, GTA läuft weiter
            def aus():
                ok = antisave.aus("Taste")
                antisave._ton("aus" if ok else "fehler")
                signals.aktualisieren()
            threading.Thread(target=aus, name="Anti-Save aus", daemon=True).start()
            return
        if cashflow.aktiv():
            cashflow.stopp()
        if arenagrind.laeuft():
            arenagrind.beenden()
        protokoll("Anti-Save: GTA schließen" + (" und neu starten" if wahl == 0 else "") + " (F9)")
        threading.Thread(target=self._antisave_ende, args=(None if grund else k, wahl == 0),
                         name="Anti-Save Ende", daemon=True).start()
        self.info(ue("GTA wird geschlossen …"), 3000)

    def _antisave_ende(self, k, neu: bool) -> None:
        """Thread: GTA mit allem zu (wie „GTA schließen“), dann Anti-Save aus, Profil leeren, ggf. GTA starten."""
        try:
            grund = gtastart.zu_machen(True)           # auf Steam wartet er erst vor dem Neustart
            zu = not grund and not gta.gta_da()
            if zu:
                ok = antisave.aus("GTA geschlossen")
                antisave._ton("aus" if ok else "fehler")
            signals.aktualisieren()
            if not zu:
                signals.info(ue("GTA ließ sich nicht ganz schließen – Profil nicht geleert"), 6000)
                return
            gtastart.nach_gta_ende()
            if k:
                g = accounts.profil_leeren(k)
                signals.info(ue("GTA-Profil von {1} geleert – nur deine Einstellungen", k["name"]) if not g
                             else ue("GTA-Profil nicht geleert: {1}", g), 5000)
            if not neu:
                return
            epic = arenagrind.form["launcher"] == 1
            grund = gtastart.zu_machen(epic)                    # sonst „läuft bereits“
            if grund:
                signals.info(ue("GTA nicht gestartet – {1}", grund), 6000)
                return
            self.letzter_gta_start = time.monotonic()
            signals.info(ue("GTA startet über {1} …", "Epic" if epic else "Steam"), 3000)
            self._gta_starten_los(epic, "nach Anti-Save")
        except Exception as e:
            protokoll(f"Anti-Save: GTA schließen ging nicht ({e!r})")
            signals.info(ue("GTA ließ sich nicht schließen: {1}", str(e)), 6000)

    def bot_modul_klick(self, m: str, an: bool) -> None:
        bot.modul_setzen(m, an)
        self.fenster.aktualisieren()

    def bot_klick(self, an: bool) -> None:
        if an:
            if not bot.an and not self.text_da():        # ohne Texterkennung sieht er keine Einladung
                return
            if bot.starten():
                cashflow.gta_weg()
                n = sum(bot.module.values())
                self.info(ue("Bot an – {1} von {2} Modulen aktiv", n, len(bot.module)) if n else
                          ue("Bot an, aber alle Module sind aus – schalte im Reiter Bot ein, was er machen soll"), 3000 if n else 5000)
        else:
            bot.stoppen()
        self.fenster.aktualisieren()

    def antisave_klick(self, an: bool) -> None:
        if an == antisave.aktiv():
            return
        if an and not winapi.gta_fenster():
            self.info(ue("GTA läuft nicht – Anti-Save geht nur mit GTA"))
            return

        def lauf():
            ok = antisave.an() if an else antisave.aus("Knopf")
            if not ok:
                signals.info(ue(antisave.fehler), 3500)
            signals.aktualisieren()
        threading.Thread(target=lauf, name="Anti-Save", daemon=True).start()

    # --- Nacht-Extras + Controller-Schalter ------------------------------------
    def nacht_klick(self, wer: str, was: str) -> None:
        name = extensions.NAMEN[was]
        if not extensions.bereit(was):                # Wunsch 24.12.: erst erklären, dann einrichten
            if auswahl(self.fenster, name, ue(extensions.WOFUER[was]) + "\n\n"
                       + ue("Dafür brauchst du das kostenlose Programm {1}. Der Hub zeigt dir Schritt für Schritt, wie du es "
                            "einrichtest.", name),
                       [ue("Schritte ansehen"), ue("Später")]) == 0:
                self.fenster.erweiterungen_zeigen()
            return
        an = not nightmode.angehakt(wer, was)
        nightmode.setzen(wer, was, an)
        if nightmode.aktiv(wer):                             # Skript läuft schon: der Haken wirkt sofort
            nightmode.nachziehen(wer)
            t = ((ue("Die Lüfter werden jetzt leise") if an else ue("Die Lüfter laufen jetzt wieder normal")) if was == "luefter"
                 else ue("Das RGB-Licht geht jetzt aus") if an else ue("Das RGB-Licht geht jetzt wieder an"))
        elif was == "luefter":
            t = (ue("Beim Skript-Start werden die Lüfter leise, nach dem Stoppen laufen sie wieder wie vorher")
                 if an else ue("FanControl bleibt, wie es ist"))
        else:
            t = (ue("Beim Skript-Start geht das RGB-Licht aus, beim Stoppen wieder an")
                 if an else ue("Das RGB-Licht bleibt, wie es ist"))
        self.info(t, 3500)
        self.fenster.aktualisieren()

    def erweiterung_knopf(self, was: str, knopf: str) -> None:
        if knopf == "testen":
            grund = nightmode.testen(was)
            self.info(ue(grund) if grund else ue("Die Lüfter werden für 20 Sekunden leise") if was == "luefter"
                      else ue("Gleich geht das Licht aus und nach etwa 25 Sekunden wieder an"), 4000)
        else:
            try:
                os.startfile(extensions.naechster(was)[1])
            except OSError as e:
                self.info(ue("Ließ sich nicht öffnen: {1}", e), 4000)
        self.fenster.aktualisieren()

    # --- Controller ------------------------------------------------------------
    def hintergrund_da(self) -> bool:
        """Beide Programme installiert? Sonst geht das Fenster auf, das sie erklärt und installiert."""
        if self.paket_da() and os.path.exists(paths.DLL):
            return True
        HintergrundDialog(self).exec()
        self._paket = (0.0, False)
        return self.paket_da() and os.path.exists(paths.DLL)

    def text_da(self) -> bool:
        """Kann der Hub GTA lesen? Sonst geht das Fenster auf, das die Texterkennung installiert (1.7.8)."""
        if ocrsetup.da():
            return True
        ocrsetup.TextDialog(self.fenster).exec()
        return ocrsetup.da()

    def controller_hilfe(self) -> None:
        """Der virtuelle Controller ließ sich nicht einstecken."""
        if self.hintergrund_da():
            hinweis(self.fenster, ue("Hintergrundsteuerung"),
                    ue("Der virtuelle Controller lässt sich gerade nicht einstecken. Starte den PC einmal neu, dann geht es meistens wieder.")
                    + ("\n\n" + ue(cashflow.pad_fehler) if cashflow.pad_fehler else ""))

    # --- Neu laden / Beenden ---------------------------------------------------
    def neu_laden(self, nachgesehen: bool = False) -> None:
        """Umschalt+F12: Hub neu starten, damit geänderte Dateien geladen werden. Nie mitten in
        etwas Laufendem."""
        if cashflow.aktiv() or gtastart.laeuft or macros.laeuft or arenagrind.laeuft():
            self.info(ue("Neu starten geht erst, wenn Cashflow, GTA-Start bzw. Arena-Grind gestoppt ist"), 3000)
            return
        if antisave.aktiv():                             # Neustart würde die Sperre aufheben
            self.info(ue("Neu starten geht erst, wenn Anti-Save aus ist"), 3000)
            return
        if self.ungespeichert():
            self.info(ue("Erst deine GTA-Einstellungen speichern oder verwerfen"), 3000)
            return
        if update.stand == "neu" and not update.git_ordner():
            protokoll(f"Umschalt+F12: installiere erst das Update auf {update.neueste}")
            self._update_starten()                       # startet danach selbst neu (update_fertig)
            return
        if not nachgesehen and not update.git_ordner() and update.stand not in ("laedt", "fertig"):
            # Wunsch 18.12.: Umschalt+F12 holt die neueste Version – erst kurz bei GitHub nachsehen
            self.info(ue("Suche nach Updates …"), 2500)
            def nachsehen():
                if update.pruefen() == "neu":
                    protokoll(f"Umschalt+F12: Update auf {update.neueste} gefunden – installiere")
                    if update.installieren():
                        self.bote.update_fertig.emit()
                        return
                self.bote.neustart_ohne_update.emit()
            threading.Thread(target=nachsehen, daemon=True, name="Update-Umschalt-F12").start()
            return
        fehler = self.neu_starten(not self.fenster.isVisible())
        if fehler:
            protokoll("Neu starten abgebrochen – Fehler im Code: " + fehler.replace("\n", " | "))
            self.info(ue("Nicht neu gestartet – Fehler im Code:") + "\n" + fehler, 8000)
            return
        protokoll("Hub wird neu gestartet (Umschalt+F12)")

    def beenden(self) -> None:
        if cashflow.aktiv() or arenagrind.laeuft() or self.ungespeichert() or antisave.aktiv():
            self.zeigen()
        if antisave.aktiv() and not frage(self.fenster, "GTA Hub", ue("Anti-Save ist an und wird beim Beenden "
                                                                     "ausgeschaltet – GTA speichert dann wieder.\n"
                                                                     "Wirklich beenden?")):
            return
        if cashflow.aktiv() and not frage(self.fenster, "GTA Hub", ue("Cashflow läuft noch.\nWirklich beenden?")):
            return
        if arenagrind.laeuft() and not frage(self.fenster, "GTA Hub", ue("Arena-Grind läuft noch und wird mit "
                                                                         "beendet.\nWirklich beenden?")):
            return
        if self.ungespeichert() and not frage(
                self.fenster, "GTA Hub", ue("Deine GTA-Einstellungen haben ungespeicherte Änderungen.\n"
                                            "Trotzdem beenden (Änderungen gehen verloren)?"), nein_vorwahl=True):
            return
        self.schliessen("Menu")

    def schliessen(self, grund: str) -> None:
        if self.beendet:
            return
        self.beendet = True
        self.app.setProperty("grund", grund)
        self.tray.hide()
        self.app.quit()


# ==============================================================================
# SPIELER-DIALOG
# ==============================================================================
