"""Tastenfolgen im Interaktionsmenü schnell und sicher abspielen (2.0).

Früher liefen die Makros blind, mit 60 ms je Taste und Wartezeit auf Verdacht. Jetzt tippt der Hub so schnell, wie GTA mitkommt, und sieht
vor jedem Enter nach, ob die richtige Zeile markiert ist (Lib/gtalist.py). Fehlt eine Taste, sucht er die Zeile. Findet er sie nicht,
macht er das Menü zu, statt irgendetwas zu bestellen. Ohne Texterkennung oder in einer anderen Spielsprache als Deutsch und Englisch
läuft die Folge wie früher blind durch, nur langsamer."""
import re

from Lib import clock, gtaindex, gtalist, gtastate, ocr, sendkeys, timings, winapi
from Lib.log import protokoll

MENUE_MAX = 1500                 # ms: so lange darf ein Menü zum Aufgehen brauchen
NOCHMAL = 160                    # ms: M verschluckt -> nochmal (das Menü ist sonst nach 45 bis 70 ms da)
NACH_ZU = 80                     # ms: so lange nimmt GTA nach dem Schließen kein M an (gemessen: 60)
RUHIG = 300                      # ms: so lange darf die Markierung zum Ankommen brauchen, samt Untermenü davor
BLIND_PAUSE = 30                 # ms: Mindestzeiten ohne Nachsehen, wie vor 2.0
LANGSAM = 24                     # ms: Mindestzeiten bei 60 Bildern/s
MENUE_KOPF = re.compile(r"interaktionsmen|interaction\s*menu", re.I)

# Makro -> der Menüpunkt (Lib/gta-index.json) für jedes Enter
WEGE = {
    "f1": ("health", "snacks"), "f2": ("health", "armor"), "f3": ("vehicles", "vehicle_store"),
    "f5": ("special", "kosatka", "moonpool"), "f6": ("special", "kosatka", "kosatka_storage", "moonpool_store"),
    "tueren": ("vehicles", "options", "doors"),
    "mk2": ("special", "terrorbyte", "mk2_request"), "terrorbyte": ("special", "terrorbyte", "terrorbyte_request"),
    "moc": ("special", "moc", "moc_request"), "avenger": ("special", "avenger", "avenger_request"),
    "kosatka": ("special", "kosatka", "kosatka_request"), "labor": ("special", "acidlab", "acidlab_request"),
}


class Halt(Exception):
    """Abgebrochen oder GTA ist nicht mehr vorne"""


class NichtDa(Exception):
    """Der Menüpunkt steht nicht im Menü"""


_sprache_von = {}                # GTA-Fenster -> spricht es Deutsch oder Englisch? Ändert sich nur mit einem Neustart


class Gesperrt(Exception):
    """GTA lässt den Punkt gerade nicht zu; der Text ist GTAs eigene Begründung"""


class Gang:
    """Ein Durchlauf. weiter() -> darf es noch weitergehen?"""

    def __init__(self, g, weiter):
        self.g, self._weiter = g, weiter
        self.mindest = LANGSAM if timings.fps_jetzt() == "60" else 0
        self.sieht = ocr.bereit()
        um = clock.jetzt()
        gtalist.bild(g)
        self.blick_ms = clock.jetzt() - um               # so lange dauert ein Blick auf den Bildschirm (5 ms, ohne Monitor bis 150)

    # --- Tasten ---------------------------------------------------------------------------------------------------
    def pruefen(self) -> None:
        if not (self._weiter() and winapi.ist_aktiv(self.g)):
            raise Halt

    def taste(self, name: str, halten: float, pause: float) -> None:
        self.pruefen()
        t = timings.TASTEN[name]
        unten = self.mindest if self.sieht else max(BLIND_PAUSE, self.mindest)
        sendkeys.send(t, False)
        clock.schlafen(max(halten, unten))
        sendkeys.send(t, True)
        clock.schlafen(max(pause, unten))

    # --- Sehen ----------------------------------------------------------------------------------------------------
    def offen(self) -> bool:
        return gtalist.offen(self.g)

    def _bis(self, pruefung, ms: float):
        ende = clock.jetzt() + ms
        while True:
            self.pruefen()
            w = pruefung()
            if w or clock.jetzt() >= ende:
                return w
            clock.schlafen(3)

    def zu(self, hoechstens: int = 8) -> None:
        """Alle Menüs und das Handy schließen, nur solange wirklich etwas offen ist"""
        for nr in range(hoechstens):
            self.pruefen()
            x = gtalist.bild(self.g)
            if x is None or gtalist.balken(*x) is None and not gtastate.handy_schnell(self.g):
                if nr:
                    clock.schlafen(NACH_ZU)
                return
            vorher = gtalist.kopf(*x)
            for _ in range(3):                               # so tief ist man meist; im Spiel macht die Rücktaste nichts
                self.taste("BackSpace", 14, 14)
            self._bis(lambda v=vorher: self._neu(v, auch_zu=True) and not self.offen(), 120)

    def _neu(self, vorher, auch_zu: bool = False) -> bool:
        """Ist ein anderes Menü zu sehen als auf dem Abdruck vorher?"""
        x = gtalist.bild(self.g)
        return gtalist.anders(vorher, gtalist.kopf(*x)) and (auch_zu or gtalist.balken(*x) is not None)

    def auf(self, halten: float) -> bool:
        """M drücken, bis das Interaktionsmenü da ist. Nimmt GTA es nicht an, läuft es gerade mit weniger Bildern: dann länger drücken"""
        ende = clock.jetzt() + MENUE_MAX
        while clock.jetzt() < ende:
            self.taste("M", halten, 0)
            if self._bis(self.offen, NOCHMAL + 2 * self.blick_ms):
                return True
            self.mindest = max(LANGSAM, self.mindest)
        return False

    def zeile(self) -> str:
        x = gtalist.bild(self.g)
        return gtalist.name(*x) if x else ""

    def grund(self) -> str:
        """Was GTA unter dem Menü schreibt"""
        x = gtalist.bild(self.g)
        return gtalist.hinweis(*x) if x else ""

    def auf_zeile(self, id_: str) -> None:
        """Steht die Markierung auf diesem Punkt? Sonst dorthin gehen, notfalls einmal durch das ganze Menü."""
        namen = gtaindex.namen(id_)
        if self._bis(lambda: gtalist.passt(self.zeile(), namen), RUHIG + 2 * self.blick_ms):
            return
        if self.offen() and not self.zeile():
            return                                           # Zeile da, aber nicht zu lesen: der Zahl der Tasten glauben
        gesehen = []
        while len(gesehen) < 30:
            t = gtalist.flach(self.zeile())
            if gesehen and t and t == gesehen[0] and len(gesehen) > 2:
                break
            gesehen.append(t)
            self.taste("Down", 16, 45)
            if gtalist.passt(self.zeile(), namen):
                protokoll(f"Menü: „{namen[0]}“ stand woanders, gefunden nach {len(gesehen)}x runter")
                return
        raise NichtDa(namen[0])

    def enter(self, halten: float, pause: float, warten: bool) -> None:
        """Enter; warten: erst weiter, wenn das Untermenü zu sehen ist"""
        vorher = gtalist.kopf(*gtalist.bild(self.g)) if warten else None
        self.taste("Enter", halten, pause)
        if warten:
            self._bis(lambda: self._neu(vorher), 400)

    # --- ganze Folge ------------------------------------------------------------------------------------------------
    def spielen(self, schritte: list, weg: tuple) -> None:
        """schritte wie in Lib/timings.py; weg = Menüpunkt je Enter, leer = eigene Folge, dann ohne Nachsehen vor Enter.
        Erst im Eiltempo: Die Pfeiltasten gehen schon raus, während das Untermenü noch aufgeht. Passt danach eine Zeile nicht, war das
        PC oder GTA gerade zu langsam: alles zu und einmal in Ruhe, jedes Untermenü abgewartet."""
        try:
            self._spielen(schritte, weg, warten=not weg)
        except NichtDa as e:
            if not weg:
                raise
            protokoll(f"Menü: „{e}“ nicht gefunden, einmal langsamer")
            self.zu()
            self.mindest = max(LANGSAM, self.mindest)
            self._spielen(schritte, weg, warten=True)

    def _spielen(self, schritte: list, weg: tuple, warten: bool) -> None:
        im_menue, enter = False, 0
        for nr, (name, n, halten, pause) in enumerate(schritte):
            if name == "BackSpace" and self.sieht:
                self.zu()
                im_menue = False
                continue
            if name == "M" and self.sieht and not im_menue:
                if not self.auf(halten):
                    raise NichtDa("Interaktionsmenü")
                im_menue = True
                if weg and not self._sprache():
                    weg, self.sieht = (), False
                continue
            for i in range(n):
                if name == "Enter" and self.sieht and im_menue:
                    if enter < len(weg):
                        self.auf_zeile(weg[enter])
                    enter += 1
                    if weg and enter == len(weg):
                        x = gtalist.bild(self.g)
                        if gtalist.gesperrt(*x):
                            raise Gesperrt(self.grund())
                    self.enter(halten, pause, warten and (i < n - 1 or any(s[0] not in ("BackSpace", "") for s in schritte[nr + 1:])))
                elif name:
                    self.taste(name, halten, pause)
                else:
                    self.pruefen()
                    clock.schlafen(pause)

    def _sprache(self) -> bool:
        """Deutsches oder englisches GTA? Die Kopfzeile steht direkt über der ersten Zeile."""
        if self.g not in _sprache_von:
            x = gtalist.bild(self.g)
            y = gtalist.balken(*x)
            if y is None:
                return False
            _sprache_von[self.g] = bool(MENUE_KOPF.search(gtalist.zeile(*x, y - gtalist.ZEILE * x[1])))
            protokoll(f"Menü: GTA spricht {'Deutsch oder Englisch' if _sprache_von[self.g] else 'eine andere Sprache – Makros laufen ohne Nachsehen'}")
        return _sprache_von[self.g]
