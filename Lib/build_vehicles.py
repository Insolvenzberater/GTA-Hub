"""Fahrzeugwerte für „Autos → Klassen“ (Lib/vehicles.json) – nur beim Veröffentlichen gebraucht, der Hub liest
nur die fertige Datei.

  python Lib/build_vehicles.py            Quellen frisch holen und Datei schreiben
  python Lib/build_vehicles.py ORDNER     schon geholte Quellen aus ORDNER nehmen (key/lap/extra/mess.csv, spiel.json, handling.json)

Quellen (öffentlich): Broughy1322 – Klasse, Höchstgeschwindigkeit, Rundenzeit, Preis, Sitze; metoxys – 0–60 mph,
Bremsweg, Kurvengrip; DurtyFree/gta-v-data-dumps – deutsche Namen und Fahrwerte aus den Spieldateien.

1.2.7 (Wunsch 24.12.: „für jeden Wagen einen Wert“): Was niemand gemessen hat, wird geschätzt und in "~" vermerkt
(Anzeige „≈“). Gemessene Werte werden nie überschrieben – siehe ergaenzen()."""
import csv
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import numpy as np

ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vehicles.json")
TABELLE = "https://docs.google.com/spreadsheets/d/{}/export?format=csv&gid={}"
BROUGHY, METOXYS = "1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4", "1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA"
QUELLEN = {"key.csv": TABELLE.format(BROUGHY, 1689972026), "lap.csv": TABELLE.format(BROUGHY, 1299124236),
           "extra.csv": TABELLE.format(BROUGHY, 626102035), "mess.csv": TABELLE.format(METOXYS, 12228106),
           "spiel.json": "https://raw.githubusercontent.com/DurtyFree/gta-v-data-dumps/master/vehicles.json",
           "handling.json": "https://raw.githubusercontent.com/DurtyFree/gta-v-data-dumps/master/vehicleHandlings.json"}
BILD = "https://docs.fivem.net/vehicles/{}.webp"     # Lib/carimages.py holt sie erst, wenn man ein Auto anklickt
# Fehlt es dort: Umbauten mit derselben Karosserie zeigen das normale Modell, die übrigen ("f") ein freigestelltes
# Spielbild von GitHub oder ein Foto von gtabase.com, dazu gehört dann eine Schablone in Lib/carmasks
WIE = {"uranus1": "uranus", "driftcoquette": "coquette", "driftdominator8": "dominator8", "driftelegy": "elegy", "taxi_custom": "taxi"}
FOTO_SEITE = "https://www.gtabase.com/{}"
FREI_SEITE = "https://raw.githubusercontent.com/{}"
_DB = "igallery/gta5-database/{}-1080.jpg"
_TONI = "ToninoFivem/gta5carimages/cd0dda933ffb7fed70d7ed83b8efd5276ef23a48/{}.png"        # freigestellt, auf GitHub
_RAY = "Rayloon95/fivem-vehicle-images/a473951a93eb1354f1b67c76c9c31a188aff5bcf/{}.png"
FOTO = {"polignus": _DB.format("ignus-pursuit"), "merula": _DB.format("merula"), "cartuccia": _DB.format("cartuccia-gt"),
        "horus": _DB.format("horus"), "lrcgt": _DB.format("lrc-gt"), "velenogt": _DB.format("veleno-gt"),
        "estride": _DB.format("e-stride"), "warden": _DB.format("warden"), "laufer": _DB.format("laufer"),
        "arbitergt": _TONI.format("arbitergt"), "s95": _TONI.format("s95"),
        "cyclone2": _TONI.format("cyclone2"), "ignus2": _TONI.format("ignus2"),
        "astron2": _TONI.format("astron2"), "caracara3": _RAY.format("caracara3")}
WEG = {"Planes", "Helicopters", "Boats"}          # stehen in keiner Garage
MEILE = 1.609344
# Zustände, die nicht das normale Fahren sind (metoxys)
SONDER = re.compile(r"boost|fly|hover|in water|water &|wreck|sprint|ability|stock|downforce", re.IGNORECASE)


def holen(name: str, ordner: str) -> str:
    if ordner:
        with open(os.path.join(ordner, name), encoding="utf-8") as f:
            return f.read()
    time.sleep(1)
    r = urllib.request.Request(QUELLEN[name], headers={"User-Agent": "Mozilla/5.0 (compatible; data lookup)"})
    with urllib.request.urlopen(r, timeout=60) as a:
        return a.read().decode("utf-8")


def mit_bild(modelle: set, seite: str = BILD) -> set:
    """Die Modellnamen (oder Fotos), zu denen es ein Bild gibt (fragt nur nach, lädt nichts)"""
    def da(m):
        r = urllib.request.Request(seite.format(m), method="HEAD", headers={"User-Agent": "Mozilla/5.0 (compatible; data lookup)"})
        try:
            with urllib.request.urlopen(r, timeout=30) as a:
                return a.headers.get("Content-Type", "").startswith("image/")
        except urllib.error.HTTPError as f:
            if f.code == 404:
                return False
            raise
    liste = sorted(modelle)
    with ThreadPoolExecutor(6) as x:
        return {m for m, ja in zip(liste, x.map(da, liste)) if ja}


def zahl(t: str):
    try:
        return float(t.replace(",", "").replace("%", ""))
    except ValueError:
        return None


def runde(t: str):
    m = re.fullmatch(r"(\d+):(\d+\.\d+)", t.strip())
    return round(int(m.group(1)) * 60 + float(m.group(2)), 3) if m else None


def _merkmale(e: dict, antrieb: str, fahr) -> list:
    """Woraus geschätzt wird: Klasse, Antrieb, Tempo und Rundenzeit, dazu die Fahrwerte aus den Spieldateien."""
    f = [float(e["k"] == k) for k in KLASSEN] + [float("AWD" in antrieb or "4WD" in antrieb), float(antrieb[:1] == "F")]
    v, r = np.log(e["v"]), np.log(e["r"])
    f += [v, v * v, r, r * r]
    if fahr:
        g = [float(np.log(max(fahr[k], 1e-3))) for k in (
            "InitialDriveForce", "InitialDriveMaxFlatVel", "InitialDragCoeff", "Mass", "BrakeForce", "TractionCurveMax",
            "TractionCurveMin")] + [fahr["TractionCurveLateral"] / 20]
        f += g + [a * a for a in g] + [g[0] * g[5], g[4] * g[6], g[1] * g[2]]
        f += [fahr[k] for k in ("DriveBiasFront", "InitialDriveGears", "LowSpeedTractionLossMult", "TractionLossMult",
                                "BrakeBiasFront", "TractionBiasFront", "SuspensionForce", "AntiRollBarForce")]
        f.append(fahr["CentreOfMassOffset"]["Z"])
    return f


def anpassen(x, y, l: float = 0.3):
    """Ausgleichsrechnung (Ridge) -> Funktion Merkmale -> Schätzung."""
    x, y = np.array(x), np.array(y)
    mitte, breite = x.mean(0), x.std(0)
    breite[breite < 1e-9] = 1
    z = (x - mitte) / breite
    w = np.linalg.solve(z.T @ z + l * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    return lambda q: (np.array(q) - mitte) / breite @ w + y.mean()


def ergaenzen(erg: list, antrieb: dict, fahr: dict) -> None:
    """Lücken schätzen (Kennbuchstaben in "~"). An gemessenen Autos geprüft: meist 4–6 % daneben."""
    for w in "bwg":
        da = [e for e in erg if w in e and "v" in e and "r" in e and e["k"] not in ("Drift", "Cycles")]
        drift = [e[w] for e in erg if e["k"] == "Drift" and w in e]
        neu = []
        for mit in (True, False):
            q = [e for e in da if not mit or fahr.get(e["n"])]
            f = anpassen([_merkmale(e, antrieb[e["n"]], mit and fahr[e["n"]]) for e in q], [np.log(e[w]) for e in q])
            for e in erg:
                if w in e or e.get("lahm") and w != "g" or e["n"] in KEIN_AUTO or bool(fahr.get(e["n"])) != mit:
                    continue
                if e["k"] == "Drift":                    # die umgebauten fahren alle fast gleich
                    neu.append((e, float(np.median(drift))))
                elif "v" in e and "r" in e:
                    x = float(np.exp(f(_merkmale(e, antrieb[e["n"]], mit and fahr[e["n"]]))))
                    k = [a[w] for a in da if a["k"] == e["k"]]
                    neu.append((e, min(max(x, min(k)), max(k))))
        for e, x in neu:
            e[w] = round(x, 1 if w == "w" else 2)
            e["~"] = e.get("~", "") + w
    q = [e for e in da if all(k in e for k in "bwg")]      # Rundenzeit: aus Tempo, Beschleunigung, Bremsweg und Grip
    zu = lambda e: [float(e["k"] == k) for k in KLASSEN] + [float(np.log(e[k])) for k in "vbwg"]
    f = anpassen([zu(e) for e in q], [np.log(e["r"]) for e in q])
    for e in erg:
        if "r" not in e and e["k"] != "Drift" and all(k in e for k in "vbwg"):
            e["r"], e["~"] = round(float(np.exp(f(zu(e)))), 3), e.get("~", "") + "r"
    tempo = float(np.median([e["v"] for e in erg if e["k"] == "Drift" and "v" in e]))
    for e in erg:
        if e["k"] == "Drift" and "v" not in e:
            e["v"], e["~"] = round(tempo, 1), e.get("~", "") + "v"


KLASSEN = ("Supers", "Sports", "Sports Classics", "Muscle", "Motorcycles", "Off-Road", "SUVs", "Sedans", "Coupes",
           "Compacts", "Open Wheel", "Vans", "Emergency", "Military", "Commercial", "Industrial", "Utility", "Service")
KEIN_AUTO = {"Thruster"}                          # fliegt nur


BRAUCHT = {"Warehouse", "Facility", "Nightclub", "Arena", "Freakshop", "Bail Office", "Salvage Yard", "Bunker"}


def zu_haben(r: list) -> dict:
    """1.3.15 (Wunsch 26.12.): Wie kommt man an das Auto? Spalten Source, Where/Last Available, Storage Location und Notes -> "z":
    k = Shop, d = gehört zu etwas dazu, u = Umbau (zb: woraus), f = freischalten, s = nur auf der Straße,
    e = nicht mehr dauerhaft im Shop (zd: zuletzt), x = gar nicht. zo = wo genau, bei x: mission/story, sonst nur Verkehr.
    zs = Unternehmen, das man dafür braucht (dort steht es auch)."""
    quelle, wo, notiz = r[9].strip(), r[11].strip(), r[21]
    try:
        return {"z": "e", "zd": time.strftime("%Y-%m-%d", time.strptime(wo, "%d %B %Y"))}
    except ValueError:
        pass
    if wo in ("-", ""):
        nur = "mission" if "Only available in missions" in notiz else "story" if "single player" in notiz else ""
        return {"z": "x", **({"zo": nur} if nur else {})}
    if wo in ("Traffic Spawn", "Special Spawn"):
        return {"z": "s", **({"zo": wo} if wo[0] == "S" else {})}
    if quelle == "Upgrade":
        m = re.search(r"upgrading (?:the )?(.+?) in |LSCM to the (.+?)\.(?: |$)", notiz)
        return {"z": "u", "zo": wo, **({"zb": m.group(1) or m.group(2)} if m else {})}
    if quelle in ("Unlock", "Casino"):
        m = re.search(r"Tier (\d+)", notiz)
        return {"z": "f", "zo": wo + (f" {m.group(1)}" if m else "")}
    if quelle in ("Property", "MOC"):
        return {"z": "d", "zs": "MOC" if quelle == "MOC" else r[12].strip()}
    ort = r[12].strip()
    return {"z": "k", "zo": quelle, **({"zs": ort} if ort in BRAUCHT else {})}


def bauen(ordner: str = "") -> dict:
    zeilen = {n: list(csv.reader(io.StringIO(holen(n, ordner)))) for n in QUELLEN if n.endswith(".csv")}
    spiel = {x["Name"].lower(): x for x in json.loads(holen("spiel.json", ordner))}
    fahrwerte = {m.lower(): x for x in json.loads(holen("handling.json", ordner)) for m in x["VehicleModels"]}
    antrieb, fahr = {}, {}
    zeit = {r[1]: (runde(r[3]), zahl(r[6])) for n in ("extra.csv", "lap.csv") for r in zeilen[n][3:]}
    mess = {}
    for r in zeilen["mess.csv"]:
        if len(r) > 16 and r[2] and r[0] not in ("Boats", "Arena Wars", "Model name") and not SONDER.search(r[1]):
            mess.setdefault(r[2].strip().lower(), []).append(r)
    hsw = {r[1][:-6]: zeit.get(r[1], (None, None)) for r in zeilen["key.csv"] if r[1].endswith(" (HSW)")}
    erg = []
    for r in zeilen["key.csv"][3:]:
        if r[0] in WEG or not r[1] or r[1].endswith(" (HSW)"):
            continue
        modelle = [m.strip().lower() for m in r[20].split(",") if m.strip()]
        namen, deutsch = [], ""
        for m in modelle:
            d = (spiel.get(m) or {}).get("DisplayName") or {}
            namen += [d.get(s) for s in ("German", "English") if d.get(s)]
            if len(modelle) == 1 or m == modelle[0] and "(Arena)" not in r[1] and not re.search(r"\(", d.get("German") or "("):
                deutsch = d.get("German") or ""
        drift = r[1].endswith(" (Drift)")
        if drift and deutsch:
            deutsch += " (Drift)"
        lap, mph = zeit.get(r[1], (None, None))
        e = {"k": r[0], "n": r[1]}
        if modelle:
            e["m"] = WIE.get(modelle[0], modelle[0])
        if deutsch and deutsch != r[1]:
            e["d"] = deutsch
        extra = sorted({n for n in namen if n not in (r[1], deutsch)})
        if extra:
            e["a"] = extra
        ms = [x for m in modelle for x in mess.get(m, [])]
        ohne = [x for x in ms if "(" not in x[1]] or [x for x in ms if re.search(r"neutral|ntrl", x[1])] or ms
        werte = {"v": mph and round(mph * MEILE, 1), "r": lap, "s": zahl(r[3]), "p": zahl(r[10]),
                 "b": min((w for x in ms if (w := zahl(x[9]))), default=None),
                 "w": min((w for x in ohne if (w := zahl(x[14]))), default=None),
                 "g": max((w for x in ohne if (w := zahl(x[16]))), default=None),
                 "hv": (hsw.get(r[1], (None, None))[1] or 0) * MEILE or None, "hr": hsw.get(r[1], (None, None))[0]}
        if werte["v"] is None:                           # Broughy hat es nicht gemessen: metoxys, falls vorhanden
            werte["v"] = max((w * MEILE for x in ohne if (w := zahl(x[7]))), default=None)
        if werte["b"] is None and any(zahl(x[7]) for x in ms):
            e["lahm"] = 1                                # erreicht keine 60 mph
        antrieb[r[1]], fahr[r[1]] = r[2], next((fahrwerte[m] for m in modelle if m in fahrwerte), None)
        if r[10].strip() == "-":
            e["q"] = 0                                   # nicht zu kaufen
        elif werte["p"] == 0:
            e["p"] = 0                                   # umsonst (Straße, Freischaltung)
        for k, w in werte.items():
            if w:
                e[k] = int(w) if k in "sp" else round(w, 1 if k in ("v", "hv", "w") else 2 if k in "bg" else 3)
        if r[4].strip(" -"):
            e["h"] = r[4]
        e.update(zu_haben(r))
        erg.append(e)
    ergaenzen(erg, antrieb, fahr)
    bilder = mit_bild({e["m"] for e in erg if "m" in e})
    for e in erg:
        if e.get("m") not in bilder:
            foto = FOTO.get(e.pop("m", None))
            if foto and mit_bild({foto}, FREI_SEITE if foto.endswith(".png") else FOTO_SEITE):
                e["f"] = foto
    return {"stand": time.strftime("%Y-%m-%d"), "autos": erg}


if __name__ == "__main__":
    d = bauen(sys.argv[1] if len(sys.argv) > 1 else "")
    if len(d["autos"]) < 700:
        sys.exit(f"nur {len(d['autos'])} Fahrzeuge – Quelle geändert? Nichts geschrieben.")
    with open(ZIEL, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"stand":"%s","autos":[\n' % d["stand"] + ",\n".join(
            json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in d["autos"]) + "\n]}\n")
    print(len(d["autos"]), "Fahrzeuge", os.path.getsize(ZIEL) // 1024, "KB")
