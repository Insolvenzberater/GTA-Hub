"""Seite „Arena-Grind“: Rollen, Spieler und ihre FindText-Muster einrichten. Das Skript selbst steht in Module/arenagrind.py."""
import time

from PySide6.QtCore import Qt

from Module import arenagrind, arenawar

from . import layout
from .dialogs import VoraussetzungenDialog
from .language import ue
from .layout import AKZENT, je, Seite
from .ui import F, Liste, StringFeld


class ArenaSeite(Seite):
    def __init__(self, f):
        super().__init__(f)
        s, self.f, self.hub, self.aw_sicht_key = self, f, f.hub, ""
        s.titel(ue("Arena-Grind"), ue("AP farmen mit 2–3 Accounts im Arena War"),
                zurueck=(ue("Skripte"), "skripte"), akzent=
                AKZENT["arena"])
        self.aw_status = s.text(layout.CX, je(80, 118, 128), layout.CW, None, ue("○ Aus"), groesse=13, gewicht=700, fg=F.GEDIMMT)

        self.aw_seg = []

        def segment(x, w, wert, text, gruppe):
            sc = s.text(x, je(124, 176, 196), w, 32, text, groesse=9, gewicht=600, fg=F.GEDIMMT, bg=F.BG2,
                        ausrichtung="mitte", mitte=True)
            sc.geklickt.connect(lambda: self.hub.arena_segment_klick(gruppe, wert))
            self.aw_seg.append((sc, gruppe, wert))
        ly = je(106, 158, 178)
        if layout.GROESSE == "klein":
            xl, xr, xs, wl, wr, ws = layout.CX, layout.CX + 196, layout.CX + layout.CW - 84, 86, (layout.CW - 84 - 196 - 24) // 3, 40
        else:                                         # groß: Launcher · Rolle · Spieler in den 3 Spalten
            xl, xr, xs = layout.X1, layout.X2, layout.X3
            wl, wr, ws = (layout.SP - 4) // 2, (layout.SP - 8) // 3, (layout.SP - 4) // 2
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
        self.aw_rollen_hinweis = s.text(layout.CX, je(164, 218, 242), layout.CW, None, "", groesse=8, fg=F.LEISE)

        kw = (layout.CW - 16) // 2

        def karte(x, slot, titel_text):
            y = je(192, 262, 292)
            lb = s.label(x, y, kw, titel_text)
            name = s.text(x, y + 18, kw - 38, 32, "", groesse=11, gewicht=600, fg=F.TEXT, bg=F.BG2, mitte=True)
            name.geklickt.connect(lambda: self.hub.arena_spieler_menue(slot))
            wahl = s.text(x + kw - 34, y + 18, 34, 32, "▾", groesse=10, gewicht=700, fg=F.TUERKIS,
                          bg=F.TUERKIS_BG, ausrichtung="mitte", mitte=True)
            wahl.geklickt.connect(lambda: self.hub.arena_spieler_menue(slot))
            st = StringFeld(s, x - s.OX, y + 54, kw, je(66, 80, 110))
            return [lb, name, wahl, st]
        self.aw_block_h1 = karte(layout.CX, 1, "HELPER")
        self.aw_block_h2 = karte(layout.CX + kw + 16, 2, ue("WINNER 2  ·  nur bei 3 Spielern"))

        y = je(336, 432, 494)
        s.label(layout.CX, y, 300, ue("GESPEICHERTE SPIELER"))
        neu = s.knopf(layout.CX + layout.CW - 300, y - 8, 96, ue("+  Neu"), F.TUERKIS_BG, F.TUERKIS, 26, 9)
        bearb = s.knopf(layout.CX + layout.CW - 198, y - 8, 108, ue("Bearbeiten"), F.BTN_NORM, F.TEXT, 26, 9)
        loesch = s.knopf(layout.CX + layout.CW - 84, y - 8, 84, ue("Löschen"), F.BTN_NORM, F.TEXT, 26, 9)
        neu.geklickt.connect(lambda: self.hub.spieler_dialog())
        bearb.geklickt.connect(lambda: self.hub.arena_liste_aktion("bearbeiten"))
        loesch.geklickt.connect(lambda: self.hub.arena_liste_aktion("loeschen"))
        y += 24
        self.aw_liste = Liste(s, layout.CX - s.OX, y, layout.CW, layout.BY - je(28, 32) - je(12, 20) - je(8, 16) - y,   # bis über den Nachtmodus
                              ["Name", ue("Eingesetzt als"), ue("FindText-String")], je([170, 110, 326], [220, 150, 660]))
        self.aw_liste.itemDoubleClicked.connect(lambda it, _c: self.hub.spieler_dialog(it.text(0)))
        self.aw_liste.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.aw_liste.customContextMenuRequested.connect(self.hub.arena_liste_kontext)

        self.f.nacht_zeile(s, "arena", layout.BY - je(28, 32) - je(12, 20))
        self.aw_start = s.knopf(layout.X1, layout.BY, layout.SP, ue("▶  Speichern + Start"), F.BTN_START)
        self.aw_stopp = s.knopf(layout.X2, layout.BY, layout.SP, ue("■  Beenden"), F.BTN_STOPP)
        self.aw_speichern = s.knopf(layout.X3, layout.BY, layout.SP, ue("Speichern"), F.BTN_NORM, F.TEXT)
        self.aw_start.geklickt.connect(self.hub.arena_start_klick)
        self.aw_stopp.geklickt.connect(lambda: (arenagrind.beenden(), self.f.aktualisieren()))
        self.aw_speichern.geklickt.connect(self.hub.arena_speichern_klick)

        y = layout.HOEHE - je(36, 52)
        lk1 = s.text(layout.CX, y, 100, None, ue("FindText öffnen"), groesse=8, gewicht=600, fg=F.TUERKIS)
        lk2 = s.text(layout.CX + 118, y, 100, None, ue("Voraussetzungen"), groesse=8, gewicht=600, fg=F.TUERKIS)
        lk3 = s.text(layout.CX + 236, y, 90, None, ue("Ordner öffnen"), groesse=8, gewicht=600, fg=F.TUERKIS)
        s.text(layout.CX + layout.CW - 176, y, 176, None, ue("Esc 1 s halten = beenden"), groesse=8, fg=F.LEISE,
               ausrichtung="rechts")
        lk1.geklickt.connect(self.hub.findtext_oeffnen)
        lk2.geklickt.connect(lambda: VoraussetzungenDialog(self.hub).exec())
        lk3.geklickt.connect(arenagrind.ordner_oeffnen)

    def akt(self) -> None:
        an = arenagrind.laeuft()
        if an:
            seit = time.strftime("%H:%M", time.localtime(arenawar.seit)) if arenawar.seit else ""
            t, f = ue("● Läuft seit {1}   ·   Esc 1 s halten = Beenden", ue("{1} Uhr", seit) if seit else ue("eben")), F.TUERKIS
        elif arenagrind.geaendert:
            t, f = ue("✎ Ungespeicherte Änderungen"), F.GELB
        else:
            t, f = ue("○ Aus   ·   Einstellungen gespeichert"), F.GEDIMMT
        self.aw_status.farbe(f)
        self.aw_status.setzen(t)
        form = arenagrind.form
        for sc, gruppe, wert in self.aw_seg:
            aktiv = form[gruppe] == wert
            sc.farbe(F.TUERKIS if aktiv else F.LEISE, F.TUERKIS_BG if aktiv else F.BG2)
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

    def arena_liste_fuellen(self) -> None:
        f = arenagrind.form
        zeilen = []
        for name, st in arenagrind.spieler_liste().items():
            als = "Helper" if name == f["h1_name"] else "Winner 2" if name == f["h2_name"] else ""
            zeilen.append((name, als, st))
        self.aw_liste.fuellen(zeilen)
