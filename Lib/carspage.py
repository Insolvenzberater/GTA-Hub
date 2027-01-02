"""Seite „Autos“: die eingelesenen Garagen, deine Autos nach Klasse mit Werten zum Sortieren und alle Fahrzeuge in GTA. Ein Auto anfordern
geht per Doppelklick. Gescannt und bestellt wird in Module/cars.py."""
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QStyledItemDelegate

from Module import arenagrind, cars, cashflow, crew, gtastart, gtawindow, vehicles

from . import ini, language, layout, winapi
from .cards import Knopf, ReiterFeld, SuchFeld
from .carpanel import AutoFeld
from .language import ue
from .layout import AKZENT, GAP, je, Seite
from .ui import A, Balken, F, Feld, Liste, schrift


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


class AutosSeite(Seite):
    """Garagen, eigene Autos und alle Fahrzeuge mit ihren Werten; oben das angeklickte mit Bild"""

    def __init__(self, f):
        super().__init__(f)
        s, self.f, self.hub = self, f, f.hub
        s.titel(ue("Autos"), akzent=AKZENT["autos"])
        # 1.6.5 (Wunsch 29.12.): oben das angeklickte Auto mit Bild; scannen beim Reiter Garagen, Mechaniker in einem eigenen Fenster
        y, ph, kw = je(74, 110, 118), je(152, 188, 212), je(146, 210)
        self.au_feld = AutoFeld(s, layout.CX - s.OX, y, layout.GW, ph, je(190, 330, 380), kw + je(14, 24), layout.GROESSE != "klein")
        kx, kh = layout.CX + layout.GW - kw - je(14, 24), je(42, 52)
        ky = y + (ph - kh) // 2
        self.au_hol = s.knopf(kx, ky, kw, ue("🚗  Anfordern"), F.BG2, F.AUS, kh, je(10, 11))
        self.au_hol.geklickt.connect(self.autos_anfordern_klick)
        self.au_hol.setToolTip(ue("Oder Doppelklick in der Liste"))
        self.au_status = s.text(kx, ky + kh + 8, kw, 18, "", groesse=je(8, 9), gewicht=700, fg=F.ORANGE, ausrichtung="mitte",
                                mitte=True, kuerzen=True)
        y += ph + je(10, 16)
        # 1.2.6 (Wunsch 24.12.): ein Feld mit Reitern statt zweier Umschalter – alles darunter gehört zusammen
        th, IP = je(30, 38), je(10, 14)
        self.au_reiter = ReiterFeld(s, layout.CX - s.OX, y, layout.GW, layout.HOEHE - je(34, 46) - y, [
            ("garagen", ue("Garagen")), ("meine", ue("Meine Autos")), ("alle", ue("Alle Fahrzeuge"))], th, je(9, 10.5))
        self.au_reiter.gewaehlt.connect(self.au_ansicht_setzen)
        # 1.2.9 (Wunsch 24.12.): ein Suchfeld für alle drei Reiter
        sb, sh = je(168, 270), th - je(6, 8)
        self.au_suche = SuchFeld(s, layout.CX + layout.GW - sb - s.OX, y, sb, sh, je(ue("Auto suchen …"), ue("Auto, Marke oder Garage suchen …")),
                                 je(9, 10))
        self.au_suche.textChanged.connect(self._au_suche_neu)
        self.au_suche.returnPressed.connect(self.au_ersten_waehlen)
        self.au_gesucht, self.au_offen = "", None
        y += th + je(8, 12)
        IX, IW = layout.CX + IP, layout.GW - 2 * IP
        # Feste Liste (Wunsch 13.12.), seit 1.2.10 eine für alle Garagen wie in GTA (Wunsch 24.12.: Spezialgaragen sind nur
        # für das Skript etwas Eigenes) – einmal aufgebaut, beim Scannen werden nur die Felder gefüllt
        sw, sh = je(150, 200), je(26, 32)
        self.au_scan = s.knopf(IX + IW - sw, y - 2, sw, ue("🔍  Garagen scannen"), F.BTN_NORM, F.TEXT, sh, je(9, 9.5))
        self.au_scan.geklickt.connect(self.autos_scan_klick)
        self.au_scan.setToolTip(ue("Geht nur draußen: vorher Garage, Unternehmen oder Villa verlassen"))
        self.au_stand = s.text(IX, y - 2, IW - sw - 12, sh, "", groesse=je(8.5, 9), fg=F.GEDIMMT, mitte=True, kuerzen=True)
        ly = y + 18
        lh = layout.HOEHE - je(34, 46) - IP - ly
        gy = y + sh + je(4, 6)                           # hier steht der Knopf darüber, die Tabellen nebenan fangen höher an
        bb, bg = je(90, 260), je(130, 320)
        self.au_baum = Liste(s, IX - s.OX, gy, IW, lh - (gy - ly), [ue("Garage / Etage / Platz"), ue("Belegt"), ue("Gescannt")],
                             [IW - bb - bg, bb, bg - 16])
        self.au_baum.setRootIsDecorated(True)
        self.au_baum.setFont(schrift(je(9, 10)))
        self.au_baum.itemDoubleClicked.connect(lambda *_: self.autos_anfordern_klick())
        self.au_baum.itemSelectionChanged.connect(self.f.aktualisieren)
        self.au_baum_stand = self.au_bau = None
        self.au_felder = {}
        self.au_leer = s.text(IX, ly + je(60, 90), IW, None, "", groesse=je(10, 11), fg=F.GEDIMMT, ausrichtung="mitte")
        self._autos_klassen(s, IX, IW, y, ly, lh, (self.au_scan, self.au_stand, self.au_baum))
        self.au_leer.raise_()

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
                       z=je(106, 114, 118))
        frei = rest - sum(breiten.get(k, 0) for k in self.au_spalten)
        breiten["n"] = frei if layout.GROESSE == "klein" else int(frei * je(0.5, 0.64, 0.5))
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
        self.au_tabelle.setExpandsOnDoubleClick(False)   # Doppelklick fordert an
        self.au_tabelle.itemSelectionChanged.connect(self._au_auto_gewaehlt)
        self.au_tabelle.itemDoubleClicked.connect(lambda *_: self.autos_anfordern_klick())
        self.au_teile = {"garagen": garagen_teile,
                         "klassen": (l1, self.au_titel, quelle, self.au_klassen, self.au_tabelle)}
        self.au_sort, self.au_sort_um, self.au_klasse = "v", False, None
        self.au_nur_meine = True
        self.au_klassen_stand = None
        self.au_sicht = ""
        k = ini.lesen(language.INI, "Autos", "Ansicht", "")
        if k == "klassen":                               # bis 1.2.5 waren es zwei Umschalter
            k = "alle" if ini.lesen(language.INI, "Autos", "KlassenAlle", "0") == "1" else "meine"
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
            ini.schreiben(language.INI, "Autos", "Ansicht", k)
            self.f.aktualisieren()

    def _au_suche_neu(self, text: str) -> None:
        text = text.strip() if vehicles.sucht(text) else ""
        if text == self.au_gesucht:
            return
        if text and not self.au_gesucht:
            self.au_klasse = None                        # neue Suche: erst in allen Klassen
        self.au_gesucht = text
        self.f.aktualisieren()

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
            ganz = not suche or vehicles.passt(suche, kopf.text(0).strip().split(" ", 1)[-1])
            offen = 0
            for et, items, namen in [(None, plaetze, g.get("plaetze") or g.get("autos", []))] + [
                    (et, items, (e.get("plaetze") or e["autos"])) for (et, items), e in zip(etagen, g.get("etagen", []))]:
                hier = 0
                for i, it in enumerate(items):
                    a = namen[i] if i < len(namen) else ""
                    ja = bool(suche and a) and vehicles.passt(suche, *vehicles.auto_texte(a, vehicles.finde(a)))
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
        self.f.aktualisieren()

    def _au_klasse_gewaehlt(self) -> None:
        it = self.au_klassen.currentItem()
        if it and it.isSelected():
            self.au_klasse = it.data(0, Qt.ItemDataRole.UserRole)
            self.f.aktualisieren()

    def _au_auto_gewaehlt(self) -> None:
        """Mehrere vom selben Modell: darunter klappt auf, wo jedes steht. Das erste ist gewählt, bis man ein anderes anklickt."""
        it = self.au_tabelle.currentItem()
        oben = it and it.isSelected() and (it.parent() or it)
        if oben and not oben.isExpanded():
            for i in range(self.au_tabelle.topLevelItemCount()):
                self.au_tabelle.topLevelItem(i).setExpanded(False)
            if oben.childCount():
                oben.setExpanded(True)
                self.au_tabelle.scrollToItem(oben.child(oben.childCount() - 1))
                self.au_tabelle.scrollToItem(it)
        self.f.aktualisieren()

    def au_klassen_fuellen(self) -> None:
        """Klassen links, Autos rechts – neu nur, wenn sich Autos, Klasse oder Sortierung geändert haben."""
        ab = cars.laden()
        stand = (cars.konto(), ab.get("zeit"), tuple(g.get("gescannt") for g in ab.get("garagen", [])),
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
            zahl = vehicles.zaehlen(ab, self.au_nur_meine, self.au_gesucht)
            if self.au_klasse not in [k for k, _ in zahl]:
                self.au_klasse = None
            self.au_klassen.blockSignals(True)
            self.au_klassen.clear()
            for k, n in [(None, sum(n for _, n in zahl))] + zahl:
                it = QTreeWidgetItem([ue("Alle Klassen") if k is None else vehicles.klasse(k), str(n)])
                it.setData(0, rolle, k)
                it.setTextAlignment(1, rechts)
                it.setForeground(1, grau)
                self.au_klassen.addTopLevelItem(it)
                if k == self.au_klasse:
                    self.au_klassen.setCurrentItem(it)
            self.au_klassen.blockSignals(False)
        self.au_klassen_stand = stand[:5] + (self.au_klasse,) + stand[6:]
        def kennung(it):                                 # Modell und, bei mehreren, welches davon
            oben = it.parent() or it
            return oben.text(0), it.data(0, rolle) if it.parent() else None
        gewaehlt = self.au_tabelle.currentItem()
        gewaehlt = kennung(gewaehlt) if gewaehlt and gewaehlt.isSelected() else None
        koepfe = {"n": ue("Auto"), "ort": ue("Steht in"), "z": ue("Zu haben"), **{k: ue(v[0]) for k, v in vehicles.WERTE.items()}}
        self.au_tabelle.setHeaderLabels([koepfe[k] + ("" if k != self.au_sort else "  ▲" if self.au_sort_um else "  ▼")
                                         for k in self.au_spalten])
        zeilen = vehicles.sortiert(vehicles.zeilen(ab, self.au_nur_meine, self.au_klasse, self.au_gesucht), self.au_sort, self.au_sort_um)
        werte = [z["e"][self.au_sort] for z in zeilen if z["e"] and self.au_sort in vehicles.WERTE and self.au_sort in z["e"]]
        lo, hi = (min(werte), max(werte)) if werte else (0, 0)
        self.au_tabelle.blockSignals(True)
        self.au_tabelle.setUpdatesEnabled(False)
        self.au_tabelle.clear()
        items, wahl = [], None
        for z in zeilen:
            e, orte = z["e"], z["orte"]
            it = QTreeWidgetItem([{"n": z["name"] + (f"  ×{len(orte)}" if len(orte) > 1 else ""),
                                   "ort": orte[0][1] if orte else "", "z": vehicles.zu_haben(e)}.get(
                                       k) if k in ("n", "ort", "z") else vehicles.text(e, k) for k in self.au_spalten])
            it.setData(0, rolle, orte[0][0] if orte else None)
            it.setData(1, rolle, e["n"] if e else None)       # für das Feld oben
            it.setData(2, rolle, [o[1] for o in orte])
            tipp = "\n".join([" · ".join(x for x in ((e or {}).get("h"), vehicles.klasse(e["k"] if e else "")) if x)]
                             + ([" · ".join(f"{ue(vehicles.WERTE[k][0])} {vehicles.text(e, k)}" for k in "rb")]
                                if e and "r" not in self.au_spalten else [])       # kleines Fenster: ohne eigene Spalte
                             + [x for x in (vehicles.zu_haben_text(e),) if x]
                             + ([ue("{1} mit HSW-Umbau, {2} ohne", vehicles.text(e, "v").replace(" HSW", ""), vehicles.text(e, "o"))]
                                if vehicles.hsw(e) else [])
                             + ([ue("≈ hat noch niemand gemessen: geschätzt aus den Fahrwerten im Spiel")] if e and e.get("~") else [])
                             + [o[1] for o in orte])
            for i, k in enumerate(self.au_spalten):
                it.setToolTip(i, tipp)
                if k == "z":
                    it.setForeground(i, status.get((e or {}).get("z"), grau))
                    continue
                it.setForeground(i, (hell if self.au_nur_meine else gruen if orte else hell) if k == "n" else
                                 hell if k == self.au_sort and it.text(i) != "–" else grau)
                if k == self.au_sort and e and k in e and k in vehicles.WERTE and k not in WertBalken.OHNE:
                    a = (e[k] - lo) / (hi - lo) if hi > lo else 1.0
                    it.setData(i, wert, 0.12 + 0.88 * (a if vehicles.WERTE[k][1] else 1 - a))
            for stelle, ort in orte if len(orte) > 1 else ():
                platz = QTreeWidgetItem(it, [ort])       # 1.7.0: darunter jedes einzeln, zum Anfordern genau dieses
                platz.setData(0, rolle, stelle)
                platz.setData(1, rolle, it.data(1, rolle))
                platz.setData(2, rolle, [ort])
                platz.setForeground(0, grau)
            if gewaehlt is not None and it.text(0) == gewaehlt[0]:
                wahl = next((it.child(i) for i in range(it.childCount()) if it.child(i).data(0, rolle) == gewaehlt[1]), it)
            items.append(it)
        self.au_tabelle.addTopLevelItems(items)
        for it in items:
            for i in range(it.childCount()):
                it.child(i).setFirstColumnSpanned(True)
        if wahl:
            self.au_tabelle.setCurrentItem(wahl)
            (wahl.parent() or wahl).setExpanded(True)
        else:
            self.au_tabelle.scrollToTop()
        self.au_tabelle.setUpdatesEnabled(True)
        self.au_tabelle.blockSignals(False)
        name = ue("Alle Klassen") if self.au_klasse is None else vehicles.klasse(self.au_klasse)
        self.au_titel.setzen(name.upper() if zeilen or self.au_gesucht else ue("Noch keine Autos – erst im Reiter „Garagen“ scannen"))

    def au_baum_fuellen(self) -> None:
        """Feste Garagen-Liste: wird nur aufgebaut, wenn sich der Plan ändert (Anzahl Garagen, Spezialgaragen,
        Plätze) – sonst werden nur die Felder neu beschriftet."""
        ab = cars.laden()
        gar = ab.get("garagen", [])
        spez = ab.get("spezial", {})
        bau = (cars.konto(), ab.get("anzahl", 0), ab.get("plaetze"),
               tuple(sorted((k, tuple(v.get("etagen", []))) for k, v in spez.items())),
               tuple(cars.plaetze(ab, g["nr"]) for g in gar),
               tuple(tuple(cars.plaetze(ab, g["nr"], i + 1) for i in range(len(g.get("etagen", [])))) for g in gar))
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
                    n = max(cars.plaetze(ab, nr, i), len(e.get("plaetze") or e["autos"]))
                    etagen.append((et, [feld(et, None) for _ in range(n)]))
                    et.setExpanded(f"g{nr}e{i}" in offen)
                self.au_felder[nr] = (kopf, [], etagen)
            else:
                kopf = feld(None, f"g{nr}")
                n = max(cars.plaetze(ab, nr), len(g.get("plaetze") or g.get("autos", [])))
                self.au_felder[nr] = (kopf, [feld(kopf, None) for _ in range(n)], [])
            kopf.setExpanded(f"g{nr}" in offen)

    def _au_eintragen(self, ab: dict) -> None:
        from PySide6.QtGui import QBrush, QColor
        grau, gruen, text = (QBrush(QColor("#" + c)) for c in (F.AUS, F.GRUEN, F.TEXT))
        heute = cars.zeit_text()[:10]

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
            gesamt = sum(cars.plaetze(ab, nr, i + 1) for i in range(len(etagen))) if spez else cars.plaetze(ab, nr)
            belegt = cars.anzahl_autos(g)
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
                n = cars.plaetze(ab, nr, i)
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

    def au_gezeigt(self) -> tuple:
        """(Eintrag, Name, wo es steht) des angeklickten Autos für das Feld oben – auch, wenn man es nicht hat."""
        if self.au_sicht == "klassen":
            it = self.au_tabelle.currentItem()
            if not it or not it.isSelected():
                return None, "", ""
            n = it.data(1, Qt.ItemDataRole.UserRole)
            orte = it.data(2, Qt.ItemDataRole.UserRole) or []
            e = next((x for x in vehicles.alle() if x["n"] == n), None)
            return e, (it.parent() or it).text(0), orte[0] + (ue("  +{1} weitere", len(orte) - 1) if len(orte) > 1 else "") if orte else ""
        d = self.au_gewaehlt()
        for x in vehicles.meine(cars.laden()) if d else ():
            for stelle, text in x["orte"]:
                if tuple(stelle) == d:
                    return x["e"], vehicles.name(x["e"]) if x["e"] else x["name"], text
        return None, "", ""

    def akt(self) -> None:
        if self.au_sicht == "klassen":
            self.au_klassen_fuellen()
        else:
            self.au_baum_fuellen()
        nichts = self.au_gesucht and not (self.au_tabelle.topLevelItemCount() if self.au_sicht == "klassen"
                                          else self.au_garagen_treffer)
        self.au_leer.setzen(ue("Nichts gefunden zu „{1}“", self.au_gesucht) if nichts else "")
        self.au_leer.setVisible(bool(nichts))
        frei = not cars.laeuft
        self.au_feld.setzen_auto(*self.au_gezeigt())
        scan = cars.laeuft == "scan"
        self.au_scan.farbe(F.TEXT if frei or scan else F.AUS, F.BTN_STOPP if scan else F.BTN_NORM if frei else F.BG2)
        self.au_scan.setzen(ue("■  Abbrechen") if scan else ue("🔍  Garagen scannen"))
        hol = cars.laeuft == "anfordern"
        geht = frei and self.au_gewaehlt() is not None
        self.au_hol.farbe(F.WEISS if geht or hol else F.AUS, F.BTN_STOPP if hol else F.BTN_START if geht else F.BG2)
        self.au_hol.setzen(ue("■  Abbrechen") if hol else ue("🚗  Anfordern"))
        self.au_status.setzen(cars.fortschritt or (ue("Scannt") if scan else ue("Fordert an")) + " …" if cars.laeuft else "")
        self.au_status.setToolTip(cars.fortschritt)     # lange Garagennamen passen nicht ganz hin

    def _autos_skript_laeuft(self) -> bool:
        if cashflow.sequenz_aktiv or arenagrind.laeuft() or gtastart.laeuft or gtawindow.laeuft or crew.laeuft \
                or crew.commend_laeuft:
            self.hub.info(ue("Geht nicht, solange ein Skript Tasten schickt"), 3000)
            return True
        if not winapi.gta_fenster():
            self.hub.info(ue("GTA läuft nicht"), 3000)
            return True
        return False

    def autos_scan_klick(self) -> None:
        if cars.laeuft == "scan":
            cars.abbrechen()
            return
        if cars.laeuft or self._autos_skript_laeuft() or not self.hub.text_da():
            return
        cars.scannen()
        self.hub.autos_karte(False)
        self.f.aktualisieren()

    def autos_anfordern_klick(self) -> None:
        if cars.laeuft == "anfordern":
            cars.abbrechen()
            return
        g = self.au_gewaehlt()
        if cars.laeuft or g is None:
            if g is None and not cars.laeuft:
                it = self.au_tabelle.currentItem() if self.au_sicht == "klassen" else None
                self.hub.info(ue("Das Auto steht in keiner deiner Garagen") if it and it.isSelected() else
                              ue("Erst ein Auto in der Liste wählen"), 2500)
            return
        if self._autos_skript_laeuft() or not self.hub.text_da():
            return
        cars.anfordern(*g)
        self.hub.autos_karte(True)
        self.f.aktualisieren()

    def _autos_weiter(self, alt: "HubFenster") -> None:
        """Suche, Klasse, Sortierung, aufgeklappte Garagen und das angeklickte Auto übernehmen."""
        def alle(baum):
            stapel = [baum.topLevelItem(i) for i in range(baum.topLevelItemCount())]
            while stapel:
                it = stapel.pop()
                yield it
                stapel += [it.child(i) for i in range(it.childCount())]

        def kennung(it):
            return tuple(repr(it.data(i, Qt.ItemDataRole.UserRole)) for i in (0, 1))
        self.au_ansicht_setzen(alt.au_reiter.wahl, merken=False)
        self.au_klasse, self.au_sort, self.au_sort_um = alt.au_klasse, alt.au_sort, alt.au_sort_um
        self.au_suche.setText(alt.au_suche.text())
        self.au_klasse = alt.au_klasse                       # eine neue Suche beginnt sonst in allen Klassen
        self.akt()
        for neu, war in ((self.au_baum, alt.au_baum), (self.au_tabelle, alt.au_tabelle)):
            offen = {kennung(it) for it in alle(war) if it.isExpanded()}
            wahl = war.currentItem()
            wahl = kennung(wahl) if wahl and wahl.isSelected() else None
            for it in alle(neu):
                k = kennung(it)
                if k in offen:
                    it.setExpanded(True)
                if k == wahl:
                    neu.setCurrentItem(it)
        self.akt()
