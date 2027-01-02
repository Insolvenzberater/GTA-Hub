"""Seite „Skripte“: AFK (mit dem Geldfluss für GTA+), Bot, Arena-Grind und Job-Warp. Jeder Reiter ist eine eigene Tafel mit eigenem
Gesicht. Was sie starten, steht in Module/cashflow.py, bot.py, arenagrind.py und jobwarp.py."""
import math
import time
import webbrowser

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QWidget

from Module import arenagrind, bot, cashflow, gtastart, gtawindow, jobwarp

from . import clock, gta, hubkeys, ini, language, layout, winapi
from .cards import Knopf, ReiterFeld, Schalter, paar_verlauf, qf, symbol_malen
from .choicesheet import ListenAuswahl
from .language import ue
from .layout import AKZENT, Seite, je
from .startparts import Ablauf, Chip, Klein, NachtChip, Stand, StartKnopf, Wahl, _Flaeche
from .ui import A, F, Text, schrift, zeilenhoehe
from .warplist import WarpListe

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
MITTE = int(Qt.AlignmentFlag.AlignCenter)
GOLD, GOLD_HELL = "D9A441", "FCD77F"


class Tafel(QWidget):
    """Inhalt eines Reiters"""

    def __init__(self, seite, x, y, w, h):
        super().__init__(seite)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.seite, self.f, self.hub = seite, seite.f, seite.f.hub
        self.ch, self.gr = je(28, 32), je(8.5, 9.5)
        self.hide()

    def text(self, x, y, w, h, text="", **k) -> Text:
        return Text(self, x, y, w, h, text, **k)

    def frage(self, x, y, b, text) -> int:
        """Überschrift über einer Auswahl -> y darunter"""
        h = zeilenhoehe(schrift(je(8.5, 9.5), 700))
        t = self.text(x, y, b, h, text, groesse=je(8.5, 9.5), gewicht=700, fg=F.GEDIMMT)
        return y + t.height() + je(4, 7)

    def reihe(self, x, y, b, teile, luft: int = 8) -> int:
        """Nebeneinander, was nicht passt, kommt in die nächste Zeile -> y darunter"""
        cx = x
        for w in teile:
            if w.isHidden() and w.property("weg"):
                continue
            if cx > x and cx + w.width() > x + b:
                cx, y = x, y + w.height() + 7
            w.move(int(cx), int(y))
            cx += w.width() + luft
        return y + teile[0].height()

    def nachts(self, wer) -> list:
        aus = []
        for was, symbol, titel in (("luefter", "❄", ue("Lüfter leise")), ("licht", "💡", ue("RGB-Licht aus"))):
            c = NachtChip(self, 0, 0, self.ch, titel, symbol=symbol, gr=self.gr)
            c.geklickt.connect(lambda was=was: self.hub.nacht_klick(wer, was))
            self.f.nacht_felder.append((wer, was, c))
            aus.append(c)
        return aus

    def probe(self) -> None:
        """Kennzeichen für alles, was noch im Versuch ist"""
        Probe(self, self.width(), 0)


class Probe(QWidget):
    def __init__(self, eltern, rechts: int, y: int):
        super().__init__(eltern)
        self.f = schrift(je(8, 9), 700)
        b = QFontMetricsF(self.f).horizontalAdvance(ue("Experimentell")) + 26
        self.setGeometry(int(rechts - b - 1), y, int(b) + 1, je(20, 24))

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(.7, .7, -.7, -.7)
        p.setPen(QPen(QColor(167, 139, 250, 150), 1.2))
        p.setBrush(QColor(167, 139, 250, 30))
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(self.f)
        p.setPen(QColor("#C4B5FD"))
        p.drawText(r, MITTE, ue("Experimentell"))
        p.end()


# ======================================================================================================================
# AFK
# ======================================================================================================================
class GeldFeld(QWidget):
    """Der Geldfluss gehört zum AFK dazu: mit GTA+ sammelt der Hub dabei ein. Gold, wenn er an ist."""
    R = 20

    def __init__(self, tafel, x, y, w, h):
        super().__init__(tafel)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.tafel, self.an, self.werte = tafel, False, (("–", ""),) * 3
        self.R = je(14, 22)
        self.kopf = je(34, 42)
        self.schalter = Schalter(self, w - self.R - 40, self.R + (self.kopf - 22) // 2 - 4)
        self.schalter.umgeschaltet.connect(lambda an: tafel.seite.art_setzen("cashflow" if an else "online"))
        hub, gr, ch = tafel.hub, tafel.gr, tafel.ch
        self.knoepfe = []
        for text, tipp, los in ((ue("Einmal einsammeln"), ue("Ein Durchgang ohne AFK, danach spielst du normal weiter"), lambda: hub.start_modus_klick("einmal")),
                                (ue("Nur Personal"), "", lambda: hub.manuell_klick("personal")), (ue("Nur Safes"), "", lambda: hub.manuell_klick("safes")),
                                (ue("Selbst eingesammelt"), ue("Der Hub merkt sich die Zeit und sagt dir, wenn es wieder geht"), lambda: hub.start_modus_klick("selbst"))):
            k = Klein(self, 0, 0, ch, text, gr=gr)
            k.setToolTip(tipp)
            k.geklickt.connect(lambda k=k, los=los: k.geht and los())
            self.knoepfe.append(k)
        zeilen, b = [[]], 0
        for k in self.knoepfe:                               # von unten her, so viele Zeilen wie nötig
            if b and b + k.width() > w - 2 * self.R:
                zeilen.append([])
                b = 0
            zeilen[-1].append(k)
            b += k.width() + 7
        ky = h - self.R - len(zeilen) * ch - (len(zeilen) - 1) * 7
        self.unten = ky
        for z in zeilen:
            kx = self.R
            for k in z:
                k.move(int(kx), int(ky))
                kx += k.width() + 7
            ky += ch + 7

    def setzen(self, an: bool, werte, fest: bool, geht: bool) -> None:
        self.schalter.setzen(an)
        self.schalter.setEnabled(not fest)
        for k in self.knoepfe:
            k.setzen(geht)
            k.setVisible(an)
        if (an, werte) != (self.an, self.werte):
            self.an, self.werte = an, werte
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h, R = float(self.width()), float(self.height()), self.R
        r = QRectF(.8, .8, w - 1.6, h - 1.6)
        an = self.an
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, qf(GOLD, 52 if an else 12))
        g.setColorAt(.6, qf(GOLD, 14 if an else 4))
        g.setColorAt(1, qf(GOLD, 26 if an else 6))
        p.setBrush(QColor(10, 10, 9, 190))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(r, 15, 15)
        rand = QLinearGradient(0, 0, w, h)
        rand.setColorAt(0, qf(GOLD_HELL, 200 if an else 70))
        rand.setColorAt(1, qf(GOLD, 90 if an else 34))
        p.setBrush(g)
        p.setPen(QPen(rand, 1.3))
        p.drawRoundedRect(r, 15, 15)
        # Kopf: Name und GTA+
        f = schrift(je(12, 15), 800)
        m = QFontMetricsF(f)
        y = R - 4
        p.setFont(f)
        p.setPen(qf(F.WEISS if an else F.TEXT))
        t = ue("Geldfluss")
        p.drawText(QRectF(R, y, w, self.kopf), LINKS, t)
        fs = schrift(je(7.5, 8.5), 800)
        bs = QFontMetricsF(fs).horizontalAdvance("GTA+") + 16
        s = QRectF(R + m.horizontalAdvance(t) + 12, y + (self.kopf - 20) / 2, bs, 20)
        gs = QLinearGradient(s.topLeft(), s.bottomRight())
        gs.setColorAt(0, qf(GOLD_HELL, 255 if an else 150))
        gs.setColorAt(1, qf(GOLD, 255 if an else 110))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(gs)
        p.drawRoundedRect(s, 6, 6)
        p.setFont(fs)
        p.setPen(QColor("#2A1C02"))
        p.drawText(s, MITTE, "GTA+")
        # drei Werte; aus: nur ganz leise, damit man sieht, was dazukommt
        oben = R + self.kopf + je(4, 10)
        unten = (self.unten if an else h - R) - je(10, 18)
        kh = je(20, 28)                                      # Runde: fünf Runs, beim letzten kommen die Safes dazu
        self._runde(p, QRectF(R, unten - kh, w - 2 * R, kh))
        platz = unten - kh - je(8, 16) - oben
        stellen = (0, .36, .76, 1)
        fw, fn = schrift(je(12.5, 17), 800), schrift(je(7, 7.5), 700)
        fn.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, .5)
        mw = QFontMetricsF(fw)
        yy = oben + max(0, (platz - mw.height() - 16) / 2)
        for i, (wert, name) in enumerate(self.werte):
            x, sb = R + stellen[i] * (w - 2 * R), (stellen[i + 1] - stellen[i]) * (w - 2 * R)
            if i:
                p.setPen(QPen(qf(GOLD, 50 if an else 18), 1))
                p.drawLine(QPointF(x - 12, yy + 2), QPointF(x - 12, yy + mw.height() + 14))
            p.setFont(fw)
            p.setPen(qf(GOLD_HELL if an else F.AUS))
            p.drawText(QRectF(x, yy, sb - 16, mw.height()), LINKS, mw.elidedText(str(wert), Qt.TextElideMode.ElideRight, sb - 16))
            p.setFont(fn)
            p.setPen(qf(F.GEDIMMT if an else F.AUS))
            p.drawText(QRectF(x, yy + mw.height() + 2, sb - 14, 14), LINKS, name.upper())
        p.end()

    def _runde(self, p, r: QRectF) -> None:
        n, d, an = cashflow.SAFE_ALLE, r.height(), self.an
        war = max(0, min(n, cashflow.zaehler - 1)) if an else 0
        weite = (r.width() - d) / (n - 1)
        for i in range(n):
            k = QRectF(r.x() + i * weite, r.y(), d, d)
            if i:
                p.setPen(QPen(qf(GOLD, 200 if i < war + 1 and an and war else 46 if an else 20), 2))
                p.drawLine(QPointF(k.x() - weite + d + 5, k.center().y()), QPointF(k.x() - 5, k.center().y()))
            voll = i < war
            p.setPen(QPen(qf(GOLD_HELL if an else GOLD, 210 if voll or i == war and an else 70 if an else 34), 1.4))
            p.setBrush(qf(GOLD, 230) if voll else qf(GOLD, 26 if an else 8))
            p.drawEllipse(k.adjusted(1, 1, -1, -1))
            farbe = QColor("#2A1C02") if voll else qf(GOLD_HELL if an else F.AUS, 255 if i == war else 150)
            if i == n - 1:
                symbol_malen(p, k, "🔑", d * .46, farbe)
            else:
                p.setFont(schrift(d * .34, 800))
                p.setPen(farbe)
                p.drawText(k, MITTE, str(i + 1))


class AfkTafel(Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        sh, kh = je(74, 112), je(40, 52)
        self.stand = Stand(self, 0, 0, w - je(190, 300), sh)
        self.knopf = StartKnopf(self, 0, (sh - kh) // 2, kh, je(10.5, 12.5))
        self.knopf.geklickt.connect(self.start_klick)
        self.abbrechen = Klein(self, 0, (sh + kh) // 2 + 6, je(24, 28), ue("Run abbrechen"), gr=self.gr)
        self.abbrechen.geklickt.connect(self.hub.cashflow_abbr_klick)
        y1 = sh + je(12, 30)
        self.ablauf = Ablauf(self, 0, y1, w, je(70, 78), je(9, 10))
        y2 = y1 + je(86, 112)
        gb = je(290, 560, 680)
        self.geld = GeldFeld(self, w - gb, y2, gb, h - y2)
        lb = w - gb - je(14, 40)
        # links: wo, wie lange, was noch
        yy = self.frage(0, y2, lb, ue("Wo ist GTA?"))
        wf = je([("unsichtbar", ue("Unsichtbar")), ("fenster", ue("Klein")), ("vorne", ue("Vorne"))],
                [("unsichtbar", ue("Unsichtbar")), ("fenster", ue("Kleines Fenster")), ("vorne", ue("Im Vordergrund"))])
        self.wo = Wahl(self, 0, 0, self.ch, wf, self.gr, je(9, 15))
        self.wo.gewaehlt.connect(self.hub.wo_klick)
        self.wo.setToolTip(ue("Unsichtbar: GTA verschwindet vom Bildschirm und läuft weiter.\nKleines Fenster: GTA bleibt klein an deiner Position "
                              "sichtbar.\nIm Vordergrund: GTA ist minimiert und kommt für jede Taste kurz nach vorne. Braucht keine Zusatzprogramme."))
        self.platz = Klein(self, 0, 0, self.ch, ue("Position"), "🖥️", self.gr)
        self.platz.geklickt.connect(self.hub.platz_klick)
        self.reihe(0, yy, lb + 20, [self.wo, self.platz])
        yy += self.ch + je(10, 24)
        yy = self.frage(0, yy, lb, ue("Wie lange?"))
        self.dauer = Wahl(self, 0, 0, self.ch, [(st, ue("{1} h", st) if st else je(ue("Offen"), ue("Bis ich stoppe"))) for st in cashflow.AFK_DAUER], self.gr, je(8, 15))
        self.dauer.gewaehlt.connect(self.hub.afk_dauer_klick)
        self.gta_zu = Chip(self, 0, 0, self.ch, ue("Danach GTA schließen"), gr=self.gr)
        self.gta_zu.umgeschaltet.connect(self.hub.afk_gta_zu_klick)
        self.reihe(0, yy, lb + 20 if je(0, 1) else 10 ** 4, [self.dauer, self.gta_zu])
        yy += self.ch + je(10, 24)
        yy = self.frage(0, yy, lb, ue("Extras"))
        self.klein = Chip(self, 0, 0, self.ch, ue("Strom sparen"), symbol="⚡", gr=self.gr)
        self.klein.setToolTip(ue("GTA läuft beim AFK mit kleinem Bild und 60 FPS. Danach stellt der Hub alles wieder zurück."))
        self.klein.umgeschaltet.connect(lambda _an: self.hub.fenster_afk_klick())
        self.n_afk, self.n_cash = self.nachts("afk"), self.nachts("cashflow")
        self.takt = Klein(self, 0, 0, self.ch, ue("Anti-AFK {1}", cashflow.afk_text()), "⏱", self.gr)
        self.takt.geklickt.connect(self.takt_menue)
        for satz in (self.n_afk, self.n_cash):
            self.reihe(0, yy, lb + 10, [self.klein, *satz, self.takt])

    # --- Klicks
    def start_klick(self) -> None:
        """Der eine Knopf: starten, fortsetzen oder stoppen"""
        if self.knopf.art in ("aus", "warten"):
            return
        if not cashflow.aktiv():
            self.hub.afk_klick() if self.seite.art == "online" else self.hub.start_modus_klick("afk")
        elif cashflow.pausiert:
            self.hub.cashflow_abbr_klick()
        else:
            cashflow.stopp()
            self.f.aktualisieren()

    def takt_menue(self) -> None:
        eintraege = [(cashflow.afk_text(st) + ("" if st * 1000 <= cashflow.AFK_GRENZE else "  ·  " + ue("GTA bleibt vorne")), st, st == cashflow.afk_abstand)
                     for st in cashflow.AFK_STUFEN]
        ListenAuswahl(self.window(), self.takt, eintraege, lambda st: (cashflow.afk_setzen(st), self.f.aktualisieren()), breit=230).zeigen()

    # --- Anzeige
    def _ablauf(self, wo: str, cash: bool, da: bool) -> tuple:
        eins = ((ue("GTA startet"), ue("Unsichtbar bis in eine Lobby, etwa 2–3 min") if wo == "unsichtbar" else
                 ue("Im Hintergrund bis in eine Lobby, etwa 2–3 min")) if not da else
                {"unsichtbar": (ue("GTA verschwindet"), ue("Sofort weg vom Bildschirm, du machst normal weiter")),
                 "fenster": (ue("GTA macht Platz"), ue("Geht im Hintergrund an seine Position")),
                 "vorne": (ue("GTA kommt kurz"), ue("Für die Tasten nach vorne, danach ist es minimiert"))}[wo])
        zwei = (ue("Einrichtung"), ue("Kleines Bild mit 60 FPS, das spart Strom") if cashflow.klein() else ue("Verbindet sich mit GTA, das Bild bleibt groß"))
        drei = ((ue("Geld kommt rein"), ue("Alle {1} min ein Run, jeder {2}. mit Safes", cashflow.INTERVALL // 60000, cashflow.SAFE_ALLE)) if cash
                else (ue("Du bleibst online"), ue("Bewegt dich alle {1}", cashflow.afk_text(0 if cashflow.modus == "controller" else -1))))
        return eins, zwei, drei, (ue("Du stoppst"), ue("GTA läuft wieder wie vorher"))

    def _stand(self, lauf, cash, stopp, grund, gta_da) -> None:
        """Ring und große Zeile: nur, was jetzt gerade stimmt"""
        s = self.stand.setzen
        text, farbe, pct, _kurz = cashflow.status_info()
        sauber = text.lstrip("●◌✓✕■⏸⏭⏳⧉ ").split("  ·  ")
        if stopp:
            return s("⏹", ue("Stoppt …"), stopp[2] or stopp[0], F.BLAU, arbeitet=True)
        if lauf and cashflow.pausiert:
            return s("⏸", ue("Pausiert"), ue("Maus und Tastatur sind frei"), F.GELB, 100)
        if cashflow.hochfahren:
            nr = gtastart.stufe_nr
            return s("🎮", ue("GTA startet"), "  ·  ".join(x for x in (ue("Schritt {1} von {2}", nr, len(gtastart.STUFEN)) if nr else "", ue(gtastart.zuletzt) if gtastart.zuletzt else "") if x),
                     F.GELB, pct or None, arbeitet=not pct)
        if lauf and cashflow.status == "laeuft":
            phase, detail, nr = cashflow.schritt_info()
            return s("💸", ue("Sammelt ein · {1} %", int(pct)), "  ·  ".join(x for x in (phase, detail) if x), F.GELB, pct)
        if lauf and cashflow.nur_afk:
            noch = max(0.0, cashflow.afk_ende - time.time()) * 1000 if cashflow.afk_ende else 0
            seit = clock.dauer((time.time() - cashflow.afk_seit) * 1000)
            return s("🌙", ue("Noch {1}", clock.dauer(noch)) if noch else ue("Online seit {1}", seit), ue("{1} Bewegungen", cashflow.afk_bewegungen), F.GRUEN, pct if noch else 100)
        if lauf:
            w = cashflow.werte()
            return s("💸", ue("Nächster Run in {1}", w["noch"]) if w["noch"] != "–" else sauber[0], ue("Safes: {1}", w["safes"]) if cash else "", F.GRUEN, pct)
        if cashflow.status == "start_fehler" and cashflow.start_fehler:
            return s("⚠", ue("GTA-Start fehlgeschlagen"), ue(cashflow.start_fehler), F.ROT)
        erg, wann = cashflow.stopp_ergebnis
        if gta_da and erg == "fehler" and gtawindow.ist_klein():
            return s("🖥️", ue("GTA ist noch klein"), ue("Links unten auf „Vollbild“ klicken"), F.GELB)
        s("🌙", ue("Bereit"), grund or ("" if gta_da else ue("GTA wird mitgestartet")), F.GEDIMMT)

    def akt(self) -> None:
        lauf, fenster, gta_da, wo = cashflow.aktiv(), winapi.gta_fenster(), gta.gta_da(), cashflow.wo()
        al, stopp = arenagrind.laeuft(), cashflow.stopp_info()     # stopp: gestoppt, stellt GTA aber noch zurück
        cash = (not cashflow.nur_afk if lauf or stopp else self.seite.art == "cashflow")
        fest = lauf or bool(stopp)
        grund = ue("Arena-Grind läuft noch") if al else ue("GTA lädt noch") if gta_da and not fenster else ""
        schritt = 4 if stopp else 0 if not lauf else 1 if cashflow.hochfahren else 2 if cashflow.fenster_aktiv else 3
        teile = self._ablauf(wo, cash, gta_da and not cashflow.hochfahren)
        if stopp:
            teile = teile[:3] + ((ue("GTA wird zurückgestellt"), stopp[2] or ue("Einen Moment noch")),)
        self.ablauf.setzen(teile, schritt, schritt in (1, 2, 4))
        self._stand(lauf, cash, stopp, grund, gta_da)
        if lauf and cashflow.pausiert:
            self.knopf.setzen(ue("Fortsetzen"), "start")
        elif lauf:
            self.knopf.setzen(ue("Stoppen"), "stopp")
        elif stopp and cashflow.stopp_phase != "monitor":          # solange der Monitor aus ist, darf man auch wieder starten
            self.knopf.setzen(ue("Stoppt …"), "warten")
        else:
            self.knopf.setzen(ue("AFK starten"), "aus" if grund else "start")
        self.knopf.move(self.width() - self.knopf.width(), self.knopf.y())
        self.abbrechen.setVisible(lauf and not cashflow.pausiert and (cashflow.sequenz_aktiv or cashflow.hochfahren))
        self.abbrechen.move(self.width() - (self.knopf.width() + self.abbrechen.width()) // 2, self.abbrechen.y())
        self.wo.setzen(wo, fest=fest)
        self.platz.setVisible(wo == "fenster" or wo == "vorne" and cashflow.klein())
        self.dauer.setzen(0 if cash else cashflow.afk_stunden, fest=fest or cash)
        self.gta_zu.setzen(cashflow.afk_gta_zu)
        self.gta_zu.setVisible(not cash and bool(cashflow.afk_stunden))
        self.klein.setzen(cashflow.klein(), fest=fest or wo == "fenster")
        for c in self.n_afk:
            c.setVisible(not cash)
        for c in self.n_cash:
            c.setVisible(cash)
        self.takt.beschriften(ue("Anti-AFK {1}", cashflow.afk_text()))
        self.takt.setVisible(wo == "vorne")
        w = cashflow.werte()
        rest = cashflow.bis_cooldown_um()
        naechster = w["naechster"] if lauf else "–" if rest is None else ue("jetzt") if rest < 1000 else ue("in {1}", clock.dauer(rest))
        self.geld.setzen(cash, ((w["letzter"].replace(" + Safes", ""), ue("Letzter Run")), (naechster, ue("Nächster Run")),
                                (self.f.konto_runs or w["anzahl"], "Runs")), fest, not fest and not al)


# ======================================================================================================================
# Bot
# ======================================================================================================================
class BotKopf(QWidget):
    """Das Gesicht des Bots: Augen und Ring leuchten, solange er mitspielt"""

    def __init__(self, eltern, x, y, d):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(d), int(d))
        self.an, self._t = False, 0.0
        self.uhr = QTimer(self)
        self.uhr.setInterval(33)
        self.uhr.timeout.connect(self._tick)

    def setzen(self, an: bool) -> None:
        if an != self.an:
            self.an = an
            self.uhr.start() if an else self.uhr.stop()
            self.update()

    def _tick(self) -> None:
        if self.isVisible():
            self._t += .033
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        d, an = float(self.width()), self.an
        m = QPointF(d / 2, d / 2)
        puls = .5 + .5 * math.sin(self._t * 2.2) if an else 0
        g = QRadialGradient(m, d / 2)
        g.setColorAt(.2, QColor(*A.RGB, int(46 + 40 * puls) if an else 14))
        g.setColorAt(1, QColor(*A.RGB, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawEllipse(m, d / 2, d / 2)
        ring = QRectF(d * .09, d * .09, d * .82, d * .82)
        p.setBrush(QColor(8, 14, 16, 200))
        p.setPen(QPen(paar_verlauf(ring, 255, 255), 2.4) if an else QPen(QColor(255, 255, 255, 40), 1.6))
        p.drawEllipse(ring)
        stift = QPen(paar_verlauf(QRectF(d * .28, d * .28, d * .44, d * .44)) if an else qf(F.GEDIMMT), d * .022, Qt.PenStyle.SolidLine,
                     Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
        p.setPen(stift)
        p.setBrush(QColor(*A.RGB, 26 if an else 8))
        kopf = QRectF(d * .30, d * .37, d * .40, d * .29)
        p.drawRoundedRect(kopf, d * .07, d * .07)
        p.drawLine(QPointF(d / 2, kopf.top()), QPointF(d / 2, d * .29))
        p.drawEllipse(QPointF(d / 2, d * .27), d * .02, d * .02)
        for x in (d * .262, d * .738):                       # Ohren
            p.drawLine(QPointF(x, d * .47), QPointF(x, d * .56))
        p.drawLine(QPointF(d * .44, d * .585), QPointF(d * .56, d * .585))
        zu = an and (self._t % 4.2) < .14                    # blinzeln
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#C9FFF2") if an else qf(F.LEISE))
        for x in (d * .415, d * .585):
            p.drawRoundedRect(QRectF(x - d * .03, d * .48 - (d * .006 if zu else d * .034), d * .06, d * .012 if zu else d * .068), d * .02, d * .02)
        p.end()


class Aufgabe(_Flaeche):
    """Eine Aufgabe des Bots: antippen schaltet sie an oder aus, rechts zählt sie mit"""
    BILD = {"einladung": "📍", "zuschauen": "🔍", "tot": "🛡", "bereit": "✓", "like": "👍", "wahl": "👥", "afk": "⏱", "zurueck": "↺"}

    def __init__(self, eltern, x, y, w, h, k: str):
        super().__init__(eltern, x, y, w, h)
        self.k, self.an, self.zahl = k, False, 0
        self.name = ue(bot.MODULE[k][0])
        self.setToolTip(ue(bot.MODULE[k][1]))

    def setzen(self, an: bool, zahl: int) -> None:
        if (an, zahl) != (self.an, self.zahl):
            self.an, self.zahl = an, zahl
            self.update()

    def paintEvent(self, e) -> None:
        p, w, h, an = self._maler(), float(self.width()), float(self.height()), self.an
        r = QRectF(.7, .7, w - 1.4, h - 1.4)
        g = QLinearGradient(0, 0, w, 0)
        g.setColorAt(0, QColor(*A.RGB, (44 if self._hover else 32) if an else (14 if self._hover else 6)))
        g.setColorAt(1, QColor(*A.RGB, 8 if an else 3))
        p.setPen(QPen(paar_verlauf(r, 190, 90), 1.2) if an else QPen(QColor(255, 255, 255, 44 if self._hover else 24), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, 13, 13)
        d = min(h - 16, je(30, 40))
        k = QRectF(je(10, 16), (h - d) / 2, d, d)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(paar_verlauf(k) if an else QColor(255, 255, 255, 16))
        p.drawEllipse(k)
        symbol_malen(p, k, self.BILD[self.k], d * .46, QColor("#04211D") if an else qf(F.LEISE))
        x = k.right() + je(9, 14)
        f = schrift(je(9, 11), 700)
        p.setFont(f)
        p.setPen(qf(F.WEISS if an else F.GEDIMMT))
        z = str(self.zahl) if self.zahl else ""
        fz = schrift(je(12, 17), 800)
        zb = QFontMetricsF(fz).horizontalAdvance(z) + 12 if z else 0
        b = w - x - zb - 10
        p.drawText(QRectF(x, 0, b, h), LINKS, QFontMetricsF(f).elidedText(self.name, Qt.TextElideMode.ElideRight, b))
        if z:
            p.setFont(fz)
            p.setPen(qf(F.TUERKIS if an else F.AUS))
            p.drawText(QRectF(0, 0, w - je(10, 18), h), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), z)
        p.end()


class BotTafel(Tafel):
    ZAEHLER = {"einladung": "einladungen", "tot": "respawns", "bereit": "bereit", "afk": "afk"}

    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        lb = je(196, 380)
        d = je(150, 250)
        kh = je(40, 52)
        th = zeilenhoehe(schrift(je(13, 17), 800))
        y0 = max(0, (h - d - th - kh - self.ch - je(42, 68)) // 2) if je(0, 1) else 0
        self.kopf = BotKopf(self, (lb - d) // 2, y0, d)
        y1 = y0 + d + je(4, 10)
        self.zustand = self.text(0, y1, lb, th, "", groesse=je(13, 17), gewicht=800, fg=F.WEISS, ausrichtung="mitte", kuerzen=True)
        self.letzte = self.text(0, y1 + th + 2, lb, je(18, 22), "", groesse=je(8.5, 9.5), fg=F.GEDIMMT, ausrichtung="mitte", kuerzen=True)
        self.lb = lb
        self.knopf = StartKnopf(self, 0, y1 + th + je(26, 38), kh, je(10.5, 12.5))
        self.knopf.geklickt.connect(lambda: self.hub.bot_klick(not bot.an))
        self.wo = Wahl(self, 0, 0, self.ch, [("unsichtbar", je(ue("Hinten"), ue("Im Hintergrund"))), ("vorne", je(ue("Vorne"), ue("Im Vordergrund")))], self.gr, je(12, 15))
        self.wo.gewaehlt.connect(lambda wo: self.hub.wo_klick("fenster" if wo != "vorne" and cashflow.sichtbar else wo))
        self.wo.setToolTip(ue("Im Hintergrund: GTA kommt nie nach vorne.\nIm Vordergrund: GTA kommt für jede Taste kurz nach vorne. Braucht keine Zusatzprogramme."))
        self.wo.move((lb - self.wo.width()) // 2, self.knopf.y() + kh + je(12, 20))
        x0, luft = lb + je(14, 40), je(7, 12)
        n = len(bot.MODULE)
        sp = 2
        zeilen = (n + sp - 1) // sp
        b, zh = (w - x0 - (sp - 1) * luft) // sp, min(je(64, 92), (h - (zeilen - 1) * luft) // zeilen)
        oy = max(0, (h - zeilen * zh - (zeilen - 1) * luft) // 2) if je(0, 1) else 0
        self.aufgaben = {}
        for i, m in enumerate(bot.MODULE):
            a = self.aufgaben[m] = Aufgabe(self, x0 + i % sp * (b + luft), oy + i // sp * (zh + luft), b, zh, m)
            a.geklickt.connect(lambda m=m: self.hub.bot_modul_klick(m, not bot.module[m]))

    def akt(self) -> None:
        self.kopf.setzen(bot.an)
        self.zustand.setzen((bot.zustand or ue("Spielt mit")) if bot.an else ue("Aus"))
        self.zustand.farbe(F.ORANGE if bot.an and bot.blind() else F.WEISS if bot.an else F.GEDIMMT)
        self.letzte.setzen(bot.letzte if bot.an else "")
        self.knopf.setzen(ue("Stoppen") if bot.an else ue("Bot starten"), "stopp" if bot.an else "start")
        self.knopf.move((self.lb - self.knopf.width()) // 2, self.knopf.y())
        self.wo.setzen("vorne" if cashflow.wo() == "vorne" else "unsichtbar")
        for m, a in self.aufgaben.items():
            a.setzen(bot.module[m], bot.zaehler.get(self.ZAEHLER.get(m, ""), 0))


# ======================================================================================================================
# Arena-Grind (unverändert, im Versuch)
# ======================================================================================================================
class ArenaTafel(Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        k1 = zeilenhoehe(schrift(je(13, 16), 800))
        self.text(0, 0, w - 130, k1, ue("Arena-Punkte sammeln"), groesse=je(13, 16), gewicht=800, fg=F.WEISS)
        self.probe()
        y1 = k1 + je(14, 26)
        self.ablauf = Ablauf(self, 0, y1, w, je(72, 78), je(9, 10))
        yy, zh, lw = y1 + je(84, 112), je(38, 52), je(96, 150)
        self.wahl = {}
        for i, (gruppe, text, felder) in enumerate((
                ("rolle", ue("Dieser PC ist"), [("helper", "Helper"), ("winner", "Winner"), ("winner2", "Winner 2")]),
                ("spieler", ue("Anzahl"), [(2, ue("2 Spieler")), (3, ue("3 Spieler"))]),
                ("launcher", "Launcher", [(0, "Steam"), (1, "Epic")]))):
            self.text(0, yy + i * zh, lw - 8, self.ch, text, groesse=je(9, 10), gewicht=700, fg=F.TEXT, mitte=True)
            v = self.wahl[gruppe] = Wahl(self, lw, yy + i * zh, self.ch, felder, self.gr, je(11, 15))
            v.gewaehlt.connect(lambda wert, gruppe=gruppe: self.hub.arena_segment_klick(gruppe, wert))
        yy += 3 * zh
        self.text(0, yy, lw - 8, self.ch, ue("Extras"), groesse=je(9, 10), gewicht=700, fg=F.TEXT, mitte=True)
        platz = Klein(self, 0, 0, self.ch, ue("Position ändern"), "🖥️", self.gr)
        platz.geklickt.connect(self.hub.platz_klick)
        self.reihe(lw, yy, w - lw, [*self.nachts("arena"), platz])
        sh = je(44, 52)
        self.knopf = StartKnopf(self, 0, yy + zh + je(8, 18), sh, je(11, 12.5))
        self.knopf.geklickt.connect(self.klick)
        self.spieler = Klein(self, 0, self.knopf.y() + (sh - 30) // 2, 30, ue("Spieler einrichten"), gr=self.gr)
        self.spieler.geklickt.connect(lambda: self.f.seite_zeigen("arena"))

    def klick(self) -> None:
        if arenagrind.laeuft():
            arenagrind.beenden()
            self.f.aktualisieren()
        else:
            self.hub.arena_start_klick()

    def akt(self) -> None:
        al = arenagrind.laeuft()
        for gruppe, w in self.wahl.items():
            w.setzen(arenagrind.form[gruppe], fest=al)
        self.ablauf.setzen((
            (ue("Einmal einrichten"), ue("Rolle wählen und die Spieler eintragen")),
            (ue("GTA startet"), ue("Der Hub öffnet es und geht in die Arena")),
            (ue("Runde um Runde"), ue("Läuft, bis du es beendest")),
            (ue("Esc beendet"), ue("Eine Sekunde halten, GTA bleibt offen"))), 3 if al else 0)
        self.knopf.setzen(ue("Stoppen") if al else ue("Arena-Grind starten"), "stopp" if al else "start")
        self.spieler.move(self.knopf.width() + 14, self.spieler.y())


# ======================================================================================================================
# Job-Warp: hier wird nur eingerichtet, gewarpt wird in GTA
# ======================================================================================================================
class Strecke(QWidget):
    """Hintergrund der Job-Warp-Tafel: ein Stadtplan, auf dem eine Route von Punkt zu Punkt springt"""

    def __init__(self, eltern, w, h):
        super().__init__(eltern)
        self.setGeometry(0, 0, int(w), int(h))
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        pfad = QPainterPath()
        pfad.addRoundedRect(QRectF(.7, .7, w - 1.4, h - 1.4), 15, 15)
        g = QLinearGradient(0, 0, w, h)
        g.setColorAt(0, QColor("#0E1420"))
        g.setColorAt(1, QColor("#0A1A1C"))
        p.fillPath(pfad, g)
        p.setClipPath(pfad)
        p.setPen(QPen(QColor(255, 255, 255, 9), 1))          # Häuserblöcke
        for i in range(-4, 40):
            p.drawLine(QPointF(i * 62, 0), QPointF(i * 62 + h * .35, h))
            p.drawLine(QPointF(0, i * 46), QPointF(w, i * 46 - w * .09))
        p.setPen(QPen(QColor(255, 255, 255, 20), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for a, b in (((-.05, .78), (1.05, .42)), ((.30, -.1), (.52, 1.1)), ((.70, -.1), (.86, 1.1))):
            p.drawLine(QPointF(a[0] * w, a[1] * h), QPointF(b[0] * w, b[1] * h))
        weg = QPainterPath(QPointF(w * .60, h * .93))
        weg.cubicTo(QPointF(w * .68, h * .55), QPointF(w * .84, h * 1.0), QPointF(w * .94, h * .60))
        p.setPen(QPen(paar_verlauf(QRectF(w * .6, 0, w * .4, h), 200, 200), 2.2, Qt.PenStyle.DashLine, Qt.PenCapStyle.RoundCap))
        p.drawPath(weg)
        for q, r in ((QPointF(w * .60, h * .93), 5), (QPointF(w * .94, h * .60), 8)):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(*A.RGB, 50))
            p.drawEllipse(q, r * 2.1, r * 2.1)
            p.setBrush(QColor(*A.RGB))
            p.drawEllipse(q, r, r)
        v = QLinearGradient(0, 0, w * .75, 0)                # links liegt die Liste: dort ruhiger
        v.setColorAt(0, QColor(8, 12, 16, 220))
        v.setColorAt(1, QColor(8, 12, 16, 0))
        p.fillPath(pfad, v)
        p.setClipping(False)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(paar_verlauf(QRectF(0, 0, w, h), 110, 70), 1.2))
        p.drawPath(pfad)
        p.end()


class WarpTafel(Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        R = je(14, 26)
        Strecke(self, w, h)
        k1 = zeilenhoehe(schrift(je(13, 17), 800))
        self.text(R, R, w - 200, k1, ue("Job-Warp einrichten"), groesse=je(13, 17), gewicht=800, fg=F.WEISS)
        Probe(self, w - R, R + (k1 - je(20, 24)) // 2)
        lb = je(360, 640, 760)
        y1 = R + k1 + je(12, 24)
        y1 = self._punkt(1, R, y1, "Bots")
        lh = h - y1 - R - self.ch - 10
        self.liste = WarpListe(self, R, y1, lb - R, min(lh, je(300, 420)), je(9, 10))
        self.liste.hoch.connect(lambda i: (jobwarp.hoch(i), self.f.aktualisieren()))
        self.liste.weg.connect(lambda i: (jobwarp.entfernen(i), self.f.aktualisieren()))
        self.liste.benannt.connect(lambda i, name: (jobwarp.umbenennen(i, name), self.f.aktualisieren()))
        self.link = Klein(self, 0, 0, self.ch, ue("Kopierten Link einfügen"), "🔗", self.gr)
        self.link.setToolTip(ue("Nimmt die Steam-Profile auf, deren Adresse du gerade kopiert hast"))
        self.link.geklickt.connect(self.hub.jobwarp_einfuegen)
        self.gruppe = Klein(self, 0, 0, self.ch, ue("Steam-Gruppe öffnen"), gr=self.gr)
        self.gruppe.setToolTip(ue("Tritt der Gruppe bei und such im Gruppenchat nach „!“. Bots mit „差传“ im Namen sind für den Job-Warp"))
        self.gruppe.geklickt.connect(lambda: webbrowser.open(jobwarp.GRUPPE))
        self.reihe(R, self.liste.y() + self.liste.height() + 10, lb, [self.link, self.gruppe])
        xr = lb + je(20, 60)
        br = w - xr - R
        y2 = R + k1 + je(12, 24)
        y2 = self._punkt(2, xr, y2, ue("Taste im Job"))
        self.taste = Klein(self, xr, y2, je(36, 46), " ", "⌨", je(10, 12))
        self.taste.setToolTip(ue("Taste ändern"))
        self.taste.geklickt.connect(lambda: self.f.taste_zeigen("jobwarp"))
        y3 = y2 + je(36, 46) + je(22, 40)
        y3 = self._punkt(3, xr, y3, ue("In GTA"))
        self.wo = self.text(xr, y3, br, je(60, 70), "", groesse=je(9.5, 11.5), fg=F.TEXT, umbruch=True)

    def _punkt(self, nr: int, x, y, titel) -> int:
        h = je(22, 28)
        k = Nummer(self, x, y, h, nr)
        self.text(x + k.width() + 10, y, min(260, self.width() - x - k.width() - 20), h, titel, groesse=je(10.5, 13), gewicht=700, fg=F.WEISS, mitte=True)
        return y + h + je(8, 14)

    def akt(self) -> None:
        bots = jobwarp.bots()
        self.liste.setzen(bots)
        self.gruppe.setVisible(not bots)
        self.taste.beschriften(hubkeys.text("jobwarp") or ue("Taste wählen"))
        t = hubkeys.text("chat")
        self.wo.setzen(ue("{1} drücken, „Teleport“ wählen, Ziel anklicken.", t) if t else ue("Overlay öffnen, „Teleport“ wählen, Ziel anklicken."))


class Nummer(QWidget):
    def __init__(self, eltern, x, y, d, nr: int):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(d), int(d))
        self.nr = nr

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(paar_verlauf(r))
        p.drawEllipse(r)
        p.setFont(schrift(je(9, 11), 800))
        p.setPen(QColor("#04211D"))
        p.drawText(r, MITTE, str(self.nr))
        p.end()


# ======================================================================================================================
class SkriptSeite(Seite):
    TAFELN = (("afk", "AFK", AfkTafel), ("bot", "Bot", BotTafel), ("arena", "Arena-Grind", ArenaTafel), ("jobwarp", "Job-Warp", WarpTafel))

    def __init__(self, f):
        super().__init__(f)
        self.f = f
        L = layout
        self.titel(ue("Skripte"), akzent=AKZENT["cashflow"])
        y, th, P = L.OBEN + je(46, 72), je(32, 38), je(16, 28)
        h = min(L.HOEHE - y - je(12, 30), je(540, 660, 720))
        self.feld = ReiterFeld(self, L.CX - self.OX, y, L.GW, h, [(k, ue(n)) for k, n, _t in self.TAFELN], th, je(9.5, 10.5))
        self.feld.gewaehlt.connect(self.reiter_setzen)
        oben = y + th + je(12, 24)
        self.tafeln = {k: t(self, L.CX - self.OX + P, oben, L.GW - 2 * P, y + h - oben - je(12, 24)) for k, _n, t in self.TAFELN}
        self.art = "cashflow" if ini.lesen(language.INI, "Skripte", "Art", "online") == "cashflow" else "online"
        self.uhr = QTimer(self)                              # Zeiten laufen weiter, solange die Seite offen ist
        self.uhr.setInterval(500)
        self.uhr.timeout.connect(lambda: self.isVisible() and self.akt())
        self.uhr.start()
        self.reiter_setzen(ini.lesen(language.INI, "Skripte", "Reiter", "afk"), merken=False)

    def reiter_setzen(self, k: str, merken: bool = True) -> None:
        k = k if k in self.tafeln else "afk"
        self.feld.setzen(k)
        for n, t in self.tafeln.items():
            t.setVisible(n == k)
        self.akt()
        if merken:
            ini.schreiben(language.INI, "Skripte", "Reiter", k)

    def art_setzen(self, m: str) -> None:
        """AFK mit Geldfluss („cashflow“) oder ohne („online“) – nicht, solange es läuft"""
        if not cashflow.aktiv() and not cashflow.stoppt():
            self.art = m
            ini.schreiben(language.INI, "Skripte", "Art", m)
        self.akt()

    def akt(self) -> None:
        self.tafeln[self.feld.wahl].akt()
