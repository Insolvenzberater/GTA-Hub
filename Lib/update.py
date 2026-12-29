"""Updates (Wunsch 18.12.): Der Hub schaut auf GitHub nach dem neuesten Release und installiert ihn auf Wunsch
selbst – ZIP laden, über den Hub-Ordner entpacken (Daten und .venv bleiben unangetastet), bei geänderten Paketen
pip, dann neu starten.

1.1.70 (Wunsch 22.12.: „andere Update-Vorgänge vergleichen, das Beste raussuchen“): Wie bei Chrome & Co. wird eine neue
Version still im Hintergrund geladen und geprüft (Prüfsumme, ZIP heil, Code übersetzbar) – ein Klick braucht dann nur noch
einen kurzen Neustart. Geht beim Einspielen etwas schief, kommen alle alten Dateien zurück. Danach zeigt der Hub, was neu ist.

Nichts Persönliches geht raus: nur eine Anfrage an die öffentliche GitHub-Seite des Hubs.
Ein Git-Ordner (Entwickler) wird nie überschrieben – der aktualisiert sich per git.

1.5.6: Finden, Laden, Prüfen und Entpacken stehen in package.py; startet der Hub danach nicht, hilft rescue.py."""
import io
import json
import os
import threading
import time

from Lib import package, paths, rescue
from Lib.log import protokoll
from Lib.language import ue
from Lib.version import VERSION

stand = "aus"                  # aus · sucht · aktuell · neu · laedt · fertig · fehler · git
neueste = ""                   # z. B. "1.0.10"
fehler = ""
geprueft_um = 0.0              # time.time() der letzten erfolgreichen Prüfung (Anzeige links im Hub)
fehler_bei = ""                # "suche" (offline …) oder "laden" (Update selbst ging nicht -> Knopf „nochmal“)
fortschritt = 0.0              # 0..1: Laden bis LADE_TEIL, Einspielen der Rest (für den Ladebalken)
LADE_TEIL = 0.7
_zip_url = _digest = ""
_groesse = 0
_paket = ("", b"")             # (Version, geprüfte ZIP) – fertig geladen, wartet auf den Klick
_lock = threading.Lock()
_lade_lock = threading.Lock()
NEU_DATEI = "update-new.json"  # nach dem Update: von, auf (für „Was ist neu?“)
NEU_TAGE = 1                   # so lange bleibt der Hinweis, wenn niemand klickt


def git_ordner() -> bool:
    return os.path.isdir(os.path.join(paths.HUB, ".git"))


def zahl(v: str) -> tuple:
    """„v1.0.10“ -> (1, 0, 10) – vergleicht richtig (1.0.10 > 1.0.9)."""
    teile = []
    for t in (v or "").strip().lstrip("vV").split("."):
        ziffern = "".join(c for c in t if c.isdigit())
        teile.append(int(ziffern) if ziffern else 0)
    return tuple(teile) or (0,)


def paket_holen() -> bytes:
    """Neueste Version laden und prüfen (einmal – danach liegt sie bereit). Fehler -> Ausnahme."""
    global _paket, fortschritt
    with _lade_lock:
        v = neueste
        if _paket[0] == v and _paket[1]:
            return _paket[1]
        fortschritt = 0.0

        def melden(v: float) -> None:
            global fortschritt
            fortschritt = v * LADE_TEIL
        roh = package.laden(_zip_url, _groesse, melden)
        package.pruefen(roh, _digest)
        _paket = (v, roh)
        protokoll(f"Update: {v} geladen und geprüft ({len(roh) // 1024} KB)")
        return roh


def bereit() -> bool:
    return bool(_paket[1]) and _paket[0] == neueste


def vorladen() -> None:
    """Still im Hintergrund. Klappt es nicht, lädt eben erst der Klick."""
    if stand != "neu" or bereit() or git_ordner():
        return
    try:
        paket_holen()
    except Exception as ex:
        protokoll(f"Update: Vorladen ging nicht ({type(ex).__name__}: {str(ex)[:100]})")


# --- Was ist neu? ------------------------------------------------------------------------------------------------------
# Die Texte selbst liegen seit 1.1.78 als Lib/changes.json bei (Lib/changelog.py) – hier nur: von wo nach wo.
def _merken() -> None:
    try:
        with open(paths.daten(NEU_DATEI), "w", encoding="utf-8") as f:
            json.dump({"von": VERSION, "auf": neueste, "um": time.time()}, f, ensure_ascii=False)
    except OSError:
        pass


def gerade_aktualisiert() -> dict:
    """Nach einem Update: {"von", "auf"} – {} wenn nicht, schon gesehen oder zu lange her."""
    try:
        with open(paths.daten(NEU_DATEI), encoding="utf-8") as f:
            d = json.load(f)
        if d.get("auf") == VERSION and 0 <= time.time() - float(d.get("um", 0)) < NEU_TAGE * 86400:
            return d
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {}


def gesehen() -> None:
    try:
        os.remove(paths.daten(NEU_DATEI))
    except OSError:
        pass


def pruefen() -> str:
    """Neuesten Release nachsehen -> neuer Stand („aktuell“, „neu“, „fehler“, „git“)."""
    global stand, neueste, fehler, fehler_bei, _zip_url, _digest, _groesse, geprueft_um
    with _lock:
        if stand in ("laedt", "fertig"):
            return stand
        stand = "sucht"
    try:
        try:
            tag, url, digest, groesse = package.neuester()
        except Exception as ex_api:
            (tag, url), digest, groesse = package.ueber_seite(), "", 0   # API gesperrt/gestört: über die normale Seite
            protokoll(f"Update: API ging nicht ({type(ex_api).__name__}: {str(ex_api)[:80]}) – über die Release-Seite")
        neueste, _zip_url, _digest, _groesse, fehler, fehler_bei = tag.lstrip("vV"), url, digest, groesse, "", ""
        geprueft_um = time.time()
        if zahl(tag) <= zahl(VERSION):
            stand = "aktuell"
        elif git_ordner():
            stand = "git"
        else:
            stand = "neu" if url else "aktuell"
    except Exception as ex:
        fehler, fehler_bei, stand = f"{type(ex).__name__}: {ex}"[:160], "suche", "fehler"
    return stand


FRUEHER = "Lib/retired.txt"    # 1.1.58: Dateien, die früher zum Hub gehörten und jetzt nicht mehr (aus git, je Release)


def aufraeumen(hub: str = "") -> int:
    """1.1.58 (Wunsch 21.12.: „Update soll keine Leichen hinterlassen“): beim Start im Hintergrund Altlasten weg –
    Dateien aus Lib/retired.txt (alte Icons, alte AutoHotkey-Dateien …), „.alt“-Reste von gesperrten Dateien,
    verwaiste __pycache__-Dateien und leer gewordene Ordner. Nie: Daten, .venv, .git; nie in einem Git-Ordner.
    Nur, was laut Liste früher zum Hub gehörte – eigene Dateien bleiben. -> Anzahl entfernter Dateien."""
    hub = hub or paths.HUB
    if os.path.isdir(os.path.join(hub, ".git")):
        return 0
    weg, ordner = 0, set()

    def loeschen(pfad: str) -> None:
        nonlocal weg
        try:
            os.remove(pfad)
            weg += 1
            ordner.add(os.path.dirname(pfad))
        except OSError:
            pass                                         # gesperrt -> beim nächsten Start

    liste = os.path.join(hub, *FRUEHER.split("/"))
    try:
        with open(liste, encoding="utf-8") as f:
            frueher = [z.strip() for z in f if z.strip() and not z.startswith("#")]
    except OSError:
        frueher = []
    for rel in frueher:
        if not package.sicher(rel):
            continue
        p = os.path.join(hub, *rel.split("/"))
        if os.path.isfile(p):
            loeschen(p)
    for wurzel, dirs, files in os.walk(hub):
        rel_w = os.path.relpath(wurzel, hub).replace("\\", "/")
        if rel_w != "." and any((rel_w + "/").startswith(n) for n in package.NIE if n != "__pycache__/"):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if d not in (".git", ".venv", "data", "data-before", "Daten", "Daten-vorher")]
        for name in files:
            if name.endswith((".alt", ".neu")):
                loeschen(os.path.join(wurzel, name))
        if os.path.basename(wurzel) == "__pycache__":   # .pyc ohne .py daneben (gelöschtes Modul)
            eltern = os.path.dirname(wurzel)
            for name in files:
                if name.endswith(".pyc") and not os.path.isfile(os.path.join(eltern, name.split(".")[0] + ".py")):
                    loeschen(os.path.join(wurzel, name))
    for d in sorted(ordner, key=len, reverse=True):     # leer gewordene Ordner (nie den Hub selbst)
        while d and os.path.normcase(d) != os.path.normcase(hub) and os.path.isdir(d):
            try:
                os.rmdir(d)                               # geht nur, wenn leer
            except OSError:
                break
            d = os.path.dirname(d)
    if weg:
        protokoll(f"Update: {weg} alte Datei(en) aufgeräumt")
    return weg


def installieren() -> bool:
    """Neueste Version (laden und) einspielen (blockiert – im Hintergrund aufrufen). True = fertig, neu starten."""
    global stand, fehler, fehler_bei, fortschritt
    with _lock:
        if stand != "neu" or git_ordner():
            return False
        stand = "laedt"
    try:
        roh = paket_holen()
        fortschritt = LADE_TEIL
        _merken()

        def melden(v: float) -> None:
            global fortschritt
            fortschritt = LADE_TEIL + (1 - LADE_TEIL) * v

        def vorher(inhalt: bytes, anders: bool) -> None:
            """Alles, was schiefgehen kann, bevor die erste Datei angefasst wird."""
            if anders:
                protokoll("Update: Pakete geändert – pip install")
                package.pakete(paths.HUB, inhalt)
            kaputt = package.probe(roh, paths.HUB)
            if kaputt:
                raise RuntimeError(ue("Teststart fehlgeschlagen") + " – " + kaputt)
            rescue.update_beginnt(neueste)               # bricht es ab hier ab, zieht der nächste Start alles neu
        n, _req = package.entpacken(io.BytesIO(roh), paths.HUB, vorher, melden)
        rescue.update_fertig()
        fortschritt = 1.0
        protokoll(f"Update auf {neueste} installiert ({n} Dateien)")
        stand = "fertig"
        return True
    except Exception as ex:
        gesehen()
        rescue.update_fertig()                           # alles zurückgeholt: die alte Version ist unverändert
        fehler, fehler_bei, stand = f"{type(ex).__name__}: {ue(str(ex))}"[:160], "laden", "fehler"
        protokoll("Update fehlgeschlagen: " + fehler)
        return False
