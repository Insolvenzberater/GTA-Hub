"""Der GTA-Index (Wunsch 02.01.: „ich will die Daten von jedem Menü in GTA indexen“): welcher Punkt in welchem Menü steht, auf Deutsch
und Englisch, und wie schnell GTA reagiert. Liegt in Lib/gta-index.json; anzusehen unter Einstellungen > Hub > GTA-Index."""
import functools
import json
import os

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "gta-index.json")


@functools.lru_cache(maxsize=1)
def laden() -> dict:
    with open(DATEI, encoding="utf-8") as f:
        return json.load(f)


@functools.lru_cache(maxsize=1)
def _alle() -> dict:
    erg = {}

    def geh(liste):
        for k in liste:
            erg[k["id"]] = (k["de"], k["en"])
            geh(k.get("items", ()))
    geh(laden()["menus"])
    return erg


def namen(id_: str) -> tuple:
    """(Deutsch, Englisch) eines Menüpunkts"""
    return _alle()[id_]


def ms(id_: str) -> int:
    return int(laden()["ms"][id_])
