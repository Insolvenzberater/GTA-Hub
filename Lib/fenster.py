"""Das Hub-Fenster, das Mini-Overlay und das Tray-Symbol.

Aufbau wie im alten Hub, Größe wählbar (860 x 620, 1600 x 900, 1920 x 1080 – siehe GROESSEN): links Steam-Konto und
Navigation, rechts die Seiten (Cashflow, Arena-Grind, Makros, Anti-Save, Konten, Einstellungen). Alle 500 ms wird die Anzeige aus dem
Zustand der Module neu gesetzt. Die Module laufen in eigenen Threads und hängen nicht am
Fenster – Sprachwechsel baut das Fenster einfach neu.
"""
import os
import subprocess
import threading
import time

from PySide6.QtCore import QObject, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QMenu, QSystemTrayIcon, QWidget

from Module import antisave, arenagrind, arenawar, cashflow, gtaeinstellungen, gtafenster, gtastart, konten, makros, nacht
from . import gta, ini, pfade, signale, sprache, timings, winapi, zeit
from .protokoll import protokoll
from .sprache import ue
from .ui import (F, Balken, Feld, InfoTipp, Liste, MonitorAnsicht, StringFeld, Text, auswahl, dunkel, frage, hinweis, schrift,
                 zeilenhoehe)

# Fenstergröße (Einstellungen -> Hub, Wunsch 12.12.). "klein" = das Fenster bis 1.0.0. In den großen bleiben Schrift,
# Knöpfe und Felder so groß wie dort, dazu kommt Freiraum – nur Listen und Textfelder wachsen mit (nicht strecken).
GROESSEN = {"klein": (860, 620), "mittel": (1600, 900), "gross": (1920, 1080)}
GAP = 11


def masse_setzen(name: str) -> None:
    """Maße für das nächste Bauen setzen (das offene Fenster bleibt, bis es neu gebaut wird)."""
    global GROESSE, BREITE, HOEHE, CX, CW, SP, GW, X1, X2, X3, HALB, XH, BY, OBEN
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
AKZENT = {"cashflow": F.GRUEN, "arena": F.VIOLETT, "makros": F.BLAU, "antisave": F.ROT, "konten": F.GELB,
          "debug": F.GRAU, "einstellungen": F.ORANGE}


class Bote(QObject):
    """Von Hintergrund-Threads in den Oberflächen-Thread."""
    info = Signal(str, int)
    meldung = Signal(str, str)
    aktualisieren = Signal()
    umschalten = Signal()
    neu_laden = Signal()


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


class Seite(QWidget):
    """Eine Seite rechts neben der Navigation (Koordinaten wie im ganzen Fenster)."""
    OX = 186

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setGeometry(self.OX, 0, BREITE - self.OX, HOEHE)
        self.hide()

    def text(self, x, y, w, h, text="", **k) -> Text:
        return Text(self, x - self.OX, y, w, h, text, **k)

    def knopf(self, x, y, w, text, bg, fg=F.WEISS, hoch=44, groesse=10) -> Text:
        return Text(self, x - self.OX, y, w, hoch, text, groesse=groesse, gewicht=700, fg=fg, bg=bg,
                    ausrichtung="mitte", mitte=True)

    def label(self, x, y, w, text) -> Text:
        return Text(self, x - self.OX, y, w, None, text, groesse=8, gewicht=600, fg=F.LEISE)

    def titel(self, text, unter, akzent) -> None:
        Text(self, CX - 12 - self.OX, OBEN + 4, 4, 42, "", bg=akzent)
        t = self.text(CX, OBEN, CW, None, text, groesse=17, gewicht=700, fg=F.TEXT)
        self.text(CX, OBEN + t.height(), CW, None, unter, groesse=9, fg=F.GEDIMMT)

    def fuss(self, text) -> Text:
        return self.text(CX, HOEHE - je(34, 46), CW, None, text, groesse=8, fg=F.LEISE)


# ==============================================================================
# HUB-FENSTER
# ==============================================================================

class HubFenster(QWidget):
    def __init__(self, hub: "Hub", seite: str = "cashflow", es_tab: str = "grund"):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowMinimizeButtonHint
                         | Qt.WindowType.WindowCloseButtonHint)
        self.hub = hub
        self.setWindowTitle("GTA Hub")
        self.setWindowIcon(hub.icon)
        self.setFixedSize(BREITE, HOEHE)
        self.setStyleSheet(f"HubFenster {{ background: #{F.BG}; }}")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.seite = ""
        self.es_tab = es_tab
        self.es_fuellt = False
        self.aw_sicht_key = ""
        self.stufen_sicht = None
        self.seiten = {}
        self.nacht_felder = []           # (skript, was, Feld) – Häkchen auf Cashflow + Arena
        self._seitenleiste()
        self._seite_cashflow()
        self._seite_arena()
        self._seite_makros()
        self._seite_antisave()
        self._seite_konten()
        self._seite_einstellungen()
        self._seite_debug()
        self.seite_zeigen(seite)

    # --------------------------------------------------------------------------
    # SEITENLEISTE
    # --------------------------------------------------------------------------
    def _seitenleiste(self) -> None:
        d = je(0, 16)                     # groß: alles etwas tiefer, auf Höhe der Seitentitel
        t = Text(self, 22, 20 + d, 150, None, "GTA HUB", groesse=14, gewicht=800, fg=F.TEXT)
        Text(self, 22, 20 + d + t.height(), 150, None, ue("Deine GTA-Skripte"), groesse=8, fg=F.LEISE)
        # Steam-Konto: oben, gut sichtbar. Klick = Auswahl wie ein Dropdown (Module\\konten.py)
        self.ko_balken = Text(self, 12, 72 + d, 3, 60, "", bg=AKZENT["konten"])
        self.ko_balken.hide()
        self.ko_box = Text(self, 16, 72 + d, 152, 60, "", bg=F.BG2)
        self.ko_label = Text(self, 26, 78 + d, 110, None, ue("STEAM-KONTO"), groesse=7, gewicht=600, fg=F.LEISE,
                             bg=F.BG2)
        self.ko_pfeil = Text(self, 144, 76 + d, 18, None, "▾", groesse=10, fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte")
        self.ko_punkt = Text(self, 26, 92 + d, 14, None, "○", groesse=10, gewicht=700, fg=F.GEDIMMT, bg=F.BG2)
        self.ko_name = Text(self, 40, 92 + d, 124, None, "", groesse=10, gewicht=700, fg=F.TEXT, bg=F.BG2,
                            kuerzen=True)
        self.ko_zeile = Text(self, 26, 112 + d, 138, None, "", groesse=8, fg=F.LEISE, bg=F.BG2, kuerzen=True)
        self.ko_teile = (self.ko_box, self.ko_label, self.ko_pfeil, self.ko_punkt, self.ko_name, self.ko_zeile)
        for w in self.ko_teile:
            w.geklickt.connect(self.hub.konto_menue)
        self.nav = {}
        schritt = je(40, 42)
        for i, (key, text) in enumerate((("cashflow", "Cashflow"), ("arena", "Arena-Grind"), ("makros", "Makros"),
                                         ("antisave", "Anti-Save"), ("debug", "Debug"), ("einstellungen", "Einstellungen"))):
            y = je(146, 168) + i * schritt
            balken = Text(self, 12, y, 3, 36, "", bg=AKZENT[key])
            balken.hide()
            nt = Text(self, 15, y, 133, 36, "   " + ue(text), groesse=10, gewicht=600, fg=F.GEDIMMT, bg=F.BG, mitte=True)
            np = Text(self, 148, y, 24, 36, "", groesse=9, gewicht=700, fg=F.AUS, bg=F.BG, ausrichtung="mitte", mitte=True)
            nt.geklickt.connect(lambda k=key: self.seite_zeigen(k))
            np.geklickt.connect(lambda k=key: self.seite_zeigen(k))
            self.nav[key] = (nt, np, balken)
        Text(self, 184, 0, 1, HOEHE, "", bg=F.LINIE)                    # Trennlinie


        # GTA umschalten (Wunsch 12.12.): deine Tastenfolgen von Hand – ausgegraut, was gerade nicht geht
        self.gta_voll = Text(self, 16, HOEHE - 236, 74, 32, ue("Vollbild"), groesse=9, gewicht=700,
                             fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_voll.setToolTip(ue("GTA zurück ins randlose Vollbild mit 120 FPS (deine Tastenfolge)"))
        self.gta_voll.geklickt.connect(lambda: self.hub.gta_modus_klick("vollbild"))
        self.gta_fen = Text(self, 94, HOEHE - 236, 74, 32, ue("Fenster"), groesse=9, gewicht=700,
                            fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_fen.setToolTip(ue("GTA ins Fenster 1024×768 mit 60 FPS (deine Tastenfolge)"))
        self.gta_fen.geklickt.connect(lambda: self.hub.gta_modus_klick("fenster"))
        self.gta_an = Text(self, 16, HOEHE - 196, 152, 32, ue("▶  GTA starten"), groesse=9, gewicht=700,
                           fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_an.geklickt.connect(self.hub.gta_starten_klick)
        self.gta_zu = Text(self, 16, HOEHE - 156, 152, 32, ue("⏻  GTA schließen"), groesse=9, gewicht=700,
                           fg=F.AUS, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.gta_zu.geklickt.connect(self.hub.gta_schliessen_klick)

        y = HOEHE - 83                    # Mini-Overlay-Knopf vorerst raus (Wunsch 11.12.) -> Rest rutscht runter
        self.pad_status = Text(self, 22, y, 150, None, "○  Controller", groesse=9, fg=F.GEDIMMT)
        self.pad_status.geklickt.connect(self.hub.controller_klick)
        y += self.pad_status.height() + 12
        self.oben = Text(self, 22, y, 150, None, "○  " + ue("Immer oben"), groesse=9, fg=F.GEDIMMT)
        self.oben.geklickt.connect(self.oben_klick)
        y += self.oben.height() + 8
        self.sprache_de = Text(self, 22, y, 26, None, "DE", groesse=9, fg=F.GEDIMMT)
        Text(self, 48, y, 14, None, "|", groesse=9, fg=F.AUS, ausrichtung="mitte")
        self.sprache_en = Text(self, 62, y, 26, None, "EN", groesse=9, fg=F.GEDIMMT, ausrichtung="mitte")
        self.sprache_de.geklickt.connect(lambda: self.hub.sprache_wechseln("de"))
        self.sprache_en.geklickt.connect(lambda: self.hub.sprache_wechseln("en"))

    def _nacht_zeile(self, s, wer: str) -> None:
        """Lüfter leise / Licht aus – je Skript eigen, direkt über den Start-Knöpfen (Module\\nacht.py)."""
        y = BY - je(28, 36)
        s.label(CX, y + 2, 90, ue("BEIM START"))
        for x, was in ((CX + 90, "luefter"), (CX + 230, "licht")):
            feld = s.text(x, y, 130, None, "", groesse=9, fg=F.GEDIMMT)
            feld.geklickt.connect(lambda w=was: self.hub.nacht_klick(wer, w))
            self.nacht_felder.append((wer, was, feld))

    # --------------------------------------------------------------------------
    # SEITE: Cashflow
    # --------------------------------------------------------------------------
    def _seite_cashflow(self) -> None:
        s = self.seiten["cashflow"] = Seite(self)
        s.titel("Cashflow", ue("Crew losschicken (Hangar, Lager, Agenten) · Safes abräumen · Anti-AFK"), AKZENT["cashflow"])
        y = je(86, 122, 130)
        self.status = s.text(CX, y, CW, None, ue("● Bereit"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        self.prog = Balken(s, CX - s.OX, y + self.status.height() + 10, GW, 6)

        self.kacheln = []

        def kachel(x, y, label, farbe=F.TEXT):
            lb = s.text(x, y, SP, None, ue(label), groesse=8, gewicht=600, fg=F.LEISE)
            w = s.text(x, y + lb.height() + 2, SP, None, "–", groesse=14, gewicht=600, fg=farbe)
            self.kacheln += [lb, w]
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

        y, h = je(312, 500, 664), 48
        s.label(CX, y, CW, "START")
        self.btn_direkt = s.knopf(X1, y + 18, SP, "▶  Cashflow", F.BG2, F.AUS, h, 11)
        self.btn_skip = s.knopf(X2, y + 18, SP, ue("⏭  Nach Cooldown"), F.BG2, F.AUS, h, 11)
        self.btn_gta = s.knopf(X3, y + 18, SP, "▶  GTA + Cashflow", F.BG2, F.AUS, h, 11)
        self.btn_direkt.geklickt.connect(lambda: self.hub.start_modus_klick("direkt"))
        self.btn_skip.geklickt.connect(lambda: self.hub.start_modus_klick("skip"))
        self.btn_gta.geklickt.connect(lambda: self.hub.start_modus_klick("gta"))
        self.start_hinweis = s.text(CX, y + 18 + h + 14, GW, 40, "", groesse=9, gewicht=600, fg=F.GEDIMMT, umbruch=True)
        self._nacht_zeile(s, "cashflow")

        self.btn_abbr = s.knopf(CX, BY, HALB, ue("✕  Run abbrechen"), F.BG2, F.AUS)
        self.btn_stopp = s.knopf(XH, BY, HALB, ue("■  Stoppen"), F.BG2, F.AUS)
        self.btn_abbr.geklickt.connect(self.hub.cashflow_abbr_klick)      # pausiert: Fortsetzen
        self.btn_stopp.geklickt.connect(lambda: (cashflow.stopp(), self.aktualisieren()))
        s.fuss(ue("Alle {1} min ein Run  ·  Safes jeden {2}. Run  ·  Anti-AFK alle {3}–{4} s (GTA im Hintergrund: "
                  "AFK nach 90 s)", cashflow.INTERVALL // 60000, cashflow.SAFE_ALLE, cashflow.AFK_MIN // 1000,
                  cashflow.AFK_MAX // 1000))

    # --------------------------------------------------------------------------
    # SEITE: Arena-Grind
    # --------------------------------------------------------------------------
    def _seite_arena(self) -> None:
        s = self.seiten["arena"] = Seite(self)
        s.titel(ue("Arena-Grind"), ue("AP farmen mit 2–3 Accounts · dein Arena-War-Skript, läuft im Hub mit"),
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
        self.aw_liste = Liste(s, CX - s.OX, y, CW, je(112, BY - 36 - 24 - y),   # groß: bis über „BEIM START“
                              ["Name", ue("Eingesetzt als"), ue("FindText-String")], je([170, 110, 326], [220, 150, 660]))
        self.aw_liste.itemDoubleClicked.connect(lambda it, _c: self.hub.spieler_dialog(it.text(0)))
        self.aw_liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.aw_liste.customContextMenuRequested.connect(self.hub.arena_liste_kontext)

        self._nacht_zeile(s, "arena")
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
        oben, hoch = je(130, 196, 214), je(300, 440, 560)
        for i, x in enumerate((X1, X2, X3)):
            bg = s.text(x, oben, SP, hoch, "", bg=F.BG2)
            name = s.text(x + 14, oben + 12, SP - 28, None, "", groesse=13, gewicht=700, fg=F.TEXT, bg=F.BG2,
                          kuerzen=True)
            marke = s.text(x + 14, oben + 42, SP - 28, None, "", groesse=9, gewicht=600, fg=F.GEDIMMT, bg=F.BG2)
            info = s.text(x + 14, oben + je(70, 80), SP - 28, je(132, hoch - 190), "", groesse=8, fg=F.GEDIMMT, bg=F.BG2, umbruch=True)
            haupt = s.text(x + 14, oben + hoch - 84, SP - 28, 28, "", groesse=8, gewicht=600, fg=F.LEISE, bg=F.BG2,
                           umbruch=True)
            knopf = s.knopf(x + 10, oben + hoch - 50, SP - 20, "", F.BG, F.AUS, 40, 9)
            name.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "name"))
            haupt.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "haupt"))
            knopf.geklickt.connect(lambda i=i: self.hub.konto_klick(i, "knopf"))
            self.ko_karten.append((bg, name, marke, info, haupt, knopf))
        s.text(CX, oben + hoch + je(12, 26), GW, je(60, 80), ue(
            "„Wechseln …“: „Jetzt neu starten“ schließt GTA, stellt Steam um und startet GTA – danach steuerst du "
            "selbst. „Später“: beim nächsten GTA-Start über den Hub. Steam wird dafür beendet, umgestellt und neu "
            "gestartet – ohne Passwort. "
            "GTA-Einstellungen (Pausenmenü, Tasten): was du in einem Profil änderst, gilt für alle, sobald GTA zu ist. "
            "Steam Input vom ★ Hauptkonto, wenn Steam zu ist (beim Wechsel)."),
            groesse=8, fg=F.LEISE, umbruch=True)
        s.fuss(ue("Name anklicken = umbenennen  ·  das GTA-Konto hängt fest am Steam-Konto  ·  nur Steam, nicht Epic"))

    def _akt_konto_feld(self) -> None:
        """Feld oben links: wer ist angemeldet, was ist für den nächsten GTA-Start vorgemerkt."""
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
        name = (("★ " if k["haupt"] else "") + k["name"]) if k else ue("Niemand angemeldet")
        tipp = ue("Klicken: Konto wechseln – jetzt oder beim nächsten GTA-Start")
        if konten.status:
            zeile, zf = konten.status, F.GELB
        elif offen:
            zeile, zf = "→ " + nk["name"], F.BLAU
            tipp = ue("Nächster GTA-Start über den Hub: {1}", nk["name"]) + "\n" + tipp
        elif not laeuft:
            zeile, zf = ue("Steam ist zu"), F.LEISE
        elif k and k["gta_zuletzt"]:
            zeile, zf = ue("GTA {1} h  ·  {2} Runs", k["gta_minuten"] // 60, k["runs"]), F.LEISE
        else:
            zeile, zf = "", F.LEISE
        aktiv = self.seite == "konten"
        bg = F.AKTIV if aktiv else F.BG2
        self.ko_box.farbe(F.TEXT, bg)
        self.ko_label.farbe(F.LEISE, bg)
        self.ko_pfeil.farbe(F.TEXT if aktiv else F.GEDIMMT, bg)
        self.ko_punkt.farbe(pf, bg)
        self.ko_punkt.setzen(punkt)
        self.ko_name.farbe(F.TEXT, bg)
        self.ko_name.setzen(name)
        self.ko_zeile.farbe(zf, bg)
        self.ko_zeile.setzen(zeile)
        if self.ko_box.toolTip() != tipp:
            for w in self.ko_teile:
                w.setToolTip(tipp)
        if self.ko_balken.isHidden() == aktiv:
            self.ko_balken.setVisible(aktiv)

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
        for i, teile in enumerate(self.ko_karten):
            k = alle[i] if i < len(alle) else None
            self.ko_logins[i] = k["login"] if k else ""
            for w in teile:
                if w.isHidden() == bool(k):
                    w.setVisible(bool(k))
            if not k:
                continue
            _bg, name, marke, info, haupt, knopf = teile
            ist_aktiv = bool(a) and a["login"] == k["login"]
            vorgemerkt = offen and nk["login"] == k["login"]
            name.setzen(("★ " if k["haupt"] else "") + k["name"])
            if ist_aktiv:
                m, mf = ue("● Gerade angemeldet"), F.GRUEN
            elif vorgemerkt:
                m, mf = ue("→ Nächster GTA-Start"), F.BLAU
            elif not k["gemerkt"]:
                m, mf = ue("✕ In Steam nicht gespeichert"), F.ROT
            else:
                m, mf = ue("○ Bereit zum Wechseln"), F.GEDIMMT
            marke.farbe(mf, F.BG2)
            marke.setzen(m)
            zeilen = [ue("Steam: {1}", k["login"]), ue("Steam-Name: {1}", k["persona"]),
                      ue("GTA: {1} h  ·  zuletzt {2}", k["gta_minuten"] // 60, konten.datum(k["gta_zuletzt"]))
                      if k["gta_zuletzt"] else ue("GTA: nie gespielt"),
                      ue("GTA-Profil: {1}", k["profil"] or ue("noch unbekannt")),
                      ue("Arena-Spieler: gespeichert") if k["arena"] else ue("Arena-Spieler: –"),
                      ue("Über den Hub: {1}", konten.datum(k["gestartet"]) or ue("noch nie")),
                      ue("Cashflow-Runs: {1}", k["runs"])]
            info.setzen("\n".join(zeilen))
            haupt.farbe(F.GELB if k["haupt"] else F.LEISE, F.BG2)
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
                kt, fg, bgc = ue("Wechseln …"), F.WEISS, F.BTN_START
            knopf.setzen(kt)
            knopf.farbe(fg, bgc)

    # --------------------------------------------------------------------------
    # SEITE: Makros
    # --------------------------------------------------------------------------
    def _seite_makros(self) -> None:
        s = self.seiten["makros"] = Seite(self)
        s.titel(ue("Makros"), ue("F-Tasten fürs Interaktionsmenü · F1–F3 1:1 aus GTAHotkeys.ahk · F5/F6 Sparrow · "
                                  "M3 Instant Stop"), AKZENT["makros"])
        self.hk_status = s.text(CX, je(86, 122, 130), CW, None, ue("● An"), groesse=15, gewicht=700, fg=F.GEDIMMT)
        y = je(140, 196, 214)
        for taste, text in makros.LISTE:
            s.text(CX, y, 64, 40, taste, groesse=12, gewicht=700, fg=F.BLAU_HELL, bg=F.BLAU_BG,
                   ausrichtung="mitte", mitte=True)
            s.text(CX + 80, y, GW - 80, 40, ue(text), groesse=11, fg=F.TEXT, mitte=True)
            y += je(46, 74, 98)
        s.text(CX, y + je(6, 12), GW, je(34, 40), ue("Greift nur, wenn GTA läuft – sonst bleiben die F-Tasten für andere Programme "
                                      "frei. M3 (mittlere Maustaste) nur, solange GTA vorne ist. Pausiert, solange "
                                      "Arena-Grind läuft; während Cashflow kassiert, werden Makros übersprungen."),
               groesse=8, fg=F.LEISE, umbruch=True)
        s.label(CX, BY - 18, CW, ue("MAKROS"))
        self.hk_an = s.knopf(CX, BY, HALB, ue("An"), F.BG2, F.LEISE)
        self.hk_aus = s.knopf(XH, BY, HALB, ue("Aus"), F.BG2, F.LEISE)
        self.hk_an.geklickt.connect(lambda: self.hub.makros_setzen(True))
        self.hk_aus.geklickt.connect(lambda: self.hub.makros_setzen(False))
        s.fuss(ue("Jeder Tastendruck steht im Protokoll (Daten\\hub-protokoll.txt)"))

    # --------------------------------------------------------------------------
    # SEITE: Anti-Save
    # --------------------------------------------------------------------------
    # Ablauf und Heist-Liste: Stand Dezember 2026, aus VaultOps (gtao-heist-toolkit) + r/gtaglitches
    AS_SCHRITTE = (
        "Einmalig, wenn die Vorbereitungen fertig sind (Anti-Save AUS): Alt+F4 → Esc (Speichern erzwingen), "
        "in den Story-Modus und zurück zu GTA Online.\n"
        "1.  Im Finale kurz vor der Auszahlungs-Zwischensequenz: F9 – Anti-Save AN.\n"
        "2.  Nach der Auszahlung, zurück im Freeroam: in den Story-Modus wechseln (Anti-Save bleibt an).\n"
        "3.  Story-Modus fertig geladen: F9 – Anti-Save AUS. Zurück zu GTA Online.\n"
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
        s.titel("Anti-Save", ue("GTA kann nicht speichern → Heist-Finale nochmal spielen  ·  F9 = an/aus"),
                AKZENT["antisave"])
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
    # SEITE: GTA-Einstellungen
    # --------------------------------------------------------------------------
    def _seite_einstellungen(self) -> None:
        s = self.seiten["einstellungen"] = Seite(self)
        s.titel(ue("GTA-Einstellungen"), ue("Deine settings.xml – sicher im Hub gespeichert, nach jedem Hub-Start "
                                            "wieder hergestellt"), AKZENT["einstellungen"])
        self.es_grund, self.es_erw, self.es_seg, self.es_feld = [], [], [], {}
        ty = je(74, 112, 120)
        self.es_tab_grund = s.text(CX, ty, 130, 32, ue("Grundlegend"), groesse=9, gewicht=700, fg=F.GEDIMMT,
                                   bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_tab_erw = s.text(CX + 138, ty, 130, 32, ue("Erweitert"), groesse=9, gewicht=700, fg=F.GEDIMMT,
                                 bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_tab_grund.geklickt.connect(lambda: self.es_tab_wechsel("grund"))
        self.es_tab_erw.geklickt.connect(lambda: self.es_tab_wechsel("erw"))
        self.es_tab_hub = s.text(CX + 276, ty, 130, 32, "Hub", groesse=9, gewicht=700, fg=F.GEDIMMT,
                                 bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_tab_hub.geklickt.connect(lambda: self.es_tab_wechsel("hub"))
        self.es_status = s.text(CX, je(118, 164, 176), CW, None, "", groesse=9, gewicht=600, fg=F.GEDIMMT)
        y0 = je(156, 222, 246)                 # Beginn der Felder unter Reitern + Status

        # Reiter „Hub“: Fenstergröße
        self.es_hub = [s.label(CX, y0 - 28, CW, ue("FENSTERGRÖSSE"))]
        hy = y0 - 10
        self.es_groesse = []
        for x, name, unter in ((X1, "klein", "Kompakt – wie bis Version 1.0.0"), (X2, "mittel", "Standard"),
                               (X3, "gross", "Für große Bildschirme")):
            k = s.text(x, hy, SP, 44, groesse_text(name), groesse=11, gewicht=700, fg=F.GEDIMMT, bg=F.BG2,
                       ausrichtung="mitte", mitte=True)
            k.geklickt.connect(lambda n=name: self.hub.groesse_wechseln(n))
            self.es_groesse.append((k, name))
            self.es_hub += [k, s.text(x, hy + 50, SP, None, ue(unter), groesse=8, fg=F.LEISE, ausrichtung="mitte")]
        self.es_hub.append(s.text(CX, hy + je(86, 96), GW, 40, ue("Der Hub baut sich sofort in der neuen Größe auf, laufende "
                                                      "Skripte laufen weiter. Ausgegraut = passt nicht auf deinen "
                                                      "Bildschirm."), groesse=8, fg=F.LEISE, umbruch=True))
        # GTA-Fenster beim Cashflow: Platz auf deinen Monitoren (Wunsch 12.12.) – Rechteck mit der Maus ziehen
        my = hy + je(140, 160, 170)
        self.es_hub.append(s.label(CX, my, CW, ue("GTA-FENSTER BEIM CASHFLOW")))
        self.es_mon_reset = s.text(CX + GW - 150, my - 8, 150, 26, ue("Zurücksetzen"), groesse=8, gewicht=700,
                                   fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte", mitte=True)
        self.es_mon_reset.geklickt.connect(self.hub.gta_platz_zuruecksetzen)
        self.es_mon = MonitorAnsicht(s, CX - s.OX, my + 24, GW, je(190, 400, 540), gtafenster.FENSTER_B, gtafenster.FENSTER_H)
        self.es_mon.verschoben.connect(self.hub.gta_platz_setzen)
        self.es_mon_text = s.text(CX, my + 24 + je(190, 400, 540) + 8, GW, 36, "", groesse=8, fg=F.LEISE, umbruch=True)
        self.es_hub += [self.es_mon_reset, self.es_mon, self.es_mon_text]

        def g(w):
            self.es_grund.append(w)
            return w

        def es_label(x, y, w, text):
            return g(s.label(x, y, w, ue(text)))

        def es_feld(x, y, w, key):
            ed = g(Feld(s, x - s.OX, y, w, 28, nur_zahlen=True))
            ed.textChanged.connect(lambda txt, k=key: self.es_feld_aenderung(k, txt))
            self.es_feld[key] = ed

        def es_segment(x, y, w, key, wert, text):
            sc = g(s.text(x, y, w, 32, ue(text), groesse=9, gewicht=600, fg=F.GEDIMMT, bg=F.BG2,
                          ausrichtung="mitte", mitte=True))
            sc.geklickt.connect(lambda: self.es_segment_klick(key, wert))
            self.es_seg.append((sc, key, wert))
        paar, seg_w = (SP - 8) // 2, (GW - 24) // 4
        y1, y2, y3 = y0, y0 + je(70, 140, 190), y0 + je(142, 280, 380)   # Auflösung · Anzeigemodus · VSync
        es_label(X1, y1, SP, "AUFLÖSUNG")
        es_label(X2, y1, SP, "BILDRATE (HZ)")
        es_label(X3, y1, SP, "FPS-LIMIT")
        fw = je(88, 160)                                          # Zahlenfelder
        es_feld(X1, y1 + 18, fw, "Breite")
        g(s.text(X1 + fw, y1 + 23, 18, None, "×", groesse=10, fg=F.GEDIMMT, ausrichtung="mitte"))
        es_feld(X1 + fw + 18, y1 + 18, fw, "Hoehe")
        es_feld(X2, y1 + 18, je(100, 160), "Hz")
        es_feld(X3, y1 + 18, je(100, 160), "Fps")
        es_label(CX, y2, CW, "ANZEIGEMODUS")
        for i, t in enumerate(["Vollbild", "Fenster", "Randloses Fenster", "Randlos Vollbild"]):
            es_segment(CX + i * (seg_w + 8), y2 + 18, seg_w, "Modus", str(i), t)
        es_label(X1, y3, SP, "VSYNC")
        es_label(X2, y3, SP, "PAUSE IM HINTERGRUND")
        es_label(X3, y3, SP, "RAYTRACING")
        es_segment(X1, y3 + 18, paar, "VSync", "0", "Aus")
        es_segment(X1 + paar + 8, y3 + 18, paar, "VSync", "1", "An")
        g(s.text(X2, y3 + 18, SP, 32, ue("Immer aus – im Hintergrund stumm"), groesse=9, fg=F.GEDIMMT, mitte=True))
        es_segment(X3, y3 + 18, paar, "RT", "false", "Aus")
        es_segment(X3 + paar + 8, y3 + 18, paar, "RT", "true", "An")
        g(s.text(CX, y3 + je(74, 110, 140), GW, je(34, 40), ue("Alles andere steht unter „Erweitert“. Beim GTA-Start setzt der Hub kurz "
                                     "1920×1080, randloses Fenster und 60 FPS – danach kommen genau diese Werte zurück."),
                 groesse=8, fg=F.LEISE, umbruch=True))

        ey = je(462, BY - 64)                                     # Feld „Wert setzen“
        self.es_liste = Liste(s, CX - s.OX, je(150, y0), CW, ey - 12 - je(150, y0),
                              [ue("Bereich"), ue("Einstellung"), ue("Wert")], je([100, 360, 140], [160, 560, 300]))
        self.es_liste.itemSelectionChanged.connect(self.es_liste_auswahl)
        self.es_wert = Feld(s, CX - s.OX, ey, CW - 132, 28)
        self.es_setzen = s.knopf(CX + CW - 124, ey, 124, ue("Wert setzen"), F.BTN_NORM, F.TEXT, 28)
        self.es_setzen.geklickt.connect(self.es_setzen_klick)
        self.es_erw += [self.es_liste, self.es_wert, self.es_setzen]

        self.es_speichern = s.knopf(X1, BY, SP, ue("Speichern"), F.BTN_START)
        self.es_verwerfen = s.knopf(X2, BY, SP, ue("Verwerfen"), F.BTN_NORM, F.TEXT)
        es_ordner = s.knopf(X3, BY, SP, ue("Datei zeigen"), F.BTN_NORM, F.TEXT)
        self.es_xml = [self.es_status, self.es_speichern, self.es_verwerfen, es_ordner]   # nicht im Reiter „Hub“
        self.es_speichern.geklickt.connect(self.es_speichern_klick)
        self.es_verwerfen.geklickt.connect(self.es_verwerfen_klick)
        es_ordner.geklickt.connect(lambda: subprocess.Popen(["explorer.exe", "/select,", gtaeinstellungen.DATEI]))
        s.fuss(ue("Grundlegend: die wichtigsten Werte  ·  Erweitert: alles aus der settings.xml  ·  Hub: Fenstergröße"))

    # --------------------------------------------------------------------------
    # SEITE: Debug – Tastenfolgen + Timings (Wunsch 12.12.)
    # --------------------------------------------------------------------------
    # Dropdown „Tastenfolgen“: (Gruppe, [(Liste, Name)]). db_bereich = was die Liste zeigt.
    @staticmethod
    def db_reiter_liste() -> tuple:
        """(Gruppe, [(Liste, Name)]) – Makros kommen aus timings.MAKRO_REITER (neue Reiter erscheinen von selbst)."""
        return (("Allgemein", (("allgemein", "Vollbild / Fenster"),)),
                ("AFK-Skripte", (("cashflow", "Cashflow"), ("arena", "Arena War"))),
                ("Makros", tuple(("makros:" + k, n) for k, n, _g in timings.MAKRO_REITER)))

    def db_reiter_name(self, bereich: str) -> tuple:
        """-> (Gruppe, Name) einer Liste fürs Dropdown-Feld"""
        for g, liste in self.db_reiter_liste():
            for k, n in liste:
                if k == bereich:
                    return g, n
        return "", bereich

    def _seite_debug(self) -> None:
        s = self.seiten["debug"] = Seite(self)
        s.titel("Debug", ue("Tastenfolgen und Timings – Änderungen gelten sofort beim nächsten Ablauf"), AKZENT["debug"])
        self.db_satz = timings.fps_jetzt()
        self.db_bereich = "allgemein"
        self.db_zeilen = []                       # je Zeile der Liste: (Art, id, Schritt-Index, Satz)
        ky = je(70, 104, 112)                     # Dropdown „Tastenfolgen“ (wie das Steam-Konto oben links)
        dw = je(230, 380)
        self.db_box = s.text(CX, ky, dw, 46, "", bg=F.BG2)
        db_label = s.text(CX + 12, ky + 5, dw - 40, None, ue("TASTENFOLGEN"), groesse=7, gewicht=600, fg=F.LEISE,
                          bg=F.BG2)
        db_pfeil = s.text(CX + dw - 28, ky + 12, 18, None, "▾", groesse=11, fg=F.GEDIMMT, bg=F.BG2, ausrichtung="mitte")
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
        self.db_info = s.text(ix, ty - 7, CX + CW - ix, 46, "", groesse=8, fg=F.LEISE, mitte=True, umbruch=True)
        ly = ky + 58
        ey = BY - 52                               # Bearbeiten-Zeile über den Knöpfen
        self.db_liste = Liste(s, CX - s.OX, ly, CW, ey - 12 - ly,
                              [ue("Folge"), "#", ue("Taste"), ue("Anzahl"), ue("Halten (ms)"), ue("Pause (ms)")],
                              je([230, 34, 86, 60, 86, 70], [440, 50, 150, 110, 130, 120]))
        self.db_liste.itemSelectionChanged.connect(self.db_auswahl)
        self.db_liste.setUniformRowHeights(False)          # Abstandszeilen zwischen den Folgen sind niedriger
        self.db_arena = s.text(CX, ly + 10, GW, 80, ue(
            "Arena War ist noch nicht einstellbar: Dort hängen die Zeiten an der Bilderkennung und an Abzweigungen "
            "(über 60 Stellen im Ablauf, 1:1 aus deinem Arena-War-Skript). Sag Bescheid, wenn du das auch willst – "
            "dann ziehe ich sie nach und nach hierher."), groesse=9, fg=F.GEDIMMT, umbruch=True)
        fw = je(90, 120)
        self.db_felder, db_labels = [], []
        x = CX
        for text in ("Anzahl", "Halten (ms)", "Pause (ms)"):
            db_labels.append(s.label(x, ey - 2, fw, ue(text).upper()))
            f = Feld(s, x - s.OX, ey + 14, fw, 28, nur_zahlen=True)
            f.returnPressed.connect(self.db_uebernehmen)
            self.db_felder.append(f)
            x += fw + 8
        self.db_setzen = s.knopf(x, ey + 14, je(110, 140), ue("Übernehmen"), F.BTN_NORM, F.TEXT, 28)
        self.db_setzen.geklickt.connect(self.db_uebernehmen)
        self.db_auswahl_text = s.text(x + je(118, 150), ey + 14, CX + CW - x - je(118, 150), 28, "", groesse=8,
                                      fg=F.LEISE, mitte=True, kuerzen=True)
        self.db_folge_zurueck = s.knopf(X1, BY, SP, ue("Folge zurücksetzen"), F.BTN_NORM, F.TEXT)
        self.db_alle_zurueck = s.knopf(X2, BY, SP, ue("Alles hier zurücksetzen"), F.BTN_NORM, F.TEXT)
        db_datei = s.knopf(X3, BY, SP, ue("Datei zeigen"), F.BTN_NORM, F.TEXT)
        self.db_folge_zurueck.geklickt.connect(self.db_folge_zuruecksetzen)
        self.db_alle_zurueck.geklickt.connect(self.db_alle_zuruecksetzen)
        db_datei.geklickt.connect(lambda: subprocess.Popen(["explorer.exe", "/select,", timings.DATEI])
                                  if os.path.exists(timings.DATEI) else self.hub.info(ue("Noch nichts geändert – "
                                                                                         "es gibt noch keine Datei")))
        self.db_bearbeiten = self.db_felder + db_labels + [self.db_setzen, self.db_auswahl_text, self.db_folge_zurueck]
        s.fuss(ue("✎ = von dir geändert  ·  Makros: AutoHotkey-Zeiten (1 ms ≈ 15,6 ms)"))

    # Abschnitte je Reiter: (Titel, Satz, Untertitel, [(id, Name)]). Wo GTAs FPS feststehen, ist der Satz fest.
    def db_gruppen(self) -> list:
        """Untergruppen der Liste: (Überschrift, Satz, Zusatz, [(id, Name)])."""
        if self.db_bereich == "allgemein":
            def schritte(richtung, umstellen):
                return [("fenster.anfang", "1. Menü öffnen bis Bildschirmtyp"),
                        ("fenster." + richtung, "2. " + umstellen),
                        ("fenster.warnung", "3. Leertaste → warten bis Hinweis „Verbindungsabbrüche“ (dann Enter)"),
                        ("fenster.nach_umstellen", "4. GTA hat umgestellt → warten bis „Einstellungen beibehalten?“"),
                        ("fenster.behalten", "5. Beibehalten und raus aus dem Menü"),
                        ("fenster.verwerfen", "Nur falls GTA nicht umstellt: raus aus dem Menü")]
            return [("Ins Fenster 1024×768", timings.FENSTER_SATZ["rein"], "startet im randlosen Vollbild mit 120 FPS",
                     schritte("rein", "Fenstermodus, kleinste Auflösung, FPS 120 → 60")),
                    ("Zurück ins Vollbild", timings.FENSTER_SATZ["raus"], "startet im Fenster mit 60 FPS",
                     schritte("raus", "Randloses Vollbild, FPS 60 → 120"))]
        if self.db_bereich == "cashflow":
            z = self.db_satz
            return [("Vorbereitung", z, "GTA nach vorne holen, offene Menüs schließen",
                     [("cashflow.fokus", "Warten nach dem Holen von GTA"),
                      ("cashflow.fokus_minimiert", "… zusätzlich, wenn GTA minimiert war"),
                      ("cashflow.anfang", "Offene Menüs schließen")]),
                    ("Personal bestellen", z, "jeder Run: Hangar, Lagerhaus 1–5, Kautionsbüro",
                     [("cashflow.run", "Handy → Vinewood-Club-App → Personal")]),
                    ("Safes leeren", z, "jeder 5. Run: 7 Safes",
                     [("cashflow.safes", "Handy → Vinewood-Club-App → Safes")]),
                    ("Anti-AFK", z, "zwischen den Runs alle 45–75 s",
                     [("cashflow.afk_rein", "Warten nach dem Holen von GTA"),
                      ("cashflow.afk", "Menüs zu, vor und zurück laufen")])]
        if self.db_bereich.startswith("makros:"):          # Reiter aus timings.MAKRO_REITER
            n = {e[0]: e[1] for e in timings.BEREICHE["makros"]}
            for key, _name, gruppen in timings.MAKRO_REITER:
                if "makros:" + key == self.db_bereich:
                    return [(titel, timings.MAKRO_SATZ, zusatz, [(i, n[i]) for i in ids]) for titel, zusatz, ids in gruppen]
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
            self.hub.info(self.db_satz_fest(), 2500)
            return
        self.db_satz = satz
        self.db_fuellen()

    def db_menue(self) -> None:
        """Dropdown „Tastenfolgen“ unter dem Feld öffnen – ein zweiter Klick aufs Feld schließt es."""
        if dropdown_zu_gerade("tastenfolgen"):
            return
        dropdown_zeigen("tastenfolgen", self.db_menue_bauen(), self.db_box)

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

        def zeile(art, werte, id_="", idx=None, satz=""):
            zeilen.append(werte)
            self.db_zeilen.append((art, id_, idx, satz))

        for gi, (titel, satz, unter, eintraege) in enumerate(self.db_gruppen()):
            if titel:
                if gi:
                    zeile("abstand", ("",) * 6)
                zeile("gruppe", (f"{ue(titel)}   ·   {ue(unter)}", "", "", "", "", ""))
            for ei, (id_, name) in enumerate(eintraege):
                w = timings.holen(id_, satz)
                mark = "  ✎" if timings.geaendert(id_, satz) else ""
                if ei or titel:
                    zeile("abstand", ("",) * 6)
                if isinstance(w, int):
                    zeile("wert", (ue(name) + mark, "", ue("warten"), "", "", w), id_, None, satz)
                    continue
                zeile("kopf", (ue(name) + mark, "", "", "", "", f"≈ {timings.dauer(w) / 1000:.1f} s"), id_, None, satz)
                for i, (taste, n, h, pz) in enumerate(w, 1):
                    zeile("schritt", ("", i, taste or ue("warten"), n if taste else "", h if taste else "", pz),
                          id_, i - 1, satz)
        self.db_liste.fuellen(zeilen)
        fett = self.db_liste.font()
        fett.setBold(True)
        farben = {"gruppe": (F.BLAU_BG, F.BLAU_HELL), "kopf": (F.AKTIV, F.TEXT), "wert": (F.AKTIV, F.TEXT)}
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            it = self.db_liste.topLevelItem(i)
            if art == "abstand":
                it.setFlags(Qt.ItemFlag.NoItemFlags)
                for c in range(6):
                    it.setSizeHint(c, QSize(0, 8))
            elif art in farben:
                bg, fg = farben[art]
                for c in range(6):
                    it.setBackground(c, QBrush(QColor("#" + bg)))
                    it.setForeground(c, QBrush(QColor("#" + fg)))
                    it.setFont(c, fett)
                if art == "gruppe":
                    it.setFlags(Qt.ItemFlag.NoItemFlags)
                    it.setFirstColumnSpanned(True)
            if halten and (id_, idx, satz) == halten:
                self.db_liste.setCurrentItem(it)
        if not halten:
            self.db_liste.scrollToTop()
            for f in self.db_felder:
                f.clear()
            self.db_auswahl_text.setzen("")
        self.aktualisieren()

    def db_gewaehlt(self):
        """-> (Art, id, Index, Satz) der gewählten Zeile oder None"""
        it = self.db_liste.currentItem()
        if not it or not it.isSelected():
            return None
        i = self.db_liste.indexOfTopLevelItem(it)
        g = self.db_zeilen[i] if 0 <= i < len(self.db_zeilen) else None
        return g if g and g[0] in ("kopf", "schritt", "wert") else None

    def db_name(self, id_: str) -> str:
        for _t, _s, _u, eintraege in self.db_gruppen():
            for i, n in eintraege:
                if i == id_:
                    return ue(n)
        return id_

    def db_auswahl(self) -> None:
        g = self.db_gewaehlt()
        for f in self.db_felder:
            f.clear()
        if not g:
            self.db_auswahl_text.setzen("")
            self.aktualisieren()
            return
        art, id_, idx, satz = g
        w = timings.holen(id_, satz)
        if art == "wert":
            self.db_felder[2].setText(str(w))
            self.db_auswahl_text.setzen(self.db_name(id_))
        elif art == "schritt":
            taste, n, h, pz = w[idx]
            if taste:
                self.db_felder[0].setText(str(n))
                self.db_felder[1].setText(str(h))
            self.db_felder[2].setText(str(pz))
            self.db_auswahl_text.setzen(f"{self.db_name(id_)} · {idx + 1}: {taste or ue('warten')}")
        else:
            self.db_auswahl_text.setzen(self.db_name(id_) + " – " + ue("einen Schritt darunter anklicken"))
        self.aktualisieren()

    def db_uebernehmen(self) -> None:
        g = self.db_gewaehlt()
        if not g or g[0] == "kopf":
            self.hub.info(ue("Erst oben einen Schritt anklicken"))
            return
        art, id_, idx, satz = g
        try:
            werte = [int(f.text()) if f.text().strip() else None for f in self.db_felder]
        except ValueError:
            self.hub.info(ue("Nur ganze Zahlen (Millisekunden)"))
            return
        if werte[2] is None or werte[2] > 120000 or any(v is not None and v > 120000 for v in werte[:2]):
            self.hub.info(ue("Pause fehlt oder ist zu groß (höchstens 120000 ms)"))
            return
        if art == "wert":
            timings.setzen(id_, satz, werte[2])
        else:
            taste, n, h, _pz = timings.holen(id_, satz)[idx]
            anzahl = werte[0] if (taste and werte[0]) else n
            halten = werte[1] if (taste and werte[1] is not None) else h
            if anzahl > 50:
                self.hub.info(ue("Höchstens 50 Mal"))
                return
            timings.schritt_setzen(id_, satz, idx, anzahl, halten, werte[2])
        protokoll(f"Debug: Timing {id_} ({satz} FPS) geändert")
        self.hub.info(ue("Übernommen – gilt ab dem nächsten Ablauf"), 2000)
        self.db_fuellen(halten=(id_, idx, satz))

    def db_folge_zuruecksetzen(self) -> None:
        g = self.db_gewaehlt()
        if not g:
            self.hub.info(ue("Erst oben eine Folge oder einen Schritt anklicken"))
            return
        _art, id_, _idx, satz = g
        if not timings.geaendert(id_, satz):
            self.hub.info(ue("Diese Folge ist schon auf Standard"))
            return
        timings.zuruecksetzen(id_, satz)
        protokoll(f"Debug: Timing {id_} ({satz} FPS) zurückgesetzt")
        self.db_fuellen(halten=(id_, None, satz))

    def db_alle_zuruecksetzen(self) -> None:
        """Alles auf diesem Reiter (so wie er gerade angezeigt wird) auf Standard."""
        paare = {(id_, satz) for _t, satz, _u, eintraege in self.db_gruppen() for id_, _n in eintraege}
        geaendert = [(i, z) for i, z in paare if timings.geaendert(i, z)]
        if not geaendert:
            self.hub.info(ue("Hier ist schon alles auf Standard"))
            return
        reiter = ue(self.db_reiter_name(self.db_bereich)[1])
        if not frage(self, ue("Alles zurücksetzen"), ue("Alle Timings unter „{1}“ auf Standard zurücksetzen?", reiter),
                     warnung=True, nein_vorwahl=True):
            return
        for i, z in geaendert:
            timings.zuruecksetzen(i, z)
        protokoll(f"Debug: alle Timings unter {self.db_bereich} zurückgesetzt")
        self.db_fuellen()

    def _akt_debug(self) -> None:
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
        g = self.db_gewaehlt() if not self.db_liste.isHidden() else None
        for w in self.db_bearbeiten + [self.db_alle_zurueck]:
            w.setVisible(self.db_bereich != "arena")
        kann = bool(g) and g[0] != "kopf"
        self.db_setzen.farbe(F.TEXT if kann else F.AUS, F.BTN_NORM if kann else F.BG2)
        taste = bool(g) and g[0] == "schritt" and bool(timings.holen(g[1], g[3])[g[2]][0])
        for f in self.db_felder[:2]:
            f.setEnabled(taste)                       # nur echte Tasten haben Anzahl/Halten
        self.db_felder[2].setEnabled(kann)

    # --------------------------------------------------------------------------
    # SEITENWECHSEL + EINSTELLUNGEN
    # --------------------------------------------------------------------------
    def seite_zeigen(self, name: str) -> None:
        for k, w in self.seiten.items():
            w.setVisible(k == name)
        self.seite = name
        self.aw_sicht_key = ""
        self.stufen_sicht = None
        if name == "arena":
            self.arena_liste_fuellen()
        if name == "debug":
            self.db_fuellen()
        if name == "einstellungen":
            if not gtaeinstellungen.geaendert:          # frisch aus der Datei (evtl. im Spiel geändert)
                gtaeinstellungen.abgleichen()
                gtaeinstellungen.laden()
            self.es_formular_fuellen()
            self.es_liste_fuellen()
            self.es_tab_wechsel(self.es_tab)
        self.aktualisieren()

    def es_tab_wechsel(self, tab: str) -> None:
        self.es_tab = tab
        if self.seite != "einstellungen":
            return
        for w in self.es_grund:
            w.setVisible(tab == "grund")
        for w in self.es_erw:
            w.setVisible(tab == "erw")
        for w in self.es_hub:
            w.setVisible(tab == "hub")
        for w in self.es_xml:
            w.setVisible(tab != "hub")
        if tab == "erw":
            self.es_liste_fuellen()
        if tab == "hub":
            self.es_mon_fuellen()
        self.aktualisieren()

    def es_mon_fuellen(self) -> None:
        mons = gtafenster.monitore()
        pos = gtafenster.ziel() or ((mons[0][0], mons[0][1]) if mons else None)
        self.es_mon.setzen(mons, pos)
        if gtafenster.gespeichert() and gtafenster.ziel() == gtafenster.gespeichert():
            t = ue("Hierhin schiebt der Hub GTA beim Cashflow-Start (Fenster 1024×768). Ziehen = neuer Platz, "
                   "wird sofort gespeichert.")
        elif gtafenster.ziel():
            t = ue("Standard: oben links auf dem 2. Monitor. Zieh das Fenster dahin, wo du es haben willst – "
                   "wird sofort gespeichert.")
        else:
            t = ue("Nur ein Monitor: ohne eingestellten Platz bleibt GTA beim Cashflow, wie es ist. Zieh das "
                   "Fenster dahin, wo du es haben willst – wird sofort gespeichert.")
        self.es_mon_text.setzen(t)
        self.es_mon_reset.farbe(F.TEXT if gtafenster.gespeichert() else F.AUS, F.BTN_NORM if gtafenster.gespeichert() else F.BG2)

    def es_formular_fuellen(self) -> None:
        self.es_fuellt = True
        for key, ed in self.es_feld.items():
            b, n = gtaeinstellungen.GRUND[key]
            ed.setText(gtaeinstellungen.wert(b, n))
        self.es_fuellt = False

    def es_liste_fuellen(self) -> None:
        self.es_liste.fuellen((e.bereich, e.name, e.wert) for e in gtaeinstellungen.eintraege)
        self.es_wert.setText("")

    def es_feld_aenderung(self, key: str, text: str) -> None:
        if self.es_fuellt or not text.strip():
            return
        b, n = gtaeinstellungen.GRUND[key]
        gtaeinstellungen.setzen(b, n, text.strip())

    def es_segment_klick(self, key: str, wert: str) -> None:
        b, n = gtaeinstellungen.GRUND[key]
        if not gtaeinstellungen.finde(b, n):
            self.hub.info(ue("Diesen Wert gibt es in deiner settings.xml nicht"))
            return
        gtaeinstellungen.setzen(b, n, wert)
        self.aktualisieren()

    def es_liste_auswahl(self) -> None:
        it = self.es_liste.currentItem()
        if it and it.isSelected():
            self.es_wert.setText(it.text(2))

    def es_setzen_klick(self) -> None:
        it = self.es_liste.currentItem()
        if not it or not it.isSelected():
            self.hub.info(ue("Erst oben eine Einstellung anklicken"))
            return
        w = self.es_wert.text().strip()
        if not gtaeinstellungen.gueltig(w):
            self.hub.info(ue("Nur Zahlen, Punkt, Minus oder true/false erlaubt"))
            return
        if gtaeinstellungen.setzen(it.text(0), it.text(1), w):
            it.setText(2, w)
            self.es_formular_fuellen()
        self.aktualisieren()

    def es_speichern_klick(self) -> None:
        if not gtaeinstellungen.geaendert:
            self.hub.info(ue("Nichts geändert"))
            return
        if gtaeinstellungen.speichern() == "geschrieben":
            self.hub.info(ue("Gespeichert – steht jetzt in GTAs settings.xml"), 3000)
        else:
            self.hub.info(ue("Gespeichert – GTA läuft, wird geschrieben sobald GTA zu ist"), 3500)
        self.aktualisieren()

    def es_verwerfen_klick(self) -> None:
        if not gtaeinstellungen.geaendert:
            return
        gtaeinstellungen.verwerfen()
        self.es_formular_fuellen()
        self.es_liste_fuellen()
        self.hub.info(ue("Änderungen verworfen"))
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
        for key, (nt, np, balken) in self.nav.items():
            aktiv = key == self.seite
            bg = F.AKTIV if aktiv else F.BG
            st = self.hub.modul_status(key)
            nt.farbe(F.TEXT if aktiv else F.GEDIMMT, bg)
            np.farbe(st[1], bg)
            np.setzen(st[2])
            if balken.isHidden() == aktiv:
                balken.setVisible(aktiv)

        self._akt_konto_feld()
        {"cashflow": self._akt_cashflow, "makros": self._akt_makros, "arena": self._akt_arena,
         "antisave": self._akt_antisave, "konten": self._akt_konten,
         "einstellungen": self._akt_einstellungen, "debug": self._akt_debug}[self.seite]()

        laeuft = gta.gta_da()
        self.gta_an.farbe(F.AUS if laeuft else F.WEISS, F.BG2 if laeuft else F.BTN_START)
        self.gta_zu.farbe(F.WEISS if laeuft else F.AUS, F.BTN_STOPP if laeuft else F.BG2)
        voll, fen = self.hub.gta_modus_moeglich()
        self.gta_voll.farbe(F.BLAU_HELL if voll else F.AUS, F.BLAU_BG if voll else F.BG2)
        self.gta_fen.farbe(F.BLAU_HELL if fen else F.AUS, F.BLAU_BG if fen else F.BG2)
        # Cashflow-Weg: Tastatur (Standard) oder – klein daneben – der virtuelle Controller
        if cashflow.modus != "controller":
            t, f = "○  " + ue("Controller-Modus"), F.GEDIMMT
        elif not os.path.exists(pfade.DLL):
            t, f = "●  " + ue("Controller: DLL fehlt"), F.ROT
        elif not self.hub.treiber_da():
            t, f = "●  " + ue("Treiber fehlt – klicken"), F.ROT
        elif cashflow.pad:
            t, f = "●  " + ue("Controller verbunden"), F.GRUEN
        elif cashflow.pad_fehler:
            t, f = "●  " + ue("Controller-Fehler"), F.ROT
        else:
            t, f = "●  " + ue("Controller-Modus"), F.TEXT
        self.pad_status.farbe(f)
        self.pad_status.setzen(t)
        for wer, was, feld in self.nacht_felder:
            an = nacht.angehakt(wer, was)
            feld.farbe(F.TEXT if an else F.GEDIMMT)
            feld.setzen(("●" if an else "○") + "  " + ue("Lüfter leise" if was == "luefter" else "Licht aus"))
        oben = winapi.ist_immer_oben(int(self.winId()))
        self.oben.farbe(F.TEXT if oben else F.GEDIMMT)
        self.oben.setzen(("●" if oben else "○") + "  " + ue("Immer oben"))
        en = sprache.aktiv == "en"
        self.sprache_de.farbe(F.AUS if en else F.TEXT)
        self.sprache_en.farbe(F.TEXT if en else F.AUS)

    def _akt_cashflow(self) -> None:
        text, farbe, pct, _kurz = cashflow.status_info()
        self.status.farbe(farbe)
        self.status.setzen(text)
        self.prog.farbe(farbe)
        self.prog.wert(pct)
        w = cashflow.werte()
        self.k_letzter.setzen(w["letzter"])
        self.k_naechster.setzen(w["naechster"])
        self.k_noch.setzen(w["noch"])
        self.k_safes.setzen(w["safes"])
        self.k_afk.setzen(w["afk"])
        self.k_anzahl.setzen(w["anzahl"])

        hoch, lauf, seq = cashflow.hochfahren, cashflow.aktiv(), cashflow.sequenz_aktiv
        gta_da, fenster, cd = gta.gta_da(), winapi.gta_fenster(), cashflow.INTERVALL // 60000
        direkt_geht = not lauf and fenster
        gta_geht = not lauf and not gta_da
        mit_start, mit_skip = cashflow.mit_gta_start, cashflow.erster_run_skip
        l_direkt = lauf and not mit_start and not mit_skip
        l_skip = lauf and not mit_start and mit_skip
        l_start = lauf and mit_start
        self.btn_direkt.farbe(F.WEISS if direkt_geht else F.GRUEN if l_direkt else F.AUS,
                              F.BTN_START if direkt_geht else F.BG2)
        self.btn_skip.farbe(F.WEISS if direkt_geht else F.BLAU if l_skip else F.AUS,
                            F.BTN_BLAU if direkt_geht else F.BG2)
        self.btn_gta.farbe(F.WEISS if gta_geht else (F.GELB if hoch else F.GRUEN) if l_start else F.AUS,
                           F.BTN_START if gta_geht else F.BG2)
        self.btn_direkt.setzen(ue("●  Läuft") if l_direkt else "▶  Cashflow")
        self.btn_skip.setzen(ue("●  Läuft") if l_skip else ue("⏭  Nach Cooldown"))
        self.btn_gta.setzen(ue("●  GTA fährt hoch") if hoch else ue("●  Läuft") if l_start else "▶  GTA + Cashflow")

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
            h, hf = ue("Maus und Tastatur sind gesperrt – Esc 1 Sekunde halten = Stopp."), F.GELB
        elif lauf and tastatur and (cashflow.sequenz_aktiv or cashflow.afk_aktiv or cashflow.fenster_aktiv):
            h, hf = ue("Maus und Tastatur sind gesperrt – Esc 1 Sekunde halten = Pause."), F.GELB
        elif gtafenster.laeuft == "raus":
            h, hf = ue("Maus und Tastatur sind kurz gesperrt – GTA geht zurück ins Vollbild. "
                       "Esc 1 Sekunde halten = abbrechen."), F.GELB
        elif lauf and tastatur:
            h = ue("Maus und Tastatur sind frei – gesperrt nur während eines Runs und kurz beim Anti-AFK. "
                   "Dazwischen ist GTA minimiert und stumm.")
        elif hoch:
            h, hf = ue("Läuft im Hintergrund – reinschauen geht, nur bitte nichts in GTA drücken."), F.GELB
        elif cashflow.status == "start_fehler":
            h, hf = ue("GTA-Start hat nicht geklappt: {1}", ue(cashflow.start_fehler)), F.ROT
        elif lauf:
            h = ""
        elif not gta_da:
            h = ue("GTA ist zu: „GTA + Cashflow“ startet GTA, geht bis in eine Lobby und legt dann los. "
                   "Stürzt GTA später ab, startet der Hub es neu.")
        elif not fenster:
            h = ue("GTA lädt gerade – Cashflow geht, sobald das GTA-Fenster da ist.")
        else:
            h = ue("„Cashflow“ kassiert sofort.  „Nach Cooldown“ wartet, bis {1} min seit dem letzten Einsammeln "
                   "um sind – die Zeit läuft auch, wenn du nicht spielst. Sind sie schon um, legt er gleich los.", cd)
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
        if not an:
            t, f = ue("○ Aus  ·  F-Tasten sind frei"), F.GEDIMMT
        elif arenagrind.laeuft():
            t, f = ue("⏸ Pausiert  ·  Arena-Grind läuft"), F.GELB
        elif not winapi.gta_fenster():
            t, f = ue("● An  ·  greift, sobald GTA läuft"), F.BLAU
        else:
            t, f = ue("● An  ·  F1–F3, F5, F6 bereit"), F.GRUEN
        self.hk_status.farbe(f)
        self.hk_status.setzen(t)
        self.hk_an.farbe(F.WEISS if an else F.LEISE, F.BTN_START if an else F.BG2)
        self.hk_aus.farbe(F.WEISS if not an else F.LEISE, F.BTN_STOPP if not an else F.BG2)
        self.hk_an.setzen("●  " + ue("An") if an else ue("An"))
        self.hk_aus.setzen("●  " + ue("Aus") if not an else ue("Aus"))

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
            i, fi = ue("F9 greift, sobald GTA läuft."), F.LEISE
        else:
            i, fi = ue("Bereit – F9 drücken, kurz bevor die Auszahlung kommt."), F.LEISE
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
        if not os.path.exists(gtaeinstellungen.DATEI):
            t, f = ue("✕ Keine settings.xml gefunden – GTA einmal starten, dann ist sie da"), F.ROT
        elif gtaeinstellungen.geaendert:
            t, f = ue("✎ Ungespeicherte Änderungen"), F.ORANGE
        elif gta.gta_da():
            t, f = ue("● GTA läuft – Änderungen gelten ab dem nächsten GTA-Start"), F.GEDIMMT
        elif os.path.exists(gtastart.MARKER):
            t, f = ue("● Wird in GTA geschrieben, sobald der Hub merkt, dass GTA zu ist"), F.GEDIMMT
        else:
            t, f = ue("✓ Gespeichert – genau so steht es auch in GTAs settings.xml"), F.GRUEN
        self.es_status.farbe(f)
        self.es_status.setzen(t)
        for tab, w in (("grund", self.es_tab_grund), ("erw", self.es_tab_erw), ("hub", self.es_tab_hub)):
            an = self.es_tab == tab
            w.farbe(F.ORANGE_HELL if an else F.LEISE, F.ORANGE_BG if an else F.BG2)
        for k, name in self.es_groesse:
            an = name == GROESSE
            k.farbe(F.ORANGE_HELL if an else F.LEISE if groesse_passt(name) else F.AUS, F.ORANGE_BG if an else F.BG2)
        for sc, key, wert in self.es_seg:
            b, n = gtaeinstellungen.GRUND[key]
            aktiv = gtaeinstellungen.wert(b, n) == wert
            sc.farbe(F.ORANGE_HELL if aktiv else F.LEISE, F.ORANGE_BG if aktiv else F.BG2)
        g = gtaeinstellungen.geaendert
        self.es_speichern.farbe(F.WEISS if g else F.AUS, F.BTN_START if g else F.BG2)
        self.es_verwerfen.farbe(F.TEXT if g else F.AUS, F.BTN_NORM if g else F.BG2)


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
    def __init__(self, app: QApplication, versteckt: bool, neu_starten):
        super().__init__()
        self.app = app
        self.neu_starten = neu_starten          # Funktion aus GTA-Hub.pyw (Umschalt+F12)
        self.beendet = False
        self.tray_gesagt = False
        self.vorher = None                      # Fenster-Zustand vor einem GTA-Start (Tastatur)
        self.letzter_gta_start = 0.0
        self.gta_modus_laeuft = False     # Knopf Vollbild/Fenster: Tastenfolge läuft
        self._treiber = (0.0, False)
        self.icon = QIcon(pfade.ICON) if os.path.exists(pfade.ICON) else QIcon()
        self.tipp = InfoTipp()

        self.bote = Bote()
        self.bote.info.connect(self.info)
        self.bote.meldung.connect(lambda t, x: self.tray.showMessage(t, x, QSystemTrayIcon.MessageIcon.Information))
        self.bote.aktualisieren.connect(lambda: (self.fenster.aktualisieren(), self.antisave_overlay()))
        self.bote.umschalten.connect(self.umschalten)
        self.bote.neu_laden.connect(self.neu_laden)
        signale.bote.info = self.bote.info.emit
        signale.bote.meldung = self.bote.meldung.emit
        signale.bote.aktualisieren = self.bote.aktualisieren.emit

        self.overlay = MiniOverlay()                     # Knopf dafür vorerst raus (Wunsch 11.12.)
        self.as_overlay = AntiSaveOverlay()
        groesse_laden()
        self.fenster = HubFenster(self)
        self.tray = QSystemTrayIcon(self.icon, self)
        self.tray.setToolTip("GTA Hub")
        self.tray.activated.connect(self._tray_klick)
        self.tray_menue_bauen()
        self.tray.show()
        if not versteckt:
            self.zeigen()

        self.takt = QTimer(self)
        self.takt.timeout.connect(self._takt)
        self.takt.start(500)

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
        except Exception as e:
            protokoll(f"Anzeige: Fehler {e!r}")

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
        self.tipp.zeigen(text, ms)

    def treiber_da(self) -> bool:
        """ViGEmBus installiert? (Registry, alle 5 s neu gelesen)"""
        t, wert = self._treiber
        if time.monotonic() - t > 5:
            wert = winapi.treiber_da()
            self._treiber = (time.monotonic(), wert)
        return wert

    def modul_status(self, key: str) -> tuple:
        """Status-Punkt je Modul in der Navigation: (Text, Farbe, Zeichen)"""
        if key == "cashflow":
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
        elif key == "antisave":
            if antisave.aktiv():
                return "", F.ROT, "●"
        elif key == "einstellungen":
            if gtaeinstellungen.geaendert:
                return "", F.ORANGE, "●"
        elif key == "debug":
            if any(timings.geaendert(e[0], z) for z in timings.SAETZE for l in timings.BEREICHE.values() for e in l):
                return "", F.GRAU, "●"
        return "", F.GEDIMMT, ""

    # --- Fenster / Tray --------------------------------------------------------
    def zeigen(self) -> None:
        f = self.fenster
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

    def groesse_wechseln(self, name: str) -> None:
        """Einstellungen -> Hub: Fenster in der neuen Größe neu aufbauen – Cashflow & Co. laufen weiter."""
        if name == GROESSE:
            return
        if not groesse_passt(name):
            self.info(ue("Diese Größe passt nicht auf deinen Bildschirm"), 3000)
            return
        if cashflow.sequenz_aktiv or cashflow.hochfahren or gtastart.laeuft or makros.laeuft:
            self.info(ue("Größe wechseln geht, sobald der Run bzw. GTA-Start fertig ist"), 3000)
            return
        pfade.daten_anlegen()
        ini.schreiben(sprache.INI, "Hub", "Fenstergroesse", name)
        masse_setzen(name)
        self._fenster_neu_bauen()
        protokoll("Fenstergröße: " + groesse_text(name))

    def _fenster_neu_bauen(self) -> None:
        """Gleiche Seite, gleiche Stelle (aber ganz auf dem Bildschirm), „Immer oben“ bleibt."""
        alt = self.fenster
        pos = alt.pos()
        oben = winapi.ist_immer_oben(int(alt.winId()))
        neu = HubFenster(self, alt.seite, alt.es_tab)
        self.fenster = neu
        geo = (QApplication.screenAt(pos + QPoint(20, 20)) or QApplication.primaryScreen()).availableGeometry()
        neu.move(max(geo.left(), min(pos.x(), geo.right() + 1 - neu.width())),
                 max(geo.top(), min(pos.y(), geo.bottom() + 1 - neu.height() - 40)))
        alt.hide()
        alt.deleteLater()
        self.zeigen()
        if oben:
            winapi.immer_oben(int(neu.winId()), True)

    # --- Cashflow ----------------------------------------------------------------
    def start_modus_klick(self, modus: str) -> None:
        """direkt = sofort · skip = sobald 50 min seit dem letzten Einsammeln um sind · gta = GTA starten, dann Cashflow"""
        if cashflow.aktiv():
            return
        if modus != "gta" and not winapi.gta_fenster():
            self.info(ue("GTA lädt gerade noch – warte, bis das GTA-Fenster da ist") if gta.gta_da()
                      else ue("GTA ist zu – dafür ist „GTA + Cashflow“ da"))
            return
        if modus == "gta" and gta.gta_da():
            self.info(ue("GTA läuft schon – nimm „Cashflow“ oder „Nach Cooldown“"))
            return
        cashflow.erster_run_skip = modus == "skip"
        self.cashflow_starten()

    def cashflow_abbr_klick(self) -> None:
        """Linker Knopf unten: pausiert -> Fortsetzen, sonst laufenden Run abbrechen."""
        if cashflow.pausiert and cashflow.gestartet:
            if not cashflow.fortsetzen():
                self.info(ue("Der abgebrochene Run räumt noch auf – gleich nochmal"))
        else:
            cashflow.abbrechen()
        self.fenster.aktualisieren()

    def cashflow_starten(self) -> None:
        if arenagrind.laeuft():
            self.info(ue("Arena-Grind läuft gerade – erst beenden"))
            return
        if not gta.gta_da() and gtastart.laeuft:
            self.info(ue("Der letzte GTA-Start wird noch beendet – gleich nochmal"))
            return
        if cashflow.modus == "tastatur":                 # GTA bleibt vorne – nichts vom Hub darüber
            self.platz_machen()
        if not cashflow.start() and cashflow.status == "pad_fehler":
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
        protokoll("Makros " + ("eingeschaltet" if an else "ausgeschaltet"))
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

        def los():                       # Thread: ein vorgemerkter Steam-Wechsel dauert bis ~2 min
            if not epic and not konten.vor_gta_start(melden=lambda t: signale.info(t, 4000)):
                signale.info(ue("GTA nicht gestartet – {1}", konten.fehler), 6000)
                protokoll("GTA-Start (Knopf im Hub) abgebrochen: " + konten.fehler)
                return
            try:
                os.startfile(gtastart.EPIC_URL if epic else f"steam://rungameid/{gtastart.STEAM_APP}")
            except OSError as e:
                signale.info(ue("GTA ließ sich nicht starten: {1}", str(e)), 4000)
                return
            protokoll(f"GTA gestartet über {'Epic' if epic else 'Steam'} (Knopf im Hub)")
        threading.Thread(target=los, name="GTA starten", daemon=True).start()
        self.info(ue("GTA startet über {1} …", "Epic" if epic else "Steam"), 3000)

    # --- GTA Vollbild / Fenster (Knöpfe in der Seitenleiste) ---------------------
    def gta_modus_moeglich(self) -> tuple:
        """-> (Vollbild geht, Fenster geht) – erkannt am GTA-Fenster selbst (Rahmen/Größe)."""
        h = winapi.gta_fenster()
        if not h or self.gta_modus_laeuft or cashflow.aktiv() or arenagrind.laeuft() or makros.laeuft \
                or gtastart.laeuft or winapi.minimiert(h):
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
                    eingabe.win_activate(h)
                    if not eingabe.win_wait_active(h, 5):
                        grund = "GTA kam nicht nach vorne"
                    zeit.ahk_sleep(500)          # wie Cashflow nach dem Holen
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

    # --- Platz des GTA-Fensters (Einstellungen -> Hub) ---------------------------
    def gta_platz_setzen(self, x: int, y: int) -> None:
        gtafenster.speichern((x, y))
        protokoll(f"GTA-Fenster: neuer Platz ({x}, {y})")
        if gtafenster.verschoben():              # Cashflow läuft und GTA liegt schon draußen -> gleich hin
            h = gtafenster.hwnd
            dx, dy = gtafenster._sichtbarer_rand(h)
            gtafenster.schieben(h, x - dx, y - dy)
        self.fenster.es_mon_fuellen()
        self.info(ue("Platz gespeichert"), 2000)

    def gta_platz_zuruecksetzen(self) -> None:
        if not gtafenster.gespeichert():
            return
        gtafenster.speichern(None)
        protokoll("GTA-Fenster: Platz zurückgesetzt (Standard: oben links auf dem 2. Monitor)")
        self.fenster.es_mon_fuellen()
        self.info(ue("Zurückgesetzt – Standard: oben links auf dem 2. Monitor"), 2500)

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
        an = not nacht.angehakt(wer, was)
        nacht.setzen(wer, was, an)
        if was == "luefter":
            t = (ue("Lüfter leise: an – beim Skript-Start FanControl auf NACHTMODUS, beim Stoppen zurück")
                 if an else ue("Lüfter leise: aus – FanControl bleibt, wie es ist"))
        else:
            t = (ue("Licht aus: an – beim Skript-Start SignalRGB an (alles aus), beim Stoppen wieder zu")
                 if an else ue("Licht aus: aus – SignalRGB bleibt, wie es ist"))
        self.info(t, 3500)
        self.fenster.aktualisieren()

    def controller_klick(self) -> None:
        """Cashflow-Weg umschalten. Standard: Tastatur (für Run/Anti-AFK GTA vorne + Eingaben gesperrt)."""
        if cashflow.aktiv():
            self.info(ue("Erst Cashflow stoppen"))
            return
        if cashflow.modus == "controller":
            cashflow.set_modus("tastatur")
            self.info(ue("Cashflow nutzt wieder die Tastatur – für Run und Anti-AFK kommt GTA nach vorne, "
                         "Eingaben solange gesperrt"), 3500)
        elif not os.path.exists(pfade.DLL) or not self.treiber_da():
            self.controller_hilfe()
            return
        else:
            cashflow.set_modus("controller")
            self.info(ue("Cashflow nutzt jetzt den virtuellen Controller – GTA im Hintergrund, nichts gesperrt. "
                         "Klappt nur, solange GTA vorne ist oder Steam den Controller bei GTA lässt."), 5000)
        self.fenster.aktualisieren()

    # --- Controller ------------------------------------------------------------
    def controller_hilfe(self) -> None:
        treiber = winapi.treiber_da()
        text = (ue("Cashflow simuliert einen Xbox-Controller.\nDadurch kann GTA im Hintergrund bleiben.\n\n"
                   "Dafür wird gebraucht:\n  1. ViGEmBus-Treiber\n  2. ViGEmClient.dll (64-Bit) in:\n      {1}\n\n"
                   "Status:\n", pfade.DLL)
                + ue("  Treiber: {1}", ue("installiert") if treiber else ue("FEHLT")) + "\n"
                + "  DLL: " + (ue("vorhanden") if os.path.exists(pfade.DLL) else ue("FEHLT")) + "\n"
                + "  Controller: " + (ue("verbunden") if cashflow.pad else ue("nicht verbunden")))
        if cashflow.pad_fehler:
            text += "\n" + ue("  Letzter Fehler: {1}", ue(cashflow.pad_fehler))
        if treiber:
            hinweis(self.fenster, "GTA Hub – Controller", text)
            return
        if frage(self.fenster, "GTA Hub – Controller", text + "\n\n" + ue("ViGEmBus-Treiber jetzt installieren? "
                                                                           "(Windows fragt danach evtl. nach einem Neustart)")):
            if not os.path.exists(pfade.TREIBER_MSI):
                hinweis(self.fenster, "GTA Hub", ue("Installer nicht gefunden:\n{1}", pfade.TREIBER_MSI), True)
                return
            protokoll("ViGEmBus-Treiber: Installation gestartet")
            subprocess.Popen(["msiexec.exe", "/i", pfade.TREIBER_MSI])

    # --- Neu laden / Beenden ---------------------------------------------------
    def neu_laden(self) -> None:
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
