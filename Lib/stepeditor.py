"""Der Editor für Tastenfolgen: auf der Seite „Hotkeys“ für die Makros (mit dem Tastatur-Bild), unter „Wartezeiten“ für AFK und
den Fensterwechsel. Die Zeiten selbst stehen in Lib/timings.py."""
import math
import time

from PySide6.QtCore import QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFontMetricsF, QPainter, QPainterPath
from PySide6.QtWidgets import QLineEdit, QMenu, QWidget

from Module import cashflow, gtakeys, macros

from . import background, clock, custommacros, gta, hubkeys, ini, language, layout, paths, timings, update
from .cards import beschriften, Taste
from .gtakeyboard import BREIT, grund, hoch, TASTEN_BREIT
from .gtaoptions import GruppenWahl
from .hotkeytable import Belegung, TastenListe
from .language import ue
from .layout import je, Seite
from .log import protokoll
from .startparts import Ablauf, Chip, Fortschritt, Klein, Wahl
from .steplist import SchrittListe
from .ui import A, auswahl, Balken, F, Feld, frage, Liste, nacht_stil, schrift, Text


# Zahlenfelder der Seite Wartezeiten: frei = hell mit Rahmen (lädt zum Eintippen ein), gesperrt = flach und gestrichelt
DB_FELD_STIL = (f"QLineEdit {{ background: #1E2128; color: #{F.WEISS}; border: 1px solid #33363F; border-radius: 9px;"
                f" font-weight: 600; padding: 0 4px; }}"
                f"QLineEdit:hover {{ border: 1px solid #3F6F86; }}"
                f"QLineEdit:focus {{ border: 1px solid #{F.TUERKIS}; background: #18232A; }}"
                f"QLineEdit:disabled {{ background: transparent; color: #{F.AUS}; border: 1px dashed #{F.AKTIV}; }}")


DB_FELD_STIL = nacht_stil(DB_FELD_STIL)


DB_OHNE_SUMME = {"fenster.verwerfen", "cashflow.fokus_minimiert", "fenster.sys_takt", "fenster.sys_limit",
                 "cashflow.sys_lesen", "cashflow.sys_leer", "cashflow.sys_belegt", "cashflow.sys_navi",
                 "cashflow.sys_fertig", "cashflow.sys_pruef", "cashflow.sys_nochmal",
                 "fenster.sys_zurueck", "fenster.sys_aktivieren", "fenster.sys_fokus", "fenster.sys_ankommen"}  # nur manchmal / Höchstzeiten


TASTE_DE = {"BackSpace": "Rücktaste", "Space": "Leertaste", "Up": "Pfeil hoch", "Down": "Pfeil runter", "Left": "Pfeil links",
            "Right": "Pfeil rechts", "Ctrl": "Strg"}


def tname(n: str) -> str:
    """Tastenname für die Anzeige: Buchstaben immer groß (S statt s), auf Deutsch so, wie die Taste heißt."""
    return n.upper() if len(n) == 1 else ue(n) if language.aktiv == "en" else TASTE_DE.get(n, n)


_dropdown_zu = {}                        # Dropdown -> wann es zuletzt zugegangen ist


def dropdown_zu_gerade(name: str) -> bool:
    """Klick aufs Feld eines offenen Dropdowns: Qt schließt das Menü und reicht denselben Klick ans Feld
    weiter – das würde es sofort wieder öffnen. So geht ein zweiter Klick aufs Feld einfach zu (12.12.)."""
    return time.monotonic() - _dropdown_zu.get(name, 0) < 0.3


def dropdown_zeigen(name: str, m: QMenu, anker: QWidget, oben: bool = False) -> None:
    """Menü unter (oben: über) dem Feld öffnen (wartet, bis es zu ist) und merken, wann es zuging."""
    try:
        m.exec(anker.mapToGlobal(QPoint(0, -m.sizeHint().height() - 4 if oben else anker.height() + 2)))
    finally:
        _dropdown_zu[name] = time.monotonic()


class SchrittBalken(QWidget):
    """Ladebalken der Seite Wartezeiten: grüne Füllung, schwarze Striche an den Übergängen von einem Schritt zum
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


class SchrittEditor(Seite):
    """Links die Abläufe, rechts ihre Schritte mit Tasten und Zeiten (Wunsch 12.12.). Es gibt ihn zweimal: im Hotkeys-Tab für die
    Makros und unter Einstellungen für die Wartezeiten von Autos, Skripten und GTA-Fenster (29.12.). Er liegt im Feld unter den Reitern."""

    def __init__(self, fenster, eltern, bereiche: tuple, oben: int, unten: int):
        super().__init__(eltern)
        self.setGeometry(0, int(oben), layout.BREITE - self.OX, int(unten - oben))
        self.fenster, self.hub = fenster, fenster.hub
        self.db_makros = bereiche == ("makros",)
        self.db_satz = timings.fps_jetzt()
        self.db_bereich = bereiche[0]
        self.db_zeilen = []                       # je Zeile der Liste: (Art, id, Schritt-Index, Satz)
        P, ende = je(12, 18), int(unten - oben)
        ix, rx = layout.CX + P, layout.CX + layout.CW - P              # Innenkanten des Feldes
        ch, gr, ty = je(26, 30), je(8.5, 9.5), je(8, 14)
        bh, lx, ky, kp, kh, sh = self._kopfzeile_bauen(eltern, oben, P, ende, ix, rx, ch, gr, ty)
        self._makrokopf_bauen(ix, ch, ty, bh, lx)
        self._liste_bauen(P, rx, lx, sh)
        gk = self._werte_bauen(ix, bh, lx)
        self._knopfzeile_bauen(rx, bh, gk)
        self._bild_bauen(P, ende, ix, rx, lx, ky, kp, kh)

    def _kopfzeile_bauen(self, eltern, oben, P, ende, ix, rx, ch, gr, ty):
        """Oben: gilt die Zeit gerade, welcher Satz, Systemzeiten, Makros an"""
        self.db_frage = self.text(ix, ty, 10, ch, ue("GTA läuft mit"), groesse=gr, gewicht=700, fg=F.TEXT, mitte=True)
        self.db_frage.resize(int(QFontMetricsF(schrift(gr, 700)).horizontalAdvance(self.db_frage.text())) + 12, ch)
        self.db_satz_k = Wahl(self, self.db_frage.x() + self.db_frage.width(), ty, ch, [(z, f"{z} FPS") for z in timings.SAETZE], gr, je(9, 14))
        self.db_satz_k.gewaehlt.connect(self.db_satz_wechsel)
        self.db_system_an = ini.lesen(paths.daten("hub.ini"), "Debug", "Systemzeiten", "1") != "0"
        self.db_system_k = Chip(self, 0, ty, ch, ue("Systemzeiten"), self.db_system_an, gr=gr)
        self.db_system_k.move(int(rx - self.OX - self.db_system_k.width()), ty)
        self.db_system_k.setToolTip(ue("Feste Systemzeiten (türkis) in der Liste zeigen oder verstecken"))
        self.db_system_k.umgeschaltet.connect(lambda _an: self.db_system_klick())
        self.db_info = self.text(ix, ty - 4, 10, ch + 8, "", groesse=je(8, 9), fg=F.GEDIMMT, mitte=True, umbruch=True)
        ly = ty + ch + je(8, 12)
        # Links die Bereiche, rechts ihre Schritte offen untereinander (1.4.11, wie bei den Einstellungen)
        kw, luft, bh = je(178, 270) if self.db_makros else je(164, 224), je(14, 22), je(26, 30)
        lx = ix + kw + luft
        # Hotkeys-Seite rechts von oben nach unten: Name und Taste, Tastatur-Bild, Schritte
        ky, kp = ty + bh + je(8, 12), je(8, 14)
        maus = layout.GROESSE != "klein"                  # klein: ohne das Maus-Bild daneben
        kh = int(min((rx - lx - 2 * kp) / (BREIT if maus else TASTEN_BREIT), layout.HOEHE * 0.042) * hoch(maus)) + 2 * kp if self.db_makros else 0
        self.db_oben = ly if not self.db_makros else ky + (kh + je(8, 12) if kh else 0)       # hier beginnen die Schritte
        self.db_uy = ende - P - bh                 # unterste Zeile: Schritt bearbeiten, senden
        self.db_ey = self.db_uy - je(36, 40)       # Werte des gewählten Schritts (nur wenn einer gewählt ist)
        self.db_ly, sh = ly, je(18, 20)            # Statuszeile direkt unter der Liste
        self.db_gruppe = {}                        # Reiter -> gewählter Bereich
        self.db_wahl_l = (TastenListe if self.db_makros else GruppenWahl)(
            self, ix - self.OX, ly, kw, (ende - P if self.db_makros else self.db_ey - 30) - ly, je(24, 34), je(9, 10.5))
        self.db_wahl_l.gewaehlt.connect(self.db_gruppe_setzen)
        self.db_strich = strich = QWidget(self)       # klare Kante zwischen Auswahl und Tabelle
        strich.setGeometry(int(ix + kw + luft // 2 - self.OX), int(ty if self.db_makros else ly), 1, int(ende - P - (ty if self.db_makros else ly)))
        strich.setStyleSheet("background: rgba(255, 255, 255, 34);")
        return bh, lx, ky, kp, kh, sh

    def _makrokopf_bauen(self, ix, ch, ty, bh, lx) -> None:
        """Makros: eigene anlegen (oben links), Name und Taste über der Tabelle (1.5.0)"""
        # Makros: eigene anlegen (oben links), Name und Taste über der Tabelle (1.5.0)
        self.db_neu_k = Klein(self, ix - self.OX, ty, ch, ue("＋ Neues Makro"), gr=je(8.5, 9.5))
        self.db_e_titel = self.text(lx, ty, 10, bh, "", groesse=je(9.5, 14), gewicht=700, fg=F.WEISS, mitte=True)      # Name, wo er feststeht
        self.db_neu_k.setToolTip(ue("Eigene Tastenfolge bauen und auf eine Taste legen"))
        self.db_neu_k.geklickt.connect(self.db_makro_neu)
        self.db_e_name = Feld(self, lx - self.OX, ty, je(124, 240), bh, groesse=je(9, 10.5))
        self.db_e_name.setStyleSheet(DB_FELD_STIL)
        self.db_e_name.setMaxLength(40)
        self.db_e_name.setToolTip(ue("Name des Makros"))
        self.db_e_name.textEdited.connect(self.db_makro_name)
        self.db_e_name.editingFinished.connect(self.db_makro_name_fertig)
        self.db_e_name.returnPressed.connect(self.db_name_enter)
        self.db_e_alt = Klein(self, 0, ty, bh, "↺", gr=je(8.5, 9.5))       # die Taste, die von Haus aus darauf liegt
        self.db_e_alt.geklickt.connect(self.db_taste_alt)
        self.db_e_ohne = Klein(self, 0, ty, bh, je(ue("Ohne Taste"), ue("Taste entfernen")), gr=je(8.5, 9.5))
        self.db_e_ohne.geklickt.connect(lambda: self.db_makro_taste(self.db_hk(), 0, []))
        self.db_vorher = None                      # (Kennung, vk, mods) vor der letzten Änderung
        self.db_e_weg = Klein(self, 0, ty, bh, ue("Makro löschen"), gr=je(8.5, 9.5))
        self.db_e_weg.geklickt.connect(self.db_makro_weg)
        self.db_e_zeit = self.text(0, ty, 200, bh, "", groesse=9.5, gewicht=700, fg=A.H1, mitte=True)
        self.db_e_zeit.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

    def _liste_bauen(self, P, rx, lx, sh) -> None:
        """Die Schritte, darunter Ladebalken und Statuszeile"""
        self.db_liste = SchrittListe(self, lx - self.OX, self.db_oben, rx - lx + (P - 1 if self.db_makros else je(4, 8)), self.db_uy - sh - 14 - self.db_oben, je(26, 30), je(80, 112), je(9, 10))
        self.db_liste.gewaehlt.connect(self.db_auswahl)
        self.db_liste.gehakt.connect(self.db_haken_klick)
        self.db_zeit_t = ""
        self.db_haken = set()                      # angekreuzt: (id, Satz, Schritt-Index | None) – bleibt beim Umschalten
        self.db_feld_ziel = None                   # Zeile, zu der die Werte in den Feldern gehören
        self.db_msg = ("", "", 0.0)                # Meldung in der Statuszeile: (Text, Art, bis)
        self.db_fort_w, self.db_sh = je(110, 260), sh
        self.db_fort = SchrittBalken(self, lx - self.OX, 0, self.db_fort_w, 12)
        self.db_fort.hide()
        self.db_status = self.text(lx, 0, rx - lx, sh, "", groesse=je(8.5, 9.5), gewicht=600, fg=F.GEDIMMT, mitte=True, kuerzen=True)

    def _werte_bauen(self, ix, bh, lx):
        """Werte des gewählten Schritts: Taste | Anzahl | Halten | Pause, jeweils −10 −1 [Feld] +1 +10"""
        # Werte des gewählten Schritts: Taste | Anzahl | Halten | Pause, jeweils −10 −1 [Feld] +1 +10
        gk, tw, fw = je(8.5, 9.5), je(20, 30), je(38, 56)
        self.db_ux = wx = lx if self.db_makros else ix       # im Hotkeys-Tab direkt unter den Schritten
        self.db_taste_k = Klein(self, wx - self.OX, self.db_ey, bh, "–", gr=gk)
        self.db_taste_k.setToolTip(ue("Andere Taste wählen"))
        self.db_taste_k.geklickt.connect(self.db_tasten_menue)
        self.db_felder, self.db_taster, self.db_feld_w, x = [], [], [], wx + je(84, 150)
        for fi, text in enumerate((ue("Anzahl"), je(ue("Halten"), ue("Halten (ms)")), je(ue("Pause"), ue("Pause (ms)")))):
            b = int(QFontMetricsF(schrift(gk, 600)).horizontalAdvance(text)) + 8
            teile = [self.text(x, self.db_ey, b, bh, text, groesse=gk, gewicht=600, fg=F.GEDIMMT, mitte=True)]
            tx = x + b
            for d in je((None,) if self.db_makros else (-1, None, 1), (-10, -1, None, 1, 10)):      # kleines Fenster: neben der Liste nur die Felder
                if d is None:
                    f = Feld(self, tx - self.OX, self.db_ey, fw, bh, groesse=gk, nur_zahlen=True)
                    f.setAlignment(Qt.AlignmentFlag.AlignCenter)
                    f.setTextMargins(0, 0, 0, 0)
                    f.setStyleSheet(DB_FELD_STIL.replace("padding: 0 4px", "padding: 0"))
                    f.returnPressed.connect(self.db_uebernehmen)
                    f.editingFinished.connect(lambda: self.db_uebernehmen(leise=True))
                    self.db_felder.append(f)
                    teile.append(f)
                    tx += fw + 3
                    continue
                k = self.knopf(tx, self.db_ey, tw, f"{d:+d}".replace("-", "−"), F.ROT_BG if d < 0 else F.GRUEN_BG,
                            F.ROT if d < 0 else F.GRUEN, bh, groesse=je(8, 8.5))
                k.geklickt.connect(lambda i=fi, dd=d: self.db_tippen(i, dd))
                self.db_taster.append((fi, d, k))
                teile.append(k)
                tx += tw + 3
            self.db_feld_w.append(teile)
            x = tx + je(8, 22)
        return gk

    def _knopfzeile_bauen(self, rx, bh, gk) -> None:
        """Unterste Zeile: links den Schritt bearbeiten, rechts Angekreuztes senden"""
        # Unterste Zeile: links den Schritt bearbeiten, rechts Angekreuztes senden
        self.db_struktur_k = {}
        for op, text in (("neu", ue("＋ Schritt")), ("weg", ue("Löschen")), ("hoch", "▲"), ("runter", "▼"),
                         ("standard", je("Standard", ue("Auf Standard")))):
            k = Klein(self, 0, self.db_uy, bh, text, gr=gk)
            k.geklickt.connect(lambda o=op: self.db_struktur(o))
            self.db_struktur_k[op] = k
        self.db_struktur_k["neu"].setToolTip(ue("Fügt darunter einen Schritt ein"))
        self.db_struktur_k["standard"].setToolTip(ue("Setzt diese Folge auf den Standard des Hubs zurück"))
        self.db_rx = rx
        self.db_play = Klein(self, 0, self.db_uy, bh, ue("Senden ({1})", 0), gr=gk)
        self.db_play.geklickt.connect(self.db_play_klick)
        self.db_loop = Feld(self, 0, self.db_uy, je(34, 44), bh, groesse=gk, nur_zahlen=True)
        self.db_loop.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.db_loop.setStyleSheet(DB_FELD_STIL)
        self.db_loop.setText("1")
        self.db_loop.setToolTip(ue("So oft hintereinander senden (1–100)"))
        self.db_loop.returnPressed.connect(self.db_play_klick)
        self.db_loop.textChanged.connect(lambda _t: self.aktualisieren())
        self.db_loop_t = self.text(0, self.db_uy, int(QFontMetricsF(schrift(gk, 600)).horizontalAdvance(ue("Wie oft"))) + 8, bh, ue("Wie oft"),
                                groesse=gk, gewicht=600, fg=F.GEDIMMT, mitte=True)
        self.db_test_uhr = QTimer(self)                      # Fortschritt flüssig, auch in langen Pausen
        self.db_test_uhr.setInterval(30)
        self.db_test_uhr.timeout.connect(self.aktualisieren)

    def _bild_bauen(self, P, ende, ix, rx, lx, ky, kp, kh) -> None:
        """Das Tastatur-Bild steht über den Schritten"""
        self.db_bild = None
        if self.db_makros:
            grund(self, lx - self.OX, ky, rx - lx, kh)
            self.db_bild = Belegung(self, lx - self.OX + kp, ky + kp, rx - lx - 2 * kp, kh - 2 * kp, layout.GROESSE != "klein", self.fenster.hk_geht)
            self.db_bild.gezeigt.connect(self.db_bild_maus)
            self.db_wahl_l.gezeigt.connect(lambda k: self.db_bild.hervorheben(self.db_hk(k)))
            self.db_bild.umgelegt.connect(self.db_makro_taste)
            self.db_bild.fragt.connect(self.db_bild_fragt)
            self.db_bild.wartet.connect(self.fenster._tasten_pause)
            self.db_bild.geklickt.connect(self.db_bild_klick)
            self.db_bild.umgestellt.connect(self.db_haken_anzeigen)

    def aktualisieren(self) -> None:
        self.fenster.aktualisieren()

    def db_oeffnen(self, bereich: str) -> None:
        if bereich != self.db_bereich:
            self.db_bereich = bereich
            self.db_fuellen()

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
        # Makros: jedes für sich, Titel = seine id (Namen dürfen doppelt sein) – Anzeige über db_titel
        return [(id_, timings.MAKRO_SATZ, ue(zusatz) if zusatz else "",
                 [(id_, "Alle Schritte")])
                for id_, _n, zusatz in timings.MAKROS] + [
                (m["id"], timings.MAKRO_SATZ, "", [(m["id"], "Alle Schritte")]) for m in custommacros.alle()]

    @staticmethod
    def db_titel(titel: str) -> str:
        """So heißt der Bereich in der Anzeige"""
        if titel in hubkeys.TASTEN:
            return hubkeys.name(titel)
        if titel.startswith("makro."):
            m = custommacros.holen(titel)
            return m["name"] if m else next((ue(n) for i, n, _z in timings.MAKROS if i == titel), titel)
        return ue(titel)

    # --- Eigene Makros (1.5.0, Wunsch 27.12.) ----------------------------------------------------------------
    def db_eigenes(self):
        """Das gewählte selbst gebaute Makro oder None"""
        return custommacros.holen(self.db_gruppe.get("makros", "")) if self.db_bereich == "makros" else None

    def db_makro_neu(self) -> None:
        id_ = custommacros.neu()
        if not id_:
            self.db_meldung(ue("Höchstens {1} eigene Makros", custommacros.HOECHSTENS), "warn")
            return
        protokoll(f"Debug: eigenes Makro {id_} angelegt")
        self.db_gruppe["makros"] = id_
        self.db_fuellen(halten=(id_, 0, timings.MAKRO_SATZ))
        self.db_auswahl()
        self.db_e_name.setFocus()
        self.db_e_name.selectAll()

    def db_name_enter(self) -> None:
        """Name fertig: hat das Makro noch keine Taste, geht es gleich damit weiter"""
        self.db_e_name.clearFocus()
        if self.db_hk() and not hubkeys.text(self.db_hk()):
            self.db_bild.setFocus()
            self.db_bild.blinken()

    def db_makro_name(self, text: str) -> None:
        m = self.db_eigenes()
        if m and text.strip():
            custommacros.aendern(m["id"], name=text.strip())
            self.db_haken_anzeigen()                           # Name links gleich mit

    def db_makro_name_fertig(self) -> None:
        m = self.db_eigenes()
        if m and self.db_e_name.text() != m["name"]:           # leer gelassen: der alte bleibt
            self.db_e_name.setText(m["name"])

    def db_fest_fkt(self) -> str:
        """Die gewählte feste Funktion des Hubs, "" = es ist ein Makro gewählt"""
        t = self.db_gruppe.get("makros", "") if self.db_makros else ""
        return t if t in hubkeys.ABLAUF and t in hubkeys.alle() else ""

    @staticmethod
    def db_belegt() -> list:
        """Alles, was der Hub auf der Tastatur belegt"""
        aus = []
        for k in hubkeys.alle():
            vk, mods = hubkeys.taste(k)
            aus.append({"id": k, "vk": vk, "mods": tuple(mods), "text": hubkeys.name(k)})
        return aus

    def db_hk(self, titel: str = None) -> str:
        """Kennung des gewählten Eintrags (oder von titel) in Lib/hubkeys.py"""
        t = titel if titel is not None else self.db_gruppe.get("makros", "") if self.db_bereich == "makros" else ""
        return t if not t or custommacros.ist_eigenes(t) else t.removeprefix("makro.")

    @staticmethod
    def db_eintrag(id_: str) -> str:
        """Gegenstück zu db_hk: so heißt die Kennung in der Liste"""
        return "makro." + id_ if id_ in hubkeys.MAKROS else id_

    def db_bild_maus(self, t: str) -> None:
        """Maus liegt im Bild auf einer Taste: ihre Zeile links aufleuchten lassen, GTAs Funktionen als Hinweis"""
        auf = self.db_bild.auf(t)
        self.db_wahl_l.hervorheben(self.db_eintrag(auf[0]["id"]) if auf else "")
        self.db_bild.setToolTip("\n".join([z["text"] for z in auf] + (hubkeys.gta_text(t) if t else [])))

    def db_bild_klick(self, t: str) -> None:
        """Taste angeklickt, auf der schon etwas vom Hub liegt (mehreres: der Reihe nach): links wird das gewählt"""
        ids, hk = [z["id"] for z in self.db_bild.auf(t)], self.db_hk()
        if ids:
            self.db_gruppe_setzen(self.db_eintrag(ids[(ids.index(hk) + 1) % len(ids)] if hk in ids else ids[0]))

    def db_bild_fragt(self, t: str) -> None:
        from Module import gtakeys
        darauf = hubkeys.gta_text(t)
        self.db_meldung(ue("{1}. Nochmal klicken nimmt die Taste trotzdem", darauf[0] if darauf else gtakeys.taste_text(t)), "warn", 6000)

    def db_makro_taste(self, id_: str, vk: int, mods: list) -> None:
        alt = hubkeys.taste(id_)
        if (vk, tuple(mods)) == (alt[0], tuple(alt[1])):
            return
        self.db_vorher = id_, *alt
        hubkeys.setzen(id_, vk, mods)
        self.db_haken_anzeigen()
        t = hubkeys.text(id_)
        self.db_meldung(ue("„{1}“ liegt jetzt auf {2}", hubkeys.name(id_), t) if t else ue("„{1}“ hat keine Taste mehr", hubkeys.name(id_)), "ok")

    def db_taste_alt(self) -> None:
        """↺: gerade umgelegt -> die vorige Taste, sonst die von Haus aus"""
        id_ = self.db_hk()
        vor = self.db_vorher if self.db_vorher and self.db_vorher[0] == id_ else None
        self.db_makro_taste(id_, *(vor[1:] if vor else hubkeys.TASTEN[id_][2:4]))

    def db_makro_weg(self) -> None:
        m = self.db_eigenes()
        if not m or not frage(self.fenster, ue("Makro löschen"), ue("„{1}“ mit allen Schritten löschen?", m["name"]), nein_vorwahl=True):
            return
        custommacros.loeschen(m["id"])
        macros.eigene_anmelden()
        protokoll(f"Debug: eigenes Makro {m['id']} gelöscht")
        self.db_haken = {k for k in self.db_haken if k[0] != m["id"]}
        self.db_feld_ziel = None
        self.db_gruppe.pop("makros", None)
        self.db_fuellen()
        self.db_meldung(ue("„{1}“ ist gelöscht", m["name"]), "ok")

    def db_ziel(self):
        """Worauf „＋ Schritt“ und „Auf Standard“ wirken: die gewählte Zeile, bei Makros sonst das ganze Makro"""
        g = self.db_gewaehlt()
        if self.db_fest_fkt():
            return None
        if g is None and self.db_bereich == "makros":
            return "kopf", self.db_gruppe["makros"], None, timings.MAKRO_SATZ
        return g

    def db_satz_fest(self) -> str:
        """"" = Satz frei wählbar (Cashflow), sonst warum er feststeht."""
        if self.db_bereich == "allgemein":
            return ue("Fester Satz: ins Fenster 120 FPS, zurück 60 FPS")
        return ""

    def db_satz_wechsel(self, satz: str) -> None:
        if self.db_satz_fest():
            self.db_meldung(self.db_satz_fest(), "info", 2500)
            return
        self.db_satz = satz
        self.db_fuellen()

    def db_gruppe_setzen(self, titel: str) -> None:
        if self.db_feld_ziel:                                  # noch nicht übernommene Eingabe nicht verlieren
            self.db_uebernehmen(leise=True)
        self.db_msg = ("", "", 0.0)                            # gehörte zum vorigen Bereich
        self.db_gruppe[self.db_bereich] = titel
        self.db_fuellen()
        if self.db_bild:                                       # jetzt kann man gleich ihre neue Taste anklicken
            self.db_bild.setFocus()
            self.db_bild.blinken()

    def db_fuellen(self, halten: tuple = None) -> None:
        """Bereiche links und die Schritte des gewählten rechts. halten = (id, Index, Satz) -> diese Zeile bleibt gewählt."""
        if self.db_fest_fkt():
            self._db_fuellen_fest(self.db_fest_fkt())
            return
        gruppen = self.db_gruppen()
        if self.db_gruppe.get(self.db_bereich) not in [g[0] for g in gruppen]:
            self.db_gruppe[self.db_bereich] = gruppen[0][0]
        titel, satz, unter, eintraege = next(g for g in gruppen if g[0] == self.db_gruppe[self.db_bereich])
        summe = sum((lambda w: w if isinstance(w, int) else timings.dauer(w))(timings.holen(i, satz))
                    for i, _n in eintraege if i not in DB_OHNE_SUMME)
        einzeln, zeit_t = self.db_bereich == "makros", f"≈ {summe / 1000:.1f} s"
        if einzeln:
            n = len(timings.holen(titel, satz))
            zeit_t = (ue("{1} Schritt", 1) if n == 1 else ue("{1} Schritte", n)) + f"  ·  {zeit_t}"
        mein = self.db_eigenes()
        zeilen = [{"art": "titel", "name": self.db_titel(titel), "zusatz": unter if einzeln else ue(unter), "zeit": zeit_t,
                   "weg": self.db_makros, "kurz": einzeln, "spalten": not einzeln}]
        self.db_zeit_t = zeit_t
        if mein:
            if not self.db_e_name.hasFocus() or halten is None or self.db_e_name.text().strip() != mein["name"]:
                self.db_e_name.setText(mein["name"])
        self.db_zeilen = [("titel", titel, None, satz)]     # je Zeile: (Art, id, Schritt-Index, Satz)

        def zeile(art, id_, idx=None, **z):
            self.db_zeilen.append((art, id_, idx, satz))
            zeilen.append({"art": art, "neu": idx is None and timings.geaendert(id_, satz), **z})

        for id_, name in eintraege:
            w = timings.holen(id_, satz)
            if timings.ist_system(id_):
                if self.db_system_an:
                    zeile("system", id_, name=self.db_name(id_), pause=w, tipp=ue(timings.SYSTEM_INFO.get(id_, "")))
            elif isinstance(w, int):
                zeile("wert", id_, name=ue(name), pause=w)
            else:
                zeile("kopf", id_, name=ue(name), spalten=einzeln, rechts=(ue("{1} Schritt", 1) if len(w) == 1 else ue("{1} Schritte", len(w)))
                      + f"  ·  ≈ {timings.dauer(w) / 1000:.1f} s")
                for i, (taste, n, h, pz) in enumerate(w):
                    zeile("schritt", id_, i, nr=i + 1, taste=tname(taste) if taste else "", mal=n, halten=h, pause=pz)
        wahl = next((i for i, z in enumerate(self.db_zeilen) if halten and z[0] != "titel" and z[1:] == tuple(halten)), -1)
        self.db_liste.setzen(zeilen, wahl, oben=not halten)
        self.db_haken_anzeigen()
        if not halten:
            self.db_feld_ziel = None
        self.aktualisieren()
        self.db_liste.hinrollen(wahl)

    def _db_fuellen_fest(self, id_: str) -> None:
        """Feste Funktion des Hubs: ihr Ablauf steht da, wo ein Makro seine Schritte hat – nur zum Lesen."""
        texte = hubkeys.ABLAUF[id_]
        self.db_zeilen = [("titel", id_, None, "")] + [("ablauf", id_, i, "") for i in range(-1, len(texte))]
        self.db_liste.setzen([{"art": "titel", "weg": True}, {"art": "ablauf", "nr": 0, "name": ue("Ablauf")}]
                             + [{"art": "ablauf", "nr": i + 1, "name": ue(t)} for i, t in enumerate(texte)], -1, oben=True)
        self.db_zeit_t = ""
        self.db_haken_anzeigen()
        self.db_feld_ziel = None
        self.aktualisieren()

    def db_system_klick(self) -> None:
        self.db_system_an = not self.db_system_an
        paths.daten_anlegen()
        ini.schreiben(paths.daten("hub.ini"), "Debug", "Systemzeiten", "1" if self.db_system_an else "0")
        g = self.db_gewaehlt()
        self.db_fuellen(halten=g[1:] if g and g[0] != "system" else None)

    def db_gewaehlt(self):
        """-> (Art, id, Index, Satz) der gewählten Zeile oder None"""
        i = self.db_liste.wahl
        return self.db_zeilen[i] if 0 < i < len(self.db_zeilen) else None

    def db_name(self, id_: str) -> str:
        if timings.ist_system(id_):                    # Systemzeit: ein Wort (Aktivieren, Fokus, Prüftakt …)
            return ue(timings._EINTRAG[id_][1])
        if id_.startswith("makro."):
            return self.db_titel(id_)
        for _t, _s, _u, eintraege in self.db_gruppen():
            for i, n in eintraege:
                if i == id_:
                    return ue(n)
        return id_

    def db_meldung(self, text: str, art: str = "info", ms: int = 4000) -> None:
        """Farbige Meldung in der Statuszeile unten (statt Hinweis am Mauszeiger)."""
        self.db_msg = (text, art, clock.jetzt() + ms)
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
                self.db_meldung(ue("Erst einen Schritt anklicken"), "warn")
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
            self.db_meldung(ue("Erst einen Schritt anklicken"), "warn")
            return
        if dropdown_zu_gerade("taste"):
            return
        jetzt = timings.holen(g[1], g[3])[g[2]][0]
        m = QMenu(self)
        m.addAction(("●   " if not jetzt else "     ") + ue("warten")).triggered.connect(
            lambda: self.db_taste_setzen(""))
        m.addSeparator()
        for gruppe, namen in timings.TASTEN_GRUPPEN:
            u = m.addMenu(("●  " if jetzt in namen else "    ") + ue(gruppe))
            for n in namen:
                u.addAction(("●   " if n == jetzt else "     ") + tname(n)).triggered.connect(
                    lambda _=False, t=n: self.db_taste_setzen(t))
        dropdown_zeigen("taste", m, self.db_taste_k)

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
        """＋ Schritt (unter dem gewählten / ans Ende der Folge), Löschen, ▲, ▼, zurück auf Standard."""
        g = self.db_ziel() if op in ("neu", "standard") else self.db_gewaehlt()
        if op == "standard":
            if g:
                self.db_folge_zuruecksetzen(g[1], g[3])
            return
        if not g or g[0] not in ("schritt", "kopf") or (g[0] == "kopf" and op != "neu"):
            self.db_meldung(ue("Erst einen Schritt anklicken") if op != "neu"
                            else ue("Erst eine Folge oder einen Schritt anklicken"), "warn")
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
            sel, text = pos, ue("Schritt {1} eingefügt, die Taste wählst du unten links", pos + 1)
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
        """Kästchen aus db_haken: Schritt und Wartezeit einzeln, Folge = alle / einige / keine ihrer Schritte.
        Links steht je Bereich dabei, wie viel dort angekreuzt ist – sonst übersähe man es."""
        stand = {}
        for i, (art, id_, idx, satz) in enumerate(self.db_zeilen):
            if art in ("schritt", "wert"):
                stand[i] = 2 if (id_, satz, idx) in self.db_haken else 0
            elif art == "kopf":
                alle = self.db_schritte_von(id_, satz)
                n = sum((id_, satz, j) in self.db_haken for j in alle)
                stand[i] = 2 if alle and n == len(alle) else 1 if n else 0
        self.db_liste.ankreuzen(stand)
        namen = []
        tasten_kurz = {self.db_eintrag(k): hubkeys.text(k).replace(" + ", "+") for k in hubkeys.alle()} if self.db_makros else {}
        for titel, satz, _u, eintraege in self.db_gruppen():
            ids = {i for i, _n in eintraege}
            n = sum(k[0] in ids and k[1] == satz for k in self.db_haken)
            namen.append((titel, self.db_titel(titel) + (f"  ({n})" if n else "")) + (
                (tasten_kurz.get(titel, ""),) if self.db_bereich == "makros" else ()))
        if self.db_makros:                                 # eine Liste für alles, was eine Taste hat (29.12.)
            namen = [("", ue("MAKROS"))] + namen + [("", "HUB")] + [
                (k, hubkeys.name(k), tasten_kurz[k]) for g in ("overlay", "hub") for k in hubkeys.liste(g)]
        self.db_wahl_l.setzen(namen, self.db_gruppe.get(self.db_bereich, ""))

    def db_haken_klick(self, zeile: int) -> None:
        art, id_, idx, satz = self.db_zeilen[zeile]
        k = {(id_, satz, j) for j in self.db_schritte_von(id_, satz)} if art == "kopf" else {(id_, satz, idx)}
        if k <= self.db_haken:
            self.db_haken -= k
        else:
            self.db_haken |= k
        self.db_haken_anzeigen()
        self.aktualisieren()

    def db_angekreuzt(self) -> list:
        """Angekreuztes dieses Reiters in der Reihenfolge der Bereiche: [(id, Satz, [Schritt-Indizes] | None)]
        – None = Wartezeit (ein Wert)."""
        aus = []
        for _t, satz, _u, eintraege in self.db_gruppen():
            for id_, _n in eintraege:
                if (id_, satz, None) in self.db_haken:
                    aus.append((id_, satz, None))
                elif idx := [j for j in self.db_schritte_von(id_, satz) if (id_, satz, j) in self.db_haken]:
                    aus.append((id_, satz, idx))
        return aus

    def db_zu_senden(self) -> list:
        """Angekreuztes, im Hotkeys-Tab sonst das ganze gewählte Makro"""
        if self.db_fest_fkt():
            return []
        if (n := self.db_angekreuzt()) or not self.db_makros or not (id_ := self.db_gruppe.get("makros")):
            return n
        alle = self.db_schritte_von(id_, timings.MAKRO_SATZ)
        return [(id_, timings.MAKRO_SATZ, alle)] if alle else []

    def db_play_klick(self) -> None:
        folgen = self.db_zu_senden()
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

    def akt(self) -> None:
        g, schritt, f_akt, taste = self._akt_kopfzeile()
        zl = self._akt_makrokopf()
        l, sy = self._akt_werte(g, schritt, f_akt, taste, zl)
        n, ganz, laeuft = self._akt_senden(l)
        self._akt_status(g, f_akt, l, sy, n, ganz, laeuft)
        if self.db_bild:
            self._akt_bild()

    def _akt_kopfzeile(self):
        """Was zu sehen ist und welche Zeiten gerade gelten"""
        fest = self.db_satz_fest()
        for w in (self.db_frage, self.db_satz_k):          # Auswahl nur, wo es zwei Sätze gibt (Autos, Cashflow)
            w.setVisible(not fest and not self.db_makros)
        for w in (self.db_info, self.db_system_k):
            w.setVisible(not self.db_makros)
        self.db_neu_k.setVisible(self.db_makros)
        for w in (self.db_wahl_l, self.db_strich, self.db_liste, self.db_status):
            w.show()
        for w in (self.db_play, self.db_loop, self.db_loop_t):
            w.setVisible(not self.db_fest_fkt())
        self.db_neu_k.setzen(len(custommacros.alle()) < custommacros.HOECHSTENS)
        self.db_satz_k.setzen(self.db_satz)
        self.db_system_k.setzen(self.db_system_an)
        if fest:
            t = fest
        elif gta.gta_da():                       # zum gewählten Satz sagen, ob er gerade gilt
            jetzt = timings.fps_jetzt()
            t = (ue("Diese Zeiten gelten gerade") if self.db_satz == jetzt else
                 ue("Gerade läuft GTA mit {1} FPS, diese Zeiten gelten also nicht", jetzt))
        else:                                    # zu: startet der Hub GTA, läuft es mit 60 (selbst: deine FPS)
            t = ue("Startet der Hub GTA, läuft es mit 60 FPS")
        x = self.db_frage.x() if fest else self.db_satz_k.x() + self.db_satz_k.width() + 12
        self.db_info.setGeometry(x, self.db_info.y(), max(1, self.db_system_k.x() - 10 - x), self.db_info.height())
        self.db_info.setzen(t)
        self.db_info.setToolTip(t)
        g = self.db_gewaehlt()
        schritt = bool(g) and g[0] == "schritt"
        f_akt = timings.holen(g[1], g[3]) if schritt else []
        taste = schritt and bool(f_akt[g[2]][0])
        return g, schritt, f_akt, taste

    def _akt_makrokopf(self):
        """Name, rechts davon was man damit machen kann und wie lange das Makro dauert"""
        mein, zl, hk = self.db_eigenes(), self.db_ziel(), self.db_hk()
        vor = bool(self.db_vorher) and self.db_vorher[0] == hk
        for w, da in ((self.db_e_name, bool(mein)), (self.db_e_titel, bool(hk) and not mein), (self.db_e_weg, bool(mein)),
                      (self.db_e_ohne, bool(hk) and bool(hubkeys.taste(hk)[0])), (self.db_e_alt, bool(hk) and (vor or hubkeys.geaendert(hk)))):
            w.setVisible(da)
        if not hk:
            self.db_e_zeit.hide()
            return zl
        if not mein:
            self.db_e_titel.setzen(self.db_titel(self.db_gruppe["makros"]))
            self.db_e_titel.resize(int(QFontMetricsF(self.db_e_titel.font()).horizontalAdvance(self.db_e_titel.text())) + 6, self.db_e_titel.height())
        self.db_e_alt.beschriften(ue("Rückgängig") if vor else "↺")
        self.db_e_alt.setToolTip("" if vor else ue("Wieder auf {1}", custommacros.taste_text(*hubkeys.TASTEN[hk][2:4]) or ue("keine Taste")) if hk in hubkeys.TASTEN else "")
        x = int(self.db_rx - self.OX)
        for w in (self.db_e_weg, self.db_e_ohne, self.db_e_alt):
            if w.isVisibleTo(self):
                x -= w.width()
                w.move(x, w.y())
                x -= 7
        links = self.db_e_name.x() + self.db_e_name.width() if mein else self.db_e_titel.x() + self.db_e_titel.width()
        self.db_e_zeit.setGeometry(links + 12, self.db_e_zeit.y(), max(1, x - links - 20), self.db_e_zeit.height())
        self.db_e_zeit.setzen(self.db_zeit_t)
        self.db_e_zeit.setVisible(self.db_e_zeit.width() >= QFontMetricsF(self.db_e_zeit.font()).horizontalAdvance(self.db_e_zeit.text()) + 4)
        return zl

    def _akt_werte(self, g, schritt, f_akt, taste, zl):
        """Werte und Knöpfe erscheinen erst, wenn es etwas zu ändern gibt"""
        # Werte und Knöpfe erscheinen erst, wenn es etwas zu ändern gibt
        werte = bool(g) and g[0] != "kopf"
        self.db_taste_k.setVisible(schritt)
        if schritt:
            self.db_taste_k.beschriften((tname(f_akt[g[2]][0]) if taste else ue("warten")) + "  ▾")
        for i, teile in enumerate(self.db_feld_w):          # nur echte Tasten haben Anzahl und Halten
            for w in teile:
                w.setVisible(taste if i < 2 else werte)
        x = self.db_ux - self.OX
        for op, k in self.db_struktur_k.items():
            k.setVisible(schritt if op in ("weg", "hoch", "runter") else bool(zl) and zl[0] in ("schritt", "kopf") if op == "neu"
                         else bool(zl) and timings.geaendert(zl[1], zl[3]))
            k.setzen(not (op == "hoch" and schritt and g[2] == 0 or op == "runter" and schritt and g[2] == len(f_akt) - 1))
            if k.isVisibleTo(self):
                k.move(int(x), k.y())
                x += k.width() + je(5, 8)
        l = self.db_liste
        hoch = int((self.db_ey if werte else self.db_uy) - self.db_sh - 14 - self.db_liste.y())
        if hoch != l.height():
            l.resize(l.width(), hoch)
            l.hinrollen(l.wahl)
        if not self.db_makros:
            self.db_strich.resize(1, int(l.y() + hoch - self.db_ly))
        sy = l.y() + hoch + 5
        self.db_fort.move(self.db_fort.x(), sy + (self.db_sh - 12) // 2)
        return l, sy

    def _akt_senden(self, l):
        """Unten rechts: Senden bzw. Makro testen"""
        n = sum(len(x[2]) if x[2] is not None else 1 for x in self.db_zu_senden())
        ganz = self.db_makros and not self.db_angekreuzt()
        laeuft = self.hub.db_test_laeuft
        runde = self.hub.db_test_runde
        self.db_play.beschriften((ue("Läuft … {1}", runde) if runde else ue("Läuft …")) if laeuft else
                                 ue("Makro testen") if ganz else je(ue("Senden ({1})", n), ue("Angekreuzte senden ({1})", n)), hell=bool(n) and not laeuft)
        self.db_play.setzen(bool(n) and not laeuft)
        self.db_play.move(int(self.db_rx - self.OX - self.db_play.width()), self.db_play.y())
        self.db_loop.move(self.db_play.x() - 8 - self.db_loop.width(), self.db_loop.y())
        self.db_loop_t.move(self.db_loop.x() - self.db_loop_t.width(), self.db_loop_t.y())
        jetzt = self.hub.db_test_jetzt if laeuft else None
        l.laeuft(next((i for i, z in enumerate(self.db_zeilen) if jetzt and jetzt[1:3] == z[1:3] and z[0] in ("schritt", "wert")), -1))
        return n, ganz, laeuft

    def _akt_status(self, g, f_akt, l, sy, n, ganz, laeuft) -> None:
        """Statuszeile: läuft gerade etwas > letzte Meldung > was ansteht"""
        # Statuszeile: läuft gerade etwas > letzte Meldung > was ansteht
        if self.hub.db_test_ende:
            t, art = self.hub.db_test_ende
            self.hub.db_test_ende = None
            self.db_msg = (t, art, clock.jetzt() + 5000)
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
        elif self.db_msg[0] and clock.jetzt() < self.db_msg[2]:
            t, art = self.db_msg[0], self.db_msg[1]
        else:
            t, art = self.db_hinweis(g, f_akt, 0 if ganz else n), ""
        self.db_status.setzen(t)
        self.db_status.farbe(farben.get(art, F.GEDIMMT))
        versatz = self.db_fort_w + 14 if laeuft else 4      # beim Senden: Ladebalken links, Text rechts daneben
        self.db_status.setGeometry(l.x() + versatz, sy, int(self.db_rx - self.OX - l.x() - versatz), self.db_sh)
        self.db_fort.setVisible(laeuft)
        if laeuft:
            gesamt = max(1.0, self.hub.db_test_gesamt)
            self.db_fort.setzen((clock.jetzt() - self.hub.db_test_start) / gesamt, self.hub.db_test_marken, gesamt,
                                self.hub.db_test_system)
            if not self.db_test_uhr.isActive():
                self.db_test_uhr.start()
        else:
            self.db_test_uhr.stop()

    def _akt_bild(self) -> None:
        self.db_bild.belegen(self.db_belegt(), hubkeys.von_gta())
        self.db_bild.zeigen(self.db_hk())

    def db_hinweis(self, g, f_akt, n: int) -> str:
        """Was ansteht – grau in der Statuszeile, wenn gerade keine Meldung da ist."""
        if self.db_fest_fkt():
            return ""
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
            return ue("{1}: ＋ Schritt hängt hinten einen an", self.db_name(g[1]))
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
        return (ue("Klick auf einen Schritt ändert ihn") if self.db_makros else
                ue("Klick auf einen Schritt ändert ihn, das Kästchen davor merkt ihn zum Senden vor"))
