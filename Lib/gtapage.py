"""Seite „GTA-Hotkeys und Grafik“ (Wunsch 25.12.): Tasten, Menü-Einstellungen und Grafik von GTA im Hub ändern.
1.4.1 (Wunsch 26.12.): links die Bereiche, rechts eine sortierte Liste wie im GTA-Menü, jede Zeile mit ihrem Regler, Schalter
oder ihren Tasten. 29.12.: Alles ist erst ein Entwurf, in GTAs Dateien kommt es mit „Speichern“ (oder mit „Verwerfen“ gar nicht).
Eingewöhntes wird dabei einmal aufgezählt; der alte Wert bleibt markiert (↺ holt ihn zurück). 1.6.10: Aktion und Taste anklicken, in
beliebiger Reihenfolge. Nach einem Klick auf die Tastatur steht oben in der Liste, was auf der Taste liegt."""
import os
import subprocess

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QWidget

from Module import gtasettings, gtagraphics, gtakeys as gt, accounts
from . import gta, hubkeys, ini, paths
from .gtaoptions import GruppenWahl, OptionenListe
from .gtakeyboard import BREIT, TASTEN_BREIT, Tastatur, grund, hoch
from .cards import ReiterFeld, SuchFeld
from .language import ue
from .log import protokoll
from .startparts import Klein
from .ui import F, auswahl

SORTE = {"tasten": "tasten", "menue": "werte", "grafik": "grafik"}     # Reiter -> Art im Verlauf (Rückgängig)
AUFLOESUNG = ("video", "Aufloesung")                       # Breite und Höhe sind im Hub eine Einstellung
B, H, HZ, MODUS = (("video", n) for n in ("ScreenWidth", "ScreenHeight", "RefreshRate", "Windowed"))
vorher: dict = {}                                          # (Reiter, Schlüssel) -> Wert vor der ersten Änderung (bis der Hub endet)


def _kurz(w: str) -> str:
    return w.rstrip("0").rstrip(".") if "." in w else w


class GtaSeite(QObject):
    gewechselt = Signal(str)                               # Reiter gewählt (auch die eigenen)

    def __init__(self, fenster, s, x, y, w, unten, je, mehr=()):
        """x/y/w/unten in Fenster-Koordinaten (s rechnet um), je(klein, sonst) = Layout-Wert.
        mehr = [(Kennung, Text)]: weitere Reiter im selben Feld (1.4.10), ihren Inhalt macht die Seite Einstellungen."""
        super().__init__(fenster)
        self.f, self.s, self.je, self.klein = fenster, s, je, je(True, False)
        o = s.OX
        th, ip = je(30, 38), je(10, 16)
        self.reiter = ReiterFeld(s, x - o, y, w, unten - y, [("tasten", ue("Tastenbelegung")), ("menue", je(ue("Maus und Menü"), ue("Maus, Kamera, Ton"))),
                                                             ("grafik", ue("Grafik")), *mehr], th, je(9, 10.5))
        self.fremde, self.fremd, self.voll = {k for k, _ in mehr}, "", unten - y
        self.reiter.gewaehlt.connect(self.reiter_setzen)
        sb = je(150, 270)
        sx, sy = (x + ip, y + th + 10) if self.klein else (x + w - sb, y)      # klein: über den Bereichen, oben ist es voll
        self.suche = SuchFeld(s, sx - o, sy, je(140, sb), th - je(4, 8), je(ue("Suchen …"), ue("Einstellung oder Taste suchen …")), je(9, 10))
        self.suche.textChanged.connect(lambda *_: self._gesucht())
        mx = x + int(self.reiter.breit) + 10
        lage = (x + w - 230, 18, 230, 22) if self.klein else (mx, y, x + w - sb - 12 - mx, th - 2)
        self.status = s.text(*lage, "", groesse=je(8, 9), gewicht=600, fg=F.GEDIMMT, ausrichtung="rechts",
                             mitte=True, kuerzen=True)
        # --- oben rechts: erst hiermit kommt etwas in GTAs Dateien
        self.rechts, bh = x + w - o, je(26, 32)
        self.k_sichern = Klein(s, 0, y - bh - je(6, 10), bh, ue("Speichern"), gr=je(8.5, 10))
        self.k_sichern.geklickt.connect(self.speichern)
        self.k_verwerfen = Klein(s, 0, y - bh - je(6, 10), bh, ue("Verwerfen"), gr=je(8.5, 10))
        self.k_verwerfen.setToolTip(ue("Alles wieder so, wie es in GTA steht"))
        self.k_verwerfen.geklickt.connect(self.verwerfen)
        self.entwurf = {"tasten": {}, "werte": {}, "grafik": {}}
        self.basis_bel, self.basis_werte = {}, {}
        ix, iw = x + ip, w - 2 * ip
        y += th + je(10, 16)
        # --- 1.6.10 wie die Hotkeys-Seite: links die Bereiche, rechts oben die Tastatur (nur Hotkeys), darunter die Liste.
        # Im kleinen Fenster ist rechts zu wenig Platz: Tastatur unten über die ganze Breite
        kw, kn, luft, kp = je(140, 210), je(26, 30), je(10, 22), je(8, 14)
        tx, breit = ix + kw + luft, TASTEN_BREIT if self.klein else BREIT
        bx, bb = (ix, iw) if self.klein else (tx, ix + iw - tx)
        t = min((bb - 2 * kp) / breit, 27 if self.klein else (unten - y) * 0.05)
        kb, kh = int(t * breit), int(t * hoch(not self.klein))
        by = unten - ip + 4 - kh - 2 * kp if self.klein else y
        self.grund = grund(s, bx - o, by, bb, kh + 2 * kp)
        self.tastatur = Tastatur(s, bx - o + (bb - kb) // 2, by + kp, kb, kh, maus_daneben=not self.klein)
        self.tastatur.geklickt.connect(self.taste_ansehen)
        self.tastatur.gewaehlt.connect(self.taste_gewaehlt)
        self.tastatur.gezeigt.connect(self._zeigen)
        self.tastatur.aufnahme.connect(lambda an: self._aufnahme(an))
        self.tastatur.umgestellt.connect(lambda: self.fuellen())
        iy = by - 22 if self.klein else by + kh + 2 * kp + 6
        self.info = s.text(bx + 2, iy, bb - 4, je(20, 24), "", groesse=je(8.5, 10), fg=F.GEDIMMT, mitte=True, kuerzen=True)
        # --- links die Bereiche, rechts die Liste
        self.anfang = {True: y if self.klein else iy + 28, False: y}      # der Liste, mit und ohne Tastatur
        self.enden = {True: by - 26 if self.klein else unten - ip, False: unten - ip}
        self.kn, self.y0 = kn, y + je(th + 4, 0)
        self.strich = QWidget(s)
        self.strich.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.strich.setStyleSheet("background: rgba(255, 255, 255, 38);")
        self.strich.setGeometry(int(tx - o - luft / 2), int(y), 1, 10)
        self.gruppen = GruppenWahl(s, ix - o, self.y0, kw, self.enden[True] - self.y0 - kn - 8, je(26, 34), je(9, 10.5))
        self.gruppen.gewaehlt.connect(self.gruppe_setzen)
        bw = (kw - 6) // 2
        self.k_zurueck = s.knopf(ix, 0, je(bw, bw), je("↺", ue("Rückgängig")), F.BG2, F.AUS, kn, 9)
        self.k_zurueck.setToolTip(ue("Letzte Änderung rückgängig machen"))
        self.k_zurueck.geklickt.connect(self.rueckgaengig)
        self.k_standard = s.knopf(ix + bw + 6, 0, kw - bw - 6, je("Standard", ue("GTA-Standard")), F.BG2, F.TEXT, kn, je(8, 8.5))
        self.k_standard.setToolTip(ue("Alle Hotkeys auf GTAs Standard zurücksetzen, gilt erst mit „Speichern“"))
        self.k_standard.geklickt.connect(self.alles_standard)
        self.k_datei = s.knopf(ix + bw + 6, 0, kw - bw - 6, je(ue("Datei"), ue("Datei zeigen")), F.BG2, F.TEXT, kn, 9)
        self.k_datei.setToolTip(gtasettings.DATEI)
        self.k_datei.geklickt.connect(lambda: subprocess.Popen(["explorer.exe", "/select,", gtasettings.DATEI]))
        self.tw = ix + iw - tx + je(4, 8)
        self.liste = OptionenListe(s, tx - o, y, self.tw, 100, je(38, 46), je(232, 440), je(78, 104), je(9, 10), self.klein)
        self.liste.neu.connect(self.wert_setzen)
        self.liste.taste.connect(self.platz_waehlen)
        self.liste.weg.connect(self.taste_weg)
        self.liste.zurueck.connect(self.zeile_zurueck)
        self.liste.gewaehlt.connect(lambda a: self.platz_waehlen(a, 0))
        self.leer = s.text(tx, y + 20, self.tw - 20, 24, ue("Nichts gefunden"), groesse=10, fg=F.GEDIMMT, mitte=True)
        self.leer.setVisible(False)
        self.art, self.gruppe, self.aktion, self.platz, self.nur_taste = "", {}, "", None, ""
        self.absicht = set()                               # Aktionen, die man selbst auf F13 bis F24 gelegt hat
        self.bel, self.werte, self.hub, self.stand, self.verlauf, self.auswahlen = {}, {}, {}, None, [], {}
        k = ini.lesen(paths.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", "")
        self.reiter_setzen(k if k in self.reiter.felder else "tasten", merken=False)

    # --- Reiter und Bereiche ----------------------------------------------------------------------------------------------
    def reiter_setzen(self, k: str, merken: bool = True) -> None:
        self.reiter.setzen(k)
        self.tastatur.aufnehmen(False)
        war, self.fremd = self.fremd, k if k in self.fremde else ""
        for w in (self.gruppen, self.liste, self.suche, self.status, self.k_zurueck, self.k_sichern, self.strich):
            w.setVisible(not self.fremd)
        if self.fremd:
            for w in (self.grund, self.tastatur, self.info, self.k_standard, self.k_datei, self.leer, self.k_verwerfen):
                w.hide()
            if merken:
                ini.schreiben(paths.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", k)
            self.gewechselt.emit(k)
            return
        self.reiter.resize(self.reiter.width(), self.voll)
        gleich = k == self.art and not war
        self.art, self.nur_taste = k, self.nur_taste if gleich else ""
        self.gewechselt.emit(k)                          # zeichnet die Seite neu -> art muss schon stimmen
        if gleich:
            return
        t = k == "tasten"
        for w in (self.grund, self.tastatur, self.info, self.k_standard):
            w.setVisible(t)
        self.k_datei.setVisible(k == "grafik")
        ende, je = self.enden[t], self.je
        for b in (self.k_zurueck, self.k_standard, self.k_datei):
            b.move(b.x(), ende - self.kn)
        self.gruppen.resize(self.gruppen.width(), ende - self.y0 - self.kn - 8)
        oben = self.anfang[t]
        self.liste.setGeometry(self.liste.x(), int(oben), int(self.tw), int(ende - oben))
        self.leer.move(self.leer.x(), int(oben + 20))
        self.strich.resize(1, int(ende - self.strich.y()))
        self.liste.hoch, self.liste.spalten = (je(32, 36), je(1, 2)) if t else (je(38, 46), 1)
        self.stand = None
        if merken:
            ini.schreiben(paths.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", k)
            self.aktualisieren()
            self.liste.verticalScrollBar().setValue(0)

    def _gruppen_liste(self) -> list:
        l = {"tasten": gt.GRUPPEN, "menue": gt.WERT_GRUPPEN, "grafik": gtagraphics.GRUPPEN}[self.art]
        da = {gtagraphics.gruppe_von(e.bereich, e.name) for e in gtasettings.eintraege} if self.art == "grafik" else None
        return [(g[0], gt._de(g[1:])) for g in l if da is None or g[0] in da]

    def gruppe_setzen(self, g: str) -> None:
        self.gruppe[self.art] = g
        self.tastatur.aufnehmen(False)
        self.suche.blockSignals(True)
        self.suche.clear()
        self.suche.blockSignals(False)
        self.fuellen(oben=True)

    def _gesucht(self) -> None:
        self.fuellen(oben=True)

    # --- Zeilen -----------------------------------------------------------------------------------------------------------
    def _abschnitte(self) -> list:
        """[(Bereich, Überschrift, [Schlüssel])] des Reiters in der Reihenfolge der Liste"""
        namen = dict(self._gruppen_liste())
        if self.art == "tasten":
            return [(g, namen[g], [a for a, d in gt.AKTION.items() if d["g"] == g]) for g in namen]
        if self.art == "menue":
            return [(g, kopf, [n for n in l if n in self.werte]) for g in namen for kopf, l in gt.abschnitte(g)]
        je = {g: [] for g in namen}
        for e in gtasettings.eintraege:
            if e.bereich and e.name not in ("version", "ScreenHeight"):
                k = AUFLOESUNG if (e.bereich, e.name) == B else (e.bereich, e.name)
                je[gtagraphics.gruppe_von(e.bereich, e.name)].append(k)
        oben = ("Aufloesung", "Windowed", "RefreshRate", "FrameLimit", "VSync", "ReflexMode", "OutputIndex", "AdapterIndex",
                "AspectRatio", "PauseOnFocusLoss")
        rang = {n: i for i, n in enumerate(dict.fromkeys((*oben, *gtagraphics._N)))}
        for l in je.values():
            l.sort(key=lambda k: rang.get(k[1], 999))
        return [(g, namen[g], l) for g, l in je.items()]

    def _name(self, k) -> str:
        return (gt.text(k) if self.art == "tasten" else gt.wert_name(k) if self.art == "menue" else
                ue("Auflösung") if k == AUFLOESUNG else gtagraphics.text(k[1]))

    def fuellen(self, oben: bool = False) -> None:
        such, gruppen = self.suche.text().strip().lower(), self._gruppen_liste()
        g = self.gruppe.get(self.art) or gruppen[0][0] if gruppen else ""
        alle, zeilen = self._abschnitte(), []
        t = self.nur_taste
        darauf = gt.auf_taste(self.bel, t) if t else []
        if such:
            if self.art == "tasten":
                genau = {a for a, ts in self.bel.items() if such in [gt.taste_text(t).lower() for t in ts]}
                nur = len(such) == 1 or genau and such[0] == "f" and such[1:].isdigit()
                alle = [(b, kopf, [a for a in l if a in genau or not nur and such in f"{self._name(a)} {a}".lower()]) for b, kopf, l in alle]
            else:
                alle = [(b, kopf, [k for k in l if such in f"{self._name(k)} {k[1] if isinstance(k, tuple) else ''} {kopf}".lower()])
                        for b, kopf, l in alle]
        else:
            alle = [x for x in alle if x[0] == g]
        if t in self.hub:
            zeilen.append({"art": "kopf", "name": ue("Hub: {1}", self.hub[t])})
        if darauf:
            zeilen += [{"art": "kopf", "name": ue("Liegt auf {1}", gt.taste_text(t))}] + [self._zeile(a) for a in darauf]
        for _, kopf, l in alle if t not in gt.FEST else ():
            l = [k for k in l if k not in darauf]
            if l:
                if t:                                      # jede Zeile hier ist ein Ziel für die gewählte Taste
                    zeilen.append({"art": "kopf", "name": ue("Auf {1} legen: {2}", gt.taste_text(t), kopf)})
                elif such or len(alle) > 1:
                    zeilen.append({"art": "kopf", "name": kopf})
                zeilen += [{**self._zeile(k), "legt": gt.taste_text(t)} if t else self._zeile(k) for k in l]
        self.gruppen.setzen(gruppen, "" if such else g)
        self.liste.setzen(zeilen, oben)
        self.leer.setVisible(not zeilen and bool(such or t))
        if t in gt.FEST and not zeilen:
            self.leer.setzen(gt._de(gt.FEST[t]))
        elif not zeilen:
            self.leer.setzen(ue("Nichts gefunden"))
        if self.art == "tasten":
            self._tastatur_malen()

    def _zeile(self, k) -> dict:
        return {"tasten": self._zeile_taste, "menue": self._zeile_wert, "grafik": self._zeile_grafik}[self.art](k)

    def _zeile_taste(self, a: str) -> dict:
        ts, std, felder, tipps = self.bel[a], gt.AKTION[a]["std"], [], {}
        for i, t in enumerate(ts[:2]):
            tot = t in gt.TOT
            felder.append((gt.taste_text(t), "hub" if t in self.hub else "tot" if tot else ""))
            tipps[f"platz{i}"] = (ue("Fängt der Hub ab: {1}", self.hub[t]) if t in self.hub else
                                  ue("{1} gibt es auf normalen Tastaturen nicht, dort stört die Aktion nie. Klicken: andere Taste wählen", gt.taste_text(t)) if tot else
                                  ue("Klicken: andere Taste wählen, Rechtsklick: entfernen"))
        tipps.setdefault("platz1", ue("Zweite Taste dazu"))
        nimmt = self.platz if self.tastatur.nimmt_auf and a == self.aktion else None
        return {"art": "taste", "k": a, "name": gt.text(a), "tasten": felder, "nimmt": nimmt, "gewaehlt": a == self.aktion, "tipps": tipps,
                "zurueck": ue("Zurück auf GTAs Standard: {1}", ", ".join(gt.taste_text(t) for t in std)) if ts != std else ""}

    def _zeile_wert(self, n: int) -> dict:
        w = self.werte[n]
        von, bis, namen = gt.stufen(n, w)
        z = {"k": n, "name": gt.wert_name(n), "wert": w, "tipp": gt.hilfe(n), "vorher": vorher.get(("menue", n))}
        art = gt.WERT[n][3]
        if art == "an":
            z["art"] = "an"
        elif namen or isinstance(art, int) and art < 0:    # Namen kennt nur GTAs Menü: dann wenigstens 1, 2, 3 statt ab 0
            z.update(art="wahl", namen=namen or [str(i + 1) for i in range(bis + 1)])
        else:
            z.update(art="regler", von=von, bis=bis, enden=gt.enden(n, von, bis), zeigen=str)
        return self._mit_vorher(z)

    def _zeile_grafik(self, k: tuple) -> dict:
        w = self._g(*k)
        z = {"k": k, "name": self._name(k), "tipp": gtagraphics.tipp(k[1]), "lang": "  ·  ".join(
            x for x in (gtagraphics.tipp(k[1]), ue("In GTAs Datei: {1}", k[1])) if x), "vorher": None}
        alt = vorher.get(("grafik", k))
        if k == AUFLOESUNG:
            jetzt, alle = self._aufloesung(), dict.fromkeys(f"{b} × {h}" for b, h, _ in gtagraphics.modi())
            for x in (jetzt, alt, "1024 × 768"):
                if x:
                    alle.setdefault(x)
            wahl = [(n, n) for n in sorted(alle, key=lambda n: [-int(q) for q in n.split(" × ")])]
            w = jetzt
            z["lang"] = ue("Alles, was deine Monitore können")
        elif k == HZ:
            if self._g(*MODUS) != "0":       # GTA nimmt die Bildrate nur bei echtem Vollbild
                return {**z, "art": "wahl", "fest": True, "text": w + " Hz", "namen": [w], "wert": 0, "tipp": ue("Nur bei Vollbild änderbar")}
            b, h = self._g(*B), self._g(*H)
            hz = {m[2] for m in gtagraphics.modi() if (str(m[0]), str(m[1])) == (b, h)} | {int(x) for x in (w, alt) if x and x.isdigit()}
            wahl = [(str(n), f"{n} Hz") for n in sorted(hz)]
        elif k[1] == "PauseOnFocusLoss":
            return {**z, "art": "wahl", "fest": True, "text": ue("Aus"), "namen": [""], "wert": 0}
        elif w in ("true", "false"):
            return self._mit_vorher({**z, "art": "an", "wert": int(w == "true"), "vorher": alt and int(alt == "true")})
        else:
            wahl = gtagraphics.wahl(k[1], w)
        if wahl:
            self.auswahlen[k] = werte = [x for x, _ in wahl]
            return self._mit_vorher({**z, "art": "wahl", "namen": [n for _, n in wahl], "wert": werte.index(w),
                                     "vorher": werte.index(alt) if alt in werte else None})
        try:
            float(w)
        except ValueError:
            return {**z, "art": "wahl", "fest": True, "text": w, "namen": [w], "wert": 0}
        b = gtagraphics.bereich(k[1], w)
        s, von = b[2], round(b[0] / b[2])
        prozent = s == 0.01 and b[1] == 1
        enden = ((ue("niedrig"), ue("hoch")) if gtagraphics.stufig(k[1], b) else ("0 %", "100 %") if prozent else (f"{b[0]:g}", f"{b[1]:g}"))
        zeigen = (lambda i: f"{i} %") if prozent else (lambda i: f"{round(i * s, 2):g}" if s < 1 else str(int(i * s)))
        return self._mit_vorher({**z, "art": "regler", "von": von, "bis": round(b[1] / s), "wert": round(float(w) / s), "enden": enden,
                                 "zeigen": zeigen, "vorher": round(float(alt) / s) if alt else None})

    def _mit_vorher(self, z: dict) -> dict:
        """↺ in der Zeile, solange der Wert ein anderer ist als vorher."""
        if z["vorher"] is not None and z["vorher"] != z["wert"]:
            z["zurueck"] = ue("Zurück auf {1}, so war es vorher", self._text(z, z["vorher"]))
        return z

    @staticmethod
    def _text(z: dict, v: int) -> str:
        return (ue("An") if v else ue("Aus")) if z["art"] == "an" else z["namen"][v] if z["art"] == "wahl" else z["zeigen"](v)

    def _g(self, *k) -> str:
        """Grafikwert, wie er mit den ungespeicherten Änderungen ist"""
        e = self.entwurf["grafik"]
        if k in (B, H) and AUFLOESUNG in e:
            return e[AUFLOESUNG].split(" × ")[k == H]
        return e.get(k) or gtasettings.wert(*k)

    def _aufloesung(self) -> str:
        return f"{self._g(*B)} × {self._g(*H)}"

    # --- Entwurf ----------------------------------------------------------------------------------------------------------
    def anzahl(self) -> int:
        return sum(len(d) for d in self.entwurf.values())

    def _grafik_basis(self, k: tuple) -> str:
        return " × ".join(gtasettings.wert(*q) for q in (B, H)) if k == AUFLOESUNG else gtasettings.wert(*k)

    def _entwerfen(self, art: str, neu: dict, basis) -> None:
        """Änderung vormerken; was wieder so ist wie in GTA, fällt raus."""
        for k, w in neu.items():
            if w == basis(k):
                self.entwurf[art].pop(k, None)
            else:
                self.entwurf[art][k] = w
        self.stand = None
        self.aktualisieren()

    def verwerfen(self) -> None:
        for d in self.entwurf.values():
            d.clear()
        self.verlauf.clear()
        self.absicht.clear()
        self.tastatur.aufnehmen(False)
        self.stand = None
        self.aktualisieren()

    def _heikel(self) -> list:
        """Eingewöhntes und Aktionen ohne normale Taste: das zählt „Speichern“ vorher einmal auf."""
        aus = []
        for a, ts in self.entwurf["tasten"].items():
            if all(t in gt.TOT for t in ts) and a not in self.absicht:
                aus.append(ue("„{1}“ hat keine normale Taste mehr", gt.text(a)))
        for n, v in self.entwurf["werte"].items():
            if n in gt.SENSIBEL:
                z = self._zeile_wert(n)
                aus.append(f"{z['name']}: {self._text(z, self.basis_werte[n])} → {self._text(z, v)}")
        for k, w in self.entwurf["grafik"].items():
            if k == AUFLOESUNG or k[1] in gtagraphics.SENSIBEL:
                z, alt = self._zeile_grafik(k), self._grafik_basis(k)
                aus.append(f"{z['name']}: {self._grafik_text(k, z, alt)} → {self._grafik_text(k, z, w)}")
        return aus

    def _grafik_text(self, k: tuple, z: dict, w: str) -> str:
        if z["art"] == "an":
            return ue("An") if w == "true" else ue("Aus")
        if z["art"] == "wahl":
            l = self.auswahlen.get(k, [])
            return z["namen"][l.index(w)] if w in l else w
        return _kurz(w)

    def speichern(self) -> None:
        """Alle drei Reiter auf einmal. Läuft GTA, kommt es an, sobald GTA zu ist (accounts bzw. gtastart)."""
        n, heikel = self.anzahl(), self._heikel()
        if not n:
            return
        self.tastatur.aufnehmen(False)
        if heikel:
            text = ue("Damit ändert sich auch etwas, woran du dich gewöhnt hast:") + "\n\n" + "\n".join("•  " + z for z in heikel[:8])
            if len(heikel) > 8:
                text += "\n" + ue("… und {1} weitere", len(heikel) - 8)
            if auswahl(self.f, ue("Änderungen speichern"), text, [ue("Speichern"), ue("Noch nicht")], vorwahl=0) != 0:
                return
        e = self.entwurf
        try:
            if e["tasten"] or e["werte"]:
                gt.merken(tasten=dict(e["tasten"]), werte=dict(e["werte"]))
                e["tasten"].clear()
                e["werte"].clear()
            if e["grafik"]:
                for k, w in e["grafik"].items():
                    for q, x in zip((B, H), w.split(" × ")) if k == AUFLOESUNG else ((k, w),):
                        gtasettings.setzen(*q, x)
                if gtasettings.geaendert:
                    gtasettings.speichern()
                e["grafik"].clear()
        except OSError as f:
            protokoll(f"GTA-Einstellungen: Speichern fehlgeschlagen ({f!r})")
            self.f.hub.info(ue("Speichern fehlgeschlagen: {1}", f.strerror or f), 6000)
        else:
            self.f.hub.info(ue("Gespeichert. In GTA gilt es, sobald du das Spiel neu startest") if gta.gta_da() else ue("Gespeichert"), 3500)
        self.stand = None
        self.aktualisieren()

    # --- Werte ändern -----------------------------------------------------------------------------------------------------
    def wert_setzen(self, k, v: int) -> None:
        """Vom Regler, Schalter oder der Auswahl"""
        z = self._zeile(k)
        if v == z["wert"]:
            return
        if self.art == "menue":
            self._werte(k, v)
        else:
            self._grafik(k, self._wert_text(k, z, v))

    def _wert_text(self, k: tuple, z: dict, v: int) -> str:
        if z["art"] == "an":
            return "true" if v else "false"
        if z["art"] == "wahl":
            return self.auswahlen[k][v]
        alt = self._g(*k)
        s = gtagraphics.bereich(k[1], alt)[2]
        return f"{v * s:.6f}" if "." in alt else str(int(v * s))

    def _werte(self, n: int, v: int, merken: bool = True) -> None:
        if merken:
            self.verlauf.append(("werte", (n, self.werte[n])))
            vorher.setdefault(("menue", n), self.werte[n])
        self._entwerfen("werte", {n: v}, self.basis_werte.get)

    def _grafik(self, k: tuple, w: str, merken: bool = True) -> None:
        alt = self._aufloesung() if k == AUFLOESUNG else self._g(*k)
        if merken and w != alt:
            self.verlauf.append(("grafik", (k, alt)))
            vorher.setdefault(("grafik", k), alt)
        self._entwerfen("grafik", {k: w}, self._grafik_basis)

    def zeile_zurueck(self, k) -> None:
        if self.art == "tasten":
            self.eins_standard(k)
            return
        alt = vorher.get((self.art, k))
        if alt is not None:
            (self._werte if self.art == "menue" else self._grafik)(k, alt)

    # --- Tastatur-Bild ----------------------------------------------------------------------------------------------------
    def _tastatur_malen(self) -> None:
        """Leuchtet: was im gewählten Bereich belegt ist – beim Wählen einer Taste, was der Aktion im Weg wäre. Grau: nimmt GTA in
        einem anderen Bereich oder der Hub. Weiß umrandet: ganz frei."""
        st, a, nimmt = {}, self.aktion, self.tastatur.nimmt_auf
        g = {self.gruppe.get("tasten") or gt.GRUPPEN[0][0]}
        if a and (self.nur_taste or self.suche.text().strip()):
            g = {gt.AKTION[a]["g"]}
        im = {t for b, ts in self.bel.items() if gt.AKTION[b]["g"] in g for t in ts}
        alle = {t for ts in self.bel.values() for t in ts} | set(self.hub)
        for t, _ in self.tastatur.felder:
            if nimmt and not gt.erlaubt(a, t) or t in gt.FEST:
                st[t] = "fest"
            elif t not in self.hub and (gt.konflikte(self.bel, a, t) if nimmt else t in im):
                st[t] = "belegt"
            else:
                st[t] = "woanders" if t in alle else "frei"
            if a and t in self.bel[a] or t == self.nur_taste:
                st[t] = st[t] if st[t] != "fest" else "belegt", False, "wahl"
        self.tastatur.setzen(st)
        self._zeigen(self.tastatur._hover)

    def _zeigen(self, t: str) -> None:
        """Zeile über der Tastatur: was liegt auf der Taste unter der Maus, sonst was man hier tun kann."""
        nimmt, a, wahl = self.tastatur.nimmt_auf, self.aktion, self.nur_taste
        self.info.farbe(F.WEISS if nimmt or wahl else F.GEDIMMT)
        if not t and wahl and wahl not in gt.FEST:
            t = gt.taste_text(wahl)
            self.info.setzen(self.je(ue("{1} gewählt, jetzt die Aktion anklicken", t),
                                     ue("{1} ist gewählt. Klick jetzt die Aktion an, die darauf soll. Nochmal auf {1} klicken bricht ab.", t)))
            return
        if not t:
            self.info.setzen(self.je(ue("Taste für „{1}“ im Bild anklicken, Esc bricht ab", gt.text(a)),
                                     ue("Klick im Bild die neue Taste für „{1}“ an. Esc bricht ab.", gt.text(a))) if nimmt else
                             self.je(ue("Aktion und Taste anklicken, egal was zuerst"),
                                     ue("Zum Ändern eine Aktion und ihre neue Taste anklicken, egal was zuerst")))
            return
        name = gt.taste_text(t)
        if t in gt.FEST and not (nimmt and gt.erlaubt(a, t)):
            s = gt._de(gt.FEST[t])
        elif nimmt and not gt.erlaubt(a, t):
            s = ue("Geht nur bei Waffen und Zoom")
        else:
            hier = gt.konflikte(self.bel, a, t) if nimmt else []
            liste = hier or gt.auf_taste(self.bel, t)
            s = ", ".join(f"{gt.text(b)} ({gt.gruppe(gt.AKTION[b]['g'])})" for b in liste[:4]) + (" …" if len(liste) > 4 else "")
            if not liste:
                s = ue("frei")
            elif nimmt and not hier and a not in liste:
                s = ue("hier frei, sonst: {1}", s)
            if t in self.hub:
                s = ue("Hub: {1}", self.hub[t]) + (f"  ·  GTA: {s}" if liste else "")
        self.info.setzen(f"{name}:  {s}")

    def taste_ansehen(self, t: str) -> None:
        """Klick im Bild, ohne dass gerade eine Taste gewählt wird: zeigen, was darauf liegt, und auf die Aktion warten,
        die darauf soll. Nochmal = wieder zurück."""
        self.nur_taste, self.aktion = "" if t == self.nur_taste else t, ""
        self.fuellen(oben=True)

    # --- Tasten ändern ----------------------------------------------------------------------------------------------------
    def platz_waehlen(self, a: str, i: int) -> None:
        """Klick auf eine Zeile oder ihr Tastenfeld. Ist im Bild schon eine Taste gewählt, bekommt die Aktion sie sofort, sonst wartet
        sie auf die nächste. Nochmal darauf = doch nicht."""
        t, self.nur_taste = self.nur_taste, ""
        if t and t not in self.bel[a]:
            self.aktion, self.platz = a, min(i, len(self.bel[a]))
            self.taste_gewaehlt(t)
            self.aktion = ""
            self.fuellen()
            self.liste.hinrollen(a)
            return
        if t and not self.suche.text().strip():            # lag schon darauf: in ihrem Bereich weitermachen
            self.gruppe["tasten"] = gt.AKTION[a]["g"]
        nochmal = self.tastatur.nimmt_auf and (a, i) == (self.aktion, self.platz)
        self.tastatur.aufnehmen(False)
        if not nochmal:
            self.aktion, self.platz = a, min(i, len(self.bel[a]))
            self.tastatur.aufnehmen(True)
            if t:
                self.liste.hinrollen(a)

    def loslassen(self) -> None:
        """Doch nicht: nichts ist mehr gewählt, nichts wartet mehr."""
        self.tastatur.aufnehmen(False)
        if self.nur_taste:
            self.nur_taste = ""
            self._aufnahme(False)

    def _aufnahme(self, an: bool) -> None:
        if not an:                                         # Taste da, Esc, anderer Reiter oder Klick daneben: Zeile wieder normal
            self.aktion = ""
        if self.art == "tasten" and self.bel:
            self.fuellen()

    def taste_gewaehlt(self, t: str) -> None:
        a, platz = self.aktion, self.platz or 0
        if not a or platz < len(self.bel[a]) and self.bel[a][platz] == t:
            return
        neu, folgen, hindernis = gt.wechsel(self.bel, a, platz, t)
        if hindernis == "fest":
            self.f.hub.info(ue("{1} kann man in GTA hier nicht belegen", gt.taste_text(t)))
            return
        if hindernis == "hub":
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(t), gt.text(folgen[0][0])), 3500)
            return
        teile = [ue("„{1}“ {2}", gt.text(b), ue("bekommt {1}", gt.taste_text(ersatz)) if ersatz and ersatz not in gt.TOT else
                    ue("hat dann keine normale Taste mehr") if ersatz else ue("behält {1}", gt.taste_text(neu[b][0]))) for b, ersatz in folgen]
        if t in self.hub:
            teile.insert(0, ue("{1} kommt in GTA nicht an, solange der Hub sie für „{2}“ nutzt", gt.taste_text(t), self.hub[t]))
        (self.absicht.add if t in gt.TOT else self.absicht.discard)(a)
        self._merken(neu)
        if teile:                                          # nur zur Info, gespeichert ist noch nichts
            self.f.hub.info("  ·  ".join(teile), 6000)

    def _merken(self, neu: dict) -> None:
        self.verlauf.append(("tasten", {b: list(self.bel[b]) for b in neu}))
        self._entwerfen("tasten", neu, self.basis_bel.get)

    def taste_weg(self, a: str, platz: int) -> None:
        if platz >= len(self.bel[a]):
            return
        t, rest = self.bel[a][platz], gt.ohne(self.bel, a, platz)
        if not rest:
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(t), gt.text(a)), 3500)
        elif not (t in gt.TOT and len(self.bel[a]) == 1):
            self._merken({a: rest})

    def eins_standard(self, a: str) -> None:
        std = gt.AKTION[a]["std"]
        if self.bel[a] == std:
            return
        # Wer die Standardtasten inzwischen benutzt, muss weichen
        folgen = [b for t in std for b in gt.konflikte(self.bel, a, t)]
        neu, bel = {a: list(std)}, {**self.bel, a: list(std)}
        for b in dict.fromkeys(folgen):
            rest = [t for t in bel[b] if t not in std] or [t for t in gt.AKTION[b]["std"] if not gt.konflikte(bel, b, t)][:1]
            neu[b] = bel[b] = rest or [gt.tote_frei({**bel, b: []}, b)[0]]
        self._merken(neu)
        if folgen:
            self.f.hub.info(ue("Dafür ändern sich auch:") + " " + ", ".join(gt.text(b) for b in neu if b != a), 6000)

    def alles_standard(self) -> None:
        neu = {a: list(d["std"]) for a, d in gt.AKTION.items() if self.bel.get(a) != d["std"]}
        if neu:
            self._merken(neu)

    def rueckgaengig(self) -> None:
        for i in range(len(self.verlauf) - 1, -1, -1):
            if self.verlauf[i][0] == SORTE[self.art]:
                art, alt = self.verlauf.pop(i)
                if art == "tasten":
                    self._entwerfen("tasten", alt, self.basis_bel.get)
                else:
                    (self._werte if art == "werte" else self._grafik)(*alt, merken=False)
                return

    # --- Takt -------------------------------------------------------------------------------------------------------------
    def zeigen(self) -> None:
        """Seite geöffnet: Grafikwerte frisch aus der Datei (evtl. im Spiel geändert)."""
        if not gtasettings.geaendert:
            gtasettings.abgleichen()
            gtasettings.laden()
        self.stand = None

    def aktualisieren(self) -> None:
        if self.fremd:
            return

        def zeit(p):
            try:
                return os.stat(p).st_mtime_ns if p else 0
            except OSError:
                return 0
        wunsch = paths.daten(gt.WUNSCH_DATEI)
        self.hub = hubkeys.in_gta()
        stand = (self.art, zeit(accounts._neueste(accounts.TASTEN_DATEI)), zeit(accounts._neueste("pc_settings.bin")), zeit(wunsch),
                 gtasettings.geaendert, tuple(self.hub.items()))
        if stand != self.stand and not self.liste.inhalt.zieht:
            self.stand = stand
            self.basis_bel, self.basis_werte = gt.belegung(), gt.werte()
            for art, basis in (("tasten", self.basis_bel.get), ("werte", self.basis_werte.get), ("grafik", self._grafik_basis)):
                d = self.entwurf[art]                      # steht inzwischen so in GTA (z. B. im Spiel geändert)
                for k in [k for k, w in d.items() if w == basis(k)]:
                    del d[k]
            self.bel, self.werte = {**self.basis_bel, **self.entwurf["tasten"]}, {**self.basis_werte, **self.entwurf["werte"]}
            self.fuellen()
        neu = self.anzahl()
        self.k_sichern.beschriften(ue("Speichern ({1})", neu) if neu else ue("Speichern"), hell=bool(neu))
        self.k_sichern.setzen(bool(neu))
        self.k_sichern.move(int(self.rechts - self.k_sichern.width()), self.k_sichern.y())
        self.k_verwerfen.move(self.k_sichern.x() - 8 - self.k_verwerfen.width(), self.k_verwerfen.y())
        self.k_verwerfen.setVisible(bool(neu))
        n = gt.offen() if self.art != "grafik" else int(os.path.exists(gtasettings._marker()))
        if neu:
            t, f = self.je(ue("noch nicht gespeichert"), ue("Noch nicht gespeichert")), F.GELB
        elif n and gta.gta_da():
            t, f = self.je(ue("gilt, sobald GTA zu ist"), ue("Gespeichert – kommt in GTA an, sobald GTA zu ist")), F.ORANGE_HELL
        elif gta.gta_da():
            t, f = self.je(ue("GTA läuft"), ue("GTA läuft – Änderungen gelten ab dem nächsten Start")), F.GEDIMMT
        else:
            t, f = self.je(ue("gespeichert"), ue("Gespeichert, in GTA steht jetzt genau das")), F.GRUEN
        if self.art == "grafik" and not os.path.exists(gtasettings.DATEI):
            t, f = self.je(ue("GTA einmal starten"), ue("Keine settings.xml gefunden – GTA einmal starten, dann ist sie da")), F.ROT
        self.status.setzen(t)
        self.status.farbe(f)
        geht = any(v[0] == SORTE[self.art] for v in self.verlauf)
        self.k_zurueck.farbe(F.TEXT if geht else F.AUS, F.BG2)
