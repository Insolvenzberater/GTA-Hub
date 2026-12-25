"""Seite „GTA-Hotkeys und Grafik“ (Wunsch 25.12.): Tasten, Menü-Einstellungen und Grafik von GTA im Hub ändern.
Aufbau wie „Autos“: ein Feld mit Reitern, links die Gruppen, rechts die Liste, darunter das, was man gerade ändert."""
import os
import subprocess

from PySide6.QtCore import QObject, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import QTreeWidgetItem

from Module import antisave, gtaeinstellungen, gtagrafik, gtatasten as gt, kanal, konten, makros
from . import gta, ini, pfade
from .gtatastatur import BREIT, HOCH, Tastatur, WertWahl
from .karten import ReiterFeld, SuchFeld
from .sprache import ue
from .ui import F, Feld, Liste, auswahl, frage, schrift

ROLLE = Qt.ItemDataRole.UserRole
ALLE = "alle"
WICHTIG = "wichtig"                                        # Grafik: Auflösung, FPS, Modus … ohne Suchen
SORTE = {"tasten": "tasten", "menue": "werte", "grafik": "grafik"}     # Reiter -> Art im Verlauf (Rückgängig)
MINDEST = {"Breite": 800, "Hoehe": 600, "Hz": 24, "Fps": 0}


def hub_tasten() -> dict:
    """{taste: wofür} – diese Tasten fängt der Hub in GTA ab, dort kommen sie nicht an."""
    aus = {"KEY_F7": ue("Chat-Overlay ein/aus"), "KEY_F8": ue("Cashflow einmal einsammeln"), "KEY_F10": ue("Crew-Lobby beitreten"),
           "KEY_F11": ue("Crew commenden")}
    if kanal.an():
        aus["KEY_T"] = ue("Chat schreiben + Karte")
    if antisave.aktiv():
        aus["KEY_F9"] = "Anti-Save"
    if makros.aktiv:
        aus.update({("MOUSE_MIDDLE" if n.startswith("M3") else "KEY_" + n): ue(t) for n, t in makros.LISTE})
    return aus


class GtaSeite(QObject):
    def __init__(self, fenster, s, x, y, w, unten, je):
        """x/y/w/unten in Fenster-Koordinaten (s rechnet um), je(klein, sonst) = Layout-Wert"""
        super().__init__(fenster)
        self.f, self.s, self.je, self.klein = fenster, s, je, je(True, False)
        o = s.OX
        th, ip = je(30, 38), je(10, 14)
        self.reiter = ReiterFeld(s, x - o, y, w, unten - y, [("tasten", "Hotkeys"), ("menue", je(ue("Maus und Menü"), ue("Maus, Kamera, Ton"))),
                                                             ("grafik", ue("Grafik"))], th, je(9, 10.5))
        self.reiter.gewaehlt.connect(self.reiter_setzen)
        sb = je(150, 270)
        self.suche = SuchFeld(s, x + w - sb - o, y, sb, th - je(6, 8), je(ue("Suchen …"), ue("Aktion, Taste oder Wert suchen …")), je(9, 10))
        self.suche.textChanged.connect(lambda *_: self.fuellen())
        mx = x + int(self.reiter.breit) + 10
        self.status = s.text(mx, y, x + w - sb - 12 - mx, th - 2, "", groesse=je(8, 9), gewicht=600, fg=F.GEDIMMT, ausrichtung="rechts",
                             mitte=True, kuerzen=True)
        ix, iw = x + ip, w - 2 * ip
        y += th + je(8, 12)
        kw = je(152, 214)
        # --- unten: Tastatur (Hotkeys) bzw. Regler (Werte)
        kb = iw if self.klein else min(iw - 330, 1000)
        kh = int(min(kb / BREIT, je(27, 40)) * HOCH)
        zeile = je(46, 0)                                  # klein: Knöpfe über der Tastatur, sonst rechts daneben
        uh = kh + 22 + zeile
        ly, lu = y + 18, unten - ip - uh - je(8, 14)
        self.kopf_links = s.label(ix, y, kw, "")
        self.gruppen = Liste(s, ix - o, ly, kw, lu - ly - 34, ["", ""], [kw - je(52, 56), je(34, 40)])
        self.gruppen.setHeaderHidden(True)
        bw = je(82, (kw - 6) // 2)
        self.k_zurueck = s.knopf(ix, lu - 28, bw, ue("Rückgängig"), F.BG2, F.AUS, 28, 9)
        self.k_zurueck.setToolTip(ue("Letzte Änderung rückgängig machen"))
        self.k_zurueck.geklickt.connect(self.rueckgaengig)
        self.k_standard = s.knopf(ix + bw + 6, lu - 28, kw - bw - 6, je(ue("Standard"), ue("Alles zurück")), F.BG2, F.TEXT, 28, 9)
        self.k_standard.setToolTip(ue("Alle Hotkeys auf GTAs Standard zurücksetzen"))
        self.k_standard.geklickt.connect(self.alles_standard)
        tx, tw = ix + kw + 11, iw - kw - 11
        self.kopf_rechts = s.label(tx, y, tw, "")
        self.liste = Liste(s, tx - o, ly, tw, lu - ly, [""] * 4, [100] * 4)
        self.tw = tw
        for b in (self.gruppen, self.liste):
            b.setFont(schrift(je(9, 10)))
            b.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.gruppen.itemSelectionChanged.connect(self._gruppe_gewaehlt)
        self.liste.itemSelectionChanged.connect(self._zeile_gewaehlt)
        self.liste.itemDoubleClicked.connect(lambda *_: self.aufnehmen() if self.art == "tasten" else None)
        uy = lu + je(8, 14)
        # Hotkeys
        self.tastatur = Tastatur(s, ix - o, uy + zeile, kb, kh)
        self.tastatur.geklickt.connect(self.taste_gewaehlt)
        self.tastatur.gezeigt.connect(self._zeigen)
        self.tastatur.aufnahme.connect(lambda an: self.unten_fuellen())
        self.info = s.text(ix, uy + zeile + kh + 4, kb, 18, "", groesse=je(8, 9), fg=F.GEDIMMT, mitte=True, kuerzen=True)
        if self.klein:
            nw = 150
            self.name = s.text(ix, uy, nw, 38, "", groesse=9.5, gewicht=700, fg=F.WEISS, mitte=True, umbruch=True)
            px, pw, py = ix + nw + 8, 92, uy + 2
            plaetze = [(px, py), (px + pw + 6, py)]
            bx, rest = px + 2 * (pw + 6), iw - nw - 8 - 2 * (pw + 6)
            b3 = (rest - 12) // 3
            knoepfe = [(bx + i * (b3 + 6), py, b3) for i in range(3)]
            self.lage = None
        else:
            rx, rw = ix + kb + 24, iw - kb - 24
            self.name = s.text(rx, uy, rw, 24, "", groesse=13, gewicht=800, fg=F.WEISS, mitte=True, kuerzen=True)
            self.lage = s.text(rx, uy + 26, rw, 18, "", groesse=9, fg=F.GEDIMMT, kuerzen=True)
            pw, py = (rw - 10) // 2, uy + 72
            s1, s2 = s.label(rx, uy + 54, pw, ue("TASTE")), s.label(rx + pw + 10, uy + 54, pw, ue("ZWEITE TASTE"))
            self.schilder = [s1, s2]
            plaetze = [(rx, py), (rx + pw + 10, py)]
            knoepfe = [(rx, py + 52, rw), (rx, py + 94, pw), (rx + pw + 10, py + 94, pw)]
        self.plaetze = []
        for i, (a, b) in enumerate(plaetze):
            k = s.text(a, b, pw, je(34, 40), "", groesse=je(9.5, 12), gewicht=700, fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            k.geklickt.connect(lambda i=i: self.platz_waehlen(i))
            self.plaetze.append(k)
        kh2 = je(34, 34)
        self.k_druecken = s.knopf(*knoepfe[0], je(ue("Drücken"), ue("Taste auf der Tastatur drücken")), F.BTN_BLAU, F.WEISS, kh2, 9)
        self.k_weg = s.knopf(*knoepfe[1], je(ue("Leeren"), ue("Taste entfernen")), F.BG2, F.TEXT, kh2, 9)
        self.k_eins = s.knopf(*knoepfe[2], je(ue("Standard"), ue("GTA-Standard")), F.BG2, F.TEXT, kh2, 9)
        self.k_eins.setToolTip(ue("Diese Aktion auf GTAs Standard zurücksetzen"))
        self.k_druecken.geklickt.connect(self.aufnehmen)
        self.k_weg.geklickt.connect(self.taste_weg)
        self.k_eins.geklickt.connect(self.eins_standard)
        self.unten_tasten = [self.tastatur, self.info, *self.plaetze, self.k_druecken, self.k_weg, self.k_eins]
        self.unten_tasten += [] if self.klein else self.schilder
        # Werte: brauchen unten weniger Platz, dafür ist die Liste länger
        self.hoehen = {True: (ly, lu), False: (ly, unten - ip - 126)}
        uy = unten - ip - 112
        wy = uy + 32
        self.regler = WertWahl(s, ix - o, wy, min(iw, je(560, 760)), 38)
        self.regler.neu.connect(self.wert_setzen)
        self.feld = Feld(s, ix - o, wy + 2, je(200, 260), 34, 11)
        self.feld.returnPressed.connect(self.feld_setzen)
        self.k_feld = s.knopf(ix + je(210, 270), wy + 2, 130, ue("Speichern"), F.BTN_START, F.WEISS, 34, 9)
        self.k_feld.geklickt.connect(self.feld_setzen)
        self.wname = s.text(ix, uy, iw, 24, "", groesse=12, gewicht=800, fg=F.WEISS, mitte=True, kuerzen=True)
        self.wtipp = s.text(ix, wy + 44, iw, 34, "", groesse=9, fg=F.GEDIMMT, umbruch=True)
        self.k_datei = s.knopf(ix + bw + 6, unten - ip - 126 - 28, kw - bw - 6, je(ue("Datei"), ue("Datei zeigen")), F.BG2, F.TEXT, 28, 9)
        self.k_datei.setToolTip(gtaeinstellungen.DATEI)
        self.k_datei.geklickt.connect(lambda: subprocess.Popen(["explorer.exe", "/select,", gtaeinstellungen.DATEI]))
        self._form_bauen(s, tx, ly + je(6, 10), min(tw, 760), je(32, 38), je(20, 30))
        self.unten_werte = [self.regler, self.feld, self.k_feld, self.wname, self.wtipp]
        self.art, self.gruppe, self.wahl, self.platz = "", {}, {}, 0
        self.bel, self.werte, self.hub, self.stand, self.verlauf = {}, {}, {}, None, []
        self._fuellt, self.form_an = False, False
        k = ini.lesen(pfade.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", "")
        self.reiter_setzen(k if k in self.reiter.felder else "tasten", merken=False)

    # --- Grafik: das Wichtigste (Wunsch 25.12.: GTA-Grafik gehört mit auf diese Seite) ------------------------------------
    def _form_bauen(self, s, x, y, w, h, luft) -> None:
        self.form, self.g_feld, self.g_wahl = [], {}, {}
        q = (w - 3 * 12 - 20) // 4
        spalten = [("Breite", x, ue("AUFLÖSUNG")), ("Hoehe", x + q + 20, ""), ("Hz", x + 2 * q + 32, self.je(ue("HZ"), ue("BILDRATE (HZ)"))),
                   ("Fps", x + 3 * q + 44, ue("FPS-LIMIT"))]
        for k, fx, name in spalten:
            if name:
                self.form.append(s.label(fx, y, q, name))
            ed = self.g_feld[k] = Feld(s, fx - s.OX, y + 18, q, h, 11, nur_zahlen=True)
            ed.editingFinished.connect(lambda k=k: self._form_feld(k))
        self.form.append(s.text(x + q, y + 18, 20, h, "×", groesse=11, fg=F.GEDIMMT, ausrichtung="mitte", mitte=True))
        y += 18 + h + luft
        halb = (w - 12) // 2
        for k, fx, fy, b, name in (("Modus", x, y, w, ue("ANZEIGEMODUS")), ("VSync", x, y + 18 + h + luft, halb, ue("VSYNC")),
                                   ("RT", x + halb + 12, y + 18 + h + luft, halb, ue("RAYTRACING"))):
            self.form.append(s.label(fx, fy, b, name))
            z = self.g_wahl[k] = WertWahl(s, fx - s.OX, fy + 18, b, h)
            z.neu.connect(lambda v, k=k: self._form_wahl(k, v))
        y += 2 * (18 + h + luft)
        self.form.append(s.label(x, y, w, ue("IM HINTERGRUND")))
        self.form.append(s.text(x, y + 18, w, 20, ue("stumm, Pause aus"), groesse=9.5, fg=F.GEDIMMT, mitte=True))
        self.form += [*self.g_feld.values(), *self.g_wahl.values()]

    def _form_zeigen(self, an: bool) -> None:
        for w in self.form:
            w.setVisible(an)
        self.liste.setVisible(not an)
        if an:
            for w in self.unten_werte:
                w.setVisible(False)
            self._form_fuellen()

    def _form_fuellen(self) -> None:
        wert = lambda k: gtaeinstellungen.wert(*gtaeinstellungen.GRUND[k])      # noqa: E731
        for k, ed in self.g_feld.items():
            if not ed.hasFocus():
                ed.setText(wert(k))
        voll = wert("Modus") == "0"                        # GTA nimmt die Bildrate nur bei echtem Vollbild
        self.g_feld["Hz"].setEnabled(voll)
        self.g_feld["Hz"].setToolTip("" if voll else ue("Nur bei Vollbild änderbar"))
        m, v = wert("Modus"), wert("VSync")
        self.g_wahl["Modus"].setzen(0, 3, [ue(x) for x in ("Vollbild", "Fenster", "Randloses Fenster", "Randlos Vollbild")],
                                    int(m) if m.isdigit() else -1)
        self.g_wahl["VSync"].setzen(0, 1, [ue("Aus"), ue("An")], int(v) if v.isdigit() else -1)
        self.g_wahl["RT"].setzen(0, 1, [ue("Aus"), ue("An")], {"false": 0, "true": 1}.get(wert("RT"), -1))

    def _form_feld(self, k: str) -> None:
        ed, key = self.g_feld[k], gtaeinstellungen.GRUND[k]
        w, alt = ed.text().strip(), gtaeinstellungen.wert(*key)
        if w == alt:
            return
        if not w or int(w) < MINDEST[k]:
            ed.setText(alt)
            if w:
                self.f.hub.info(ue("Zu klein, mindestens {1}", MINDEST[k]))
            return
        self._grafik(key, str(int(w)))

    def _form_wahl(self, k: str, v: int) -> None:
        key = gtaeinstellungen.GRUND[k]
        if not gtaeinstellungen.finde(*key):
            self.f.hub.info(ue("Diesen Wert gibt es in deiner settings.xml nicht"))
            self._form_fuellen()
            return
        self._grafik(key, ("true" if v else "false") if k == "RT" else str(v))

    # --- Reiter, Gruppen, Liste ------------------------------------------------------------------------------------------
    def reiter_setzen(self, k: str, merken: bool = True) -> None:
        self.reiter.setzen(k)
        self.tastatur.aufnehmen(False)
        if k == self.art:
            return
        self.art = k
        t = k == "tasten"
        for w in self.unten_tasten:
            w.setVisible(t)
        for w in (self.name, self.lage):
            if w:
                w.setVisible(t)
        for w in self.unten_werte:
            w.setVisible(not t)
        self.k_standard.setVisible(t)
        self.k_datei.setVisible(k == "grafik")
        self._form_zeigen(k == "grafik" and self.gruppe.get(k, WICHTIG) == WICHTIG)
        oben, ende = self.hoehen[t]
        self.liste.resize(self.liste.width(), ende - oben)
        self.gruppen.resize(self.gruppen.width(), ende - oben - 34)
        self.k_zurueck.move(self.k_zurueck.x(), ende - 28)
        self.kopf_links.setzen(ue("LAGE") if t else ue("BEREICHE"))
        tw, je = self.tw - 16, self.je
        if t:
            spalten = [ue("Aktion"), ue("Taste"), ue("Zweite Taste"), ""]
            b = je([166, 88, 84], [int(tw * 0.4), int(tw * 0.18), int(tw * 0.18)])
        else:
            spalten = [ue("Einstellung"), ue("Wert"), "", ""]
            b = je([240, 86, tw - 326], [int(tw * 0.42), int(tw * 0.18), tw - int(tw * 0.42) - int(tw * 0.18)])
            b[2:] = [b[2] if k == "grafik" else 0]
        self.liste.setHeaderLabels(spalten)
        for i in range(4):
            self.liste.setColumnHidden(i, not t and (i == 3 or i == 2 and k != "grafik"))
        for i, n in enumerate(b):
            if n:
                self.liste.setColumnWidth(i, n)
        self.stand = None
        if merken:
            ini.schreiben(pfade.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", k)
            self.aktualisieren()

    def _eintraege(self) -> list:
        """[(schlüssel, gruppe, name, suchtext)] des Reiters"""
        if self.art == "tasten":
            return [(a, d["g"], gt.text(a), " ".join([gt.text(a), a, *(gt.taste_text(t) for t in self.bel.get(a, []))]))
                    for a, d in gt.AKTION.items()]
        if self.art == "menue":
            return [(n, g, gt.wert_name(n), gt.wert_name(n)) for n, g, _, _ in gt.WERTE if n in self.werte]
        aus = [((e.bereich, e.name), gtagrafik.gruppe_von(e.bereich, e.name), gtagrafik.text(e.name), gtagrafik.text(e.name) + " " + e.name)
               for e in gtaeinstellungen.eintraege if e.bereich and e.name != "version"]
        return aus

    def _gruppen_liste(self) -> list:
        return {"tasten": gt.GRUPPEN, "menue": gt.WERT_GRUPPEN, "grafik": gtagrafik.GRUPPEN}[self.art]

    def fuellen(self) -> None:
        """Beide Listen neu – Auswahl und Bildlauf bleiben."""
        such = self.suche.text().strip().lower()
        alle = self._eintraege()
        if such:
            genau = [e for e in alle if self.art == "tasten" and such in [gt.taste_text(t).lower() for t in self.bel[e[0]]]]
            alle = genau if len(such) == 1 or genau and such[0] == "f" and such[1:].isdigit() else [e for e in alle if such in e[3].lower()]
        grafik = self.art == "grafik"
        g = ALLE if such else self.gruppe.get(self.art, WICHTIG if grafik else ALLE)
        zahl = {}
        for e in alle:
            zahl[e[1]] = zahl.get(e[1], 0) + 1
        self._fuellt = True
        rechts = int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.gruppen.clear()
        for k, name in [(WICHTIG, ue("Das Wichtigste"))] * grafik + [(ALLE, ue("Alle"))] + [(x[0], gt._de(x[1:])) for x in self._gruppen_liste() if x[0] in zahl]:
            it = QTreeWidgetItem([name, str(len(alle) if k == ALLE else zahl.get(k, ""))])
            it.setData(0, ROLLE, k)
            it.setTextAlignment(1, rechts)
            it.setForeground(1, QBrush(QColor("#" + F.GEDIMMT)))
            self.gruppen.addTopLevelItem(it)
            if k == g:
                self.gruppen.setCurrentItem(it)
                self.kopf_rechts.setzen(name.upper())
        zeilen = [e for e in alle if g in (ALLE, e[1])]
        lauf, wahl = self.liste.verticalScrollBar().value(), self.wahl.get(self.art)
        self.liste.clear()
        gewaehlt = None
        for k, _, name, _ in zeilen:
            it = QTreeWidgetItem([name, "", "", ""])
            it.setData(0, ROLLE, k)
            it.setToolTip(0, name)
            self._zeile_malen(it, k)
            self.liste.addTopLevelItem(it)
            if k == wahl:
                gewaehlt = it
        if gewaehlt is None and zeilen:
            gewaehlt = self.liste.topLevelItem(0)
            self.wahl[self.art], self.platz = gewaehlt.data(0, ROLLE), 0
        if gewaehlt:
            self.liste.setCurrentItem(gewaehlt)
        self.liste.verticalScrollBar().setValue(lauf)
        if gewaehlt:
            self.liste.scrollToItem(gewaehlt)
        self._fuellt = False
        self.form_an = grafik and g == WICHTIG
        self._form_zeigen(self.form_an)
        if not self.form_an:
            if self.art != "tasten":
                self.wname.setVisible(True)
                self.wtipp.setVisible(True)
            self.unten_fuellen()

    def _zeile_malen(self, it, k) -> None:
        hell, gruen, orange, violett = (QBrush(QColor("#" + c)) for c in (F.TEXT, F.GRUEN, F.ORANGE_HELL, F.VIOLETT))
        if self.art == "tasten":
            ts = self.bel[k]
            geaendert = ts != gt.AKTION[k]["std"]
            for i, t in enumerate(ts[:2]):
                it.setText(i + 1, gt.taste_text(t))
                it.setForeground(i + 1, gruen if geaendert else hell)
            h, farbe = "", hell
            if all(t in gt.TOT for t in ts):
                h, farbe = ue("nur tote Taste"), orange
            elif [t for t in ts if t in self.hub]:
                h, farbe = ue("nimmt der Hub"), violett
            elif geaendert:
                h, farbe = ue("geändert"), gruen
            it.setText(3, h)
            it.setForeground(3, farbe)
            it.setToolTip(3, h)
        elif self.art == "menue":
            it.setText(1, gt.wert_text(k, self.werte.get(k)))
        else:
            w = gtaeinstellungen.wert(*k)
            it.setText(1, {"true": ue("An"), "false": ue("Aus")}.get(w, self._kurz(w)))
            it.setText(2, k[1])
            it.setForeground(2, QBrush(QColor("#" + F.LEISE)))

    @staticmethod
    def _kurz(w: str) -> str:
        return w.rstrip("0").rstrip(".") if "." in w else w

    def _gruppe_gewaehlt(self) -> None:
        it = self.gruppen.currentItem()
        if self._fuellt or not it or not it.isSelected():
            return
        self.gruppe[self.art] = it.data(0, ROLLE)
        self._fuellt = True
        self.suche.blockSignals(True)
        self.suche.clear()
        self.suche.blockSignals(False)
        self.fuellen()

    def _zeile_gewaehlt(self) -> None:
        it = self.liste.currentItem()
        if self._fuellt or not it or not it.isSelected():
            return
        self.tastatur.aufnehmen(False)
        self.wahl[self.art], self.platz = it.data(0, ROLLE), 0
        self.unten_fuellen()

    # --- unterer Teil -----------------------------------------------------------------------------------------------------
    def unten_fuellen(self) -> None:
        k = self.wahl.get(self.art)
        if self.art == "tasten":
            if k in self.bel:
                self._tasten_unten(k)
        elif self.art == "menue":
            if k in self.werte:
                self.wname.setzen(gt.wert_name(k))
                self.regler.setVisible(True)
                self.feld.setVisible(False)
                self.k_feld.setVisible(False)
                self.regler.setzen(*gt.stufen(k, self.werte[k]), self.werte[k])
                art = gt.WERT[k][3]
                self.wtipp.setzen(ue("Reihenfolge wie im GTA-Menü, 0 ist der erste Eintrag") if isinstance(art, int) and art < 0 else "")
        elif k:
            w = gtaeinstellungen.wert(*k)
            ja = w in ("true", "false")
            self.wname.setzen(gtagrafik.text(k[1]))
            self.regler.setVisible(ja)
            self.feld.setVisible(not ja)
            self.k_feld.setVisible(not ja)
            if ja:
                self.regler.setzen(0, 1, [ue("Aus"), ue("An")], int(w == "true"))
            elif not self.feld.hasFocus():
                self.feld.setText(self._kurz(w))
            fest = k[1] == "PauseOnFocusLoss"
            self.feld.setEnabled(not fest)
            self.wtipp.setzen("  ·  ".join(x for x in (gtagrafik.tipp(k[1]), ue("In GTAs Datei: {1}", k[1])) if x))

    def _tasten_unten(self, a: str) -> None:
        ts, nimmt = self.bel[a], self.tastatur.nimmt_auf
        self.name.setzen(gt.text(a))
        if self.lage:
            self.lage.setzen(gt.gruppe(gt.AKTION[a]["g"]))
        self.platz = min(self.platz, len(ts), 1)
        for i, k in enumerate(self.plaetze):
            an = i == self.platz
            k.setzen(ue("Drück sie …") if an and nimmt else gt.taste_text(ts[i]) if i < len(ts) else "+")
            k.farbe(F.WEISS if an else F.TEXT if i < len(ts) else F.LEISE, F.TUERKIS_BG if an else F.BG2)
        self.k_druecken.setzen(ue("Esc bricht ab") if nimmt else self.je(ue("Drücken"), ue("Taste auf der Tastatur drücken")))
        self.k_weg.farbe(F.TEXT if gt.ohne(self.bel, a, self.platz) else F.AUS, F.BG2)
        self.k_eins.farbe(F.TEXT if ts != gt.AKTION[a]["std"] else F.AUS, F.BG2)
        st = {t: "hub" for t in self.hub}
        for t, _ in self.tastatur.felder:
            if t in ts:
                st[t] = "wahl"
            elif not gt.erlaubt(a, t):
                st[t] = "fest"
            elif t not in st and gt.konflikte(self.bel, a, t):
                st[t] = "belegt"
        self.tastatur.setzen(st)
        self.frei = sum(1 for t, _ in self.tastatur.felder if t.startswith("KEY_") and t not in st)
        self._zeigen(self.tastatur._hover)

    def _zeigen(self, t: str) -> None:
        """Zeile unter der Tastatur: was liegt auf der Taste unter der Maus – sonst wie viele frei sind."""
        a = self.wahl.get("tasten")
        if not t:
            self.info.setzen(ue("{1} Tasten sind hier frei. F13 bis F24 gibt es auf normalen Tastaturen nicht, dort stört nichts.", self.frei))
            return
        name = gt.taste_text(t)
        if t in gt.FEST and not gt.erlaubt(a, t):
            s = gt._de(gt.FEST[t])
        elif t in self.hub:
            s = ue("Hub: {1}", self.hub[t])
        elif not gt.erlaubt(a, t):
            s = ue("Geht nur bei Waffen und Zoom")
        else:
            hier = gt.konflikte(self.bel, a, t)
            liste = [a] if t in self.bel[a] else hier or gt.auf_taste(self.bel, t)
            s = ", ".join(f"{gt.text(b)} ({gt.gruppe(gt.AKTION[b]['g'])})" for b in liste[:4])
            if not s:
                s = ue("frei")
            elif not hier and a not in liste:
                s = ue("hier frei, sonst: {1}", s)
        self.info.setzen(f"{name}:  {s}")

    # --- Tasten ändern ----------------------------------------------------------------------------------------------------
    def platz_waehlen(self, i: int) -> None:
        a = self.wahl.get("tasten")
        if a:
            self.platz = min(i, len(self.bel[a]))
            self.unten_fuellen()

    def aufnehmen(self) -> None:
        self.tastatur.aufnehmen(not self.tastatur.nimmt_auf)

    def taste_gewaehlt(self, t: str) -> None:
        a = self.wahl.get("tasten")
        if not a:
            return
        if self.platz < len(self.bel[a]) and self.bel[a][self.platz] == t:
            return
        if t in self.hub:
            self.f.hub.info(ue("{1} gehört dem Hub: {2}", gt.taste_text(t), self.hub[t]), 3500)
            return
        neu, folgen, hindernis = gt.wechsel(self.bel, a, self.platz, t)
        if hindernis == "fest":
            self.f.hub.info(ue("{1} kann man in GTA hier nicht belegen", gt.taste_text(t)))
            return
        if hindernis == "hub":
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(t), gt.text(folgen[0][0])), 3500)
            return
        if folgen:
            zeilen = []
            for b, ersatz in folgen:
                wohin = (ue("bekommt {1}", gt.taste_text(ersatz)) if ersatz and ersatz not in gt.TOT else
                         ue("hat dann keine normale Taste mehr ({1})", gt.taste_text(ersatz)) if ersatz else
                         ue("behält {1}", gt.taste_text(neu[b][0])))
                zeilen.append(f"•  {gt.text(b)}: {wohin}")
            if auswahl(self.f, ue("Taste ist belegt"), ue("{1} ist schon belegt. Wenn du sie für „{2}“ nimmst:", gt.taste_text(t), gt.text(a))
                       + "\n\n" + "\n".join(zeilen), [ue("Übernehmen"), ue("Abbrechen")]) != 0:
                return
        self._merken(neu)

    def _merken(self, neu: dict) -> None:
        self.verlauf.append(("tasten", {b: list(self.bel[b]) for b in neu}))
        gt.merken(tasten=neu)
        self.aktualisieren()

    def taste_weg(self) -> None:
        a = self.wahl.get("tasten")
        rest = gt.ohne(self.bel, a, self.platz) if a else None
        if rest:
            self._merken({a: rest})
        elif a and self.platz < len(self.bel[a]):
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(self.bel[a][self.platz]), gt.text(a)), 3500)

    def eins_standard(self) -> None:
        a = self.wahl.get("tasten")
        std = gt.AKTION[a]["std"] if a else []
        if not a or self.bel[a] == std:
            return
        # Wer die Standardtasten inzwischen benutzt, muss weichen – mit derselben Rückfrage wie sonst
        folgen = [b for t in std for b in gt.konflikte(self.bel, a, t)]
        neu, bel = {a: list(std)}, {**self.bel, a: list(std)}
        for b in dict.fromkeys(folgen):
            rest = [t for t in bel[b] if t not in std] or [t for t in gt.AKTION[b]["std"] if not gt.konflikte(bel, b, t)][:1]
            neu[b] = bel[b] = rest or [gt.tote_frei({**bel, b: []}, b)[0]]
        if folgen and auswahl(self.f, ue("Taste ist belegt"), ue("Dafür ändern sich auch:") + "\n\n" + "\n".join(
                f"•  {gt.text(b)}: {gt.taste_text(t[0])}" for b, t in neu.items() if b != a), [ue("Übernehmen"), ue("Abbrechen")]) != 0:
            return
        self._merken(neu)

    def alles_standard(self) -> None:
        neu = {a: list(d["std"]) for a, d in gt.AKTION.items() if self.bel.get(a) != d["std"]}
        if neu and frage(self.f, ue("GTA-Standard"), ue("Alle {1} geänderten Hotkeys auf GTAs Standard zurücksetzen?", len(neu)),
                         nein_vorwahl=True):
            self._merken(neu)

    def rueckgaengig(self) -> None:
        for i in range(len(self.verlauf) - 1, -1, -1):
            if self.verlauf[i][0] == SORTE[self.art]:
                art, alt = self.verlauf.pop(i)
                if art == "grafik":
                    self._grafik(*alt, merken=False)
                    return
                gt.merken(**{art: alt})
                self.aktualisieren()
                return

    # --- Werte ändern -----------------------------------------------------------------------------------------------------
    def wert_setzen(self, v: int) -> None:
        k = self.wahl.get(self.art)
        if self.art == "menue" and k in self.werte:
            self.verlauf.append(("werte", {k: self.werte[k]}))
            gt.merken(werte={k: v})
            self.aktualisieren()
        elif self.art == "grafik" and k:
            self._grafik(k, "true" if v else "false")

    def feld_setzen(self) -> None:
        k, w = self.wahl.get("grafik"), self.feld.text().strip().replace(",", ".")
        if not k:
            return
        alt = gtaeinstellungen.wert(*k)
        try:
            z = float(w)
            if "." not in alt and z != int(z):
                raise ValueError
        except ValueError:
            self.f.hub.info(ue("Hier passt nur eine Zahl"))
            return
        self._grafik(k, f"{z:.6f}" if "." in alt else str(int(z)))
        self.feld.clearFocus()
        self.unten_fuellen()

    def _grafik(self, k: tuple, w: str, merken: bool = True) -> None:
        alt = gtaeinstellungen.wert(*k)
        if gtaeinstellungen.setzen(*k, w):
            gtaeinstellungen.speichern()
            if merken:
                self.verlauf.append(("grafik", (k, alt)))
            self.stand = None
        self.aktualisieren()

    # --- Takt -------------------------------------------------------------------------------------------------------------
    def zeigen(self) -> None:
        """Seite geöffnet: Grafikwerte frisch aus der Datei (evtl. im Spiel geändert)."""
        if not gtaeinstellungen.geaendert:
            gtaeinstellungen.abgleichen()
            gtaeinstellungen.laden()
        self.stand = None

    def aktualisieren(self) -> None:
        def zeit(p):
            try:
                return os.stat(p).st_mtime_ns if p else 0
            except OSError:
                return 0
        wunsch = pfade.daten(gt.WUNSCH_DATEI)
        self.hub = hub_tasten()
        stand = (self.art, zeit(konten._neueste(konten.TASTEN_DATEI)), zeit(konten._neueste("pc_settings.bin")), zeit(wunsch),
                 gtaeinstellungen.geaendert, tuple(self.hub))
        if stand != self.stand and not self.regler._zieht:
            self.stand = stand
            self.bel, self.werte = gt.belegung(), gt.werte()
            self.fuellen()
        n = gt.offen() if self.art != "grafik" else int(os.path.exists(gtaeinstellungen._marker()))
        if n and gta.gta_da():
            t, f = self.je(ue("gilt, sobald GTA zu ist"), ue("Gespeichert – kommt in GTA an, sobald GTA zu ist")), F.ORANGE_HELL
        elif gta.gta_da():
            t, f = self.je(ue("GTA läuft"), ue("GTA läuft – Änderungen gelten ab dem nächsten Start")), F.GEDIMMT
        else:
            t, f = self.je(ue("gespeichert"), ue("Gespeichert – genau so steht es in GTA")), F.GRUEN
        if self.art == "grafik" and not os.path.exists(gtaeinstellungen.DATEI):
            t, f = self.je(ue("GTA einmal starten"), ue("Keine settings.xml gefunden – GTA einmal starten, dann ist sie da")), F.ROT
        self.status.setzen(t)
        self.status.farbe(f)
        geht = any(v[0] == SORTE[self.art] for v in self.verlauf)
        self.k_zurueck.farbe(F.TEXT if geht else F.AUS, F.BG2)
