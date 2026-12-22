"""Changelog für „Was ist neu?“ (Lib/neuerungen.json) – nur beim Veröffentlichen gebraucht, der Hub liest nur die Datei.

  python Lib/neuerungen_bauen.py 1.1.78 notizen.md     Release-Text (EN, „---“, DE) vorne einfügen
  python Lib/neuerungen_bauen.py --alle                alles neu aus den GitHub-Releases holen"""
import json
import os
import sys
import time
import urllib.request

DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "neuerungen.json")
BEHALTEN = 40
RELEASES = "https://api.github.com/repos/Insolvenzberater/GTA-Hub/releases?per_page=100"


def punkte(text: str) -> list:
    """Markdown -> Liste der Punkte (nur **fett** bleibt stehen)."""
    erg = []
    for z in text.replace("\r\n", "\n").split("\n"):
        z = z.strip()
        if not z or z.startswith(("#", "Hubs ab ", "Hubs from ", "---")):
            continue
        neu = z.startswith(("- ", "* "))
        z = (z[2:] if neu else z).replace("`", "").strip()
        if neu or not erg:
            erg.append(z)
        else:
            erg[-1] += " " + z
    return erg


def eintrag(version: str, tag: str, text: str) -> dict:
    teile = text.replace("\r\n", "\n").split("\n---\n")
    return {"v": version.lstrip("vV"), "tag": tag, "en": punkte(teile[0]), "de": punkte(teile[1] if len(teile) > 1 else teile[0])}


def zahl(v: str) -> tuple:
    return tuple(int(x) for x in v.split(".") if x.isdigit())


def main() -> None:
    if sys.argv[1] == "--alle":
        import calendar
        with urllib.request.urlopen(urllib.request.Request(RELEASES, headers={"User-Agent": "GTA-Hub-Updater"}), timeout=20) as r:
            liste = [eintrag(d["tag_name"], time.strftime("%Y-%m-%d", time.localtime(calendar.timegm(
                time.strptime(d["published_at"], "%Y-%m-%dT%H:%M:%SZ")))), d.get("body") or "") for d in json.load(r)]
    else:
        with open(DATEI, encoding="utf-8") as f:
            liste = [e for e in json.load(f) if e["v"] != sys.argv[1]]
        with open(sys.argv[2], encoding="utf-8-sig") as f:
            liste.append(eintrag(sys.argv[1], time.strftime("%Y-%m-%d"), f.read()))
    liste = sorted((e for e in liste if e["de"]), key=lambda e: zahl(e["v"]), reverse=True)[:BEHALTEN]
    with open(DATEI, "w", encoding="utf-8", newline="\n") as f:
        f.write("[\n" + ",\n".join(json.dumps(e, ensure_ascii=False) for e in liste) + "\n]\n")
    print(len(liste), "Versionen,", liste[0]["v"], "bis", liste[-1]["v"], os.path.getsize(DATEI) // 1024, "KB")


if __name__ == "__main__":
    main()
