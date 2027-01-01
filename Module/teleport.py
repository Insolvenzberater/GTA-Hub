"""Teleporter (Wunsch 01.01.): Ziel im T-Menü anklicken, den Rest macht der Hub. Jedes Ziel ist ein eigener Capture-Job, der am
Zielort startet. Der Hub öffnet die Karte, sucht den Job, startet ihn und lässt dann den Job-Warp (Module/jobwarp.py) laufen.

Die Ziele liest er selbst von der Karte ab (einlesen): GTA sammelt alle Captures eines Erstellers in einer Zeile „Name Capture
‹ 5/9 ›“, links stehen Gebiet und Beschreibung. Gemerkt wird die Beschreibung, nicht die Nummer: Kommt ein Job dazu, verschieben
sich die Nummern. Vor jedem Start vergleicht der Hub deshalb die Beschreibung, und gestartet wird nur, wenn sie passt."""
import ctypes
import json
import re
import threading

from Lib import clock, files, gtamap, gtascreen, ocr, paths, phonecall, sendkeys, timings, vision, winapi
from Lib.language import ue
from Lib.log import protokoll

from . import jobwarp

DATEI = paths.daten("teleports.json")
HALTEN, PAUSE = 40, 120                                  # ms je Taste auf der Karte
ZEILEN_MAX = 8                                           # so weit unten in der Legende sucht er deine Zeile (sie steht oben)
GLEICH = .85                                             # ab hier gilt eine gelesene Beschreibung als dieselbe
CAPS = "vk14sc03A"                                       # „Ansicht wechseln“: Feststelltaste
JOB_FRAGE = re.compile(r"job\s+starten\s+m|(start|launch)\s+this\s+job|want\s+to\s+(start|launch)", re.I)

laeuft = abbruch = False
meldung = ""
rueckmeldung = None                                      # vom Hub gesetzt: (ok, titel, text)
_lock = threading.RLock()
_ziele = None                                            # [{"text", "area", "by", "nr"}] in der Reihenfolge der Karte


class _Halt(Exception):
    """Es geht nicht weiter; der Text sagt warum"""


# --- Ziele -------------------------------------------------------------------------------------------------------------
def ziele() -> list:
    global _ziele
    with _lock:
        if _ziele is None:
            try:
                with open(DATEI, encoding="utf-8") as f:
                    roh = json.load(f)["places"]
                _ziele = [{"text": str(z["text"]), "area": str(z.get("area", "")), "by": str(z.get("by", "")), "nr": int(z.get("nr", 1))}
                          for z in roh if z.get("text")]
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                _ziele = []
        return [dict(z) for z in _ziele]


def _speichern(liste: list) -> None:
    global _ziele
    with _lock:
        _ziele = liste
        paths.daten_anlegen()
        with open(DATEI + ".neu", "w", encoding="utf-8") as f:
            json.dump({"places": liste}, f, ensure_ascii=False, indent=1)
        files.tauschen(DATEI + ".neu", DATEI)


def name(z: dict) -> str:
    """„Casino TP“ -> „Casino“"""
    return re.sub(r"\s*\b(tp|teleport|warp)\W*$", "", z["text"], flags=re.I).strip() or z["text"]


def t_menue() -> bool:
    """Hat T in GTA etwas zu zeigen? Chat, Karte oder Teleporter, jedes geht für sich. Sonst bleibt T bei GTA."""
    from Lib import unlock
    from . import channel, webmap
    return channel.an() or webmap.an() or unlock.an()


# --- Tasten und Bild ---------------------------------------------------------------------------------------------------
def _bild():
    a = vision.fenster(winapi.gta_fenster())
    return None if a is None else a.bgra[:, :, :3].copy()


def _weiter() -> None:
    if abbruch:
        raise _Halt(ue("Abgebrochen"))
    if not winapi.gta_aktiv():
        raise _Halt(ue("GTA ist nicht mehr vorne"))


def _taste(t: str, mal: int = 1, pause: float = PAUSE) -> None:
    for _ in range(mal):
        _weiter()
        sendkeys.send(t, False)
        clock.schlafen(HALTEN)
        sendkeys.send(t, True)
        clock.schlafen(pause)


def _bis(pruefen, ms: float):
    """pruefen(Bild) wiederholen, bis es etwas liefert; None = Zeit um"""
    ende = clock.jetzt() + ms
    while True:
        _weiter()
        b = _bild()
        w = pruefen(b) if b is not None else None
        if w or clock.jetzt() >= ende:
            return w
        clock.schlafen(60)


def _feststell_an() -> bool:
    return bool(ctypes.windll.user32.GetKeyState(0x14) & 1)


# --- Karte -------------------------------------------------------------------------------------------------------------
def _menue(b) -> str:
    return gtascreen.pausenmenue(gtascreen.Sicht(b))


def _karte_auf() -> None:
    """Pausenmenü -> Karte -> Stadtkarte. In Gebäuden zeigt GTA erst den Grundriss, „Ansicht wechseln“ bringt die Stadt."""
    t = timings.TASTEN
    g = winapi.gta_fenster()
    phonecall.wegdruecken(g, lambda: _taste(t["BackSpace"], pause=0), lambda: not abbruch)
    if not _menue(_bild()):
        _taste(t["Esc"])
        if not _bis(_menue, 4000):
            raise _Halt(ue("Das Pausenmenü ging nicht auf"))
    if not _bis(lambda b: gtascreen.Sicht(b).markiert(r"^\W*(karte|map)", 0, .35), 1500):
        raise _Halt(ue("Im Pausenmenü ist nicht die Karte markiert"))
    _taste(t["Enter"])
    l = _bis(lambda b: (x := gtamap.leiste(b)) and (gtamap.ANSICHT.search(x) or gtamap.stadt(x)) and x, 3000)
    if not l:
        raise _Halt(ue("Die Karte ging nicht auf"))
    if not gtamap.stadt(l):
        _taste(CAPS)
        if not _bis(lambda b: gtamap.stadt(gtamap.leiste(b)), 3000):
            raise _Halt(ue("Die Stadtkarte ging nicht auf"))


def _zu() -> None:
    """Karte und Pausenmenü mit der Rücktaste schließen, solange wirklich etwas offen ist. Zu gilt erst, wenn es zweimal
    hintereinander so aussieht: ein einzelnes Bild kann die Texterkennung verpassen."""
    zu = 0
    for _ in range(8):
        b = _bild()
        if not winapi.gta_aktiv():
            return
        if b is None or not (_menue(b) or gtamap.markiert(b)):
            zu += 1
            if zu == 2:
                return
            clock.schlafen(250)
            continue
        zu = 0
        sendkeys.send(timings.TASTEN["BackSpace"], False)
        clock.schlafen(HALTEN)
        sendkeys.send(timings.TASTEN["BackSpace"], True)
        clock.schlafen(700)


def _zeile(wessen: str = "") -> str:
    """In der Legende nach unten bis zur (nächsten) Zeile mit Captures einer Person -> deren Name, "" = keine mehr"""
    zeile, gesehen = gtamap.markiert(_bild()), []
    for _ in range(ZEILEN_MAX):
        _taste(timings.TASTEN["Down"], pause=60)
        # erst lesen, wenn die Markierung wirklich weiter ist (01.01.: zweimal daran vorbei, weil noch die alte Zeile dastand)
        zeile = _bis(lambda b: (m := gtamap.markiert(b)) and m != zeile and m, 700) or zeile
        gesehen.append(zeile)
        e = gtamap.ersteller(zeile)
        if e and (not wessen or gtamap.gleich(e, wessen) > .7):
            return e
    protokoll("Teleporter: gelesene Zeilen der Legende: " + " | ".join(gesehen))
    return ""


def _gelesen(vorher: str = ""):
    """Feld links, sobald es da ist und nicht mehr das vorige zeigt: (Gebiet, Beschreibung) oder None"""
    return _bis(lambda b: (f := gtamap.feld(b))[1] and f[1] != vorher and f, 2500)


def _anzahl(vorgabe: int = 0) -> int:
    p = _bis(lambda b: gtamap.platz(gtamap.markiert(b)), 600)
    return p[1] if p else vorgabe


def _einlesen() -> list:
    """Alle Captures aller Personen auf der Karte durchblättern"""
    global meldung
    _karte_auf()
    aus = []
    while True:
        wer = _zeile()
        if not wer:
            return aus
        _taste(timings.TASTEN["Right"])                  # „‹ 1/9 ›“ liest sich schlecht, „‹ 2/9 ›“ gut
        n = _anzahl()
        _taste(timings.TASTEN["Left"])
        zuletzt = ""
        for nr in range(1, max(1, n) + 1):
            f = _gelesen(zuletzt)
            meldung = ue("Lese Ziel {1} von {2}", nr, max(1, n))
            if f:
                zuletzt = f[1]
                aus.append({"text": f[1], "area": f[0], "by": wer, "nr": nr})
            else:
                protokoll(f"Teleporter: Ziel {nr} hat keine lesbare Beschreibung")
            if nr < n:
                _taste(timings.TASTEN["Right"])


def _ansteuern(z: dict) -> None:
    """Auf der Karte genau dieses Ziel auswählen – erst die gemerkte Nummer, dann der Reihe nach"""
    if not _zeile(z["by"]):
        _taste(timings.TASTEN["Up"], ZEILEN_MAX, 90)       # zurück nach oben und noch einmal
        if not _zeile(z["by"]):
            raise _Halt(ue("Deine Captures stehen nicht auf der Karte"))
    gesamt = max([x["nr"] for x in ziele() if x["by"] == z["by"]], default=1)
    nr = min(z["nr"], gesamt)
    rechts, links = nr - 1, gesamt - nr + 1
    _taste(timings.TASTEN["Right" if rechts <= links else "Left"], min(rechts, links))

    def passt(b):
        return gtamap.gleich(gtamap.feld(b)[1], z["text"]) >= GLEICH
    if _bis(passt, 1500):
        return
    protokoll("Teleporter: Die Nummern haben sich verschoben – suche das Ziel der Reihe nach")
    for _ in range(_anzahl(gesamt) + 1):
        _taste(timings.TASTEN["Right"])
        if _bis(passt, 700):
            return
    raise _Halt(ue("„{1}“ ist nicht mehr auf der Karte. Lies die Ziele neu ein", name(z)))


def _job_starten() -> None:
    from . import crew
    if not _bis(lambda b: gtamap.JOB_STARTEN.search(gtamap.leiste(b)), 2000):   # ein einzelnes Bild kann die Texterkennung verpassen
        raise _Halt(ue("GTA bietet hier keinen Job an"))
    _taste(timings.TASTEN["Space"])
    g = winapi.gta_fenster()
    if not _bis(lambda _b: JOB_FRAGE.search(crew._gta_text(g)), 5000):
        raise _Halt(ue("GTA hat nicht gefragt, ob der Job starten soll"))
    clock.schlafen(150)
    _taste(timings.TASTEN["Enter"])


# --- Ablauf ------------------------------------------------------------------------------------------------------------
def grund() -> str:
    return "" if winapi.gta_fenster() else ue("GTA läuft nicht")


def starten(ziel: dict | None) -> None:
    """ziel None = Karte neu einlesen; läuft schon etwas: abbrechen"""
    global laeuft, abbruch
    with _lock:
        if laeuft:
            stopp()
            return
        laeuft, abbruch = True, False
    threading.Thread(target=_lauf, args=(ziel,), daemon=True, name="Teleporter").start()


def stopp() -> None:
    global abbruch
    abbruch = jobwarp.abbruch = True
    winapi.eingaben_sperren(False)


def _mit_sperre(was):
    """Solange der Hub auf der Karte tippt, kommt nichts dazwischen (Esc 1 s halten = Abbruch)"""
    from Lib import hotkeys
    hotkeys.kuerzel.sperren("teleport", stopp, leise=True)
    caps = _feststell_an()
    try:
        winapi.eingaben_sperren(True)
        sendkeys.reset_all_keys()
        return was()
    except _Halt:
        _zu()
        raise
    finally:
        if _feststell_an() != caps and winapi.gta_aktiv():     # Großschreibung wieder wie vorher
            sendkeys.send(CAPS, False)
            clock.schlafen(HALTEN)
            sendkeys.send(CAPS, True)
        winapi.eingaben_sperren(False)
        hotkeys.kuerzel.entsperren("teleport", leise=True)


def _lauf(ziel) -> None:
    global laeuft, meldung
    titel = ue("Teleporter")
    erg = (False, titel, ue("Unerwarteter Fehler – siehe Protokoll"))
    try:
        if grund():
            raise _Halt(grund())
        meldung = ue("Texterkennung startet …")            # ohne sie sieht der Hub nicht, ob das Menü offen ist
        ocr.nochmal()
        if not ocr.starten():
            raise _Halt(ue("Die Texterkennung startet nicht. Versuch es gleich noch einmal"))
        g = winapi.gta_fenster()
        winapi.aktivieren(g)
        clock.schlafen(400)
        erg = (True, titel, _neu_einlesen()) if ziel is None else _teleportieren(ziel)
    except _Halt as e:
        erg = (False, titel, str(e))
    except Exception as e:                               # nie den Hub mitreißen
        protokoll(f"Teleporter: Fehler {e!r}")
    finally:
        laeuft, meldung = False, erg[2]
        protokoll(f"Teleporter: {erg[2]}")
        if rueckmeldung:
            rueckmeldung(*erg)


def _neu_einlesen() -> str:
    global meldung
    meldung = ue("Öffne die Karte …")

    def was():
        l = _einlesen()
        _zu()
        return l
    l = _mit_sperre(was)
    if not l:
        raise _Halt(ue("Keine Captures von dir auf der Karte gefunden"))
    _speichern(l)
    return ue("{1} Ziele eingelesen", len(l))


def _teleportieren(z: dict) -> tuple:
    global meldung
    meldung = ue("Suche einen Bot …")
    bot = jobwarp.bereit()                               # erst das: ohne Bot säße man im Job fest
    if not bot:
        raise _Halt(jobwarp.grund() or ue("Keiner deiner Bots ist gerade in GTA"))
    winapi.aktivieren(winapi.gta_fenster())
    meldung = ue("Suche „{1}“ auf der Karte", name(z))

    def was():
        _karte_auf()
        _ansteuern(z)
        _job_starten()
    _mit_sperre(was)
    protokoll(f"Teleporter: Job {z['nr']} gestartet")
    meldung = ue("Job lädt, der Hub tritt dem Bot bei")
    ok, _titel, text = jobwarp.sofort(bot)
    return ok, name(z) if ok else ue("Teleporter"), ue("Du bist da") if ok else text
