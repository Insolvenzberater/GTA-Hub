"""Maße des Hub-Fensters und die Grundlage jeder Seite. Gebaut wird in festen Pixeln für die Größe, die gerade gilt; zieht man am
Rand, baut sich das Fenster neu (window.py). Die Seiten selbst stehen je in einer eigenen Datei (…page.py)."""
from PySide6.QtWidgets import QApplication, QWidget

from . import ini, language
from .cards import Karte, Knopf
from .language import ue
from .ui import A, F, MODERN, Text

# Fenstergröße (Einstellungen -> Hub, Wunsch 12.12.). "klein" = das Fenster bis 1.0.0. In den großen bleiben Schrift,
# Knöpfe und Felder so groß wie dort, dazu kommt Freiraum – nur Listen und Textfelder wachsen mit (nicht strecken).
GROESSEN = {"klein": (860, 620), "mittel": (1600, 900), "gross": (1920, 1080)}
GAP = 11


MIN_B, MIN_H = GROESSEN["klein"]
TB = 32                                  # 1.1.1: Höhe der eigenen Titelleiste (über dem Layout)


def stufe(b: int, h: int) -> str:
    """1.1.0: frei gezogenes Fenster -> welche Layout-Stufe (Schrift, Abstände) passt."""
    if b < 1300 or h < 840:
        return "klein"
    return "gross" if b >= 1880 and h >= 1040 else "mittel"


def masse_setzen(name: str, masse: tuple = None) -> None:
    """Maße für das nächste Bauen setzen (das offene Fenster bleibt, bis es neu gebaut wird).
    masse = (Breite, Höhe) eines frei gezogenen Fensters – dann wählt stufe() die Layout-Werte."""
    global GROESSE, BREITE, HOEHE, CX, CW, SP, GW, X1, X2, X3, HALB, XH, BY, OBEN
    if masse:
        BREITE, HOEHE = max(MIN_B, int(masse[0])), max(MIN_H, int(masse[1]))
        GROESSE = stufe(BREITE, HOEHE)
    else:
        GROESSE = name if name in GROESSEN else "mittel"
        BREITE, HOEHE = GROESSEN[GROESSE]
    klein = GROESSE == "klein"
    CX = 204 if klein else 234                      # Inhalt beginnt rechts der Navigation
    CW = BREITE - CX - (28 if klein else 56)        # volle Breite: Listen, Textfelder
    _spalten()
    BY = HOEHE - (108 if klein else 132)            # y der Knopf-Reihe unten
    OBEN = 18 if klein else 34                      # y der Seitentitel


def einruecken(rand: int) -> None:
    """Der Inhalt der nächsten Seite liegt in einem Feld und rückt dafür ein; 0 = wieder normal"""
    global CX, CW
    CX, CW = CX + rand - Seite.einzug, CW - 2 * (rand - Seite.einzug)
    Seite.einzug = rand
    _spalten()


def _spalten() -> None:
    """Aus CX und CW: die Spalten"""
    global SP, GW, X1, X2, X3, HALB, XH
    # 3 Spalten über die ganze Breite – auch groß (12.12.: eine leere rechte Hälfte sah „leer“ aus).
    # Nur die Breite wächst mit, Knopfhöhen und Schrift bleiben wie im kleinen Fenster.
    SP = (CW - 2 * GAP) // 3                        # Spalte: Knöpfe, Kacheln
    GW = 3 * SP + 2 * GAP                           # Breite der 3 Spalten
    X1, X2, X3 = CX, CX + SP + GAP, CX + 2 * (SP + GAP)
    HALB = (CW - 8) // 2                            # 2er-Knopfreihe
    XH = CX + HALB + 8                              # x des 2. Knopfs darin


def je(klein, sonst, gross=None):
    """Layout-Wert: der alte für 860 x 620, sonst der für 1600 x 900 (und 1920 x 1080, wenn nicht eigens
    angegeben). Die großen Werte verteilen die Zeilen über die ganze Höhe, statt unten Fläche frei zu lassen."""
    if GROESSE == "klein":
        return klein
    return gross if gross is not None and GROESSE == "gross" else sonst


def groesse_text(name: str) -> str:
    b, h = GROESSEN[name]
    return f"{b} × {h}"


def groesse_passt(name: str) -> bool:
    """Passt das Fenster samt Titelleiste auf den Hauptbildschirm (ohne Taskleiste)?"""
    b, h = GROESSEN[name]
    geo = QApplication.primaryScreen().availableGeometry()
    return b <= geo.width() and h + 40 <= geo.height()


def groesse_laden() -> None:
    """Gespeicherte Größe; passt sie nicht (anderer Bildschirm), die größte, die passt."""
    try:                                                 # 1.1.0: frei gezogene Größe
        b, h = (int(v) for v in ini.lesen(language.INI, "Hub", "Fenstermasse", "").split(","))
        geo = QApplication.primaryScreen().availableGeometry()
        if b <= geo.width() and h + 40 <= geo.height():
            masse_setzen("", (b, h))
            return
    except ValueError:
        pass
    name = ini.lesen(language.INI, "Hub", "Fenstergroesse", "mittel")
    reihe = ["gross", "mittel", "klein"]
    if name not in reihe:
        name = "mittel"
    for n in reihe[reihe.index(name):]:
        if groesse_passt(n) or n == "klein":
            name = n
            break
    masse_setzen(name)


masse_setzen("mittel")
AKZENT = {"crew": F.TUERKIS, "cashflow": F.GRUEN, "arena": F.TUERKIS, "makros": F.BLAU, "autos": F.ORANGE_HELL, "heist": F.GELB,
          "antisave": F.ROT, "konten": F.GELB, "bot": F.TUERKIS,
          "einstellungen": F.ORANGE}


class Seite(QWidget):
    """Eine Seite rechts neben der Navigation (Koordinaten wie im ganzen Fenster)."""
    OX = 186
    einzug = 0                                       # so weit ist der Inhalt gerade eingerückt (HubFenster._im_feld)

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setGeometry(self.OX, 0, BREITE - self.OX, HOEHE)
        self.hide()

    def text(self, x, y, w, h, text="", **k) -> Text:
        if k.get("bg") and k.get("ausrichtung") == "mitte" and h:   # 1.1.0: Flächen mit mittigem Text = Knöpfe
            return Knopf(self, x - self.OX, y, w, h, text, **k)
        return Text(self, x - self.OX, y, w, h, text, **k)

    def knopf(self, x, y, w, text, bg, fg=F.WEISS, hoch=44, groesse=10) -> Text:
        return Knopf(self, x - self.OX, y, w, hoch, text, groesse=groesse, gewicht=700, fg=fg, bg=bg,
                     ausrichtung="mitte", mitte=True)

    def karte(self, x, y, w, h, titel="", symbol="", akzent=None, klickbar=False) -> Karte:
        return Karte(self, x - self.OX, y, w, h, titel, symbol, akzent, klickbar)

    def label(self, x, y, w, text) -> Text:
        return Text(self, x - self.OX, y, w, None, text, groesse=8, gewicht=600, fg=F.LEISE)

    def titel(self, text, unter="", akzent=F.GRUEN, zurueck=None) -> None:
        """Seitenkopf: Akzentstrich, Titel, eine Zeile darunter. zurueck = (Text, Seite) -> Pfeil links
        neben dem Titel (Wunsch 24.12.: nicht mehr rechts oben)."""
        links, breit = CX - self.einzug, CW + 2 * self.einzug
        strich = Text(self, links - 14 - self.OX, OBEN + 6, 4, 38, "")
        if MODERN:                                       # 1.1.34: auf jeder Seite derselbe Strich im Farbverlauf
            strich.setStyleSheet(f"background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #{A.H1}, "
                                 f"stop:1 #{A.H2}); border-radius: 2px;")
        else:
            strich.setStyleSheet(f"background: #{akzent}; border-radius: 2px;")
        x = links + 52 if zurueck else links
        t = self.text(x, OBEN, breit - (x - links), None, text, groesse=18, gewicht=800, fg=F.TEXT)
        if unter:
            self.text(x, OBEN + t.height(), breit - (x - links), None, unter, groesse=9, fg=F.GEDIMMT)
        if zurueck:
            k = Knopf(self, links - self.OX, OBEN + 5, 40, 40, "⬅", groesse=13, gewicht=700,
                      fg=F.TEXT, bg=F.BG2, ausrichtung="mitte", mitte=True)
            if callable(zurueck):                            # 1.3.5: je nachdem, von wo man kam
                k.setToolTip(ue("Zurück"))
                k.geklickt.connect(zurueck)
            else:
                k.setToolTip(ue("Zurück: {1}", zurueck[0]))
                k.geklickt.connect(lambda: self.parent().seite_zeigen(zurueck[1]))

    def fuss(self, text) -> Text:
        """1.1.0: keine Fußzeilen-Erklärungen mehr (was man nicht direkt versteht, ist schlechte Oberfläche)."""
        t = self.text(CX, HOEHE - je(34, 46), CW, None, "", groesse=8, fg=F.LEISE)
        t.hide()
        return t
