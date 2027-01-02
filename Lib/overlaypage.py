"""Seite „Overlay“ (2.0): eine Bühne zeigt, wie der Chat über GTA liegt, daneben steht alles, was man daran einstellt. Geschrieben wird
in GTA, hier ist nur die Vorschau. Crew-Lobby und Commend sieht nur, wer in der HTPC-Crew ist (Einstellungen > Hub)."""
import os
import random
import threading
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFontMetricsF, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtWidgets import QApplication, QInputDialog, QWidget

from Module import arenagrind, cashflow, channel, crew, gtasettings, gtastart, gtawindow, webchannel, webmap

from . import clock, emojis, gta, hubkeys, ini, layout, winapi
from .cards import Knopf, Schalter, kappe_malen, verlauf_rahmen
from .chatoverlay import ChatOverlay, schluessel
from .hubkeys import mit_tasten
from .language import ue
from .layout import AKZENT, Seite, je
from .log import protokoll
from .startparts import Chip, Klein, StartKnopf, kreisel, dreht
from .ui import A, F, schrift, zeilenhoehe

MELDEFARBEN = {"ok": F.GRUEN, "warn": F.GELB, "fehler": F.ROT}


def _qf(f: str, a: int = 255) -> QColor:
    c = QColor("#" + f)
    c.setAlpha(a)
    return c


def _beispiel() -> list:
    """Nachrichten für die Bühne, solange noch keine echten gelesen sind"""
    z = [("LunaVortex", ue("wer hat Lust auf Cayo? 💰")), ("Kr4ken", ue("bin dabei, gib mir 2 min")), ("Zer0Cool", ue("brauche Hilfe beim Verkauf, 4 Vans")),
         ("LunaVortex", ue("unterwegs 🔥")), ("SilentFox", ue("gg, danke an alle"))]
    return [{"id": str(i + 1), "autor": a, "zeit": f"21:{i:02d}", "text": [t], "antwort": ""} for i, (a, t) in enumerate(z)]


class Buehne(QWidget):
    """Ein Bildschirm mit angedeutetem GTA und dem echten Chat darauf, an seinem Platz. Darüber legt sich, was gerade
    ist: aus, pausiert, lädt, anmelden. Der große Knopf in der Mitte gehört der Seite."""

    def __init__(self, eltern, x, y, w, h, klick):
        super().__init__(eltern)
        self.setGeometry(x, y, w, h)
        self._klick = klick
        self.ov = ChatOverlay()
        self._chat = self._welt = None
        self._stand = None
        self.symbol = self.titel = self.unter = ""
        self.farbe, self.laedt, self.klickbar = F.TEXT, False, False

    # --- Was zu sehen ist -------------------------------------------------------------------------------------------
    def chat_setzen(self, nachrichten: list, stand) -> None:
        if stand == self._stand:
            return
        self._stand = stand
        n = nachrichten[-ChatOverlay.LETZTE:] or _beispiel()
        jetzt = clock.jetzt()
        w, h = self.width(), self.height()
        g = channel.overlay_groesse()                    # an seinem Platz, aber größer als maßstäblich: so lässt er sich lesen
        self.ov.groesse = g | {"breite": je(56, 46), "oben": je(18, 24), "hoehe": je(66, 58), "schrift": je(.62, .74) * 1080 / h * 100}
        self.ov.eingeklappt = self.ov.offen = False
        self.ov._kanal, self.ov._n = channel.daten.get("kanal") or "crew-chat", n
        self.ov._erst = {schluessel(x): jetzt - (1000 if i >= len(n) - 3 else 600000) for i, x in enumerate(n)}   # die letzten frisch, der Rest grau
        self.ov._geo = None
        self.ov.platzieren((0, 0, w, h))
        self.ov._bauen()
        dpr = self.devicePixelRatioF()
        bild = QPixmap(round(self.ov.width() * dpr), round(self.ov.height() * dpr))
        bild.setDevicePixelRatio(dpr)
        bild.fill(Qt.GlobalColor.transparent)
        self.ov.render(bild)
        self._chat = bild, self.ov._geo[:2]
        self.update()

    def status(self, symbol: str = "", titel: str = "", unter: str = "", farbe: str = F.TEXT, laedt: bool = False, klickbar: bool = False) -> None:
        neu = symbol, titel, unter, farbe, laedt, klickbar
        if neu != (self.symbol, self.titel, self.unter, self.farbe, self.laedt, self.klickbar):
            self.symbol, self.titel, self.unter, self.farbe, self.laedt, self.klickbar = neu
            self.setCursor(Qt.CursorShape.PointingHandCursor if klickbar else Qt.CursorShape.ArrowCursor)
            dreht(self, laedt)
            self.update()

    def mousePressEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.klickbar:
            self._klick()

    # --- Malen ------------------------------------------------------------------------------------------------------
    def _welt_malen(self, w: int, h: int) -> QPixmap:
        """Los Santos bei Nacht: Himmel, Berge, Hochhäuser mit Licht, unten die Straße. Immer dieselbe Stadt."""
        z = random.Random(7)
        dpr = self.devicePixelRatioF()
        pm = QPixmap(round(w * dpr), round(h * dpr))
        pm.setDevicePixelRatio(dpr)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QLinearGradient(0, 0, 0, h)
        for ort, f in ((0, "0B1230"), (.42, "27245A"), (.64, "7A3B6B"), (.76, "D9765A"), (1, "120D1C")):
            g.setColorAt(ort, QColor("#" + f))
        p.fillRect(0, 0, w, h, QBrush(g))
        s = QRadialGradient(QPointF(w * .36, h * .74), w * .30)
        s.setColorAt(0, _qf("FFC58A", 150))
        s.setColorAt(1, _qf("FFC58A", 0))
        p.fillRect(0, 0, w, h, QBrush(s))
        p.setPen(Qt.PenStyle.NoPen)
        for hoehe, farbe, zacken in ((.60, "3A2550", 7), (.67, "251A3B", 9)):          # Berge
            pfad = QPainterPath(QPointF(0, h))
            for i in range(zacken + 1):
                pfad.lineTo(w * i / zacken, h * (hoehe + z.uniform(-.055, .05)))
            pfad.lineTo(w, h)
            p.setBrush(_qf(farbe))
            p.drawPath(pfad)
        x = -10.0
        while x < w:                                                                     # Hochhäuser
            b, hoch = z.uniform(.024, .06) * w, z.uniform(.10, .34) * h * (1.15 - abs(x / w - .58))
            p.setBrush(_qf("0E0B18"))
            p.drawRect(QRectF(x, h * .86 - hoch, b, hoch))
            p.setBrush(_qf("FFD9A0", 120))
            for fy in range(int(hoch / (h * .022))):
                for fx in range(int(b / (w * .0085))):
                    if z.random() < .24:
                        p.drawRect(QRectF(x + 3 + fx * w * .0085, h * .86 - hoch + 4 + fy * h * .022, w * .0032, h * .009))
            x += b + z.uniform(0, .012) * w
        g = QLinearGradient(0, h * .84, 0, h)
        g.setColorAt(0, _qf("15101F"))
        g.setColorAt(1, _qf("08070D"))
        p.setBrush(QBrush(g))
        p.drawRect(QRectF(0, h * .855, w, h * .15))
        p.setPen(QPen(_qf("F0B36A", 90), max(1.2, h * .004), Qt.PenStyle.DashLine))
        p.drawLine(QPointF(0, h * .935), QPointF(w, h * .935))
        # Minikarte, damit man sofort an GTA denkt
        k = QRectF(w * .0175, h * .80, w * .142, h * .165)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(10, 14, 20, 200))
        p.drawRect(k)
        p.setClipRect(k)
        p.setPen(QPen(QColor(200, 210, 225, 120), h * .006))
        for a, e in (((0, .3), (1, .55)), ((.35, 0), (.2, 1)), ((.72, 0), (.8, 1)), ((0, .8), (1, .9))):
            p.drawLine(QPointF(k.x() + a[0] * k.width(), k.y() + a[1] * k.height()), QPointF(k.x() + e[0] * k.width(), k.y() + e[1] * k.height()))
        p.setClipping(False)
        p.fillRect(QRectF(k.x(), k.bottom() + h * .006, k.width() * .49, h * .009), _qf("4D914D"))
        p.fillRect(QRectF(k.x() + k.width() * .51, k.bottom() + h * .006, k.width() * .49, h * .009), _qf("38759A"))
        p.end()
        return pm

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        r = QRectF(1, 1, w - 2, h - 2)
        pfad = QPainterPath()
        pfad.addRoundedRect(r, 14, 14)
        p.save()
        p.setClipPath(pfad)
        if self._welt is None:
            self._welt = self._welt_malen(w, h)
        p.drawPixmap(0, 0, self._welt)
        zu = bool(self.titel)
        if self._chat is not None:
            p.setOpacity(.22 if zu else 1)
            p.drawPixmap(QPointF(*self._chat[1]), self._chat[0])
            p.setOpacity(1)
        if zu:
            p.fillRect(self.rect(), QColor(6, 8, 14, 168))
            self._status_malen(p, w, h)
        p.restore()
        p.setPen(QPen(verlauf_rahmen(r), 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(pfad)
        p.end()

    def _status_malen(self, p, w: int, h: int) -> None:
        mitte = h * .40
        if self.laedt:
            kreisel(p, QRectF(w / 2 - 17, mitte - 62, 34, 34), 2.6, self)
        elif self.symbol:
            from .cards import symbol_malen
            symbol_malen(p, QRectF(w / 2 - 30, mitte - 72, 60, 52), self.symbol, 34, _qf(self.farbe))
        ft, fu = schrift(je(13, 17), 800), schrift(je(9, 10.5))
        p.setFont(ft)
        p.setPen(_qf(F.WEISS))
        p.drawText(QRectF(20, mitte - 12, w - 40, 32), int(Qt.AlignmentFlag.AlignCenter), self.titel)
        p.setFont(fu)
        p.setPen(_qf(F.GEDIMMT))
        b = min(w - 40, je(320, 520))
        p.drawText(QRectF((w - b) / 2, mitte + 24, b, 60), int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), self.unter)


class Aktion(QWidget):
    """Crew-Lobby oder Commend: große Taste links, Name und Stand, rechts der Knopf"""

    def __init__(self, seite, x, y, w, h, id_: str, name: str):
        super().__init__(seite)
        self.setGeometry(x, y, w, h)
        self.id_, self.name, self.stand, self.farbe, self.rechts = id_, name, "", F.GEDIMMT, 0

    def setzen(self, stand: str, farbe: str, rechts: int) -> None:
        if (stand, farbe, rechts) != (self.stand, self.farbe, self.rechts):
            self.stand, self.farbe, self.rechts = stand, farbe, rechts
            self.setToolTip(stand)
            self.update()

    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        taste = hubkeys.text(self.id_)
        kb = max(je(38, 48), QFontMetricsF(schrift(je(10, 12), 800)).horizontalAdvance(taste) + 20) if taste else 0
        if taste:
            kh = je(30, 36)
            kappe_malen(p, QRectF(1, (h - kh) / 2, kb, kh), taste, je(10, 12))
        x = kb + 14 if taste else 2
        frei = w - x - self.rechts - 8
        fn, fs = schrift(je(10.5, 12.5), 800), schrift(je(8.5, 9.5))
        hn, hs = QFontMetricsF(fn).height(), QFontMetricsF(fs).height()
        y = (h - hn - (hs + 1 if self.stand else 0)) / 2
        p.setFont(fn)
        p.setPen(_qf(F.WEISS))
        p.drawText(QRectF(x, y, frei, hn), int(Qt.AlignmentFlag.AlignVCenter), self.name)
        if self.stand:
            p.setFont(fs)
            p.setPen(_qf(self.farbe))
            p.drawText(QRectF(x, y + hn + 1, frei, hs), int(Qt.AlignmentFlag.AlignVCenter), QFontMetricsF(fs).elidedText(self.stand, Qt.TextElideMode.ElideRight, frei))
        p.end()


def _leiste():
    from .window import EinrichtLeiste
    return EinrichtLeiste


def _feld_stil() -> str:
    from .stepeditor import DB_FELD_STIL
    return DB_FELD_STIL


class OverlaySeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        self.f, self.hub = f, f.hub
        self.titel(ue("Overlay"), akzent=AKZENT["crew"])
        L, lu = layout, je(14, 26)
        oben, unten = L.OBEN + je(46, 66), L.HOEHE - je(14, 30)
        self.htpc = crew.htpc()
        rb, ch = je(216, 340, 420), je(104, 100) if self.htpc else 0
        bb = L.GW - rb - lu
        bh = min(round(bb * 9 / 16), unten - oben - (ch + lu if ch else 0))
        bb = round(bh * 16 / 9)
        rb = L.GW - bb - lu
        x = L.CX - self.OX
        self.buehne = Buehne(self, x, oben, bb, bh, self._buehne_klick)
        self.einrichten = StartKnopf(self.buehne, 0, int(bh * .40) + je(76, 92), je(38, 42), je(10, 11))
        self.einrichten.geklickt.connect(self.einrichten_klick)
        if self.htpc:
            self._crew_bauen(x, oben + bh + lu, bb, ch)
        self._rechts_bauen(x + bb + lu, oben, rb)

    # --- Aufbau -----------------------------------------------------------------------------------------------------
    def _crew_bauen(self, x, y, b, h) -> None:
        self.karte(x + self.OX, y, b, h)
        k, innen, kh = je(1, 2), je(14, 20), je(30, 34)
        zb = (b - 2 * innen - (k - 1) * 36) // k
        zh = (h - je(8, 0)) // (1 if k == 2 else 2)
        self.beitreten = Aktion(self, x + innen, y + je(4, 0), zb, zh, "beitreten", ue("Crew-Lobby"))
        x2, y2 = (x + innen + zb + 36, y) if k == 2 else (x + innen, y + 4 + zh)
        self.commend = Aktion(self, x2, y2, zb, zh, "commend", "Commend")
        gr = je(9, 10)
        self.b_knopf = Klein(self.beitreten, 0, (zh - kh) // 2, kh, " ", gr=gr)
        self.b_knopf.setToolTip(mit_tasten(ue("Auch mit F10 in GTA, nochmal F10 bricht ab")))
        self.b_knopf.geklickt.connect(lambda: self.b_knopf.geht and self.beitreten_klick())
        self.c_knopf = Klein(self.commend, 0, (zh - kh) // 2, kh, " ", gr=gr)
        self.c_knopf.setToolTip(mit_tasten(ue("Auch mit F11 in GTA")))
        self.c_knopf.geklickt.connect(lambda: self.c_knopf.geht and self.commend_klick(True))
        self.c_namen = Klein(self.commend, 0, (zh - kh) // 2, kh, ue("Namen"), gr=gr)
        self.c_namen.geklickt.connect(self.namen)

    def _reihe(self, x, y, b, teile, luft: int = 7) -> int:
        """Knöpfe nebeneinander, in der nächsten Zeile weiter, wenn es nicht passt -> y darunter"""
        cx = x
        for w in teile:
            if cx > x and cx + w.width() > x + b:
                cx, y = x, y + w.height() + luft
            w.move(int(cx), int(y))
            cx += w.width() + luft
        return y + teile[-1].height()

    def _abschnitt(self, x, y, b, titel, schalter=None) -> int:
        h = zeilenhoehe(schrift(je(11, 13), 800))
        self.text(x + self.OX, y, b - 50, h, titel, groesse=je(11, 13), gewicht=800, fg=F.WEISS)
        if schalter is not None:
            schalter.move(int(x + b - schalter.width()), int(y + (h - schalter.height()) // 2))
        return y + h + je(8, 12)

    def _rechts_bauen(self, x, y, b) -> None:
        ch, gr, ab = je(28, 32), je(8.5, 9.5), je(16, 30)
        self.an = Schalter(self, 0, 0)
        self.an.umgeschaltet.connect(lambda _an: self.spiegel_klick() if self.eingerichtet() else self.f.aktualisieren())
        y = self._abschnitt(x, y, b, "Chat", self.an)
        self.kanal = Knopf(self, x, y, b, je(34, 40), "", groesse=je(9, 10.5), gewicht=700, fg=F.TEXT, bg=F.BG2, mitte=True, kuerzen=True)
        self.kanal.setIndent(14)
        self.kanal.pfeil = True
        self.kanal.geklickt.connect(self.kanal_menue)
        y += self.kanal.height() + 8
        self.stand_y = y
        self.stand = self.text(x + self.OX + 2, y, b - 4, je(18, 20), "", groesse=je(8.5, 9.5), fg=F.GEDIMMT, kuerzen=True)
        self.stand.geklickt.connect(self.randlos_klick)
        y += self.stand.height() + 6
        self.neu = Klein(self, 0, 0, ch, ue("Anderer Chat"), gr=gr)
        self.neu.geklickt.connect(self.kanal_neu)
        self.link = Klein(self, 0, 0, ch, ue("Link einfügen"), gr=gr)
        self.link.setToolTip(ue("In Discord: Rechtsklick auf einen Kanal, „Link kopieren“, dann hier klicken"))
        self.link.geklickt.connect(self.link_einfuegen)
        self.umb = Klein(self, 0, 0, ch, ue("Umbenennen"), gr=gr)
        self.umb.geklickt.connect(self.kanal_umbenennen)
        self.entf = Klein(self, 0, 0, ch, ue("Entfernen"), gr=gr)
        self.entf.geklickt.connect(self.kanal_entfernen)
        y = self._reihe(x, y, b, (self.neu, self.link, self.umb, self.entf)) + ab
        y = self._abschnitt(x, y, b, ue("Im Chat zu sehen"))
        self.sicht = {}
        for k, name in (("Smileys", ue("Smileys")), ("Bilder", ue("Bilder")), ("GIFs", "GIFs")):
            c = self.sicht[k] = Chip(self, 0, 0, ch, name, gr=gr)
            c.umgeschaltet.connect(lambda an, k=k: self._sicht_klick(k, an))
        y = self._reihe(x, y, b, list(self.sicht.values())) + ab
        y = self._abschnitt(x, y, b, ue("Tasten"))
        self.tasten = {}
        for k, name in (("chat", ue("Öffnen")), ("overlay", ue("Einklappen"))):
            t = self.tasten[k] = Klein(self, 0, 0, ch, " ", "⌨", gr=gr)
            t.name = name
            t.setToolTip(ue("Taste ändern"))
            t.geklickt.connect(lambda k=k: self.f.taste_zeigen(k))
            t.beschriften(f"{name}   {hubkeys.text(k) or '–'}")
        y = self._reihe(x, y, b, list(self.tasten.values())) + ab
        self.k_an = Schalter(self, 0, 0)
        self.k_an.umgeschaltet.connect(lambda an: an != webmap.an() and self.karte_klick())
        y = self._abschnitt(x, y, b, ue("Eigene Webseite"), self.k_an)
        self.k_login = Klein(self, 0, 0, ch, ue("Anmelden"), gr=gr)
        self.k_login.geklickt.connect(self.karte_login)
        self.k_bereich = Klein(self, 0, 0, ch, ue("Ausschnitt"), gr=gr)
        self.k_bereich.geklickt.connect(self.karte_bereich)
        self.k_link = Klein(self, 0, 0, ch, "Link", gr=gr)
        self.k_link.geklickt.connect(self.karte_link)
        self._reihe(x, y, b, (self.k_link, self.k_bereich, self.k_login))

    # --- Anzeige ----------------------------------------------------------------------------------------------------
    def akt(self) -> None:
        if self.htpc:
            self._akt_crew()
        sp, d, da = channel.an(), channel.daten, self.eingerichtet()
        gew = crew._finden(crew.kanaele(), crew.link())
        self.an.setzen(sp and bool(gew))
        self._exklusiv_hinweis = sp and channel.overlay_an() and getattr(self.hub, "gta_exklusiv", False)
        self.kanal.setzen(crew.kanal_anzeige(gew) if gew else ue("Noch kein Chat"))
        self.kanal.farbe(F.TEXT if gew else F.GEDIMMT)
        text, farbe = self._spiegel_stand(sp) if gew else ("", F.GEDIMMT)
        self.stand.setzen(text)
        self.stand.farbe(farbe)
        self.stand.setToolTip(text)
        self.neu.beschriften(ue("Abbrechen") if channel.einrichten["an"] else ue("Anderer Chat"))
        for w in (self.umb, self.entf):
            w.setzen(bool(gew))
        for k, c in self.sicht.items():
            c.setzen(emojis.schalter(k))
        for k, t in self.tasten.items():
            t.beschriften(f"{t.name}   {hubkeys.text(k) or '–'}")
        self.k_an.setzen(webmap.an())
        fertig = webmap.angemeldet_zeigen                  # Wunsch 20.12.: Anmelden mit „Fertig“ abschließen
        self.k_login.beschriften(ue("Fertig") if fertig else ue("Anmelden"), hell=fertig)
        self._akt_buehne(sp, d, da)

    def _akt_buehne(self, sp: bool, d: dict, da: bool) -> None:
        self.buehne.chat_setzen(d["nachrichten"] if sp else [], (d["stand"], sp, crew.link()))
        self.einrichten.setVisible(not da)
        if not da:
            laedt = webchannel.chrome_laedt
            self.einrichten.setzen(ue("Abbrechen") if channel.einrichten["an"] else ue("Installiert …") if laedt
                                   else ue("Discord verbinden") if webchannel.browser()[1] else ue("Chrome installieren"), "warten" if laedt else "ok")
            self.einrichten.move((self.buehne.width() - self.einrichten.width()) // 2, self.einrichten.y())
            unter = (ue("Weiter geht es im Discord-Fenster: anmelden, Chat anklicken, übernehmen.") if channel.einrichten["an"]
                     else ue("Chrome wird installiert, das dauert ein, zwei Minuten.") if laedt
                     else "" if webchannel.browser()[1] else ue("Dafür braucht es Google Chrome. Mit dem Klick stimmst du Googles Bedingungen zu."))
            return self.buehne.status("💬", ue("Dein Discord-Chat direkt in GTA"), unter)
        if sp and d["nachrichten"] and not channel.ruht():
            return self.buehne.status()
        symbol, titel, unter, farbe, laedt = self._chat_karte(sp)
        self.buehne.status(symbol, titel, unter, farbe, laedt, klickbar=bool(d.get("anmelden")) and not webchannel.gezeigt or not sp)

    def _akt_crew(self) -> None:
        da, tut = self.eingerichtet(), crew.laeuft or crew.wartet_auf_platz
        self.b_knopf.beschriften(ue("Abbrechen") if tut else ue("Beitreten"), hell=da and not tut)
        self.b_knopf.setzen(da)
        geht = da and not crew.commend_laeuft and not crew.laeuft
        self.c_knopf.beschriften(ue("Liest …") if crew.commend_laeuft else ue("Sendet …") if channel._commend else ue("Commenden"), hell=geht)
        self.c_knopf.setzen(geht)
        fehlt = len(crew.offene_namen())
        self.c_namen.beschriften(ue("Namen") + (f" · {fehlt}" if fehlt else ""), hell=bool(fehlt) and da)
        self.c_namen.setToolTip(ue("{1} nicht gefunden – hier zuordnen", fehlt) if fehlt else ue("Namen zuordnen"))
        text = crew.platz_status.lstrip("● ") if crew.wartet_auf_platz and not crew.laeuft else crew.meldung
        self._aktion(self.beitreten, text if da else ue("Braucht den Chat"), crew.meldung_art if da else "", [self.b_knopf])
        self._aktion(self.commend, crew.commend_meldung if da else ue("Braucht den Chat"), crew.commend_art if da else "", [self.c_knopf, self.c_namen])

    @staticmethod
    def _aktion(a: Aktion, text: str, art: str, knoepfe) -> None:
        x = a.width()
        for k in knoepfe:
            x -= k.width()
            k.move(int(x), k.y())
            x -= 8
        a.setzen(text, MELDEFARBEN.get(art, F.GEDIMMT), a.width() - x)

    def _buehne_klick(self) -> None:
        if not channel.an():
            self.spiegel_klick()
        elif channel.daten.get("anmelden"):
            self.kanal_oeffnen_klick()

    def _sicht_klick(self, art: str, an: bool) -> None:
        emojis.schalter_setzen(art, an)
        protokoll(f"Chat: {art} {'an' if an else 'aus'}")
        self.buehne._stand = None
        self.f.aktualisieren()

    # --- Klicks -----------------------------------------------------------------------------------------------------
    def namen(self) -> None:
        from .fixednames import NamenDialog
        NamenDialog(self.f, _feld_stil()).exec()
        self.f.aktualisieren()

    def karte_link(self) -> None:
        link_, ok = QInputDialog.getText(self.f, ue("Andere Karte"), ue("Link der Karte (leer = {1})", webmap.STANDARD_LINK),
                                         text=ini.lesen(crew.INI, "Karte", "Link", ""))
        if ok and not webmap.link_setzen(link_):
            self.hub.info(ue("Ein Link beginnt mit https://"), 3000)

    def link_einfuegen(self) -> None:
        """Die Zwischenablage wird nur bei diesem Klick gelesen."""
        text, alt = QApplication.clipboard().text().strip(), crew.link()
        if not crew.LINK_MUSTER.search(text) or not crew.kanal_hinzufuegen(text):
            return self.hub.info(ue("Kein Discord-Link kopiert. In Discord: Rechtsklick auf den Kanal → „Link kopieren“"), 4500)
        self._spiegel_mit_kanal()
        self._kanal_gewaehlt(alt)

    def eingerichtet(self) -> bool:
        return bool(crew.link())                          # 1.1.67: ohne Kanal führt der Einrichten-Knopf hin

    def einrichten_klick(self) -> None:
        """1.1.67 (Wunsch 22.12.: „2 Knöpfe drücken, anmelden und fertig“): öffnet das Discord-Fenster mit einer Leiste
        darüber, die durch die zwei Schritte führt. Nochmal = abbrechen."""
        if channel.einrichten["an"]:
            channel.einrichten_abbrechen()
        elif webchannel.browser()[1]:
            protokoll("Crew: „Jetzt einrichten“ geklickt")
            if channel.einrichten_starten():
                self._leiste_da = _leiste()(self.hub, self._einrichten_fertig)
        else:
            self._browser_holen()
        self.f.aktualisieren()

    def _einrichten_fertig(self, ok: bool) -> None:
        self._leiste_da = None
        if ok:
            self.buehne._stand = None
            self._kanal_gewaehlt("")
            self.hub.info(ue("Fertig – der Chat erscheint gleich hier und in GTA"), 4000)
        elif channel.einrichten["fehler"]:
            self.hub.info(channel.einrichten["fehler"], 4000)
        self.f.aktualisieren()

    def _spiegel_stand(self, sp: bool) -> tuple:
        """(Text, Farbe) der Zeile unter „Chat anzeigen“"""
        d = channel.daten
        if not sp:
            return ue("Aus"), F.LEISE
        if channel.ruht():
            return (ue("⏸  Pausiert, solange du AFK bist") if channel.afk_ruht()
                    else ue("⏸  Pausiert – startet von selbst mit GTA")), F.GEDIMMT
        if self._exklusiv_hinweis:
            return ue("⚠ Exklusives Vollbild: kein Overlay möglich – Klick: auf „Randloses Fenster“ umstellen "
                      "(sieht gleich aus, gilt ab dem nächsten GTA-Start)"), F.GELB
        if d["hinweis"]:
            return d["hinweis"], {"warn": F.GELB, "fehler": F.ROT}.get(d["art"], F.GEDIMMT)
        return ("# " + d["kanal"], F.TUERKIS) if d["kanal"] else (ue("Liest Discord …"), F.GEDIMMT)

    @staticmethod
    def _chat_karte(sp: bool) -> tuple:
        """(Symbol, Titel, Text, Farbe, lädt) – solange keine Nachrichten zu sehen sind"""
        d = channel.daten
        if not sp:
            return ("💬", ue("Chat ist aus"), "",
                    F.GEDIMMT, False)
        if channel.ruht():                                 # 19.12.: ruhig, ohne Ladebalken – es lädt ja nichts
            return ("⏸", ue("Chat pausiert"), ue("Ein AFK-Skript läuft – der Chat ruht und spart Leistung. Danach ist er von selbst wieder da.")
                    if channel.afk_ruht() else
                    ue("GTA läuft nicht – der Chat ruht und spart Strom. Sobald GTA startet, ist er von selbst wieder da."), F.GEDIMMT, False)
        if d.get("anmelden"):
            return ("🔑", ue("Bei Discord anmelden"),
                    ue("Hier klicken und im Fenster anmelden, am einfachsten per QR-Code mit dem Handy. "
                       "Danach macht der Hub den Rest – einfach kurz warten."), F.GELB, False)
        if d["art"] in ("warn", "fehler") and d["hinweis"]:
            return "⚠", d["hinweis"], "", F.GELB if d["art"] == "warn" else F.ROT, False
        return ("⏳", d["hinweis"] or ue("Verbinde mit Discord …"),
                ue("Beim ersten Mal kann das bis zu einer Minute dauern – bitte warten"), F.TUERKIS, True)

    def _spiegel_mit_kanal(self) -> None:
        """1.1.52 (Wunsch 21.12.: Einrichten wirkte komisch – Spiegeln musste man extra finden): neuer Kanal
        eingefügt -> Spiegeln geht von selbst an."""
        if channel.an():
            self.hub.info(ue("Kanal gespeichert"))
            return
        channel.an_setzen(True)
        self.buehne._stand = None
        protokoll("Crew: neuer Kanal eingefügt – Spiegeln eingeschaltet")
        self.hub.info(ue("Kanal gespeichert – Spiegeln ist jetzt an"), 3000)

    def _kanal_gewaehlt(self, alt: str) -> None:
        if crew._kid(crew.link()) != crew._kid(alt):
            e = crew._finden(crew.kanaele(), crew.link())
            channel.kanal_gewechselt(crew.kanal_anzeige(e) if e else "")
        self.f.aktualisieren()

    def kanal_menue(self) -> None:
        """Wunsch 20.12.: gespeicherte Kanäle als Liste im Hub-Fenster (kein Windows-Menü – clippt/flackert nicht)."""
        from .choicesheet import ListenAuswahl
        jetzt = crew._kid(crew.link())
        eintraege = [(crew.kanal_anzeige(e), e["link"], crew._kid(e["link"]) == jetzt) for e in crew.kanaele()]
        ListenAuswahl(self.f, self.kanal, eintraege, self.kanal_waehlen,
                      ue("Noch kein Chat")).zeigen()

    def kanal_waehlen(self, link_: str) -> None:
        if crew.laeuft or channel.sendet:
            crew._setzen(ue("Kanal wechseln geht gleich – Crew-Lobby beitreten bzw. Senden läuft noch"), "warn")
            self.f.aktualisieren()
            return
        alt = crew.link()
        crew.kanal_waehlen(link_)
        self._kanal_gewaehlt(alt)

    def kanal_neu(self) -> None:
        if not channel.einrichten["an"] and (crew.laeuft or crew.commend_laeuft or channel.sendet):
            crew._setzen(ue("Kanal wechseln geht gleich – Crew-Lobby beitreten bzw. Senden läuft noch"), "warn")
            self.f.aktualisieren()
            return
        self.einrichten_klick()

    def kanal_umbenennen(self) -> None:
        e = crew._finden(crew.kanaele(), crew.link())
        if not e:
            return
        name, ok = QInputDialog.getText(self.f, ue("Kanal umbenennen"),
                                        ue("Name im Dropdown (leer = automatisch aus Discord):"), text=e["name"])
        if ok:
            crew.kanal_umbenennen(e["link"], name)
            self.f.aktualisieren()

    def kanal_entfernen(self) -> None:
        if crew.laeuft or channel.sendet:
            return
        e = crew._finden(crew.kanaele(), crew.link())
        if not e:
            return
        alt = crew.link()
        crew.kanal_entfernen(e["link"])
        crew._setzen(ue("„{1}“ aus der Liste genommen", crew.kanal_anzeige(e)), "info")
        self._kanal_gewaehlt(alt)

    def randlos_klick(self) -> None:
        """Wunsch 18.12.: Overlay im Vollbild – GTA auf „Randloses Fenster“ stellen (Windows zeigt nur darüber etwas an).
        Der Hub schreibt es wie auf der Seite Einstellungen: läuft GTA, erst nach dem Beenden."""
        if not getattr(self, "_exklusiv_hinweis", False):
            return
        b, n = gtasettings.GRUND["Modus"]
        if gtasettings.geaendert:
            crew._setzen(ue("Erst deine GTA-Einstellungen speichern oder verwerfen (Seite Einstellungen)"), "warn")
        elif gtasettings.setzen(b, n, "2") or gtasettings.wert(b, n) == "2":
            if gtasettings.geaendert:
                wie = gtasettings.speichern()
                protokoll(f"Crew: GTA auf „Randloses Fenster“ gestellt (Overlay im Vollbild, {wie})")
            crew._setzen(ue("GTA steht ab dem nächsten Start auf „Randloses Fenster“ – dann ist das Overlay sichtbar"), "ok")
        else:
            crew._setzen(ue("Keine settings.xml gefunden – GTA einmal starten"), "warn")
        self.hub.gta_exklusiv = False
        self.f.aktualisieren()

    def _karte_wartet(self) -> bool:
        """Wunsch 20.12.: Karten-Knöpfe sicher gegen Doppelklicks – solange der Karten-Browser startet/schließt,
        passiert nichts (sonst gäbe es doppelte Fenster)."""
        jetzt = time.monotonic()
        if webmap.beschaeftigt() or jetzt - getattr(self, "_karte_klick_t", 0.0) < 1.0:
            self.hub.info(ue("Karten-Browser ist gerade beschäftigt – kurz warten"), 2500)
            return True
        self._karte_klick_t = jetzt
        return False

    def karte_klick(self) -> None:
        """Wunsch 20.12.: schaltet das ganze Modul – Karte bei T, Minimap und Karten-Browser."""
        if self._karte_wartet():
            return
        webmap.an_setzen(not webmap.an())
        if webmap.an() and gta.gta_da():
            threading.Thread(target=webmap.starten, daemon=True, name="Karte-Start").start()
        if not webmap.an():
            self.hub.karte_aus()
        self.f.aktualisieren()

    def karte_login(self) -> None:
        if webmap.angemeldet_zeigen:                      # Wunsch 20.12.: zweiter Klick = „✓ Fertig“
            webmap.anmelden_fertig()
            crew._setzen(ue("Karte übernommen – sie läuft jetzt unsichtbar und geht mit T auf"), "ok")
            self.f.aktualisieren()
            return
        if self._karte_wartet():
            return
        if not webmap.an():
            webmap.an_setzen(True)
        if winapi.gta_aktiv():
            crew._setzen(ue("Erst aus GTA heraus (Alt+Tab) – das Fenster käme sonst über GTA"), "warn")
            return
        threading.Thread(target=webmap.anmelden, daemon=True, name="Karte-Anmelden").start()
        crew._setzen(ue("Karte geht auf – auf der Webseite anmelden und einrichten, dann hier „Fertig“"), "ok")
        self.f.aktualisieren()

    def commend_klick(self, senden: bool = False) -> None:
        if crew.commend_laeuft or crew.laeuft or channel._commend:
            return
        if cashflow.sequenz_aktiv or arenagrind.laeuft() or gtastart.laeuft or gtawindow.laeuft:
            self.hub.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return
        if crew.commend(senden) and senden:
            self.hub.commend_laeuft_zeigen()
        self.f.aktualisieren()

    def karte_bereich(self) -> None:
        """Wunsch 19.12.: sichtbaren Bereich + Minimap-Ausschnitt nur noch hier einstellen (nicht im Spiel)."""
        from .mapsetup import KartenDialog
        alt = getattr(self, "_karten_dialog", None)
        if alt is not None and alt.isVisible():
            alt.raise_()
            alt.activateWindow()
            return
        if webmap.angemeldet_zeigen:
            self.hub.info(ue("Erst das Einrichten mit „Fertig“ abschließen"), 3000)
            return
        if self._karte_wartet():
            return
        if not webmap.an():
            webmap.an_setzen(True)
        self._karten_dialog = KartenDialog(self.f)
        self._karten_dialog.show()
        self.f.aktualisieren()

    def spiegel_klick(self) -> None:
        channel.an_setzen(not channel.an())
        self.buehne._stand = None
        self.f.aktualisieren()

    def kanal_oeffnen_klick(self) -> None:
        if not crew.link():
            self.hub.info(ue("Erst auf der Seite Overlay Discord einrichten"), 3000)
            return
        if channel.quelle() == "browser":
            if not channel.an():
                self.hub.info(ue("Erst den Chat einschalten"), 3000)
                return
            channel.browser_knopf()
        else:
            channel.kanal_oeffnen()
        self.f.aktualisieren()

    def _browser_holen(self) -> None:
        """1.1.67: Auf dem PC ist gar kein passender Browser (Windows bringt sonst Edge mit) – einmal Chrome holen, dann
        geht das Einrichten von selbst weiter. Dass Chrome installiert wird, steht vorher am Knopf."""
        self._chrome_da = None
        if not webchannel.chrome_installieren(lambda exe: setattr(self, "_chrome_da", exe)):
            return
        self._chrome_uhr = QTimer(self)

        def schauen() -> None:                           # Ergebnis im Oberflächen-Thread abholen
            if self._chrome_da is None:
                return
            self._chrome_uhr.stop()
            if self._chrome_da:
                self.einrichten_klick()
            else:
                self.hub.info(ue("Chrome ließ sich nicht installieren – ich öffne die Seite von Google"), 6000)
                os.startfile(webchannel.CHROME_SEITE)
            self.f.aktualisieren()
        self._chrome_uhr.timeout.connect(schauen)
        self._chrome_uhr.start(500)

    def beitreten_klick(self, aus_gta: bool = False) -> None:
        """aus_gta: F10 in GTA. 1.1.36: Kurz nach „Keine Einladung“ heißt F10 „im Chat höflich fragen“."""
        if crew.laeuft:
            crew.abbrechen()
            return
        if crew.wartet_auf_platz:                      # 1.1.103: nur aufhören – das nächste F10 fängt neu an
            crew.platz_abbrechen()
            self.f.aktualisieren()
            return
        if aus_gta and crew.frage_offen():
            self.hub.einladung_erfragen()
            return
        if not crew.link():
            self.hub.info(ue("Erst auf der Seite Overlay Discord einrichten"), 3000)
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
        self.f.aktualisieren()
