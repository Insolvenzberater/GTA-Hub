"""Fahrzeugwerte für „Autos → Klassen“ (Lib/fahrzeuge.json) – nur beim Veröffentlichen gebraucht, der Hub liest
nur die fertige Datei.

  python Lib/fahrzeuge_bauen.py            Quellen frisch holen und Datei schreiben
  python Lib/fahrzeuge_bauen.py ORDNER     schon geholte Quellen aus ORDNER nehmen (key/lap/extra/mess.csv, spiel.json)

Quellen (öffentlich): Broughy1322 – Klasse, Höchstgeschwindigkeit, Rundenzeit, Preis, Sitze; metoxys – 0–60 mph,
Bremsweg, Kurvengrip; DurtyFree/gta-v-data-dumps – deutsche Namen aus den Spieldateien."""
import csv
import io
import json
import os
import re
import sys
import time
import urllib.request

ZIEL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fahrzeuge.json")
TABELLE = "https://docs.google.com/spreadsheets/d/{}/export?format=csv&gid={}"
BROUGHY, METOXYS = "1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4", "1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA"
QUELLEN = {"key.csv": TABELLE.format(BROUGHY, 1689972026), "lap.csv": TABELLE.format(BROUGHY, 1299124236),
           "extra.csv": TABELLE.format(BROUGHY, 626102035), "mess.csv": TABELLE.format(METOXYS, 12228106),
           "spiel.json": "https://raw.githubusercontent.com/DurtyFree/gta-v-data-dumps/master/vehicles.json"}
WEG = {"Planes", "Helicopters", "Boats"}          # stehen in keiner Garage
MEILE = 1.609344
# Zustände, die nicht das normale Fahren sind (metoxys)
SONDER = re.compile(r"boost|fly|hover|water|wreck|sprint|ability|stock|old|downforce", re.IGNORECASE)


def holen(name: str, ordner: str) -> str:
    if ordner:
        with open(os.path.join(ordner, name), encoding="utf-8") as f:
            return f.read()
    time.sleep(1)
    r = urllib.request.Request(QUELLEN[name], headers={"User-Agent": "Mozilla/5.0 (compatible; data lookup)"})
    with urllib.request.urlopen(r, timeout=60) as a:
        return a.read().decode("utf-8")


def zahl(t: str):
    try:
        return float(t.replace(",", "").replace("%", ""))
    except ValueError:
        return None


def runde(t: str):
    m = re.fullmatch(r"(\d+):(\d+\.\d+)", t.strip())
    return round(int(m.group(1)) * 60 + float(m.group(2)), 3) if m else None


def bauen(ordner: str = "") -> dict:
    zeilen = {n: list(csv.reader(io.StringIO(holen(n, ordner)))) for n in QUELLEN if n.endswith(".csv")}
    spiel = {x["Name"].lower(): x for x in json.loads(holen("spiel.json", ordner))}
    zeit = {r[1]: (runde(r[3]), zahl(r[6])) for n in ("extra.csv", "lap.csv") for r in zeilen[n][3:]}
    mess = {}
    for r in zeilen["mess.csv"]:
        if len(r) > 16 and r[2] and r[0] not in ("Boats", "Arena Wars", "Drift", "Model name") and not SONDER.search(r[1]):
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
        for k, w in werte.items():
            if w:
                e[k] = int(w) if k in "sp" else round(w, 1 if k in ("v", "hv", "w") else 2 if k in "bg" else 3)
        if r[4]:
            e["h"] = r[4]
        erg.append(e)
    return {"stand": time.strftime("%Y-%m-%d"), "autos": erg}


if __name__ == "__main__":
    d = bauen(sys.argv[1] if len(sys.argv) > 1 else "")
    if len(d["autos"]) < 700:
        sys.exit(f"nur {len(d['autos'])} Fahrzeuge – Quelle geändert? Nichts geschrieben.")
    with open(ZIEL, "w", encoding="utf-8", newline="\n") as f:
        f.write('{"stand":"%s","autos":[\n' % d["stand"] + ",\n".join(
            json.dumps(e, ensure_ascii=False, separators=(",", ":")) for e in d["autos"]) + "\n]}\n")
    print(len(d["autos"]), "Fahrzeuge", os.path.getsize(ZIEL) // 1024, "KB")
