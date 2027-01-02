"""Seite „Heist“ (Wunsch 02.01.): nur, was man beim Heist wirklich braucht. Die Taste selbst steht in Lib/hubkeys.py und wird auf der
Seite Hotkeys geändert."""
from . import hubkeys
from .language import ue
from .startparts import Gruppe, Klein
from .ui import F, schrift, zeilenhoehe


def HeistSeite(fenster, je, cx: int, gw: int, y: int, akzent):
    from .window import Seite

    class _Seite(Seite):
        def __init__(self):
            super().__init__(fenster)
            self.titel("Heist", ue("Notausstieg für Criminal Mastermind"), akzent)
            ch, hoch = je(30, 34), je(84, 92)
            Gruppe(self, cx - self.OX, y, gw, 0, hoch, 1)
            self.taste = Klein(self, 0, y + (hoch - ch) // 2, ch, " ", "⌨", gr=je(9, 10))
            self.taste.setToolTip(ue("Taste ändern"))
            self.taste.geklickt.connect(lambda: fenster.taste_zeigen("panik"))
            b, nh = gw - 16 - je(140, 170), zeilenhoehe(schrift(je(11, 12.5), 800))
            self.text(cx + 16, y + 12, b, nh, ue("GTA sofort schließen"), groesse=je(11, 12.5), gewicht=800, fg=F.WEISS)
            self.text(cx + 16, y + 15 + nh, b, hoch - nh - 19, ue(
                "Stirbt jemand, drück die Taste: GTA ist im selben Moment zu. War GTA schneller mit dem Speichern, hilft das nicht mehr."),
                groesse=je(9, 10), fg=F.GEDIMMT, umbruch=True)

        def akt(self) -> None:
            self.taste.beschriften(hubkeys.text("panik") or ue("keine Taste"))
            self.taste.move(cx + gw - 14 - self.taste.width() - self.OX, self.taste.y())
    return _Seite()
