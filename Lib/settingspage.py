"""Seite „Einstellungen“: GTAs eigene Einstellungen (Lib/gtapage.py), die Erweiterungen, der Hub selbst und die Cloud-Sicherung in einem
Feld mit Reitern. Dazu die Infoseite „GTA-Index“: alle Menüs, die der Hub kennt, und wie schnell GTA reagiert."""
import math
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PySide6.QtWidgets import QScrollArea, QWidget

from Module import crew, extensions, nightmode

from . import backup, gtaindex, language, layout, steamhold, unlock, update
from .cards import Karte, Knopf, Schalter, paar_verlauf, qf
from .choicesheet import ListenAuswahl
from .danger import GefahrKnopf
from .gtapage import GtaSeite
from .hubkeys import mit_tasten
from .language import ue
from .layout import AKZENT, GROESSEN, Seite, groesse_text, je
from .startparts import Gruppe, Klein, Stand, Wahl, umbrechen
from .ui import A, AKZENT_WAHL, F, Text, schrift, zeilenhoehe
from .version import VERSION

LINKS = int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
MITTE = int(Qt.AlignmentFlag.AlignCenter)


class _Tafel(QWidget):
    """Inhalt eines Reiters; hoch = so viel Platz braucht er"""
    hoch = 0

    def __init__(self, seite, x, y, w, h):
        super().__init__(seite)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.seite, self.f, self.hub = seite, seite.f, seite.f.hub
        self.ch, self.gr = je(28, 32), je(8.5, 9.5)
        self.hide()

    def akt(self) -> None: ...


# ======================================================================================================================
# Hub
# ======================================================================================================================
class HubTafel(_Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        self.zh, self.kh = je(35, 52), je(24, 34)
        sp, lu = je(1, 2), je(7, 16)
        b = (w - (sp - 1) * lu) // sp
        hub = self.hub
        # --- der Hub
        self.upd = Klein(self, 0, 0, self.ch, ue("Nach Updates suchen"), gr=self.gr)
        self.upd.geklickt.connect(hub.update_klick)
        self.groesse = Wahl(self, 0, 0, self.ch, [(n, groesse_text(n)) for n in GROESSEN], self.gr, je(9, 14))
        self.groesse.gewaehlt.connect(hub.groesse_wechseln)
        self.thema = Wahl(self, 0, 0, self.ch, [("nacht", ue("Nachtgrün")), ("blau", ue("Blau"))], self.gr, je(11, 15))
        self.thema.gewaehlt.connect(hub.thema_wechseln)
        self.sprache = Wahl(self, 0, 0, self.ch, [("de", "Deutsch"), ("en", "English")], self.gr, je(11, 15))
        self.sprache.gewaehlt.connect(hub.sprache_wechseln)
        y1 = self._gruppe(0, 0, b, "Hub", ((ue("Version"), self.upd), (ue("Fenstergröße"), self.groesse), (ue("Farbe"), self.thema), (ue("Sprache"), self.sprache)))
        # --- GTA
        self.echt = Schalter(self, 0, 0)
        self.echt.setToolTip(ue("Dein Controller steuert GTA auch, wenn ein anderes Fenster vorne ist"))
        self.echt.umgeschaltet.connect(hub.controller_bleibt_klick)
        self.htpc = Schalter(self, 0, 0)
        self.htpc.setToolTip(ue("Crew-Lobby beitreten und Crew commenden"))
        self.htpc.umgeschaltet.connect(self._htpc)
        zeiten = Klein(self, 0, 0, self.ch, ue("Öffnen"), gr=self.gr)
        zeiten.geklickt.connect(lambda: self.f.seite_zeigen("zeiten"))
        index = Klein(self, 0, 0, self.ch, ue("Ansehen"), gr=self.gr)
        index.geklickt.connect(lambda: self.f.seite_zeigen("index"))
        x2, y2 = (b + lu, 0) if sp == 2 else (0, y1 + lu)
        y2 = self._gruppe(x2, y2, b, "GTA", ((ue("Controller bleibt bei GTA"), self.echt), (ue("Ich bin in der HTPC-Crew"), self.htpc),
                                             (ue("Wartezeiten"), zeiten), (ue("GTA-Index"), index)))
        # --- Skripte
        frei = unlock.an()
        self.skripte = Klein(self, 0, 0, self.ch, ue("Ausblenden"), gr=self.gr) if frei else GefahrKnopf(self, 0, 0, self.ch, ue("Aktivieren …"), self.gr)
        self.skripte.geklickt.connect(hub.skripte_frei_klick)
        self.hoch = self._gruppe(0, max(y1, y2) + lu, w, "", ((ue("Skripte"), self.skripte),), gefahr=not frei)
        self.stand = {}

    def _gruppe(self, x, y, b, titel, zeilen, gefahr=False) -> int:
        kh = self.kh if titel else 0
        Gruppe(self, x, y, b, kh, self.zh, len(zeilen), titel, je(9, 10.5), gefahr).lower()
        y += kh
        for name, teil in zeilen:
            t = Text(self, x + 14, y, b - 40 - teil.width(), self.zh, name, groesse=je(9, 10.5), gewicht=600, fg=F.TEXT, mitte=True, kuerzen=True)
            teil.move(int(x + b - 14 - teil.width()), int(y + (self.zh - teil.height()) // 2))
            teil.raise_()
            teil.name = t
            teil.rechts = x + b - 14
            y += self.zh
        return y

    def _htpc(self, an: bool) -> None:
        crew.htpc_setzen(an)
        self.hub.fenster_neu_bauen()                         # Overlay und Hotkeys zeigen die Crew dann (nicht) mehr

    def akt(self) -> None:
        self.echt.setzen(steamhold.echt)
        self.htpc.setzen(crew.htpc())
        self.sprache.setzen(language.aktiv)
        st = update.stand
        self.upd.beschriften({"neu": ue("Update {1} installieren", update.neueste), "laedt": ue("Lädt …"), "sucht": ue("Sucht …"),
                              "fertig": ue("Startet neu …")}.get(st, ue("Nach Updates suchen")), hell=st == "neu")
        self.upd.setzen(st not in ("laedt", "sucht", "fertig", "git"))
        self.upd.move(int(self.upd.rechts - self.upd.width()), self.upd.y())
        self.upd.name.setzen(f"{ue('Version')} {VERSION}" + (f"  ·  {ue('aktuell')}" if st == "aktuell" else ""))
        self.groesse.setzen(next((n for n, m in GROESSEN.items() if m == (layout.BREITE, layout.HOEHE)), None))
        gemerkt = self.hub.thema_gemerkt()                   # gewählt, aber der Neustart wartet noch
        self.thema.setzen(gemerkt)
        self.thema.name.setzen(ue("Farbe") + ("" if gemerkt == AKZENT_WAHL else mit_tasten("  ·  " + ue("nach dem Neustart (Umschalt+F12)"))))


# ======================================================================================================================
# Erweiterungen
# ======================================================================================================================
class Geraet(QWidget):
    """Bild zur Erweiterung: ein Lüfter, der sich dreht, oder ein Lichtstreifen in Regenbogenfarben"""

    def __init__(self, eltern, x, y, w, h, was: str):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        self.was, self.bereit, self.test, self._w, self._hell = was, False, False, 0.0, 1.0
        self.uhr = QTimer(self)
        self.uhr.setInterval(33)
        self.uhr.timeout.connect(self._tick)
        self.uhr.start()

    def _tick(self) -> None:
        if self.isVisible():
            self._w += (1.2 if self.test else 6.5) if self.bereit else 0     # beim Test läuft er so leise wie danach beim Skript
            ziel = .08 if self.test else 1.0 if self.bereit else .4
            self._hell += (ziel - self._hell) * .06
            if self.bereit or abs(ziel - self._hell) > .01:
                self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        self._luefter(p, w, h) if self.was == "luefter" else self._licht(p, w, h)
        p.end()

    def _luefter(self, p, w, h) -> None:
        d = min(w, h) - 6
        m = QPointF(w / 2, h / 2)
        g = QRadialGradient(m, d * .7)
        g.setColorAt(.2, QColor(*A.RGB, int(70 * self._hell)))
        g.setColorAt(1, QColor(*A.RGB, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        p.drawRect(QRectF(0, 0, w, h))
        r = QRectF(m.x() - d / 2, m.y() - d / 2, d, d)
        p.setBrush(QColor(12, 18, 22))
        p.setPen(QPen(QColor(255, 255, 255, 46), 1.4))
        p.drawRoundedRect(r, d * .14, d * .14)
        for a, b in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            p.drawEllipse(QPointF(m.x() + a * d * .42, m.y() + b * d * .42), d * .026, d * .026)
        p.setBrush(QColor(6, 9, 12))
        p.drawEllipse(m, d * .44, d * .44)
        p.save()
        p.translate(m)
        p.rotate(self._w)
        v = QLinearGradient(0, -d * .42, 0, 0)
        v.setColorAt(0, qf(A.H2, int(90 + 140 * self._hell)))
        v.setColorAt(1, qf(A.H1, int(60 + 120 * self._hell)))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(v)
        for _i in range(7):
            b = QPainterPath(QPointF(-d * .035, -d * .10))
            b.cubicTo(QPointF(-d * .16, -d * .22), QPointF(-d * .13, -d * .38), QPointF(d * .02, -d * .41))
            b.cubicTo(QPointF(d * .10, -d * .40), QPointF(d * .02, -d * .24), QPointF(d * .05, -d * .10))
            b.closeSubpath()
            p.drawPath(b)
            p.rotate(360 / 7)
        p.restore()
        p.setBrush(QColor("#10171B"))
        p.setPen(QPen(paar_verlauf(QRectF(m.x() - d * .1, m.y() - d * .1, d * .2, d * .2)), 2))
        p.drawEllipse(m, d * .095, d * .095)

    def _licht(self, p, w, h) -> None:
        n, hell = 14, self._hell
        for reihe in range(3):
            y = h * (.24 + reihe * .26)
            b = (w - 16) / n
            for i in range(n):
                c = QColor.fromHsvF(((i / n + reihe * .12 + self._w / 720) % 1), .78, 1.0)
                q = QPointF(8 + (i + .5) * b, y)
                g = QRadialGradient(q, b * 1.25)
                g.setColorAt(0, QColor(c.red(), c.green(), c.blue(), int(150 * hell)))
                g.setColorAt(1, QColor(c.red(), c.green(), c.blue(), 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(q, b * 1.25, b * 1.25)
                k = QColor(int(26 + (c.red() - 26) * hell), int(30 + (c.green() - 30) * hell), int(34 + (c.blue() - 34) * hell))
                p.setBrush(k)
                p.drawRoundedRect(QRectF(q.x() - b * .34, y - b * .34, b * .68, b * .68), b * .18, b * .18)


class ErweiterungFeld(Karte):
    """Ein Programm: Bild, wofür es ist, die Schritte als Punkte. Ausgeschrieben steht nur der Schritt, der gerade dran ist."""

    def __init__(self, tafel, x, y, w, h, was: str):
        super().__init__(tafel, x, y, w, h, rund=16)
        self.hub, self.was, self.R = tafel.hub, was, je(16, 26)
        R, bh = self.R, je(96, 170)
        self.bild = Geraet(self, R, R, bh * (1 if was == "luefter" else 1.15), bh, was)
        self.tx = R + self.bild.width() + je(14, 24)
        self.py = R + bh + je(14, 28)                        # die Punkte
        kh = je(30, 36)
        self.auf = Klein(self, R, h - R - kh, kh, " ", gr=je(9, 10))
        self.auf.geklickt.connect(lambda: self.hub.erweiterung_knopf(was, "auf"))
        self.test = Klein(self, R, h - R - kh, kh, ue("Testen"), gr=je(9, 10))
        self.test.geklickt.connect(lambda: self.test.geht and self.hub.erweiterung_knopf(was, "testen"))
        self.profil = None
        if was == "luefter":
            self.profil = Knopf(self, R, h - R - kh - je(kh + 8, 0), je(w - 2 * R, 200), kh, "", groesse=je(8.5, 10), gewicht=600, fg=F.TEXT, bg=F.BG2, mitte=True, kuerzen=True)
            self.profil.setIndent(12)
            self.profil.pfeil = True
            self.profil.geklickt.connect(self.profil_waehlen)
        self.schritte, self.fertig, self.dran = extensions.SCHRITTE[was], [], None

    def profil_waehlen(self) -> None:
        alle, jetzt = extensions.profile(), extensions.fc_profil()
        ListenAuswahl(self.window(), self.profil, [(extensions.profil_name(n), n, n == jetzt) for n in alle],
                      lambda n: (extensions.profil_waehlen(n), self.hub.fenster.aktualisieren()), ue("Noch kein Profil"), breit=220).zeigen()

    def akt(self) -> None:
        stand, laeuft = extensions.stand(self.was), nightmode.test == self.was
        fertig = [stand[k] for k, _t, _h in self.schritte]
        self.bild.bereit, self.bild.test = all(fertig), laeuft
        dran = next((i for i, ok in enumerate(fertig) if not ok), None)
        if (fertig, dran) != (self.fertig, self.dran):
            self.fertig, self.dran = fertig, dran
            self.update()
        name, ziel = extensions.naechster(self.was)
        self.auf.beschriften(ue(name), hell=ziel.startswith("https"))
        geht = not nightmode.test and all(fertig)
        self.test.beschriften(ue("Test läuft …") if laeuft else ue("Testen"), hell=geht)
        self.test.setzen(geht)
        self.test.setVisible(all(fertig))
        x = self.R
        if self.profil is not None:
            da = extensions.installiert(self.was)
            profil = extensions.fc_profil()
            self.profil.setVisible(da)
            self.profil.setzen(extensions.profil_name(profil) if profil else ue("Profil wählen"))
            self.profil.farbe(F.TEXT if profil else F.GEDIMMT)
            x += self.profil.width() + 8 if da and je(0, 1) else 0
        for k in (self.auf, self.test):
            k.move(int(x), k.y())
            x += k.width() + 8

    def malen_inhalt(self, p: QPainter) -> None:
        R, w, tx = self.R, self.width(), self.tx
        b = w - tx - R
        f = schrift(je(14, 19), 800)
        m = QFontMetricsF(f)
        fx = schrift(je(9, 10.5))
        mx = QFontMetricsF(fx)
        zeilen = umbrechen(mx, ue(extensions.WOFUER[self.was]), b, 4)
        hoch = m.height() + 6 + len(zeilen) * mx.height()
        y = R + (self.bild.height() - hoch) / 2
        p.setFont(f)
        p.setPen(qf(F.WEISS))
        p.drawText(QRectF(tx, y, b, m.height()), LINKS, extensions.NAMEN[self.was])
        y += m.height() + 6
        p.setFont(fx)
        p.setPen(qf(F.GEDIMMT))
        for z in zeilen:
            p.drawText(QRectF(tx, y, b, mx.height()), LINKS, z)
            y += mx.height()
        # Punkte mit Linie, fertige mit Haken
        n, d = len(self.fertig), je(22, 28)
        if not n:
            return
        weite = (w - 2 * R - d) / (n - 1)
        for i, ok in enumerate(self.fertig):
            k = QRectF(R + i * weite, self.py, d, d)
            jetzt = i == self.dran
            if i:
                an = ok or self.fertig[i - 1] and jetzt
                p.setPen(QPen(QColor(*A.RGB, 130) if an else QColor(255, 255, 255, 30), 2))
                p.drawLine(QPointF(k.x() - weite + d + 6, k.center().y()), QPointF(k.x() - 6, k.center().y()))
            p.setPen(QPen(paar_verlauf(k), 1.8) if ok or jetzt else QPen(QColor(255, 255, 255, 50), 1.2))
            p.setBrush(paar_verlauf(k) if ok else QColor(*A.RGB, 26) if jetzt else QColor(255, 255, 255, 8))
            p.drawEllipse(k.adjusted(1, 1, -1, -1))
            if ok:
                p.setPen(QPen(QColor("#04211D"), 2.2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                c, s = k.center(), d / 28
                p.drawPolyline([QPointF(c.x() - 5 * s, c.y() + .4 * s), QPointF(c.x() - 1.6 * s, c.y() + 4 * s), QPointF(c.x() + 5.2 * s, c.y() - 4 * s)])
            else:
                p.setFont(schrift(je(8.5, 10), 800))
                p.setPen(qf(F.TUERKIS if jetzt else F.LEISE))
                p.drawText(k, MITTE, str(i + 1))
        y = self.py + d + je(12, 22)
        titel, text = (ue("Bereit"), "") if self.dran is None else (ue(self.schritte[self.dran][1]), ue(self.schritte[self.dran][2]))
        f = schrift(je(11, 13), 700)
        m = QFontMetricsF(f)
        p.setFont(f)
        p.setPen(qf(F.GRUEN if self.dran is None else F.WEISS))
        p.drawText(QRectF(R, y, w - 2 * R, m.height()), LINKS, titel)
        y += m.height() + 3
        p.setFont(fx)
        p.setPen(qf(F.TEXT))
        for z in umbrechen(mx, text, w - 2 * R, max(1, int((self.auf.y() - 8 - y) // mx.height()))):
            p.drawText(QRectF(R, y, w - 2 * R, mx.height()), LINKS, z)
            y += mx.height()


class ErweiterungTafel(_Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        lu = je(10, 18)
        b, self.hoch = (w - lu) // 2, min(h, je(370, 430))
        self.felder = [ErweiterungFeld(self, i * (b + lu), 0, b, self.hoch, was) for i, was in enumerate(("luefter", "licht"))]

    def akt(self) -> None:
        for f in self.felder:
            f.akt()


# ======================================================================================================================
# Sicherung
# ======================================================================================================================
class SicherungTafel(_Tafel):
    def __init__(self, seite, x, y, w, h):
        super().__init__(seite, x, y, w, h)
        sh = je(84, 128)
        self.stand = Stand(self, 0, 0, w - 70, sh)
        self.an = Schalter(self, w - 46, (sh - 22) // 2)
        self.an.umgeschaltet.connect(lambda an: (an != backup.an() and self.hub.sicherung_an_klick(), self.f.aktualisieren()))
        ky = sh + je(16, 30)
        self.ordner = Klein(self, 4, ky, je(32, 38), ue("Ordner wählen"), "📁", je(9, 10.5))
        self.ordner.geklickt.connect(self.hub.sicherung_ordner_klick)
        self.zurueck = Klein(self, 4, ky, je(32, 38), ue("Sicherung zurückholen"), "↺", je(9, 10.5))
        self.zurueck.geklickt.connect(lambda: self.zurueck.geht and self.hub.sicherung_zurueck_klick())
        self.zurueck.move(4 + self.ordner.width() + 10, ky)
        self.hoch = ky + je(32, 38)

    def akt(self) -> None:
        o, an, v = backup.ordner(), backup.an(), backup.vorschlag()
        pct, farbe, arbeitet = None, F.GEDIMMT, False
        if not o:
            text = ue("Aus")
        elif backup.stand == "fehler":
            text, farbe, pct = ue("Sicherung fehlgeschlagen"), F.ROT, 100
        elif not an:
            text = ue("Aus")
        elif backup.stand == "sichert":
            text, farbe, arbeitet = ue("Sichert …"), F.TUERKIS, True
        else:
            text, farbe, pct = ue("Gesichert um {1}", time.strftime("%H:%M", time.localtime(backup.zuletzt))) if backup.zuletzt else ue("An"), F.GRUEN, 100
        unter = ue(backup.fehler) if backup.stand == "fehler" and o else o or (ue("Vorschlag: {1}", v) if v else ue("z. B. Google Drive oder OneDrive"))
        self.stand.setzen("☁", text, unter, farbe, pct, arbeitet)
        self.stand.setToolTip(unter)
        self.an.setzen(bool(o and an))
        self.zurueck.setzen(bool(o or v))


# ======================================================================================================================
class EinstellungsSeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        self.f = f
        L = layout
        self.titel(ue("Einstellungen"), akzent=AKZENT["einstellungen"])
        y0 = L.OBEN + je(52, 76)
        self.gt = GtaSeite(f, self, L.CX, y0, L.GW, L.HOEHE - je(16, 30), je,
                           ([("erweiterungen", ue("Erweiterungen"))] if unlock.an() else [])         # nur für die Skripte
                           + [("hub", "Hub"), ("sicherung", ue("Sicherung"))])
        P = je(14, 24)
        oben = y0 + je(30, 38) + je(12, 24)
        self.unter = oben - y0 + je(12, 24)
        platz = L.CX - self.OX + P, oben, L.GW - 2 * P, L.HOEHE - je(16, 30) - oben - je(12, 20)
        self.tafeln = {k: t(self, *platz) for k, t in (("erweiterungen", ErweiterungTafel), ("hub", HubTafel), ("sicherung", SicherungTafel))
                       if k != "erweiterungen" or unlock.an()}
        self.gt.gewechselt.connect(self.reiter)
        self.reiter(self.gt.reiter.wahl)

    def reiter(self, k: str) -> None:
        """Reiter gewechselt. Das Feld ist so hoch, wie sein Inhalt es braucht."""
        for n, t in self.tafeln.items():
            t.setVisible(n == k)
        if k in self.tafeln:
            self.gt.reiter.resize(self.gt.reiter.width(), int(self.unter + self.tafeln[k].hoch))
        if getattr(self.f, "seite", None) == "einstellungen":
            self.f.aktualisieren()

    def akt(self) -> None:
        t = self.tafeln.get(self.gt.reiter.wahl)
        t.akt() if t else self.gt.aktualisieren()


# ======================================================================================================================
# GTA-Index
# ======================================================================================================================
class _Baum(QWidget):
    """Ein Menü als Baum: jede Ebene rückt ein, Linien zeigen, was wozu gehört. Rechts der Name im anderssprachigen GTA."""

    def __init__(self, w: int, menue: dict):
        super().__init__()
        self.zh = je(20, 24)
        self.zeilen = []

        def geh(liste, tiefe, letzte):
            for i, k in enumerate(liste):
                ende = i == len(liste) - 1
                self.zeilen.append((k, tiefe, letzte, ende))
                geh(k.get("items", ()), tiefe + 1, (*letzte, ende))
        geh(menue["items"], 0, ())
        self.setFixedSize(w, len(self.zeilen) * self.zh + 8)

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        hier, dort = ("en", "de") if language.aktiv == "en" else ("de", "en")
        e1, zh, w = je(12, 22), self.zh, self.width()
        beide = w > 260                                      # im kleinen Fenster nur die eigene Sprache
        f1, f2, f3 = schrift(je(9, 10.5), 700), schrift(je(8.5, 10), 500), schrift(je(8, 9))
        for i, (k, tiefe, letzte, ende) in enumerate(self.zeilen):
            y, x = i * zh, tiefe * e1
            if y + zh < e.rect().top() or y > e.rect().bottom():
                continue
            p.setPen(QPen(QColor(255, 255, 255, 34), 1))
            for t in range(1, tiefe):
                if not letzte[t]:
                    p.drawLine(QPointF((t - 1) * e1 + 6, y), QPointF((t - 1) * e1 + 6, y + zh))
            if tiefe:
                lx = (tiefe - 1) * e1 + 6
                p.drawLine(QPointF(lx, y), QPointF(lx, y + (zh / 2 if ende else zh)))
                p.drawLine(QPointF(lx, y + zh / 2), QPointF(lx + e1 * .5, y + zh / 2))
            p.setFont(f1 if not tiefe else f2)
            p.setPen(qf(F.WEISS if not tiefe else F.TEXT))
            m = QFontMetricsF(p.font())
            b = (w * .58 if beide else w) - x
            p.drawText(QRectF(x, y, b, zh), LINKS, m.elidedText(k[hier], Qt.TextElideMode.ElideRight, b))
            if not beide:
                continue
            p.setFont(f3)
            p.setPen(qf(F.LEISE))
            p.drawText(QRectF(w * .6, y, w * .4, zh), LINKS, QFontMetricsF(f3).elidedText(k[dort], Qt.TextElideMode.ElideRight, w * .4))
        p.end()


class _Zeiten(QWidget):
    """Gemessene Zeiten als Balken, die kürzeste zuerst"""
    NAMEN = {"key_hold_min": "Taste halten", "key_pause_min": "Tastenabstand", "enter_after_menu": "Enter danach", "menu_back": "Zurück",
             "menu_open": "Interaktionsmenü", "submenu_open": "Untermenü", "menu_reopen": "Menü erneut", "phone_step": "Handyliste",
             "pause_enter": "Reiter öffnen", "pause_open": "Pausenmenü", "pause_reopen": "Pausenmenü erneut", "pause_tab": "Reiter wechseln",
             "phone_open": "Handy öffnen"}

    def __init__(self, eltern, x, y, w, h):
        super().__init__(eltern)
        self.setGeometry(int(x), int(y), int(w), int(h))
        ms = gtaindex.laden()["ms"]
        self.werte = sorted(((v, self.NAMEN[k]) for k, v in ms.items() if k in self.NAMEN), key=lambda z: z[0])

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, n = float(self.width()), len(self.werte)
        zh = min(je(30, 42), self.height() / max(1, n))
        groesster = max(v for v, _n in self.werte)
        f, fz = schrift(je(8, 9.5), 600), schrift(je(8.5, 10), 800)
        for i, (v, name) in enumerate(self.werte):
            y = i * zh
            p.setFont(f)
            p.setPen(qf(F.TEXT))
            p.drawText(QRectF(0, y, w - 60, zh * .55), LINKS, QFontMetricsF(f).elidedText(ue(name), Qt.TextElideMode.ElideRight, w - 64))
            p.setFont(fz)
            p.setPen(qf(F.TUERKIS))
            p.drawText(QRectF(w - 70, y, 70, zh * .55), int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter), f"{v} ms")
            r = QRectF(0, y + zh * .62, w, 4)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 16))
            p.drawRoundedRect(r, 2, 2)
            p.setBrush(paar_verlauf(r, quer=True))
            p.drawRoundedRect(QRectF(0, r.y(), max(4, w * math.sqrt(v / groesster)), 4), 2, 2)
        p.end()


class IndexSeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        L = layout
        self.titel(ue("GTA-Index"), akzent=AKZENT["einstellungen"], zurueck=(ue("Einstellungen"), "einstellungen"))
        oben, unten, lu = L.OBEN + je(54, 82), L.HOEHE - je(16, 30), je(10, 16)
        h, n = unten - oben, len(gtaindex.laden()["menus"])
        zb = je(190, 330)
        b = (L.GW - zb - n * lu) // n
        k1 = zeilenhoehe(schrift(je(11, 14), 800))
        for i, m in enumerate(gtaindex.laden()["menus"]):
            x, R = L.CX - self.OX + i * (b + lu), je(12, 20)
            Karte(self, x, oben, b, h)
            Text(self, x + R, oben + R, b - 2 * R, k1, m["en" if language.aktiv == "en" else "de"], groesse=je(11, 14), gewicht=800, fg=F.WEISS)
            s = QScrollArea(self)
            s.setGeometry(int(x + R), int(oben + R + k1 + 10), int(b - R - 8), int(h - 2 * R - k1 - 10))
            s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
            s.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }")
            s.setWidget(_Baum(int(b - R - 24), m))
        x, R = L.CX - self.OX + n * (b + lu), je(12, 20)
        Karte(self, x, oben, zb, h)
        Text(self, x + R, oben + R, zb - 2 * R, k1, ue("Reaktionszeiten"), groesse=je(11, 14), gewicht=800, fg=F.WEISS)
        _Zeiten(self, x + R, oben + R + k1 + 14, zb - 2 * R, h - 2 * R - k1 - 14 - 22)
        Text(self, x + R, unten - R - 14, zb - 2 * R, 18, "2560 × 1440  ·  120 FPS", groesse=je(8, 8.5), fg=F.LEISE)

    def akt(self) -> None: ...
