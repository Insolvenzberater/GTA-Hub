"""Das Hub-Fenster, das Mini-Overlay und das Tray-Symbol.

Aufbau wie im alten Hub, Größe wählbar (860 x 620, 1600 x 900, 1920 x 1080 – siehe GROESSEN): links Steam-Konto und
Navigation, rechts die Seiten (Cashflow, Arena-Grind, Makros, Anti-Save, Konten, Einstellungen). Alle 500 ms wird die Anzeige aus dem
Zustand der Module neu gesetzt. Die Module laufen in eigenen Threads und hängen nicht am
Fenster – Sprachwechsel baut das Fenster einfach neu.
"""
import collections
import math
import html
import os
import subprocess
import threading
import time

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPoint, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation, Signal
from PySide6.QtGui import QAction, QBrush, QColor, QConicalGradient, QFontMetricsF, QIcon, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFrame, QInputDialog, QLabel, QLineEdit, QMenu, QProgressBar, QStyledItemDelegate,
                               QStyleOptionViewItem, QSystemTrayIcon, QTextBrowser, QWidget)

from Module import (antisave, arenagrind, arenawar, autos, bot, cashflow, crew, erweiterungen, fahrzeuge, gtaeinstellungen, gtafenster, gtastart, gtatasten, gtaton, kanal, karte,
                    konten, makros, nacht, webkanal)
from . import changelog, gta, ini, klang, pfade, sicherung, signale, sprache, steamfest, timings, update, winapi, zeit
from .version import VERSION
from .chatoverlay import CommendMeldung, InfoMeldung, KartenGriff, KartenHalter, ChatEingabe, ChatOverlay, KartenLeiste, Minimap, schluessel as chat_schluessel
from .gtaseite import GtaSeite
from .protokoll import protokoll
from .sprache import ue
from .karten import (KONTO, CloudKachel, Griff, Haken, HubBanner, Karte, Kachel, Knopf, glyphe, symbol_schrift, KontoKarte, ListenTafel, MenueKachel, ModulWahl, Navigation, Plakette, ProfilKarte, ReiterFeld, Schalter, SuchFeld, Taste,
                     TastenKachel, TastenTafel, Titelleiste, beschriften, glyphe, symbol_schrift)
from .startteile import Ablauf, Chip, Klein, NachtChip, StartKnopf, Wahl, WahlKarte
from .ui import A, MODERN
from .ui import (F, AKZENT_WAHL, chat_hintergrund, nacht_stil, Balken, Feld, Liste, MonitorAnsicht, StringFeld, Text, auswahl, dunkel, frage, hinweis, schrift,
                 zeilenhoehe)

# Fenstergröße (Einstellungen -> Hub, Wunsch 12.12.). "klein" = das Fenster bis 1.0.0. In den großen bleiben Schrift,
# Knöpfe und Felder so groß wie dort, dazu kommt Freiraum – nur Listen und Textfelder wachsen mit (nicht strecken).
GROESSEN = {"klein": (860, 620), "mittel": (1600, 900), "gross": (1920, 1080)}
GAP = 11


MIN_B, MIN_H = GROESSEN["klein"]
TB = 32                                  # 1.1.1: Höhe der eigenen Titelleiste (über dem Layout)


def stufe(b: int, h: int) -> str:
    """1.1.0: frei gezogenes Fenster -> welche Layout-Stufe (Schrift, Abstände) passt."""
    if b < 1300 or h < 840:
        return "klein"
    return "gross" if b >= 1880 and h >= 1040 else "mittel"


def masse_setzen(name: str, masse: tuple = None) -> None:
    """Maße für das nächste Bauen setzen (das offene Fenster bleibt, bis es neu gebaut wird).
    masse = (Breite, Höhe) eines frei gezogenen Fensters – dann wählt stufe() die Layout-Werte."""
    global GROESSE, BREITE, HOEHE, CX, CW, SP, GW, X1, X2, X3, HALB, XH, BY, OBEN
    if masse:
        BREITE, HOEHE = max(MIN_B, int(masse[0])), max(MIN_H, int(masse[1]))
        GROESSE = stufe(BREITE, HOEHE)
    else:
        GROESSE = name if name in GROESSEN else "mittel"
        BREITE, HOEHE = GROESSEN[GROESSE]
    klein = GROESSE == "klein"
    CX = 204 if klein else 234                      # Inhalt beginnt rechts der Navigation
    CW = BREITE - CX - (28 if klein else 56)        # volle Breite: Listen, Textfelder
    # 3 Spalten über die ganze Breite – auch groß (12.12.: eine leere rechte Hälfte sah „leer“ aus).
    # Nur die Breite wächst mit, Knopfhöhen und Schrift bleiben wie im kleinen Fenster.
    SP = (CW - 2 * GAP) // 3                        # Spalte: Knöpfe, Kacheln
    GW = 3 * SP + 2 * GAP                           # Breite der 3 Spalten
    X1, X2, X3 = CX, CX + SP + GAP, CX + 2 * (SP + GAP)
    HALB = (CW - 8) // 2                            # 2er-Knopfreihe
    XH = CX + HALB + 8                              # x des 2. Knopfs darin
    BY = HOEHE - (108 if klein else 132)            # y der Knopf-Reihe unten
    OBEN = 18 if klein else 34                      # y der Seitentitel




def je(klein, sonst, gross=None):
    """Layout-Wert: der alte für 860 x 620, sonst der für 1600 x 900 (und 1920 x 1080, wenn nicht eigens
    angegeben). Die großen Werte verteilen die Zeilen über die ganze Höhe, statt unten Fläche frei zu lassen."""
    if GROESSE == "klein":
        return klein
    return gross if gross is not None and GROESSE == "gross" else sonst


def groesse_text(name: str) -> str:
    b, h = GROESSEN[name]
    return f"{b} × {h}"


def groesse_passt(name: str) -> bool:
    """Passt das Fenster samt Titelleiste auf den Hauptbildschirm (ohne Taskleiste)?"""
    b, h = GROESSEN[name]
    geo = QApplication.primaryScreen().availableGeometry()
    return b <= geo.width() and h + 40 <= geo.height()


def groesse_laden() -> None:
    """Gespeicherte Größe; passt sie nicht (anderer Bildschirm), die größte, die passt."""
    try:                                                 # 1.1.0: frei gezogene Größe
        b, h = (int(v) for v in ini.lesen(sprache.INI, "Hub", "Fenstermasse", "").split(","))
        geo = QApplication.primaryScreen().availableGeometry()
        if b <= geo.width() and h + 40 <= geo.height():
            masse_setzen("", (b, h))
            return
    except ValueError:
        pass
    name = ini.lesen(sprache.INI, "Hub", "Fenstergroesse", "mittel")
    reihe = ["gross", "mittel", "klein"]
    if name not in reihe:
        name = "mittel"
    for n in reihe[reihe.index(name):]:
        if groesse_passt(n) or n == "klein":
            name = n
            break
    masse_setzen(name)


masse_setzen("mittel")
AKZENT = {"crew": F.TUERKIS, "cashflow": F.GRUEN, "arena": F.VIOLETT, "makros": F.BLAU, "autos": F.ORANGE_HELL,
          "antisave": F.ROT, "konten": F.GELB, "bot": F.TUERKIS,
          "debug": F.GRAU, "einstellungen": F.ORANGE, "erweiterungen": F.ORANGE, "gtatasten": F.ORANGE}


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
    chat_eingabe = Signal()          # T in GTA: Eingabe für den Crew-Kanal
    chat_rad = Signal(int)           # Mausrad bei offener Eingabe (vom Maus-Hook)
    antisave_frage = Signal()        # F9 bei Anti-Save an: GTA schließen?
    overlay_taste = Signal()         # F7 in GTA: Chat-Overlay ein/aus (Wunsch 18.12.)
    beitreten_taste = Signal()       # F10 in GTA: Crew-Lobby beitreten (Wunsch 18.12.)
    update_fertig = Signal()         # Update entpackt -> neu starten
    minimap_neu = Signal()           # 1.1.57: Minimap-Bild im Hintergrund gespeichert -> anzeigen
    neustart_ohne_update = Signal()  # Umschalt+F12: nachgesehen, kein Update -> normal neu starten
    commend_taste = Signal()         # F11 in GTA: Crew commenden (Wunsch 18.12.)
    cashflow_taste = Signal()        # F8 in GTA: Cashflow einmal einsammeln (Wunsch 20.12.)
    commend_ergebnis = Signal(bool, str, str)   # Commend fertig: (gesendet, Titel, Text) -> Ton + Karte über GTA
    beitreten_ergebnis = Signal(bool, str, str)  # 1.1.5: Beitreten fertig -> Ton + Karte über GTA
    standbild = Signal()             # 1.1.68: Standbild von Discord zeigen/wegnehmen – der Auftrag liegt in StandBild.auftraege
    platz_wartet = Signal()          # 1.1.103: Sitzung voll, Warteschlange abgelehnt -> Karte mit Ladeschnecke
    platz_frei = Signal()            # … Platz ist frei -> Ton + neuer Versuch
    einladung_fragen = Signal()      # 1.1.36: Beitreten per Knopf fand keine Einladung -> im Chat fragen?


# Zahlenfelder der Seite Debug: frei = hell mit Rahmen (lädt zum Eintippen ein), gesperrt = flach und gestrichelt
DB_FELD_STIL = (f"QLineEdit {{ background: #1E2128; color: #{F.WEISS}; border: 1px solid #33363F; border-radius: 9px;"
                f" font-weight: 600; padding: 0 4px; }}"
                f"QLineEdit:hover {{ border: 1px solid #3F6F86; }}"
                f"QLineEdit:focus {{ border: 1px solid #{F.TUERKIS}; background: #18232A; }}"
                f"QLineEdit:disabled {{ background: transparent; color: #{F.AUS}; border: 1px dashed #{F.AKTIV}; }}")
DB_FELD_STIL = nacht_stil(DB_FELD_STIL)


DB_HAKEN_BG = "1F5A32"            # angekreuzte Zeilen (Seite Debug)
DB_OHNE_SUMME = {"fenster.verwerfen", "cashflow.fokus_minimiert", "fenster.sys_takt", "fenster.sys_limit",
                 "cashflow.sys_lesen", "cashflow.sys_leer", "cashflow.sys_belegt", "cashflow.sys_navi",
                 "cashflow.sys_fertig", "cashflow.sys_pruef", "cashflow.sys_nochmal",
                 "fenster.sys_zurueck", "fenster.sys_aktivieren", "fenster.sys_fokus", "fenster.sys_ankommen",
                 "autos.sys_aktivieren", "autos.sys_fokus", "autos.sys_takt", "autos.sys_anruf", "autos.sys_menue",
                 "autos.sys_navi", "autos.sys_tipp", "autos.sys_ruhe", "autos.hoch", "autos.zurueck", "autos.s_runter", "autos.s_hoch",
                    "autos.interaktion"}  # nur manchmal / Höchstzeiten


def holen_zeiten(id_: str, satz: str) -> tuple:
    """Systemzeiten, mit denen GTA nach vorne geholt wird – je nach Bereich der Folge:
    (nach dem Aktivieren, nachdem es vorne ist, bis es Tasten nimmt)."""
    w = timings.wert
    if id_.startswith("cashflow."):
        return w("cashflow.sys_aktivieren", satz), w("cashflow.sys_fokus", satz), w("cashflow.fokus", satz)
    if id_.startswith("makro."):
        return w("makro.sys_aktivieren", timings.MAKRO_SATZ), 0, 0
    return w("fenster.sys_aktivieren", satz), w("fenster.sys_fokus", satz), w("fenster.sys_ankommen", satz)


class SchrittBalken(QWidget):
    """Ladebalken der Seite Debug: grüne Füllung, schwarze Striche an den Übergängen von einem Schritt zum
    nächsten. Die Füllung blitzt auf, wenn sie einen Strich erreicht – am hellsten genau auf dem Strich."""
    VOR_MS, NACH_MS = 450, 250       # so lange vor dem Strich langsam heller, danach wieder ab

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.anteil = 0.0
        self.marken = []              # Anteile 0..1, an denen ein neuer Schritt beginnt
        self.system = []              # (von, bis) als Anteile: feste Systemzeiten (türkis)
        self.gesamt = 1.0             # ms für den ganzen Balken

    def setzen(self, anteil: float, marken: list, gesamt: float = 1.0, system: list = ()) -> None:
        self.anteil = max(0.0, min(1.0, anteil))
        self.marken = marken
        self.gesamt = max(1.0, gesamt)
        self.system = list(system)
        self.update()

    def helligkeit(self) -> float:
        """0..1 – weich ansteigend bis genau auf den Strich (1), danach weich abfallend. Die Welle reicht
        höchstens bis zur Hälfte des Abstands zum Nachbarstrich, damit sie nie dauernd an ist."""
        import math
        t = self.anteil * self.gesamt
        ms = [m * self.gesamt for m in self.marken]
        best = 0.0
        for i, m in enumerate(ms):
            vor = min(self.VOR_MS, (m - ms[i - 1]) * 0.6 if i else self.VOR_MS)
            nach = min(self.NACH_MS, (ms[i + 1] - m) * 0.4 if i + 1 < len(ms) else self.NACH_MS)
            d = t - m
            if -vor < d <= 0:
                x = 1 + d / vor
            elif 0 < d < nach:
                x = 1 - d / nach
            else:
                continue
            best = max(best, 0.5 - 0.5 * math.cos(math.pi * x))     # weich (Kosinus), kein Sprung
        return best

    def paintEvent(self, _e) -> None:
        from PySide6.QtGui import QColor, QPainter, QPainterPath
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        rahmen = QPainterPath()
        rahmen.addRoundedRect(0, 0, w, h, h / 2, h / 2)
        p.setClipPath(rahmen)
        p.setPen(Qt.PenStyle.NoPen)
        p.fillRect(0, 0, w, h, QColor("#" + F.LINIE))
        for von, bis in self.system:              # Systemzeit, noch nicht erreicht: dunkles Türkis
            p.fillRect(int(w * von), 0, max(1, int(w * (bis - von))), h, QColor("#" + F.TUERKIS_BG))
        b = self.helligkeit()                     # grün -> hellgrün, am hellsten auf dem Strich
        g0, g1 = (0x4A, 0xDE, 0x80), (0xA7, 0xF3, 0xC0)
        voll = int(w * self.anteil)
        p.fillRect(0, 0, voll, h, QColor(*(int(a + (z - a) * b) for a, z in zip(g0, g1))))
        for von, bis in self.system:              # Systemzeit, erreicht: Türkis
            x0, x1 = int(w * von), min(voll, int(w * bis))
            if x1 > x0:
                p.fillRect(x0, 0, x1 - x0, h, QColor("#" + F.TUERKIS))
        p.setBrush(QColor(0, 0, 0, 200))
        letzte = -9
        for m in self.marken:                     # Striche, nicht dichter als alle 3 px
            x = int(w * m)
            if 1 < x < w - 2 and x - letzte >= 3:
                p.fillRect(x - 1, 0, 2, h, QColor(0, 0, 0, 200))
                letzte = x
        p.end()


DB_BAUM = Qt.ItemDataRole.UserRole + 1     # Führungslinie: "start" (offene Folge) / "mitte" / "ende" (Kinder)
DB_BAUM_FARBE = Qt.ItemDataRole.UserRole + 4
DB_EINRUECKEN = Qt.ItemDataRole.UserRole + 3  # Systemzeile unter einer Folge: Text hinter die Führungslinie
DB_GRUPPE = Qt.ItemDataRole.UserRole + 5   # blauer Balken: (Titel, Zusatz) – selbst gezeichnet
DB_ZU = Qt.ItemDataRole.UserRole + 6       # blauer Balken eingeklappt?
DB_KOPF = Qt.ItemDataRole.UserRole + 7     # Folge-Zeile ("kopf") / Einzelwert ("wert"): Verlauf + Nummern-Plakette
DB_SUMME = Qt.ItemDataRole.UserRole + 2    # blauer Balken: Gesamtzeit (rechts, unter „Pause“)
DB_PFEIL_X = (21, 46)                      # Klickbereich des ▾/▸ einer Folge (hinter dem Kästchen)


class DebugListe(Liste):
    """Liste der Seite Debug: Unterordnung als durchgehende, abgerundete Führungslinie unter dem ▾ der
    Folge – gezeichnet über die ganze Zeilenhöhe, damit nichts abgeschnitten aussieht."""

    def drawRow(self, maler, option, index) -> None:
        """Unterordnung als glatte Schiene links unter dem ▾: gerade, ohne Kappen und Abzweige, läuft am
        letzten Kind sanft aus."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QLinearGradient
        super().drawRow(maler, option, index)
        if index.siblingAtColumn(0).data(DB_KOPF):
            self.kopf_titel(maler, option, index.siblingAtColumn(0))
        baum = index.siblingAtColumn(0).data(DB_BAUM)
        if baum not in ("mitte", "ende"):
            return
        r = option.rect
        x = self.header().sectionViewportPosition(0) + 26.0
        farbe = QColor(index.siblingAtColumn(0).data(DB_BAUM_FARBE) or "#6B7280")
        maler.save()
        if baum == "ende":                                 # auslaufen statt abgeschnitten
            v = QLinearGradient(0, r.top(), 0, r.bottom() + 1)
            v.setColorAt(0.0, farbe)
            leer = QColor(farbe)
            leer.setAlpha(0)
            v.setColorAt(1.0, leer)
            maler.fillRect(QRectF(x, r.top(), 2.0, r.height() + 1), v)
        else:
            maler.fillRect(QRectF(x, r.top(), 2.0, r.height() + 1), farbe)
        maler.restore()


    def kopf_titel(self, maler, option, index) -> None:
        """Folge-Zeile: ▾/▸, Nummer als blaue Plakette, Titel fett – bis vor die Spalte „Taste“."""
        import re
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QFont, QPainter
        r = option.rect
        x0 = self.header().sectionViewportPosition(0)
        ende = self.header().sectionViewportPosition(2) - 8
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        maler.save()
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        fett = QFont(self.font())
        fett.setBold(True)
        maler.setFont(fett)
        maler.setPen(QColor("#FFFFFF"))
        pfeil = text[:1] if text[:1] in ("▾", "▸") else ""
        if pfeil:
            maler.drawText(QRectF(x0 + 21, r.top(), 13, r.height()), int(Qt.AlignmentFlag.AlignCenter), pfeil)
            text = text[1:].lstrip()
        x = x0 + 40
        m = re.match(r"^(\d+)\.\s+(.*)$", text)
        if m:
            nr, text = m.group(1), m.group(2)
            fm_ = maler.fontMetrics()
            h = min(r.height() - 6, fm_.height() + 2)
            w = max(h, fm_.horizontalAdvance(nr) + 12)
            pl = QRectF(x, r.center().y() - h / 2 + 0.5, w, h)
            maler.setPen(Qt.PenStyle.NoPen)
            maler.setBrush(QColor("#17694A" if AKZENT_WAHL == "nacht" else "#2563EB"))
            maler.drawRoundedRect(pl, h / 2, h / 2)
            maler.setPen(QColor("#FFFFFF"))
            maler.drawText(pl, int(Qt.AlignmentFlag.AlignCenter), nr)
            x += w + 9
        vg = index.data(Qt.ItemDataRole.ForegroundRole)
        maler.setPen(vg.color() if vg is not None else QColor("#" + F.TEXT))
        breite = int(ende - x)
        maler.drawText(QRectF(x, r.top(), breite, r.height()), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
                       maler.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, breite))
        maler.restore()


class AuswahlRahmen(QStyledItemDelegate):
    """Liste der Seite Debug: Die gewählte Zeile behält ihre Farben (grün = angekreuzt, orange = warten)
    und bekommt nur einen blauen Rahmen oben und unten. Dazu dezente Baumlinien von der Folge zu ihren
    Schritten und die Gesamtzeit im blauen Balken."""

    def boss(self, maler, option, index, gruppe) -> None:
        """Blauer Balken einer Untergruppe: kräftiger Verlauf, helle Kante links, Titel groß in Versalien,
        Zusatz leiser daneben, Gesamtzeit als Plakette rechts."""
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter
        titel, zusatz = gruppe
        r = QRectF(option.rect).adjusted(0, 2, -1, -2)
        maler.save()
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        verlauf = QLinearGradient(r.topLeft(), r.topRight())
        verlauf.setColorAt(0.0, QColor("#17694A" if AKZENT_WAHL == "nacht" else "#2563EB"))
        nacht = AKZENT_WAHL == "nacht"
        verlauf.setColorAt(0.45, QColor("#0E3A2A" if nacht else "#1E3A8A"))
        verlauf.setColorAt(1.0, QColor(8, 30, 22, 110) if nacht else QColor(23, 37, 84, 110))
        maler.setPen(Qt.PenStyle.NoPen)
        maler.setBrush(verlauf)
        maler.drawRoundedRect(r, 6, 6)
        maler.setBrush(QColor("#A8EEE2" if nacht else "#BFDBFE"))   # Kante links
        maler.drawRoundedRect(QRectF(r.left(), r.top(), 4, r.height()), 2, 2)
        basis = QFont(maler.font())
        gross = QFont(basis)
        gross.setBold(True)
        if basis.pointSizeF() > 0:
            gross.setPointSizeF(basis.pointSizeF() * 1.22)
        gross.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 0.8)
        mitte = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        maler.setPen(QColor("#FFFFFF"))
        maler.setFont(gross)
        x = r.left() + 14
        maler.drawText(QRectF(x, r.top(), 16, r.height()), mitte, "▸" if index.data(DB_ZU) else "▾")
        x += 20
        t = titel.upper()
        maler.drawText(QRectF(x, r.top(), r.width(), r.height()), mitte, t)
        x += maler.fontMetrics().horizontalAdvance(t) + 16
        kopf = self.parent().header()
        px = kopf.sectionViewportPosition(5)
        klein = QFont(basis)
        maler.setFont(klein)
        maler.setPen(QColor(191, 219, 254, 190))
        if zusatz and px - x > 40:
            maler.drawText(QRectF(x, r.top(), px - x - 12, r.height()), mitte,
                           maler.fontMetrics().elidedText(zusatz, Qt.TextElideMode.ElideRight, int(px - x - 12)))
        summe = index.data(DB_SUMME)
        if summe:                                                 # Plakette mit der Gesamtzeit
            fett = QFont(basis)
            fett.setBold(True)
            maler.setFont(fett)
            w = maler.fontMetrics().horizontalAdvance(summe) + 22
            h = min(r.height() - 8, maler.fontMetrics().height() + 8)
            pl = QRectF(px, r.center().y() - h / 2, w, h)
            maler.setPen(Qt.PenStyle.NoPen)
            maler.setBrush(QColor(255, 255, 255, 34))
            maler.drawRoundedRect(pl, h / 2, h / 2)
            maler.setPen(QColor("#FFFFFF"))
            maler.drawText(pl, int(Qt.AlignmentFlag.AlignCenter), summe)
        maler.restore()

    def kopf(self, maler, option, index, art: str) -> None:
        """Folge-Zeile (1., 2., …) bzw. Einzelwert: Verlauf über die ganze Zeile (aus ihrer Grundfarbe, also
        grün, wenn angekreuzt), farbige Kante links, Nummer als blaue Plakette, Gesamtzeit als Plakette."""
        import re
        from PySide6.QtCore import QRectF
        from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter
        from PySide6.QtWidgets import QStyle
        liste = self.parent()
        stil = liste.style()
        r = option.rect
        grund = index.siblingAtColumn(0).data(Qt.ItemDataRole.BackgroundRole)
        basis = grund.color() if grund is not None else QColor("#" + F.AKTIV)
        angekreuzt = basis.name().lower() == "#" + DB_HAKEN_BG.lower()
        verlauf = QLinearGradient(0, 0, max(1, liste.viewport().width()), 0)
        verlauf.setColorAt(0.0, basis.lighter(165 if angekreuzt else 175))
        verlauf.setColorAt(0.5, basis)
        rechts = QColor(basis)
        rechts.setAlpha(110)
        verlauf.setColorAt(1.0, rechts)
        maler.fillRect(r, verlauf)
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        opt.backgroundBrush = QBrush()
        opt.state &= ~QStyle.StateFlag.State_Selected
        opt.state &= ~QStyle.StateFlag.State_HasFocus
        mitte = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        maler.save()
        maler.setRenderHint(QPainter.RenderHint.Antialiasing)
        if index.column() == 0:
            kante = F.GRUEN if angekreuzt else (F.ORANGE if art == "wert" else F.BLAU)
            maler.fillRect(QRectF(r.left(), r.top() + 1, 3, r.height() - 2), QColor("#" + kante))
            opt.text = ""
            stil.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, maler, liste)   # nur das Kästchen
        elif index.column() == 1:
            pass                                              # frei: dort läuft der Titel weiter
        elif index.column() == 5 and art == "kopf" and opt.text:   # Gesamtzeit der Folge als Plakette
            fett = QFont(opt.font)
            fett.setBold(True)
            maler.setFont(fett)
            fm_ = maler.fontMetrics()
            h = min(r.height() - 6, fm_.height() + 4)
            w = fm_.horizontalAdvance(opt.text) + 18
            pl = QRectF(r.left() + 2, r.center().y() - h / 2, w, h)
            maler.setPen(Qt.PenStyle.NoPen)
            maler.setBrush(QColor(255, 255, 255, 30))
            maler.drawRoundedRect(pl, h / 2, h / 2)
            maler.setPen(QColor("#FFFFFF"))
            maler.drawText(pl, int(Qt.AlignmentFlag.AlignCenter), opt.text)
        else:
            stil.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, maler, liste)
        maler.restore()

    def paint(self, maler, option, index) -> None:
        from PySide6.QtGui import QColor, QPen
        from PySide6.QtWidgets import QStyle
        gruppe = index.data(DB_GRUPPE)
        if gruppe:
            if index.column() == 0:
                self.boss(maler, option, index, gruppe)
            return
        gewaehlt = bool(option.state & QStyle.StateFlag.State_Selected)
        art = index.siblingAtColumn(0).data(DB_KOPF)
        if art:
            self.kopf(maler, option, index, art)
            if gewaehlt:
                self.rahmen(maler, option)
            return
        opt = QStyleOptionViewItem(option)
        opt.state &= ~QStyle.StateFlag.State_Selected
        opt.state &= ~QStyle.StateFlag.State_HasFocus
        if index.column() == 0 and index.data(DB_EINRUECKEN):     # Systemzeile unter einer Folge
            grund = index.data(Qt.ItemDataRole.BackgroundRole)
            if grund is not None:
                maler.fillRect(option.rect, grund)
            opt.rect = option.rect.adjusted(44, 0, 0, 0)
        super().paint(maler, opt, index)
        if gewaehlt:
            self.rahmen(maler, option)

    @staticmethod
    def rahmen(maler, option) -> None:
        """Gewählte Zeile: nur blaue Linie oben und unten – die Farben der Zeile bleiben sichtbar."""
        from PySide6.QtGui import QColor, QPen
        maler.save()
        maler.setPen(QPen(QColor("#" + F.BLAU), 2))
        r = option.rect
        maler.drawLine(r.left(), r.top() + 1, r.right(), r.top() + 1)
        maler.drawLine(r.left(), r.bottom(), r.right(), r.bottom())
        maler.restore()


class KlappFilter(QObject):
    """Klicks in der Debug-Liste: blauer Balken = ganze Gruppe auf/zu, ▾/▸ einer Folge (oder Doppelklick)
    = ihre Schritte auf/zu."""

    def __init__(self, liste, rueckruf):
        super().__init__(liste)
        self.liste, self.rueckruf = liste, rueckruf

    def eventFilter(self, obj, e) -> bool:
        from PySide6.QtCore import QEvent
        t = e.type()
        if t not in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick):
            return False
        if e.button() != Qt.MouseButton.LeftButton:
            return False
        pos = e.position().toPoint()
        it = self.liste.itemAt(pos)
        if not it:
            return False
        dx = pos.x() - self.liste.visualItemRect(it).left()
        return bool(self.rueckruf(self.liste.indexOfTopLevelItem(it), dx, t == QEvent.Type.MouseButtonDblClick))


def tname(n: str) -> str:
    """Tastenname für die Anzeige: Buchstaben immer groß (S statt s)."""
    return n.upper() if len(n) == 1 else ue(n)


_dropdown_zu = {}                        # Dropdown -> wann es zuletzt zugegangen ist


def dropdown_zu_gerade(name: str) -> bool:
    """Klick aufs Feld eines offenen Dropdowns: Qt schließt das Menü und reicht denselben Klick ans Feld
    weiter – das würde es sofort wieder öffnen. So geht ein zweiter Klick aufs Feld einfach zu (12.12.)."""
    return time.monotonic() - _dropdown_zu.get(name, 0) < 0.3


def dropdown_zeigen(name: str, m: QMenu, anker: QWidget) -> None:
    """Menü unter dem Feld öffnen (wartet, bis es zu ist) und merken, wann es zuging."""
    try:
        m.exec(anker.mapToGlobal(QPoint(0, anker.height() + 2)))
    finally:
        _dropdown_zu[name] = time.monotonic()


ES_ERW = {"luefter": "Lüfter leise, solange ein AFK-Skript läuft", "licht": "RGB-Licht aus, solange ein AFK-Skript läuft"}


class Seite(QWidget):
    """Eine Seite rechts neben der Navigation (Koordinaten wie im ganzen Fenster)."""
    OX = 186

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setGeometry(self.OX, 0, BREITE - self.OX, HOEHE)
        self.hide()

    def text(self, x, y, w, h, text="", **k) -> Text:
        if k.get("bg") and k.get("ausrichtung") == "mitte" and h:   # 1.1.0: Flächen mit mittigem Text = Knöpfe
            return Knopf(self, x - self.OX, y, w, h, text, **k)
        return Text(self, x - self.OX, y, w, h, text, **k)

    def knopf(self, x, y, w, text, bg, fg=F.WEISS, hoch=44, groesse=10) -> Text:
        return Knopf(self, x - self.OX, y, w, hoch, text, groesse=groesse, gewicht=700, fg=fg, bg=bg,
                     ausrichtung="mitte", mitte=True)

    def karte(self, x, y, w, h, titel="", symbol="", akzent=None, klickbar=False) -> Karte:
        return Karte(self, x - self.OX, y, w, h, titel, symbol, akzent, klickbar)

    def kachel(self, x, y, w, h, titel, symbol="", akzent=None, unter="") -> Kachel:
        return Kachel(self, x - self.OX, y, w, h, titel, symbol, akzent, unter)

    def label(self, x, y, w, text) -> Text:
        return Text(self, x - self.OX, y, w, None, text, groesse=8, gewicht=600, fg=F.LEISE)

    def titel(self, text, unter, akzent, zurueck=None) -> None:
        """Seitenkopf: Akzentstrich, Titel, eine Zeile darunter. zurueck = (Text, Seite) -> Pfeil links
        neben dem Titel (Wunsch 24.12.: nicht mehr rechts oben)."""
        strich = Text(self, CX - 14 - self.OX, OBEN + 6, 4, 38, "")
        if MODERN:                                       # 1.1.34: auf jeder Seite derselbe Strich im Farbverlauf
            strich.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #{A.H1}, "
                                 f"stop:1 #{A.H2}); border-radius: 2px;")
        else:
            strich.setStyleSheet(f"background: #{akzent}; border-radius: 2px;")
        x = CX + 52 if zurueck else CX
        t = self.text(x, OBEN, CW - (x - CX), None, text, groesse=18, gewicht=800, fg=F.TEXT)
        self.text(x, OBEN + t.height(), CW - (x - CX), None, unter, groesse=9, fg=F.GEDIMMT)
        if zurueck:
            k = Knopf(self, CX - self.OX, OBEN + 5, 40, 40, "⬅", groesse=13, gewicht=700,
                      fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            if callable(zurueck):                            # 1.3.5: je nachdem, von wo man kam
                k.setToolTip(ue("Zurück"))
                k.geklickt.connect(zurueck)
            else:
                k.setToolTip(ue("Zurück: {1}", zurueck[0]))
                k.geklickt.connect(lambda: self.parent().seite_zeigen(zurueck[1]))

    def fuss(self, text) -> Text:
        """1.1.0: keine Fußzeilen-Erklärungen mehr (was man nicht direkt versteht, ist schlechte Oberfläche)."""
        t = self.text(CX, HOEHE - je(34, 46), CW, None, "", groesse=8, fg=F.LEISE)
        t.hide()
        return t


def _qf(hexfarbe: str, alpha: int = 255) -> QColor:
    c = QColor("#" + hexfarbe)
    c.setAlpha(alpha)
    return c


def _passend(text: str, breite: float, pt: float, gewicht: int = 700):
    """Schrift, mit der text sicher in breite passt (1.1.70: „1.1.30“ lief unter den Update-Knopf)."""
    while pt > 6:
        f = schrift(pt, gewicht)
        if QFontMetricsF(f).horizontalAdvance(text) <= breite:
            return f
        pt -= 0.25
    return schrift(pt, gewicht)


class VersionsPlakette(QWidget):
    """Wunsch 20.12.: links in der Leiste – Version mit Ampel-Punkt. Grün = aktuell, gelb = Update da („→ neue Nummer“,
    darüber liegt dann der UpdateStreifen). Die stündliche Suche läuft unsichtbar: kein „prüft …“ mehr (1.1.70).
    1.1.71 (Wunsch 22.12.: „sieht sonst so leer aus“): Solange nach dem Start noch nichts bekannt ist, dreht rechts eine
    kleine Ladeschnecke; „aktuell“ blendet dann an ihrer Stelle weich ein."""
    klick = Signal()
    OFFEN = ("aus", "sucht")
    PUNKT = {"aktuell": F.GRUEN, "neu": F.GELB, "laedt": F.TUERKIS, "fertig": F.GRUEN}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(x, y, w, h)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.st, self.neueste = "aus", ""
        self.da = 0.0                                    # 0 = Schnecke, 1 = Ergebnis (dazwischen: Überblendung)
        self.winkel = 0.0
        self._dreh = QTimer(self)
        self._dreh.setInterval(16)
        self._dreh.timeout.connect(self._drehen)
        self._ein = QVariantAnimation(self)
        self._ein.setDuration(380)
        self._ein.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._ein.setEndValue(1.0)
        self._ein.valueChanged.connect(self._einblenden)

    def setzen(self, st: str, neueste: str, tipp: str) -> None:
        if (st, neueste) != (self.st, self.neueste):
            self.st, self.neueste = st, neueste
            self.update()
        if st in self.OFFEN:
            self._ein.stop()
            self.da = 0.0
        elif self.da < 1 and self._ein.state() != QVariantAnimation.State.Running:
            if self.isVisible():
                self._ein.setStartValue(float(self.da))
                self._ein.start()
            else:
                self.da = 1.0
        self._dreh_pruefen()
        if tipp != self.toolTip():
            self.setToolTip(tipp)

    def _dreh_pruefen(self) -> None:
        """Dreht nur, solange man sie sieht – im Tray kostet das nichts."""
        soll = self.da < 1 and self.isVisible()
        if soll != self._dreh.isActive():
            self._dreh.start() if soll else self._dreh.stop()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._dreh_pruefen()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._dreh.stop()

    def _drehen(self) -> None:
        self.winkel = (self.winkel - 5.5) % 360
        self.update()

    def _einblenden(self, v) -> None:
        self.da = float(v)
        self._dreh_pruefen()
        self.update()

    def _schnecke(self, p, deckung: float) -> None:
        """Dünner Ring, der sich nach hinten auflöst – im Mint-Türkis des Hubs."""
        r, m = 5.5, QPointF(self.width() - 18, self.height() / 2)
        g = QConicalGradient(m, self.winkel)
        g.setColorAt(0.0, _qf(F.TUERKIS, 235))
        g.setColorAt(0.35, _qf(F.GRUEN, 130))
        g.setColorAt(0.8, _qf(F.GRUEN, 0))
        g.setColorAt(1.0, _qf(F.GRUEN, 0))
        p.save()
        p.setOpacity(deckung)
        stift = QPen(QBrush(g), 1.8)
        p.setPen(stift)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(m, r, r)
        kopf = math.radians(self.winkel)                 # runder Kopf vorne
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qf(F.TUERKIS, 235))
        p.drawEllipse(QPointF(m.x() + r * math.cos(kopf), m.y() - r * math.sin(kopf)), 0.9, 0.9)
        p.restore()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        farbe = self.PUNKT.get(self.st, F.LEISE)
        rand = {"aktuell": _qf(F.GRUEN, 50), "neu": _qf(F.GELB, 120)}.get(self.st, _qf(F.LINIE))
        p.setPen(QPen(rand, 1))
        p.setBrush(_qf(F.BG2))
        p.drawRoundedRect(QRectF(0.5, 0.5, w - 1, h - 1), 8, 8)
        m = QPointF(14, h / 2)
        if self.st in self.PUNKT:                        # weicher Schein um den Punkt
            g = QRadialGradient(m, 9)
            g.setColorAt(0.0, _qf(farbe, 110))
            g.setColorAt(1.0, _qf(farbe, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(m, 9, 9)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_qf(farbe))
        p.drawEllipse(m, 3.6, 3.6)
        mitte = int(Qt.AlignmentFlag.AlignVCenter)
        if self.st in ("neu", "laedt", "fertig") and self.neueste:      # „1.1.30 → 1.1.70“ in einem Zug, passt immer
            alt, neu = VERSION, "  →  " + self.neueste
            f = _passend(alt + neu, w - 26 - 9, 9)
            b = QFontMetricsF(f).horizontalAdvance(alt)
            p.setFont(f)
            p.setPen(_qf(F.GEDIMMT))
            p.drawText(QRectF(26, 0, w - 26, h), mitte, alt)
            p.setPen(_qf(farbe))
            p.drawText(QRectF(26 + b, 0, w - 26 - b, h), mitte, neu)
            p.end()
            return
        v = "v" + VERSION
        f = schrift(9, 700)
        b = QFontMetricsF(f).horizontalAdvance(v)
        p.setFont(f)
        p.setPen(_qf(F.TEXT))
        p.drawText(QRectF(26, 0, w - 30, h), mitte, v)
        klein = {"aktuell": ue("aktuell"), "fehler": ue("offline"), "git": "Git"}.get(self.st, "")
        if self.da < 0.45:                               # erst die Schnecke weg, dann die Schrift – nie übereinander
            self._schnecke(p, 1 - self.da / 0.45)
        elif klein:
            p.setOpacity((self.da - 0.45) / 0.55)
            p.setFont(_passend(klein, w - 10 - 26 - b - 5, 8, 400))
            p.setPen(_qf(F.GRUEN, 200) if self.st == "aktuell" else _qf(F.LEISE))
            p.drawText(QRectF(0, 0, w - 10 + 5 * (1 - self.da), h), mitte | int(Qt.AlignmentFlag.AlignRight), klein)
        p.end()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.klick.emit()


class UpdateStreifen(QWidget):
    """1.1.70 / 1.2.6: farbiger Knopf in der Leiste. Als Update-Knopf liegt er über der Versions-Plakette und ist nur da,
    wenn es etwas zu tun gibt: Gold = Klick installiert, Türkis = lädt (füllt sich), Grün = Neustart, Rot = nochmal.
    Darunter steht ein zweiter immer grün: „Was ist neu?“. auf(0..1) meldet dem Fenster, wie weit er offen ist."""
    klick = Signal()
    auf = Signal(float)
    FARBEN = {"gold": ("FCD34D", "E0A10E", "1C1408"), "gold_an": ("FDE68A", "F59E0B", "1C1408")}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(x, y, w, h)
        self.setMouseTracking(True)
        self.art = self.text = self.unter = ""
        self.anteil, self.offen, self._hover, self._glanz = 0.0, 0.0, False, -1.0
        self._weg = QVariantAnimation(self)
        self._weg.setDuration(320)
        self._weg.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._weg.valueChanged.connect(self._schieben)
        self._weg.finished.connect(self._offen_fertig)
        self._licht = QVariantAnimation(self)            # einmal Glanz drüber, wenn er aufgeht – kein Dauerblinken
        self._licht.setDuration(900)
        self._licht.setStartValue(-0.3)
        self._licht.setEndValue(1.3)
        self._licht.valueChanged.connect(self._glanz_setzen)
        self.gezeigt = 0.0                               # der Balken gleitet dem echten Fortschritt hinterher
        self._welle = 0.0
        self._lauf = QTimer(self)
        self._lauf.setInterval(16)
        self._lauf.timeout.connect(self._balken_takt)
        self.hide()

    def _balken_takt(self) -> None:
        self.gezeigt = min(self.anteil, self.gezeigt + max(0.004, (self.anteil - self.gezeigt) * 0.09))
        self._welle = (self._welle + 0.014) % 1.0
        self.update()

    def setzen(self, art: str, text: str = "", anteil: float = 0.0, tipp: str = "", sofort: bool = False) -> None:
        """art: "" = zu · gold · laedt · gruen · rot"""
        ziel = 1.0 if art else 0.0
        if art == "laedt" and self.art != "laedt":
            self.gezeigt = anteil if sofort else 0.0
        if (art == "laedt") != self._lauf.isActive():
            self._lauf.start() if art == "laedt" else self._lauf.stop()
        if art and (art, text, round(anteil, 2)) != (self.art, self.text, round(self.anteil, 2)):
            self.art, self.text, self.anteil = art, text, anteil
            self.setCursor(Qt.CursorShape.ArrowCursor if art == "laedt" else Qt.CursorShape.PointingHandCursor)
            self.update()
        if tipp != self.toolTip():
            self.setToolTip(tipp)
        if sofort or not self.window().isVisible():
            self._weg.stop()
            if self.offen != ziel:
                self._schieben(ziel)
            self._ziel = ziel
        elif getattr(self, "_ziel", 0.0) != ziel:
            self._ziel = ziel
            self._weg.stop()
            self._weg.setStartValue(float(self.offen))
            self._weg.setEndValue(ziel)
            self._weg.start()

    def _schieben(self, v) -> None:
        self.offen = float(v)
        self.setVisible(self.offen > 0.01)
        self.auf.emit(self.offen)
        self.update()

    def _offen_fertig(self) -> None:
        if self.offen >= 0.99 and self.art == "gold":
            self._licht.start()

    def _glanz_setzen(self, v) -> None:
        self._glanz = float(v)
        self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.setOpacity(self.offen)
        r = QRectF(0.5, 0.5 - (1 - self.offen) * h * 0.5, w - 1, h - 1)
        pfad = QPainterPath()
        pfad.addRoundedRect(r, 8, 8)
        if self.art == "gold":
            o, u, tf = self.FARBEN["gold_an" if self._hover else "gold"]
            g = QLinearGradient(0, r.top(), 0, r.bottom())
            g.setColorAt(0, _qf(o))
            g.setColorAt(1, _qf(u))
            p.fillPath(pfad, QBrush(g))
            if -0.3 < self._glanz < 1.3:
                x = self._glanz * w
                g = QLinearGradient(x - 26, 0, x + 26, 10)
                g.setColorAt(0, QColor(255, 255, 255, 0))
                g.setColorAt(0.5, QColor(255, 255, 255, 130))
                g.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillPath(pfad, QBrush(g))
        else:
            tf = {"laedt": F.TUERKIS, "gruen": F.GRUEN, "rot": F.ROT}.get(self.art, F.TEXT)
            p.fillPath(pfad, _qf(F.BG2))
            p.fillPath(pfad, _qf(tf, 60 if self._hover and self.art != "laedt" else 34))
            if self.art == "laedt" and self.gezeigt > 0:
                b = w * min(1.0, self.gezeigt)
                p.save()
                p.setClipPath(pfad)
                g = QLinearGradient(0, 0, w, 0)          # Mint -> Türkis wie überall im Hub
                g.setColorAt(0, _qf(F.GRUEN, 200))
                g.setColorAt(1, _qf(F.TUERKIS, 230))
                p.fillRect(QRectF(0, 0, b, h), QBrush(g))
                x = self._welle * (w + 90) - 45          # Lichtwelle läuft durch den gefüllten Teil
                g = QLinearGradient(x - 40, 0, x + 40, 0)
                for s, a in ((0, 0), (0.5, 105), (1, 0)):
                    g.setColorAt(s, QColor(255, 255, 255, a))
                p.fillRect(QRectF(0, 0, b, h), QBrush(g))
                kante = QLinearGradient(b - 14, 0, b, 0)  # heller Rand vorne
                kante.setColorAt(0, QColor(255, 255, 255, 0))
                kante.setColorAt(1, QColor(255, 255, 255, 120 if b < w - 1 else 0))
                p.fillRect(QRectF(max(0, b - 14), 0, min(14, b), h), QBrush(kante))
                p.restore()
            p.setPen(QPen(_qf(tf, 130), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(pfad)
        if self.art == "laedt":                          # dunkel auf dem Balken, hell daneben – immer lesbar
            text = (ue("Lädt …") if self.gezeigt < update.LADE_TEIL else ue("Installiert …")) + f"  {int(self.gezeigt * 100 + 0.5)} %"
            p.setFont(_passend(text, w - 14, 9))
            b = w * min(1.0, self.gezeigt)
            for bereich, farbe in ((QRectF(0, 0, b, h), "06231C"), (QRectF(b, 0, w - b, h), F.TEXT)):
                p.setClipRect(bereich)
                p.setPen(_qf(farbe))
                p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), text)
        else:
            p.setPen(_qf(tf))
            o = r
            if self.unter:                               # 1.2.12 (Wunsch 24.12.): deine Version bleibt immer zu lesen
                o = QRectF(r.x(), r.y() + 2.5, w - 1, 15)
                p.setFont(_passend(self.unter, w - 12, 7.5, 500))
                p.drawText(QRectF(r.x(), r.y() + 15.5, w - 1, 12), int(Qt.AlignmentFlag.AlignCenter), self.unter)
            p.setFont(_passend(self.text, w - 14, 9))
            p.drawText(o, int(Qt.AlignmentFlag.AlignCenter), self.text)
        p.end()

    def _hover_setzen(self, an: bool) -> None:
        if an != self._hover:
            self._hover = an
            self.update()

    def enterEvent(self, e) -> None:
        self._hover_setzen(True)

    def leaveEvent(self, e) -> None:
        self._hover_setzen(False)

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.art != "laedt":
            self.klick.emit()


CHAT_FARBEN = {"autor": F.TUERKIS, "zeit": F.LEISE, "text": F.TEXT, "antwort": F.GEDIMMT, "einladung": F.GELB}


def _chat_flaeche(ziel, ox, oy, w, h) -> None:
    """Fläche des Crew-Chats: fast schwarz mit sanftem Nachtgrün oben links, stufenlos (verlauf_bild)."""
    from .karten import verlauf_bild
    p = QPainter(ziel)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pfad = QPainterPath()
    pfad.addRoundedRect(QRectF(ox + 1, oy + 1, w - 2, h - 2), 13, 13)
    p.setClipPath(pfad)
    p.drawImage(int(ox), int(oy), verlauf_bild(w, h, A.CHAT[0], A.CHAT[1], 0.35))   # 1.1.29: je nach Thema
    p.end()


class ChatAnsicht(QTextBrowser):
    """Gespiegelter Crew-Kanal auf der Seite Crew (nur lesen). Bleibt unten, solange du nicht hochgescrollt hast."""

    def __init__(self, eltern, x, y, w, h, groesse):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setFont(schrift(groesse))
        self.setOpenLinks(False)
        self.setReadOnly(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setStyleSheet(f"QTextBrowser {{ {chat_hintergrund()} color: #{F.TEXT}; padding: 8px; }}")

    def paintEvent(self, e) -> None:
        if MODERN:                                        # 1.1.18: Verlauf als gedithertes Bild – keine Schlieren
            _chat_flaeche(self.viewport(), -self.viewport().x(), -self.viewport().y(), self.width(), self.height())
        super().paintEvent(e)

    def setzen(self, inhalt: str) -> None:
        sb = self.verticalScrollBar()
        unten = sb.value() >= sb.maximum() - 4
        alt = sb.value()
        self.setHtml(inhalt)
        sb.setValue(sb.maximum() if unten else alt)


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
        self.zu.geklickt.connect(lambda: kanal.einrichten_abbrechen())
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
                          2: ue("Links deinen Server und den Crew-Kanal anklicken"),
                          3: ue("Kanal gefunden: {1}", "# " + e["kanal"])}.get(s, ue("Discord lädt …")))
        self.knopf.setVisible(s == 3)
        if s == 3:
            self.knopf.setzen(ue("Diesen Kanal nehmen"))

    def _takt(self) -> None:
        e = dict(kanal.einrichten)
        if self._ok or not e["an"]:
            self._uhr.stop()
            self.hide()
            self.deleteLater()
            self.fertig(self._ok)
            return
        self.zeigen_schritt(e)
        h = webkanal.fenster() if webkanal.gezeigt else 0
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
        self._ok = kanal.einrichten_nehmen()


class StatusKarte(QWidget):
    geklickt = Signal()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton:
            self.geklickt.emit()

    """Liegt über dem Crew-Chat, solange noch keine Nachrichten da sind: großer Hinweis + laufender Ladebalken
    (Wunsch 14.12.: auf einem frischen PC wirkten die kleinen Meldungen zu dezent – man wusste nicht, dass man warten muss)."""

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setStyleSheet(f"StatusKarte {{ {chat_hintergrund()} }}")
        self._nacht = MODERN
        self.symbol = QLabel(self)
        self.symbol.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.symbol.setFont(schrift(22))
        self.text = QLabel(self)
        self.text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.text.setWordWrap(True)
        self.text.setFont(schrift(11, 700))
        self.unter = QLabel(self)
        self.unter.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.unter.setWordWrap(True)
        self.unter.setFont(schrift(9))
        self.unter.setStyleSheet(f"color: #{F.GEDIMMT};")
        self.balken = QProgressBar(self)
        self.balken.setRange(0, 0)                    # läuft, ohne Ende zu kennen
        self.balken.setTextVisible(False)
        self.balken.setFixedHeight(6)
        self.balken.setStyleSheet(f"QProgressBar {{ background: #{F.BG}; border: none; border-radius: 3px; }}"
                                  f"QProgressBar::chunk {{ border-radius: 3px; background: qlineargradient(x1:0, y1:0, x2:1, "
                                  f"y2:0, {(A.BALKEN if MODERN else 'stop:0 #22D3EE, stop:0.5 #A78BFA, stop:1 #F472B6')}); }}")
        rand = 22
        b = int(w) - 2 * rand
        hh = int(h)
        self.symbol.setGeometry(rand, hh // 2 - 92, b, 40)
        self.text.setGeometry(rand, hh // 2 - 48, b, 56)
        self.balken.setGeometry(rand + b // 6, hh // 2 + 16, b - b // 3, 6)
        self.unter.setGeometry(rand, hh // 2 + 32, b, 60)
        self._stand = None

    def paintEvent(self, e) -> None:
        if self._nacht:
            _chat_flaeche(self, 0, 0, self.width(), self.height())
        super().paintEvent(e)

    def setzen(self, symbol: str, text: str, unter: str, farbe: str, laeuft: bool) -> None:
        st = (symbol, text, unter, farbe, laeuft)
        if st == self._stand:
            return
        self._stand = st
        g = glyphe(symbol) if MODERN else ""           # 1.1.34: klares Symbol statt Emoji
        self.symbol.setFont(symbol_schrift(30) if g else schrift(22))
        self.symbol.setStyleSheet(f"color: #{A.H2};" if g else "")
        self.symbol.setText(g or symbol)
        self.text.setText(text)
        self.text.setStyleSheet(f"color: #{farbe};")
        self.unter.setText(unter)
        self.balken.setVisible(laeuft)


def html_text(t: str) -> str:
    import html
    return html.escape(t or "")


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
            self._seit = zeit.jetzt()
        else:
            self._seit = zeit.jetzt() - self.EIN          # schon da: nur Text tauschen, nicht neu einblenden
        self.show()
        self.raise_()
        self._uhr.start(16)
        self.update()

    def weg(self) -> None:
        """Maus hat den Knopf verlassen: Hover-Text ausblenden."""
        if self.hover and self.isVisible():
            self._stehen = max(0, zeit.jetzt() - self._seit - self.EIN)

    def _tick(self) -> None:
        t = zeit.jetzt() - self._seit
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
    """Wunsch 20.12.: keine Texte am Mauszeiger – Hover-Texte (setToolTip) erscheinen unten im Hub-Fenster."""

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
        if typ == QEvent.Type.Leave:
            f = getattr(self.hub, "fenster", None)
            if f is not None and isinstance(obj, QWidget) and obj.toolTip() and obj.window() is f:
                f.hinweis_weg()
        return False


class ChatTonKnopf(Knopf):
    """1.3.15 (Wunsch 26.12.): Chat-Töne an/aus neben dem GTA-Knopf – Sprechblase, stumm mit Strich hindurch."""
    stumm = False

    def paintEvent(self, e) -> None:
        super().paintEvent(e)
        if self.stumm:
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            m, d = QRectF(self.rect()).center(), 7.5
            for farbe, breite in ((F.ROT_BG, 4.2), (F.ROT, 1.6)):       # erst eine Lücke, dann der Strich
                p.setPen(QPen(QColor("#" + farbe), breite, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawLine(QPointF(m.x() - d, m.y() - d), QPointF(m.x() + d, m.y() + d))
            p.end()


class WertBalken(QStyledItemDelegate):
    """Autos → Klassen: hinter dem sortierten Wert ein dezenter Balken, je länger, desto besser."""
    ROLLE = int(Qt.ItemDataRole.UserRole) + 7
    OHNE = ("w",)                                        # Bremsweg: kurz ist gut, ein voller Balken wirkt da falsch (24.12.)

    def paint(self, p, o, index) -> None:
        a = index.data(self.ROLLE)
        if a:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(o.rect).adjusted(1, 3, -6, -3)
            r.setWidth(max(4.0, r.width() * a))
            g = QLinearGradient(r.left(), 0, r.right(), 0)
            for pos, f, d in ((0, A.H1, 35), (1, A.H2, 125)):
                c = QColor("#" + f)
                c.setAlpha(d)
                g.setColorAt(pos, c)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawRoundedRect(r, 4, 4)
            p.restore()
        super().paint(p, o, index)


class HubFenster(QWidget):
    def __init__(self, hub: "Hub", seite: str = "", es_tab: str = "start"):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowMinimizeButtonHint)
        self.hub = hub
        self.setWindowTitle("GTA Hub")
        self.setWindowIcon(hub.icon)
        winapi.logo_setzen(int(self.winId()), pfade.ICON)     # Taskleiste: Logo statt Python-Symbol
        self.resize(BREITE, HOEHE + TB)                  # 1.1.0: frei ziehbar – baut sich beim Loslassen neu auf
        self.setMinimumSize(MIN_B, MIN_H + TB)
        self._rahmen_stil()
        self._groesse_uhr = QTimer(self)
        self._groesse_uhr.setSingleShot(True)
        self._groesse_uhr.setInterval(350)
        self._groesse_uhr.timeout.connect(self._groesse_fertig)
        self._hinweis = None
        self.setStyleSheet(f"HubFenster {{ background: #{F.BG}; }}")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.seite = ""
        self.es_tab = es_tab
        self.aw_sicht_key = ""
        self.stufen_sicht = None
        self.seiten = {}
        self.nacht_felder = []           # (skript, was, Feld) – Nachtmodus auf Cashflow + Arena
        self.ew_von = "einstellungen"
        self._seitenleiste()
        self._seite_crew()
        self._seite_skripte()
        self._seite_cashflow()
        self._seite_arena()
        self._seite_makros()
        self._seite_autos()
        self._seite_antisave()
        self._seite_bot()
        self._seite_konten()
        self._seite_einstellungen()
        self._seite_erweiterungen()
        self._seite_gtatasten()
        self._seite_debug()
        self._titel_bauen()
        # Wunsch 14.12.: beim allerersten Start die Konten-Übersicht, danach die zuletzt offene Seite
        if not seite:
            seite = ini.lesen(pfade.daten("hub.ini"), "Fenster", "Seite", "konten")
        self.seite_zeigen(seite if seite in self.seiten else "konten")

    # --------------------------------------------------------------------------
    # SEITENLEISTE
    # --------------------------------------------------------------------------
    NAV = (("crew", "Overlay", "💬"), ("makros", "Hotkeys", "⌨️"), ("autos", "Autos", "🚗"), ("skripte", "Skripte", "⚡"),
           None, ("debug", "Debug", "🛠️"), ("einstellungen", "Einstellungen", "⚙️"))
    NAV_ZU = {"cashflow": "skripte", "arena": "skripte", "antisave": "skripte", "bot": "skripte",
              "erweiterungen": "einstellungen", "gtatasten": "einstellungen"}   # Unterseiten -> Eintrag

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
        self.navi = Navigation(self, 12, ky + 72, 160, [(e[0], ue(e[1]), e[2]) if e else None for e in self.NAV],
                               je(31, 40))   # 1.1.31: Namen übersetzt (vorher stand „Autos“/„Skripte“ auch auf Englisch)
        self.navi.gewaehlt.connect(self.seite_zeigen)
        Text(self, 184, 0, 1, HOEHE, "", bg=F.LINIE)                    # Trennlinie

        # GTA: starten / schließen / Fenster-Modus – als eine Karte
        gy = HOEHE - 258
        self.gta_karte = Karte(self, 12, gy, 160, 142, rund=12)
        self.gta_karte.verlauf = True
        beschriften(self.gta_karte, 12, 9, 60, None, "GTA", groesse=7, gewicht=700, fg=F.LEISE)
        self.gta_status = beschriften(self.gta_karte, 60, 8, 88, None, "", groesse=8, gewicht=700, fg=F.LEISE,
                                      ausrichtung="rechts")
        kh, kx, kw = 28, 24, 98
        self.gta_an = Knopf(self, kx, gy + 30, kw, kh, ue("▶  Starten"), groesse=9, gewicht=700, fg=F.AUS, bg=F.BG2,
                            ausrichtung="mitte", mitte=True)
        self.gta_an.geklickt.connect(self.hub.gta_starten_klick)
        self.gta_min = Knopf(self, kx + kw + 6, gy + 30, 32, kh, "🗕", groesse=10, fg=F.AUS, bg=F.BG2,
                             ausrichtung="mitte", mitte=True)
        self.gta_min.setToolTip(ue("GTA minimieren"))
        self.gta_min.geklickt.connect(self.hub.gta_minimieren_klick)
        self.gta_zu = Knopf(self, kx, gy + 30 + kh + 6, kw - 32, kh, ue("Schließen"), groesse=8.5, gewicht=700,
                            fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_zu.geklickt.connect(self.hub.gta_schliessen_klick)
        self.gta_ton = Knopf(self, kx + kw - 26, gy + 30 + kh + 6, 29, kh, "🔊", groesse=10, fg=F.GEDIMMT, bg=F.BG2,
                             ausrichtung="mitte", mitte=True)
        self.gta_ton.geklickt.connect(self.hub.gta_ton_klick)
        self.chat_ton = ChatTonKnopf(self, kx + kw + 9, gy + 30 + kh + 6, 29, kh, "💬", groesse=10, fg=F.GEDIMMT, bg=F.BG2,
                                     ausrichtung="mitte", mitte=True)
        self.chat_ton.geklickt.connect(self.hub.chat_ton_klick)
        hw = (136 - 6) // 2
        yv = gy + 30 + 2 * (kh + 6)
        self.gta_voll = Knopf(self, kx, yv, hw, kh, ue("Vollbild"), groesse=9, gewicht=700, fg=F.AUS, bg=F.BG2,
                              ausrichtung="mitte", mitte=True)
        self.gta_voll.setToolTip(ue("GTA zurück ins randlose Vollbild mit 120 FPS (deine Tastenfolge)"))
        self.gta_voll.geklickt.connect(lambda: self.hub.gta_modus_klick("vollbild"))
        self.gta_fen = Knopf(self, kx + hw + 6, yv, 136 - hw - 6, kh, ue("Fenster"), groesse=9, gewicht=700,
                             fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_fen.setToolTip(ue("GTA ins Fenster 1024×768 mit 60 FPS (deine Tastenfolge)"))
        self.gta_fen.geklickt.connect(lambda: self.hub.gta_modus_klick("fenster"))

        # Versions-Plakette: grün = aktuell, gelb = Update da (mit Knopf)
        self.version_plakette = VersionsPlakette(self, 12, HOEHE - 106, 124, 30)
        self.cloud = CloudKachel(self, 142, HOEHE - 106, 30, 30)  # 1.1.6: Cloud-Sicherung als Kachel daneben
        self.cloud.geklickt.connect(self.hub.sicherung_zeigen)
        # 1.2.6 (Wunsch 24.12.): „Was ist neu?“ ist immer nur der Changelog. Ein Update bekommt seinen eigenen goldenen
        # Knopf genau dort, wo sonst die Version steht.
        self.update_streifen = UpdateStreifen(self, 12, HOEHE - 106, 124, 30)
        self.update_streifen.klick.connect(self.hub.update_klick)
        self.update_streifen.auf.connect(lambda v: self.version_plakette.setVisible(v < 0.5))
        self.neu_streifen = UpdateStreifen(self, 12, HOEHE - 71, 160, 30)
        self.neu_streifen.klick.connect(self.hub._was_ist_neu)
        self.version_plakette.klick.connect(self._plakette_klick)   # 1.1.73: sucht nur, wechselt nicht mehr die Seite
        self._suche_bis = 0.0                             # selbst geklickt: so lange dreht die Schnecke mindestens
        self._upd_anzeige = "aus"                         # letzter fertiger Stand (während „sucht“ stehen lassen)
        self.oben = Knopf(self, 12, HOEHE - 68, 88, 26, "", groesse=8, gewicht=600, fg=F.GEDIMMT, bg=F.BG2,
                          ausrichtung="mitte", mitte=True)
        self.oben.geklickt.connect(self.oben_klick)
        self.sprache_de = Knopf(self, 106, HOEHE - 68, 32, 26, "DE", groesse=8, gewicht=700, fg=F.GEDIMMT, bg=F.BG2,
                                ausrichtung="mitte", mitte=True)
        self.sprache_en = Knopf(self, 140, HOEHE - 68, 32, 26, "EN", groesse=8, gewicht=700, fg=F.GEDIMMT, bg=F.BG2,
                                ausrichtung="mitte", mitte=True)
        self._reihe_y = None
        self.neu_streifen.auf.connect(self._streifen_auf)
        # Sync-Kreis – liegen alle Einstellungen aktuell im Drive? (nur da, wenn die Sicherung an ist)
        self.sprache_de.geklickt.connect(lambda: self.hub.sprache_wechseln("de"))
        self.sprache_en.geklickt.connect(lambda: self.hub.sprache_wechseln("en"))

    def _streifen_auf(self, v: float) -> None:
        """„Was ist neu?“ geht auf: die unterste Reihe rutscht in den freien Platz darunter."""
        reihe = (self.oben, self.sprache_de, self.sprache_en)
        if self._reihe_y is None:                        # erst jetzt: beim Bauen lag alles noch ohne Titelleiste
            self._reihe_y = self.oben.y()
        for k in reihe:
            k.move(k.x(), self._reihe_y + round(33 * v))

    def _plakette_klick(self) -> None:
        """1.1.73 (Wunsch 22.12.: „nur suchen, nicht in die Einstellungen wechseln“): nachsehen, Schnecke dreht, fertig."""
        if update.stand in ("sucht", "laedt", "fertig") or time.monotonic() < self._suche_bis:
            return
        self._suche_bis = time.monotonic() + SUCHE_MIN
        self.hub._update_suchen()
        self.version_plakette.setzen("sucht", update.neueste, ue("Sucht nach Updates …"))
        QTimer.singleShot(int(SUCHE_MIN * 1000) + 30, self.aktualisieren)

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
            art, text = "rot", ue("Nochmal versuchen")
            tipp = ue("Update ging nicht: {1}. Deine Version ist unverändert.", update.fehler)
        self.update_streifen.unter = ue("installiert: {1}", VERSION) if text else ""
        self.update_streifen.setzen(art, text, anteil, tipp)
        if h.neu_hinweis:
            text = "✓  " + ue("Aktualisiert · Was ist neu?")
            tipp = ue("{1} → {2}", h.neu_hinweis.get("von", ""), h.neu_hinweis.get("auf", ""))
        else:                                            # 1.1.78 (Wunsch 22.12.): immer da – Changelog der letzten Versionen
            text, tipp = "✦  " + ue("Was ist neu?"), ue("Alle Neuerungen der letzten Versionen")
        self.neu_streifen.setzen("gruen", text, 0.0, tipp)

    def _nacht_zeile(self, s, wer: str, y: int) -> None:
        """Nachtmodus (FanControl / SignalRGB, je Skript eigen, Module\\nacht.py): zwei Chips, so groß wie ihr Text."""
        h, x = je(28, 32), CX + 90
        s.text(CX, y, 84, h, ue("Extras"), groesse=je(9, 10), gewicht=700, fg=F.TEXT, mitte=True)
        for was, symbol, titel in (("luefter", "❄", ue("Lüfter leise")), ("licht", "💡", ue("RGB-Licht aus"))):
            c = NachtChip(s, x - s.OX, y, h, titel, symbol=symbol, gr=je(8.5, 9.5))
            c.geklickt.connect(lambda w=was: self.hub.nacht_klick(wer, w))
            self.nacht_felder.append((wer, was, c))
            x += c.width() + 8

    # --------------------------------------------------------------------------
    # SEITE: Crew (12.12.) – Crew-Lobby über die GTA-Einladung im Discord-Kanal
    # --------------------------------------------------------------------------
    CREW_SCHRITTE = '1.  In Discord: Rechtsklick auf den Kanal → „Link kopieren“ und unten einfügen. Mehrere Kanäle (Session 1, Session 2, dein Server …) wählst du im Dropdown\n2.  „Crew-Lobby beitreten“: Der Kanal-Spiegel sucht die neueste offene Einladung unsichtbar im Browser, Discord klickt „Beitreten“ unsichtbar im Hintergrund – nichts kommt nach vorne\n3.  Nach der Ladeschnecke bestätigt er die Beitrittsfrage in GTA mit Enter\nBraucht den Kanal-Spiegel (rechts „Spiegeln“). Deine Maus bleibt, wo sie ist. Im Zweifel klickt er nichts.'

    # kleines Fenster (18.12.: Platz für „Karte bei T“): dasselbe kürzer
    CREW_SCHRITTE_KURZ = '1.  Discord: Rechtsklick auf den Kanal → „Link kopieren“, unten einfügen\n2.  „Beitreten“ / F10: tritt der neuesten Einladung bei, bestätigt mit Enter'

    def _seite_crew(self) -> None:
        s = self.seiten["crew"] = Seite(self)
        s.titel(ue("Overlay"), ue("Crew-Chat, Crew-Lobby und Karte über GTA – alles aus deinem Discord-Kanal"), AKZENT["crew"])
        LW = 2 * SP + GAP                                # links: Beitreten + Commend, rechts: Kanal-Spiegel
        y = je(86, 122, 130)
        self.cr_status = s.text(CX, y, LW, None, ue("● Bereit"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        # 1.1.0: links vier Karten – Kanal, Crew-Lobby | Commend, Karten-Overlay (statt Erklärtext + loser Knöpfe)
        y0 = y = je(132, 186, 210)
        P, KO = 16, je(44, 52)                          # Innenabstand, Höhe des Kartenkopfs
        hf = je(30, 36)
        hk_ = 18 + 2 * hf + 6 + 14 + KO
        s.karte(CX, y, LW, hk_ + P, ue("Discord-Kanal"), "💬", F.TUERKIS)
        iw = LW - 2 * P
        kb = hf + 4                                      # ✎ / 🗑 neben der Auswahl
        dw = iw - 2 * (kb + 6)
        ix, iy = CX + P, y + KO
        self.cr_kbox = s.text(ix, iy, dw, hf, "", bg=F.BG2)
        self.cr_kbox.hide()
        self.cr_kwahl = Knopf(s, ix - s.OX, iy, dw, hf, "", groesse=je(9, 10), gewicht=700, fg=F.TEXT, bg=F.BG2,
                              mitte=True, kuerzen=True)
        self.cr_kwahl.setIndent(14)
        self.cr_kwahl.pfeil = True                        # Auswahlfeld: Pfeil nach unten + deutlicher Rand
        self.cr_kwahl.geklickt.connect(self.crew_kanal_menue)
        self.cr_kumben = s.knopf(ix + dw + 6, iy, kb, "✎", F.BG2, F.GEDIMMT, hf, je(10, 11))
        self.cr_kumben.geklickt.connect(self.crew_kanal_umbenennen)
        self.cr_kumben.setToolTip(ue("Namen ändern (leer = wieder automatisch aus Discord)"))
        self.cr_kweg = s.knopf(ix + dw + kb + 12, iy, kb, "🗑", F.BG2, F.GEDIMMT, hf, je(10, 11))
        self.cr_kweg.geklickt.connect(self.crew_kanal_entfernen)
        self.cr_kweg.setToolTip(ue("Kanal aus der Liste nehmen"))
        iy += hf + 6
        self.cr_link = Feld(s, ix - s.OX, iy, iw, hf, groesse=je(8, 10))
        self.cr_link.setStyleSheet(DB_FELD_STIL)
        self.cr_link.setPlaceholderText(ue("＋  Link zu einem weiteren Kanal einfügen (https://discord.com/channels/…)"))
        self.cr_link.returnPressed.connect(self.crew_link_speichern)
        self.cr_link.textChanged.connect(self.crew_link_getippt)
        iy += hf + 6
        self.cr_link_info = s.text(ix, iy, iw, None, "", groesse=8, fg=F.LEISE)
        y += hk_ + P + 14

        # Crew-Lobby | Commend nebeneinander
        hb = je(38, 46)
        hz = KO + hb + 8 + 20 + P
        # 1.2.4 (Wunsch 24.12.): rechts die Commend-Kachel mit der Namensliste, links Crew-Lobby und Karten-Overlay darunter
        klein = GROESSE == "klein"
        hk2, hf2 = je(32, 38), je(28, 32)
        hkk = KO + 2 * hk2 + 6 + 6 + hf2 + P
        hc = hz + 14 + hkk
        bw2 = (LW - 14) // 2
        kl_ = s.karte(CX, y, bw2, hz, ue("Crew-Lobby"), "🎮", F.BLAU)
        kl_.setzen(rechts="F10")
        self.cr_beitreten = s.knopf(CX + P, y + KO, bw2 - 2 * P, ue("🎮  Crew-Lobby beitreten"), F.BG2, F.AUS, hb,
                                    je(10, 11))
        self.cr_beitreten.setToolTip(ue("Auch mit F10 in GTA – nochmal F10 bricht ab. Läuft unsichtbar über deine Discord-App"))
        self.cr_beitreten.geklickt.connect(self.crew_beitreten_klick)
        self.cr_meldung = s.text(CX + P, y + KO + hb + 8, bw2 - 2 * P, None, "", groesse=9, gewicht=600,
                                 fg=F.GEDIMMT, kuerzen=True)
        cx2 = CX + bw2 + 14
        kc_ = s.karte(cx2, y, LW - bw2 - 14, hc, ue("Commend"), "👏", F.GRUEN)
        kc_.setzen(rechts="F11")
        nw = je(80, 130)
        cw2 = LW - bw2 - 14 - 2 * P - nw - 8
        self.cr_commend = s.knopf(cx2 + P, y + KO, cw2, ue("Commenden"), F.BG2, F.AUS, hb, je(10, 11))
        self.cr_commend.geklickt.connect(lambda: self.crew_commend_klick(True))
        self.cr_commend.setToolTip(ue("Liest in GTA die Spielerliste (Z), nimmt alle mit deiner Farbe und schickt /commend "
                                      "unsichtbar im gespiegelten Crew-Kanal"))
        self.cr_nurlesen = s.knopf(cx2 + P + cw2 + 8, y + KO, nw, ue("Nur lesen"), F.BG2, F.AUS, hb, 9)
        self.cr_nurlesen.geklickt.connect(lambda: self.crew_commend_klick(False))
        self.cr_c_meldung = s.text(cx2 + P, y + KO + hb + 8, LW - bw2 - 14 - 2 * P, None, "", groesse=9,
                                   gewicht=600, fg=F.GEDIMMT, kuerzen=True)
        from .festenamen import NamenListe
        y_namen = y + KO + hb + 8 + 24
        self.cr_namen = NamenListe(s, cx2 + P - s.OX, y_namen, LW - bw2 - 14 - 2 * P, y + hc - P - y_namen, DB_FELD_STIL,
                                   je(22, 28), je(8, 10))
        y += hz + 14

        # Karten-Overlay: Webseite bei T über GTA, 📌 = Minimap – Schalter im Kopf schaltet das ganze Modul
        kk = s.karte(CX, y, bw2, hkk, ue("GTA-Karte") if klein else ue("Karten-Overlay"), "🗺️", F.VIOLETT)
        self.cr_kt = Schalter(kk, bw2 - P - 44, 14, 44, 24)
        self.cr_kt.umgeschaltet.connect(lambda _w: self.crew_karte_klick())
        self.cr_kt.setToolTip(ue("Schaltet das ganze Karten-Overlay an oder aus: die Webseite bei T, die angeheftete "
                                 "Minimap und den Karten-Browser im Hintergrund"))
        ik = bw2 - 2 * P
        ky2 = y + KO + hk2 + 6
        self.cr_karte_bereich = s.knopf(ix, y + KO, ik, ue("✂  Bereich einstellen"), F.BG2, F.TEXT, hk2, je(9, 10))
        self.cr_karte_bereich.geklickt.connect(self.crew_karte_bereich)
        self.cr_karte_bereich.setToolTip(ue("Welcher Teil der Webseite bei T zu sehen ist – über einem Bild der ganzen Seite"))
        self.cr_karte_login = s.knopf(ix, ky2, ik, ue("🌐  Seite einrichten"), F.BG2, F.TEXT,
                                      hk2, je(9, 10))
        self.cr_karte_login.geklickt.connect(self.crew_karte_login)
        self.cr_karte_login.setToolTip(ue("Zeigt die Kartenseite als normales Fenster – dort einrichten (z. B. anmelden, "
                                          "Karte wählen), dann „Fertig“. Alles bleibt gespeichert"))
        self.cr_karte_link = Feld(s, ix - s.OX, ky2 + hk2 + 6, ik, hf2, groesse=je(8, 10))
        self.cr_karte_link.setStyleSheet(DB_FELD_STIL)
        self.cr_karte_link.setPlaceholderText(ue("Link der Karte (leer = {1})", karte.STANDARD_LINK))
        self.cr_karte_link.setText(ini.lesen(crew.INI, "Karte", "Link", ""))
        self.cr_karte_link.textChanged.connect(lambda t: karte.link_setzen(t))
        self.cr_karte_teile = (kk, self.cr_kt, self.cr_karte_bereich, self.cr_karte_login, self.cr_karte_link)
        self._commend_stand = ""

        # --- rechts: Kanal-Spiegel (Wunsch 13.12.) ----------------------------------------------------------
        y = y0
        s.label(X3, y, SP, ue("KANAL-SPIEGEL"))
        hk = je(32, 40)
        halb = (SP - 8) // 2
        self.cr_spiegel = s.knopf(X3, y + 18, halb, "", F.BG2, F.AUS, hk, je(9, 10))   # 20.12.: halb – daneben Töne
        self.cr_spiegel.geklickt.connect(self.crew_spiegel_klick)
        self.cr_spiegel.setToolTip(ue("Holt den Chat deines Crew-Kanals unsichtbar in den Hub und über GTA – deine Discord-App bleibt dabei in Ruhe"))
        # Wunsch 18.12.: kein Overlay-Knopf mehr (F7 klappt ein) – stattdessen Größe des Chats mit Vorschau
        self.cr_overlay = s.knopf(X3 + halb + 8, y + 18, SP - halb - 8, ue("⤢  Chat-Größe"), F.BG2, F.TEXT, hk, je(9, 10))
        self.cr_overlay.geklickt.connect(lambda: ChatGroesseDialog(self.hub).show())
        self.cr_overlay.hide()                           # Wunsch 18.12.: keine Chat-Größe mehr – ein fester, guter Chat
        # Wunsch 20.12.: Chat-Töne – leiser „Plopp“ bei neuen Nachrichten, Glocke bei @Erwähnung / Antwort an dich
        self.cr_ton = s.knopf(X3 + halb + 8, y + 18, SP - halb - 8, "", F.BG2, F.AUS, hk, je(9, 10))
        # Wunsch 20.12.: einladender – ein normaler Klick öffnet das Menü mit allem (an/aus + beide Ton-Listen)
        self.cr_ton.geklickt.connect(lambda: self.crew_ton_menue(None))
        self.cr_ton.setToolTip(ue("Töne über GTA bei neuen Nachrichten und wenn dich jemand erwähnt oder dir antwortet – "
                                  "Klick: an/aus, Töne auswählen und anhören, Bilder, Smileys und GIFs im Chat"))
        self.cr_ton.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.cr_ton.customContextMenuRequested.connect(self.crew_ton_menue)
        y += 18 + hk + 6
        hz = je(24, 28)
        self.cr_kanal = s.text(X3, y, SP, hz, "", groesse=8, gewicht=600, fg=F.GEDIMMT, kuerzen=True)
        self.cr_kanal.geklickt.connect(self.crew_randlos_klick)
        y += hz + 2
        self.cr_oeffnen = s.knopf(X3, y, SP, "", F.BG2, F.AUS, hz, 8)     # 1.1.67: keine Quelle mehr zum Auswählen
        self.cr_oeffnen.geklickt.connect(self.crew_kanal_oeffnen_klick)
        y += hz + 8
        y_tipp = HOEHE - je(56, 74)
        y_meld = y_tipp - je(18, 22)
        hs = je(30, 36)
        y_feld = y_meld - 6 - hs
        self.cr_chat = ChatAnsicht(s, X3 - s.OX, y, SP, y_feld - 8 - y, je(8, 9))
        self.cr_karte = StatusKarte(s, X3 - s.OX, y, SP, y_feld - 8 - y)
        self.cr_karte.geklickt.connect(lambda: kanal.daten.get("anmelden") and not webkanal.gezeigt
                                       and self.crew_kanal_oeffnen_klick())
        sk = je(70, 90)
        self.cr_eingabe = Feld(s, X3 - s.OX, y_feld, SP - sk - 6, hs, groesse=je(8, 10))
        self.cr_eingabe.setStyleSheet(DB_FELD_STIL)
        self.cr_eingabe.setPlaceholderText(ue("Nachricht an den Crew-Kanal …"))
        self.cr_eingabe.setMaxLength(kanal.MAX_ZEICHEN)
        self.cr_eingabe.returnPressed.connect(self.crew_senden_klick)
        self.cr_senden = s.knopf(X3 + SP - sk, y_feld, sk, ue("Senden"), F.BG2, F.AUS, hs, je(9, 10))
        self.cr_senden.geklickt.connect(self.crew_senden_klick)
        self.cr_senden.setToolTip(ue("Holt Discord kurz nach vorne, tippt die Nachricht ins leere Eingabefeld und "
                                     "schickt sie ab – nur im gemerkten Crew-Kanal"))
        self.cr_s_meldung = s.text(X3, y_meld, SP, None, "", groesse=8, gewicht=600, fg=F.GEDIMMT, kuerzen=True)
        self._kanal_stand = -1
        s.fuss(ue("Kein Bot, kein Discord-Token: der Hub liest wie ein Screenreader (Windows-Bedienungshilfen) und tippt wie du"))

        # Wunsch 19.12.: Neu installiert -> nur ein leuchtender „Jetzt einrichten“-Knopf, nichts startet von selbst.
        # Liegt über der Seite (zuletzt gebaut = obenauf) und fängt die Klicks ab, bis du einrichtest.
        iy = je(86, 122, 130)
        self.cr_intro = [s.text(CX, iy, BREITE - CX, HOEHE - iy, "", bg=F.BG)]
        ty = iy + je(70, 150, 200)
        self.cr_intro_titel = s.text(CX, ty, GW, None, ue("Crew-Chat in GTA"), groesse=16, gewicht=700, fg=F.TEXT,
                                     ausrichtung="mitte")
        self.cr_intro_text = s.text(CX + GW // 8, ty + 44, GW * 3 // 4, je(60, 70), "", groesse=10, fg=F.GEDIMMT,
                                    umbruch=True, ausrichtung="mitte")
        self.cr_intro += [self.cr_intro_titel, self.cr_intro_text]
        bw = je(240, 280)
        self.cr_intro_knopf = s.text(CX + (GW - bw) // 2, ty + 44 + je(76, 90), bw, je(44, 50), ue("Jetzt einrichten"),
                                     groesse=12, gewicht=700, fg=F.WEISS, bg=F.BTN_BLAU, ausrichtung="mitte", mitte=True)
        self.cr_intro_knopf.geklickt.connect(self.crew_einrichten_klick)
        self.cr_intro.append(self.cr_intro_knopf)
        self._intro_phase = 0.0
        self._intro_glanz = QTimer(self)
        self._intro_glanz.setInterval(50)
        self._intro_glanz.timeout.connect(self._intro_leuchten)

    def crew_eingerichtet(self) -> bool:
        return bool(crew.link())                          # 1.1.67: ohne Kanal führt der Einrichten-Knopf hin

    def crew_einrichten_klick(self) -> None:
        """1.1.67 (Wunsch 22.12.: „2 Knöpfe drücken, anmelden und fertig“): öffnet das Discord-Fenster mit einer Leiste
        darüber, die durch die zwei Schritte führt. Nochmal = abbrechen."""
        if kanal.einrichten["an"]:
            kanal.einrichten_abbrechen()
        elif webkanal.browser()[1]:
            protokoll("Crew: „Jetzt einrichten“ geklickt")
            if kanal.einrichten_starten():
                self._einricht_leiste = EinrichtLeiste(self.hub, self._einrichten_fertig)
        else:
            self._browser_holen()
        self.aktualisieren()

    def _einrichten_fertig(self, ok: bool) -> None:
        self._einricht_leiste = None
        if ok:
            self._kanal_stand = -1
            self.hub.info(ue("Fertig – der Chat erscheint gleich hier und in GTA"), 4000)
        elif kanal.einrichten["fehler"]:
            self.hub.info(kanal.einrichten["fehler"], 4000)
        self.aktualisieren()

    def _intro_texte(self) -> None:
        if kanal.einrichten["an"]:
            self.cr_intro_text.setzen(ue("Weiter geht es im Discord-Fenster: anmelden, Crew-Kanal anklicken, übernehmen."))
            self.cr_intro_knopf.setzen(ue("Abbrechen"))
        elif webkanal.chrome_laedt:
            self.cr_intro_text.setzen(ue("Chrome wird installiert – das dauert ein, zwei Minuten. Danach geht es von selbst weiter."))
            self.cr_intro_knopf.setzen(ue("Installiert …"))
        elif not webkanal.browser()[1]:
            self.cr_intro_text.setzen(ue("Der Chat braucht einmal Google Chrome, das fehlt auf diesem PC. Mit dem Klick installiert der "
                                         "Hub es und du akzeptierst die Bedingungen von Google. Danach meldest du dich nur noch an."))
            self.cr_intro_knopf.setzen(ue("Chrome installieren"))
        else:
            self.cr_intro_text.setzen(ue("Lies und schreib im Discord-Kanal deiner Crew direkt in GTA, tritt Lobbys mit F10 bei und "
                                         "commende mit F11. Du meldest dich nur einmal bei Discord an und klickst deinen Kanal an."))
            self.cr_intro_knopf.setzen(ue("Jetzt einrichten"))

    def _intro_leuchten(self) -> None:
        """Sanftes Pulsieren (2 s) zwischen Blau und Hellblau – nur solange der Knopf sichtbar ist."""
        if not self.cr_intro_knopf.isVisible():
            self._intro_glanz.stop()
            return
        self._intro_phase = (self._intro_phase + 0.05 / 2.0) % 1.0
        t = (1 - math.cos(self._intro_phase * 2 * math.pi)) / 2
        a, b = (0x1D, 0x4E, 0xD8), (0x60, 0xA5, 0xFA)
        self.cr_intro_knopf.farbe(F.WEISS, "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b)))

    def _akt_crew(self) -> None:
        intro = not self.crew_eingerichtet()
        for w in self.cr_intro:
            w.setVisible(intro)
        if intro:
            self._intro_texte()
        if intro and not self._intro_glanz.isActive():
            self._intro_glanz.start()
        for w in self.cr_karte_teile:
            w.setVisible(kanal.an() or karte.an())      # 19.12.: Karte (gtaweb) erst, wenn der Spiegel an ist
        beitritt = crew.laeuft or crew.wartet_auf_platz
        geht = not beitritt and bool(crew.link())
        nacht = MODERN                                    # 1.1.24: edel wie gewählte Felder, Abbrechen scharf rot
        self.cr_beitreten.edel = nacht and geht
        self.cr_beitreten.scharf = nacht and beitritt
        self.cr_beitreten.farbe(("FCA5A5" if beitritt else A.TEXT_HELL) if nacht and (geht or beitritt)
                                else F.WEISS if geht or beitritt else F.AUS,
                                F.BTN_STOPP if beitritt else F.BTN_BLAU if geht else F.BG2)
        self.cr_beitreten.setzen(ue("■  Abbrechen") if beitritt else ue("🎮  Beitreten") if GROESSE == "klein"
                                 else ue("🎮  Crew-Lobby beitreten"))
        hat = bool(crew.link())
        liste = crew.kanaele()
        gew = crew._finden(liste, crew.link())
        self.cr_kwahl.setzen(crew.kanal_anzeige(gew) if gew else ue("Noch kein Kanal – Link unten einfügen"))
        self.cr_kwahl.farbe(F.TEXT if gew else F.GELB)
        self.cr_kwahl.setToolTip(gew["link"] if gew else "")
        for k in (self.cr_kumben, self.cr_kweg):
            k.farbe(F.TEXT if gew else F.AUS, F.BG2)          # 1.1.3: wie das Kanal-Feld daneben
        self.cr_link_info.setzen(ue("{1} Kanäle gespeichert – oben wechseln", len(liste)) if len(liste) > 1
                                 else ue("Gespeichert – öffnet direkt die Discord-App") if hat
                                 else ue("Noch kein Link – ohne ihn weiß der Hub nicht, welcher Kanal"))
        self.cr_link_info.farbe(F.GRUEN if hat else F.GELB)
        farbe = {"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}.get(crew.meldung_art, F.GEDIMMT)
        self.cr_meldung.setzen(crew.meldung)
        self.cr_meldung.farbe(farbe)
        self.cr_status.setzen(ue("● Tritt bei …") if crew.laeuft else crew.platz_status
                              if crew.wartet_auf_platz and not crew.commend_laeuft else ue("● Liest die Spielerliste …")
                              if crew.commend_laeuft else ue("● Bereit"))
        self.cr_status.farbe(F.TUERKIS if beitritt or crew.commend_laeuft else F.GEDIMMT)
        c_geht = not crew.commend_laeuft and not crew.laeuft
        self.cr_commend.edel = MODERN and c_geht
        self.cr_commend.farbe((A.TEXT_HELL if MODERN else F.WEISS) if c_geht
                              else F.TUERKIS if crew.commend_laeuft else F.AUS,
                              F.BTN_BLAU if c_geht else F.BG2)
        self.cr_commend.setzen(ue("●  Liest …") if crew.commend_laeuft else ue("●  Sendet …") if kanal._commend
                               else ue("Commenden") if GROESSE == "klein" else ue("👏  Crew commenden"))
        self.cr_nurlesen.farbe(F.TEXT if c_geht else F.AUS, F.BTN_NORM if c_geht else F.BG2)
        self.cr_c_meldung.setzen(crew.commend_meldung)
        self.cr_c_meldung.setToolTip(crew.commend_meldung)
        self.cr_namen.auffrischen()
        ka = karte.an()
        self.cr_kt.blockSignals(True)
        self.cr_kt.setzen(ka)
        self.cr_kt.blockSignals(False)
        if karte.angemeldet_zeigen:                      # Wunsch 20.12.: Anmelden mit „Fertig“ abschließen
            self.cr_karte_login.setzen(ue("✓  Fertig"))
            self.cr_karte_login.farbe(F.WEISS, F.BTN_START)
        else:
            self.cr_karte_login.setzen(ue("🌐  Seite einrichten"))
            self.cr_karte_login.farbe(F.TEXT, F.BG2)
        self.cr_c_meldung.farbe({"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}.get(crew.commend_art, F.GEDIMMT))
        # Kanal-Spiegel
        sp, ov = kanal.an(), kanal.overlay_an()
        self.cr_spiegel.setzen(ue("●  Spiegeln") if sp else ue("○  Spiegeln"))
        if not sp and crew.link():                     # 1.1.52: Kanal da, Spiegel aus -> Knopf lädt zum Klicken ein
            self.cr_spiegel.farbe(F.WEISS, F.BTN_START)
        else:
            self.cr_spiegel.farbe(F.TUERKIS if sp else F.GEDIMMT, F.TUERKIS_BG if sp else F.BG2)
        self.cr_overlay.farbe(F.TEXT, F.BTN_NORM)
        ton = kanal.ton_an()
        self.cr_ton.setzen(ue("🔔  Töne & Bilder") if ton else ue("🔕  Töne & Bilder"))
        self.cr_ton.farbe(F.TUERKIS if ton else F.GEDIMMT, F.TUERKIS_BG if ton else F.BG2)
        d = kanal.daten
        self._exklusiv_hinweis = sp and ov and getattr(self.hub, "gta_exklusiv", False)
        pause = kanal.ruht()
        if not sp:
            k_text, k_farbe = ue("Aus – „Spiegeln“ einschalten"), F.LEISE
        elif pause:
            k_text, k_farbe = (ue("⏸  Pausiert, solange du AFK bist") if kanal.afk_ruht()
                               else ue("⏸  Pausiert – startet von selbst mit GTA")), F.GEDIMMT
        elif self._exklusiv_hinweis:
            k_text, k_farbe = ue("⚠ Exklusives Vollbild: kein Overlay möglich – Klick: auf „Randloses Fenster“ umstellen "
                                 "(sieht gleich aus, gilt ab dem nächsten GTA-Start)"), F.GELB
        elif d["hinweis"]:
            k_text, k_farbe = d["hinweis"], {"warn": F.GELB, "fehler": F.ROT}.get(d["art"], F.GEDIMMT)
        elif d["kanal"]:
            k_text, k_farbe = "# " + d["kanal"], F.TUERKIS
        else:
            k_text, k_farbe = ue("Liest Discord …"), F.GEDIMMT
        self.cr_kanal.setzen(k_text)
        self.cr_kanal.farbe(k_farbe)
        self.cr_kanal.setToolTip(k_text)
        q = kanal.quelle()
        oeff = bool(crew.link()) and not kanal.sendet and not crew.laeuft
        blau = False
        if q == "browser":
            if webkanal.gezeigt:
                self.cr_oeffnen.setzen(ue("Discord-Fenster verstecken"))
            elif d.get("anmelden"):
                self.cr_oeffnen.setzen(ue("Bei Discord anmelden"))
                blau = oeff and sp
            else:
                self.cr_oeffnen.setzen(ue("Discord-Fenster zeigen"))
            self.cr_oeffnen.setToolTip(ue("Zeigt das Fenster, aus dem der Chat kommt (zum Anmelden oder Nachsehen), bzw. "
                                          "versteckt es wieder"))
            oeff = oeff and sp
        else:
            self.cr_oeffnen.setzen(ue("Kanal öffnen"))
            self.cr_oeffnen.setToolTip(ue("Öffnet den Crew-Kanal über deinen Link in der Discord-App"))
        self.cr_oeffnen.farbe(F.WEISS if oeff else F.AUS, F.BTN_BLAU if blau else F.BTN_NORM if oeff else F.BG2)
        # Große Status-Karte, solange keine Nachrichten zu sehen sind
        if not sp:
            self.cr_karte.setzen("💬", ue("Kanal-Spiegel ist aus"), ue("„Spiegeln“ oben einschalten – dann zeigt der Hub hier deinen Crew-Kanal"),
                                 F.GEDIMMT, False)
        elif pause:                                      # 19.12.: ruhig, ohne Ladebalken – es lädt ja nichts
            self.cr_karte.setzen("⏸", ue("Chat pausiert"),
                                 ue("Ein AFK-Skript läuft – der Chat ruht und spart Leistung. Danach ist er von selbst wieder da.")
                                 if kanal.afk_ruht() else
                                 ue("GTA läuft nicht – der Chat ruht und spart Strom. Sobald GTA startet, ist er von selbst wieder da."), F.GEDIMMT, False)
        elif d.get("anmelden"):
            self.cr_karte.setzen("🔑", ue("Bei Discord anmelden"),
                                 ue("Hier klicken und im Fenster anmelden, am einfachsten per QR-Code mit dem Handy. "
                                    "Danach macht der Hub den Rest – einfach kurz warten."), F.GELB, False)
        elif d["art"] in ("warn", "fehler") and d["hinweis"]:
            self.cr_karte.setzen("⚠", d["hinweis"], "", F.GELB if d["art"] == "warn" else F.ROT, False)
        else:
            self.cr_karte.setzen("⏳", d["hinweis"] or ue("Verbinde mit Discord …"),
                                 ue("Beim ersten Mal kann das bis zu einer Minute dauern – bitte warten"), F.TUERKIS, True)
        self.cr_karte.setVisible(not (sp and d["nachrichten"]) or pause)
        if d["stand"] != self._kanal_stand:
            self._kanal_stand = d["stand"]
            self.cr_chat.setzen(kanal.als_html(d["nachrichten"], CHAT_FARBEN) if sp else "")
        geht = sp and not kanal.sendet and bool(self.cr_eingabe.text().strip())
        self.cr_senden.farbe(F.WEISS if geht else F.TUERKIS if kanal.sendet else F.AUS,
                             F.BTN_BLAU if geht else F.BG2)
        self.cr_senden.setzen(ue("● Sendet") if kanal.sendet else ue("Senden"))
        self.cr_s_meldung.setzen(kanal.meldung)
        self.cr_s_meldung.farbe({"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}.get(kanal.meldung_art, F.GEDIMMT))

    def crew_link_getippt(self, text: str) -> None:
        """Wunsch 14.12./15.12.: ein eingefügter Link gilt sofort – ohne Enter: kommt in die Liste und wird gewählt."""
        t = text.strip()
        if t and crew.LINK_MUSTER.search(t):
            alt = crew.link()
            if crew.kanal_hinzufuegen(t):
                self.cr_link.blockSignals(True)
                self.cr_link.clear()
                self.cr_link.blockSignals(False)
                self._spiegel_mit_kanal()
                self._kanal_gewaehlt(alt)

    def _spiegel_mit_kanal(self) -> None:
        """1.1.52 (Wunsch 21.12.: Einrichten wirkte komisch – Spiegeln musste man extra finden): neuer Kanal
        eingefügt -> Spiegeln geht von selbst an."""
        if kanal.an():
            self.hub.info(ue("Kanal gespeichert"))
            return
        kanal.an_setzen(True)
        self._kanal_stand = -1
        protokoll("Crew: neuer Kanal eingefügt – Spiegeln eingeschaltet")
        self.hub.info(ue("Kanal gespeichert – Spiegeln ist jetzt an"), 3000)

    def _kanal_gewaehlt(self, alt: str) -> None:
        if crew._kid(crew.link()) != crew._kid(alt):
            e = crew._finden(crew.kanaele(), crew.link())
            kanal.kanal_gewechselt(crew.kanal_anzeige(e) if e else "")
        self.aktualisieren()

    def crew_kanal_menue(self) -> None:
        """Wunsch 20.12.: gespeicherte Kanäle als Liste im Hub-Fenster (kein Windows-Menü – clippt/flackert nicht)."""
        from .tonblatt import ListenAuswahl
        jetzt = crew._kid(crew.link())
        eintraege = [(crew.kanal_anzeige(e), e["link"], crew._kid(e["link"]) == jetzt) for e in crew.kanaele()]
        ListenAuswahl(self, self.cr_kbox, eintraege, self.crew_kanal_waehlen,
                      ue("Noch kein Kanal – Link unten einfügen")).zeigen()

    def crew_kanal_waehlen(self, link_: str) -> None:
        if crew.laeuft or kanal.sendet:
            crew._setzen(ue("Kanal wechseln geht gleich – Crew-Lobby beitreten bzw. Senden läuft noch"), "warn")
            self.aktualisieren()
            return
        alt = crew.link()
        crew.kanal_waehlen(link_)
        self._kanal_gewaehlt(alt)

    def crew_kanal_umbenennen(self) -> None:
        e = crew._finden(crew.kanaele(), crew.link())
        if not e:
            return
        name, ok = QInputDialog.getText(self, ue("Kanal umbenennen"),
                                        ue("Name im Dropdown (leer = automatisch aus Discord):"), text=e["name"])
        if ok:
            crew.kanal_umbenennen(e["link"], name)
            self.aktualisieren()

    def crew_kanal_entfernen(self) -> None:
        if crew.laeuft or kanal.sendet:
            return
        e = crew._finden(crew.kanaele(), crew.link())
        if not e:
            return
        alt = crew.link()
        crew.kanal_entfernen(e["link"])
        crew._setzen(ue("„{1}“ aus der Liste genommen", crew.kanal_anzeige(e)), "info")
        self._kanal_gewaehlt(alt)

    def crew_link_speichern(self, leise: bool = False) -> None:
        if not self.cr_link.text().strip():
            return
        if crew.kanal_hinzufuegen(self.cr_link.text()):
            self._spiegel_mit_kanal()
        elif not leise:
            self.hub.info(ue("Das ist kein Discord-Kanal-Link (https://discord.com/channels/…)"), 3000)
        self.aktualisieren()

    def crew_randlos_klick(self) -> None:
        """Wunsch 18.12.: Overlay im Vollbild – GTA auf „Randloses Fenster“ stellen (Windows zeigt nur darüber etwas an).
        Der Hub schreibt es wie auf der Seite Einstellungen: läuft GTA, erst nach dem Beenden."""
        if not getattr(self, "_exklusiv_hinweis", False):
            return
        b, n = gtaeinstellungen.GRUND["Modus"]
        if gtaeinstellungen.geaendert:
            crew._setzen(ue("Erst deine GTA-Einstellungen speichern oder verwerfen (Seite Einstellungen)"), "warn")
        elif gtaeinstellungen.setzen(b, n, "2") or gtaeinstellungen.wert(b, n) == "2":
            if gtaeinstellungen.geaendert:
                wie = gtaeinstellungen.speichern()
                protokoll(f"Crew: GTA auf „Randloses Fenster“ gestellt (Overlay im Vollbild, {wie})")
            crew._setzen(ue("GTA steht ab dem nächsten Start auf „Randloses Fenster“ – dann ist das Overlay sichtbar"), "ok")
        else:
            crew._setzen(ue("Keine settings.xml gefunden – GTA einmal starten"), "warn")
        self.hub.gta_exklusiv = False
        self.aktualisieren()

    def _karte_wartet(self) -> bool:
        """Wunsch 20.12.: Karten-Knöpfe sicher gegen Doppelklicks – solange der Karten-Browser startet/schließt,
        passiert nichts (sonst gäbe es doppelte Fenster)."""
        jetzt = time.monotonic()
        if karte.beschaeftigt() or jetzt - getattr(self, "_karte_klick_t", 0.0) < 1.0:
            self.hub.info(ue("Karten-Browser ist gerade beschäftigt – kurz warten"), 2500)
            return True
        self._karte_klick_t = jetzt
        return False

    def crew_karte_klick(self) -> None:
        """Wunsch 20.12.: schaltet das ganze Modul – Karte bei T, Minimap und Karten-Browser."""
        if self._karte_wartet():
            return
        karte.an_setzen(not karte.an())
        if karte.an() and gta.gta_da():
            threading.Thread(target=karte.starten, daemon=True, name="Karte-Start").start()
        if not karte.an():
            self.hub.karte_aus()
        self.aktualisieren()

    def crew_karte_login(self) -> None:
        if karte.angemeldet_zeigen:                      # Wunsch 20.12.: zweiter Klick = „✓ Fertig“
            karte.anmelden_fertig()
            crew._setzen(ue("Karte übernommen – sie läuft jetzt unsichtbar und geht mit T auf"), "ok")
            self.aktualisieren()
            return
        if self._karte_wartet():
            return
        if not karte.an():
            karte.an_setzen(True)
        if winapi.gta_aktiv():
            crew._setzen(ue("Erst aus GTA heraus (Alt+Tab) – das Fenster käme sonst über GTA"), "warn")
            return
        threading.Thread(target=karte.anmelden, daemon=True, name="Karte-Anmelden").start()
        crew._setzen(ue("Karte geht auf – auf der Webseite anmelden und einrichten, dann hier „✓ Fertig“"), "ok")
        self.aktualisieren()

    def crew_commend_klick(self, senden: bool = False) -> None:
        if crew.commend_laeuft or crew.laeuft or kanal._commend:
            return
        if cashflow.sequenz_aktiv or arenagrind.laeuft() or gtastart.laeuft or gtafenster.laeuft:
            self.hub.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return
        if crew.commend(senden) and senden:
            self.hub.commend_laeuft_zeigen()
        self.aktualisieren()

    def crew_karte_bereich(self) -> None:
        """Wunsch 19.12.: sichtbaren Bereich + Minimap-Ausschnitt nur noch hier einstellen (nicht im Spiel)."""
        from .kartenwahl import KartenDialog
        alt = getattr(self, "_karten_dialog", None)
        if alt is not None and alt.isVisible():
            alt.raise_()
            alt.activateWindow()
            return
        if karte.angemeldet_zeigen:
            self.hub.info(ue("Erst das Einrichten mit „✓ Fertig“ abschließen"), 3000)
            return
        if self._karte_wartet():
            return
        if not karte.an():
            karte.an_setzen(True)
        self._karten_dialog = KartenDialog(self)
        self._karten_dialog.show()
        self.aktualisieren()

    def crew_ton_klick(self) -> None:
        an = not kanal.ton_an()
        kanal.ton_setzen(an)
        if an:                                           # gleich Probe hören: erst der leise, dann der markante
            from Lib import klang
            klang.chat_neu()
            QTimer.singleShot(450, klang.chat_erwaehnt)
        self.aktualisieren()

    def crew_ton_menue(self, pos=None) -> None:
        """Wunsch 20.12.: Chat-Töne & Bilder als eigene Karte im Hub-Fenster statt Menü: vier Schalter oben, darunter
        für neue Nachricht / Erwähnung / sucht Hilfe je eine Spalte mit allen Tönen (Klick wählt + spielt vor)."""
        from .tonblatt import TonBlatt
        from Lib import emojis
        if getattr(self, "_tonblatt", None) is None:
            def sicht_um(art):                           # „Bilder“, „Smileys“ oder „GIFs“
                emojis.schalter_setzen(art, not emojis.schalter(art))
                protokoll(f"Chat: {art} {'an' if emojis.schalter(art) else 'aus'}")
            self._tonblatt = TonBlatt(self, kanal.ton_an, self.crew_ton_klick, emojis.schalter, sicht_um,
                                      self._ton_waehlen, self.aktualisieren)
        self._tonblatt.zeigen()

    def _ton_waehlen(self, art: str) -> str:
        """1.1.15: eigenen Ton in die Bibliothek aufnehmen (Kopie in Daten\\Töne) – liefert den Schlüssel."""
        from PySide6.QtWidgets import QFileDialog
        from Lib import klang
        datei, _f = QFileDialog.getOpenFileName(self, ue("Eigenen Ton hinzufügen"), os.path.expanduser("~"),
                                                ue("Töne") + " (*.wav *.mp3)")
        if not datei:
            return ""
        try:
            schl = klang.eigen_hinzufuegen(datei, art)
            protokoll(f"Chat-Ton: eigener Ton hinzugefügt ({os.path.basename(datei)})")
            return schl
        except Exception as e:
            protokoll(f"Chat-Ton: Datei ging nicht ({e!r})")
            return ""

    def crew_spiegel_klick(self) -> None:
        kanal.an_setzen(not kanal.an())
        self._kanal_stand = -1
        self.aktualisieren()

    def crew_kanal_oeffnen_klick(self) -> None:
        self.crew_link_speichern(leise=True)
        if not crew.link():
            self.hub.info(ue("Erst den Link zum Discord-Kanal eintragen"), 3000)
            return
        if kanal.quelle() == "browser":
            if not kanal.an():
                self.hub.info(ue("Erst „Spiegeln“ einschalten"), 3000)
                return
            kanal.browser_knopf()
        else:
            kanal.kanal_oeffnen()
        self.aktualisieren()

    def _browser_holen(self) -> None:
        """1.1.67: Auf dem PC ist gar kein passender Browser (Windows bringt sonst Edge mit) – einmal Chrome holen, dann
        geht das Einrichten von selbst weiter. Dass Chrome installiert wird, steht vorher am Knopf."""
        self._chrome_da = None
        if not webkanal.chrome_installieren(lambda exe: setattr(self, "_chrome_da", exe)):
            return
        self._chrome_uhr = QTimer(self)

        def schauen() -> None:                           # Ergebnis im Oberflächen-Thread abholen
            if self._chrome_da is None:
                return
            self._chrome_uhr.stop()
            if self._chrome_da:
                self.crew_einrichten_klick()
            else:
                self.hub.info(ue("Chrome ließ sich nicht installieren – ich öffne die Seite von Google"), 6000)
                os.startfile(webkanal.CHROME_SEITE)
            self.aktualisieren()
        self._chrome_uhr.timeout.connect(schauen)
        self._chrome_uhr.start(500)

    def crew_senden_klick(self) -> None:
        t = self.cr_eingabe.text().strip()
        if not t:
            return
        if not kanal.an():
            self.hub.info(ue("Erst „Spiegeln“ einschalten"), 3000)
            return
        if cashflow.sequenz_aktiv or arenagrind.laeuft() or gtastart.laeuft or gtafenster.laeuft or autos.laeuft:
            self.hub.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return
        if kanal.senden(t, int(self.winId())):
            self.cr_eingabe.clear()
        self.aktualisieren()

    def crew_beitreten_klick(self, aus_gta: bool = False) -> None:
        """aus_gta: F10 in GTA. 1.1.36: Kurz nach „Keine Einladung“ heißt F10 „im Chat höflich fragen“."""
        if crew.laeuft:
            crew.abbrechen()
            return
        if crew.wartet_auf_platz:                      # 1.1.103: nur aufhören – das nächste F10 fängt neu an
            crew.platz_abbrechen()
            self.aktualisieren()
            return
        if aus_gta and crew.frage_offen():
            self.hub.einladung_erfragen()
            return
        self.crew_link_speichern(leise=True)
        if not crew.link():
            self.hub.info(ue("Erst den Link zum Discord-Kanal eintragen"), 3000)
            return
        grund = self.hub.skript_grund()
        if grund:
            if aus_gta:
                protokoll(f"F10: übersprungen – {grund}")
            self.hub.info(ue("Geht gerade nicht – {1}", grund), 3500)
            return
        if crew.beitreten(aus_gta):
            self.hub.karte_laden(ue("Trete der Lobby bei …"), ue("Suche die neueste Einladung"),
                                 lambda: crew.meldung, lambda: crew.laeuft)
        self.aktualisieren()

    # --------------------------------------------------------------------------
    # SEITE: Autos (Garagen über den Mechaniker)
    # --------------------------------------------------------------------------
    AUTOS_SCHRITTE = ("1. „Garagen scannen“: der Hub öffnet Interaktionsmenü → Fahrzeuge verwalten → Fahrzeugstandorte und liest\n"
                      "    jede Garage mit allen Stellplätzen ein (auch Etagen und leere Plätze).\n"
                      "2. Bei „Hoch bis Mechaniker“ einstellen, wie oft du in den Handy-Kontakten hoch musst, bis er markiert ist.\n"
                      "3. Auto wählen und „Anfordern“ (oder Doppelklick) – der Hub ruft den Mechaniker an und bestellt genau dieses.")

    def _seite_autos(self) -> None:
        s = self.seiten["autos"] = Seite(self)
        s.titel(ue("Autos"), ue("Deine Garagen einlesen und Autos per Mechaniker anfordern"), AKZENT["autos"])
        y = je(86, 122, 130)
        self.au_status = s.text(CX, y, CW, None, ue("● Bereit"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        # 1.1.0: drei Karten nebeneinander (Platz für weitere Funktionen) statt Erklärtext + Knopfreihe
        y = je(124, 170, 190)
        KO, P = je(44, 52), 16
        kh = je(36, 44)
        ch = KO + kh + P
        km = s.karte(X1, y, SP, ch, ue("Mechaniker"), "📞", F.ORANGE)
        km.setzen(rechts=je("", ue("so oft hoch")))
        bw = je(30, 38)
        self.au_minus = s.knopf(X1 + P, y + KO, bw, "−", F.BG2, F.ROT, kh, 12)
        self.au_hoch = s.text(X1 + P + bw + 6, y + KO, SP - 2 * P - 2 * bw - 12, kh, "", groesse=12, gewicht=700,
                              fg=F.WEISS, bg=F.AKTIV, ausrichtung="mitte", mitte=True)
        self.au_plus = s.knopf(X1 + SP - P - bw, y + KO, bw, "+", F.BG2, F.GRUEN, kh, 12)
        self.au_minus.geklickt.connect(lambda: self.autos_hoch_klick(-1))
        self.au_plus.geklickt.connect(lambda: self.autos_hoch_klick(1))
        # 1.2.11 (Wunsch 24.12.): leise wie die Notizen der Nachbarkarten statt orange – das sah nach einem Fehler aus.
        # Drinnen gibt es „Fahrzeugstandorte“ im Interaktionsmenü nicht
        s.karte(X2, y, SP, ch, ue("Garagen"), "🅿️", F.ORANGE).setzen(rechts=je(ue("nur draußen"), ue("nur draußen möglich")))
        self.au_scan = s.knopf(X2 + P, y + KO, SP - 2 * P, ue("🔍  Garagen scannen"), F.BG2, F.AUS, kh, je(10, 11))
        self.au_scan.geklickt.connect(self.autos_scan_klick)
        self.au_scan.setToolTip(ue("Geht nur draußen: vorher Garage, Unternehmen oder Villa verlassen"))
        s.karte(X3, y, SP, ch, ue("Auto holen"), "🚗", F.ORANGE).setzen(rechts=je("", ue("Doppelklick in der Liste")))
        self.au_hol = s.knopf(X3 + P, y + KO, SP - 2 * P, ue("🚗  Anfordern"), F.BG2, F.AUS, kh, je(10, 11))
        self.au_hol.geklickt.connect(self.autos_anfordern_klick)
        y += ch - 16 - kh + 8
        y += 16 + kh + 8
        # 1.2.6 (Wunsch 24.12.): ein Feld mit Reitern statt zweier Umschalter – alles darunter gehört zusammen
        th, IP = je(30, 38), je(10, 14)
        self.au_reiter = ReiterFeld(s, CX - s.OX, y, GW, HOEHE - je(34, 46) - y, [
            ("garagen", ue("Garagen")), ("meine", ue("Meine Autos")), ("alle", ue("Alle Fahrzeuge"))], th, je(9, 10.5))
        self.au_reiter.gewaehlt.connect(self.au_ansicht_setzen)
        mx = CX + int(self.au_reiter.breit) + 12
        # 1.2.9 (Wunsch 24.12.): ein Suchfeld für alle drei Reiter
        sb, sh = je(168, 270), th - je(6, 8)
        self.au_suche = SuchFeld(s, CX + GW - sb - s.OX, y, sb, sh, je(ue("Auto suchen …"), ue("Auto, Marke oder Garage suchen …")),
                                 je(9, 10))
        self.au_suche.textChanged.connect(self._au_suche_neu)
        self.au_suche.returnPressed.connect(self.au_ersten_waehlen)
        self.au_gesucht, self.au_offen = "", None
        self.au_meldung = s.text(mx, y, CX + GW - sb - 12 - mx, th - 2, "", groesse=9, gewicht=600, fg=F.GEDIMMT,
                                 ausrichtung="rechts", mitte=True, kuerzen=True)
        y += th + je(8, 12)
        IX, IW = CX + IP, GW - 2 * IP
        # Feste Liste (Wunsch 13.12.), seit 1.2.10 eine für alle Garagen wie in GTA (Wunsch 24.12.: Spezialgaragen sind nur
        # für das Skript etwas Eigenes) – einmal aufgebaut, beim Scannen werden nur die Felder gefüllt
        lg = s.label(IX, y, IW // 2, ue("GARAGEN"))
        self.au_stand = s.text(IX + IW // 2, y, IW - IW // 2, None, "", groesse=8, fg=F.LEISE, ausrichtung="rechts")
        ly = y + 18
        lh = HOEHE - je(34, 46) - IP - ly
        bb, bg = je(90, 260), je(130, 320)
        self.au_baum = Liste(s, IX - s.OX, ly, IW, lh, [ue("Garage / Etage / Platz"), ue("Belegt"), ue("Gescannt")],
                             [IW - bb - bg, bb, bg - 16])
        self.au_baum.setRootIsDecorated(True)
        self.au_baum.setFont(schrift(je(9, 10)))
        self.au_baum.itemDoubleClicked.connect(lambda *_: self.autos_anfordern_klick())
        self.au_baum.itemSelectionChanged.connect(self.aktualisieren)
        self.au_baum_stand = self.au_bau = None
        self.au_felder = {}
        self.au_leer = s.text(IX, ly + je(60, 90), IW, None, "", groesse=je(10, 11), fg=F.GEDIMMT, ausrichtung="mitte")
        self._autos_klassen(s, IX, IW, y, ly, lh, (lg, self.au_stand, self.au_baum))
        self.au_leer.raise_()

    # --- 1.1.106 (Wunsch 24.12.): dieselben Autos nach Fahrzeugklasse statt nach Garage, mit Werten zum Sortieren
    def _autos_klassen(self, s, IX, IW, y, ly, lh, garagen_teile) -> None:
        kw = je(166, 232)
        tx, tw = IX + kw + GAP, IW - kw - GAP
        l1 = s.label(IX, y, kw, ue("KLASSEN"))
        self.au_titel = s.label(tx, y, tw - je(150, 430), "")
        quelle = s.text(tx + tw - je(148, 428), y, je(148, 428), None, je(ue("voll getunt · ≈ geschätzt"),
                        ue("Voll getunt gemessen von Broughy1322 und metoxys · ≈ geschätzt")), groesse=8, fg=F.LEISE, ausrichtung="rechts")
        self.au_klassen = Liste(s, IX - s.OX, ly, kw, lh, ["", ""], [kw - je(44, 56), je(32, 40)])
        self.au_klassen.setHeaderHidden(True)
        self.au_spalten = je(["n", "v", "p", "z"], ["n", "v", "r", "b", "w", "g", "o", "s", "p", "z", "ort"])
        rest = tw - 16
        breiten = dict(v=je(100, 122), r=je(62, 78), b=je(74, 84), w=je(80, 72, 80), g=je(88, 78, 88), o=je(90, 82, 90), s=je(54, 46, 54), p=je(94, 100, 104),
                       z=je(92, 98, 112))
        frei = rest - sum(breiten.get(k, 0) for k in self.au_spalten)
        breiten["n"] = frei if GROESSE == "klein" else int(frei * je(0.5, 0.64, 0.5))
        breiten["ort"] = frei - breiten["n"]
        self.au_tabelle = Liste(s, tx - s.OX, ly, tw, lh, [""] * len(self.au_spalten), [breiten[k] for k in self.au_spalten])
        self.au_tabelle.setItemDelegate(WertBalken(self.au_tabelle))
        for b in (self.au_klassen, self.au_tabelle):
            b.setFont(schrift(je(9, 10)))
            b.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        kopf = self.au_tabelle.header()
        kopf.setSectionsClickable(True)
        kopf.setCursor(Qt.CursorShape.PointingHandCursor)
        kopf.sectionClicked.connect(self.au_sortieren)
        self.au_klassen.itemSelectionChanged.connect(self._au_klasse_gewaehlt)
        self.au_tabelle.itemSelectionChanged.connect(self.aktualisieren)
        self.au_tabelle.itemDoubleClicked.connect(lambda *_: self.autos_anfordern_klick())
        self.au_teile = {"garagen": garagen_teile,
                         "klassen": (l1, self.au_titel, quelle, self.au_klassen, self.au_tabelle)}
        self.au_sort, self.au_sort_um, self.au_klasse = "v", False, None
        self.au_nur_meine = True
        self.au_klassen_stand = None
        self.au_sicht = ""
        k = ini.lesen(sprache.INI, "Autos", "Ansicht", "")
        if k == "klassen":                               # bis 1.2.5 waren es zwei Umschalter
            k = "alle" if ini.lesen(sprache.INI, "Autos", "KlassenAlle", "0") == "1" else "meine"
        self.au_ansicht_setzen(k if k in self.au_reiter.felder else "garagen", merken=False)

    def au_ansicht_setzen(self, k: str, merken: bool = True) -> None:
        """k = Reiter: garagen · meine · alle (die letzten beiden zeigen dieselbe Tabelle nach Klassen)."""
        self.au_reiter.setzen(k)
        self.au_nur_meine = k != "alle"
        sicht = "garagen" if k == "garagen" else "klassen"
        if sicht != self.au_sicht:
            self.au_sicht = sicht
            for name, teile in self.au_teile.items():
                for w in teile:
                    w.setVisible(name == sicht)
        if merken:
            ini.schreiben(sprache.INI, "Autos", "Ansicht", k)
            self.aktualisieren()

    # --- 1.2.9 (Wunsch 24.12.): Suche nach Auto, Marke oder Garage
    def _au_suche_neu(self, text: str) -> None:
        text = text.strip() if fahrzeuge.sucht(text) else ""
        if text == self.au_gesucht:
            return
        if text and not self.au_gesucht:
            self.au_klasse = None                        # neue Suche: erst in allen Klassen
        self.au_gesucht = text
        self.aktualisieren()

    def au_ersten_waehlen(self) -> None:
        """Enter im Suchfeld: ersten Treffer auswählen – angefordert wird erst mit dem Knopf oder Doppelklick."""
        if not self.au_gesucht:
            return
        from PySide6.QtWidgets import QTreeWidgetItemIterator
        baum = self.au_tabelle if self.au_sicht == "klassen" else self.au_baum
        lauf = QTreeWidgetItemIterator(baum, QTreeWidgetItemIterator.IteratorFlag.NotHidden)
        while it := lauf.value():
            d = it.data(0, Qt.ItemDataRole.UserRole)
            if baum is self.au_tabelle or d and d[2]:
                baum.setCurrentItem(it)
                baum.scrollToItem(it)
                return
            lauf += 1

    def _au_baum_filtern(self, ab: dict) -> None:
        """Garagen-Ansicht: nur passende Garagen und Plätze zeigen, Treffer aufklappen. Leeres Feld: alles wie vorher."""
        suche = self.au_gesucht
        koepfe = [k for kopf, _, etagen in self.au_felder.values() for k in (kopf, *(et for et, _ in etagen))]
        if suche and self.au_offen is None:              # merken, was vor der Suche offen war
            self.au_offen = {k.data(1, Qt.ItemDataRole.UserRole) for k in koepfe if k.isExpanded()}
        treffer = 0
        baum = self.au_baum
        baum.setUpdatesEnabled(False)
        for g in ab.get("garagen", []):
            if g["nr"] not in self.au_felder:
                continue
            kopf, plaetze, etagen = self.au_felder[g["nr"]]
            ganz = not suche or fahrzeuge.passt(suche, kopf.text(0).strip().split(" ", 1)[-1])
            offen = 0
            for et, items, namen in [(None, plaetze, g.get("plaetze") or g.get("autos", []))] + [
                    (et, items, (e.get("plaetze") or e["autos"])) for (et, items), e in zip(etagen, g.get("etagen", []))]:
                hier = 0
                for i, it in enumerate(items):
                    a = namen[i] if i < len(namen) else ""
                    ja = bool(suche and a) and fahrzeuge.passt(suche, *fahrzeuge.auto_texte(a, fahrzeuge.finde(a)))
                    hier += ja
                    it.setHidden(not (ganz or ja))
                if et is not None:
                    et.setHidden(not (ganz or hier))
                    if suche:
                        et.setExpanded(hier > 0)
                offen += hier
            kopf.setHidden(not (ganz or offen))
            if suche:
                kopf.setExpanded(offen > 0)
            treffer += bool(ganz or offen)
        if not suche and self.au_offen is not None:
            for k in koepfe:
                k.setExpanded(k.data(1, Qt.ItemDataRole.UserRole) in self.au_offen)
            self.au_offen = None
        it = baum.currentItem()
        if suche and it and (it.isHidden() or it.parent() and it.parent().isHidden()):
            baum.blockSignals(True)
            baum.clearSelection()                        # nichts Unsichtbares anfordern
            baum.setCurrentItem(None)
            baum.blockSignals(False)
        baum.setUpdatesEnabled(True)
        self.au_garagen_treffer = treffer

    def au_sortieren(self, spalte: int) -> None:
        """Klick auf den Spaltenkopf: Bestes zuerst, nochmal = umgekehrt."""
        k = self.au_spalten[spalte]
        if k == "ort":
            return
        self.au_sort, self.au_sort_um = k, k == self.au_sort and not self.au_sort_um
        self.aktualisieren()

    def _au_klasse_gewaehlt(self) -> None:
        it = self.au_klassen.currentItem()
        if it and it.isSelected():
            self.au_klasse = it.data(0, Qt.ItemDataRole.UserRole)
            self.aktualisieren()

    def au_klassen_fuellen(self) -> None:
        """Klassen links, Autos rechts – neu nur, wenn sich Autos, Klasse oder Sortierung geändert haben."""
        ab = autos.laden()
        stand = (autos.konto(), ab.get("zeit"), tuple(g.get("gescannt") for g in ab.get("garagen", [])),
                 self.au_nur_meine, self.au_gesucht, self.au_klasse, self.au_sort, self.au_sort_um)
        if stand == self.au_klassen_stand:
            return
        from PySide6.QtWidgets import QTreeWidgetItem
        neu = self.au_klassen_stand is None or stand[:5] != self.au_klassen_stand[:5]
        rolle, wert = Qt.ItemDataRole.UserRole, WertBalken.ROLLE
        rechts = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grau, gruen, hell = (QBrush(QColor("#" + c)) for c in (F.GEDIMMT, F.GRUEN, F.TEXT))
        status = {"k": gruen, "e": QBrush(QColor("#" + F.GELB)), "x": QBrush(QColor("#" + F.LEISE))}
        if neu:
            zahl = fahrzeuge.zaehlen(ab, self.au_nur_meine, self.au_gesucht)
            if self.au_klasse not in [k for k, _ in zahl]:
                self.au_klasse = None
            self.au_klassen.blockSignals(True)
            self.au_klassen.clear()
            for k, n in [(None, sum(n for _, n in zahl))] + zahl:
                it = QTreeWidgetItem([ue("Alle Klassen") if k is None else fahrzeuge.klasse(k), str(n)])
                it.setData(0, rolle, k)
                it.setTextAlignment(1, rechts)
                it.setForeground(1, grau)
                self.au_klassen.addTopLevelItem(it)
                if k == self.au_klasse:
                    self.au_klassen.setCurrentItem(it)
            self.au_klassen.blockSignals(False)
        self.au_klassen_stand = stand[:5] + (self.au_klasse,) + stand[6:]
        gewaehlt = self.au_tabelle.currentItem()
        gewaehlt = gewaehlt.text(0) if gewaehlt and gewaehlt.isSelected() else None
        koepfe = {"n": ue("Auto"), "ort": ue("Steht in"), "z": ue("Zu haben"), **{k: ue(v[0]) for k, v in fahrzeuge.WERTE.items()}}
        self.au_tabelle.setHeaderLabels([koepfe[k] + ("" if k != self.au_sort else "  ▲" if self.au_sort_um else "  ▼")
                                         for k in self.au_spalten])
        zeilen = fahrzeuge.sortiert(fahrzeuge.zeilen(ab, self.au_nur_meine, self.au_klasse, self.au_gesucht), self.au_sort, self.au_sort_um)
        werte = [z["e"][self.au_sort] for z in zeilen if z["e"] and self.au_sort in fahrzeuge.WERTE and self.au_sort in z["e"]]
        lo, hi = (min(werte), max(werte)) if werte else (0, 0)
        self.au_tabelle.blockSignals(True)
        self.au_tabelle.setUpdatesEnabled(False)
        self.au_tabelle.clear()
        items, wahl = [], None
        for z in zeilen:
            e, orte = z["e"], z["orte"]
            it = QTreeWidgetItem([{"n": z["name"] + (f"  ×{len(orte)}" if len(orte) > 1 else ""),
                                   "ort": orte[0][1] if orte else "", "z": fahrzeuge.zu_haben(e)}.get(
                                       k) if k in ("n", "ort", "z") else fahrzeuge.text(e, k) for k in self.au_spalten])
            it.setData(0, rolle, orte[0][0] if orte else None)
            tipp = "\n".join([" · ".join(x for x in ((e or {}).get("h"), fahrzeuge.klasse(e["k"] if e else "")) if x)]
                             + ([" · ".join(f"{ue(fahrzeuge.WERTE[k][0])} {fahrzeuge.text(e, k)}" for k in "rb")]
                                if e and "r" not in self.au_spalten else [])       # kleines Fenster: ohne eigene Spalte
                             + [x for x in (fahrzeuge.zu_haben_text(e),) if x]
                             + ([ue("{1} mit HSW-Umbau, {2} ohne", fahrzeuge.text(e, "v").replace(" HSW", ""), fahrzeuge.text(e, "o"))]
                                if fahrzeuge.hsw(e) else [])
                             + ([ue("≈ hat noch niemand gemessen: geschätzt aus den Fahrwerten im Spiel")] if e and e.get("~") else [])
                             + [o[1] for o in orte])
            for i, k in enumerate(self.au_spalten):
                it.setToolTip(i, tipp)
                if k == "z":
                    it.setForeground(i, status.get((e or {}).get("z"), grau))
                    continue
                it.setForeground(i, (hell if self.au_nur_meine else gruen if orte else hell) if k == "n" else
                                 hell if k == self.au_sort and it.text(i) != "–" else grau)
                if k == self.au_sort and e and k in e and k in fahrzeuge.WERTE and k not in WertBalken.OHNE:
                    a = (e[k] - lo) / (hi - lo) if hi > lo else 1.0
                    it.setData(i, wert, 0.12 + 0.88 * (a if fahrzeuge.WERTE[k][1] else 1 - a))
            if gewaehlt is not None and it.text(0) == gewaehlt:
                wahl = it
            items.append(it)
        self.au_tabelle.addTopLevelItems(items)
        if wahl:
            self.au_tabelle.setCurrentItem(wahl)
        else:
            self.au_tabelle.scrollToTop()
        self.au_tabelle.setUpdatesEnabled(True)
        self.au_tabelle.blockSignals(False)
        name = ue("Alle Klassen") if self.au_klasse is None else fahrzeuge.klasse(self.au_klasse)
        self.au_titel.setzen(name.upper() if zeilen or self.au_gesucht else ue("Noch keine Autos – erst „Garagen scannen“"))

    def au_baum_fuellen(self) -> None:
        """Feste Garagen-Liste: wird nur aufgebaut, wenn sich der Plan ändert (Anzahl Garagen, Spezialgaragen,
        Plätze) – sonst werden nur die Felder neu beschriftet."""
        ab = autos.laden()
        gar = ab.get("garagen", [])
        spez = ab.get("spezial", {})
        bau = (autos.konto(), ab.get("anzahl", 0), ab.get("plaetze"),
               tuple(sorted((k, tuple(v.get("etagen", []))) for k, v in spez.items())),
               tuple(autos.plaetze(ab, g["nr"]) for g in gar),
               tuple(tuple(autos.plaetze(ab, g["nr"], i + 1) for i in range(len(g.get("etagen", [])))) for g in gar))
        if bau != self.au_bau:
            self._au_aufbauen(ab)
            self.au_bau, self.au_baum_stand = bau, None
        stand = (ab.get("zeit"), tuple((g.get("gescannt"), g.get("name"), g.get("leer"), tuple(g.get("plaetze") or g.get("autos", [])),
                                        tuple((e.get("name"), e.get("leer"), tuple(e.get("plaetze") or e["autos"])) for e in g.get("etagen", [])))
                                       for g in gar))
        stand += (self.au_gesucht,)
        if stand != self.au_baum_stand:
            if self.au_baum_stand is None or stand[:-1] != self.au_baum_stand[:-1]:
                self._au_eintragen(ab)
            self.au_baum_stand = stand
            self._au_baum_filtern(ab)

    def _au_aufbauen(self, ab: dict) -> None:
        from PySide6.QtWidgets import QTreeWidgetItem
        offen = set()
        for i in range(self.au_baum.topLevelItemCount()):
            t = self.au_baum.topLevelItem(i)
            if t.isExpanded():
                offen.add(t.data(1, Qt.ItemDataRole.UserRole))
            for j in range(t.childCount()):
                if t.child(j).isExpanded():
                    offen.add(t.child(j).data(1, Qt.ItemDataRole.UserRole))
        self.au_baum.clear()
        self.au_felder = {}

        def feld(eltern, schluessel):
            it = QTreeWidgetItem([""] * 3)
            it.setData(1, Qt.ItemDataRole.UserRole, schluessel)
            eltern.addChild(it) if eltern else self.au_baum.addTopLevelItem(it)
            return it

        for g in ab.get("garagen", []):
            nr = g["nr"]
            if str(nr) in ab.get("spezial", {}) or g.get("etagen"):
                kopf = feld(None, f"g{nr}")
                etagen = []
                for i, e in enumerate(g.get("etagen", []), start=1):
                    et = feld(kopf, f"g{nr}e{i}")
                    n = max(autos.plaetze(ab, nr, i), len(e.get("plaetze") or e["autos"]))
                    etagen.append((et, [feld(et, None) for _ in range(n)]))
                    et.setExpanded(f"g{nr}e{i}" in offen)
                self.au_felder[nr] = (kopf, [], etagen)
            else:
                kopf = feld(None, f"g{nr}")
                n = max(autos.plaetze(ab, nr), len(g.get("plaetze") or g.get("autos", [])))
                self.au_felder[nr] = (kopf, [feld(kopf, None) for _ in range(n)], [])
            kopf.setExpanded(f"g{nr}" in offen)

    def _au_eintragen(self, ab: dict) -> None:
        from PySide6.QtGui import QBrush, QColor
        grau, gruen, text = (QBrush(QColor("#" + c)) for c in (F.AUS, F.GRUEN, F.TEXT))
        heute = autos.zeit_text()[:10]

        def gescannt(t):
            if not t:
                return ue("nicht gescannt")
            return "✓ " + (t[-5:] if t[:10] == heute else t[:6] + " " + t[-5:])

        def plaetze_fuellen(liste, items, gnr, enr):
            for i, it in enumerate(items, start=1):
                a = liste[i - 1] if i <= len(liste) else ""
                it.setText(0, f"{i:>2}   {a}" if a else f"{i:>2}   –")
                it.setData(0, Qt.ItemDataRole.UserRole, (gnr, enr, i) if a else (gnr, enr, 0))
                it.setForeground(0, grau if not a else text)

        for g in ab.get("garagen", []):
            nr = g["nr"]
            if nr not in self.au_felder:
                continue
            kopf, plaetze, etagen = self.au_felder[nr]
            name = g.get("name") or ue("Garage {1}", nr)
            spez = ab.get("spezial", {}).get(str(nr)) or ({"typ": "", "etagen": []} if g.get("etagen") else None)
            if spez:
                typ = spez.get("typ", "")
                if not g.get("name"):
                    name = typ or name
                elif typ and typ.lower()[:6] not in name.lower():
                    name = f"{name}  ·  {typ}"
            kopf.setText(0, f"{nr:>2}   {name}")
            kopf.setData(0, Qt.ItemDataRole.UserRole, (nr, 0, 0))
            gesamt = sum(autos.plaetze(ab, nr, i + 1) for i in range(len(etagen))) if spez else autos.plaetze(ab, nr)
            belegt = autos.anzahl_autos(g)
            if not g.get("gescannt"):
                beleg = "–"
            elif g.get("leer"):
                beleg = ue("leer")
            else:
                beleg = f"{belegt} / {gesamt}" if gesamt else str(belegt)
            kopf.setText(1, beleg)
            kopf.setText(2, gescannt(g.get("gescannt")))
            kopf.setForeground(2, gruen if g.get("gescannt") else grau)
            farbe = text if g.get("gescannt") and not g.get("leer") else grau
            kopf.setForeground(0, farbe)
            kopf.setForeground(1, gruen if g.get("gescannt") and not g.get("leer") else grau)
            plaetze_fuellen(g.get("plaetze") or g.get("autos", []), plaetze, nr, 0)
            for i, (et, items) in enumerate(etagen, start=1):
                e = g["etagen"][i - 1] if i <= len(g.get("etagen", [])) else {"name": "", "leer": None, "autos": []}
                et.setText(0, e.get("name") or ue("Etage {1}", i))
                et.setData(0, Qt.ItemDataRole.UserRole, (nr, i, 0))
                n = autos.plaetze(ab, nr, i)
                et.setText(1, "–" if not g.get("gescannt") else ue("leer") if e.get("leer") else f"{len(e['autos'])} / {n}")
                et.setForeground(0, text if e["autos"] else grau)
                plaetze_fuellen(e.get("plaetze") or e["autos"], items, nr, i)
        n = ab.get("anzahl", 0)
        fertig = sum(1 for g in ab.get("garagen", []) if g.get("gescannt"))
        self.au_stand.setzen(ue("{1} Garagen · {2} gescannt", n, fertig) if n else ue("noch nicht gescannt"))

    def au_gewaehlt(self):
        if self.au_sicht == "klassen":
            it = self.au_tabelle.currentItem()
            d = it.data(0, Qt.ItemDataRole.UserRole) if it and it.isSelected() else None
            return tuple(d) if d else None
        it = self.au_baum.currentItem()
        d = it.data(0, Qt.ItemDataRole.UserRole) if it and it.isSelected() else None
        return tuple(d) if d and d[2] else None

    def _akt_autos(self) -> None:
        if self.au_sicht == "klassen":
            self.au_klassen_fuellen()
        else:
            self.au_baum_fuellen()
        nichts = self.au_gesucht and not (self.au_tabelle.topLevelItemCount() if self.au_sicht == "klassen"
                                          else self.au_garagen_treffer)
        self.au_leer.setzen(ue("Nichts gefunden zu „{1}“", self.au_gesucht) if nichts else "")
        self.au_leer.setVisible(bool(nichts))
        self.au_hoch.setzen(str(autos.hoch()))
        frei = not autos.laeuft
        for k in (self.au_minus, self.au_plus):
            k.setEnabled(frei)
        scan = autos.laeuft == "scan"
        self.au_scan.farbe(F.WEISS if frei or scan else F.AUS, F.BTN_STOPP if scan else F.BTN_BLAU if frei else F.BG2)
        self.au_scan.setzen(ue("■  Abbrechen") if scan else ue("🔍  Garagen scannen"))
        hol = autos.laeuft == "anfordern"
        geht = frei and self.au_gewaehlt() is not None
        self.au_hol.farbe(F.WEISS if geht or hol else F.AUS, F.BTN_STOPP if hol else F.BTN_START if geht else F.BG2)
        self.au_hol.setzen(ue("■  Abbrechen") if hol else ue("🚗  Anfordern"))
        if autos.laeuft:
            self.au_status.setzen(("● " + (ue("Scannt") if scan else ue("Fordert an")))
                                  + (f" – {autos.fortschritt}" if autos.fortschritt else " …"))
            self.au_status.farbe(F.ORANGE)
        else:
            self.au_status.setzen(ue("● Bereit"))
            self.au_status.farbe(F.GEDIMMT)
        self.au_meldung.setzen(autos.meldung)
        self.au_meldung.setToolTip(autos.meldung)        # in „klein“ passt neben das Suchfeld nicht alles
        self.au_meldung.farbe({"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}.get(autos.meldung_art, F.GEDIMMT))


    def _autos_skript_laeuft(self) -> bool:
        if cashflow.sequenz_aktiv or arenagrind.laeuft() or gtastart.laeuft or gtafenster.laeuft or crew.laeuft \
                or crew.commend_laeuft:
            self.hub.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return True
        if not winapi.gta_fenster():
            self.hub.info(ue("GTA läuft nicht"), 3000)
            return True
        return False

    def autos_hoch_klick(self, d: int) -> None:
        if not autos.laeuft:
            autos.hoch_setzen(autos.hoch() + d)
        self.aktualisieren()

    def autos_scan_klick(self) -> None:
        if autos.laeuft == "scan":
            autos.abbrechen()
            return
        if autos.laeuft or self._autos_skript_laeuft():
            return
        autos.scannen()
        self.aktualisieren()

    def autos_anfordern_klick(self) -> None:
        if autos.laeuft == "anfordern":
            autos.abbrechen()
            return
        g = self.au_gewaehlt()
        if autos.laeuft or g is None:
            if g is None and not autos.laeuft:
                it = self.au_tabelle.currentItem() if self.au_sicht == "klassen" else None
                self.hub.info(ue("Das Auto steht in keiner deiner Garagen") if it and it.isSelected() else
                              ue("Erst ein Auto in der Liste wählen"), 2500)
            return
        if self._autos_skript_laeuft():
            return
        autos.anfordern(*g)
        self.aktualisieren()

    # --------------------------------------------------------------------------
    # SEITE: Cashflow
    # --------------------------------------------------------------------------
    # --------------------------------------------------------------------------
    # SEITE: Skripte (1.1.0) – Cashflow und die pausierten Skripte als Kacheln, Klick öffnet sie
    # --------------------------------------------------------------------------
    # 1.4.0 (Wunsch 26.12.: „ein AFK-Tab, mit mehreren Reitern“): alles, was allein weiterläuft, in einem Feld.
    # „Braucht GTA+“ = das Abo; ohne App von GTA+ kann Cashflow nichts aus der Ferne einsammeln.
    SK_REITER = ("afk", "arena", "bot", "antisave")

    def _seite_skripte(self) -> None:
        """1.4.9 (Wunsch 27.12.: „eine große Einheit, Übersicht, den Nutzer heranführen“): ein Feld mit vier Reitern, jeder von
        oben nach unten zu lesen: aussuchen – so läuft es ab – einstellen – der eine helle Startknopf."""
        s = self.seiten["skripte"] = Seite(self)
        s.titel(ue("Skripte"), ue("Einmal klicken, den Rest macht der Hub"), AKZENT["cashflow"])
        y, th, P = je(74, 122, 132), je(32, 38), je(16, 24)
        ah, kh, zh, sh = je(72, 78, 82), je(80, 100, 112), je(38, 48, 54), je(46, 52, 56)   # Ablauf, Karten, Zeile, Start
        ix, iw, g = CX + P, GW - 2 * P, je(12, 24, 28)
        oben = y + th + je(12, 22)
        f1, f2 = je(13, 16), 9
        k1 = zeilenhoehe(schrift(f1, 800))
        karten_y = oben + k1 + je(6, 12)                     # AFK: zwei Karten statt der Erklärung
        ablauf_y = karten_y + kh + g
        lh = je(18, 24)
        zeilen_y = ablauf_y + lh + ah + je(8, 18)
        start_y = zeilen_y + 3 * zh + je(8, 18)
        fh = start_y + sh + je(14, 22) - y
        self.sk_reiter = ReiterFeld(s, CX - s.OX, y, GW, fh, [("afk", "AFK"), ("arena", ue("Arena-Grind")), ("bot", "Bot"),
                                                              ("antisave", "Anti-Save")], th, je(9.5, 10.5))
        self.sk_reiter.gewaehlt.connect(self.sk_reiter_setzen)
        self.sk_teile, self.bot_module = [], {}               # sk_teile: (Reiter, {Bedingungen}, Teil)
        self.sk_start, self.sk_text, self.sk_ablauf, self.sk_mehr = {}, {}, {}, {}
        lw = je(96, 150)                                     # Spalte mit den Fragen links

        def dazu(k, w, *wenn):
            self.sk_teile.append((k, set(wenn), w))
            return w

        def kopf(k, titel, unter=""):
            dazu(k, s.text(ix, oben, iw, None, titel, groesse=f1, gewicht=800, fg=F.WEISS, kuerzen=True))
            if unter:
                dazu(k, s.text(ix, oben + k1 + 2, iw, je(34, 40), unter, groesse=je(9, 10), fg=F.TEXT, umbruch=True))

        def ablauf(k, ay):
            dazu(k, s.label(ix, ay, iw, ue("SO LÄUFT ES AB")))
            self.sk_ablauf[k] = dazu(k, Ablauf(s, ix - s.OX, ay + lh, iw, ah, je(9, 10)))

        def frage_(k, zy, text, *wenn):
            dazu(k, s.text(ix, zy, lw - 8, zh, text, groesse=je(9, 10), gewicht=700, fg=F.TEXT, mitte=True, kuerzen=True), *wenn)
            return ix + lw

        def start(k, sy, klick):
            b = self.sk_start[k] = dazu(k, StartKnopf(s, ix - s.OX, sy, sh, je(11, 12)))
            b.geklickt.connect(klick)
            self.sk_text[k] = dazu(k, s.text(ix + 200, sy, iw - 200, sh, "", groesse=je(8.5, 9.5), fg=F.GEDIMMT, umbruch=True, mitte=True))

        def mehr(k, sy, text, seite, *wenn):
            b = Klein(s, 0, sy + (sh - 30) // 2, 30, text)
            b.move(ix + iw - b.width() - s.OX, b.y())
            b.geklickt.connect(lambda: self.seite_zeigen(seite))
            self.sk_mehr[seite] = dazu(k, b, *wenn)

        def reihe(x, zy, h, k, teile, wenn=()):
            """Teile nebeneinander, jedes so breit wie sein Text"""
            for w in teile:
                w.move(int(x - s.OX), int(zy + (zh - h) // 2))
                dazu(k, w, *wenn)
                x += w.width() + 8
            return x
        ch, gr = je(28, 32), je(8.5, 9.5)

        def nachts(wer):
            aus = []
            for was, symbol, titel in (("luefter", "❄", ue("Lüfter leise")), ("licht", "💡", ue("RGB-Licht aus"))):
                c = NachtChip(s, 0, 0, ch, titel, symbol=symbol, gr=gr)
                c.geklickt.connect(lambda was=was: self.hub.nacht_klick(wer, was))
                self.nacht_felder.append((wer, was, c))
                aus.append(c)
            return aus

        # --- AFK ---------------------------------------------------------------------------------------------------------
        kopf("afk", ue("Was soll GTA machen, während du weg bist?"))
        kb = (iw - 12) // 2
        self.sk_karten = {}
        for i, (m, titel, schild, gold, unter, symbol) in enumerate((
                ("online", ue("Online bleiben"), ue("Ohne GTA+"), False,
                 ue(je("Kein Rauswurf, sammelt nichts ein", "Bewegt dich regelmäßig, damit GTA dich nicht rauswirft. Sammelt nichts ein.")), "🌙"),
                ("cashflow", ue("Geld einsammeln"), ue("Braucht GTA+"), True,
                 ue(je("Crew losschicken, Safes leeren", "Cashflow: Schickt deine Crew los und leert die Safes. Dazwischen bleibst du online.")), "💸"))):
            k = self.sk_karten[m] = dazu("afk", WahlKarte(s, ix - s.OX + i * (kb + 12), karten_y, kb, kh, titel, schild, gold, unter,
                                                          symbol, je(11, 13)))
            k.geklickt.connect(lambda m=m: self.sk_art_setzen(m))
        ablauf("afk", ablauf_y)
        z = [zeilen_y + i * zh for i in range(3)]
        x = frage_("afk", z[0], ue("Wo ist GTA?"), "ruhe")
        self.sk_wo = Wahl(s, 0, 0, ch, [("unsichtbar", ue("Unsichtbar")), ("fenster", ue("Kleines Fenster")), ("vorne", ue("Kurz vorne"))], gr, je(11, 15))
        self.sk_wo.gewaehlt.connect(self.hub.wo_klick)
        self.sk_wo.setToolTip(ue("Unsichtbar: GTA ist weg vom Bildschirm und läuft trotzdem weiter.\n"
                                 "Kleines Fenster: GTA bleibt sichtbar, klein an deinem Platz.\n"
                                 "Kurz vorne: GTA ist minimiert und kommt für jede Taste kurz nach vorne. Geht ohne Treiber."))
        x = reihe(x, z[0], ch, "afk", [self.sk_wo], ("ruhe",))
        self.sk_platz = Klein(s, 0, 0, ch, ue("Platz ändern"), "🖥️", gr)
        self.sk_platz.geklickt.connect(self.hub.platz_klick)
        reihe(x, z[0], ch, "afk", [self.sk_platz], ("ruhe", "platz"))
        x = frage_("afk", z[1], ue("Wie lange?"), "ruhe", "online")
        self.sk_dauer = Wahl(s, 0, 0, ch, [(st, ue("{1} h", st) if st else ue("Bis ich stoppe")) for st in cashflow.AFK_DAUER], gr, je(11, 15))
        self.sk_dauer.gewaehlt.connect(self.hub.afk_dauer_klick)
        x = reihe(x, z[1], ch, "afk", [self.sk_dauer], ("ruhe", "online"))
        self.sk_gta_zu = Chip(s, 0, 0, ch, ue("Danach GTA schließen"), gr=gr)
        self.sk_gta_zu.umgeschaltet.connect(self.hub.afk_gta_zu_klick)
        reihe(x, z[1], ch, "afk", [self.sk_gta_zu], ("ruhe", "online", "dauer"))
        x = frage_("afk", z[1], ue("Nur kurz da?"), "ruhe", "cashflow")
        self.sk_einmal = Klein(s, 0, 0, ch, ue("Einmal einsammeln"), "💰", gr)
        self.sk_einmal.setToolTip(ue("Ein Durchgang ohne AFK, danach gehört GTA wieder dir"))
        self.sk_einmal.geklickt.connect(lambda: self.hub.start_modus_klick("einmal"))
        reihe(x, z[1], ch, "afk", [self.sk_einmal], ("ruhe", "cashflow"))
        x = frage_("afk", z[2], ue("Extras"), "ruhe")
        self.sk_klein = Chip(s, 0, 0, ch, ue("Strom sparen (60 FPS)"), symbol="⚡", gr=gr)
        self.sk_klein.setToolTip(ue("GTA rechnet beim AFK ein kleines Bild mit 60 FPS statt voller Größe. Danach ist alles wie vorher."))
        self.sk_klein.umgeschaltet.connect(lambda _an: self.hub.fenster_afk_klick())
        x = reihe(x, z[2], ch, "afk", [self.sk_klein], ("ruhe",))
        reihe(x, z[2], ch, "afk", nachts("afk"), ("ruhe", "online"))
        reihe(x, z[2], ch, "afk", nachts("cashflow"), ("ruhe", "cashflow"))
        # läuft: statt der Fragen der Stand und drei Werte
        self.sk_stand = dazu("afk", s.text(ix, z[0], iw, zh, "", groesse=je(11, 13), gewicht=700, fg=F.GRUEN, mitte=True, kuerzen=True), "lauf")
        self.sk_zahlen, zb = [], iw // 3
        for i, farbe in enumerate((F.GRUEN, F.BLAU, F.TEXT)):
            w = dazu("afk", s.text(ix + i * zb, z[1], zb - 10, None, "–", groesse=je(13, 16), gewicht=700, fg=farbe, kuerzen=True), "lauf")
            n = dazu("afk", s.text(ix + i * zb, z[1] + w.height() + 1, zb - 10, None, "", groesse=8, gewicht=600, fg=F.LEISE), "lauf")
            self.sk_zahlen.append((w, n))
        start("afk", start_y, self.sk_start_klick)
        mehr("afk", start_y, ue("Mehr zu Cashflow"), "cashflow", "cashflow")

        # --- Arena-Grind -------------------------------------------------------------------------------------------------
        ay = oben + k1 + je(6, 12) + je(34, 44) + je(8, 14)       # hier steht nur eine Erklärung statt der Karten
        zy = ay + lh + ah + je(14, 24)
        kopf("arena", ue("Arena-Punkte sammeln"),
             ue("Spielt mit 2 oder 3 Accounts immer wieder dieselbe Arena-Runde. GTA bleibt dabei vorne, der PC gehört solange dem Skript."))
        ablauf("arena", ay)
        self.sk_arena = {}
        for i, (gruppe, text, felder) in enumerate((
                ("rolle", ue("Dieser PC ist"), [("helper", "Helper"), ("winner", "Winner"), ("winner2", "Winner 2")]),
                ("spieler", ue("Ihr seid"), [(2, ue("2 Spieler")), (3, ue("3 Spieler"))]),
                ("launcher", "Launcher", [(0, "Steam"), (1, "Epic")]))):
            x = frage_("arena", zy + i * zh, text)
            w = self.sk_arena[gruppe] = Wahl(s, 0, 0, ch, felder, gr, je(11, 15))
            w.gewaehlt.connect(lambda v, gruppe=gruppe: self.hub.arena_segment_klick(gruppe, v))
            reihe(x, zy + i * zh, ch, "arena", [w])
        x = frage_("arena", zy + 3 * zh, ue("Extras"))
        x = reihe(x, zy + 3 * zh, ch, "arena", nachts("arena"))
        platz = Klein(s, 0, 0, ch, ue("Platz ändern"), "🖥️", gr)   # Arena-Grind: GTA steht vorne an deinem Platz
        platz.geklickt.connect(self.hub.platz_klick)
        reihe(x, zy + 3 * zh, ch, "arena", [platz])
        start("arena", start_y, self.sk_arena_klick)
        mehr("arena", start_y, ue("Spieler einrichten"), "arena")

        # --- Bot ---------------------------------------------------------------------------------------------------------
        kopf("bot", ue("Zweit-Account spielt mit"),
             ue("Für einen zweiten Account an einem anderen PC: Er nimmt deine Einladungen an und bleibt online."))
        ablauf("bot", ay)
        x = frage_("bot", zy, ue("Wo ist GTA?"))
        self.sk_bot_wo = Wahl(s, 0, 0, ch, [("unsichtbar", ue("Im Hintergrund")), ("vorne", ue("Kurz vorne"))], gr, je(11, 15))
        self.sk_bot_wo.gewaehlt.connect(lambda w: self.hub.wo_klick("fenster" if w != "vorne" and cashflow.sichtbar else w))
        self.sk_bot_wo.setToolTip(ue("Im Hintergrund: GTA kommt nie nach vorne.\nKurz vorne: GTA kommt für jede Taste kurz nach vorne. Geht ohne Treiber."))
        reihe(x, zy, ch, "bot", [self.sk_bot_wo])
        x0 = x = frage_("bot", zy + zh, ue("Was macht er?"))
        my = zy + zh + (zh - ch) // 2
        for m, (name, was) in bot.MODULE.items():
            c = Chip(s, 0, 0, ch, ue(name), bot.module[m], gr=gr)
            if x > x0 and x + c.width() > ix + iw:
                x, my = x0, my + ch + 7
            c.move(int(x - s.OX), int(my))
            c.setToolTip(ue(was))
            x += c.width() + 8
            self._bot_modul(m, dazu("bot", c))
        start("bot", start_y, lambda: self.hub.bot_klick(not bot.an))
        mehr("bot", start_y, ue("Mehr zum Bot"), "bot")

        # --- Anti-Save (eigener Reiter, kein AFK) ------------------------------------------------------------------------
        kopf("antisave", ue("Heist-Finale nochmal spielen"),
             ue("Kein AFK, du spielst selbst: Solange Anti-Save an ist, kann GTA nicht speichern. So bleibt das Finale nach der Auszahlung offen."))
        ablauf("antisave", ay)
        self.sk_anti_stand = dazu("antisave", s.text(ix, zy, iw, zh, "", groesse=je(11, 13), gewicht=700, fg=F.GEDIMMT, mitte=True, kuerzen=True))
        self.sk_anti_text = dazu("antisave", s.text(ix, zy + zh, iw, je(56, 66), "", groesse=je(9, 9.5), fg=F.GEDIMMT, umbruch=True))
        start("antisave", start_y, lambda: self.hub.antisave_klick(not antisave.aktiv()))
        mehr("antisave", start_y, ue("Ganze Anleitung"), "antisave")

        self._sk_uhr = QTimer(self)                          # Zeiten laufend, solange die Seite offen ist
        self._sk_uhr.setInterval(1000)
        self._sk_uhr.timeout.connect(lambda: self.seite == "skripte" and self.isVisible() and self._akt_skripte())
        self._sk_uhr.start()
        self.sk_art = "cashflow" if ini.lesen(sprache.INI, "Skripte", "Art", "online") == "cashflow" else "online"
        r = ini.lesen(sprache.INI, "Skripte", "Reiter", "afk")
        if r == "cashflow":                                  # bis 1.4.8 ein eigener Reiter
            r, self.sk_art = "afk", "cashflow"
        self.sk_reiter_setzen(r, merken=False)

    def sk_reiter_setzen(self, k: str, merken: bool = True) -> None:
        k = k if k in self.SK_REITER else "afk"
        self.sk_reiter.setzen(k)
        self._akt_skripte()
        if merken:
            ini.schreiben(sprache.INI, "Skripte", "Reiter", k)
            self.aktualisieren()

    def sk_art_setzen(self, m: str) -> None:
        """AFK: „online“ oder „cashflow“ – nicht, solange eins davon läuft."""
        if cashflow.aktiv():
            return
        self.sk_art = m
        ini.schreiben(sprache.INI, "Skripte", "Art", m)
        self.aktualisieren()

    def sk_start_klick(self) -> None:
        """Der eine Knopf: starten, fortsetzen oder stoppen."""
        if self.sk_start["afk"].art == "aus":
            return
        if not cashflow.aktiv():
            self.hub.afk_klick() if self.sk_art == "online" else self.hub.start_modus_klick("afk")
        elif cashflow.pausiert:
            self.hub.cashflow_abbr_klick()
        else:
            cashflow.stopp()
            self.aktualisieren()

    def sk_arena_klick(self) -> None:
        if arenagrind.laeuft():
            arenagrind.beenden()
            self.aktualisieren()
        elif self.sk_start["arena"].art != "aus":
            self.hub.arena_start_klick()

    def _sk_zeigen(self, *wahr) -> None:
        """Nur die Teile des Reiters, deren Bedingungen gerade gelten."""
        k, da = self.sk_reiter.wahl, set(wahr)
        for reiter, wenn, w in self.sk_teile:
            an = reiter == k and wenn <= da
            if w.isHidden() == an:
                w.setVisible(an)

    def _sk_starter(self, k: str, text: str, art: str, unter: str) -> None:
        b, t = self.sk_start[k], self.sk_text[k]
        b.setzen(text, art)
        x = b.x() + b.width() + 16
        ende = min([w.x() - 14 for r, _wenn, w in self.sk_teile if r == k and w in self.sk_mehr.values() and not w.isHidden()]
                   or [b.x() + GW - 2 * je(16, 24)])
        t.setGeometry(x, t.y(), max(60, ende - x), t.height())
        t.setzen(unter)

    def _sk_ablauf_afk(self, wo: str, cash: bool, da: bool) -> tuple:
        klein = cashflow.klein()
        eins = ((ue("GTA startet"), ue("Unsichtbar bis in eine Lobby, etwa 2–3 min") if wo == "unsichtbar" else
                 ue("Im Hintergrund bis in eine Lobby, etwa 2–3 min")) if not da else
                {"unsichtbar": (ue("GTA verschwindet"), ue("Sofort weg vom Bildschirm, du machst normal weiter")),
                 "fenster": (ue("GTA macht Platz"), ue("Geht im Hintergrund an seinen Platz")),
                 "vorne": (ue("GTA kommt kurz"), ue("Für die Tasten nach vorne, danach ist es minimiert"))}[wo])
        zwei = (ue("Hub richtet ein"), ue("Kleines Bild mit 60 FPS, das spart Strom") if klein else ue("Verbindet sich mit GTA, das Bild bleibt groß"))
        drei = ((ue("Geld kommt rein"), ue("Alle {1} min ein Run, jeder {2}. mit Safes", cashflow.INTERVALL // 60000, cashflow.SAFE_ALLE)) if cash
                else (ue("Du bleibst online"), ue("Bewegt dich alle {1}", cashflow.afk_text(0 if cashflow.modus == "controller" else -1))))
        return eins, zwei, drei, (ue("Du stoppst"), ue("GTA steht wieder da wie vorher") if wo == "unsichtbar" else ue("GTA ist wieder wie vorher"))

    def _akt_skripte(self) -> None:
        text, farbe, _pct, _k = cashflow.status_info()
        lauf, fenster, gta_da, wo = cashflow.aktiv(), winapi.gta_fenster(), gta.gta_da(), cashflow.wo()
        al, an = arenagrind.laeuft(), antisave.aktiv()
        art = ("online" if cashflow.nur_afk else "cashflow") if lauf else self.sk_art
        cash = art == "cashflow"
        platz = wo == "fenster" or wo == "vorne" and cashflow.klein()
        self._sk_zeigen("lauf" if lauf else "ruhe", art, *(("platz",) if platz else ()), *(("dauer",) if cashflow.afk_stunden else ()))

        # AFK
        rest = cashflow.bis_cooldown_um()
        faellig = "" if rest is None else ue("Jetzt fällig") if rest < 1000 else ue("Wieder fällig in {1}", zeit.dauer(rest))
        self.sk_karten["online"].setzen(not cash, "", lauf)
        self.sk_karten["cashflow"].setzen(cash, faellig, lauf)
        schritt = 0 if not lauf else 1 if cashflow.hochfahren else 2 if cashflow.fenster_aktiv else 3
        self.sk_ablauf["afk"].setzen(self._sk_ablauf_afk(wo, cash, gta_da and not cashflow.hochfahren), schritt)
        self.sk_wo.setzen(wo)
        self.sk_dauer.setzen(cashflow.afk_stunden)
        self.sk_gta_zu.setzen(cashflow.afk_gta_zu)
        self.sk_klein.setzen(cashflow.klein(), fest=wo == "fenster")
        if lauf:
            self.sk_stand.farbe(farbe)
            self.sk_stand.setzen(text)
            w = cashflow.werte()
            if cash:
                felder = ((w["letzter"].replace(" + Safes", ""), "LETZTER RUN"), (w["naechster"], "NÄCHSTER RUN"), (w["anzahl"], "RUNS"))
            else:
                felder = ((zeit.dauer((time.time() - cashflow.afk_seit) * 1000), "LÄUFT SEIT"),
                          (zeit.dauer(max(0.0, cashflow.afk_ende - time.time()) * 1000) if cashflow.afk_ende else ue("bis du stoppst"), "NOCH"),
                          (cashflow.afk_bewegungen, "BEWEGUNGEN"))
            for (wert, name), (v, n) in zip(self.sk_zahlen, felder):
                wert.setzen(str(v))
                name.setzen(ue(n))
        laedt = gta_da and not fenster
        if lauf and cashflow.pausiert:
            self._sk_starter("afk", ue("Fortsetzen"), "start", ue("Pausiert. Maus und Tastatur gehören dir."))
        elif lauf:
            self._sk_starter("afk", ue("Stoppen"), "stopp", ue("Läuft. Du kannst den Hub zuklappen und normal weitermachen.") if wo != "vorne" else
                             ue("Läuft. Esc 1 s halten stoppt es auch."))
        else:
            grund = ue("Arena-Grind läuft gerade – erst beenden") if al else ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist") if laedt else ""
            unter = grund or (ue("GTA ist zu. Der Hub startet es selbst und legt dann los.") if not gta_da else
                              {"unsichtbar": ue("Ein Klick, und GTA ist weg vom Bildschirm. Maus und Tastatur bleiben frei."),
                               "fenster": ue("GTA läuft klein an deinem Platz weiter. Maus und Tastatur bleiben frei."),
                               "vorne": ue("GTA kommt für jede Taste kurz nach vorne, Maus und Tastatur sind dann gesperrt.")}[wo])
            self._sk_starter("afk", ue("Cashflow starten") if cash else ue("AFK starten"), "aus" if grund else "start", unter)
        geht = not lauf and not al and bool(fenster)
        self.sk_einmal.setzen(geht)

        # Arena-Grind
        f = arenagrind.form
        for gruppe, w in self.sk_arena.items():
            w.setzen(f[gruppe], fest=al)
        self.sk_ablauf["arena"].setzen((
            (ue("Einmal einrichten"), ue("Rolle wählen und die Spieler eintragen")),
            (ue("GTA startet"), ue("Der Hub öffnet es und geht in die Arena")),
            (ue("Runde um Runde"), ue("Läuft, bis du es beendest")),
            (ue("F2 beendet alles"), ue("GTA und Skript gehen sofort zu"))), 3 if al else 0)
        self._sk_starter("arena", ue("Stoppen") if al else ue("Arena-Grind starten"), "stopp" if al else "start",
                         ue("Läuft. F2 schließt GTA und das Skript sofort.") if al else ue("Maus und Tastatur solange nicht benutzen."))

        # Bot
        self._module_zeigen()
        self.sk_bot_wo.setzen("vorne" if wo == "vorne" else "unsichtbar")
        self.sk_ablauf["bot"].setzen((
            (ue("Bot starten"), ue("GTA darf schon laufen oder später kommen")),
            (ue("Du lädst ein"), ue("Er nimmt an und macht sich bereit")),
            (ue("Er spielt mit"), ue("Bleibt online und belebt sich schnell wieder")),
            (ue("Du stoppst"), ue("Jederzeit hier im Hub"))), 3 if bot.an else 0)
        self._sk_starter("bot", ue("Stoppen") if bot.an else ue("Bot starten"), "stopp" if bot.an else "start",
                         ue("{1}  ·  {2} Einladungen  ·  {3}x wiederbelebt", bot.zustand or ue("Aktiv"), bot.zaehler["einladungen"],
                            bot.zaehler["respawns"]) if bot.an else ue("Läuft auch nach einem Neustart des Hubs von selbst weiter."))

        # Anti-Save
        self.sk_ablauf["antisave"].setzen((
            (ue("Anti-Save an"), ue("Kurz vor der Auszahlung im Finale")),
            (ue("Auszahlung"), ue("Danach in den Story-Modus wechseln")),
            (ue("Mit F9 aus"), ue("Wenn der Story-Modus geladen ist")),
            (ue("Nochmal spielen"), ue("Zurück online ist das Finale wieder da"))), 1 if an else 0)
        self.sk_anti_stand.farbe(F.ROT if an else F.GEDIMMT)
        self.sk_anti_stand.setzen(ue("⛔ AN  ·  GTA kann nicht speichern  ·  seit {1}", zeit.dauer((time.time() - antisave.seit) * 1000)) if an
                                  else ue("○ Aus  ·  GTA speichert normal"))
        self.sk_anti_text.setzen(ue(antisave.fehler) if antisave.fehler else
                                 ue("Vergiss nicht, es nach dem Story-Modus mit F9 auszuschalten.") if an else
                                 ue("Bei manchen Heists braucht es vorher noch einen Schritt mehr. Lies beim ersten Mal die ganze Anleitung."))
        self._sk_starter("antisave", ue("Ausschalten") if an else ue("Anti-Save einschalten"), "stopp" if an else "start" if fenster else "aus",
                         "" if an or fenster else ue("Geht nur, wenn GTA läuft."))

    def _seite_cashflow(self) -> None:
        s = self.seiten["cashflow"] = Seite(self)
        s.titel("Cashflow", ue("Braucht GTA+  ·  Crew losschicken (Hangar, Lager, Agenten), Safes abräumen, Anti-AFK"), AKZENT["cashflow"],
                (ue("Skripte"), "skripte"))
        y = je(86, 122, 130)
        self.status = s.text(CX, y, CW, None, ue("● Bereit"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        self.prog = Balken(s, CX - s.OX, y + self.status.height() + 10, GW, 6)
        # Was gerade passiert (nur während eines Runs): Phase links, Taste/Warten + Schritt rechts
        iy = y + self.status.height() + 10 + 6 + je(5, 10)
        self.cf_phase = s.text(CX, iy, GW * 3 // 5, None, "", groesse=je(9, 10), gewicht=700, fg=F.TEXT, kuerzen=True)
        self.cf_detail = s.text(CX + GW * 3 // 5, iy, GW - GW * 3 // 5, None, "", groesse=je(9, 10), fg=F.GEDIMMT,
                                ausrichtung="rechts", kuerzen=True)
        self.cf_fluessig = QTimer(self)                  # Balken flüssig nach Zeit, solange die Seite zu sehen ist
        self.cf_fluessig.setInterval(40)
        self.cf_fluessig.timeout.connect(self._cf_fluessig)

        self.kacheln = []

        def kachel(x, y, label, farbe=F.TEXT):          # 1.1.0: jeder Wert auf einer eigenen Karte
            k = s.karte(x, y - 14, SP, je(66, 76))
            lb = s.text(x + 16, y, SP - 32, None, ue(label), groesse=8, gewicht=600, fg=F.LEISE)
            w = s.text(x + 16, y + lb.height() + 2, SP - 32, None, "–", groesse=14, gewicht=700, fg=farbe)
            self.kacheln += [k, lb, w]
            return w
        y1, y2 = je(158, 246, 296), je(228, 368, 474)
        self.k_letzter = kachel(X1, y1, "LETZTER RUN", F.GRUEN)
        self.k_naechster = kachel(X2, y1, "NÄCHSTER RUN", F.BLAU)
        self.k_noch = kachel(X3, y1, "NOCH", F.BLAU)
        self.k_safes = kachel(X1, y2, "SAFES", F.GELB)
        self.k_afk = kachel(X2, y2, "ANTI-AFK", F.VIOLETT)
        self.k_anzahl = kachel(X3, y2, "RUNS")

        # GTA-Start: Stufen-Liste an Stelle der Kacheln
        self.stufen = []
        for i, name in enumerate(gtastart.STUFEN):
            y = je(152 + i * 24, 226 + i * 38, 266 + i * 50)
            ic = s.text(CX, y, 20, None, "○", groesse=10, gewicht=700, fg=F.AUS)
            nm = s.text(CX + 22, y, 196, None, ue(name), groesse=10, gewicht=600, fg=F.AUS)
            dt = s.text(CX + 222, y + 1, GW - 222 - 64, None, "", groesse=9, fg=F.GEDIMMT, kuerzen=True)
            zt = s.text(CX + GW - 60, y, 60, None, "", groesse=10, gewicht=600, fg=F.AUS, ausrichtung="rechts")
            self.stufen.append((ic, nm, dt, zt))

        y, h = je(296, 480, 640), je(44, 48)
        s.label(CX, y, CW, "START")
        # AFK = dauerhaft (startet GTA mit, wenn es zu ist) · Einmal = ein Run, dann frei + Erinnerung ·
        # ✋ = selbst eingesammelt, nur die Zeit merken
        self.btn_afk = s.knopf(X1, y + 18, SP, ue("▶  AFK-Cashflow"), F.BG2, F.AUS, h, 11)
        self.btn_einmal = s.knopf(X2, y + 18, SP, ue("💸  Einmal einsammeln"), F.BG2, F.AUS, h, je(10, 11))
        self.btn_selbst = s.knopf(X3, y + 18, SP, ue("✋  Selbst eingesammelt"), F.BG2, F.TEXT, h, je(9, 10))
        self.btn_selbst.setToolTip(ue("Selbst eingesammelt – nur die Zeit merken und erinnern, wenn wieder fällig"))
        self.btn_afk.geklickt.connect(lambda: self.hub.start_modus_klick("afk"))
        self.btn_einmal.geklickt.connect(lambda: self.hub.start_modus_klick("einmal"))
        self.btn_selbst.geklickt.connect(lambda: self.hub.start_modus_klick("selbst"))
        self.start_hinweis = s.text(CX, y + 18 + h + je(6, 12), GW, je(34, 40), "", groesse=9, gewicht=600, fg=F.GEDIMMT, umbruch=True)
        # Von Hand (12.12.): nur Personal bestellen bzw. nur die Safes leeren – sofort, zusätzlich zu den Routinen
        ym, hm = y + 18 + h + je(42, 54, 62), je(30, 40, 44)
        s.label(CX, ym + (hm - 12) // 2, 90, ue("VON HAND"))
        bm = (SP * 2 + (X2 - X1 - SP) - 90) // 2 - 3
        self.btn_personal = s.knopf(CX + 90, ym, bm, ue("🧑‍💼  Personal bestellen"), F.BG2, F.AUS, hm, je(9, 10))
        self.btn_safes = s.knopf(CX + 90 + bm + 6, ym, bm, ue("💰  Safes leeren"), F.BG2, F.AUS, hm, je(9, 10))
        self.btn_personal.setToolTip(ue("Nur Personal bestellen (Hangar, Lager, Kautionsbüro) – sofort, ohne Safes"))
        self.btn_safes.setToolTip(ue("Nur die 7 Safes leeren – sofort, leere überspringt der Hub"))
        self.btn_personal.geklickt.connect(lambda: self.hub.manuell_klick("personal"))
        self.btn_safes.geklickt.connect(lambda: self.hub.manuell_klick("safes"))
        # Anti-AFK-Abstand (18.12.): Dropdown rechts in derselben Reihe
        # 1.1.34: ein einziges Auswahlfeld wie „Quelle“ (vorher drei Teile mit eigenem Kästchen für den Pfeil)
        self.cf_afk_wahl = self.cf_afk_box = s.knopf(X3, ym, SP, "", F.BG2, F.TEXT, hm, je(9, 10))
        self.cf_afk_wahl.pfeil = True
        for w in (self.cf_afk_wahl,):
            w.geklickt.connect(self.cashflow_afk_menue)
            w.setToolTip(ue("Anti-AFK-Abstand. Bis 90 s geht GTA dazwischen in den Hintergrund, darüber bleibt "
                            "GTA vorne (im Hintergrund wirft GTA dich nach ~90 s raus)"))
        self._nacht_zeile(s, "cashflow", BY - je(28, 32) - je(14, 26))

        self.btn_abbr = s.knopf(X1, BY, SP, ue("✕  Run abbrechen"), F.BG2, F.AUS)
        self.btn_stopp = s.knopf(X2, BY, SP, ue("■  Stoppen"), F.BG2, F.AUS)
        self.btn_abbr.geklickt.connect(self.hub.cashflow_abbr_klick)      # pausiert: Fortsetzen
        self.btn_stopp.geklickt.connect(lambda: (cashflow.stopp(), self.aktualisieren()))
        s.fuss(ue("Alle {1} min ein Run  ·  Safes jeden {2}. Run  ·  Anti-AFK bis 90 s: GTA im Hintergrund, "
                  "darüber bleibt GTA vorne", cashflow.INTERVALL // 60000, cashflow.SAFE_ALLE))

    def cashflow_afk_menue(self) -> None:
        """Dropdown Anti-AFK-Abstand – ein zweiter Klick aufs Feld schließt es."""
        if dropdown_zu_gerade("cf_afk"):
            return
        m = QMenu(self)
        m.setMinimumWidth(self.cf_afk_box.width())
        for st in cashflow.AFK_STUFEN:
            zeichen = "●" if st == cashflow.afk_abstand else "   "
            wo = ue("Hintergrund") if st * 1000 <= cashflow.AFK_GRENZE else ue("GTA bleibt vorne")
            m.addAction(f"{zeichen}   {cashflow.afk_text(st)}  ·  {wo}").triggered.connect(
                lambda _=False, st=st: (cashflow.afk_setzen(st), self.aktualisieren()))
        dropdown_zeigen("cf_afk", m, self.cf_afk_box)

    # --------------------------------------------------------------------------
    # SEITE: Arena-Grind
    # --------------------------------------------------------------------------
    def _seite_arena(self) -> None:
        s = self.seiten["arena"] = Seite(self)
        s.titel(ue("Arena-Grind"), ue("AP farmen mit 2–3 Accounts · dein Arena-War-Skript, läuft im Hub mit"),
                zurueck=(ue("Skripte"), "skripte"), akzent=
                AKZENT["arena"])
        self.aw_status = s.text(CX, je(72, 110, 120), CW, None, ue("○ Aus"), groesse=13, gewicht=700, fg=F.GEDIMMT)

        self.aw_seg = []

        def segment(x, w, wert, text, gruppe):
            sc = s.text(x, je(124, 176, 196), w, 32, text, groesse=9, gewicht=600, fg=F.GEDIMMT, bg=F.BG2,
                        ausrichtung="mitte", mitte=True)
            sc.geklickt.connect(lambda: self.hub.arena_segment_klick(gruppe, wert))
            self.aw_seg.append((sc, gruppe, wert))
        ly = je(106, 158, 178)
        if GROESSE == "klein":
            xl, xr, xs, wl, wr, ws = CX, CX + 206, CX + 544, 92, 104, 40
        else:                                         # groß: Launcher · Rolle · Spieler in den 3 Spalten
            xl, xr, xs = X1, X2, X3
            wl, wr, ws = (SP - 4) // 2, (SP - 8) // 3, (SP - 4) // 2
        s.label(xl, ly, 180, "LAUNCHER")
        s.label(xr, ly, 300, ue("ROLLE"))
        s.label(xs, ly, 84, ue("SPIELER"))
        segment(xl, wl, 0, "Steam", "launcher")
        segment(xl + wl + 4, wl, 1, "Epic", "launcher")
        segment(xr, wr, "helper", "Helper", "rolle")
        segment(xr + wr + 4, wr, "winner", "Winner", "rolle")
        segment(xr + 2 * (wr + 4), wr, "winner2", "Winner 2", "rolle")
        segment(xs, ws, 2, "2", "spieler")
        segment(xs + ws + 4, ws, 3, "3", "spieler")
        self.aw_rollen_hinweis = s.text(CX, je(164, 218, 242), CW, None, "", groesse=8, fg=F.LEISE)

        kw = (CW - 16) // 2

        def karte(x, slot, titel_text):
            y = je(192, 262, 292)
            lb = s.label(x, y, kw, titel_text)
            name = s.text(x, y + 18, kw - 38, 32, "", groesse=11, gewicht=600, fg=F.TEXT, bg=F.BG2, mitte=True)
            name.geklickt.connect(lambda: self.hub.arena_spieler_menue(slot))
            wahl = s.text(x + kw - 34, y + 18, 34, 32, "▾", groesse=10, gewicht=700, fg=F.VIOLETT_HELL,
                          bg=F.VIOLETT_BG, ausrichtung="mitte", mitte=True)
            wahl.geklickt.connect(lambda: self.hub.arena_spieler_menue(slot))
            st = StringFeld(s, x - s.OX, y + 54, kw, je(66, 80, 110))
            return [lb, name, wahl, st]
        self.aw_block_h1 = karte(CX, 1, "HELPER")
        self.aw_block_h2 = karte(CX + kw + 16, 2, ue("WINNER 2  ·  nur bei 3 Spielern"))

        y = je(336, 432, 494)
        s.label(CX, y, 300, ue("GESPEICHERTE SPIELER"))
        neu = s.knopf(CX + CW - 300, y - 8, 96, ue("+  Neu"), F.VIOLETT_BG, F.VIOLETT_HELL, 26, 9)
        bearb = s.knopf(CX + CW - 198, y - 8, 108, ue("Bearbeiten"), F.BTN_NORM, F.TEXT, 26, 9)
        loesch = s.knopf(CX + CW - 84, y - 8, 84, ue("Löschen"), F.BTN_NORM, F.TEXT, 26, 9)
        neu.geklickt.connect(lambda: self.hub.spieler_dialog())
        bearb.geklickt.connect(lambda: self.hub.arena_liste_aktion("bearbeiten"))
        loesch.geklickt.connect(lambda: self.hub.arena_liste_aktion("loeschen"))
        y += 24
        self.aw_liste = Liste(s, CX - s.OX, y, CW, BY - je(28, 32) - je(12, 20) - je(8, 16) - y,   # bis über den Nachtmodus
                              ["Name", ue("Eingesetzt als"), ue("FindText-String")], je([170, 110, 326], [220, 150, 660]))
        self.aw_liste.itemDoubleClicked.connect(lambda it, _c: self.hub.spieler_dialog(it.text(0)))
        self.aw_liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.aw_liste.customContextMenuRequested.connect(self.hub.arena_liste_kontext)

        self._nacht_zeile(s, "arena", BY - je(28, 32) - je(12, 20))
        self.aw_start = s.knopf(X1, BY, SP, ue("▶  Speichern + Start"), F.BTN_START)
        self.aw_stopp = s.knopf(X2, BY, SP, ue("■  Beenden"), F.BTN_STOPP)
        self.aw_speichern = s.knopf(X3, BY, SP, ue("Speichern"), F.BTN_NORM, F.TEXT)
        self.aw_start.geklickt.connect(self.hub.arena_start_klick)
        self.aw_stopp.geklickt.connect(lambda: (arenagrind.beenden(), self.aktualisieren()))
        self.aw_speichern.geklickt.connect(self.hub.arena_speichern_klick)

        y = HOEHE - je(34, 46)
        lk1 = s.text(CX, y, 100, None, ue("FindText öffnen"), groesse=8, gewicht=600, fg=F.VIOLETT)
        lk2 = s.text(CX + 118, y, 100, None, ue("Voraussetzungen"), groesse=8, gewicht=600, fg=F.VIOLETT)
        lk3 = s.text(CX + 236, y, 90, None, ue("Ordner öffnen"), groesse=8, gewicht=600, fg=F.VIOLETT)
        s.text(CX + CW - 176, y, 176, None, ue("F2 = Panik: GTA + Skript zu"), groesse=8, fg=F.LEISE,
               ausrichtung="rechts")
        lk1.geklickt.connect(self.hub.findtext_oeffnen)
        lk2.geklickt.connect(lambda: VoraussetzungenDialog(self.hub).exec())
        lk3.geklickt.connect(arenagrind.ordner_oeffnen)

    # --------------------------------------------------------------------------
    # SEITE: Konten (Module\\konten.py)
    # --------------------------------------------------------------------------
    def _seite_konten(self) -> None:
        s = self.seiten["konten"] = Seite(self)
        s.titel(ue("Konten"), ue("Deine Steam-Konten · wechseln: jetzt mit GTA-Neustart oder beim nächsten Start"),
                AKZENT["konten"])
        self.ko_status = s.text(CX, je(72, 110, 120), CW, None, "", groesse=13, gewicht=700, fg=F.GEDIMMT)
        self.ko_status2 = s.text(CX, je(100, 140, 152), CW, None, "", groesse=9, gewicht=600, fg=F.LEISE)
        self.ko_karten, self.ko_logins = [], ["", "", ""]
        oben, hoch = je(130, 196, 214), je(362, 380, 420)
        lw = je(78, 110)                                   # Spalte der Bezeichnungen
        for i, x in enumerate((X1, X2, X3)):
            bg = KontoKarte(s, x - s.OX, oben, SP, hoch)      # 1.1.8: Farben wie die Profil-Karte, mit Avatar
            name = beschriften(bg, 78, 19, SP - 98, None, "", groesse=15, gewicht=800, fg=F.TEXT, kuerzen=True)
            name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            marke = beschriften(bg, 78, 47, SP - 98, None, "", groesse=9, gewicht=700, fg=F.GEDIMMT)
            zh = je(150, 180)                              # 7 Zeilen
            bez = beschriften(bg, 20, 88, lw, zh, "", groesse=9, fg=F.LEISE)
            info = beschriften(bg, 20 + lw, 88, SP - 40 - lw, zh, "", groesse=9, gewicht=600, fg=F.TEXT)
            for w in (bez, info):
                w.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
                w.setTextFormat(Qt.TextFormat.RichText)
            haupt = s.text(x + 20, oben + hoch - 96, SP - 40, 26, "", groesse=9, gewicht=700, fg=F.LEISE)
            knopf = s.knopf(x + 16, oben + hoch - 58, SP - 32, "", F.BG, F.AUS, 42, 10)
            name.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "name"))
            haupt.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "haupt"))
            knopf.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "knopf"))
            name.setToolTip(ue("Klicken: umbenennen"))
            self.ko_karten.append((bg, name, marke, bez, info, haupt, knopf))
        self.ko_leer = s.karte(X1, oben, SP, hoch)          # freier Platz: zeigt, wo das nächste Konto erscheint
        self.ko_leer.thema = KONTO["thema"]
        self.ko_leer_text = beschriften(self.ko_leer, 20, 0, SP - 40, hoch, ue("＋\n\nWeitere Steam-Konten erscheinen "
                                        "hier, sobald du dich in Steam damit angemeldet hast"), groesse=9,
                                        fg=F.LEISE, umbruch=True, ausrichtung="mitte", mitte=True)

    def _akt_konto_feld(self) -> None:
        """Karte oben links: wer ist angemeldet, was ist für den nächsten GTA-Start vorgemerkt."""
        alle = konten.konten()
        laeuft = konten.steam_laeuft()
        a = konten.aktiv(alle) if laeuft else None
        nk = next((k for k in alle if k["login"] == konten.naechstes()), None)
        offen = bool(nk) and not (a and a["login"] == nk["login"])
        if a:
            k, punkt, pf = a, "●", F.GRUEN
        elif laeuft:
            k, punkt, pf = None, "●", F.GELB
        else:
            k, punkt, pf = next((x for x in alle if x["login"] == konten.auto_login()), None), "○", F.GEDIMMT
        name = (("★ " if k["haupt"] else "") + k["anzeige"]) if k else ue("Niemand angemeldet")
        tipp = ue("Klicken: Konten ansehen und wechseln")
        if k and k["rockstar"]:                          # Rockstar-Name oben, Steam im Tooltip
            tipp = ue("Rockstar: {1}  ·  Steam: {2}", k["rockstar"], k["persona"] or k["login"]) + "\n" + tipp
        label = ue("Rockstar") if k and k["rockstar"] else ue("Steam-Konto")
        if konten.status:
            zeile, zf = konten.status, F.GELB
        elif offen:
            zeile, zf = "→ " + nk["name"], F.BLAU
            tipp = ue("Nächster GTA-Start über den Hub: {1}", nk["name"]) + "\n" + tipp
        elif not laeuft:
            zeile, zf = ue("Steam ist zu"), F.LEISE
        elif k and k["gta_zuletzt"]:
            zeile, zf = ue("{1} h · {2} Runs", k["gta_minuten"] // 60, k["runs"]), F.LEISE
        else:
            zeile, zf = "", F.LEISE
        self.ko_box.setzen(aktiv=self.seite == "konten")
        self.ko_box.profil(label, k["anzeige"] if k else ue("Niemand angemeldet"), zeile, zf,
                           pf if punkt == "●" else None, bool(k and k["haupt"]))
        if self.ko_box.toolTip() != tipp:
            self.ko_box.setToolTip(tipp)

    def _akt_konten(self) -> None:
        alle = konten.konten()
        laeuft = konten.steam_laeuft()
        a = konten.aktiv(alle) if laeuft else None
        n = konten.naechstes()
        nk = next((k for k in alle if k["login"] == n), None)
        offen = bool(nk) and not (a and a["login"] == nk["login"])
        if a:
            t, f = ue("● Steam: angemeldet als {1}", a["name"]), F.GRUEN
        elif laeuft:
            t, f = ue("● Steam läuft – noch niemand angemeldet"), F.GELB
        else:
            auto = next((k for k in alle if k["login"] == konten.auto_login()), None)
            t, f = (ue("○ Steam ist zu – startet mit {1}", auto["name"]) if auto else ue("○ Steam ist zu")), F.GEDIMMT
        self.ko_status.farbe(f)
        self.ko_status.setzen(t)
        if arenagrind.form["launcher"] == 1:
            t2, f2 = ue("Launcher steht auf Epic – der Kontowechsel gilt nur für Steam"), F.GELB
        elif offen:
            t2, f2 = ue("→ Nächster GTA-Start über den Hub: {1}  (Steam startet dafür neu)", nk["name"]), F.BLAU
        else:
            t2, f2 = ue("Kein Wechsel vorgemerkt – bei einem Konto „Wechseln …“ wählen"), F.LEISE
        self.ko_status2.farbe(f2)
        self.ko_status2.setzen(t2)
        frei = len(alle) < len(self.ko_karten)
        if frei:
            self.ko_leer.move(self.ko_karten[len(alle)][0].pos())
        self.ko_leer.setVisible(False)                    # 1.1.17: keine Platzhalter-Kachel für weitere Konten
        for i, teile in enumerate(self.ko_karten):
            k = alle[i] if i < len(alle) else None
            self.ko_logins[i] = k["login"] if k else ""
            for w in teile:
                if w.isHidden() == bool(k):
                    w.setVisible(bool(k))
            if not k:
                continue
            bg, name, marke, bez, info, haupt, knopf = teile
            ist_aktiv = bool(a) and a["login"] == k["login"]
            vorgemerkt = offen and nk["login"] == k["login"]
            name.setzen(k["anzeige"])
            bg.avatar(k["anzeige"], F.GRUEN if ist_aktiv else F.BLAU if vorgemerkt else None)
            if ist_aktiv:
                m, mf = ue("● Gerade angemeldet"), F.GRUEN
            elif vorgemerkt:
                m, mf = ue("→ Nächster GTA-Start"), F.BLAU
            elif not k["gemerkt"]:
                m, mf = ue("✕ In Steam nicht gespeichert"), F.ROT
            else:
                m, mf = ue("○ Bereit zum Wechseln"), F.GEDIMMT
            marke.farbe(mf)
            marke.setzen(m)
            bg.akzent = None
            bg.setzen(aktiv=ist_aktiv or vorgemerkt)
            bg.update()
            zeilen = [("Rockstar", k["rockstar"] or ue("noch unbekannt")),
                      ("Steam", k["login"]), ("Steam-Name", k["persona"]),
                      ("GTA", ue("{1} h", k["gta_minuten"] // 60) if k["gta_zuletzt"] else ue("nie gespielt")),
                      (ue("Zuletzt"), konten.datum(k["gta_zuletzt"]) or "–"),
                      (ue("Über den Hub"), konten.datum(k["gestartet"]) or ue("noch nie")),
                      ("Cashflow", ue("{1} Runs", k["runs"]))]
            zh = "<div style='line-height:150%'>{}</div>"
            bez.setzen(zh.format("<br>".join(html.escape(ue(z[0])) for z in zeilen)))
            info.setzen(zh.format("<br>".join(html.escape(str(z[1])) for z in zeilen)))
            haupt.farbe(F.GELB if k["haupt"] else F.LEISE)
            haupt.setzen(ue("★ Hauptkonto · Steam Input") if k["haupt"]
                         else ue("☆ zum Hauptkonto machen"))
            if vorgemerkt:
                kt, fg, bgc = ue("✓ Vorgemerkt – zurücknehmen"), F.WEISS, F.BTN_BLAU
            elif ist_aktiv and offen:
                kt, fg, bgc = ue("Hierbleiben"), F.TEXT, F.BTN_NORM
            elif ist_aktiv:
                kt, fg, bgc = ue("● Angemeldet"), F.AUS, F.BG
            elif not k["gemerkt"]:
                kt, fg, bgc = ue("Erst in Steam anmelden"), F.GEDIMMT, F.BG
            else:
                kt, fg, bgc = ue("Wechseln …"), F.WEISS, KONTO["knopf"]
            knopf.setzen(kt)
            knopf.farbe(fg, bgc)

    # --------------------------------------------------------------------------
    # SEITE: Makros
    # --------------------------------------------------------------------------
    HK_GRUPPEN = (("makros", "MAKROS IN GTA", None),
                  ("overlay", "OVERLAY & CREW", (("T", "Chat schreiben + Karte"), ("F7", "Chat-Overlay ein/aus"),
                                                 ("F10", "Crew-Lobby beitreten"), ("F11", "Crew commenden"))),
                  ("hub", "HUB & SKRIPTE", (("F8", "Cashflow einmal einsammeln"), ("Shift + F11", "Hub zeigen / zurück zu GTA"),
                                            ("Shift + F12", "Hub neu starten + Update"))))

    HK_FARBEN = {"makros": F.ORANGE, "overlay": F.TUERKIS, "hub": F.VIOLETT}

    def _seite_makros(self) -> None:
        """1.1.1: alle Tasten in einer Tafel wie die Töne-Karte – Schalter quer oben, je Gruppe eine Spalte."""
        s = self.seiten["makros"] = Seite(self)
        s.titel(ue("Hotkeys"), ue("Alle Tasten des Hubs auf einen Blick"), AKZENT["makros"])
        y = je(78, 118, 128)
        gruppen = []
        for art, titel, liste in self.HK_GRUPPEN:
            if art == "makros":
                liste = makros.LISTE
            gruppen.append((art, ue(titel), self.HK_FARBEN[art], [(ue(a), ue(b)) for a, b in liste]))
        self.hk_tafel = TastenTafel(s, CX - s.OX, y, GW, 100, ue("Tasten in GTA"),
                                    ue("Greifen nur, wenn GTA vorne ist – sonst bleiben die Tasten frei"), "🎛️",
                                    gruppen, (ue("Makros in GTA"), ue("F1–F6 und Instant Stop – aus = die Tasten gehören "
                                                                       "wieder ganz GTA")), "makros",
                                    kompakt=GROESSE == "klein")
        self.hk_tafel.resize(GW, min(HOEHE - y - je(20, 40), self.hk_tafel.natuerliche_hoehe()))
        self.hk_tafel.umgeschaltet.connect(self.hub.makros_setzen)

    # --------------------------------------------------------------------------
    # SEITE: Anti-Save
    # --------------------------------------------------------------------------
    # Ablauf und Heist-Liste: Stand Dezember 2026, aus VaultOps (gtao-heist-toolkit) + r/gtaglitches
    AS_SCHRITTE = (
        "Einmalig, wenn die Vorbereitungen fertig sind (Anti-Save AUS): Alt+F4 → Esc (Speichern erzwingen), "
        "in den Story-Modus und zurück zu GTA Online.\n"
        "1.  Im Finale kurz vor der Auszahlungs-Zwischensequenz: hier „An“ – Anti-Save AN.\n"
        "2.  Nach der Auszahlung, zurück im Freeroam: in den Story-Modus wechseln (Anti-Save bleibt an).\n"
        "3.  Story-Modus fertig geladen: F9 – Anti-Save AUS, der Hub fragt: GTA schließen?\n"
        "4.  Langer Ablauf (siehe Liste): nochmal Alt+F4 → Esc, Story-Modus, zurück online. Dann nochmal spielen.")
    AS_HEISTS = (
        ("Cayo Perico", "lang (1–4)", "am meisten genutzt"),
        ("Diamond Casino", "lang (1–4)", ""),
        ("Kortz Center", "lang (1–4)", ""),
        ("Dr. Dre (The Contract)", "kurz (1–3)", ""),
        ("Cluckin' Bell Farm Raid", "kurz (1–3)", "wurde 2024/25 schon mal gepatcht"),
        ("andere Heists", "?", "keine aktuellen Angaben gefunden"),
    )
    AS_HINWEISE = (
        "Nur der Host schaltet Anti-Save an.  Test: Anti-Save an, Alt+F4 → „Speichern fehlgeschlagen“ = die Sperre "
        "greift (dann Esc).  Wird der Heist trotzdem gespeichert oder ist er weg: GTA ganz schließen, neu starten, "
        "den einmaligen Schritt oben nochmal.  Ist ein Exploit – häufige Nutzung kann laut VaultOps zu "
        "Maßnahmen gegen das Konto führen.")

    def _seite_antisave(self) -> None:
        s = self.seiten["antisave"] = Seite(self)
        s.titel("Anti-Save", ue("GTA kann nicht speichern → Heist-Finale nochmal spielen"),
                AKZENT["antisave"], (ue("Skripte"), "skripte"))
        y = je(86, 122, 130)
        self.as_status = s.text(CX, y, CW, None, ue("○ Aus"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        self.as_info = s.text(CX, y + self.as_status.height() + 4, CW, None, "", groesse=9, fg=F.GEDIMMT)
        y = je(142, 200, 222)
        s.label(CX, y, CW, ue("SO GEHT'S  ·  Stand Dezember 2026, neuer Ablauf nach dem Patch"))
        y += 18
        s.text(CX, y, GW, je(102, 130, 150), ue(self.AS_SCHRITTE), groesse=9, fg=F.TEXT, umbruch=True)
        y += je(108, 150, 176)
        s.label(CX, y, CW, ue("WELCHE HEISTS"))
        y += 18
        self.as_liste = Liste(s, CX - s.OX, y, GW, je(166, 204, 300), [ue("Heist"), ue("Ablauf"), ue("Hinweis")],
                              je([190, 110, 300], [230, 130, GW - 380]))
        self.as_liste.fuellen([(ue(a), ue(b), ue(c)) for a, b, c in self.AS_HEISTS])
        y += je(172, 226, 326)
        s.text(CX, y, GW, BY - y - 8, ue(self.AS_HINWEISE), groesse=8, fg=F.LEISE, umbruch=True)
        self.as_an = s.knopf(CX, BY, HALB, ue("An"), F.BG2, F.LEISE)
        self.as_aus = s.knopf(XH, BY, HALB, ue("Aus"), F.BG2, F.LEISE)
        self.as_an.geklickt.connect(lambda: self.hub.antisave_klick(True))
        self.as_aus.geklickt.connect(lambda: self.hub.antisave_klick(False))
        s.fuss(ue("Firewall-Regel „{1}“ blockt {2} (ausgehend)  ·  aus, sobald GTA oder der Hub zu ist",
                  antisave.REGEL, antisave.IP))

    # --------------------------------------------------------------------------
    # SEITE: Bot (Wunsch 21.12.) – Zweit-Accounts auf ihren PCs
    # --------------------------------------------------------------------------
    def _seite_bot(self) -> None:
        s = self.seiten["bot"] = Seite(self)
        s.titel("Bot", ue("Zweit-Accounts: Einladungen annehmen, Anti-AFK, schneller wiederbeleben"),
                AKZENT["bot"], (ue("Skripte"), "skripte"))
        y = je(86, 122, 130)
        self.bot_status = s.text(CX, y, CW, None, ue("○ Aus"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        self.bot_info = s.text(CX, y + self.bot_status.height() + 4, CW, None, "", groesse=9, fg=F.GEDIMMT,
                               kuerzen=True)
        y = je(142, 200, 222)
        self.bot_zahlen = {}
        for i, (k, name, farbe) in enumerate((("einladungen", "EINLADUNGEN", F.TUERKIS), ("respawns", "WIEDERBELEBT", F.ROT),
                                              ("bereit", "BEREIT GEMACHT", F.GRUEN), ("afk", "ANTI-AFK", F.VIOLETT))):
            b = (GW - 3 * GAP) // 4
            x = CX + i * (b + GAP)
            s.karte(x, y, b, je(62, 72))
            s.text(x + 14, y + 12, b - 28, None, ue(name), groesse=8, gewicht=600, fg=F.LEISE)
            self.bot_zahlen[k] = s.text(x + 14, y + je(30, 36), b - 28, None, "0", groesse=14, gewicht=700, fg=farbe)
        y += je(62, 72) + je(18, 28)
        s.label(CX, y, CW, ue("WAS DER BOT MACHT"))
        y += 18
        sp, uh = 8, je(18, 24)
        mb, mh = (GW - sp) // 2, min(je(60, 76, 84), (BY - je(10, 16) - uh - y - 2 * sp) // 3)
        for i, (m, (name, was)) in enumerate(bot.MODULE.items()):
            self._bot_modul(m, ModulWahl(s, CX - s.OX + i % 2 * (mb + sp), y + i // 2 * (mh + sp), mb, mh, ue(name), bot.module[m], ue(was)))
        s.text(CX, y + 3 * mh + 2 * sp + je(6, 10), GW, uh, ue("War der Bot an, geht er nach einem Neustart des Hubs von selbst wieder an."),
               groesse=8.5, fg=F.LEISE, mitte=True, kuerzen=True)
        self.bot_an = s.knopf(CX, BY, HALB, ue("▶  Bot an"), F.BG2, F.LEISE)
        self.bot_aus = s.knopf(XH, BY, HALB, ue("■  Bot aus"), F.BG2, F.LEISE)
        self.bot_an.geklickt.connect(lambda: self.hub.bot_klick(True))
        self.bot_aus.geklickt.connect(lambda: self.hub.bot_klick(False))
        s.fuss(ue("Erkennung per Texterkennung auf dem GTA-Bild  ·  klappt eine Einladung nicht: Bild in "
                  "Daten\\bot-overlay.png"))
        self._bot_uhr = QTimer(self)                    # Zähler und Zustand laufend, solange die Seite offen ist
        self._bot_uhr.setInterval(1000)
        self._bot_uhr.timeout.connect(lambda: self.seite == "bot" and self._akt_bot())
        self._bot_uhr.start()

    def _bot_modul(self, m: str, w) -> None:
        """Schalter auf „Skripte“ und auf der Seite Bot: beide zeigen dasselbe."""
        self.bot_module.setdefault(m, []).append(w)
        w.umgeschaltet.connect(lambda an, m=m: self.hub.bot_modul_klick(m, an))

    def _module_zeigen(self) -> None:
        for m, felder in self.bot_module.items():
            for w in felder:
                w.setzen(bot.module[m])

    def _akt_bot(self) -> None:
        self._module_zeigen()
        if bot.an:
            self.bot_status.farbe(F.TUERKIS)
            self.bot_status.setzen("●  " + (bot.zustand or ue("Aktiv")))
        else:
            self.bot_status.farbe(F.GEDIMMT)
            self.bot_status.setzen(ue("○ Aus"))
        self.bot_info.setzen(ue("Zuletzt: {1}", bot.letzte) if bot.letzte else
                             (ue("Wartet auf GTA, sobald er an ist") if not winapi.gta_fenster() else ""))
        for k, w in self.bot_zahlen.items():
            w.setzen(str(bot.zaehler[k]))
        self.bot_an.farbe(F.WEISS if not bot.an else F.LEISE, F.BTN_START if not bot.an else F.BG2)
        self.bot_aus.farbe(F.WEISS if bot.an else F.LEISE, F.BTN_STOPP if bot.an else F.BG2)

    # --------------------------------------------------------------------------
    # SEITE: GTA-Einstellungen
    # --------------------------------------------------------------------------
    def _seite_einstellungen(self) -> None:
        """1.3.5 (Wunsch 25.12.: „die GTA-Settings sollen schnell zu finden sein“): oben groß die drei Teile von GTA.
        1.4.1 (Wunsch 26.12.): darunter die Erweiterungen in derselben Größe wie alles andere, der Hub ganz unten."""
        s = self.seiten["einstellungen"] = Seite(self)
        s.titel(ue("Einstellungen"), ue("GTA einstellen, ohne ins Spiel zu müssen, und der Hub selbst"), AKZENT["einstellungen"])
        y = je(74, 118, 130)
        self.es_gta_text = s.label(CX, y, GW, "GTA")
        y += je(18, 22)
        kh = je(94, 112, 130)
        self.es_gta = {}
        for x, k, titel, symbol, unter in (
                (X1, "tasten", "Hotkeys", "⌨️", ue("Alle Tasten am Tastatur-Bild ändern")),
                (X2, "menue", je(ue("Maus und Ton"), ue("Maus, Kamera, Ton")), "🖱️", ue("Empfindlichkeit, Sicht, Lautstärke und mehr")),
                (X3, "grafik", ue("Grafik"), "🖥️", ue("Auflösung, FPS, Raytracing und alles andere"))):
            self.es_gta[k] = s.kachel(x, y, SP, kh, titel, symbol, F.ORANGE, unter)
            self.es_gta[k].geklickt.connect(lambda k=k: self.gta_werte_zeigen(k))
        y += kh + je(6, 10)
        self.es_echt = Haken(s, CX - s.OX + 2, y, je(330, 420), 26, ue("Eigener Hardware-Controller bleibt bei GTA"), steamfest.echt, je(9, 10))
        self.es_echt.umgeschaltet.connect(self.hub.controller_bleibt_klick)
        self.es_echt.setToolTip(ue("An: Dein Controller steuert GTA weiter, auch wenn Browser oder Discord vorne ist.\n"
                                   "Haken raus, wenn du neben GTA ein anderes Spiel mit dem Controller spielen willst."))
        y += 26 + je(8, 18, 26)
        s.label(CX, y, GW, ue("ERWEITERUNGEN"))
        y += je(18, 22)
        kh, hb = je(82, 104, 120), (GW - GAP) // 2
        self.es_erw = {}
        for x, was, sym in ((CX, "luefter", "❄"), (CX + hb + GAP, "licht", "💡")):
            k = self.es_erw[was] = s.kachel(x, y, hb, kh, erweiterungen.NAMEN[was], sym, F.TUERKIS, ue(ES_ERW[was]))
            k.geklickt.connect(lambda: self.erweiterungen_zeigen("einstellungen"))
        y += kh + je(12, 24, 34)

        # --- Hub ganz unten: links Update und Fenster, rechts Farbe und Sicherung ------------------------------------
        s.label(CX, y, GW, "HUB")
        ty = y + je(18, 22)
        P, KOPF, mitte = je(14, 20), 44, je(24, 44)
        lab, seg_h, sp = je(17, 19), 32, je(18, 26, 32)
        hoch = KOPF + lab + seg_h + sp + lab + 18 + 6 + 30 + P
        hw2 = (GW - 2 * P - mitte) // 2
        hx, rx = CX + P, CX + P + hw2 + mitte
        y = ty + KOPF
        self.es_upd_text = s.text(hx, y - 2, hw2, 18, "", groesse=9, gewicht=600, fg=F.GEDIMMT, mitte=True, kuerzen=True)
        self.es_upd = s.text(hx, y + lab, hw2, seg_h, "", groesse=9, gewicht=700, fg=F.WEISS, bg=F.BTN_BLAU,
                             ausrichtung="mitte", mitte=True)
        self.es_upd.geklickt.connect(self.hub.update_klick)
        y2 = y + lab + seg_h + sp
        s.label(hx, y2, hw2, ue("FENSTERGRÖSSE  ·  ODER AM RAND ZIEHEN"))
        self.es_groesse = []
        gw3 = (hw2 - 12) // 3
        for i, name in enumerate(("klein", "mittel", "gross")):
            k = s.text(hx + i * (gw3 + 6), y2 + lab + 24, gw3, 30, groesse_text(name), groesse=9, gewicht=700,
                       fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            k.geklickt.connect(lambda n=name: self.hub.groesse_wechseln(n))
            self.es_groesse.append((k, name))
        self.es_groesse_text = s.text(hx, y2 + lab, hw2, 18, "", groesse=9, fg=F.GEDIMMT, mitte=True, kuerzen=True)
        # 1.1.29 (Wunsch 21.12.): Farbe des Hubs – Nachtgrün oder Blau (startet den Hub neu)
        s.label(rx, y, hw2, ue("FARBE  ·  HUB STARTET NEU"))
        self.es_thema = []
        gw2 = (hw2 - 6) // 2
        for i, (name, titel) in enumerate((("nacht", ue("Nachtgrün")), ("blau", ue("Blau")))):
            k = s.text(rx + i * (gw2 + 6), y + lab, gw2 if i == 0 else hw2 - gw2 - 6, seg_h, titel, groesse=9,
                       gewicht=700, fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            k.geklickt.connect(lambda n=name: self.hub.thema_wechseln(n))
            self.es_thema.append((k, name))
        s.label(rx, y2, hw2, ue("CLOUD-SICHERUNG"))
        self.es_sich_text = s.text(rx, y2 + lab, hw2, 18, "", groesse=9, fg=F.GEDIMMT, mitte=True, kuerzen=True)
        yk, b3 = y2 + lab + 24, (hw2 - 12) // 3
        self.es_sich_ordner = s.text(rx, yk, b3, 30, ue("📁  Ordner"), groesse=9, gewicht=700, fg=F.TEXT,
                                     bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_sich_ordner.geklickt.connect(self.hub.sicherung_ordner_klick)
        self.es_sich_zurueck = s.text(rx + b3 + 6, yk, b3, 30, ue(je("↺  Holen", "↺  Zurückholen")), groesse=9, gewicht=700,
                                      fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_sich_zurueck.geklickt.connect(self.hub.sicherung_zurueck_klick)
        self.es_sich_an = s.text(rx + 2 * (b3 + 6), yk, hw2 - 2 * (b3 + 6), 30, "", groesse=9, gewicht=700,
                                 fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_sich_an.geklickt.connect(self.hub.sicherung_an_klick)
        self.es_k_hub = s.karte(CX, ty, GW, hoch, "GTA Hub", "⚙️", F.TUERKIS)
        self.es_k_hub.lower()

    def gta_werte_zeigen(self, k: str) -> None:
        self.seite_zeigen("gtatasten")
        self.gt.reiter_setzen(k)

    def erweiterungen_zeigen(self, von: str) -> None:
        """von = Seite, zu der der Pfeil zurückführt."""
        self.ew_von = von
        self.seite_zeigen("erweiterungen")

    # --------------------------------------------------------------------------
    # SEITE: GTA-Hotkeys und Grafik (Wunsch 25.12.)
    # --------------------------------------------------------------------------
    def _seite_gtatasten(self) -> None:
        s = self.seiten["gtatasten"] = Seite(self)
        s.titel(ue("GTA-Hotkeys und Grafik"), ue("Tasten, Maus, Kamera, Ton und Grafik ändern, ohne ins Spiel zu müssen"),
                AKZENT["gtatasten"], (ue("Einstellungen"), "einstellungen"))
        self.gt = GtaSeite(self, s, CX, je(70, 104, 112), GW, HOEHE - je(16, 30), je)

    # --------------------------------------------------------------------------
    # SEITE: Erweiterungen (Wunsch 24.12.) – FanControl + SignalRGB: was fehlt noch, Schritt für Schritt
    # --------------------------------------------------------------------------
    def _seite_erweiterungen(self) -> None:
        s = self.seiten["erweiterungen"] = Seite(self)
        s.titel(ue("Erweiterungen"), ue("Kostenlose Programme, die der Hub mitbenutzen kann. Du brauchst sie nicht."),
                AKZENT["erweiterungen"], lambda: self.seite_zeigen(self.ew_von))
        self.ew = {}
        y0, luecke, zh = je(84, 124, 134), je(12, 16), je(78, 74, 82)     # zh: Höhe eines Schritts
        unten = min(HOEHE - je(18, 30), y0 + 44 + je(24, 32) + je(56, 58) + 4 * zh + je(32, 38) + 2 * je(14, 22))
        b, P = (CW - luecke) // 2, je(14, 22)
        for i, was in enumerate(("luefter", "licht")):
            x = CX + i * (b + luecke)
            innen = b - 2 * P
            s.karte(x, y0, b, unten - y0, erweiterungen.NAMEN[was], "💡" if was == "licht" else "❄", F.TUERKIS).lower()
            y = y0 + 44
            st = s.text(x + P, y, innen, 20, "", groesse=10, gewicht=700, fg=F.GEDIMMT, mitte=True)
            y += je(24, 32)
            s.text(x + P, y, innen, je(48, 40), ue(erweiterungen.WOFUER[was]), groesse=je(8, 9), fg=F.GEDIMMT, umbruch=True)
            y += je(56, 58)
            bh = je(32, 38)
            ky = unten - P - bh
            schritte = erweiterungen.SCHRITTE[was]
            hoch = min(zh, (ky - y - 6) // len(schritte))
            zeilen = []
            for n, (kennung, titel, hilfe) in enumerate(schritte):
                z = s.text(x + P, y, 22, 20, str(n + 1), groesse=10, gewicht=700, fg=F.GEDIMMT, mitte=True)
                t = s.text(x + P + 24, y, innen - 24, 20, ue(titel), groesse=9, gewicht=700, fg=F.TEXT, mitte=True)
                h = s.text(x + P + 24, y + 20, innen - 24, hoch - 24, ue(hilfe), groesse=je(8, 9), fg=F.GEDIMMT, umbruch=True)
                if kennung == "profil":                  # Auswahlfeld unter dem Text
                    self.ew_profil = s.knopf(x + P + 24, y + je(38, 40), min(innen - 24, 260), "", F.BG2, F.TEXT,
                                             je(28, 30), 9)
                    self.ew_profil.pfeil = True
                    self.ew_profil.geklickt.connect(self.erweiterung_profil_menue)
                    h.setFixedHeight(18)
                zeilen.append((kennung, n + 1, z, t, h))
                y += hoch
            kb = (innen - 8) // 2
            auf = s.knopf(x + P, ky, kb, "", F.BTN_NORM, F.TEXT, bh, 9)
            test = s.knopf(x + P + kb + 8, ky, innen - kb - 8, ue("Testen"), F.BG2, F.AUS, bh, 9)
            auf.geklickt.connect(lambda w=was: self.hub.erweiterung_knopf(w, "auf"))
            test.geklickt.connect(lambda w=was: self.hub.erweiterung_knopf(w, "testen"))
            self.ew[was] = (st, zeilen, auf, test)

    def _akt_erweiterungen(self) -> None:
        for was, (st, zeilen, auf, test) in self.ew.items():
            stand, laeuft = erweiterungen.stand(was), nacht.test == was
            text, farbe = self._erweiterung_text(was)
            st.setzen(("●  " if farbe == F.GRUEN else "○  ") + (ue("Test läuft …") if laeuft else text))
            st.farbe(farbe)
            for kennung, nr, z, t, h in zeilen:
                ok = stand[kennung]
                z.setzen("✓" if ok else str(nr))
                z.farbe(F.GRUEN if ok else F.TUERKIS)
                t.farbe(F.GEDIMMT if ok else F.TEXT)
                h.farbe(F.LEISE if ok else F.GEDIMMT)
            name, ziel = erweiterungen.naechster(was)
            laden = ziel.startswith("https")
            auf.setzen(ue(name))
            geht = not nacht.test and all(stand.values())
            auf.farbe(F.WEISS if laden else F.TEXT, F.BTN_START if laden else F.BTN_NORM)
            test.farbe(F.WEISS if geht else F.AUS, F.BTN_START if geht else F.BG2)

        profil = erweiterungen.fc_profil()
        self.ew_profil.setzen(erweiterungen.profil_name(profil) if profil else ue("Profil wählen"))
        self.ew_profil.farbe(F.TEXT if profil else F.GEDIMMT)

    def erweiterung_profil_menue(self) -> None:
        """Dropdown: welches FanControl-Profil ist das leise? – ein zweiter Klick aufs Feld schließt es."""
        if dropdown_zu_gerade("ew_profil"):
            return
        m = QMenu(self)
        m.setMinimumWidth(self.ew_profil.width())
        alle, jetzt = erweiterungen.profile(), erweiterungen.fc_profil()
        for n in alle:
            m.addAction(("●" if n == jetzt else "   ") + "   " + erweiterungen.profil_name(n)).triggered.connect(
                lambda _=False, n=n: (erweiterungen.profil_waehlen(n), self.aktualisieren()))
        if not alle:
            m.addAction(ue("Noch kein Profil mit eingeschalteten Lüftern")).setEnabled(False)
        dropdown_zeigen("ew_profil", m, self.ew_profil)

    @staticmethod
    def _erweiterung_text(was: str) -> tuple:
        if erweiterungen.bereit(was):
            return ue("Bereit"), F.GRUEN
        if not erweiterungen.installiert(was):
            return ue("Nicht installiert"), F.GEDIMMT
        n = erweiterungen.offen(was)
        return (ue("Noch 1 Schritt") if n == 1 else ue("Noch {1} Schritte", n)), F.TUERKIS

    # --------------------------------------------------------------------------
    # SEITE: Debug – Tastenfolgen + Timings (Wunsch 12.12.)
    # --------------------------------------------------------------------------
    # Dropdown „Tastenfolgen“: (Gruppe, [(Liste, Name)]). db_bereich = was die Liste zeigt.
    @staticmethod
    def db_reiter_liste() -> tuple:
        """(Gruppe, [(Liste, Name)]) – Makros kommen aus timings.MAKRO_REITER (neue Reiter erscheinen von selbst)."""
        return (("Allgemein", (("allgemein", "Vollbild / Fenster"),)),
                ("AFK-Skripte", (("cashflow", "Cashflow"),)),
                ("Autos-Skript", (("autos", "Scan & Mechaniker"),)),
                ("Makros", tuple(("makros:" + k, n) for k, n, _g in timings.MAKRO_REITER)))

    def db_reiter_name(self, bereich: str) -> tuple:
        """-> (Gruppe, Name) einer Liste fürs Dropdown-Feld"""
        for g, liste in self.db_reiter_liste():
            for k, n in liste:
                if k == bereich:
                    return g, n
        return "", bereich

    DB_FARBEN = {"Allgemein": F.BLAU, "AFK-Skripte": F.GRUEN, "Autos-Skript": F.ORANGE, "Makros": F.VIOLETT}
    DB_SYMBOLE = {"allgemein": "🖥️", "cashflow": "💸", "autos": "🚗", "makros:interaktion": "📱",
                  "makros:instantstop": "⏹️"}

    def _debug_uebersicht(self, s, oy: int) -> None:
        """1.1.1: Startbild der Seite Debug – alle Tastenfolgen als eine Liste in einer Tafel, Klick öffnet die Schritte."""
        u = self.db_ue = QWidget(s)
        u.setGeometry(0, oy, s.width(), s.height() - oy)
        u.setAutoFillBackground(True)
        pal = u.palette()
        pal.setColor(u.backgroundRole(), QColor("#" + F.BG))
        u.setPalette(pal)
        self.db_tafel = ListenTafel(u, CX - s.OX, 8, CW, 100, ue("Alle Tastenfolgen"),
                                    ue("Klick öffnet die Schritte mit Tasten, Haltezeiten und Pausen"), "⏱",
                                    [ue("Tastenfolge"), ue("Bereich"), ue("Abläufe"), ue("Geändert")],
                                    kompakt=GROESSE == "klein")
        self.db_tafel.geklickt.connect(self.db_oeffnen)
        self._akt_db_kacheln()

    def db_oeffnen(self, bereich: str) -> None:
        self.db_ue.hide()
        if bereich != self.db_bereich:
            self.db_bereich_wechsel(bereich)
        self.aktualisieren()

    def db_zur_uebersicht(self) -> None:
        self.db_ue.show()
        self.db_ue.raise_()
        self.aktualisieren()

    def _akt_db_kacheln(self) -> None:
        alt = self.db_bereich
        zeilen = []
        for gruppe, liste in self.db_reiter_liste():
            for key, name in liste:
                self.db_bereich = key
                gruppen = self.db_gruppen()
                ids = {i for _t, _z, _x, eintr in gruppen for i, _n in eintr if not timings.ist_system(i)}
                saetze = {z for _t, z, _x, _e in gruppen} or set(timings.SAETZE)
                neu = sum(1 for i in ids for z in timings.SAETZE if z in saetze and timings.geaendert(i, z))
                zeilen.append(dict(key=key, symbol=self.DB_SYMBOLE.get(key, "⏱️"), name=ue(name),
                                   unter=" · ".join(ue(tt) for tt, _z, _x, _e in gruppen), bereich=ue(gruppe),
                                   farbe=self.DB_FARBEN.get(gruppe, F.TUERKIS),
                                   werte=[(str(len(ids)), F.TEXT), (str(neu) if neu else "–", F.ORANGE if neu else F.LEISE)]))
        self.db_bereich = alt
        self.db_tafel.setzen(zeilen)
        h = min(self.db_ue.height() - 24, self.db_tafel.natuerliche_hoehe())
        if self.db_tafel.height() != h:
            self.db_tafel.resize(self.db_tafel.width(), h)

    def _seite_debug(self) -> None:
        s = self.seiten["debug"] = Seite(self)
        s.titel("Debug", ue("Tastenfolgen und Timings – Änderungen gelten sofort beim nächsten Ablauf"), AKZENT["debug"])
        self.db_satz = timings.fps_jetzt()
        self.db_bereich = "allgemein"
        self.db_zeilen = []                       # je Zeile der Liste: (Art, id, Schritt-Index, Satz)
        ky = je(70, 104, 112)                     # Dropdown „Tastenfolgen“ (wie das Steam-Konto oben links)
        dw = je(230, 380)
        self.db_box = s.text(CX, ky, dw, 46, "", bg=F.BG2)
        db_label = s.text(CX + 12, ky + 5, dw - 40, None, ue("‹  ALLE TASTENFOLGEN"), groesse=7, gewicht=600,
                          fg=F.LEISE, bg=F.BG2)
        db_pfeil = s.text(CX + dw - 28, ky + 12, 18, None, "", groesse=11, fg=F.GEDIMMT, bg=F.BG2)
        self.db_wahl = s.text(CX + 12, ky + 20, dw - 44, None, "", groesse=10, gewicht=700, fg=F.TEXT, bg=F.BG2,
                              kuerzen=True)
        for w in (self.db_box, db_label, db_pfeil, self.db_wahl):
            w.geklickt.connect(self.db_menue)
        ty = ky + 7                               # daneben: FPS-Satz
        fx = CX + dw + 16
        self.db_satz_k = {}
        for i, satz in enumerate(timings.SAETZE):
            k = s.text(fx + i * je(76, 118), ty, je(70, 110), 32, f"{satz} FPS", groesse=9, gewicht=700,
                       fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            k.geklickt.connect(lambda z=satz: self.db_satz_wechsel(z))
            self.db_satz_k[satz] = k
        ix = fx + 2 * je(76, 118) + 8
        kw_sys = je(118, 170)
        kw_alle = je(92, 124)
        iw = CX + CW - ix - kw_sys - kw_alle - 18
        self.db_info = s.text(ix, ty - 7, max(1, iw), 46, "", groesse=8, fg=F.LEISE, mitte=True, umbruch=True)
        self.db_info_zeigen = iw >= 120            # im kleinen Fenster zu eng -> steht im Tooltip der FPS-Knöpfe
        self.db_alle_k = s.text(CX + CW - kw_sys - 8 - kw_alle, ty, kw_alle, 32, "", groesse=9, gewicht=600, bg=F.BG2,
                                ausrichtung="mitte", mitte=True)
        self.db_alle_k.setToolTip(ue("Alle Gruppen und Folgen zu- bzw. aufklappen"))
        self.db_alle_k.geklickt.connect(self.db_alle_klick)
        self.db_system_an = ini.lesen(pfade.daten("hub.ini"), "Debug", "Systemzeiten", "1") != "0"
        self.db_system_k = s.text(CX + CW - kw_sys, ty, kw_sys, 32, "", groesse=9, gewicht=600, bg=F.BG2,
                                  ausrichtung="mitte", mitte=True)
        self.db_system_k.setToolTip(ue("Feste Systemzeiten (türkis) in der Liste zeigen oder verstecken"))
        self.db_system_k.geklickt.connect(self.db_system_klick)
        ly = ky + 58
        uy = HOEHE - je(54, 72)                    # untere Zeile (Fußzeile gibt es hier nicht)
        ey = uy - 52                               # Bearbeiten-Zeile darüber
        self.db_liste = DebugListe(s, CX - s.OX, ly, CW, ey - 12 - ly,
                              [ue("Folge"), "#", ue("Taste"), ue("Anzahl"), ue("Halten (ms)"), ue("Pause (ms)")],
                              je([230, 34, 86, 60, 86, 70], [440, 50, 150, 110, 130, 120]))
        self.db_liste.itemSelectionChanged.connect(self.db_auswahl)
        self.db_haken = set()                      # angekreuzt: (id, Satz, Schritt-Index | None) – bleibt beim Umschalten
        self.db_liste.itemChanged.connect(self.db_haken_geaendert)
        self.db_liste.setUniformRowHeights(False)          # Abstandszeilen zwischen den Folgen sind niedriger
        # Gewählte Zeile: nur blauer Rahmen oben/unten – Grün (angekreuzt) und die Farben bleiben sichtbar
        self.db_liste.setItemDelegate(AuswahlRahmen(self.db_liste))
        self.db_offen = self.db_offen_laden()      # aufgeklappt: ("g", Bereich, Titel) / ("k", id, Satz) – gemerkt;
        #                                            alles andere ist zu (Wunsch 12.12.: standardmäßig alles zu)
        self.db_liste.viewport().installEventFilter(KlappFilter(self.db_liste, self.db_klick))
        self.db_arena = s.text(CX, ly + 10, GW, 80, ue(
            "Arena War ist noch nicht einstellbar: Dort hängen die Zeiten an der Bilderkennung und an Abzweigungen "
            "(über 60 Stellen im Ablauf, 1:1 aus deinem Arena-War-Skript). Sag Bescheid, wenn du das auch willst – "
            "dann ziehe ich sie nach und nach hierher."), groesse=9, fg=F.GEDIMMT, umbruch=True)
        self.db_liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.db_liste.customContextMenuRequested.connect(self.db_kontext)
        self.db_feld_ziel = None                  # Zeile, zu der die Werte in den Feldern gehören
        self.db_msg = ("", "", 0.0)               # Meldung in der Statuszeile: (Text, Art, bis)
        # Bearbeiten-Zeile: Taste ▾ | −10 −1 [Anzahl] +1 +10 | … Halten … | … Pause … | Wie oft | Senden
        # Die drei Feld-Gruppen teilen sich den Platz zwischen Taste und „Wie oft“ (Wunsch 12.12.)
        db_labels = []
        kw = je(78, 130)
        db_labels.append(s.label(CX, ey - 2, kw, ue("TASTE")))
        self.db_taste_box = s.text(CX, ey + 14, kw, 28, "", groesse=je(8, 10), gewicht=700, fg=F.BLAU,
                                   bg=F.BG2, ausrichtung="mitte", mitte=True, kuerzen=True)
        self.db_taste_pfeil = s.text(CX + kw - 20, ey + 14, 16, 28, "▾", groesse=9, fg=F.GEDIMMT, bg=F.BG2,
                                     mitte=True)
        for w in (self.db_taste_box, self.db_taste_pfeil):
            w.geklickt.connect(self.db_tasten_menue)
        pw, lw = je(112, 230), je(30, 60)       # Senden + wie oft (Wiederholen)
        lx = CX + CW - pw - 6 - lw
        luecke, tw = je(12, 28), je(16, 34)
        x0 = CX + kw + luecke
        gw = (lx - luecke - x0 - 2 * luecke) // 3             # Breite je Gruppe
        fw = gw - 4 * (tw + 2)
        self.db_felder, self.db_taster = [], []
        for fi, text in enumerate(("Anzahl", "Halten (ms)", "Pause (ms)")):   # −10 −1 [Feld] +1 +10
            x = x0 + fi * (gw + luecke)
            db_labels.append(s.label(x, ey - 2, gw, ue(text).upper()))
            tx = x
            for d in (-10, -1, None, 1, 10):
                if d is None:
                    f = Feld(s, tx - s.OX, ey + 14, fw, 28, groesse=je(8, 10), nur_zahlen=True)
                    f.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    f.setStyleSheet(DB_FELD_STIL)
                    f.setPlaceholderText("–")
                    f.returnPressed.connect(self.db_uebernehmen)
                    f.editingFinished.connect(lambda: self.db_uebernehmen(leise=True))
                    self.db_felder.append(f)
                    tx += fw + 2
                    continue
                k = s.knopf(tx, ey + 14, tw, f"{d:+d}".replace("-", "−"), F.BTN_NORM, F.TEXT, 28, groesse=je(6, 8))
                k.geklickt.connect(lambda i=fi, dd=d: self.db_tippen(i, dd))
                self.db_taster.append((fi, d, k))
                tx += tw + 2
        self.db_play = s.knopf(CX + CW - pw, ey + 14, pw, ue("▶ Angekreuzte senden"), F.BTN_START, F.WEISS, 28,
                               groesse=je(8, 10))
        self.db_play.geklickt.connect(self.db_play_klick)
        db_labels.append(s.label(lx, ey - 2, lw + pw, ue("WIE OFT")))
        self.db_loop = Feld(s, lx - s.OX, ey + 14, lw, 28, groesse=je(8, 10), nur_zahlen=True)
        self.db_loop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.db_loop.setStyleSheet(DB_FELD_STIL)
        self.db_loop.setText("1")
        self.db_loop.setToolTip(ue("So oft hintereinander senden (1–100)"))
        self.db_loop.returnPressed.connect(self.db_play_klick)
        self.db_loop.textChanged.connect(lambda _t: self.aktualisieren())
        # Untere Zeile: Schritte bearbeiten + Fortschritt + farbige Statuszeile
        bx, bh = CX, 38
        self.db_struktur_k = {}
        for op, text, bw in (("neu", "＋ Schritt", je(92, 150)), ("weg", "Löschen", je(76, 120)),
                             ("hoch", "▲", je(36, 56)), ("runter", "▼", je(36, 56))):
            k = s.knopf(bx, uy, bw, ue(text), F.BTN_NORM, F.TEXT, bh, groesse=je(9, 10))
            k.geklickt.connect(lambda o=op: self.db_struktur(o))
            self.db_struktur_k[op] = k
            bx += bw + 8
        sx = bx + 4
        self.db_status_bg = s.text(sx, uy, CX + CW - sx, bh, "", bg=F.BG2)
        self.db_fort_w = je(110, 260)
        self.db_fort = SchrittBalken(s, sx + 14 - s.OX, uy + bh // 2 - 6, self.db_fort_w, 12)
        self.db_fort.hide()
        self.db_status_x = (sx, CX + CW - sx)
        self.db_status = s.text(sx, uy, CX + CW - sx, bh, "", groesse=je(9, 10), gewicht=600,
                                fg=F.GEDIMMT, bg=F.BG2, mitte=True, kuerzen=True)
        self.db_test_uhr = QTimer(self)                      # Fortschritt flüssig, auch in langen Pausen
        self.db_test_uhr.setInterval(30)
        self.db_test_uhr.timeout.connect(self.aktualisieren)
        self.db_bearbeiten = (self.db_felder + db_labels + [k for _i, _d, k in self.db_taster] +
                              [self.db_loop, self.db_play, self.db_taste_box, self.db_taste_pfeil, self.db_status,
                               self.db_status_bg] + list(self.db_struktur_k.values()))
        self._debug_uebersicht(s, ky - 6)

    # Abschnitte je Reiter: (Titel, Satz, Untertitel, [(id, Name)]). Wo GTAs FPS feststehen, ist der Satz fest.
    def db_gruppen(self) -> list:
        """Untergruppen der Liste: (Überschrift, Satz, Zusatz, [(id, Name)])."""
        if self.db_bereich == "allgemein":
            def schritte(richtung, umstellen):
                return [("fenster.sys_aktivieren", "vor"), ("fenster.sys_fokus", "vor"), ("fenster.sys_ankommen", "vor")] + (
                        [("fenster.sys_schieben", "vor")] if richtung == "raus" else []) + [
                        ("fenster.anfang", "1. Menü öffnen bis Bildschirmtyp"),
                        ("fenster." + richtung, "2. " + umstellen),
                        ("fenster.warnung", "3. Leertaste → warten bis Hinweis „Verbindungsabbrüche“ (dann Enter)"),
                        ("fenster.sys_takt", "nach"), ("fenster.sys_limit", "nach"),
                        ("fenster.nach_umstellen", "4. GTA hat umgestellt → warten bis „Einstellungen beibehalten?“"),
                        ("fenster.sys_zurueck", "nach"),
                        ("fenster.behalten", "5. Beibehalten und raus aus dem Menü"),
                        ("fenster.verwerfen", "Nur falls GTA nicht umstellt: raus aus dem Menü")]
            return [("Ins Fenster 1024×768", timings.FENSTER_SATZ["rein"], "startet im randlosen Vollbild mit 120 FPS",
                     schritte("rein", "Fenstermodus, kleinste Auflösung, FPS 120 → 60")),
                    ("Zurück ins Vollbild", timings.FENSTER_SATZ["raus"], "startet im Fenster mit 60 FPS",
                     schritte("raus", "Randloses Vollbild, FPS 60 → 120"))]
        if self.db_bereich == "cashflow":
            z = self.db_satz
            return [("Vorbereitung", z, "GTA nach vorne holen, offene Menüs schließen",
                     [("cashflow.sys_aktivieren", "vor"), ("cashflow.sys_fokus", "vor"),
                      ("cashflow.fokus", "Warten nach dem Holen von GTA"),
                      ("cashflow.fokus_minimiert", "… zusätzlich, wenn GTA minimiert war"),
                      ("cashflow.anfang", "Offene Menüs schließen")]),
                    ("Personal bestellen", z, "jeder Run: Hangar, Lagerhaus 1–5, Kautionsbüro",
                     [("cashflow.run", "Handy → Vinewood-Club-App → Personal"), ("cashflow.sys_navi", "nach"),
                      ("cashflow.sys_belegt", "nach"), ("cashflow.sys_pruef", "nach"), ("cashflow.sys_nochmal", "nach"),
                      ("cashflow.sys_fertig", "nach")]),
                    ("Safes leeren", z, "jeder 5. Run: 7 Safes",
                     [("cashflow.safes", "Handy → Vinewood-Club-App → Safes"),
                      ("cashflow.sys_lesen", "nach"), ("cashflow.sys_leer", "nach"), ("cashflow.sys_pruef", "nach"),
                      ("cashflow.sys_nochmal", "nach"), ("cashflow.sys_fertig", "nach")]),
                    ("Anti-AFK", z, "zwischen den Runs alle 45–75 s",
                     [("cashflow.sys_aktivieren", "vor"), ("cashflow.sys_fokus", "vor"),
                      ("cashflow.afk_rein", "Warten nach dem Holen von GTA"),
                      ("cashflow.afk", "Menüs zu, vor und zurück laufen")])]
        if self.db_bereich == "autos":
            z = self.db_satz
            return [("Anruf beim Mechaniker", z, "Zeiten vor dem Scannen und jedem Anfordern",
                     [("autos.sys_aktivieren", "vor"), ("autos.sys_fokus", "vor"),
                      ("autos.fokus", "Warten nach dem Holen von GTA"),
                      ("autos.anfang", "Offene Menüs schließen"), ("autos.handy", "Handy auf, zu den Kontakten"),
                      ("autos.kontakt", "Hoch bis zum Mechaniker (Anzahl auch auf der Seite Autos)"),
                      ("autos.anrufen", "Anrufen"), ("autos.sys_anruf", "nach"), ("autos.sys_takt", "nach")]),
                    ("Menü bedienen", z, "Zeiten im Mechaniker-Menü – Runter prüft der Hub per Texterkennung",
                     [("autos.interaktion", "Fahrzeugstandorte öffnen (Scan)"), ("autos.s_runter", "Eine Zeile runter (Scan)"),
                      ("autos.s_hoch", "Eine Zeile hoch (Scan, Listen über 10)"),
                      ("autos.runter", "Eine Zeile runter (Mechaniker)"), ("autos.sys_tipp", "nach"), ("autos.sys_navi", "nach"),
                      ("autos.hoch", "Eine Zeile hoch (kürzerer Weg beim Anfordern)"),
                      ("autos.vor_enter", "Nach Runter bis Enter"),
                      ("autos.waehlen", "Garage / Auto wählen"), ("autos.sys_menue", "nach"), ("autos.sys_ruhe", "nach"),
                      ("autos.zurueck", "Zurück zur Garagenliste"), ("autos.schliessen", "Menü schließen")])]
        if self.db_bereich.startswith("makros:"):          # Reiter aus timings.MAKRO_REITER
            n = {e[0]: e[1] for e in timings.BEREICHE["makros"]}
            for key, _name, gruppen in timings.MAKRO_REITER:
                if "makros:" + key == self.db_bereich:
                    return [(titel, timings.MAKRO_SATZ, zusatz,
                             [e for i in ids for e in ([("makro.sys_aktivieren", "vor")] if i != "makro.m3" else []) + [(i, n[i])]])
                            for titel, zusatz, ids in gruppen]
        return []

    def db_satz_fest(self) -> str:
        """"" = Satz frei wählbar (Cashflow), sonst warum er feststeht."""
        if self.db_bereich == "allgemein":
            return ue("Fester Satz: ins Fenster 120 FPS, zurück 60 FPS")
        if self.db_bereich.startswith("makros:"):
            return ue("Makros laufen immer mit deinen 120 FPS – du spielst dabei selbst")
        if self.db_bereich == "arena":
            return ue("Arena War läuft mit eigenen 30 FPS (Bilderkennung)")
        return ""

    def db_satz_wechsel(self, satz: str) -> None:
        if self.db_satz_fest():
            self.db_meldung(self.db_satz_fest(), "info", 2500)
            return
        self.db_satz = satz
        self.db_fuellen()

    def db_menue(self) -> None:
        """Dropdown „Tastenfolgen“ unter dem Feld öffnen – ein zweiter Klick aufs Feld schließt es."""
        self.db_zur_uebersicht()                  # 1.1.0: statt Dropdown zurück zu den Kacheln

    def db_menue_bauen(self) -> QMenu:
        """Gruppen als Überschrift, darunter die Listen."""
        m = QMenu(self)
        m.setMinimumWidth(self.db_box.width())
        auswahl = self.db_reiter_liste()
        for gruppe, liste in auswahl:
            kopf = m.addAction(ue(gruppe).upper())
            kopf.setEnabled(False)
            for key, name in liste:
                zeichen = "●" if key == self.db_bereich else "   "
                m.addAction(f"{zeichen}   {ue(name)}").triggered.connect(
                    lambda _=False, k=key: self.db_bereich_wechsel(k))
            if gruppe != auswahl[-1][0]:
                m.addSeparator()
        return m

    def db_bereich_wechsel(self, bereich: str) -> None:
        self.db_bereich = bereich
        self.db_fuellen()

    def db_fuellen(self, halten: tuple = None) -> None:
        """Liste neu aufbauen. halten = (id, Index, Satz) -> diese Zeile wieder auswählen.
        Zeilen: Abschnitt (farbiger Balken), Abstand, Kopf einer Folge, Schritt, Einzelwert."""
        from PySide6.QtGui import QBrush, QColor
        arena = self.db_bereich == "arena"
        self.db_liste.setVisible(not arena)
        self.db_arena.setVisible(arena)
        zeilen, self.db_zeilen = [], []          # db_zeilen: (Art, id, Index, Satz)

        self.db_eltern = []                      # je Zeile: Zeile der Folge, an der sie hängt (oder None)

        def zeile(art, werte, id_="", idx=None, satz="", eltern=None):
            zeilen.append(werte)
            self.db_zeilen.append((art, id_, idx, satz))
            self.db_eltern.append(eltern)

        def system(id_, satz, eltern):
            mark = "  ✎" if timings.geaendert(id_, satz) else ""
            zeile("system", ("⚙  " + self.db_name(id_) + mark, "", ue("System"), "", "", timings.holen(id_, satz)),
                  id_, None, satz, eltern)

        self.db_summen = {}                       # Zeile des blauen Balkens -> Gesamtzeit in ms
        self.db_gruppen_text = {}                 # Zeile des blauen Balkens -> (Titel, Zusatz)
        for gi, (titel, satz, unter, eintraege) in enumerate(self.db_gruppen()):
            if titel:
                if gi:
                    zeile("gabstand", ("",) * 6)
                zeile("gruppe", (ue(titel), "", "", "", "", ""), titel, None, satz)
                self.db_gruppen_text[len(zeilen) - 1] = (ue(titel), ue(unter))
                self.db_summen[len(zeilen) - 1] = sum(
                    (lambda w: w if isinstance(w, int) else timings.dauer(w))(timings.holen(i, satz))
                    for i, _n in eintraege if i not in DB_OHNE_SUMME)
            # Systemzeiten (türkis, fest) hängen im Baum an der Folge, zu der sie gehören:
            # „vor“ = erstes Kind des nächsten Eintrags, „nach“ = letztes Kind des vorigen
            vorher, kopf_zeile, erster = [], None, True
            for id_, name in eintraege:
                if timings.ist_system(id_):
                    if name == "nach" and kopf_zeile is not None:
                        system(id_, satz, kopf_zeile)
                    else:
                        vorher.append(id_)
                    continue
                w = timings.holen(id_, satz)
                mark = "  ✎" if timings.geaendert(id_, satz) else ""
                if not erster or titel:
                    zeile("abstand", ("",) * 6)
                erster = False
                kopf_zeile = len(zeilen)
                if isinstance(w, int):
                    zeile("wert", (ue(name) + mark, "", ue("warten"), "", "", w), id_, None, satz)
                else:
                    zeile("kopf", (ue(name) + mark, "", ue("{1} Schritt", len(w)) if len(w) == 1 else ue("{1} Schritte", len(w)), "", "",
                                   f"≈ {timings.dauer(w) / 1000:.1f} s"), id_, None, satz)
                for sid in vorher:
                    system(sid, satz, kopf_zeile)
                vorher = []
                if isinstance(w, list):
                    for i, (taste, n, h, pz) in enumerate(w, 1):
                        zeile("schritt", ("", i, tname(taste) if taste else ue("warten"), n if taste else "",
                                          h if taste else "", pz), id_, i - 1, satz, kopf_zeile)
        self.db_liste.blockSignals(True)            # Kästchen setzen ist keine Änderung durch dich
        self.db_liste.fuellen(zeilen)
        fett = self.db_liste.font()
        fett.setBold(True)
        farben = {"gruppe": (F.BLAU_BG, F.BLAU_HELL), "kopf": (F.AKTIV, F.TEXT), "wert": (F.AKTIV, F.TEXT)}
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            it = self.db_liste.topLevelItem(i)
            if art in ("abstand", "gabstand"):
                it.setFlags(Qt.ItemFlag.NoItemFlags)
                for c in range(6):
                    it.setSizeHint(c, QSize(0, 14 if art == "gabstand" else 8))
            elif art == "system":                  # Systemzeit: türkis, wählbar und änderbar (nur die Zeit)
                it.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
                it.setToolTip(0, ue(timings.SYSTEM_INFO.get(id_, "")))
                for c in range(6):
                    it.setBackground(c, QBrush(QColor("#" + F.TUERKIS_BG)))
                    it.setForeground(c, QBrush(QColor("#" + F.TUERKIS)))
                it.setFont(2, fett)
                if timings.geaendert(id_, satz):
                    it.setForeground(0, QBrush(QColor("#" + F.VIOLETT_HELL)))
                if self.db_eltern[i] is not None:  # hängt an einer Folge: Text hinter die Führungslinie
                    it.setData(0, DB_EINRUECKEN, True)
            elif art == "schritt":                 # Schritt: Kästchen neben der Nummer, einzeln testbar
                it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                warten = not timings.holen(id_, satz)[idx][0]
                farbe = QBrush(QColor("#" + (F.ORANGE if warten else F.BLAU)))
                it.setForeground(1, QBrush(QColor("#" + F.LEISE)))
                it.setForeground(2, farbe)
                it.setFont(2, fett)
                if warten:                         # Warten: orange und ganz leicht hinterlegt
                    for c in range(6):
                        it.setBackground(c, QBrush(QColor("#" + F.BG2)))
                    it.setForeground(5, farbe)
            elif art in farben:
                bg, fg = farben[art]
                for c in range(6):
                    it.setBackground(c, QBrush(QColor("#" + bg)))
                    it.setForeground(c, QBrush(QColor("#" + fg)))
                    it.setFont(c, fett)
                if art == "gruppe":
                    it.setFlags(Qt.ItemFlag.NoItemFlags)
                    it.setFirstColumnSpanned(True)
                    it.setData(0, DB_SUMME, f"≈ {self.db_summen.get(i, 0) / 1000:.1f} s")
                    it.setData(0, DB_GRUPPE, self.db_gruppen_text.get(i))
                    for c in range(6):
                        it.setSizeHint(c, QSize(0, je(30, 38)))
                else:                              # Folge (= alle Schritte) / Wartezeit: ankreuzen zum Testen
                    it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                    it.setData(0, DB_KOPF, art)
                    for c in range(6):
                        it.setSizeHint(c, QSize(0, je(25, 30)))
                    it.setForeground(2, QBrush(QColor("#" + (F.ORANGE if art == "wert" else F.LEISE))))
                    if art == "wert":
                        it.setForeground(5, QBrush(QColor("#" + F.ORANGE)))
                    if timings.geaendert(id_, satz):          # von dir geändert: Name violett
                        it.setForeground(0, QBrush(QColor("#" + F.VIOLETT_HELL)))
            if art in ("gruppe", "kopf", "wert"):
                it.setData(0, Qt.ItemDataRole.UserRole, it.text(0))      # Text ohne ▾/▸
        if halten:                                 # die Zeile, die wieder gewählt wird, nicht eingeklappt lassen
            vorher = set(self.db_offen)
            self.db_offen.add(("k", halten[0], halten[2]))
            for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
                if (id_, idx, satz) == halten:
                    gk = self.db_gruppe_von(i)
                    if gk:
                        self.db_offen.add(gk)
            if self.db_offen != vorher:
                self.db_offen_speichern()
        self.db_klappen_anzeigen()
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            if halten and (id_, idx, satz) == halten:
                self.db_liste.setCurrentItem(self.db_liste.topLevelItem(i))
        self.db_liste.blockSignals(False)
        self.db_haken_anzeigen()
        if not halten:
            self.db_liste.scrollToTop()
            for f in self.db_felder:
                f.clear()
            self.db_feld_ziel = None
        self.aktualisieren()

    def db_gruppe_von(self, zeile: int):
        """Schlüssel des blauen Balkens, unter dem die Zeile steht (oder None)."""
        for j in range(zeile, -1, -1):
            art, titel, _i, satz = self.db_zeilen[j]
            if art == "gruppe":
                return ("g", self.db_bereich, titel)
        return None

    def db_klappen_anzeigen(self) -> None:
        """Eingeklappte Gruppen/Folgen und (Kästchen) Systemzeiten ausblenden, ▾/▸ nur wo es sichtbare
        Kinder gibt, Führungslinie passend zu dem, was zu sehen ist."""
        sys_an = self.db_system_an
        kinder = {}
        for i, e in enumerate(self.db_eltern):
            if e is not None and (sys_an or self.db_zeilen[i][0] != "system"):
                kinder.setdefault(e, []).append(i)
        self.db_kinder = kinder
        gruppe_zu = False
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            it = self.db_liste.topLevelItem(i)
            if art == "gruppe":
                gruppe_zu = ("g", self.db_bereich, id_) not in self.db_offen
                it.setText(0, ("▸  " if gruppe_zu else "▾  ") + it.data(0, Qt.ItemDataRole.UserRole))
                it.setData(0, DB_ZU, gruppe_zu)
                it.setHidden(False)
                continue
            if art == "gabstand":
                it.setHidden(False)
                continue
            zu = ("k", id_, satz) not in self.db_offen
            if art in ("kopf", "wert"):
                basis = it.data(0, Qt.ItemDataRole.UserRole)
                it.setText(0, (("▸  " if zu else "▾  ") + basis) if i in kinder else basis)
            e = self.db_eltern[i]
            eltern_zu = e is not None and ("k", self.db_zeilen[e][1], self.db_zeilen[e][3]) not in self.db_offen
            versteckt = gruppe_zu or eltern_zu or (art == "system" and not sys_an)
            it.setHidden(versteckt)
            if versteckt and it.isSelected():
                self.db_liste.clearSelection()
            baum = None
            if not versteckt and e is not None:
                baum = "ende" if kinder[e][-1] == i else "mitte"
            elif not versteckt and i in kinder and not zu:
                baum = "start"
            it.setData(0, DB_BAUM, baum)
            it.setData(0, DB_BAUM_FARBE, "#22D3EE" if art == "system" else None)

    def db_system_klick(self) -> None:
        self.db_system_an = not self.db_system_an
        pfade.daten_anlegen()
        ini.schreiben(pfade.daten("hub.ini"), "Debug", "Systemzeiten", "1" if self.db_system_an else "0")
        self.db_liste.blockSignals(True)
        self.db_klappen_anzeigen()
        self.db_liste.blockSignals(False)
        self.aktualisieren()

    def db_klick(self, zeile: int, dx: int, doppel: bool) -> bool:
        """Klick in der Liste -> True, wenn er nur auf-/zugeklappt hat (dann nicht weiterreichen)."""
        if not 0 <= zeile < len(self.db_zeilen):
            return False
        art, id_, _idx, satz = self.db_zeilen[zeile]
        if art == "gruppe":
            schluessel = ("g", self.db_bereich, id_)
        elif art in ("kopf", "wert") and zeile in self.db_kinder and (doppel or DB_PFEIL_X[0] <= dx <= DB_PFEIL_X[1]):
            schluessel = ("k", id_, satz)
        else:
            return False
        self.db_offen ^= {schluessel}
        self.db_offen_speichern()
        self.db_liste.blockSignals(True)
        self.db_klappen_anzeigen()
        self.db_liste.blockSignals(False)
        self.aktualisieren()
        return True

    @staticmethod
    def db_offen_laden() -> set:
        import json
        try:
            return {tuple(k) for k in json.loads(ini.lesen(pfade.daten("hub.ini"), "Debug", "Offen", "[]") or "[]")
                    if isinstance(k, list) and len(k) == 3}
        except (ValueError, TypeError):
            return set()

    def db_offen_speichern(self) -> None:
        import json
        pfade.daten_anlegen()
        ini.schreiben(pfade.daten("hub.ini"), "Debug", "Offen", json.dumps(sorted(self.db_offen)))

    def db_alle_zu(self) -> bool:
        """Sind alle blauen Balken der aktuellen Ansicht zu?"""
        g = [("g", self.db_bereich, z[1]) for z in getattr(self, "db_zeilen", []) if z[0] == "gruppe"]
        return bool(g) and all(k not in self.db_offen for k in g)

    def db_alle_klick(self) -> None:
        """Alles zu (Balken + Folgen, nur die Balken bleiben) bzw. alles wieder auf."""
        hier = {("g", self.db_bereich, z[1]) for z in self.db_zeilen if z[0] == "gruppe"}
        hier |= {("k", self.db_zeilen[i][1], self.db_zeilen[i][3]) for i in self.db_kinder}
        if self.db_alle_zu():
            self.db_offen |= hier
        else:
            self.db_offen -= hier
            self.db_liste.clearSelection()
        self.db_offen_speichern()
        self.db_liste.blockSignals(True)
        self.db_klappen_anzeigen()
        self.db_liste.blockSignals(False)
        self.db_liste.scrollToTop()
        self.aktualisieren()

    def db_gewaehlt(self):
        """-> (Art, id, Index, Satz) der gewählten Zeile oder None"""
        it = self.db_liste.currentItem()
        if not it or not it.isSelected():
            return None
        i = self.db_liste.indexOfTopLevelItem(it)
        g = self.db_zeilen[i] if 0 <= i < len(self.db_zeilen) else None
        return g if g and g[0] in ("kopf", "schritt", "wert", "system") else None

    def db_name(self, id_: str) -> str:
        if timings.ist_system(id_):                    # Systemzeit: ein Wort (Aktivieren, Fokus, Prüftakt …)
            return ue(timings._EINTRAG[id_][1])
        for _t, _s, _u, eintraege in self.db_gruppen():
            for i, n in eintraege:
                if i == id_:
                    return ue(n)
        return id_

    def db_meldung(self, text: str, art: str = "info", ms: int = 4000) -> None:
        """Farbige Meldung in der Statuszeile unten (statt Hinweis am Mauszeiger)."""
        self.db_msg = (text, art, zeit.jetzt() + ms)
        QTimer.singleShot(ms + 50, self.aktualisieren)
        self.aktualisieren()

    def db_auswahl(self) -> None:
        g = self.db_gewaehlt()
        if self.db_feld_ziel and self.db_feld_ziel != g:   # noch nicht übernommene Eingabe nicht verlieren
            self.db_uebernehmen(leise=True, danach=g[1:] if g else None)
            g = self.db_gewaehlt()
        for f in self.db_felder:
            f.clear()
        self.db_feld_ziel = g if g and g[0] != "kopf" else None
        if g and g[0] != "kopf":
            art, id_, idx, satz = g
            w = timings.holen(id_, satz)
            if art in ("wert", "system"):
                self.db_felder[2].setText(str(w))
            else:
                taste, n, h, pz = w[idx]
                if taste:
                    self.db_felder[0].setText(str(n))
                    self.db_felder[1].setText(str(h))
                self.db_felder[2].setText(str(pz))
        self.aktualisieren()

    def db_tippen(self, feld: int, d: int) -> None:
        """Taster −10/−1/+1/+10: Wert im Feld ändern und sofort übernehmen."""
        f = self.db_felder[feld]
        if not f.isEnabled():
            self.db_meldung(ue("Erst oben einen Schritt anklicken") if not self.db_gewaehlt()
                            else ue("Das gibt es bei diesem Schritt nicht"), "warn")
            return
        try:
            v = int(f.text() or 0)
        except ValueError:
            v = 0
        v = max(1 if feld == 0 else 0, min(50 if feld == 0 else 120000, v + d))
        f.setText(str(v))
        self.db_uebernehmen(leise=True)

    def db_uebernehmen(self, leise: bool = False, danach: tuple = None) -> None:
        """Werte aus den Feldern in die Zeile db_feld_ziel schreiben (nur wenn geändert)."""
        g = self.db_feld_ziel
        if not g:
            if not leise:
                self.db_meldung(ue("Erst oben einen Schritt anklicken"), "warn")
            return
        art, id_, idx, satz = g
        try:
            werte = [int(f.text()) if f.text().strip() else None for f in self.db_felder]
        except ValueError:
            self.db_meldung(ue("Nur ganze Zahlen (Millisekunden)"), "fehler")
            return
        if werte[2] is None or any(v is not None and v > 120000 for v in werte):
            self.db_meldung(ue("Pause fehlt oder ist zu groß (höchstens 120000 ms)"), "fehler")
            return
        w = timings.holen(id_, satz)
        if art in ("wert", "system"):
            if werte[2] == w:
                return
            timings.setzen(id_, satz, werte[2])
            neu_text = f"{werte[2]} ms"
        else:
            taste, n, h, pz = w[idx]
            anzahl = werte[0] if (taste and werte[0]) else n
            halten = werte[1] if (taste and werte[1] is not None) else h
            if anzahl > 50:
                self.db_meldung(ue("Höchstens 50 Mal"), "fehler")
                return
            if [anzahl, halten, werte[2]] == [n, h, pz]:
                return
            timings.schritt_setzen(id_, satz, idx, anzahl, halten, werte[2])
            neu_text = ue("Schritt {1}", idx + 1)
        protokoll(f"Debug: Timing {id_} ({satz} FPS) geändert")
        if not leise:
            self.db_meldung(ue("Gespeichert: {1} – gilt ab dem nächsten Ablauf", neu_text), "ok", 2500)
        self.db_fuellen(halten=danach or (id_, idx, satz))

    def db_tasten_menue(self) -> None:
        """Taste des gewählten Schritts wählen (oder „warten“)."""
        g = self.db_gewaehlt()
        if not g or g[0] != "schritt":
            self.db_meldung(ue("Erst oben einen Schritt anklicken"), "warn")
            return
        if dropdown_zu_gerade("taste"):
            return
        jetzt = timings.holen(g[1], g[3])[g[2]][0]
        m = QMenu(self)
        m.setMinimumWidth(self.db_taste_box.width())
        m.addAction(("●   " if not jetzt else "     ") + ue("warten")).triggered.connect(
            lambda: self.db_taste_setzen(""))
        m.addSeparator()
        for gruppe, namen in timings.TASTEN_GRUPPEN:
            u = m.addMenu(("●  " if jetzt in namen else "    ") + ue(gruppe))
            for n in namen:
                u.addAction(("●   " if n == jetzt else "     ") + tname(n)).triggered.connect(
                    lambda _=False, t=n: self.db_taste_setzen(t))
        dropdown_zeigen("taste", m, self.db_taste_box)

    def db_taste_setzen(self, name: str) -> None:
        g = self.db_gewaehlt()
        if not g or g[0] != "schritt":
            return
        _art, id_, idx, satz = g
        f = timings.holen(id_, satz)
        alt = f[idx]
        if name:
            f[idx] = [name, alt[1] if alt[0] else 1, alt[2] if alt[0] else 65, alt[3]]
        else:
            f[idx] = ["", 1, 0, alt[3]]
        timings.setzen(id_, satz, f)
        protokoll(f"Debug: {id_} ({satz} FPS) Schritt {idx + 1}: Taste {alt[0] or 'warten'} -> {name or 'warten'}")
        self.db_feld_ziel = None
        self.db_fuellen(halten=(id_, idx, satz))
        self.db_auswahl()
        self.db_meldung(ue("Schritt {1} ist jetzt: {2}", idx + 1, tname(name) if name else ue("warten")), "ok", 2500)

    def db_struktur(self, op: str) -> None:
        """＋ Schritt (unter dem gewählten / ans Ende der Folge), Löschen, ▲, ▼."""
        g = self.db_gewaehlt()
        if not g or g[0] not in ("schritt", "kopf") or (g[0] == "kopf" and op != "neu"):
            self.db_meldung(ue("Erst oben einen Schritt anklicken") if op != "neu"
                            else ue("Erst oben eine Folge oder einen Schritt anklicken"), "warn")
            return
        art, id_, idx, satz = g
        f = timings.holen(id_, satz)
        alt_haken = {k[2] for k in self.db_haken if k[0] == id_ and k[1] == satz and k[2] is not None}
        self.db_haken -= {(id_, satz, i) for i in alt_haken}
        if op == "neu":
            pos = idx + 1 if art == "schritt" else len(f)
            vorlage = f[idx] if art == "schritt" else (f[-1] if f else ["Enter", 1, 65, 420])
            f.insert(pos, list(vorlage))
            neu_haken = {i + 1 if i >= pos else i for i in alt_haken}
            sel, text = pos, ue("Schritt {1} eingefügt – Taste unten links wählen", pos + 1)
        elif op == "weg":
            del f[idx]
            neu_haken = {i - 1 if i > idx else i for i in alt_haken if i != idx}
            sel = min(idx, len(f) - 1) if f else None
            text = ue("Schritt {1} gelöscht", idx + 1)
        else:
            j = idx - 1 if op == "hoch" else idx + 1
            if not 0 <= j < len(f):
                self.db_meldung(ue("Geht nicht weiter"), "warn", 1500)
                self.db_haken |= {(id_, satz, i) for i in alt_haken}
                return
            f[idx], f[j] = f[j], f[idx]
            neu_haken = {j if i == idx else idx if i == j else i for i in alt_haken}
            sel, text = j, ue("Schritt verschoben: {1} → {2}", idx + 1, j + 1)
        self.db_haken |= {(id_, satz, i) for i in neu_haken}
        timings.setzen(id_, satz, f)
        protokoll(f"Debug: {id_} ({satz} FPS) {op} Schritt {idx + 1 if idx is not None else len(f)}")
        self.db_feld_ziel = None
        self.db_fuellen(halten=(id_, sel, satz))
        self.db_auswahl()
        self.db_meldung(text, "ok", 3000)

    def db_kontext(self, pos) -> None:
        """Rechtsklick auf eine Folge: auf Standard zurücksetzen."""
        it = self.db_liste.itemAt(pos)
        i = self.db_liste.indexOfTopLevelItem(it) if it else -1
        if not 0 <= i < len(self.db_zeilen) or self.db_zeilen[i][0] not in ("kopf", "schritt", "wert", "system"):
            return
        _art, id_, _idx, satz = self.db_zeilen[i]
        m = QMenu(self)
        a = m.addAction(ue("„{1}“ auf Standard zurücksetzen", self.db_name(id_)))
        a.setEnabled(timings.geaendert(id_, satz))
        a.triggered.connect(lambda: self.db_folge_zuruecksetzen(id_, satz))
        m.exec(self.db_liste.viewport().mapToGlobal(pos))

    def db_folge_zuruecksetzen(self, id_: str, satz: str) -> None:
        timings.zuruecksetzen(id_, satz)
        self.db_haken -= {k for k in self.db_haken if k[0] == id_ and k[1] == satz}
        protokoll(f"Debug: Timing {id_} ({satz} FPS) zurückgesetzt")
        self.db_feld_ziel = None
        self.db_fuellen(halten=(id_, None, satz))
        self.db_meldung(ue("„{1}“ ist wieder auf Standard", self.db_name(id_)), "ok", 3000)

    def db_schritte_von(self, id_: str, satz: str) -> list:
        w = timings.holen(id_, satz)
        return list(range(len(w))) if isinstance(w, list) else []

    def db_haken_anzeigen(self) -> None:
        """Kästchen aus db_haken setzen: Schritt = einzeln (Spalte #), Folge = alle / einige / keine Schritte."""
        from PySide6.QtGui import QBrush, QColor
        an, aus, halb = Qt.CheckState.Checked, Qt.CheckState.Unchecked, Qt.CheckState.PartiallyChecked
        gruen = QBrush(QColor("#" + DB_HAKEN_BG))
        self.db_liste.blockSignals(True)
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            it = self.db_liste.topLevelItem(i)
            if art == "schritt":
                ja = (id_, satz, idx) in self.db_haken
                it.setCheckState(1, an if ja else aus)
                warten = not timings.holen(id_, satz)[idx][0]
                grund = gruen if ja else (QBrush(QColor("#" + F.BG2)) if warten else QBrush())
            elif art == "wert":
                ja = (id_, satz, None) in self.db_haken
                it.setCheckState(0, an if ja else aus)
                grund = gruen if ja else QBrush(QColor("#" + F.AKTIV))
            elif art == "kopf":
                alle = self.db_schritte_von(id_, satz)
                n = sum(1 for j in alle if (id_, satz, j) in self.db_haken)
                it.setCheckState(0, an if alle and n == len(alle) else halb if n else aus)
                grund = gruen if alle and n == len(alle) else QBrush(QColor("#" + F.AKTIV))
            else:
                continue
            for c in range(6):                        # angekreuzt = grün hinterlegt
                it.setBackground(c, grund)
        self.db_liste.blockSignals(False)

    def db_haken_geaendert(self, it, spalte) -> None:
        i = self.db_liste.indexOfTopLevelItem(it)
        if not 0 <= i < len(self.db_zeilen):
            return
        art, id_, idx, satz = self.db_zeilen[i]
        if art == "schritt" and spalte == 1:
            schluessel = [(id_, satz, idx)]
            an = it.checkState(1) == Qt.CheckState.Checked
        elif art == "kopf" and spalte == 0:             # Folge an/aus = alle ihre Schritte
            schluessel = [(id_, satz, j) for j in self.db_schritte_von(id_, satz)]
            an = it.checkState(0) == Qt.CheckState.Checked
        elif art == "wert" and spalte == 0:
            schluessel = [(id_, satz, None)]
            an = it.checkState(0) == Qt.CheckState.Checked
        else:
            return
        for k in schluessel:
            (self.db_haken.add if an else self.db_haken.discard)(k)
        QTimer.singleShot(0, self.db_haken_anzeigen)    # Folge-Kästchen (alle/einige) nachziehen
        self.aktualisieren()

    def db_angekreuzt(self) -> list:
        """Angekreuztes in der Reihenfolge der Liste (nur diese Ansicht): [(id, Satz, [Schritt-Indizes] | None)]
        – None = Wartezeit (ein Wert)."""
        aus = []
        for art, id_, _i, satz in self.db_zeilen:
            if art == "wert" and (id_, satz, None) in self.db_haken:
                aus.append((id_, satz, None))
            elif art == "kopf":
                idx = [j for j in self.db_schritte_von(id_, satz) if (id_, satz, j) in self.db_haken]
                if idx:
                    aus.append((id_, satz, idx))
        return aus

    def db_play_klick(self) -> None:
        folgen = self.db_angekreuzt()
        if not folgen:
            self.db_meldung(ue("Erst Folgen oder Schritte ankreuzen"), "warn")
            return
        try:
            mal = max(1, min(100, int(self.db_loop.text() or 1)))
        except ValueError:
            mal = 1
        self.db_loop.setText(str(mal))
        fehler = self.hub.folgen_testen(folgen, mal)
        if fehler:
            self.db_meldung(fehler, "fehler")

    def _akt_debug(self) -> None:
        if not self.db_ue.isHidden():
            self._akt_db_kacheln()
            return
        fest = self.db_satz_fest()
        gruppen = self.db_gruppen()
        benutzt = {satz for _t, satz, _u, _e in gruppen}
        for satz, k in self.db_satz_k.items():
            if fest:                                  # fester Satz: der benutzte hell, der andere grau
                an = satz in benutzt and self.db_bereich.startswith("makros:")
                k.farbe(F.TEXT if an else F.AUS, F.BTN_NORM if an else F.BG2)
            else:
                an = satz == self.db_satz
                k.farbe(F.TEXT if an else F.LEISE, F.BTN_NORM if an else F.BG2)
        g, n = self.db_reiter_name(self.db_bereich)
        self.db_wahl.setzen(f"{ue(g)}  ›  {ue(n)}")
        an = self.db_system_an
        self.db_system_k.setzen(("☑  " if an else "☐  ") + ue("Systemzeiten"))
        self.db_system_k.farbe(F.TUERKIS if an else F.LEISE, F.TUERKIS_BG if an else F.BG2)
        self.db_system_k.setVisible(self.db_bereich != "arena")
        zu = self.db_alle_zu()
        self.db_alle_k.setzen(("▾  " + ue("Alle auf")) if zu else ("▸  " + ue("Alle zu")))
        self.db_alle_k.farbe(F.BLAU_HELL, F.BLAU_BG)
        self.db_alle_k.setVisible(self.db_bereich != "arena")
        if fest:
            t = fest
        else:                                    # Cashflow: zum gewählten Satz sagen, ob er gerade gilt
            if gta.gta_da():
                jetzt = timings.fps_jetzt()
                wo = ue("GTA läuft mit {1} FPS", jetzt)
                t = (ue("{1}-FPS-Satz – wird gerade benutzt ({2})", self.db_satz, wo) if self.db_satz == jetzt
                     else ue("{1}-FPS-Satz – gerade nicht benutzt ({2})", self.db_satz, wo))
            else:                                # zu: startet der Hub GTA, läuft es mit 60 (selbst: deine FPS)
                t = ue("{1}-FPS-Satz – gilt, wenn GTA mit {1} FPS läuft (startet der Hub GTA: 60 FPS)", self.db_satz)
        self.db_info.setzen(t)
        self.db_info.setVisible(self.db_info_zeigen)
        for k in self.db_satz_k.values():
            k.setToolTip("" if self.db_info_zeigen else t)
        g = self.db_gewaehlt() if not self.db_liste.isHidden() else None
        for w in self.db_bearbeiten:
            w.setVisible(self.db_bereich != "arena")
        kann = bool(g) and g[0] != "kopf"
        schritt = bool(g) and g[0] == "schritt"
        f_akt = timings.holen(g[1], g[3]) if schritt else []
        taste = schritt and bool(f_akt[g[2]][0])
        if schritt:                                   # Tasten-Feld: Taste des Schritts (blau) / warten (orange)
            self.db_taste_box.setzen(tname(f_akt[g[2]][0]) if taste else ue("warten"))
            self.db_taste_box.farbe(F.BLAU if taste else F.ORANGE, F.BG2)
        elif g and g[0] == "system":                  # Systemzeit: nur die Zeit ist änderbar
            self.db_taste_box.setzen(ue("System"))
            self.db_taste_box.farbe(F.TUERKIS, F.BG2)
        else:
            self.db_taste_box.setzen("–")
            self.db_taste_box.farbe(F.AUS, F.BG2)
        for op, k in self.db_struktur_k.items():
            geht = (schritt or (op == "neu" and bool(g) and g[0] == "kopf")) and not (
                op == "hoch" and schritt and g[2] == 0) and not (op == "runter" and schritt and g[2] == len(f_akt) - 1)
            farbe = {"neu": (F.GRUEN, F.GRUEN_BG), "weg": (F.ROT, F.ROT_BG)}.get(op, (F.BLAU_HELL, F.BLAU_BG))
            k.farbe(farbe[0] if geht else F.AUS, farbe[1] if geht else F.BG2)
        for f in self.db_felder[:2]:
            f.setEnabled(taste)                       # nur echte Tasten haben Anzahl/Halten
        self.db_felder[2].setEnabled(kann)
        n = sum(len(x[2]) if x[2] is not None else 1 for x in self.db_angekreuzt())
        laeuft = self.hub.db_test_laeuft
        runde = self.hub.db_test_runde
        if je(True, False):                        # kleines Fenster: kurzer Text
            self.db_play.setzen((ue("■ {1} …", runde) if runde else ue("■ Läuft …")) if laeuft
                                else ue("▶ Senden ({1})", n))
        else:
            self.db_play.setzen((ue("■ {1} … (Esc 1 s)", runde) if runde else ue("■ Läuft … (Esc 1 s)")) if laeuft
                                else ue("▶ Angekreuzte senden ({1})", n))
        for fi, d, k in self.db_taster:           # − rot, + grün; grau, wo das Feld nicht geht
            geht = self.db_felder[fi].isEnabled()
            if not geht:                              # gesperrt: flach, kaum sichtbar
                k.farbe(F.BTN_NORM, F.BG)
            else:
                k.farbe(F.ROT if d < 0 else F.GRUEN, F.ROT_BG if d < 0 else F.GRUEN_BG)
        an = n and not laeuft
        self.db_play.farbe(F.WEISS if an else F.AUS, F.BTN_START if an else F.BG2)
        # Statuszeile: läuft gerade etwas > letzte Meldung > was ansteht
        if self.hub.db_test_ende:
            t, art = self.hub.db_test_ende
            self.hub.db_test_ende = None
            self.db_msg = (t, art, zeit.jetzt() + 5000)
            QTimer.singleShot(5050, self.aktualisieren)
        farben = {"ok": F.GRUEN, "info": F.BLAU, "warn": F.GELB, "fehler": F.ROT, "laeuft": F.GRUEN,
                  "system": F.TUERKIS, "": F.GEDIMMT}
        if laeuft and self.hub.db_test_jetzt and self.hub.db_test_jetzt[1] == "system":
            t = "▶ " + ue("System: GTA nach vorne holen") + "   " + ue("(Esc 1 s = abbrechen)")
            art = "system"
        elif laeuft and self.hub.db_test_jetzt:
            runde, id_, i, taste_n = self.hub.db_test_jetzt
            t = (f"▶ {runde}  ·  " if runde else "▶ ") + ue("{1} · Schritt {2}: {3}", self.db_name(id_), i + 1,
                                                           tname(taste_n) if taste_n else ue("warten"))
            t += "   " + ue("(Esc 1 s = abbrechen)")
            art = "laeuft"
        elif self.db_msg[0] and zeit.jetzt() < self.db_msg[2]:
            t, art = self.db_msg[0], self.db_msg[1]
        else:
            t, art = self.db_hinweis(g, f_akt, n), ""
        self.db_status.setzen("   " + t)
        self.db_status.farbe(farben.get(art, F.GEDIMMT), F.BG2)
        sx, sw = self.db_status_x                  # beim Senden: Ladebalken links, Text rechts daneben
        if laeuft:
            gesamt = max(1.0, self.hub.db_test_gesamt)
            self.db_fort.setzen((zeit.jetzt() - self.hub.db_test_start) / gesamt, self.hub.db_test_marken, gesamt,
                                self.hub.db_test_system)
            self.db_fort.setVisible(self.db_bereich != "arena")
            versatz = self.db_fort_w + 20
            self.db_status.setGeometry(int(sx - Seite.OX + versatz), self.db_status.y(), int(sw - versatz),
                                       self.db_status.height())
            if not self.db_test_uhr.isActive():
                self.db_test_uhr.start()
        else:
            self.db_fort.hide()
            self.db_status.setGeometry(int(sx - Seite.OX), self.db_status.y(), int(sw), self.db_status.height())
            self.db_test_uhr.stop()

    def db_hinweis(self, g, f_akt, n: int) -> str:
        """Was ansteht – grau in der Statuszeile, wenn gerade keine Meldung da ist."""
        if g and g[0] == "schritt":
            taste, anz, h, pz = f_akt[g[2]]
            if taste:
                return ue("Schritt {1}: {2} · {3}× · halten {4} ms · Pause {5} ms", g[2] + 1, tname(taste), anz, h, pz)
            return ue("Schritt {1}: warten {2} ms", g[2] + 1, pz)
        if g and g[0] == "wert":
            return ue("{1}: warten {2} ms", self.db_name(g[1]), timings.holen(g[1], g[3]))
        if g and g[0] == "system":
            return ue("System {1}: {2} ms – {3}", ue(self.db_name(g[1])), timings.holen(g[1], g[3]),
                      ue(timings.SYSTEM_INFO.get(g[1], "")))
        if g and g[0] == "kopf":
            return ue("{1} – Schritt anklicken zum Ändern, ＋ Schritt hängt einen an", self.db_name(g[1]))
        if n:
            try:
                mal = max(1, min(100, int(self.db_loop.text() or 1)))
            except ValueError:
                mal = 1
            ms = 0
            for id_, satz, auswahl in self.db_angekreuzt():
                w = timings.holen(id_, satz)
                ms += w if isinstance(w, int) else sum(st[1] * (st[2] + st[3]) for j, st in enumerate(w) if j in auswahl)
            return ue("Bereit: {1} angekreuzt · {2}× · ≈ {3} s", n, mal, f"{mal * ms / 1000:.1f}")
        return ue("Schritt anklicken = ändern  ·  Kästchen = testen")

    # --------------------------------------------------------------------------
    # SEITENWECHSEL + EINSTELLUNGEN
    # --------------------------------------------------------------------------
    def seite_zeigen(self, name: str) -> None:
        if name == "debug" and getattr(self, "seite", None) != "debug":
            self.db_ue.show()                            # 1.1.0: Debug beginnt immer mit der Übersicht
            self.db_ue.raise_()
        for k, w in self.seiten.items():
            w.setVisible(k == name)
        if name != getattr(self, "seite", None) and name in self.seiten:
            try:
                ini.schreiben(pfade.daten("hub.ini"), "Fenster", "Seite", name)
            except OSError:
                pass
        self.seite = name
        self.aw_sicht_key = ""
        self.stufen_sicht = None
        if name == "arena":
            self.arena_liste_fuellen()
        if name == "debug":
            self.db_fuellen()
        if name == "autos":
            self.au_baum_fuellen()
        if name == "einstellungen":
            self.es_tab_wechsel(self.es_tab)
        if name == "gtatasten":
            self.gt.zeigen()
        self.aktualisieren()

    def _update_text(self) -> tuple:
        st, v = update.stand, VERSION
        if st == "git":
            return ue("GTA Hub {1} · {2} ist da – dieser Ordner ist ein Git-Ordner: per git aktualisieren", v,
                      update.neueste), F.GEDIMMT
        if st == "neu":
            return ue("GTA Hub {1} · Neue Version {2} verfügbar", v, update.neueste), F.GELB
        if st == "laedt":
            return ue("GTA Hub {1} · Lade {2} …", v, update.neueste), F.TUERKIS
        if st == "fertig":
            return ue("{1} installiert – der Hub startet neu …", update.neueste), F.GRUEN
        if st == "fehler":
            return (ue("GTA Hub {1} · Update ging nicht: {2}", v, update.fehler) if update.fehler_bei == "laden" else
                    ue("GTA Hub {1} · Suche nach Updates ging nicht: {2}", v, update.fehler)), F.ROT
        if st == "aktuell":
            return ue("✓ GTA Hub {1} – aktuell", v), F.GRUEN
        return ue("GTA Hub {1}", v), F.GEDIMMT

    def _akt_sicherung(self) -> None:
        o, an = sicherung.ordner(), sicherung.an()
        if not o:
            v = sicherung.vorschlag()
            t, f = (ue("Noch kein Ordner – Vorschlag: {1}", v), F.GEDIMMT) if v else \
                (ue("Noch kein Ordner – „📁 Ordner“ wählen (z. B. Google Drive)"), F.GEDIMMT)
        elif sicherung.stand == "fehler":
            t, f = ue("✕ {1} – {2}", o, sicherung.fehler), F.ROT
        elif not an:
            t, f = ue("○ Aus – {1}", o), F.GEDIMMT
        elif sicherung.stand == "sichert":
            t, f = ue("⟳ Sichert … – {1}", o), F.TUERKIS
        elif sicherung.zuletzt:
            t, f = ue("✓ Gesichert {1} – {2}", time.strftime("%H:%M", time.localtime(sicherung.zuletzt)), o), F.GRUEN
        else:
            t, f = ue("● An – {1}", o), F.GRUEN
        self.es_sich_text.setzen(t)
        self.es_sich_text.farbe(f)
        self.es_sich_text.setToolTip(t)
        self.es_sich_an.setzen(ue("●  Sync an") if an else ue("○  Sync aus"))
        self.es_sich_an.farbe(F.TUERKIS if an else F.GEDIMMT, F.TUERKIS_BG if an else F.BG2)
        self.es_sich_zurueck.farbe(F.TEXT if o else F.AUS, F.BG2)

    def es_tab_wechsel(self, tab: str = "") -> None:
        """1.1.3: alles steht auf einer Seite – nur Liste und Monitore frisch füllen."""
        self.es_tab = "alle"
        if self.seite != "einstellungen":
            return
        self.aktualisieren()

    def arena_liste_fuellen(self) -> None:
        f = arenagrind.form
        zeilen = []
        for name, st in arenagrind.spieler_liste().items():
            als = "Helper" if name == f["h1_name"] else "Winner 2" if name == f["h2_name"] else ""
            zeilen.append((name, als, st))
        self.aw_liste.fuellen(zeilen)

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
            self._groesse_uhr.start()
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
    def aktualisieren(self) -> None:
        self.hub.platz_zurueck()
        punkte = {}
        for key in ("crew", "autos", "einstellungen", "debug", "cashflow", "arena", "antisave", "bot"):
            st = self.hub.modul_status(key)
            if st[2]:
                punkte.setdefault(self.NAV_ZU.get(key, key), st[1])
        self.navi.setzen(self.NAV_ZU.get(self.seite, self.seite), punkte)

        self._akt_konto_feld()
        {"crew": self._akt_crew, "skripte": self._akt_skripte, "cashflow": self._akt_cashflow, "makros": self._akt_makros, "arena": self._akt_arena,
         "autos": self._akt_autos,
         "antisave": self._akt_antisave, "bot": self._akt_bot, "konten": self._akt_konten,
         "einstellungen": self._akt_einstellungen, "erweiterungen": self._akt_erweiterungen,
         "gtatasten": self.gt.aktualisieren, "debug": self._akt_debug}[self.seite]()

        laeuft = gta.gta_da()
        self.gta_status.setzen(("●  " + ue("läuft")) if laeuft else ue("aus"))
        self.gta_status.farbe(F.GRUEN if laeuft else F.LEISE)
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
        stumm = gtaton.von_hand
        self.gta_ton.setzen("🔇" if stumm else "🔊")
        self.gta_ton.farbe(F.ROT if stumm else F.GEDIMMT, F.ROT_BG if stumm else F.BTN_NORM)
        self.gta_ton.setToolTip(ue("GTA ist stumm (nur GTA, im Windows-Lautstärkemixer) – klicken: Ton wieder an")
                                if stumm else ue("GTA stumm schalten – nur GTA, im Windows-Lautstärkemixer "
                                                 "(im Hintergrund ist GTA ohnehin stumm)"))
        self.chat_ton.stumm = still = not kanal.ton_an()
        self.chat_ton.farbe(F.ROT if still else F.GEDIMMT, F.ROT_BG if still else F.BTN_NORM)
        self.chat_ton.setToolTip(ue("Chat ist stumm (nur die Töne, Nachrichten kommen weiter) – klicken: Töne wieder an")
                                 if still else ue("Chat stumm schalten – nur die Chat-Töne, GTA bleibt laut"))
        self.chat_ton.update()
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
            geht = erweiterungen.bereit(was)
            an = geht and nacht.angehakt(wer, was)
            name = erweiterungen.NAMEN[was]
            feld.setzen(geht, an, ue("mit {1}", name) if geht else ue("Braucht {1}", name), ue("So geht's"))
        oben = winapi.ist_immer_oben(int(self.winId()))
        self.oben.farbe(F.TUERKIS if oben else F.GEDIMMT, F.TUERKIS_BG if oben else F.BG2)
        self.oben.setzen("📌  " + ue("Oben"))
        en = sprache.aktiv == "en"
        self.sprache_de.farbe(F.GEDIMMT if en else F.TUERKIS, F.BG2 if en else F.TUERKIS_BG)
        self.sprache_en.farbe(F.TUERKIS if en else F.GEDIMMT, F.TUERKIS_BG if en else F.BG2)
        sz = sicherung.zustand()
        self.cloud.setzen(sz or "")
        self.cloud.setToolTip({"ok": ue("Alle Einstellungen liegen aktuell im Drive"),
                               "offen": ue("Änderungen noch nicht im Drive – wird gleich gesichert"),
                               "sichert": ue("Sichert gerade in den Drive-Ordner …"),
                               "fehler": ue("Sicherung fehlgeschlagen: {1}", sicherung.fehler)}.get(
            sz, ue("Cloud-Sicherung ist aus – Klick: einrichten")))
        st = update.stand
        if st != "sucht" or self._upd_anzeige == "aus":   # stündliche Prüfung: alten Stand stehen lassen
            self._upd_anzeige = st
        anz = self._upd_anzeige
        um = time.strftime("%H:%M", time.localtime(update.geprueft_um)) if update.geprueft_um else ""
        tipp = {"aktuell": ue("GTA Hub {1} ist aktuell · zuletzt nachgesehen {2} · Klick sucht neu", VERSION, um),
                "neu": ue("Du hast {1}, neu ist {2}", VERSION, update.neueste),
                "laedt": ue("Lädt {1} …", update.neueste),
                "fertig": ue("{1} installiert – der Hub startet neu …", update.neueste),
                "fehler": ue("Konnte nicht nach Updates suchen: {1} · nächster Versuch in 30 Minuten", update.fehler),
                "git": ue("Entwickler-Ordner (Git) – Updates über git pull")}.get(anz, ue("Sucht nach Updates …"))
        if anz == "fehler" and update.fehler_bei == "laden":
            tipp = ue("Update ging nicht: {1}. Deine Version ist unverändert.", update.fehler)
        if time.monotonic() < self._suche_bis or (st == "sucht" and self._suche_bis):
            self.version_plakette.setzen("sucht", update.neueste, ue("Sucht nach Updates …"))   # selbst geklickt
            self._update_streifen_setzen()
            return
        self._suche_bis = 0.0
        self.version_plakette.setzen("neu" if anz == "fehler" and update.fehler_bei == "laden" else anz, update.neueste, tipp)
        self._update_streifen_setzen()

    def _cf_fluessig(self) -> None:
        if self.seite != "cashflow" or not self.isVisible():
            self.cf_fluessig.stop()
            return
        text, farbe, pct, _kurz = cashflow.status_info()
        self.prog.farbe(farbe)
        self.prog.wert(pct)
        if cashflow.status == "laeuft":
            self.status.setzen(text)
            phase, detail, nr = cashflow.schritt_info()
            self.cf_phase.setzen(phase)
            self.cf_detail.setzen("  ·  ".join(x for x in (detail, nr) if x))

    def _akt_cashflow(self) -> None:
        text, farbe, pct, _kurz = cashflow.status_info()
        self.status.farbe(farbe)
        self.status.setzen(text)
        self.prog.farbe(farbe)
        self.prog.wert(pct)
        phase, detail, nr = cashflow.schritt_info()
        self.cf_phase.setzen(phase)
        self.cf_phase.farbe(F.GELB)
        self.cf_detail.setzen("  ·  ".join(x for x in (detail, nr) if x))
        if not self.cf_fluessig.isActive() and self.isVisible():
            self.cf_fluessig.start()
        w = cashflow.werte()
        self.k_letzter.setzen(w["letzter"])
        self.k_naechster.setzen(w["naechster"])
        self.k_noch.setzen(w["noch"])
        self.k_safes.setzen(w["safes"])
        self.k_afk.setzen(w["afk"])
        self.k_anzahl.setzen(w["anzahl"])

        hoch, lauf, seq = cashflow.hochfahren, cashflow.aktiv(), cashflow.sequenz_aktiv
        gta_da, fenster, cd = gta.gta_da(), winapi.gta_fenster(), cashflow.INTERVALL // 60000
        afk_geht = not lauf and (fenster or not gta_da)
        einmal_geht = not lauf and fenster
        l_einmal = lauf and cashflow.einmal and not cashflow.manuell
        l_afk = lauf and not cashflow.einmal and not cashflow.nur_afk
        for k, art, txt, lauftxt in ((self.btn_personal, "personal", "🧑‍💼  Personal bestellen", "●  Bestellt …"),
                                     (self.btn_safes, "safes", "💰  Safes leeren", "●  Leert …")):
            l_k = lauf and cashflow.manuell == art
            k.farbe(F.TEXT if einmal_geht else F.GELB if l_k else F.AUS, F.BTN_NORM if einmal_geht else F.BG2)
            k.setzen(ue(lauftxt) if l_k else ue(txt))
        self.btn_afk.farbe(F.WEISS if afk_geht else (F.GELB if hoch else F.GRUEN) if l_afk else F.AUS,
                           F.BTN_START if afk_geht else F.BG2)
        self.btn_afk.setzen(ue("●  GTA fährt hoch") if hoch else ue("●  AFK läuft") if l_afk else
                            ue("▶  GTA + AFK-Cashflow") if not gta_da else ue("▶  AFK-Cashflow"))
        self.btn_einmal.farbe(F.WEISS if einmal_geht else F.BLAU if l_einmal else F.AUS,
                              F.BTN_BLAU if einmal_geht else F.BG2)
        self.btn_einmal.setzen(ue("●  Sammelt ein …") if l_einmal else ue("💸  Einmal einsammeln"))
        self.btn_selbst.farbe((F.TEXT if MODERN else F.VIOLETT_HELL) if not lauf else F.AUS,
                              F.BG2 if MODERN or lauf else F.VIOLETT_BG)
        lang = cashflow.vorne_bleiben()
        kurz = cashflow.afk_text().replace(" min", "")
        self.cf_afk_wahl.setzen("⏱  AFK " + cashflow.afk_text(0) + "  ·  " + ue("Hintergrund") if cashflow.modus != "tastatur"
                                else "⏱  AFK " + kurz + "  ·  " + (ue("GTA vorne") if lang else ue("Hintergrund")))
        self.cf_afk_wahl.farbe(F.GELB if lang else F.TEXT)

        fehl = cashflow.status == "start_fehler" and gtastart.stufe_nr
        sicht = bool(hoch or fehl)
        if sicht != self.stufen_sicht:
            self.stufen_sicht = sicht
            for c in self.kacheln:
                c.setVisible(not sicht)
            for teile in self.stufen:
                for c in teile:
                    c.setVisible(sicht)
        if sicht:
            self._stufen_anzeigen(hoch, fehl)

        hf = F.GEDIMMT
        tastatur = cashflow.modus != "controller"
        pause = lauf and cashflow.pausiert
        if pause:
            h, hf = ue("Pausiert – Maus und Tastatur sind frei.  „Fortsetzen“ macht weiter, "
                       "„Stoppen“ beendet Cashflow."), F.GELB
        elif hoch and tastatur:
            h, hf = ue("GTA lädt im Hintergrund – du kannst solange weiter am PC arbeiten. Für die Tasten kommt es "
                       "dreimal kurz nach vorne (zusammen ~10 s)."), F.GELB
        elif lauf and tastatur and (cashflow.sequenz_aktiv or cashflow.afk_aktiv or cashflow.fenster_aktiv):
            h, hf = ue("Maus und Tastatur sind gesperrt – Esc 1 Sekunde halten = Abbrechen."), F.GELB
        elif gtafenster.laeuft == "raus":
            h, hf = ue("Maus und Tastatur sind kurz gesperrt – GTA geht zurück ins Vollbild. "
                       "Esc 1 Sekunde halten = abbrechen."), F.GELB
        elif lauf and tastatur and cashflow.vorne_bleiben() and not cashflow.einmal:
            h = ue("Anti-AFK alle {1}: GTA bleibt vorne (im Hintergrund wirft GTA dich nach ~90 s raus). "
                   "Tabbst du raus, holt der Hub GTA nach spätestens 60 s zurück.", cashflow.afk_text())
        elif lauf and tastatur:
            h = ue("Maus und Tastatur sind frei – gesperrt nur während eines Runs und kurz beim Anti-AFK. "
                   "Dazwischen ist GTA minimiert und stumm.")
        elif lauf and not tastatur and not hoch:
            h = ue("Läuft im Hintergrund – Maus und Tastatur bleiben frei, GTA kommt nicht nach vorne.")
        elif hoch:
            h, hf = ue("Läuft im Hintergrund – reinschauen geht, nur bitte nichts in GTA drücken."), F.GELB
        elif cashflow.status == "start_fehler":
            h, hf = ue("GTA-Start hat nicht geklappt: {1}", ue(cashflow.start_fehler)), F.ROT
        elif lauf:
            h = ""
        elif not gta_da:
            h = ue("GTA ist zu – „AFK-Cashflow“ startet GTA mit und legt in der Lobby los.")
        elif not fenster:
            h = ue("GTA lädt gerade – Cashflow geht, sobald das GTA-Fenster da ist.")
        else:
            h = ""                                       # 1.1.0: keine Dauer-Erklärung mehr
        self.start_hinweis.farbe(hf)
        self.start_hinweis.setzen(h)
        if pause:
            self.btn_abbr.setzen(ue("▶  Fortsetzen"))
            self.btn_abbr.farbe(F.WEISS, F.BTN_START)
        else:
            self.btn_abbr.setzen(ue("✕  Run abbrechen"))
            self.btn_abbr.farbe(F.TEXT if seq or hoch else F.AUS, F.BTN_NORM if seq or hoch else F.BG2)
        self.btn_stopp.farbe(F.WEISS if lauf else F.AUS, F.BTN_STOPP if lauf else F.BG2)

    def _stufen_anzeigen(self, hoch, fehl) -> None:
        """✓ fertig (mit Dauer) · ● gerade (letzte Meldung, Zeit läuft) · ✕ abgebrochen · ○ kommt noch"""
        nr, ab = gtastart.stufe_nr, gtastart.stufe_ab
        for i, (ic, nm, dt, zt) in enumerate(self.stufen, 1):
            beginn = ab[i - 1] if len(ab) >= i else 0
            if i < nr:
                sym, sf, nf, detail = "✓", F.GRUEN, F.GEDIMMT, ""
                zt_text = zeit.dauer(ab[i] - beginn) if beginn and len(ab) > i and ab[i] else ""
            elif i == nr:
                ende = zeit.jetzt() if hoch else gtastart.stufe_bis
                zt_text = zeit.dauer(max(0, ende - beginn)) if beginn else ""
                detail, nf = ue(gtastart.zuletzt), F.TEXT
                sym, sf = ("✕", F.ROT) if fehl else ("●", F.GELB)
            else:
                sym, sf, nf, detail, zt_text = "○", F.AUS, F.AUS, "", ""
            ic.farbe(sf)
            ic.setzen(sym)
            nm.farbe(nf)
            dt.setzen(detail)
            zt.farbe(F.TEXT if i == nr else F.GEDIMMT)
            zt.setzen(zt_text)

    def _akt_makros(self) -> None:
        an = makros.aktiv
        self.hk_tafel.setzen(an)

    def _akt_antisave(self) -> None:
        an = antisave.aktiv()
        if an:
            t, f = ue("⛔ AN  ·  GTA kann nicht speichern  ·  seit {1}",
                      zeit.dauer((time.time() - antisave.seit) * 1000)), F.ROT
        else:
            t, f = ue("○ Aus  ·  GTA speichert normal"), F.GEDIMMT
        self.as_status.farbe(f)
        self.as_status.setzen(t)
        if antisave.fehler:
            i, fi = "⚠ " + ue(antisave.fehler), F.GELB
        elif an:
            i, fi = ue("Nicht vergessen: nach dem Story-Modus wieder ausschalten (F9) – das rote Overlay oben "
                       "erinnert dich."), F.GEDIMMT
        elif not winapi.gta_fenster():
            i, fi = ue("„An“ geht, sobald GTA läuft."), F.LEISE
        else:
            i, fi = ue("Bereit – „An“ drücken, kurz bevor die Auszahlung kommt."), F.LEISE
        self.as_info.farbe(fi)
        self.as_info.setzen(i)
        self.as_an.farbe(F.WEISS if an else F.TEXT, F.BTN_STOPP if an else F.BTN_NORM)
        self.as_aus.farbe(F.WEISS if not an else F.TEXT, F.BTN_NORM if not an else F.BTN_START)
        self.as_an.setzen("●  " + ue("An") if an else ue("An"))
        self.as_aus.setzen(ue("Aus") if an else "●  " + ue("Aus"))

    def _akt_arena(self) -> None:
        an = arenagrind.laeuft()
        if an:
            seit = time.strftime("%H:%M", time.localtime(arenawar.seit)) if arenawar.seit else ""
            t, f = ue("● Läuft seit {1}   ·   Esc 1 s halten = Beenden", ue("{1} Uhr", seit) if seit else ue("eben")), F.VIOLETT
        elif arenagrind.geaendert:
            t, f = ue("✎ Ungespeicherte Änderungen"), F.GELB
        else:
            t, f = ue("○ Aus   ·   Einstellungen gespeichert"), F.GEDIMMT
        self.aw_status.farbe(f)
        self.aw_status.setzen(t)
        form = arenagrind.form
        for sc, gruppe, wert in self.aw_seg:
            aktiv = form[gruppe] == wert
            sc.farbe(F.VIOLETT_HELL if aktiv else F.LEISE, F.VIOLETT_BG if aktiv else F.BG2)
        for name, string, block in ((form["h1_name"], form["h1_string"], self.aw_block_h1),
                                    (form["h2_name"], form["h2_string"], self.aw_block_h2)):
            block[1].farbe(F.TEXT if name else F.LEISE, F.BG2)
            block[1].setzen("   " + (name or ue("Spieler wählen …")))
            block[3].setzen(string)
        key = f"{form['rolle']}|{form['spieler']}"
        if key != self.aw_sicht_key:
            self.aw_sicht_key = key
            winner = form["rolle"] == "winner"
            for c in self.aw_block_h1:
                c.setVisible(winner)
            for c in self.aw_block_h2:
                c.setVisible(winner and form["spieler"] == 3)
            if form["rolle"] == "helper":
                h = ue("Helper: wird eingeladen – hier muss niemand eingetragen werden.")
            elif form["rolle"] == "winner2":
                h = ue("Winner 2: wird eingeladen – hier muss niemand eingetragen werden.")
            elif form["spieler"] == 3:
                h = ue("Winner (Host) mit 3 Spielern: Helper und Winner 2 werden eingeladen.")
            else:
                h = ue("Winner (Host) mit 2 Spielern: nur der Helper wird eingeladen.")
            self.aw_rollen_hinweis.setzen(h)
        self.aw_start.farbe(F.LEISE if an else F.WEISS, F.BG2 if an else F.BTN_START)
        self.aw_start.setzen(ue("●  Läuft") if an else ue("▶  Speichern + Start"))
        self.aw_stopp.farbe(F.WEISS if an else F.AUS, F.BTN_STOPP if an else F.BG2)
        self.aw_speichern.setzen(ue("Speichern") + "  •" if arenagrind.geaendert else ue("Speichern"))

    def _akt_einstellungen(self) -> None:
        self.es_echt.setzen(steamfest.echt)
        ut, uf = self._update_text()
        self.es_upd_text.setzen(ut)
        self.es_upd_text.farbe(uf)
        self.es_upd_text.setToolTip(ut)
        st = update.stand
        self.es_upd.setzen({"neu": ue("⬇  Update {1} installieren", update.neueste),
                            "laedt": ue("Lädt …"), "sucht": ue("Sucht …"),
                            "fertig": ue("Startet neu …")}.get(st, ue("↻  Nach Updates suchen")))
        geht = st not in ("laedt", "sucht", "fertig", "git")
        self.es_upd.farbe(F.WEISS if geht else F.AUS, F.BTN_START if st == "neu" else F.BTN_BLAU if geht else F.BG2)
        self._akt_sicherung()
        n = gtatasten.offen()
        wartet = bool(n) and gta.gta_da()
        self.es_gta_text.setzen("GTA" + ("  ·  " + (ue("{1} Änderungen warten, bis GTA zu ist", n) if n > 1 else
                                                          ue("1 Änderung wartet, bis GTA zu ist")) if wartet else ""))
        self.es_gta_text.farbe(F.ORANGE_HELL if wartet else F.LEISE)
        for was, k in self.es_erw.items():
            text, farbe = self._erweiterung_text(was)
            k.setzen(rechts=text, rechts_farbe=farbe)
        sz = sicherung.zustand()
        self.es_groesse_text.setzen(ue("Gerade {1} × {2}", BREITE, HOEHE))
        gemerkt = self.hub.thema_gemerkt()                # 1.1.34: gewählt, aber der Neustart wartet noch
        for k, name in self.es_thema:
            an = name == AKZENT_WAHL
            titel = ue("Nachtgrün") if name == "nacht" else ue("Blau")
            if name == gemerkt and not an:
                k.setzen("◌  " + titel + "  ·  " + ue("beim Neustart"))
                k.farbe(F.ORANGE_HELL, F.BTN_NORM)
            else:
                k.setzen(("●  " if an else "") + titel)
                k.farbe(F.ORANGE_HELL if an else F.TEXT, F.ORANGE_BG if an else F.BTN_NORM)
        for k, name in self.es_groesse:
            an = GROESSEN[name] == (BREITE, HOEHE)
            k.farbe(F.ORANGE_HELL if an else F.LEISE if groesse_passt(name) else F.AUS, F.ORANGE_BG if an else F.BG2)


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
        return pfade.daten("hub.ini")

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
                pfade.daten_anlegen()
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
        self.zeile.setzen(ue("GTA speichert nicht  ·  seit {1}", zeit.dauer(dauer * 1000)))
        if antisave.fehler:
            self.fuss.farbe(F.GELB)
            self.fuss.setzen("⚠ " + ue(antisave.fehler))
        else:
            self.fuss.farbe(F.GELB if lange else F.LEISE)
            self.fuss.setzen(ue("Lange an – F9 = aus") if lange else ue("F9 = aus"))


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
        self.db_test_laeuft = False       # Seite Debug: angekreuzte Folgen werden an GTA geschickt
        self.db_test_abbruch = False
        self.db_test_runde = ""           # "2/5" während einer Wiederholung
        self.db_test_jetzt = None         # (Runde, id, Schritt, Taste) – was gerade an GTA geht
        self.db_test_ende = None          # (Text, Art) – Ergebnis für die Statuszeile der Seite Debug
        self.db_test_start, self.db_test_gesamt = 0.0, 1.0    # für den Ladebalken (ms)
        self.db_test_marken = []          # Anteile, an denen ein neuer Schritt beginnen sollte
        self.db_test_system = []          # (von, bis) Anteile mit fester Systemzeit (GTA nach vorne holen)
        self._treiber = (0.0, False)
        self.neustart_versuche, self._neustart_naechste = 0, float("inf")
        # „Aktualisiert · Was ist neu?“: neuer als die Version, bei der der Changelog zuletzt offen war (neu_von)
        self.neu_von = changelog.gesehen_bis() or update.gerade_aktualisiert().get("von", "")
        if not self.neu_von:                      # frisch eingerichtet: alles „gesehen“
            changelog.gesehen_setzen()
        self.neu_hinweis = {"von": self.neu_von, "auf": VERSION} \
            if self.neu_von and update.zahl(self.neu_von) < update.zahl(VERSION) else {}
        self.icon = QIcon(pfade.ICON) if os.path.exists(pfade.ICON) else QIcon()
        self.info_karte = InfoMeldung()           # Wunsch 20.12.: Hinweise in GTA als Karte, nie am Mauszeiger
        self.tipp_filter = TippFilter(self)        # Wunsch 20.12.: Hover-Texte unten im Hub statt an der Maus
        QApplication.instance().installEventFilter(self.tipp_filter)

        self.bote = Bote()
        self.bote.info.connect(self.info)
        self.bote.meldung.connect(lambda t, x: self.tray.showMessage(t, x, QSystemTrayIcon.MessageIcon.Information))
        self.bote.aktualisieren.connect(lambda: (self.fenster.aktualisieren(), self.antisave_overlay()))
        self.bote.umschalten.connect(self.umschalten)
        self.bote.neu_laden.connect(self.neu_laden)
        self.bote.chat_eingabe.connect(self.chat_eingabe_oeffnen)
        self.bote.antisave_frage.connect(self.antisave_frage)
        self.bote.overlay_taste.connect(self.overlay_taste)
        self.bote.beitreten_taste.connect(self.beitreten_taste)
        self.bote.commend_taste.connect(self.commend_taste)
        self.bote.cashflow_taste.connect(self.cashflow_taste)
        self.bote.commend_ergebnis.connect(self.commend_ergebnis)
        crew.commend_rueckmeldung = self.bote.commend_ergebnis.emit
        self.bote.beitreten_ergebnis.connect(self.beitreten_ergebnis)     # gleiche Karte, eigener weicher Ton (1.1.31)
        crew.beitreten_rueckmeldung = self.bote.beitreten_ergebnis.emit
        self.standbild = StandBild()
        self.bote.standbild.connect(self.standbild.auftrag)
        crew.standbild_zeigen, crew.standbild_weg = standbild_haken(self.standbild, self.bote.standbild.emit)
        self.bote.einladung_fragen.connect(self.einladung_fragen_dialog)
        crew.einladung_fragen = self.bote.einladung_fragen.emit
        self.bote.platz_wartet.connect(self.platz_wartet)
        self.bote.platz_frei.connect(self.platz_frei)
        crew.platz_wartet, crew.platz_frei = self.bote.platz_wartet.emit, self.bote.platz_frei.emit
        signale.bote.info = self.bote.info.emit
        signale.bote.meldung = self.bote.meldung.emit
        signale.bote.aktualisieren = self.bote.aktualisieren.emit

        self.overlay = MiniOverlay()                     # Knopf dafür vorerst raus (Wunsch 11.12.)
        self.as_overlay = AntiSaveOverlay()
        self.chat_overlay = ChatOverlay()
        self.commend_karte = CommendMeldung()        # Wunsch 20.12.: Commend-Ergebnis über GTA
        self.chat_eingabe = ChatEingabe(self.chat_overlay)
        self.bote.chat_rad.connect(self.chat_overlay.rad)       # Mausrad bei offener Eingabe (Maus-Hook)
        # Karte bei T (Wunsch 18.12.)
        self.karten_leiste = KartenLeiste(self.karte_klick)
        self.karten_leiste.ziehen = self.karte_ziehen        # Leiste ziehen = Karte verschieben (Wunsch 18.12.)
        self.karten_griff = KartenGriff(self.karte_ziehen)   # Ecke ziehen = Karte größer/kleiner
        self.minimap = Minimap()
        from .kartenwahl import KartenRahmen
        self.karten_rahmen = KartenRahmen()                # Wunsch 20.12.: Minimap-Ausschnitt bei T einstellen
        self.karten_halter = KartenHalter()
        karte.halter = self.karten_halter.hwnd()          # Karte bei T steckt hier drin (Ränder abgeschnitten)
        if karte.angeheftet():
            self.minimap.laden(karte.minimap_datei())
        self.chat_eingabe.erlaubt = self.karte_erlaubt
        self.chat_eingabe.bei_zu = self.karte_zu
        self.bote.minimap_neu.connect(lambda: self.minimap.laden(karte.minimap_datei()))
        gtaton.auch_vorne = lambda: self.chat_eingabe.ist_offen   # 1.1.57: beim Chatten GTA nicht stumm schalten
        kanal.pause_wenn = lambda: (cashflow.sequenz_aktiv or arenagrind.laeuft() or arenawar.laeuft() or bool(autos.laeuft)
                                    or bool(gtafenster.laeuft) or gtastart.laeuft or (crew.laeuft and not crew.sucht_im_chat) or crew.commend_laeuft
                                    or self.gta_modus_laeuft or self.db_test_laeuft)
        kanal.eingabe_offen = lambda: self.chat_eingabe.ist_offen
        kanal.afk = lambda: cashflow.afk_laeuft() or arenagrind.laeuft() or bot.an   # Chat pausiert (Wunsch 25.12.)
        cashflow.vor_rueckweg = kanal.nach_afk_warten
        if kanal.an():
            kanal.starten()
        if not (kanal.an() and kanal.quelle() == "browser"):
            threading.Thread(target=webkanal.beenden, daemon=True).start()   # übrig gebliebenen Browser schließen
        groesse_laden()
        self.fenster = HubFenster(self)
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("GTA Hub")
        self.tray.activated.connect(self._tray_klick)
        self.tray_menue_bauen()
        self.tray.show()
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
            sicherung.takt()                     # Wunsch 19.12.: Daten in den Drive-Ordner spiegeln
        except Exception as e:
            protokoll(f"Anzeige: Fehler {e!r}")

    def park_takt(self) -> None:
        """1.4.6: GTA steht nur so lange neben dem Bildschirm, wie ein Skript es im Hintergrund braucht – danach wieder minimiert."""
        from Module import autos, bot
        if winapi.geparkt_da() and not (cashflow.aktiv() or cashflow.raeumt_auf or bot.an or autos.laeuft or gtastart.laeuft or gtafenster.laeuft):
            winapi.park_ende()

    # --- Cloud-Sicherung (Wunsch 19.12.) --------------------------------------------
    def sicherung_zeigen(self) -> None:
        self.fenster.es_tab = "hub"
        self.fenster.seite_zeigen("einstellungen")
        self.fenster.es_tab_wechsel("hub")
        if sicherung.zustand() in ("offen", "fehler"):
            threading.Thread(target=lambda: sicherung.sichern(True), daemon=True, name="Sicherung").start()

    def sicherung_ordner_klick(self) -> None:
        start = sicherung.ordner() or sicherung.vorschlag() or os.path.expanduser("~")
        p = QFileDialog.getExistingDirectory(self.fenster, ue("Ordner für die Sicherung (z. B. in Google Drive)"),
                                             os.path.dirname(start) if not os.path.isdir(start) else start)
        if not p:
            return
        p = os.path.normpath(p)
        if os.path.basename(p).lower() != "gta-hub" and not os.path.isdir(os.path.join(p, "Daten")):
            p = os.path.join(p, "GTA-Hub")              # eigener Unterordner, damit nichts anderes drin landet
        sicherung.setzen(p, True)
        protokoll(f"Sicherung: Ordner gesetzt ({p})")
        threading.Thread(target=lambda: sicherung.sichern(True), daemon=True, name="Sicherung").start()
        self.fenster.aktualisieren()

    def sicherung_an_klick(self) -> None:
        o = sicherung.ordner() or sicherung.vorschlag()
        if not o:
            self.sicherung_ordner_klick()
            return
        an = not sicherung.an()
        sicherung.setzen(o, an)
        protokoll("Sicherung " + ("eingeschaltet" if an else "ausgeschaltet") + f" ({o})")
        if an:
            threading.Thread(target=lambda: sicherung.sichern(True), daemon=True, name="Sicherung").start()
        self.fenster.aktualisieren()

    def sicherung_zurueck_klick(self) -> None:
        o = sicherung.ordner() or sicherung.finden()
        if not o:
            self.info(ue("Keine Sicherung gefunden – erst einen Ordner wählen"), 3000)
            return
        if not self.update_darf():
            self.info(ue("Zurückholen geht erst, wenn kein Skript mehr läuft"), 3000)
            return
        if not frage(self.fenster, "GTA Hub", ue("Deine Daten aus der Sicherung zurückholen?\n\n{1}\n\nDer jetzige "
                                                 "Stand wird vorher nach „Daten-vorher“ gelegt. Danach startet der Hub "
                                                 "neu.", o)):
            return
        n = sicherung.wiederherstellen(o)
        if n < 0:
            self.info(ue("Zurückholen fehlgeschlagen: {1}", sicherung.fehler), 4000)
            return
        self.info(ue("{1} Datei(en) zurückgeholt – Hub startet neu", n), 3000)
        self.update_neustart()

    # --- Updates (Wunsch 18.12.) ----------------------------------------------------
    def update_darf(self) -> bool:
        """Darf der Hub jetzt kurz neu starten? (auch mit offenem GTA, nur nicht mitten in etwas Laufendem)"""
        return not (cashflow.aktiv() or gtastart.laeuft or makros.laeuft or arenagrind.laeuft()
                    or antisave.aktiv() or gtaeinstellungen.geaendert or crew.laeuft or crew.wartet_auf_platz or kanal.sendet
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
        soll = kanal.an() and kanal.overlay_an() and not self.bildschirm_wird_gelesen()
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
                    seit = getattr(self, "_verdeckt_seit", 0) or zeit.jetzt()
                    self._verdeckt_seit = seit
                    if zeit.jetzt() - seit >= 350 or not self.chat_overlay.isVisible():
                        g = 0
                else:
                    self._verdeckt_seit = 0
            soll = bool(g) and winapi.existiert(g) and not winapi.weg(g)
            if g and g == winapi.vordergrund():
                # Wunsch 18.12.: exklusives Vollbild -> Windows zeigt nichts darüber; Hinweis auf der Seite Crew
                self.gta_exklusiv = winapi.vollbild_exklusiv()
        r = winapi.innen_rechteck(g) if soll else None
        if not r and kanal.an() and kanal.overlay_an() and self.chat_eingabe.isVisible():
            # T-Eingabe offen, GTA aber minimiert (Vollbild verliert den Fokus): Nachrichten trotzdem über der Eingabe
            r = getattr(self.chat_eingabe, "gta_rechteck", None)
        if not r or r[2] < 400 or r[3] < 300:
            if self.chat_overlay.isVisible():
                self.chat_overlay.hide()
            return
        self.chat_overlay.platzieren(r)
        self.chat_overlay.inhalt((kanal.daten["stand"], kanal.sendet))
        if not self.chat_overlay.isVisible():
            self.chat_overlay.show()

    def _chat_raus_pruefen(self) -> bool:
        """Chat unsichtbar und GTA nicht vorne: nur ab und zu nachsehen, ob er (wieder) frei stehen darf."""
        jetzt = zeit.jetzt()
        if jetzt - getattr(self, "_raus_zuletzt", 0) < 400:
            return False
        self._raus_zuletzt = jetzt
        return True

    def _eigene_overlays(self) -> set:
        """Fenster des Hubs, die über GTA liegen dürfen, ohne den Chat zu „verdecken“ (das Hub-Fenster selbst zählt)."""
        ws = [self.chat_overlay, self.chat_eingabe, self.chat_eingabe.tafel, getattr(self, "minimap", None), getattr(self, "overlay", None),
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
        """T in GTA (Kanal-Spiegel an): Eingabefeld über GTA."""
        g = winapi.vordergrund()
        if not winapi.gta_aktiv() or kanal.sendet:
            return
        r = winapi.innen_rechteck(g)
        if r and r[2] >= 400:
            self.chat_eingabe.oeffnen(g, r)
            self.karte_auf(r)

    # --- Karte bei T (Wunsch 18.12., 19.12.: Einstellen nur noch im Hub – Lib\\kartenwahl.py) --------------------
    def karte_erlaubt(self, h) -> bool:
        return bool(h) and (karte.gehoert(h) or h in (int(self.karten_leiste.winId()), int(self.karten_griff.winId()),
                                                       int(self.karten_rahmen.winId()), karte.halter))

    def _karte_vorne(self) -> None:
        """Leiste und Griff über der Karte halten – ein Klick in die Karte schiebt sonst deren Halter darüber."""
        for w in (self.karten_rahmen, self.karten_leiste, self.karten_griff):
            if w.isVisible():
                winapi.immer_oben(int(w.winId()), True)
                w.raise_()

    def karte_auf(self, r) -> None:
        """T: Karte links über GTA (ohne Fokus) + Leiste darüber. Läuft der Karten-Browser noch nicht: starten."""
        if not karte.an():
            return
        if not karte.fenster():
            if not karte.beschaeftigt():
                threading.Thread(target=karte.starten, daemon=True, name="Karte-Start").start()
            return
        if karte.angemeldet_zeigen or karte.beschaeftigt():
            return                                       # Wunsch 20.12.: beim Anmelden/Starten nicht über GTA ziehen
        self._karte_r = r
        karte.halter = self.karten_halter.hwnd()          # Qt kann das Fenster neu anlegen – immer das aktuelle
        if karte.ueber_gta(r):
            self.karten_leiste.minimap_an = karte.angeheftet()
            self.karten_leiste.hinweis = ""
            self._karte_beiwerk(r)
            if self.minimap.isVisible():
                self.minimap.hide()
            # Wunsch 20.12.: Seite kurz nach dem Öffnen neu anordnen lassen (sonst stimmt der Ausschnitt manchmal erst
            # beim zweiten Mal)
            for ms in (350, 1200):
                QTimer.singleShot(ms, karte.anstossen)
            # Wunsch 20.12.: zeigt die Karte nach dem Öffnen nur eine leere Fläche -> Seite neu laden
            if not getattr(self, "_karte_neu_geladen", False):
                QTimer.singleShot(2500, self._karte_pruefen)

    def _karte_pruefen(self) -> None:
        """2,5 s nach T: Karte leer (grau/schwarz)? Dann einmal pro T-Öffnen neu laden und wieder zeigen."""
        if not karte.offen or not self.chat_eingabe.isVisible() or not karte.sichtbar_leer():
            return
        self._karte_neu_geladen = True
        self.karten_leiste.hinweis = ue("Karte wird neu geladen …")
        self.karten_leiste.update()
        threading.Thread(target=karte.neu_laden, daemon=True, name="Karte-Neu").start()
        QTimer.singleShot(6000, self._karte_wieder)

    def _karte_wieder(self) -> None:
        r = getattr(self, "_karte_r", None)
        if r and self.chat_eingabe.isVisible():
            self.karte_auf(r)

    def _karte_beiwerk(self, r) -> None:
        """Leiste über der Karte und Griff an ihrer Ecke an die aktuelle Lage setzen."""
        x, y, b, h = karte.lage(r)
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
        if not r or not karte.offen:
            return
        if art == "start":
            self._zug_lage = karte.lage(r)
            return
        if art == "ende":
            x, y, b, h = karte.lage(r)
            karte.lage_setzen(r, x, y, b, h)             # jetzt erst in die ini
            self._zug_lage = None
            return
        if not getattr(self, "_zug_lage", None):
            return
        x, y, b, h = self._zug_lage
        if art == "bewegen":
            karte.lage_setzen(r, x + dx, y + dy, b, h, speichern=False)
        else:
            karte.lage_setzen(r, x, y, b + dx, h + dy, speichern=False)
        karte.ueber_gta(r)
        self._karte_beiwerk(r)
        if self.karten_rahmen.isVisible() and karte.rechteck:
            self.karten_rahmen.zeigen(karte.rechteck, self.karten_rahmen.a)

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
        mit_bild = karte.offen and karte.angeheftet()    # Minimap an: was du zuletzt gesehen hast, wird die Minimap
        war_offen = karte.offen
        if self.karten_leiste.isVisible():
            self.karten_leiste.hide()
        if self.karten_griff.isVisible():
            self.karten_griff.hide()
        g = self.chat_eingabe.gta
        zurueck = bool(g and winapi.existiert(g) and karte.gehoert(winapi.vordergrund()))

        def hinten() -> None:
            if mit_bild and self._minimap_speichern():
                self.bote.minimap_neu.emit()
            if war_offen:
                karte.verstecken()
            if zurueck:
                winapi.aktivieren(g)                     # aus der Karte heraus geschlossen: zurück in GTA
        if mit_bild or war_offen or zurueck:
            threading.Thread(target=hinten, name="Karte-zu", daemon=True).start()

    @staticmethod
    def _minimap_speichern() -> bool:
        """Ausschnitt der Karte als Minimap-Datei ablegen (ohne Qt – läuft auch im Hintergrund)."""
        import cv2
        a = karte.zuschneiden(karte.bild())                # nur der im Hub gewählte Ausschnitt
        if a is None or not a.size:
            return False
        if float(a[::4, ::4, :3].std()) < karte.LEER_STREUUNG:
            return False                                 # Wunsch 20.12.: graue/leere Karte nie zur Minimap machen
        pfade.daten_anlegen()
        cv2.imwrite(karte.minimap_datei(), cv2.cvtColor(a, cv2.COLOR_BGRA2BGR))
        return True

    def _minimap_bild(self) -> bool:
        if not self._minimap_speichern():
            return False
        self.minimap.laden(karte.minimap_datei())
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
        if karte.angeheftet():
            karte.angeheftet_setzen(False)
            self.minimap.hide()
            self.karten_leiste.minimap_an = False
            self.karten_leiste.hinweis = ue("Minimap aus")
            protokoll("Karte: Minimap gelöst")
        elif self._minimap_bild():
            karte.angeheftet_setzen(True)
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
            if not karte.offen or not karte.rechteck:
                return
            self.karten_rahmen.zeigen(karte.rechteck, karte.ausschnitt())
            self.karten_leiste.ausschnitt_an = True
            self.karten_leiste.hinweis = ue("Rahmen ziehen = Minimap-Ausschnitt")
            self._karte_vorne()
        else:
            karte.ausschnitt_setzen(*self.karten_rahmen.a)
            protokoll(f"Karte: Minimap-Ausschnitt bei T eingestellt {tuple(round(v, 3) for v in self.karten_rahmen.a)}")
            self._rahmen_zu()
            if karte.angeheftet():
                self._minimap_bild()                     # Minimap gleich mit dem neuen Ausschnitt
            self.karten_leiste.hinweis = ue("✓ Minimap-Ausschnitt gespeichert")
        self.karten_leiste.update()

    def minimap_takt(self) -> None:
        """Angeheftete Karte über GTA – nur wenn GTA vorne ist, T zu und kein Skript freie Sicht braucht."""
        karte.ruhen(gta.gta_da())
        if karte.offen:
            self._karte_vorne()
        soll = karte.an() and karte.angeheftet() and self.minimap.bild is not None and not self.vorher \
            and not karte.offen \
            and not self.chat_eingabe.isVisible() and winapi.gta_aktiv()
        r = winapi.innen_rechteck(winapi.vordergrund()) if soll else None
        if not r or r[2] < 400 or r[3] < 300:
            if self.minimap.isVisible():
                self.minimap.hide()
            return
        self.minimap.platzieren(r, karte.MINI)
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

    def treiber_da(self) -> bool:
        """ViGEmBus installiert? (Registry, alle 5 s neu gelesen)"""
        t, wert = self._treiber
        if time.monotonic() - t > 5:
            wert = winapi.treiber_da()
            self._treiber = (time.monotonic(), wert)
        return wert

    def modul_status(self, key: str) -> tuple:
        """Status-Punkt je Modul in der Navigation: (Text, Farbe, Zeichen)"""
        if key == "crew":
            if crew.laeuft or crew.wartet_auf_platz:
                return "", F.TUERKIS, "●"
        elif key == "cashflow":
            if cashflow.status in ("pad_fehler", "kein_gta", "start_fehler"):
                return cashflow.status_info()[0], F.ROT, "●"
            if cashflow.hochfahren or cashflow.sequenz_aktiv or (cashflow.gestartet and cashflow.pausiert):
                return "", F.GELB, "●"
            if cashflow.gestartet:
                return "", F.BLAU if cashflow.skip_wartet else F.GRUEN, "●"
        elif key == "arena":
            if arenagrind.laeuft():
                return "", F.VIOLETT, "●"
        elif key == "makros":
            if makros.aktiv:
                return "", F.GELB if arenagrind.laeuft() else F.GRUEN if winapi.gta_fenster() else F.BLAU, "●"
        elif key == "autos":
            if autos.laeuft:
                return "", F.ORANGE, "●"
        elif key == "antisave":
            if antisave.aktiv():
                return "", F.ROT, "●"
        elif key == "bot":
            if bot.an:
                return "", F.TUERKIS, "●"
        elif key == "einstellungen":
            if gtaeinstellungen.geaendert:
                return "", F.ORANGE, "●"
        elif key == "debug":
            if any(timings.geaendert(e[0], z) for z in timings.SAETZE for l in timings.BEREICHE.values() for e in l):
                return "", F.GRAU, "●"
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
        self.fenster.crew_beitreten_klick(aus_gta=True)   # 1.1.4: derselbe Ablauf wie der Knopf (Wunsch 21.12.)

    def overlay_taste(self) -> None:
        """F7 in GTA (Wunsch 18.12.): Chat auf/zu – zu heißt nur ein dezenter Punkt, der bei Neuem aufleuchtet.
        Ist der Spiegel aus, schaltet F7 ihn (aufgeklappt) ein."""
        if not kanal.an():
            kanal.an_setzen(True)
            zu = False
        else:
            zu = not self.chat_overlay.eingeklappt
        kanal.eingeklappt_setzen(zu)
        self.chat_overlay.einklappen(zu)
        self.fenster.aktualisieren()

    def commend_taste(self) -> None:
        """F11 in GTA: Spielerliste lesen und /commend unsichtbar schicken – Meldungen nur auf der Seite Crew."""
        if crew.commend_laeuft or kanal._commend:
            return                                   # läuft schon – die Karte mit der Schnecke steht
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
        if not crew.wartet_auf_platz or crew.laeuft or crew.commend_laeuft or kanal.sendet or kanal._commend \
                or self.chat_eingabe.isVisible() or self.skript_grund():
            return
        haengt = crew._haengt
        if crew.beitreten(True, auto=True):
            protokoll("Crew: " + ("Discord gibt „Beitreten“ frei" if haengt else "Platz ist frei") + " – neuer Versuch")
            klang.beitreten(True)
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

    def cashflow_taste(self) -> None:
        """F8 in GTA (Wunsch 20.12.): wie „Einmal einsammeln“ – Rückmeldung per Ton, weil man in GTA den Hub nicht
        sieht: hoch = geht los, doppelt = noch nicht fällig (Erinnerung gestellt), tief = geht gerade nicht."""
        def ton(art: str) -> None:
            threading.Thread(target=antisave._ton, args=(art,), name="F8-Ton", daemon=True).start()
        if cashflow.aktiv() or arenagrind.laeuft() or gtastart.laeuft or gtafenster.laeuft or makros.laeuft \
                or crew.laeuft or autos.laeuft:
            protokoll("F8: übersprungen – ein Skript läuft gerade")
            return ton("fehler")
        rest = cashflow.bis_cooldown_um()
        if rest and rest > 60000:
            protokoll(f"F8: Cashflow noch nicht fällig (noch {zeit.dauer(rest)})")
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
        if gtafenster.laeuft:
            return ue("das Fenster wird umgeschaltet")
        if makros.laeuft:
            return ue("ein Makro läuft")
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
                self.info(ue("Im Chat fragen ging gerade nicht"), 3000)
            return
        crew._setzen(ue("Im Chat nach einer Einladung gefragt – kommt eine, meldet sich der Hub"))
        karte = self.gta_karte(True, ue("Im Chat gefragt"), ue("Kommt eine Einladung, meldet sich der Hub"))
        # 1.1.80 (Wunsch 23.12.): die Nachricht gleitet vom grünen Kasten nach rechts unten in den Chat
        self.chat_overlay.fliegen(crew.FRAGE_TEXT, self.commend_karte if karte else None)
        if not karte:
            self.info(ue("Im Chat gefragt – kommt eine Einladung, meldet sich der Hub"), 3500)
        self._einladung_ab = kanal.letzte_nr()
        self._einladung_bis = zeit.jetzt() + crew.EINLADUNG_WARTEN
        if not hasattr(self, "_einladung_uhr"):
            self._einladung_uhr = QTimer(self)
            self._einladung_uhr.timeout.connect(self._einladung_tick)
        self._einladung_uhr.start(1000)               # nur Speicher lesen, kein Browser – kostet nichts
        self.fenster.aktualisieren()

    def _einladung_tick(self) -> None:
        if crew.laeuft or crew.wartet_auf_platz:       # inzwischen selbst beigetreten (F10 / Knopf)
            self._einladung_uhr.stop()
            return
        if zeit.jetzt() > self._einladung_bis:
            self._einladung_uhr.stop()
            protokoll("Crew: nach dem Fragen kam keine Einladung (5 Min.)")
            return
        if not kanal.einladung_neuer_als(self._einladung_ab):
            return
        self._einladung_uhr.stop()
        protokoll("Crew: Einladung ist da (nach dem Fragen im Chat)")
        crew._setzen(ue("Einladung ist da – F10 in GTA oder „Crew-Lobby beitreten“"), "ok")
        klang.beitreten(True)
        if not self.gta_karte(True, ue("Einladung ist da"), ue("F10: beitreten")):
            self.info(ue("Einladung ist da – „Crew-Lobby beitreten“"), 4000)
        self.fenster.aktualisieren()

    def beitreten_ergebnis(self, ok: bool, titel: str, text: str) -> None:
        """1.1.31: wie commend_ergebnis, aber mit dem weichen Beitritts-Ton. 1.1.44: Bietet die Karte „F10 nochmal:
        im Chat fragen“ an, läuft im Abzeichen ein Ring herunter; danach ist der Lobby-Beitritt abgebrochen."""
        frist = 0.0
        if crew.frage_offen():
            marke = crew.frage_bis
            frist = marke - zeit.jetzt()
            QTimer.singleShot(int(frist) + 60, lambda: (crew.frage_ablaufen(marke), self.fenster.aktualisieren()))
        self.commend_ergebnis(ok, titel, text, ton=klang.beitreten, frist=frist)

    def commend_ergebnis(self, ok: bool, titel: str, text: str, ton=None, frist: float = 0.0) -> None:
        """Commend fertig (F11 / Knopf): sanft-freudiger Ton bei Erfolg, sonst neutral – und eine Karte mit Rahmen
        über GTA (Wunsch 20.12.). Ist GTA minimiert oder zu, bleibt es beim Ton und der Meldung auf der Seite Crew."""
        (ton or klang.commend)(ok)
        g = winapi.gta_fenster()
        r = winapi.innen_rechteck(g) if g and not winapi.weg(g) else None
        if r and r[2] >= 400 and r[3] >= 300:
            self.commend_karte.zeigen(r, ok, titel, text, frist)
        self.fenster.aktualisieren()

    def overlay_umschalten(self) -> None:
        if self.overlay.isVisible():
            self.overlay.hide()
        else:
            self.overlay.zeigen()
        self.fenster.aktualisieren()

    def sprache_wechseln(self, s: str) -> None:
        """Fenster sofort neu aufbauen – Cashflow & Co. laufen weiter."""
        if s == sprache.aktiv:
            return
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or makros.laeuft:
            self.info(ue("Sprache wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        sprache.setzen(s)
        self._fenster_neu_bauen()
        self.overlay.beschriften()
        self.tray_menue_bauen()
        protokoll("Sprache: " + ("English" if s == "en" else "Deutsch"))

    def groesse_frei(self, b: int, h: int) -> None:
        """1.1.0: am Rand gezogen -> in genau dieser Größe neu aufbauen."""
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or makros.laeuft:
            self.fenster.resize(BREITE, HOEHE + TB)
            self.info(ue("Größe wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        pfade.daten_anlegen()
        if not self.fenster.isMaximized():               # maximiert: nicht als Startgröße merken
            ini.schreiben(sprache.INI, "Hub", "Fenstermasse", f"{b},{h}")
        masse_setzen("", (b, h))
        self._fenster_neu_bauen()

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
            return ini.lesen(pfade.daten("hub.ini"), "Hub", "Akzent", AKZENT_WAHL)
        except Exception:
            return AKZENT_WAHL

    def thema_wechseln(self, name: str) -> None:
        """1.1.29: Farbe Nachtgrün/Blau merken und den Hub neu starten (die Farben werden beim Start geladen).
        1.1.34 (21.12.: „bei ihm geht das Farbe wechseln nicht“): Läuft gerade Cashflow & Co., darf der Hub nicht neu
        starten – vorher stand dann nur kurz ein Hinweis da und es sah aus, als ginge es nicht. Jetzt: gemerkt, der Knopf
        zeigt „beim Neustart“. 1.2.1: Von selbst startet er dafür nicht mehr neu."""
        pfade.daten_anlegen()
        ini.schreiben(pfade.daten("hub.ini"), "Hub", "Akzent", name)
        if name == AKZENT_WAHL:                          # zurück zur laufenden Farbe: nichts zu tun
            self.fenster.aktualisieren()
            return
        if not self._neustart_frei():
            protokoll(f"Farbe gewählt: {name} – gilt ab dem nächsten Neustart")
            self.info(ue("Farbe gemerkt – sie gilt ab dem nächsten Neustart (Umschalt+F12)"), 4000)
            self.fenster.aktualisieren()
            return
        protokoll(f"Farbe gewechselt: {name} – Hub startet neu")
        self.info(ue("Farbe gewechselt – Hub startet neu …"), 2500)
        self.neu_laden(nachgesehen=True)

    def _neustart_frei(self) -> bool:
        return not (cashflow.aktiv() or gtastart.laeuft or makros.laeuft or arenagrind.laeuft() or antisave.aktiv()
                    or gtaeinstellungen.geaendert or crew.laeuft or crew.wartet_auf_platz
                    or kanal.sendet)

    def groesse_wechseln(self, name: str) -> None:
        """Einstellungen -> Hub: Fenster in der neuen Größe neu aufbauen – Cashflow & Co. laufen weiter."""
        if GROESSEN[name] == (BREITE, HOEHE):
            return
        if not groesse_passt(name):
            self.info(ue("Diese Größe passt nicht auf deinen Bildschirm"), 3000)
            return
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or makros.laeuft:
            self.info(ue("Größe wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        pfade.daten_anlegen()
        ini.schreiben(sprache.INI, "Hub", "Fenstergroesse", name)
        ini.schreiben(sprache.INI, "Hub", "Fenstermasse", "")
        masse_setzen(name)
        self._fenster_neu_bauen()
        protokoll("Fenstergröße: " + groesse_text(name))

    def _fenster_platzieren(self, f) -> None:
        """Wunsch 20.12.: Nach Umschalt+F12 / Neustart an derselben Stelle wie zuletzt. Ohne gemerkte Stelle (oder liegt
        sie auf keinem Bildschirm mehr): mittig auf dem Bildschirm, auf dem GTA läuft (sonst Hauptbildschirm)."""
        f._platziert = True
        pos = None
        try:
            x, y = (int(v) for v in ini.lesen(pfade.daten("hub.ini"), "Hub", "Lage", "").split(","))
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
            pfade.daten_anlegen()
            ini.schreiben(pfade.daten("hub.ini"), "Hub", "Lage", f"{f.x()},{f.y()}")
        except OSError:
            pass

    def _fenster_neu_bauen(self) -> None:
        """Gleiche Seite, gleiche Stelle (aber ganz auf dem Bildschirm), „Immer oben“ bleibt."""
        alt = self.fenster
        pos = alt.pos()
        oben = winapi.ist_immer_oben(int(alt.winId()))
        maxi = alt.isMaximized()
        neu = HubFenster(self, alt.seite, alt.es_tab)
        self.fenster = neu
        geo = (QApplication.screenAt(pos + QPoint(20, 20)) or QApplication.primaryScreen()).availableGeometry()
        neu.move(max(geo.left(), min(pos.x(), geo.right() + 1 - neu.width())),
                 max(geo.top(), min(pos.y(), geo.bottom() + 1 - neu.height() - 40)))
        neu._platziert = True
        alt.hide()
        alt.deleteLater()
        self.zeigen()
        if maxi:
            neu.showMaximized()
        if oben:
            winapi.immer_oben(int(neu.winId()), True)

    # --- Cashflow ----------------------------------------------------------------
    def start_modus_klick(self, modus: str) -> None:
        """afk = dauerhaft (GTA zu: erst GTA starten) · einmal = ein Run, dann frei + Erinnerung ·
        selbst = nur die Zeit merken. Gesammelt wird erst, wenn 50 min seit dem letzten Einsammeln um sind."""
        if cashflow.aktiv():
            return
        if modus == "selbst":
            cashflow.selbst_gemacht()
            self.info(ue("✋ Gemerkt – ich erinnere dich um {1} Uhr",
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
                self.info(ue("Noch nicht fällig (noch {1}) – ich erinnere dich um {2} Uhr", zeit.dauer(rest),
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
        hm = gtafenster.haupt_monitor()
        if not gtafenster.ziel() and hm:
            gtafenster.speichern((hm[0], hm[1]))

    def wo_klick(self, wo: str) -> None:
        """Wo ist GTA beim AFK: "unsichtbar" | "fenster" | "vorne" (Tastatur, ohne Treiber)."""
        if cashflow.aktiv() or autos.laeuft:
            self.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return
        if wo == "vorne":
            cashflow.set_modus("tastatur")
        elif not os.path.exists(pfade.DLL) or not self.treiber_da():
            self.controller_hilfe()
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
                self.info(ue("Der abgebrochene Run räumt noch auf – gleich nochmal"))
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

    def afk_stopp_klick(self) -> None:
        if cashflow.aktiv() and cashflow.nur_afk:
            cashflow.stopp()
            self.fenster.aktualisieren()

    def afk_dauer_klick(self, stunden: int) -> None:
        if cashflow.aktiv() and cashflow.nur_afk:
            self.info(ue("Erst AFK stoppen"))
            return
        cashflow.afk_einstellen(stunden=stunden)
        self.fenster.aktualisieren()

    def afk_gta_zu_klick(self, an: bool) -> None:
        cashflow.afk_einstellen(gta_zu=an)

    def controller_bleibt_klick(self, an: bool) -> None:
        steamfest.echt_setzen(an)
        steamfest.echt_takt(gta.gta_laeuft(), winapi.gta_aktiv())
        self.info(ue("Dein Controller bleibt bei GTA, auch wenn ein anderes Fenster vorne ist") if an
                  else ue("Dein Controller geht jetzt an das Spiel, das vorne ist"), 3500)

    def cashflow_starten(self, einmal: bool = False, nur: str = "", ohne_runs: bool = False) -> None:
        if arenagrind.laeuft():
            self.info(ue("Arena-Grind läuft gerade – erst beenden"))
            return
        if not gta.gta_da() and gtastart.laeuft:
            self.info(ue("Der letzte GTA-Start wird noch beendet – gleich nochmal"))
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

    def makros_setzen(self, an: bool) -> None:
        if makros.aktiv == an:
            return
        makros.aktiv = an
        pfade.daten_anlegen()
        ini.schreiben(pfade.daten("hub.ini"), "Makros", "An", "1" if an else "0")    # 19.12.: Wahl bleibt
        protokoll("Makros " + ("eingeschaltet" if an else "ausgeschaltet"))
        from . import tasten                             # 1.1.35: Eingabe-Helfer sofort Bescheid geben
        tasten.kuerzel.m3_an_setzen(an)
        tasten.kuerzel.zustand_pruefen()
        self.fenster.aktualisieren()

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
        self.fenster.arena_liste_fuellen()
        self.fenster.aktualisieren()

    def arena_liste_aktion(self, was: str) -> None:
        name = self.fenster.aw_liste.auswahl_text(0)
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
            self.fenster.arena_liste_fuellen()
            self.info(ue("Gelöscht"))

    def arena_liste_kontext(self, pos) -> None:
        lv = self.fenster.aw_liste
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
        if not epic and not konten.vor_gta_start(melden=lambda t: signale.info(t, 4000)):
            signale.info(ue("GTA nicht gestartet – {1}", konten.fehler), 6000)
            protokoll(f"GTA-Start ({wer}) abgebrochen: " + konten.fehler)
            return
        if "PlayGTAV.exe" in gtastart.offen():        # Reste nach einem Absturz: Steam meint sonst, GTA läuft noch
            grund = gtastart.zu_machen(epic)
            if grund:
                signale.info(ue("GTA nicht gestartet – {1}", grund), 6000)
                return
        try:
            os.startfile(gtastart.EPIC_URL if epic else f"steam://rungameid/{gtastart.STEAM_APP}")
        except OSError as e:
            signale.info(ue("GTA ließ sich nicht starten: {1}", str(e)), 4000)
            return
        protokoll(f"GTA gestartet über {'Epic' if epic else 'Steam'} ({wer})")

    # --- GTA Vollbild / Fenster (Knöpfe in der Seitenleiste) ---------------------
    def gta_modus_moeglich(self) -> tuple:
        """-> (Vollbild geht, Fenster geht) – erkannt am GTA-Fenster selbst (Rahmen/Größe)."""
        h = winapi.gta_fenster()
        if not h or self.gta_modus_laeuft or self.db_test_laeuft or cashflow.aktiv() or arenagrind.laeuft() \
                or makros.laeuft or gtastart.laeuft or winapi.weg(h):
            return False, False
        a = gtafenster.art(h)
        return a in ("fenster", "randlos"), a == "vollbild"

    def gta_modus_klick(self, ziel: str) -> None:
        voll, fen = self.gta_modus_moeglich()
        if not (voll if ziel == "vollbild" else fen):
            if self.gta_modus_laeuft:
                self.info(ue("GTA wird gerade umgestellt …"))
            elif not winapi.gta_fenster():
                self.info(ue("GTA läuft nicht"))
            elif cashflow.aktiv() or arenagrind.laeuft() or makros.laeuft or gtastart.laeuft:
                self.info(ue("Geht nicht, solange ein Skript läuft"))
            else:
                self.info(ue("GTA ist schon im Vollbild") if ziel == "vollbild" else ue("GTA ist schon im Fenster"))
            return
        self.gta_modus_laeuft = True
        self.fenster.aktualisieren()

        def lauf():
            from Lib import eingabe, tasten
            grund = ""
            tasten.kuerzel.sperren("gtafenster", lambda: setattr(gtafenster, "abbruch", True))
            try:
                h = winapi.gta_fenster()
                if h and not winapi.ist_aktiv(h):
                    akt, fok, ank = holen_zeiten("fenster.", timings.FENSTER_SATZ["rein" if ziel == "fenster" else "raus"])
                    eingabe.win_activate(h, akt)
                    if not eingabe.win_wait_active(h, 5, fok):
                        grund = "GTA kam nicht nach vorne"
                    zeit.schlafen(ank)
                if not grund:
                    eingabe.reset_all_keys()
                    winapi.eingaben_sperren(True)
                    grund = gtafenster.von_hand(ziel)
            except Exception as e:
                grund = repr(e)
                protokoll(f"GTA-Fenster (Knopf): Fehler {e!r}")
            finally:
                winapi.eingaben_sperren(False)
                tasten.kuerzel.entsperren("gtafenster")
                self.gta_modus_laeuft = False
            if grund:
                signale.info(ue(grund), 5000)
            signale.aktualisieren()
        threading.Thread(target=lauf, name="GTA umschalten", daemon=True).start()
        self.info(ue("GTA wird umgestellt – Maus und Tastatur kurz gesperrt (Esc 1 s halten = abbrechen)"), 4000)

    # --- Seite Debug: angekreuzte Folgen testen ----------------------------------
    def folgen_testen(self, folgen: list, mal: int = 1) -> str:
        """Angekreuztes [(id, Satz, Schritte | None)] der Reihe nach an GTA – genau mit den Zeiten aus der Liste.
        Wie die Knöpfe Vollbild/Fenster: GTA nach vorne, Maus/Tastatur gesperrt, Esc 1 s = Abbruch."""
        if self.db_test_laeuft or self.gta_modus_laeuft:
            return ue("Läuft schon …")
        h = winapi.gta_fenster()
        if not h:
            return ue("GTA läuft nicht")
        if cashflow.aktiv() or arenagrind.laeuft() or makros.laeuft or gtastart.laeuft or gtafenster.laeuft:
            return ue("Geht nicht, solange ein Skript läuft")
        dauern = []                                   # erwartete Dauer je Schritt (eine Runde)
        for id_, satz, auswahl in folgen:
            w = timings.holen(id_, satz)
            if isinstance(w, int):
                dauern.append(w + (2 * gtafenster.HALTEN if id_ == "fenster.warnung" else 0))
            else:
                dauern += [st[1] * (st[2] + st[3]) for j, st in enumerate(w) if auswahl is None or j in auswahl]
        holen = holen_zeiten(folgen[0][0], folgen[0][1]) if folgen else (0, 0, 0)
        vorlauf = sum(holen) if not winapi.ist_aktiv(h) else 0             # GTA nach vorne holen (System)
        gesamt = max(1, sum(dauern) * mal + vorlauf)
        marken, t = [], vorlauf
        for _ in range(mal):
            for d in dauern:
                marken.append(t / gesamt)
                t += d
        self.db_test_gesamt, self.db_test_marken = gesamt, marken[1:] if not vorlauf else marken
        self.db_test_system = [(0.0, vorlauf / gesamt)] if vorlauf else []
        self.db_test_start = zeit.jetzt()
        self.db_test_laeuft, self.db_test_abbruch, self.db_test_jetzt = True, False, None
        self.fenster.aktualisieren()
        protokoll(f"Debug: teste {mal}x " + ", ".join(f"{i} ({z}){'' if x is None else ' Schritte ' + ','.join(str(j + 1) for j in x)}"
                                              for i, z, x in folgen))

        def warte(ms: float) -> bool:
            ende = zeit.jetzt() + ms
            while zeit.jetzt() < ende:
                if self.db_test_abbruch:
                    return False
                zeit.schlafen(min(50, ende - zeit.jetzt()))
            return True

        def lauf():
            from Lib import eingabe, tasten
            grund = ""
            tasten.kuerzel.sperren("debugtest", lambda: setattr(self, "db_test_abbruch", True))
            try:
                if not winapi.ist_aktiv(h):     # System: Aktivieren + bis vorne + Fokus + Ankommen (je Bereich)
                    self.db_test_jetzt = ("", "system", None, "")
                    signale.aktualisieren()
                    eingabe.win_activate(h, holen[0])
                    if not eingabe.win_wait_active(h, 5, holen[1]):
                        grund = "GTA kam nicht nach vorne"
                    zeit.schlafen(holen[2])
                if not grund:
                    eingabe.reset_all_keys()
                    winapi.eingaben_sperren(True)
                for runde in range(mal):
                    if grund:
                        break
                    if mal > 1:
                        self.db_test_runde = f"{runde + 1}/{mal}"
                        signale.aktualisieren()
                    for id_, satz, auswahl in folgen:
                        if grund:
                            break
                        w = timings.holen(id_, satz)
                        if auswahl is not None and isinstance(w, list):     # nur die angekreuzten Schritte
                            w = [w[j] for j in auswahl if j < len(w)]
                        if id_ == "fenster.warnung":     # wie im echten Ablauf: Leertaste, warten, Hinweis bestätigen
                            vorher = gtafenster.art(h)
                            w = [["Space", 1, gtafenster.HALTEN, w]]
                            nachher = [["Enter", 1, gtafenster.HALTEN, 0]]
                        else:
                            vorher, nachher = None, []
                        if isinstance(w, int):
                            if not warte(w):
                                grund = "Abgebrochen"
                            continue
                        for si, (taste, n, halten, pause) in enumerate(w):
                            self.db_test_jetzt = (self.db_test_runde, id_,
                                                  auswahl[si] if auswahl is not None and si < len(auswahl) else si, taste)
                            signale.aktualisieren()
                            for _ in range(n):
                                if self.db_test_abbruch:
                                    grund = "Abgebrochen"
                                elif not winapi.gta_aktiv():
                                    grund = "GTA ist nicht mehr vorne – abgebrochen"
                                if grund:
                                    break
                                if taste:
                                    k = timings.TASTEN[taste]
                                    eingabe.send(k, False)
                                    warte(halten)
                                    eingabe.send(k, True)
                                if not warte(pause):
                                    grund = "Abgebrochen"
                            if grund:
                                break
                        if nachher and not grund:          # noch nicht umgestellt -> der Hinweis steht: Enter
                            hh = winapi.gta_fenster()
                            if hh and gtafenster.art(hh) == vorher and winapi.gta_aktiv():
                                k = timings.TASTEN["Enter"]
                                eingabe.send(k, False)
                                warte(gtafenster.HALTEN)
                                eingabe.send(k, True)
            except Exception as e:
                grund = repr(e)
                protokoll(f"Debug: Test-Fehler {e!r}")
            finally:
                winapi.eingaben_sperren(False)
                tasten.kuerzel.entsperren("debugtest")
                self.db_test_laeuft = False
                self.db_test_runde = ""
                self.db_test_jetzt = None
            protokoll(f"Debug: Test {'fertig' if not grund else 'beendet: ' + grund}")
            self.db_test_ende = (ue(grund), "fehler" if grund != "Abgebrochen" else "warn") if grund else (
                ue("Fertig: {1}× gesendet", mal), "ok")
            signale.aktualisieren()
        threading.Thread(target=lauf, name="Debug-Test", daemon=True).start()
        return ""

    # --- Platz des GTA-Fensters (Einstellungen -> Hub) ---------------------------
    def gta_platz_setzen(self, x: int, y: int) -> None:
        gtafenster.speichern((x, y))
        protokoll(f"GTA-Fenster: neuer Platz ({x}, {y})")
        if gtafenster.verschoben():              # Cashflow läuft und GTA liegt schon draußen -> gleich hin
            h = gtafenster.hwnd
            dx, dy = gtafenster._sichtbarer_rand(h)
            gtafenster.schieben(h, x - dx, y - dy)

    def gta_platz_zuruecksetzen(self) -> None:
        if not gtafenster.gespeichert():
            return
        gtafenster.speichern(None)
        protokoll("GTA-Fenster: Platz zurückgesetzt (Standard: oben links auf dem 2. Monitor)")

    # --- Konten ---------------------------------------------------------------------
    def konto_klick(self, i: int, was: str) -> None:
        """Karte im Reiter Konten: Name umbenennen, Hauptkonto, Als Nächstes starten (mit Rückfrage)."""
        login = self.fenster.ko_logins[i]
        alle = konten.konten()
        k = next((x for x in alle if x["login"] == login), None)
        if not k:
            return
        if was == "name":
            neu, ok = QInputDialog.getText(self.fenster, ue("Konto umbenennen"),
                                           ue("Name im Hub (z. B. dein GTA-Name):"), text=k["name"])
            if ok and neu.strip():
                konten.name_setzen(login, neu)
        elif was == "haupt":
            if not k["haupt"] and frage(self.fenster, ue("Hauptkonto"), ue(
                    "„{1}“ zum Hauptkonto machen?\n\nSeine Steam-Input-Einstellungen und Startoptionen für GTA werden "
                    "beim Kontowechsel auf die anderen Konten übertragen (die Originale werden beim ersten Mal "
                    "gesichert). GTA-Einstellungen gelten sowieso für alle: was du irgendwo änderst, gilt überall.", k["name"])):
                konten.haupt_setzen(login)
        else:
            self.konto_waehlen(login, umschalten=True)
            return
        self.fenster.aktualisieren()

    def konto_menue(self) -> None:
        """Klick aufs Konto-Feld oben links: Konten wie ein Dropdown + Übersicht. Zweiter Klick schließt."""
        if dropdown_zu_gerade("konto"):
            return
        f = self.fenster
        alle = konten.konten()
        a = konten.aktiv(alle) if konten.steam_laeuft() else None
        n = konten.naechstes()
        m = QMenu(f)
        m.setMinimumWidth(f.ko_box.width() + 60)
        for k in alle:
            if a and a["login"] == k["login"]:
                zeichen, zusatz = "●", ue("angemeldet")
            elif n == k["login"]:
                zeichen, zusatz = "→", ue("nächster Start")
            elif not k["gemerkt"]:
                zeichen, zusatz = "✕", ue("erst in Steam anmelden")
            else:
                zeichen, zusatz = "○", ""
            text = f"{zeichen}   {k['name']}" + ("  ★" if k["haupt"] else "") + (f"   –  {zusatz}" if zusatz else "")
            m.addAction(text).triggered.connect(lambda _=False, l=k["login"]: self.konto_waehlen(l))
        m.addSeparator()
        if n:
            m.addAction(ue("Vormerkung zurücknehmen")).triggered.connect(self.konto_zuruecknehmen)
        m.addAction(ue("Alle Konten ansehen …")).triggered.connect(lambda: f.seite_zeigen("konten"))
        dropdown_zeigen("konto", m, f.ko_box)

    def konto_zuruecknehmen(self) -> None:
        konten.zuruecknehmen()
        self.info(ue("Kein Kontowechsel mehr vorgemerkt"))
        self.fenster.aktualisieren()

    def konto_waehlen(self, login: str, umschalten: bool = False) -> None:
        """Konto wählen – immer erst nach Rückfrage: „Jetzt (neu) starten“ / „Später“ / „Abbrechen“.
        umschalten (Knopf auf der Karte): Vorgemerktes nochmal = zurücknehmen."""
        alle = konten.konten()
        k = next((x for x in alle if x["login"] == login), None)
        if not k:
            return
        a = konten.aktiv(alle) if konten.steam_laeuft() else None
        n = konten.naechstes()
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
                konten.vormerken(login)
                self.konto_jetzt()
            elif wahl == 1:
                konten.vormerken(login)
                self.info(ue("Nächster GTA-Start: {1}", k["name"]), 3000)
        self.fenster.aktualisieren()

    def konto_jetzt(self) -> None:
        """„Jetzt (neu) starten“: was an GTA hängt stoppen, dann im Thread GTA zu, Steam umstellen,
        GTA nur starten (Module\\konten.py jetzt_neu_starten)."""
        if konten.status or gtastart.laeuft or cashflow.hochfahren:
            self.info(ue("GTA startet gerade schon – das Konto kommt beim nächsten Start dran"), 4000)
            return
        if cashflow.aktiv():
            cashflow.stopp()
        if arenagrind.laeuft():
            arenagrind.beenden()
        self.letzter_gta_start = time.monotonic()

        def lauf():
            if not konten.jetzt_neu_starten(melden=lambda t: signale.info(t, 4000)):
                signale.info(ue("GTA nicht gestartet – {1}", konten.fehler), 6000)
            signale.aktualisieren()
        threading.Thread(target=lauf, name="Konto jetzt", daemon=True).start()

    def gta_minimieren_geht(self) -> str:
        """"" = GTA lässt sich jetzt minimieren, sonst warum nicht."""
        h = winapi.gta_fenster()
        if not h:
            return ue("GTA läuft nicht")
        if winapi.weg(h):
            return ue("GTA ist schon minimiert")
        if (cashflow.sequenz_aktiv or arenagrind.laeuft() or makros.laeuft or gtastart.laeuft or gtafenster.laeuft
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
        stumm = gtaton.umschalten()
        self.info(ue("🔇 GTA stumm") if stumm else ue("🔊 GTA-Ton wieder an"), 1500)
        self.fenster.aktualisieren()

    def chat_ton_klick(self) -> None:
        """Derselbe Schalter wie „Töne“ auf der Seite Overlay, nur schneller zu erreichen."""
        an = not kanal.ton_an()
        kanal.ton_setzen(an)
        protokoll("Chat-Töne: " + ("an" if an else "stumm"))
        if an:
            from Lib import klang
            klang.chat_neu()
        self.info(ue("🔊 Chat-Töne wieder an") if an else ue("🔇 Chat stumm"), 1500)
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
        text = ue("GTA und alles, was dranhängt, jetzt schließen?\n(Rockstar Launcher, Social Club, Epic-Launcher "
                  "– wie in deiner Restart-Routine)") + ("\n" + extra if extra else "")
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
        angemeldeten Kontos geleert – nie das des ★ Hauptkontos; hinein kommen nur dessen Einstellungen."""
        if self._as_frage or not antisave.aktiv():
            return
        self._as_frage = True
        try:
            alle = konten.konten() if konten.steam_laeuft() else []
            k = konten.aktiv(alle) if alle else None
            h = next((x for x in alle if x["haupt"]), None)
            grund = konten.leeren_moeglich(k)
            text = ue("Anti-Save ausschalten – GTA jetzt schließen?") + "\n\n"
            if grund:
                text += ue("GTA-Profil wird nicht geleert: {1}", grund)
            else:
                text += ue("Beim Schließen wird das GTA-Profil von {1} geleert – hinein kommen nur die Einstellungen "
                           "von {2} (Pausenmenü + Tasten).", k["name"], h["name"] if h else ue("deinem Hauptkonto"))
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
                signale.aktualisieren()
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
            signale.aktualisieren()
            if not zu:
                signale.info(ue("GTA ließ sich nicht ganz schließen – Profil nicht geleert"), 6000)
                return
            gtastart.nach_gta_ende()
            if k:
                g = konten.profil_leeren(k)
                signale.info(ue("GTA-Profil von {1} geleert – nur deine Einstellungen", k["name"]) if not g
                             else ue("GTA-Profil nicht geleert: {1}", g), 5000)
            if not neu:
                return
            epic = arenagrind.form["launcher"] == 1
            grund = gtastart.zu_machen(epic)                    # sonst „läuft bereits“
            if grund:
                signale.info(ue("GTA nicht gestartet – {1}", grund), 6000)
                return
            self.letzter_gta_start = time.monotonic()
            signale.info(ue("GTA startet über {1} …", "Epic" if epic else "Steam"), 3000)
            self._gta_starten_los(epic, "nach Anti-Save")
        except Exception as e:
            protokoll(f"Anti-Save: GTA schließen ging nicht ({e!r})")
            signale.info(ue("GTA schließen ging nicht: {1}", str(e)), 6000)

    def bot_modul_klick(self, m: str, an: bool) -> None:
        bot.modul_setzen(m, an)
        self.fenster.aktualisieren()

    def bot_klick(self, an: bool) -> None:
        if an:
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
                signale.info(ue(antisave.fehler), 3500)
            signale.aktualisieren()
        threading.Thread(target=lauf, name="Anti-Save", daemon=True).start()

    # --- Nacht-Extras + Controller-Schalter ------------------------------------
    def nacht_klick(self, wer: str, was: str) -> None:
        name = erweiterungen.NAMEN[was]
        if not erweiterungen.bereit(was):                # Wunsch 24.12.: erst erklären, dann einrichten
            if auswahl(self.fenster, name, ue(erweiterungen.WOFUER[was]) + "\n\n"
                       + ue("Dafür brauchst du das kostenlose Programm {1}. Der Hub zeigt dir Schritt für Schritt, wie du es "
                            "einrichtest.", name),
                       [ue("Schritte ansehen"), ue("Später")]) == 0:
                self.fenster.erweiterungen_zeigen(wer)
            return
        an = not nacht.angehakt(wer, was)
        nacht.setzen(wer, was, an)
        if was == "luefter":
            t = (ue("Beim Skript-Start werden die Lüfter leise, beim Stoppen ist alles wie vorher")
                 if an else ue("FanControl bleibt, wie es ist"))
        else:
            t = (ue("Beim Skript-Start geht das RGB-Licht aus, beim Stoppen wieder an")
                 if an else ue("Das RGB-Licht bleibt, wie es ist"))
        self.info(t, 3500)
        self.fenster.aktualisieren()

    def erweiterung_knopf(self, was: str, knopf: str) -> None:
        if knopf == "testen":
            grund = nacht.testen(was)
            self.info(ue(grund) if grund else ue("Die Lüfter werden für 20 Sekunden leise") if was == "luefter"
                      else ue("Gleich geht das Licht aus und nach etwa 25 Sekunden wieder an"), 4000)
        else:
            try:
                os.startfile(erweiterungen.naechster(was)[1])
            except OSError as e:
                self.info(ue("Ging nicht auf: {1}", e), 4000)
        self.fenster.aktualisieren()

    # --- Controller ------------------------------------------------------------
    def controller_hilfe(self) -> None:
        treiber = winapi.treiber_da()
        text = (ue("Im Hintergrundmodus steuert der Hub GTA über einen virtuellen Xbox-Controller. GTA kommt dafür nie nach "
                   "vorne.\n\nDafür braucht es einmalig den kostenlosen Treiber ViGEmBus. Er liegt schon beim Hub.\n\nStatus:\n")
                + ue("  Treiber: {1}", ue("installiert") if treiber else ue("FEHLT")) + "\n"
                + "  DLL: " + (ue("vorhanden") if os.path.exists(pfade.DLL) else ue("FEHLT")) + "\n"
                + "  Controller: " + (ue("verbunden") if cashflow.pad else ue("nicht verbunden")))
        if cashflow.pad_fehler:
            text += "\n" + ue("  Letzter Fehler: {1}", ue(cashflow.pad_fehler))
        if treiber:
            hinweis(self.fenster, ue("Hintergrundmodus"), text)
            return
        if frage(self.fenster, ue("Hintergrundmodus"), text + "\n\n" + ue("Treiber jetzt installieren? Wähle danach nochmal aus, wo GTA sein soll.")):
            if not os.path.exists(pfade.TREIBER_MSI):
                hinweis(self.fenster, "GTA Hub", ue("Installer nicht gefunden:\n{1}", pfade.TREIBER_MSI), True)
                return
            protokoll("ViGEmBus-Treiber: Installation gestartet")
            subprocess.Popen(["msiexec.exe", "/i", pfade.TREIBER_MSI])

    # --- Neu laden / Beenden ---------------------------------------------------
    def neu_laden(self, nachgesehen: bool = False) -> None:
        """Umschalt+F12: Hub neu starten, damit geänderte Dateien geladen werden. Nie mitten in
        etwas Laufendem."""
        if cashflow.aktiv() or gtastart.laeuft or makros.laeuft or arenagrind.laeuft():
            self.info(ue("Neu starten geht erst, wenn Cashflow, GTA-Start bzw. Arena-Grind gestoppt ist"), 3000)
            return
        if antisave.aktiv():                             # Neustart würde die Sperre aufheben
            self.info(ue("Neu starten geht erst, wenn Anti-Save aus ist"), 3000)
            return
        if gtaeinstellungen.geaendert:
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
        if cashflow.aktiv() or arenagrind.laeuft() or gtaeinstellungen.geaendert or antisave.aktiv():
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
        if gtaeinstellungen.geaendert and not frage(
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

class _ChatVorschau(QWidget):
    """Vorschau eines 16:9-GTA-Bilds mit dem Chat darauf. Ziehen: links = Breite, oben/unten = Höhe,
    innen = nach oben/unten schieben."""
    RAND = 7

    def __init__(self, eltern, b: int, h: int, geaendert):
        super().__init__(eltern)
        self.setFixedSize(b, h)
        self.setMouseTracking(True)
        self.g = kanal.overlay_groesse()
        self.geaendert = geaendert
        self._zug = None
        self.ov = ChatOverlay()
        self.ov.groesse = self.g
        self._bild = None

    # Virtuelles GTA-Bild 1920x1080 -> Vorschau
    def _rechteck(self):
        from PySide6.QtCore import QRectF
        x, y, w, h = self.ov.flaeche((0, 0, 1920, 1080))
        f = self.width() / 1920
        return QRectF(x * f, y * f, w * f, h * f)

    def neu(self) -> None:
        from PySide6.QtGui import QPixmap
        self.ov.groesse = self.g
        self.ov.eingeklappt, self.ov.offen = False, False
        n = kanal.verlauf()[-ChatOverlay.LETZTE:] or _beispiel_chat()
        jetzt = zeit.jetzt()
        self.ov._kanal = kanal.daten.get("kanal") or "Vorschau"
        self.ov._n = n
        # wie im Spiel: die zwei neuesten frisch, der Rest schon alt (grau/klein oder ausgeblendet)
        self.ov._erst = {chat_schluessel(x): jetzt - (1000 if i >= len(n) - 2 else 600000) for i, x in enumerate(n)}
        self.ov.ausblenden = kanal.alte_ausblenden()
        self.ov._geo = None
        self.ov.platzieren((0, 0, 1920, 1080))
        self.ov._bauen()
        pm = QPixmap(self.ov.size())
        pm.fill(Qt.GlobalColor.transparent)
        self.ov.render(pm)
        self._bild = pm
        self.update()

    def paintEvent(self, e) -> None:
        from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPen
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        g = QLinearGradient(0, 0, self.width(), self.height())
        g.setColorAt(0, QColor(46, 64, 88))
        g.setColorAt(0.55, QColor(28, 34, 46))
        g.setColorAt(1, QColor(52, 40, 34))
        p.fillRect(self.rect(), g)
        f = self.width() / 1920
        p.setPen(Qt.PenStyle.NoPen)                      # angedeutete GTA-Anzeigen: Geld oben rechts, Karte unten links
        p.setBrush(QColor(255, 255, 255, 40))
        p.drawRoundedRect(int(1600 * f), int(40 * f), int(280 * f), int(34 * f), 3, 3)
        p.drawRoundedRect(int(1700 * f), int(86 * f), int(180 * f), int(26 * f), 3, 3)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawRoundedRect(int(40 * f), int(800 * f), int(330 * f), int(220 * f), 4, 4)
        r = self._rechteck()
        if self._bild is not None:
            p.drawPixmap(r, self._bild, self._bild.rect())
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(34, 211, 238, 200), 1.5, Qt.PenStyle.DashLine))
        p.drawRoundedRect(r, 4, 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(34, 211, 238))
        for mx, my in ((r.left(), r.center().y()), (r.center().x(), r.top()), (r.center().x(), r.bottom())):
            p.drawEllipse(QPoint(int(mx), int(my)), 4, 4)
        p.end()

    def _wo(self, pos) -> str:
        r = self._rechteck()
        x, y, d = pos.x(), pos.y(), self.RAND
        if r.top() - d <= y <= r.bottom() + d and abs(x - r.left()) <= d:
            return "links"
        if r.left() - d <= x <= r.right() + d:
            if abs(y - r.top()) <= d:
                return "oben"
            if abs(y - r.bottom()) <= d:
                return "unten"
        return "innen" if r.contains(pos.toPointF() if hasattr(pos, "toPointF") else pos) else ""

    def mousePressEvent(self, e) -> None:
        wo = self._wo(e.position().toPoint())
        if wo:
            self._zug = (wo, e.position().toPoint(), dict(self.g))

    def mouseMoveEvent(self, e) -> None:
        pos = e.position().toPoint()
        if not self._zug:
            wo = self._wo(pos)
            self.setCursor({"links": Qt.CursorShape.SizeHorCursor, "oben": Qt.CursorShape.SizeVerCursor,
                            "unten": Qt.CursorShape.SizeVerCursor, "innen": Qt.CursorShape.SizeAllCursor}
                           .get(wo, Qt.CursorShape.ArrowCursor))
            return
        wo, start, g0 = self._zug
        dx = (pos.x() - start.x()) / self.width() * 100
        dy = (pos.y() - start.y()) / self.height() * 100
        g = dict(g0)
        if wo == "links":
            g["breite"] = g0["breite"] - dx
        elif wo == "unten":
            g["hoehe"] = g0["hoehe"] + dy
        elif wo == "oben":
            unten = g0["oben"] + g0["hoehe"]
            g["oben"] = min(g0["oben"] + dy, unten - kanal.GROESSE_GRENZEN["hoehe"][0])
            g["hoehe"] = unten - g["oben"]
        else:
            g["oben"] = g0["oben"] + dy
        self.setzen(g)

    def mouseReleaseEvent(self, e) -> None:
        self._zug = None

    def setzen(self, g: dict) -> None:
        for k, (lo, hi) in kanal.GROESSE_GRENZEN.items():
            g[k] = int(round(max(lo, min(hi, g[k]))))
        g["oben"] = max(kanal.GROESSE_GRENZEN["oben"][0], min(g["oben"], 98 - g["hoehe"]))
        if g != self.g:
            self.g = g
            self.neu()
            self.geaendert(g)


def _beispiel_chat() -> list:
    """Beispiel-Nachrichten für die Vorschau, solange der Spiegel noch nichts gelesen hat."""
    z = [("Crew-Mitglied", "wer hat Lust auf Cayo? 💰"), ("Spieler 2", "bin dabei, gib mir 2 min"),
         ("Spieler 3", "brauche Hilfe beim Verkauf, 4 Vans"), ("Crew-Mitglied", "omw 🔥"),
         ("Spieler 4", "gg, danke an alle"), ("Spieler 5", "wer kann mir beim Bunker helfen?"),
         ("Spieler 3", "ich komme, 5 min"), ("Crew-Mitglied", "Einladung kommt gleich"),
         ("Spieler 6", "danke fürs Commenden 👍"), ("Spieler 4", "brb, Essen"),
         ("Spieler 5", "Heist in 10, brauche noch einen"), ("Spieler 2", "Lobby ist voll, wechsle auf Session 2")]
    return [{"id": str(i + 1), "autor": a, "zeit": f"21:{i:02d}", "text": [t], "antwort": ""} for i, (a, t) in enumerate(z)]


class ChatGroesseDialog(QDialog):
    """Wunsch 18.12.: Chat über GTA größer/kleiner – Vorschau zum Ziehen plus Schieberegler. Speichert sofort,
    der Chat über GTA zieht beim nächsten Takt mit."""
    offen = None

    def __init__(self, hub: Hub):
        if ChatGroesseDialog.offen is not None:
            try:
                ChatGroesseDialog.offen.raise_()
                ChatGroesseDialog.offen.activateWindow()
            except RuntimeError:
                pass
        super().__init__(hub.fenster)
        ChatGroesseDialog.offen = self
        self.hub = hub
        self.setWindowTitle(ue("Chat-Größe über GTA"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        from PySide6.QtWidgets import QSlider
        x, y, w = 22, 18, 640
        t = Text(self, x, y, w, None, ue("VORSCHAU  ·  links ziehen = Breite, oben/unten = Höhe, Mitte = verschieben"),
                 groesse=8, gewicht=600, fg=F.LEISE)
        y += t.height() + 6
        self.vor = _ChatVorschau(self, w, w * 9 // 16, self._von_vorschau)
        self.vor.move(x, y)
        y += self.vor.height() + 14
        self.regler = {}
        namen = {"breite": ue("Breite"), "hoehe": ue("Höhe"), "oben": ue("Abstand oben"), "schrift": ue("Schrift")}
        lw = 120
        for k in ("breite", "hoehe", "oben", "schrift"):
            lab = Text(self, x, y, lw, 26, "", groesse=9, gewicht=600, fg=F.TEXT)
            sl = QSlider(Qt.Orientation.Horizontal, self)
            lo, hi = kanal.GROESSE_GRENZEN[k]
            sl.setRange(lo, hi)
            sl.setGeometry(x + lw + 8, y + 2, w - lw - 8, 22)
            sl.setStyleSheet(f"QSlider::groove:horizontal {{ height: 4px; background: #{F.BG2}; border-radius: 2px; }}"
                             f"QSlider::sub-page:horizontal {{ background: #{F.TUERKIS}; border-radius: 2px; }}"
                             f"QSlider::handle:horizontal {{ background: #{F.WEISS}; width: 14px; margin: -6px 0; border-radius: 7px; }}")
            sl.valueChanged.connect(lambda v, k=k: self._von_regler(k, v))
            self.regler[k] = (sl, lab, namen[k])
            y += 30
        self.haken = Text(self, x, y + 2, w, 26, "", groesse=10, gewicht=600, fg=F.TEXT)
        self.haken.geklickt.connect(self._haken_klick)
        self._haken_zeigen()
        y += 34
        zu = Text(self, x, y, 200, 36, ue("Standard"), groesse=10, gewicht=700, fg=F.TEXT, bg=F.BTN_NORM,
                  ausrichtung="mitte", mitte=True)
        zu.geklickt.connect(lambda: self.vor.setzen(dict(kanal.GROESSE_STANDARD)))
        ok = Text(self, x + w - 200, y, 200, 36, ue("Fertig"), groesse=10, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                  ausrichtung="mitte", mitte=True)
        ok.geklickt.connect(self.close)
        self.setFixedSize(w + 2 * x, y + 36 + 18)
        self._regler_zeigen(self.vor.g)
        self.vor.neu()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)

    def closeEvent(self, e) -> None:
        ChatGroesseDialog.offen = None
        super().closeEvent(e)

    def _haken_zeigen(self) -> None:
        an = kanal.alte_ausblenden()
        self.haken.setzen(("☑  " if an else "☐  ") + ue("Alte Nachrichten ganz ausblenden (sonst klein und grau)"))
        self.haken.farbe(F.TUERKIS if an else F.TEXT, None)

    def _haken_klick(self) -> None:
        an = not kanal.alte_ausblenden()
        kanal.alte_ausblenden_setzen(an)
        self.hub.chat_overlay.ausblenden = an
        self.hub.chat_overlay._tick(erzwingen=True)
        self._haken_zeigen()
        self.vor.neu()

    def _regler_zeigen(self, g: dict) -> None:
        for k, (sl, lab, name) in self.regler.items():
            sl.blockSignals(True)
            sl.setValue(g[k])
            sl.blockSignals(False)
            lab.setzen(f"{name}  {g[k]} %")

    def _von_regler(self, k: str, v: int) -> None:
        g = dict(self.vor.g)
        g[k] = v
        if k == "hoehe":
            g["oben"] = min(g["oben"], 98 - v)
        self.vor.setzen(g)

    def _von_vorschau(self, g: dict) -> None:
        self._regler_zeigen(g)
        kanal.overlay_groesse_setzen(**g)                # sofort gespeichert – der Chat über GTA zieht mit


class SpielerDialog(QDialog):
    """Spieler anlegen (alt_name leer) oder bearbeiten. slot 1/2: danach gleich auf der Karte einsetzen."""

    def __init__(self, hub: Hub, alt_name: str = "", slot: int = 0):
        super().__init__(hub.fenster)
        self.hub, self.alt_name, self.slot = hub, alt_name, slot
        self.setWindowTitle(ue("Neuer Spieler") if not alt_name else ue("Spieler bearbeiten"))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        liste = arenagrind.spieler_liste()
        self.liste = liste
        x, y, w = 22, 18, 540
        t = Text(self, x, y, w, None, ue("ROCKSTAR-NAME  ·  so, wie er im Social Club steht"), groesse=8,
                 gewicht=600, fg=F.LEISE)
        y += t.height() + 4
        self.ed_name = Feld(self, x, y, w, 30, groesse=11)
        self.ed_name.setText(alt_name)
        y += 30 + 16
        t = Text(self, x, y, w, None, ue("FINDTEXT-STRING  ·  der Name im Social Club, mit FindText erfasst"),
                 groesse=8, gewicht=600, fg=F.LEISE)
        y += t.height() + 4
        self.ed_str = StringFeld(self, x, y, w, 110, nur_lesen=False, groesse=9)
        self.ed_str.setPlainText(liste.get(alt_name, ""))
        y += 110 + 8
        lk = Text(self, x, y, w, None, ue("FindText öffnen"), groesse=8, gewicht=600, fg=F.VIOLETT)
        lk.geklickt.connect(hub.findtext_oeffnen)
        y += lk.height() + 16
        ok = Text(self, x, y, 266, 40, ue("Speichern"), groesse=10, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                  ausrichtung="mitte", mitte=True)
        ab = Text(self, x + 274, y, 266, 40, ue("Abbrechen"), groesse=10, gewicht=700, fg=F.TEXT, bg=F.BTN_NORM,
                  ausrichtung="mitte", mitte=True)
        ok.geklickt.connect(self.speichern)
        ab.geklickt.connect(self.close)
        self.setFixedSize(w + 2 * x, y + 40 + 18)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)

    def speichern(self) -> None:
        name = self.ed_name.text().strip()
        st = self.ed_str.toPlainText().replace("\r", "").replace("\n", "").strip()
        if not arenagrind.name_gueltig(name):
            hinweis(self, ue("Spieler"), ue("Bitte einen Rockstar-Namen eintragen (ohne = [ ])."), True)
            return
        if not st:
            hinweis(self, ue("Spieler"), ue("Bitte den FindText-String eintragen."), True)
            return
        if name != self.alt_name and name in self.liste and not frage(
                self, ue("Spieler"), ue("„{1}“ gibt es schon. Überschreiben?", name)):
            return
        if self.alt_name and name != self.alt_name:
            arenagrind.spieler_loeschen(self.alt_name)
        arenagrind.spieler_merken(name, st)
        f = arenagrind.form                                   # eingesetzte Spieler mitziehen
        if self.alt_name and f["h1_name"] == self.alt_name:
            f["h1_name"], f["h1_string"] = name, st
            arenagrind.geaendert = True
        if self.alt_name and f["h2_name"] == self.alt_name:
            f["h2_name"], f["h2_string"] = name, st
            arenagrind.geaendert = True
        self.close()
        if self.slot:
            self.hub.arena_spieler_waehlen(self.slot, name, st)
        self.hub.fenster.arena_liste_fuellen()
        self.hub.info(ue("Spieler gespeichert") if not self.alt_name else ue("Spieler aktualisiert"))
        self.hub.fenster.aktualisieren()


class PlatzDialog(QDialog):
    """Wo GTA im kleinen Fenster steht: auf dem Bild der Monitore hinziehen (gilt sofort)."""

    def __init__(self, hub: Hub):
        super().__init__(hub.fenster)
        self.hub = hub
        self.setWindowTitle(ue("Platz für GTA"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        x, w, h = 22, 520, 230
        Text(self, x, 18, w, None, ue("Zieh GTA dahin, wo es beim AFK stehen soll"), groesse=11, gewicht=700, fg=F.WEISS)
        self.ansicht = MonitorAnsicht(self, x, 52, w, h, gtafenster.FENSTER_B, gtafenster.FENSTER_H)
        self.ansicht.verschoben.connect(self._neu)
        self.zurueck = Klein(self, x, 52 + h + 14, 32, ue("Zurücksetzen"), "↺")
        self.zurueck.geklickt.connect(self._zurueck)
        fertig = StartKnopf(self, 0, 52 + h + 12, 36, 10)
        fertig.setzen(ue("Fertig"), "ok")
        fertig.move(x + w - fertig.width(), fertig.y())
        fertig.geklickt.connect(self.accept)
        self.setFixedSize(w + 2 * x, 52 + h + 12 + 36 + 18)
        self._zeigen()

    def _zeigen(self) -> None:
        mons = gtafenster.monitore()
        self.ansicht.setzen(mons, gtafenster.ziel() or ((mons[0][0], mons[0][1]) if mons else None))
        self.zurueck.setzen(bool(gtafenster.gespeichert()))

    def _neu(self, x: int, y: int) -> None:
        self.hub.gta_platz_setzen(x, y)
        self._zeigen()

    def _zurueck(self) -> None:
        self.hub.gta_platz_zuruecksetzen()
        self.hub._platz_da()
        self._zeigen()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)


class VoraussetzungenDialog(QDialog):
    """Arena-Grind – Voraussetzungen: nummerierte Punkte statt eines Textblocks (Wunsch 12.12.: übersichtlicher)."""

    def __init__(self, hub: Hub):
        super().__init__(hub.fenster)
        self.setWindowTitle(ue("Arena-Grind – Voraussetzungen"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        en = sprache.aktiv == "en"
        x, y, w = 24, 20, 600

        def punkte(liste, fg, bg) -> int:
            yy = y
            zeile1 = zeilenhoehe(schrift(10))
            for i, (text, zusatz) in enumerate(liste, 1):
                Text(self, x, yy, 28, 28, str(i), groesse=10, gewicht=700, fg=fg, bg=bg, ausrichtung="mitte",
                     mitte=True)
                t = Text(self, x + 42, yy + (28 - zeile1) / 2, w - 42, None, text, groesse=10, umbruch=True)
                t.resize(t.width(), max(t.height(), t.heightForWidth(t.width())))
                unten = yy + (28 - zeile1) / 2 + t.height()
                if zusatz:
                    z = Text(self, x + 42, unten + 2, w - 42, None, zusatz, groesse=8, fg=F.LEISE, umbruch=True)
                    z.resize(z.width(), max(z.height(), z.heightForWidth(z.width())))
                    unten += 2 + z.height()
                yy = max(yy + 28, unten) + 10
            return yy

        Text(self, x, y, w, None, ue("VORAUSSETZUNGEN"), groesse=8, gewicht=600, fg=F.LEISE)
        y += 22
        y = punkte(arenagrind.VORAUSSETZUNGEN_EN if en else arenagrind.VORAUSSETZUNGEN, F.VIOLETT_HELL, F.VIOLETT_BG)
        y += 12
        Text(self, x, y, w, None, ue("FINDTEXT-STRING ERSTELLEN"), groesse=8, gewicht=600, fg=F.LEISE)
        y += 22
        y = punkte([(t, "") for t in (arenagrind.FINDTEXT_SCHRITTE_EN if en else arenagrind.FINDTEXT_SCHRITTE)],
                   F.BLAU_HELL, F.BLAU_BG)
        y += 10
        halb = (w - 8) // 2
        ft = Text(self, x, y, halb, 40, ue("FindText öffnen"), groesse=10, gewicht=700, fg=F.VIOLETT_HELL,
                  bg=F.VIOLETT_BG, ausrichtung="mitte", mitte=True)
        ok = Text(self, x + halb + 8, y, halb, 40, "OK", groesse=10, gewicht=700, fg=F.WEISS, bg=F.BTN_START,
                  ausrichtung="mitte", mitte=True)
        ft.geklickt.connect(hub.findtext_oeffnen)
        ok.geklickt.connect(self.accept)
        self.setFixedSize(w + 2 * x, y + 40 + 20)

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)
