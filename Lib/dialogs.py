"""Eigene Fenster des Hubs: Spieler für Arena-Grind, Platz für GTA, Hintergrundsteuerung und fehlende Programme."""
from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QDialog

from Module import arenagrind, cars, cashflow, gtawindow

from . import background, language
from .cards import Karte, Taste
from .language import ue
from .startparts import Fortschritt, Klein, StartKnopf
from .ui import dunkel, F, Feld, frage, hinweis, MonitorAnsicht, schrift, StringFeld, Text, zeilenhoehe


class SpielerDialog(QDialog):
    """Spieler anlegen (alt_name leer) oder bearbeiten. slot 1/2: danach gleich auf der Karte einsetzen."""

    def __init__(self, hub: "Hub", alt_name: str = "", slot: int = 0):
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
        self.hub.fenster.aw.arena_liste_fuellen()
        self.hub.info(ue("Spieler gespeichert") if not self.alt_name else ue("Spieler aktualisiert"))
        self.hub.fenster.aktualisieren()


class PlatzDialog(QDialog):
    """Wo GTA im kleinen Fenster steht: auf dem Bild der Monitore hinziehen (gilt sofort)."""

    def __init__(self, hub: "Hub"):
        super().__init__(hub.fenster)
        self.hub = hub
        self.setWindowTitle(ue("Position für GTA"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        x, w, h = 22, 520, 230
        Text(self, x, 18, w, None, ue("Zieh GTA dahin, wo es beim AFK stehen soll"), groesse=11, gewicht=700, fg=F.WEISS)
        self.ansicht = MonitorAnsicht(self, x, 52, w, h, gtawindow.FENSTER_B, gtawindow.FENSTER_H)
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
        mons = gtawindow.monitore()
        self.ansicht.setzen(mons, gtawindow.ziel() or ((mons[0][0], mons[0][1]) if mons else None))
        self.zurueck.setzen(bool(gtawindow.gespeichert()))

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


class HintergrundDialog(QDialog):
    """Die zwei Programme für die Hintergrundsteuerung: wofür sie sind, was schon da ist, zusammen installieren (1.5.14)."""
    STAND = {"vigem": "Installiere ViGEmBus …", "laden": "Lade HidHide …", "pruefen": "Prüfe den Download …", "hidhide": "Installiere HidHide …"}
    PROZENT = {"vigem": 20, "laden": 45, "pruefen": 65, "hidhide": 75}

    def __init__(self, hub: "Hub"):
        super().__init__(hub.fenster)
        self.hub = hub
        self.setWindowTitle(ue("Hintergrundsteuerung"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        x, y, w = 24, 20, 520

        def text(yy, breite, inhalt, **stil) -> int:
            t = Text(self, stil.pop("x", x), yy, breite, None, inhalt, umbruch=True, **stil)
            t.resize(t.width(), max(t.height(), t.heightForWidth(t.width())))
            return yy + t.height()
        y = text(y, w, ue("AFK im Hintergrund braucht zwei Programme"), groesse=13, gewicht=700, fg=F.WEISS) + 6
        y = text(y, w, ue("Der Hub steuert GTA dann über einen eigenen Controller, und du machst nebenbei etwas anderes. "
                          "Beide sind kostenlos und gehören zusammen."), groesse=10, fg=F.LEISE) + 18
        self.zeilen = {}
        zweck = {"ViGEmBus": ue("Der virtuelle Controller, mit dem der Hub GTA steuert"),
                 "HidHide": ue("Versteckt ihn vor allen anderen Spielen, damit dort nichts mitgesteuert wird")}
        for name in background.programme():
            Text(self, x, y, 200, None, name, groesse=11, gewicht=700, fg=F.WEISS)
            self.zeilen[name] = Text(self, x + 200, y + 1, w - 200, None, "", groesse=9, gewicht=600, ausrichtung="rechts")
            y = text(y + 24, w, zweck[name], groesse=9, fg=F.TEXT) + 14
        self.balken = Fortschritt(self, x, y + 2, w, 7)
        self.balken.hide()
        self.stand = Text(self, x, y + 16, w, 40, "", groesse=9, fg=F.LEISE, umbruch=True)
        y += 16 + 40 + 12
        self.spaeter = Klein(self, x, y + 2, 34, ue("Ohne: GTA im Vordergrund"))
        self.spaeter.setToolTip(ue("AFK geht auch ohne die beiden Programme, dann kommt GTA für jede Taste kurz nach vorne."))
        self.spaeter.geklickt.connect(self._ohne)
        self.los = StartKnopf(self, 0, y, 38, 10)
        self.los.geklickt.connect(self._klick)
        self.rechts = x + w
        self.setFixedSize(w + 2 * x, y + 38 + 20)
        self.fertig = False
        self.uhr = QTimer(self)
        self.uhr.timeout.connect(self._zeigen)
        self.uhr.start(250)
        self._zeigen()

    def _zeigen(self) -> None:
        for name, da in background.programme().items():
            if name in self.zeilen:
                self.zeilen[name].setzen(ue("Installiert") if da else ue("Nicht installiert"))
                self.zeilen[name].farbe(F.GRUEN if da else F.LEISE)
        s, laeuft = background.stand, background.laeuft
        self.balken.setVisible(laeuft)
        self.balken.setzen((lambda: self.PROZENT.get(background.stand, 95)) if laeuft else None)
        self.fertig = background.da() and not laeuft
        if laeuft:
            text, knopf, art = ue(self.STAND.get(s, "Gleich fertig …")), ue("Installiert …"), "warten"
        elif self.fertig:
            text = (ue("Fertig. Starte den PC einmal neu, erst dann ist der Controller für andere Spiele unsichtbar.")
                    if background.neustart_noetig() or s == "neustart" else ue("Alles installiert."))
            knopf, art = ue("Fertig"), "ok"
        elif s.startswith("fehler:"):
            text, knopf, art = ue("Installation fehlgeschlagen: {1}", s[7:]), ue("Erneut versuchen"), "ok"
        else:
            text = ue("ViGEmBus ist im Hub enthalten, HidHide lädt er von GitHub (8 MB). Danach muss der PC einmal neu starten.")
            knopf, art = ue("Beide installieren"), "ok"
        self.stand.setzen(text)
        self.los.setzen(knopf, art)
        self.los.move(self.rechts - self.los.width(), self.los.y())
        self.spaeter.setVisible(not laeuft and not self.fertig)

    def _klick(self) -> None:
        if background.laeuft:
            return
        if self.fertig:
            self.accept()
            return
        background.installieren()
        self._zeigen()

    def _ohne(self) -> None:
        if not cashflow.aktiv() and not cars.laeuft:
            cashflow.set_modus("tastatur")
        self.reject()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)


class VoraussetzungenDialog(QDialog):
    """Arena-Grind – Voraussetzungen: nummerierte Punkte statt eines Textblocks (Wunsch 12.12.: übersichtlicher)."""

    def __init__(self, hub: "Hub"):
        super().__init__(hub.fenster)
        self.setWindowTitle(ue("Arena-Grind – Voraussetzungen"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        en = language.aktiv == "en"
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
