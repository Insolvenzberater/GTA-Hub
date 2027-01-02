"""Im Pausenmenü gehen und dabei zusehen: Reiter, Zeilen und Werte (2.0). Die Zeiten schwanken hier stark, weil GTA manche Seiten erst
aufbaut – fest eingestellte Pausen mussten deshalb für den langsamsten Fall reichen. Jetzt geht es weiter, sobald es zu sehen ist."""
import re

import numpy as np

from Lib import clock, gtamenu, gtascreen, vision

from . import menuwalk

AUF_MAX = 900                    # ms, bis das Menü nach Esc da ist, sonst Esc nochmal
SCHRITT_MAX = 500                # ms, bis eine Taste wirkt, sonst nochmal
LAEDT = 180                      # ms: so lange verschluckt eine neue Seite das Enter noch
KARTE, ONLINE, EINSTELLUNGEN = gtamenu.KARTE, gtamenu.ONLINE, "einstellungen"
OFFENE_AENDERUNG = r"noch nicht übernommen|not (yet )?been applied|unapplied|haven.t been applied|did not apply|last applied"
_EINSTELLUNGEN = re.compile(r"einstellung|setting|param[eè]tr|ajust|impost|ustawien|configura", re.I)


class Pause(menuwalk.Gang):
    def bild(self):
        a = vision.fenster(self.g)
        return None if a is None else gtamenu.breit(a.bgra[:, :, :3])

    def sicht(self) -> gtascreen.Sicht:
        return gtascreen.Sicht(self.bild())

    def _bis_taste(self, name: str, fertig, versuche: int = 6, ms: float = SCHRITT_MAX) -> None:
        """Taste drücken, bis fertig(Bild) stimmt; nochmal erst, wenn sich so lange nichts getan hat"""
        for _ in range(versuche):
            self.taste(name, 30, 0)
            if self._bis(lambda: self._probe(fertig), ms):
                return
        raise menuwalk.NichtDa(f"Pausenmenü nach {name}")

    def _probe(self, fertig):
        b = self.bild()
        return b is not None and fertig(b)

    # --- Wege -----------------------------------------------------------------------------------------------------
    def schliessen(self) -> None:
        """Zu gilt erst, wenn zweimal hintereinander keins zu sehen ist"""
        zu = 0
        for _ in range(16):
            self.pruefen()
            b = self.bild()
            s = gtascreen.Sicht(b) if b is not None and gtamenu.reiter(b) < 0 else None
            if s is not None and s.hat(OFFENE_AENDERUNG):
                self.taste("Space", 30, 300)             # „Änderungen übernehmen?“ Nein: alles bleibt, wie es war
                continue
            if s is not None and not gtascreen.pausenmenue(s):
                zu += 1
                if zu == 2:
                    return
                clock.schlafen(60)
                continue
            zu = 0
            self.taste("BackSpace", 30, 120)

    def oeffnen(self) -> None:
        self.zu()
        if gtamenu.reiter(self.bild()) >= 0 or self.frage():
            self.schliessen()
        self._bis_taste("Esc", lambda b: gtamenu.reiter(b) == KARTE, 4, AUF_MAX)

    def einstellungen(self, zeile: int) -> None:
        """Reiter Einstellungen (von der Karte aus drei nach links), dort in die Liste, auf Zeile zeile und hinein"""
        self.oeffnen()
        self._bis_taste("q", lambda b: gtamenu.reiter(b) > KARTE)
        for _ in range(12):                              # Galerie 5, Statistiken 4, Einstellungen 3: GTA rückt die Leiste nach rechts
            ist = gtamenu.reiter(self.bild())
            if ist == 3:
                break
            if ist >= 0:                                 # ohne FPS-Limit springt es manchmal zwei weiter, dann zurück
                self.taste("q" if ist > 3 else "e", 30, 0)
            self._bis(lambda i=ist: self._probe(lambda b: gtamenu.reiter(b) not in (i, -1)), SCHRITT_MAX)
        if not self._bis(lambda: self.sicht().markiert(_EINSTELLUNGEN.pattern, 0, .35), 800):
            raise menuwalk.NichtDa("Einstellungen")
        clock.schlafen(LAEDT)
        self._bis_taste("Enter", lambda b: gtamenu.zeile(b, gtamenu.LINKS) >= 0, 4, 700)
        self.zeile_links(zeile)
        clock.schlafen(LAEDT)
        self._bis_taste("Enter", lambda b: gtamenu.zeile(b, gtamenu.WERTE) >= 0, 3, 700)

    def zeile_links(self, ziel: int) -> None:
        for _ in range(8):
            ist = gtamenu.zeile(self.bild(), gtamenu.LINKS)
            if ist == ziel:
                return
            for _ in range(abs(ziel - ist) if ist >= 0 else 0):
                self.taste("Down" if ziel > ist else "Up", 30, 40)
            if self._bis(lambda: gtamenu.zeile(self.bild(), gtamenu.LINKS) == ziel, 400):
                clock.schlafen(60)                       # steht sie wirklich? Eine Taste könnte noch unterwegs sein
        raise menuwalk.NichtDa(f"Zeile {ziel}")

    # --- Werte ----------------------------------------------------------------------------------------------------
    def stand(self) -> int:
        """Markierte Zeile in den Einstellungen rechts, -1 = keine"""
        b = self.bild()
        return gtamenu.zeile(b, gtamenu.WERTE) if b is not None else -1

    def wert(self) -> str:
        """Wert der markierten Zeile"""
        b = self.bild()
        z = gtamenu.zeile(b, gtamenu.WERTE)
        return gtamenu.wert(b, z) if z >= 0 else ""

    def _feld(self) -> np.ndarray:
        """Der Wert der markierten Zeile als Bild; dort scheint nichts vom Spiel durch"""
        b = self.bild()
        h, w = b.shape[:2]
        y = gtamenu.ERSTE + max(0, gtamenu.zeile(b, gtamenu.WERTE)) * gtamenu.ABSTAND
        return b[int((y - .014) * h):int((y - .014) * h) + int(.028 * h), int(.63 * w):int(.838 * w)].astype(np.float32)

    def name(self, versuch: int = 0) -> str:
        """Name der markierten Zeile"""
        b = self.bild()
        z = gtamenu.zeile(b, gtamenu.WERTE)
        return gtamenu.text(b, "mitte", z, versuch) if z >= 0 else ""

    def zur_zeile(self, name: str) -> None:
        """Runter, bis die markierte Zeile so heißt (Muster). Gelesen wird nur diese eine Zeile, das ist schneller und sicherer als die
        ganze Seite; blasse Zeilen überspringt GTA von selbst."""
        gesehen = []
        for _ in range(16):
            n = ""
            for versuch in range(3):
                n = self.name(versuch) or n
                if re.search(name, n, re.I):
                    return
                if len(n) > 4:                           # steht klar etwas anderes da
                    break
            gesehen.append(n)
            ist = self.stand()
            self.taste("Down", 30, 0)
            self._bis(lambda i=ist: self.stand() not in (i, -1), 300)
        raise menuwalk.NichtDa(f"{name} unter {gesehen}")

    def frage(self) -> bool:
        """Stellt GTA gerade eine Frage (gelbe Überschrift auf schwarzem Grund)?"""
        b = self.bild()
        if b is None or np.median(b[::8, ::8]) > 6:
            return False
        h, w = b.shape[:2]
        q = b[int(.36 * h):int(.52 * h), int(.25 * w):int(.75 * w)].astype(np.int16)
        return float(((q[:, :, 2] > 180) & (q[:, :, 0] < 120)).mean()) > .02

    def stellen(self, ziel, taste: str, hoechstens: int = 45) -> str:
        """Wert der markierten Zeile mit links/rechts ändern, bis ziel(Wert) stimmt"""
        steht = 0
        w = self.wert()
        for _ in range(hoechstens):
            if ziel(w):
                return w
            vorher = self._feld()
            self.taste(taste, 30, 0)
            # Ob sich etwas getan hat, sagen die Pixel, nicht der gelesene Text: Der schwankt im kleinen Fenster auch ohne Tastendruck
            steht = 0 if self._bis(lambda v=vorher: float(np.abs(self._feld() - v).mean()) > 1.5, SCHRITT_MAX) else steht + 1
            if steht > 2:
                break
            clock.schlafen(40)
            w = self.wert()
        raise menuwalk.NichtDa(f"Wert, zuletzt {w}")


# So heißen die vier Bildschirmtypen; verglichen wird mit allen, denn im kleinen Fenster liest sich „Vollbildansicht“ leicht schief
TYPEN = {"fenster": ("Fenstermodus", "Windowed"), "fenster_randlos": ("Fenstermodus ohne Rahmen", "Windowed Borderless"),
         "randlos": ("Vollbildansicht ohne Rahmen", "Borderless Fullscreen"), "vollbild": ("Vollbildansicht", "Fullscreen")}


def typ(w: str) -> str:
    """Gelesener Bildschirmtyp -> Schlüssel aus TYPEN, "" = keiner davon"""
    naehe, k = max((gtamenu.gleich(w, n), k) for k, namen in TYPEN.items() for n in namen)
    return k if naehe > .72 else ""


TYP = r"bildschirmtyp|screen\s*type|^type$"
AUFLOESUNG = r"^\W*(auflösung|aufl.sung|resolution)"
FPS = r"fps|frame\s*(rate)?\s*limit"
GRAFIK = 6                       # siebte Zeile der Einstellungen
