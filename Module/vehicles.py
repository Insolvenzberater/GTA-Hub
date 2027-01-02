"""Fahrzeugwerte und Klassen für „Autos → Klassen“ (Wunsch 24.12.): ordnet die eingelesenen Autos den Messwerten aus
Lib/vehicles.json zu (gebaut von Lib/build_vehicles.py; Werte von Broughy1322 und metoxys)."""
import difflib
import json
import os
import re
import unicodedata

from Lib import language
from Lib.language import ue

DATEI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Lib", "vehicles.json")
MEILE = 1.609344
# Klassen in Anzeige-Reihenfolge, wie GTA sie auf Deutsch nennt
KLASSEN = {"Supers": "Supersportwagen", "Sports": "Sportwagen", "Sports Classics": "Klassische Sportwagen",
           "Muscle": "Muscle-Cars", "Motorcycles": "Motorräder", "Off-Road": "Geländewagen", "SUVs": "SUVs",
           "Sedans": "Limousinen", "Coupes": "Coupés", "Compacts": "Kompaktwagen", "Drift": "Drift",
           "Open Wheel": "Formelwagen", "Vans": "Vans", "Emergency": "Einsatzfahrzeuge", "Military": "Militär",
           "Commercial": "Lastwagen", "Industrial": "Industrie", "Utility": "Nutzfahrzeuge", "Service": "Service",
           "Cycles": "Fahrräder", "": "Nicht erkannt"}
# Kennung: (Spalte, groß = gut)
# „v“ ist immer das Schnellste, was das Auto kann: gibt es den HSW-Umbau, zählt der (1.2.5, Wunsch 24.12.: der Reever stand
# vor dem Banshee GTS, weil HSW nicht mitzählte). „o“ = ohne HSW, bei allen anderen derselbe Wert.
WERTE = {"v": ("Top-Speed", True), "r": ("Runde", False), "b": ("0–60 mph", False), "w": ("Bremsweg", False),
         "g": ("Kurvengrip", True), "o": ("Ohne HSW", True), "s": ("Sitze", True), "p": ("Preis", True)}
# GTA nennt es in der Garage anders als in den Spieldateien
ANDERS = {"monstertruck": "The Liberator"}
# 1.3.15 (Wunsch 26.12.: kann man es noch kaufen?): Reihenfolge = leicht zu bekommen zuerst
ZU_HABEN = {"k": "kaufbar", "s": "nur Straße", "u": "Umbau", "f": "freischalten", "d": "nur dabei", "e": "zeitweise",
            "x": "unverkäuflich"}
NUR = {"mission": "nur Missionen", "story": "nur Story"}
FIRMEN = {"Warehouse": "Fahrzeuglager", "Facility": "Untergrund-Einrichtung", "Nightclub": "Nachtclub", "Arena": "Arena-Werkstatt",
          "Freakshop": "Freakshop", "Bail Office": "Kautionsbüro", "Salvage Yard": "Schrotthandel", "Bunker": "Bunker", "MOC": "MOC"}
LAEDEN = {"SSASA": "Southern S. A. Super Autos", "L.Motorsport": "Legendary Motorsport", "Warstock": "Warstock Cache & Carry",
          "P and M": "Pedal and Metal Cycles", "Benny's": "Benny's Original Motor Works", "ArenaWar": "Arena War"}
_autos = _namen = None
_stand = ""


def schluessel(name: str) -> str:
    """Vergleichsform. Die Texterkennung verwechselt 0/O und 1/I/l („GPI“, „IOF Widebody“, „Cyclone 11“)."""
    t = unicodedata.normalize("NFKD", (name or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t).translate(str.maketrans("ilo", "110"))


def alle() -> list:
    global _autos, _namen, _stand
    if _autos is None:
        try:
            with open(DATEI, encoding="utf-8") as f:
                d = json.load(f)
            _autos, _stand = d["autos"], d.get("stand", "")
        except (OSError, ValueError, KeyError):
            _autos = []
        for e in _autos:                                 # in der Datei: v = ohne Umbau, hv = mit HSW
            if "v" in e:
                e["o"] = e["v"]
            if e.get("hv", 0) > e.get("v", 0):
                e["v"] = e["hv"]
        _namen = {}
        for stufe in ("n", "d", "a"):                    # eigener Name vor deutschem vor Nebennamen
            for e in _autos:
                for n in ([e[stufe]] if stufe != "a" else e.get("a", [])) if stufe in e else []:
                    _namen.setdefault(schluessel(n), []).append(e)
    return _autos


_ZUSTAND = re.compile(r"\s*\(\s*(?:(zers\w*|destr\w*)|(beschlag\w*|impound\w*))\s*\)?\s*$", re.IGNORECASE)


def zustand(name: str) -> str:
    """„MonstroCiti (zerstört)“ -> "zerstört" (muss erst zur Versicherung), sonst "" – GTA hängt das an den Namen."""
    m = _ZUSTAND.search(name or "")
    return "" if not m else "zerstört" if m.group(1) else "beschlagnahmt"


def ohne_zustand(name: str) -> str:
    return _ZUSTAND.sub("", name or "")


def _ein_fehler(a: str, b: str) -> bool:
    """Höchstens ein Zeichen anders, zu viel oder zu wenig (andere Ziffern sind ein anderes Auto)."""
    if abs(len(a) - len(b)) > 1 or re.findall("[2-9]", a) != re.findall("[2-9]", b):
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    return a[i + (len(a) >= len(b)):] == b[i + (len(b) >= len(a)):]


def _aehnlich(k: str) -> list:
    """1.2.10: Schlüssel, die mit einem Lesefehler gemeint sein können („Scramje“, „KhanjalE“, „Cerberus (Apokalyp“) –
    nur, wenn alle dasselbe Auto sind."""
    if len(k) < 6:
        return []
    for passt_so in (lambda n: _ein_fehler(k, n), lambda n: k in n):
        nah = [n for n in _namen if passt_so(n)]
        if nah:
            return nah if len({id(_namen[n][0]) for n in nah}) == 1 else []
    return []


def richtig(name: str) -> str:
    """Verlesener Name -> richtig geschrieben, wenn eindeutig ist, welches Auto gemeint ist. Sonst unverändert."""
    alle()
    rein = ohne_zustand(name)
    k = schluessel(rein)
    if k in _namen:                                      # nur Abstände oder Großschreibung verlesen („Reeve r“, „WeeviL“)
        e = _namen[k][0]
        gut = next((n for n in [e.get("d"), e["n"], *e.get("a", [])] if n and schluessel(n) == k), "")
        return gut + (name or "")[len(rein):] if gut else name
    nah = [] if k in _namen else _aehnlich(k)
    if not nah and k not in _namen and len(k) >= 6:      # ein Buchstabe fehlt („Toreado“), und es passt nur ein Auto
        nah = difflib.get_close_matches(k, _namen, n=2, cutoff=0.92)
        nah = nah if len(nah) == 1 else []
    if not nah:
        return name
    e = _namen[nah[0]][0]
    gut = next(n for n in [e.get("d"), e["n"], *e.get("a", [])] if n and schluessel(n) in nah)
    return gut + (name or "")[len(rein):]


def finde(name: str):
    """Eingelesener Name -> Eintrag oder None (lieber keiner als der falsche)."""
    alle()
    name = ohne_zustand(name)
    k = schluessel(ANDERS.get(schluessel(name).translate(str.maketrans("10", "lo")), "") or ANDERS.get((name or "").strip().lower(), name))
    treffer = _namen.get(k) or next((_namen[n] for n in _aehnlich(k)), None)
    if not treffer and len(k) >= 7:                      # ein Buchstabe falsch gelesen – nur, wenn es eindeutig ist
        nah = difflib.get_close_matches(k, _namen, n=2, cutoff=0.92)
        if len(nah) == 1 or nah and _namen[nah[0]][0] is _namen[nah[1]][0]:
            treffer = _namen[nah[0]]
    if not treffer:
        return None
    # „Remus“ gibt es auch als Drift-Umbau mit gleichem Namen – das normale Auto nehmen
    return next((e for e in treffer if e["k"] != "Drift"), treffer[0])


def name(e: dict) -> str:
    return e.get("d") or e["n"] if language.aktiv != "en" else e["n"]


def klasse(k: str) -> str:
    return ue(KLASSEN.get(k, k)) if language.aktiv != "en" or not k else {"Supers": "Super"}.get(k, k)


def hsw(e) -> bool:
    """Gilt der Top-Speed nur mit dem Umbau bei Hao's Special Works?"""
    return bool(e) and "hv" in e and e["v"] == e["hv"]


def geschaetzt(e, wert: str) -> bool:
    """1.2.7: Hat das niemand gemessen? Dann ist der Wert aus den Fahrwerten des Spiels hochgerechnet („≈“)."""
    return bool(e) and ("v" if wert == "o" else wert) in e.get("~", "")


def text(e, wert: str) -> str:
    """Wert schön geschrieben („223 km/h“, „0:58,8“, „3.090.000 $“), „≈“ = geschätzt, „–“ = gibt es nicht."""
    x = (e or {}).get(wert)
    if x is None:
        return ue("nicht käuflich") if e and wert == "p" and "q" in e else \
            ue("zu langsam") if e and wert in ("b", "w") and "lahm" in e else "–"
    de = language.aktiv != "en"
    if geschaetzt(e, wert):
        return "≈ " + text({k: w for k, w in e.items() if k != "~"}, wert)
    if wert in ("v", "o"):
        return (f"{x:.0f} km/h" if de else f"{x / MEILE:.0f} mph") + (" HSW" if wert == "v" and hsw(e) else "")
    if wert == "r":
        t = f"{int(x // 60)}:{x % 60:04.1f}"
    elif wert == "b":
        t = f"{x:.1f} s"
    elif wert == "w":
        t = f"{x:.1f} m"
    elif wert == "g":
        t = f"{x:.2f} g"
    elif wert == "p":
        if not x:
            return ue("kostenlos")
        return f"{x:,} $".replace(",", ".") if de else f"${x:,}"
    else:
        return str(x)
    return t.replace(".", ",") if de else t


def _datum(iso: str) -> str:
    j, m, t = iso.split("-")
    return f"{t}.{m}.{j}" if language.aktiv != "en" else f"{t} {'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split()[int(m) - 1]} {j}"


def _monat(iso: str) -> str:
    n = int(iso[5:7]) - 1
    return ("January February March April May June July August September October November December" if language.aktiv == "en" else
            "Januar Februar März April Mai Juni Juli August September Oktober November Dezember").split()[n] + " " + iso[:4]


def zu_haben(e, genau: bool = False) -> str:
    """Spalte „Zu haben“: „kaufbar“, „zeitweise“, „mit Nachtclub“, „nur Missionen“ …
    genau (großes Feld): dazu das nötige Unternehmen oder wann es das zuletzt gab"""
    z = (e or {}).get("z")
    if not z:
        return "–"
    firma = ue(FIRMEN[e["zs"]]) if e.get("zs") in FIRMEN else ""
    if z == "d" and firma:
        return ue("mit {1}", firma)
    t = ue(NUR.get(e.get("zo"), ZU_HABEN[z]) if z == "x" else ZU_HABEN[z])
    if genau and z == "k" and firma:
        return t + " · " + ue("braucht {1}", firma)
    if genau and z == "e":
        return t + " · " + ue("zuletzt {1}", _monat(e["zd"]))
    return t


def zu_haben_text(e) -> str:
    """Dasselbe als ganzer Satz für den Hinweis am Mauszeiger."""
    z, wo = (e or {}).get("z"), (e or {}).get("zo", "")
    if not z:
        return ""
    if z == "k":
        t = ue("Kaufbar bei {1}", LAEDEN.get(wo, wo))
        if e.get("zs") in FIRMEN:
            t += ue(" – du brauchst dafür: {1}", ue(FIRMEN[e["zs"]]))
    elif z == "e":
        t = ue("Aus dem Shop genommen, kommt aber zeitweise zurück – zuletzt am {1}", _datum(e["zd"]))
    elif z == "s":
        t = ue("In keinem Shop: steht nur an bestimmten Orten") if wo else ue("In keinem Shop: fährt nur auf der Straße herum")
    elif z == "u":
        werkstatt = {"LSCM Workshop": "LS Car Meet", "MOC Workshop": "MOC", "Arena Workshop": ue("Arena-Werkstatt")}.get(wo, "Benny's")
        aus = next((x for x in alle() if x["n"] == e.get("zb")), None)
        t = ue("Umbau aus {1} ({2})", name(aus) if aus else e.get("zb") or "?", werkstatt)
        if aus and aus.get("z") not in (None, "k"):
            t += "\n" + name(aus) + ": " + zu_haben_text(aus).split("\n")[0]
        return t + _stand_text() if "\n" not in t else t
    elif z == "f":
        art, _, stufe = wo.rpartition(" ")
        art, stufe = (art, stufe) if stufe.isdigit() else (wo, "")
        t = {"Arena Levels": ue("Freischalten: Arena War, Stufe {1}", stufe) if stufe else ue("Freischalten: Arena War"),
             "Career Progress": ue("Freischalten: Karriere-Fortschritt"), "Lucky Wheel": ue("Nur am Glücksrad im Casino"),
             "Casino Missions": ue("Freischalten: Casino-Missionen")}.get(art, ue("freischalten"))
    elif z == "d":
        t = ue("Nicht einzeln im Shop: bekommst du über dein Unternehmen ({1})", ue(FIRMEN.get(e.get("zs"), "Unternehmen")))
    else:
        t = {"mission": ue("Gibt es nur in Missionen, nicht zum Behalten"),
             "story": ue("Gibt es nur im Story-Modus")}.get(wo, ue("Kommt in GTA Online vor, aber kein Shop verkauft es"))
        gleich = next((x for x in alle() if x["n"] == e["n"].split(" (")[0] and x is not e and x.get("z") == "k"), None)
        if gleich:
            t += " – " + ue("kaufen kannst du: {1}", name(gleich))
    return t + _stand_text()


def _stand_text() -> str:
    return " " + ue("(Stand {1})", _datum(_stand)) if _stand else ""


def meine(ab: dict) -> list:
    """Eingelesene Autos -> [{"e": Eintrag oder None, "name", "orte": [((Garage, Etage, Platz), Text)]}],
    jedes Modell einmal."""
    erg = {}
    for g in ab.get("garagen", []):
        ort = g.get("name") or ue("Garage {1}", g["nr"])
        etagen = g.get("etagen") or []
        for enr, e in (enumerate(etagen, start=1) if etagen else [(0, g)]):
            for i, a in enumerate(e.get("plaetze") or e.get("autos") or [], start=1):
                if not a:
                    continue
                f = finde(a)
                x = erg.setdefault(a if f is None or f.get("a") else f["n"], {"e": f, "name": a, "orte": []})
                wo = f"{ort} · {e.get('name') or ue('Etage {1}', enr)}" if enr else ort
                x["orte"].append(((g["nr"], enr, i), f"{wo} · {ue('Platz {1}', i)}"))
    return list(erg.values())


def _schlicht(t: str) -> str:
    t = unicodedata.normalize("NFKD", (t or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", t)


def sucht(suche: str) -> bool:
    """Steht im Suchfeld etwas, wonach man suchen kann (nicht nur Leerzeichen oder Striche)?"""
    return bool(_schlicht(suche))


def passt(suche: str, *texte) -> bool:
    """1.2.9 (Wunsch 24.12.): Kommt jedes gesuchte Wort in einem der Texte vor? Akzente, Striche und Leerzeichen sind
    egal; ab 4 Zeichen auch die Verwechslungen der Texterkennung (0/O, 1/I/l)."""
    glatt = [_schlicht(t) for t in texte if t]
    grob = [schluessel(t) for t in texte if t]

    def da(wort: str) -> bool:
        w = _schlicht(wort)
        return any(w in t for t in glatt) or len(w) >= 4 and any(schluessel(w) in t for t in grob)

    return da(suche) or all(da(w) for w in suche.split())


def auto_texte(name: str, e=None) -> list:
    """Alles, wonach man ein Auto suchen kann: gelesener Name, deutscher und englischer Name, Marke."""
    e = e or {}
    return [name, e.get("n"), e.get("d"), e.get("h"), " ".join(x for x in (e.get("h"), e.get("n")) if x), *e.get("a", []),
            zu_haben(e) if e.get("z") else ""]


def zeilen(ab: dict, nur_meine: bool, k=None, suche: str = "") -> list:
    """Zeilen der Übersicht: [{"e", "name", "orte"}]; k = Klasse oder None für alle; suche = Auto, Marke oder Garage."""
    m = meine(ab)
    if not nur_meine:
        # je Eintrag alle Fassungen, die man hat (Arena-Autos gibt es in drei)
        da = {}
        for x in m:
            if x["e"]:
                da.setdefault(x["e"]["n"], []).extend(x["orte"])
        m = [{"e": e, "name": name(e), "orte": da.get(e["n"], [])} for e in alle()] \
            + [x for x in m if not x["e"]]
    if sucht(suche):
        m = [x for x in m if passt(suche, *auto_texte(x["name"], x["e"]), *(o[1].rsplit(" · ", 1)[0] for o in x["orte"]))]
    return [x for x in m if k is None or (x["e"]["k"] if x["e"] else "") == k]


def zaehlen(ab: dict, nur_meine: bool, suche: str = "") -> list:
    """[(Klasse, Anzahl)] in Anzeige-Reihenfolge, nur belegte. Meine: jedes Auto zählt (drei Vigilante = 3)."""
    n = {}
    for x in zeilen(ab, nur_meine, None, suche):
        k = x["e"]["k"] if x["e"] else ""
        n[k] = n.get(k, 0) + (len(x["orte"]) if nur_meine else 1)
    return [(k, n[k]) for k in KLASSEN if k in n]


def sortiert(z: list, wert: str, umgekehrt: bool = False) -> list:
    """Bestes zuerst (umgekehrt: schlechtestes); ohne Messwert immer ganz unten. wert „n“ = nach Name."""
    nach = lambda x: x["name"].lower()
    if wert == "n":
        return sorted(z, key=nach, reverse=umgekehrt)
    if wert == "z":                                      # leicht zu bekommen zuerst, Event: zuletzt dagewesene zuerst
        rang = {k: i for i, k in enumerate(ZU_HABEN)}
        mit = sorted((x for x in z if (x["e"] or {}).get("z")), key=nach)
        mit.sort(key=lambda x: x["e"].get("zd", ""), reverse=not umgekehrt)
        mit.sort(key=lambda x: rang[x["e"]["z"]], reverse=umgekehrt)
        return mit + sorted((x for x in z if not (x["e"] or {}).get("z")), key=nach)
    mit = sorted((x for x in z if x["e"] and x["e"].get(wert) is not None), key=nach)
    mit.sort(key=lambda x: x["e"][wert], reverse=WERTE[wert][1] != umgekehrt)
    return mit + sorted((x for x in z if x not in mit), key=nach)
