"""Seite „GTA-Hotkeys und Grafik“ (Wunsch 25.12.): Tasten, Menü-Einstellungen und Grafik von GTA im Hub ändern.
1.4.1 (Wunsch 26.12.): links die Bereiche, rechts eine sortierte Liste wie im GTA-Menü, jede Zeile mit ihrem Regler, Schalter
oder ihren Tasten. Was man sich eingewöhnt hat, wird nie ohne Rückfrage ersetzt; der alte Wert bleibt markiert (↺ holt ihn
zurück). Ein Klick auf die Tastatur zeigt nur, was auf der Taste liegt – geändert wird über das Tastenfeld in der Zeile."""
import os
import subprocess

from PySide6.QtCore import QObject, Signal

from Module import antisave, gtaeinstellungen, gtagrafik, gtatasten as gt, kanal, konten, makros
from . import eigene, gta, ini, pfade
from .gtaoptionen import GruppenWahl, OptionenListe
from .gtatastatur import BREIT, HOCH, TASTEN_BREIT, Tastatur
from .karten import ReiterFeld, SuchFeld
from .sprache import ue
from .ui import F, auswahl, frage

SORTE = {"tasten": "tasten", "menue": "werte", "grafik": "grafik"}     # Reiter -> Art im Verlauf (Rückgängig)
AUFLOESUNG = ("video", "Aufloesung")                       # Breite und Höhe sind im Hub eine Einstellung
B, H, HZ, MODUS = (("video", n) for n in ("ScreenWidth", "ScreenHeight", "RefreshRate", "Windowed"))
vorher: dict = {}                                          # (Reiter, Schlüssel) -> Wert vor der ersten Änderung (bis der Hub endet)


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
        aus.update({eigene.gta_taste(m["vk"]): m["name"] for m in eigene.alle() if m["vk"] and not m["mods"]})
        aus.pop("", None)
    return aus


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
        self.reiter = ReiterFeld(s, x - o, y, w, unten - y, [("tasten", "Hotkeys"), ("menue", je(ue("Maus und Menü"), ue("Maus, Kamera, Ton"))),
                                                             ("grafik", ue("Grafik")), *mehr], th, je(9, 10.5))
        self.fremde, self.fremd, self.voll = {k for k, _ in mehr}, "", unten - y
        self.reiter.gewaehlt.connect(self.reiter_setzen)
        sb = je(150, 270)
        sx, sy = (x + ip, y + th + 10) if self.klein else (x + w - sb, y)      # klein: über den Bereichen, oben ist es voll
        self.suche = SuchFeld(s, sx - o, sy, je(140, sb), th - je(4, 8), je(ue("Suchen …"), ue("Einstellung oder Taste suchen …")), je(9, 10))
        self.suche.textChanged.connect(lambda *_: self._gesucht())
        mx = x + int(self.reiter.breit) + 10
        lage = (x + w - 230, 24, 230, 24) if self.klein else (mx, y, x + w - sb - 12 - mx, th - 2)
        self.status = s.text(*lage, "", groesse=je(8, 9), gewicht=600, fg=F.GEDIMMT, ausrichtung="rechts",
                             mitte=True, kuerzen=True)
        ix, iw = x + ip, w - 2 * ip
        y += th + je(10, 16)
        # --- unten die Tastatur (nur Hotkeys)
        breit = TASTEN_BREIT if self.klein else BREIT
        kb = min(iw, int(breit * 42))
        kh = int(min(kb / breit, je(27, 42)) * HOCH)
        kx, ky = ix + (iw - kb) // 2, unten - ip + je(4, 2) - kh
        self.tastatur = Tastatur(s, kx - o, ky, kb, kh, maus_daneben=not self.klein)
        self.tastatur.geklickt.connect(self.taste_ansehen)
        self.tastatur.gewaehlt.connect(self.taste_gewaehlt)
        self.tastatur.gezeigt.connect(self._zeigen)
        self.tastatur.aufnahme.connect(lambda an: self._aufnahme(an))
        self.info = s.text(kx, ky - je(22, 28), kb, je(20, 24), "", groesse=je(8.5, 10), fg=F.GEDIMMT, mitte=True, kuerzen=True)
        # --- links die Bereiche, rechts die Liste
        kw, kn = je(140, 210), je(26, 30)
        tx = ix + kw + je(8, 16)
        self.enden = {True: ky - je(26, 34), False: unten - ip}
        self.y1, self.kn = y, kn                           # y0 Bereiche links, y1 Liste rechts
        self.y0 = y + je(th + 4, 0)
        self.gruppen = GruppenWahl(s, ix - o, self.y0, kw, self.enden[True] - self.y0 - kn - 8, je(26, 34), je(9, 10.5))
        self.gruppen.gewaehlt.connect(self.gruppe_setzen)
        bw = (kw - 6) // 2
        self.k_zurueck = s.knopf(ix, 0, je(bw, bw), je("↺", ue("Rückgängig")), F.BG2, F.AUS, kn, 9)
        self.k_zurueck.setToolTip(ue("Letzte Änderung rückgängig machen"))
        self.k_zurueck.geklickt.connect(self.rueckgaengig)
        self.k_standard = s.knopf(ix + bw + 6, 0, kw - bw - 6, je("Standard", ue("GTA-Standard")), F.BG2, F.TEXT, kn, je(8, 8.5))
        self.k_standard.setToolTip(ue("Alle Hotkeys auf GTAs Standard zurücksetzen, fragt vorher"))
        self.k_standard.geklickt.connect(self.alles_standard)
        self.k_datei = s.knopf(ix + bw + 6, 0, kw - bw - 6, je(ue("Datei"), ue("Datei zeigen")), F.BG2, F.TEXT, kn, 9)
        self.k_datei.setToolTip(gtaeinstellungen.DATEI)
        self.k_datei.geklickt.connect(lambda: subprocess.Popen(["explorer.exe", "/select,", gtaeinstellungen.DATEI]))
        self.tw = ix + iw - tx + je(4, 8)
        self.liste = OptionenListe(s, tx - o, y, self.tw, 100, je(38, 46), je(232, 440), je(78, 104), je(9, 10), self.klein)
        self.liste.neu.connect(self.wert_setzen)
        self.liste.taste.connect(self.platz_waehlen)
        self.liste.weg.connect(self.taste_weg)
        self.liste.zurueck.connect(self.zeile_zurueck)
        self.liste.gewaehlt.connect(self.aktion_waehlen)
        self.leer = s.text(tx, y + 20, self.tw - 20, 24, ue("Nichts gefunden"), groesse=10, fg=F.GEDIMMT, mitte=True)
        self.leer.setVisible(False)
        self.art, self.gruppe, self.aktion, self.platz, self.nur_taste = "", {}, "", None, ""
        self.bel, self.werte, self.hub, self.stand, self.verlauf, self.auswahlen = {}, {}, {}, None, [], {}
        k = ini.lesen(pfade.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", "")
        self.reiter_setzen(k if k in self.reiter.felder else "tasten", merken=False)

    # --- Reiter und Bereiche ----------------------------------------------------------------------------------------------
    def reiter_setzen(self, k: str, merken: bool = True) -> None:
        self.reiter.setzen(k)
        self.tastatur.aufnehmen(False)
        war, self.fremd = self.fremd, k if k in self.fremde else ""
        for w in (self.gruppen, self.liste, self.suche, self.status, self.k_zurueck):
            w.setVisible(not self.fremd)
        if self.fremd:
            for w in (self.tastatur, self.info, self.k_standard, self.k_datei, self.leer):
                w.hide()
            if merken:
                ini.schreiben(pfade.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", k)
            self.gewechselt.emit(k)
            return
        self.reiter.resize(self.reiter.width(), self.voll)
        gleich = k == self.art and not war
        self.art, self.nur_taste = k, self.nur_taste if gleich else ""
        self.gewechselt.emit(k)                          # zeichnet die Seite neu -> art muss schon stimmen
        if gleich:
            return
        t = k == "tasten"
        for w in (self.tastatur, self.info, self.k_standard):
            w.setVisible(t)
        self.k_datei.setVisible(k == "grafik")
        ende, je = self.enden[t], self.je
        for b in (self.k_zurueck, self.k_standard, self.k_datei):
            b.move(b.x(), ende - self.kn)
        self.gruppen.resize(self.gruppen.width(), ende - self.y0 - self.kn - 8)
        self.liste.resize(self.tw, ende - self.y1)
        self.liste.hoch, self.liste.spalten = (je(32, 36), je(1, 2)) if t else (je(38, 46), 1)
        self.stand = None
        if merken:
            ini.schreiben(pfade.daten("hub.ini"), "GTA-Hotkeys", "Ansicht", k)
            self.aktualisieren()
            self.liste.verticalScrollBar().setValue(0)

    def _gruppen_liste(self) -> list:
        l = {"tasten": gt.GRUPPEN, "menue": gt.WERT_GRUPPEN, "grafik": gtagrafik.GRUPPEN}[self.art]
        da = {gtagrafik.gruppe_von(e.bereich, e.name) for e in gtaeinstellungen.eintraege} if self.art == "grafik" else None
        return [(g[0], gt._de(g[1:])) for g in l if da is None or g[0] in da]

    def gruppe_setzen(self, g: str) -> None:
        self.gruppe[self.art], self.nur_taste = g, ""
        self.tastatur.aufnehmen(False)
        self.suche.blockSignals(True)
        self.suche.clear()
        self.suche.blockSignals(False)
        self.fuellen(oben=True)

    def _gesucht(self) -> None:
        self.nur_taste = ""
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
        for e in gtaeinstellungen.eintraege:
            if e.bereich and e.name not in ("version", "ScreenHeight"):
                k = AUFLOESUNG if (e.bereich, e.name) == B else (e.bereich, e.name)
                je[gtagrafik.gruppe_von(e.bereich, e.name)].append(k)
        oben = ("Aufloesung", "Windowed", "RefreshRate", "FrameLimit", "VSync", "ReflexMode", "OutputIndex", "AdapterIndex",
                "AspectRatio", "PauseOnFocusLoss")
        rang = {n: i for i, n in enumerate(dict.fromkeys((*oben, *gtagrafik._N)))}
        for l in je.values():
            l.sort(key=lambda k: rang.get(k[1], 999))
        return [(g, namen[g], l) for g, l in je.items()]

    def _name(self, k) -> str:
        return (gt.text(k) if self.art == "tasten" else gt.wert_name(k) if self.art == "menue" else
                ue("Auflösung") if k == AUFLOESUNG else gtagrafik.text(k[1]))

    def fuellen(self, oben: bool = False) -> None:
        such, gruppen = self.suche.text().strip().lower(), self._gruppen_liste()
        g = self.gruppe.get(self.art) or gruppen[0][0] if gruppen else ""
        alle, zeilen = self._abschnitte(), []
        if self.nur_taste:
            t = self.nur_taste
            alle = [(b, kopf, [a for a in l if t in self.bel[a]]) for b, kopf, l in alle]
        elif such:
            if self.art == "tasten":
                genau = {a for a, ts in self.bel.items() if such in [gt.taste_text(t).lower() for t in ts]}
                nur = len(such) == 1 or genau and such[0] == "f" and such[1:].isdigit()
                alle = [(b, kopf, [a for a in l if a in genau or not nur and such in f"{self._name(a)} {a}".lower()]) for b, kopf, l in alle]
            else:
                alle = [(b, kopf, [k for k in l if such in f"{self._name(k)} {k[1] if isinstance(k, tuple) else ''} {kopf}".lower()])
                        for b, kopf, l in alle]
        else:
            alle = [x for x in alle if x[0] == g]
        for _, kopf, l in alle:
            if l:
                if such or self.nur_taste or len(alle) > 1:
                    zeilen.append({"art": "kopf", "name": kopf})
                zeilen += [self._zeile(k) for k in l]
        self.gruppen.setzen(gruppen, "" if such or self.nur_taste else g)
        self.liste.setzen(zeilen, oben)
        self.leer.setVisible(not zeilen and bool(such or self.nur_taste))
        if self.nur_taste and not zeilen:
            self.leer.setzen(ue("Auf {1} liegt in GTA nichts", gt.taste_text(self.nur_taste)))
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
            felder.append((ue("aus") if tot and len(ts) == 1 else gt.taste_text(t), "hub" if t in self.hub else "tot" if tot else ""))
            tipps[f"platz{i}"] = (ue("Fängt der Hub ab: {1}", self.hub[t]) if t in self.hub else
                                  ue("Ausgeschaltet, liegt auf {1}. Klicken und eine Taste wählen.", gt.taste_text(t)) if tot else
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
        w = gtaeinstellungen.wert(*k)
        z = {"k": k, "name": self._name(k), "tipp": gtagrafik.tipp(k[1]), "lang": "  ·  ".join(
            x for x in (gtagrafik.tipp(k[1]), ue("In GTAs Datei: {1}", k[1])) if x), "vorher": None}
        alt = vorher.get(("grafik", k))
        if k == AUFLOESUNG:
            jetzt, alle = self._aufloesung(), dict.fromkeys(f"{b} × {h}" for b, h, _ in gtagrafik.modi())
            for x in (jetzt, alt, "1024 × 768"):
                if x:
                    alle.setdefault(x)
            wahl = [(n, n) for n in sorted(alle, key=lambda n: [-int(q) for q in n.split(" × ")])]
            w = jetzt
            z["lang"] = ue("Alles, was deine Monitore können")
        elif k == HZ:
            if gtaeinstellungen.wert(*MODUS) != "0":       # GTA nimmt die Bildrate nur bei echtem Vollbild
                return {**z, "art": "wahl", "fest": True, "text": w + " Hz", "namen": [w], "wert": 0, "tipp": ue("Nur bei Vollbild änderbar")}
            b, h = gtaeinstellungen.wert(*B), gtaeinstellungen.wert(*H)
            hz = {m[2] for m in gtagrafik.modi() if (str(m[0]), str(m[1])) == (b, h)} | {int(x) for x in (w, alt) if x and x.isdigit()}
            wahl = [(str(n), f"{n} Hz") for n in sorted(hz)]
        elif k[1] == "PauseOnFocusLoss":
            return {**z, "art": "wahl", "fest": True, "text": ue("Aus"), "namen": [""], "wert": 0}
        elif w in ("true", "false"):
            return self._mit_vorher({**z, "art": "an", "wert": int(w == "true"), "vorher": alt and int(alt == "true")})
        else:
            wahl = gtagrafik.wahl(k[1], w)
        if wahl:
            self.auswahlen[k] = werte = [x for x, _ in wahl]
            return self._mit_vorher({**z, "art": "wahl", "namen": [n for _, n in wahl], "wert": werte.index(w),
                                     "vorher": werte.index(alt) if alt in werte else None})
        try:
            float(w)
        except ValueError:
            return {**z, "art": "wahl", "fest": True, "text": w, "namen": [w], "wert": 0}
        b = gtagrafik.bereich(k[1], w)
        s, von = b[2], round(b[0] / b[2])
        prozent = s == 0.01 and b[1] == 1
        enden = ((ue("niedrig"), ue("hoch")) if gtagrafik.stufig(k[1], b) else ("0 %", "100 %") if prozent else (f"{b[0]:g}", f"{b[1]:g}"))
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

    @staticmethod
    def _aufloesung() -> str:
        return f"{gtaeinstellungen.wert(*B)} × {gtaeinstellungen.wert(*H)}"

    # --- Werte ändern -----------------------------------------------------------------------------------------------------
    def wert_setzen(self, k, v: int) -> None:
        """Vom Regler, Schalter oder der Auswahl. Eingewöhntes fragt beim ersten Mal nach, danach darf man frei probieren."""
        z, key = self._zeile(k), (self.art, k)
        sensibel = k in gt.SENSIBEL if self.art == "menue" else k == AUFLOESUNG or k[1] in gtagrafik.SENSIBEL
        if v == z["wert"]:
            return
        if sensibel and key not in vorher:
            alt, neu = self._text(z, z["wert"]), self._text(z, v)
            if auswahl(self.f, ue("Einstellung ändern"), ue("„{1}“ steht bei dir auf {2}. Auf {3} ändern?", z["name"], alt, neu)
                       + "\n\n" + ue("Der alte Wert bleibt in der Zeile markiert, der Pfeil daneben holt ihn zurück."),
                       [ue("Auf {1} ändern", neu), ue("{1} behalten", alt)], vorwahl=1) != 0:
                self.fuellen()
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
        alt = gtaeinstellungen.wert(*k)
        s = gtagrafik.bereich(k[1], alt)[2]
        return f"{v * s:.6f}" if "." in alt else str(int(v * s))

    def _werte(self, n: int, v: int, merken: bool = True) -> None:
        if merken:
            self.verlauf.append(("werte", (n, self.werte[n])))
            vorher.setdefault(("menue", n), self.werte[n])
        gt.merken(werte={n: v})
        self.stand = None
        self.aktualisieren()

    def _grafik(self, k: tuple, w: str, merken: bool = True) -> None:
        if k == AUFLOESUNG:
            alt, teile = self._aufloesung(), list(zip((B, H), w.split(" × ")))
        else:
            alt, teile = gtaeinstellungen.wert(*k), [(k, w)]
        if any([gtaeinstellungen.setzen(*q, x) for q, x in teile]):
            gtaeinstellungen.speichern()
            if merken:
                self.verlauf.append(("grafik", (k, alt)))
                vorher.setdefault(("grafik", k), alt)
        self.stand = None
        self.aktualisieren()

    def zeile_zurueck(self, k) -> None:
        if self.art == "tasten":
            self.eins_standard(k)
            return
        alt = vorher.get((self.art, k))
        if alt is not None:
            (self._werte if self.art == "menue" else self._grafik)(k, alt)

    # --- Tastatur-Bild ----------------------------------------------------------------------------------------------------
    def _tastatur_malen(self) -> None:
        """Leuchtet: was im gewählten Bereich belegt ist – beim Wählen einer Taste alles, was der Aktion im Weg wäre."""
        st, a = {t: "hub" for t in self.hub}, self.aktion
        g = {self.gruppe.get("tasten") or gt.GRUPPEN[0][0]}
        if a and (self.nur_taste or self.suche.text().strip()):
            g = {gt.AKTION[a]["g"]}
        im = {t for b, ts in self.bel.items() if gt.AKTION[b]["g"] in g for t in ts}
        for t, _ in self.tastatur.felder + self.tastatur.tote:
            if a and t in self.bel[a] or t == self.nur_taste:
                st[t] = "wahl"
            elif self.tastatur.nimmt_auf and not gt.erlaubt(a, t) or t in gt.FEST:
                st[t] = "fest"
            elif t not in st and (gt.konflikte(self.bel, a, t) if self.tastatur.nimmt_auf else t in im):
                st[t] = "belegt"
        self.tastatur.setzen(st)
        self._zeigen(self.tastatur._hover)

    def _zeigen(self, t: str) -> None:
        """Zeile über der Tastatur: was liegt auf der Taste unter der Maus, sonst was man hier tun kann."""
        nimmt, a = self.tastatur.nimmt_auf, self.aktion
        self.info.farbe(F.WEISS if nimmt else F.GEDIMMT)
        if not t:
            self.info.setzen(self.je(ue("Taste für „{1}“ drücken oder anklicken, Esc bricht ab", gt.text(a)),
                                     ue("Neue Taste für „{1}“: drück sie auf deiner Tastatur oder klick sie im Bild an. Esc bricht ab. F13 bis F24 "
                                        "gibt es nur im Bild, dort stört nichts.", gt.text(a))) if nimmt else
                             self.je(ue("Klick oben auf eine Taste, um sie zu ändern"),
                                     ue("Zum Ändern oben auf die Taste einer Aktion klicken. Ein Klick hier im Bild zeigt, was auf der Taste liegt.")))
            return
        name = gt.taste_text(t)
        if t in gt.FEST and not (nimmt and gt.erlaubt(a, t)):
            s = gt._de(gt.FEST[t])
        elif t in self.hub:
            s = ue("Hub: {1}", self.hub[t])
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
        self.info.setzen(f"{name}:  {s}")

    def taste_ansehen(self, t: str) -> None:
        """Klick im Bild, ohne dass gerade eine Taste gewählt wird: alles zeigen, was darauf liegt. Nochmal = wieder zurück."""
        self.suche.blockSignals(True)
        self.suche.clear()
        self.suche.blockSignals(False)
        self.nur_taste, self.aktion = "" if t == self.nur_taste else t, ""
        self.fuellen(oben=True)

    def aktion_waehlen(self, a: str) -> None:
        self.tastatur.aufnehmen(False)
        self.aktion = "" if a == self.aktion else a
        self.fuellen()

    # --- Tasten ändern ----------------------------------------------------------------------------------------------------
    def platz_waehlen(self, a: str, i: int) -> None:
        """Klick auf ein Tastenfeld: ab jetzt zählt die nächste Taste. Nochmal darauf = doch nicht."""
        nochmal = self.tastatur.nimmt_auf and (a, i) == (self.aktion, self.platz)
        self.tastatur.aufnehmen(False)
        if not nochmal:
            self.aktion, self.platz = a, min(i, len(self.bel[a]))
            self.tastatur.aufnehmen(True)

    def _aufnahme(self, an: bool) -> None:
        if self.art == "tasten" and self.bel:
            self.fuellen()

    def taste_gewaehlt(self, t: str) -> None:
        a, platz = self.aktion, self.platz or 0
        if not a or platz < len(self.bel[a]) and self.bel[a][platz] == t:
            return
        if t in self.hub:
            self.f.hub.info(ue("{1} gehört dem Hub: {2}", gt.taste_text(t), self.hub[t]), 3500)
            return
        neu, folgen, hindernis = gt.wechsel(self.bel, a, platz, t)
        if hindernis == "fest":
            self.f.hub.info(ue("{1} kann man in GTA hier nicht belegen", gt.taste_text(t)))
            return
        if hindernis == "hub":
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(t), gt.text(folgen[0][0])), 3500)
            return
        alt = self.bel[a][platz] if platz < len(self.bel[a]) else ""
        zeilen = []
        for b, ersatz in folgen:
            wohin = (ue("bekommt {1}", gt.taste_text(ersatz)) if ersatz and ersatz not in gt.TOT else
                     ue("hat dann keine normale Taste mehr ({1})", gt.taste_text(ersatz)) if ersatz else
                     ue("behält {1}", gt.taste_text(neu[b][0])))
            zeilen.append(f"•  {gt.text(b)}: {wohin}")
        if alt or folgen:                                  # nur eine freie zweite Taste kommt ohne Frage dazu
            text = (ue("„{1}“ liegt auf {2}. Auf {3} ändern?", gt.text(a), gt.taste_text(alt), gt.taste_text(t)) if alt else
                    ue("{1} zusätzlich für „{2}“ nehmen?", gt.taste_text(t), gt.text(a)))
            if zeilen:
                text += "\n\n" + ue("{1} ist schon belegt, darum ändert sich auch:", gt.taste_text(t)) + "\n" + "\n".join(zeilen)
            if auswahl(self.f, ue("Hotkey ändern"), text, [ue("Ändern"), ue("Lassen, wie es ist")], vorwahl=1) != 0:
                return
        self._merken(neu)

    def _merken(self, neu: dict) -> None:
        self.verlauf.append(("tasten", {b: list(self.bel[b]) for b in neu}))
        gt.merken(tasten=neu)
        self.stand = None
        self.aktualisieren()

    def taste_weg(self, a: str, platz: int) -> None:
        if platz >= len(self.bel[a]):
            return
        t, rest = self.bel[a][platz], gt.ohne(self.bel, a, platz)
        if not rest:
            self.f.hub.info(ue("{1} braucht der Hub für „{2}“", gt.taste_text(t), gt.text(a)), 3500)
        elif not (t in gt.TOT and len(self.bel[a]) == 1) and frage(self.f, ue("Taste entfernen"), ue(
                "{1} von „{2}“ entfernen?", gt.taste_text(t), gt.text(a)) + ("" if len(self.bel[a]) > 1 else "\n\n" + ue(
                "Dann hat die Aktion keine Taste mehr.")), nein_vorwahl=True):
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
        namen = lambda ts: ", ".join(gt.taste_text(t) for t in ts)      # noqa: E731
        text = ue("„{1}“ von {2} zurück auf GTAs Standard {3}?", gt.text(a), namen(self.bel[a]), namen(std))
        if folgen:
            text += "\n\n" + ue("Dafür ändern sich auch:") + "\n" + "\n".join(f"•  {gt.text(b)}: {namen(t)}" for b, t in neu.items() if b != a)
        if auswahl(self.f, ue("GTA-Standard"), text, [ue("Zurücksetzen"), ue("Lassen, wie es ist")], vorwahl=1) == 0:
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
                if art == "tasten":
                    gt.merken(tasten=alt)
                    self.stand = None
                    self.aktualisieren()
                else:
                    (self._werte if art == "werte" else self._grafik)(*alt, merken=False)
                return

    # --- Takt -------------------------------------------------------------------------------------------------------------
    def zeigen(self) -> None:
        """Seite geöffnet: Grafikwerte frisch aus der Datei (evtl. im Spiel geändert)."""
        if not gtaeinstellungen.geaendert:
            gtaeinstellungen.abgleichen()
            gtaeinstellungen.laden()
        self.stand = None

    def aktualisieren(self) -> None:
        if self.fremd:
            return

        def zeit(p):
            try:
                return os.stat(p).st_mtime_ns if p else 0
            except OSError:
                return 0
        wunsch = pfade.daten(gt.WUNSCH_DATEI)
        self.hub = hub_tasten()
        stand = (self.art, zeit(konten._neueste(konten.TASTEN_DATEI)), zeit(konten._neueste("pc_settings.bin")), zeit(wunsch),
                 gtaeinstellungen.geaendert, tuple(self.hub))
        if stand != self.stand and not self.liste.inhalt.zieht:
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
