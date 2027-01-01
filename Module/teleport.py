"""Teleporter (Wunsch 01.01.): Ziel bei T im Fenster links anklicken, den Rest macht der Hub. Jedes Ziel ist ein Job, der am Zielort
startet. Der Hub sucht ihn im Pausenmenü unter Online > Jobs > Job spielen, startet ihn und lässt dann den Job-Warp
(Module/jobwarp.py) laufen.

1.8.5: nicht mehr über die Symbole auf der Karte – die zeigt GTA bei Jobs anderer Spieler oft nicht. In der Liste stehen eigene Jobs
(„Meine Jobs“) und gespeicherte („Markiert“) mit ihrem echten Titel. Schnell wird es, weil der Hub nur nach dem weißen Balken sieht und
einzelne Zeilen liest (Lib/gtamenu.py): Tasten schickt er in einem Schwung und drückt nach, was GTA verschluckt hat.
Vor jedem Enter steht fest, auf welcher Zeile er ist. Gestartet wird nur, wenn der Titel stimmt."""
import json
import re
import threading

from Lib import clock, files, gtamenu, gtascreen, ocr, paths, phonecall, sendkeys, timings, vision, winapi
from Lib.language import ue
from Lib.log import protokoll

from . import jobwarp

DATEI = paths.daten("teleports.json")
HALTEN, PAUSE = 30, 25                                   # ms je Taste
NOCHMAL = 280                                            # ms: GTA hat ein Enter verschluckt (Seite war noch nicht gezeichnet) -> nochmal
SEITE_MAX = 8000                                         # ms: so lange darf eine Seite laden (die Joblisten kommen von Rockstars Server)
GLEICH = .8                                              # ab hier gilt ein gelesener Text als derselbe
ORDNER = (0, 1)                                          # „Meine Jobs“, „Markiert“: die Zeilen unter „Job spielen“
HOECHSTENS = 120                                         # so viele Jobs je Liste liest er höchstens
CAPTURE = re.compile(r"capture|eroberung|captura|cattura|przechwy", re.I)
WARP = re.compile(r"\b(tp|teleport\w*|warp)\b", re.I)     # andere Jobarten nur, wenn sie so gekennzeichnet sind
NACHFRAGE = re.compile(r"bist\s+du\s+sicher|are\s+you\s+sure", re.I)
JOB_FRAGE = re.compile(r"job\s+starten\s+m|(start|launch)\s+this\s+job|want\s+to\s+(start|launch)", re.I)

laeuft = abbruch = False
meldung = ""
rueckmeldung = None                                      # vom Hub gesetzt: (ok, titel, text)
_lock = threading.RLock()
_ziele = None                                            # [{"title", "text", "area", "nr", "way"}], way = Zeilen im Menü mit ihrem Text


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
                _ziele = [{"title": str(z["title"]), "text": str(z.get("text", "")), "area": str(z.get("area", "")), "nr": int(z["nr"]),
                           "way": [(int(n), str(s)) for n, s in z["way"]]} for z in roh]
            except (OSError, ValueError, KeyError, TypeError, AttributeError):       # auch: noch von der Karte eingelesen (bis 1.8.4)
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
    """„MC - Weed - Desert“ -> „Weed - Desert“; der Teil davor ist die Gruppe"""
    return z["title"].partition(" - ")[2] or z["title"]


def gruppe(z: dict) -> str:
    """„MC - Weed - Desert“ -> „MC“, "" = keine"""
    v, trenner, _ = z["title"].partition(" - ")
    return v.strip() if trenner else ""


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
        clock.schlafen(8)


# --- Menü --------------------------------------------------------------------------------------------------------------
L, M = gtamenu.LINKS, gtamenu.MITTE


def _offen(b) -> bool:
    return gtamenu.reiter(b) >= 0 or bool(gtascreen.pausenmenue(gtascreen.Sicht(b)))


def _zu() -> None:
    """Pausenmenü mit der Rücktaste schließen, solange wirklich eins offen ist. Zu gilt erst, wenn es zweimal hintereinander so
    aussieht: ein einzelnes Bild kann die Texterkennung verpassen."""
    from . import crew
    zu = 0
    if winapi.gta_aktiv() and NACHFRAGE.search(crew._gta_text(winapi.gta_fenster())):
        sendkeys.send(timings.TASTEN["Esc"], False)      # „Bist du sicher …?“: nein
        clock.schlafen(HALTEN)
        sendkeys.send(timings.TASTEN["Esc"], True)
        clock.schlafen(500)
    for _ in range(14):
        b = _bild()
        if not winapi.gta_aktiv():
            return
        if b is None or not _offen(b):
            zu += 1
            if zu == 2:
                return
            clock.schlafen(200)
            continue
        zu = 0
        sendkeys.send(timings.TASTEN["BackSpace"], False)
        clock.schlafen(HALTEN)
        sendkeys.send(timings.TASTEN["BackSpace"], True)
        clock.schlafen(260)


def _menue_auf() -> None:
    """Pausenmenü auf, Reiter „Online“ (die Zeilen darunter sind dann noch blass)"""
    t = timings.TASTEN
    g = winapi.gta_fenster()
    phonecall.wegdruecken(g, lambda: _taste(t["BackSpace"], pause=0), lambda: not abbruch)
    if gtamenu.reiter(_bild()) >= 0:                     # stand schon offen, irgendwo: von vorn anfangen
        _zu()
    for _ in range(4):
        _taste(t["Esc"])
        if _bis(lambda b: gtamenu.reiter(b) == gtamenu.KARTE, 900):
            break
    else:
        raise _Halt(ue("Das Pausenmenü ging nicht auf"))
    _nachdruecken("Right", lambda b: gtamenu.reiter(b) == gtamenu.ONLINE)


def _nachdruecken(taste: str, fertig, ms: float = 3000, nochmal: float = NOCHMAL) -> None:
    """Taste drücken, bis fertig(Bild). Nochmal nur, wenn sich so lange nachweislich nichts getan hat."""
    ende = clock.jetzt() + ms
    while clock.jetzt() < ende:
        _taste(timings.TASTEN[taste])
        if _bis(fertig, nochmal):
            return
    raise _Halt(ue("GTA reagiert im Pausenmenü nicht"))


def _hin(spalte, ziel: int) -> None:
    """Markierung auf Zeile ziel: alles in einem Schwung, dann nachsehen und den Rest nachdrücken"""
    for n in range(12):
        ist = _ruhig(spalte) if n else gtamenu.zeile(_bild(), spalte)
        if ist == ziel:
            return
        if ist >= 0:
            _taste(timings.TASTEN["Down" if ziel > ist else "Up"], abs(ziel - ist))
    raise _Halt(ue("GTA reagiert im Pausenmenü nicht"))


def _ruhig(spalte) -> int:
    """Markierte Zeile, sobald sie auf zwei Bildern dieselbe ist"""
    alt = -2
    for _ in range(40):
        _weiter()
        neu = gtamenu.zeile(_bild(), spalte)
        if neu == alt and neu >= 0:
            return neu
        alt = neu
    return -1


def _seite(nr: int, text: str, vorher=None, danach=None) -> str:
    """Warten, bis die Seite da ist, auf der in Zeile nr dieser Text steht, und die Zeile markieren. vorher = (Zeile, Text), von wo das
    Enter kam: Steht das noch unverändert da, hat GTA es verschluckt. danach = nächster Halt: Ist der schon zu sehen, kam ein
    Enter verspätet doch noch an, und hier ist nichts mehr zu tun (""). text "" = noch unbekannt (beim Einlesen)."""
    ende, um, alt, umsonst = clock.jetzt() + SEITE_MAX, clock.jetzt(), "", 0
    while True:
        _weiter()
        b = _bild()
        t = gtamenu.text(b, "links", nr)
        steht = vorher and gtamenu.gleich(gtamenu.text(b, "links", vorher[0]), vorher[1]) >= GLEICH
        if t and not steht and (gtamenu.gleich(t, text) >= GLEICH if text else t == alt):
            break
        if danach and gtamenu.gleich(gtamenu.text(b, "links", danach[0]), danach[1]) >= GLEICH:
            return ""
        alt = t
        if steht and clock.jetzt() - um > NOCHMAL and gtamenu.zeile(b, L) == vorher[0]:
            umsonst += 1
            if umsonst > 5:                              # „Job spielen“ ist grau, solange man nach einem Warp im Feld des Jobs steht
                raise _Halt(ue("GTA sperrt gerade alle Jobs: Du stehst noch im Feld des letzten. Geh ein paar Schritte und versuch es nochmal"))
            _enter()
            um = clock.jetzt()
        elif clock.jetzt() > ende:
            protokoll(f"Teleporter: suche „{text}“ in Zeile {nr}, markiert ist {gtamenu.zeile(b, L)}, zu lesen ist "
                      + " | ".join(gtamenu.text(b, "links", i) for i in range(10)))
            raise _Halt(ue("„{1}“ ist im Menü nicht zu finden. Lies die Ziele neu ein", text) if text else ue("GTA reagiert im Pausenmenü nicht"))
    if not vorher:                                       # erste Seite: noch blass, das erste Enter geht erst hinein
        _nachdruecken("Enter", lambda b: gtamenu.zeile(b, L) >= 0, nochmal=450)
        clock.schlafen(150)                              # käme ein zweites Enter verspätet an, wäre man jetzt schon weiter
    _hin(L, nr)
    return t


def _enter() -> None:
    _taste(timings.TASTEN["Enter"])


def _hinein(nr: int, text: str) -> None:
    """Enter auf einer Zeile links, aber nur, wenn sie in diesem Moment wirklich markiert ist. Ein verspätetes Enter kann schon eine
    Seite weiter sein, und dort stünde die Markierung auf „Schneller Beitritt“ (01.01.: das darf nie gedrückt werden)."""
    b = _bild()
    if gtamenu.zeile(b, L) == nr and gtamenu.gleich(gtamenu.text(b, "links", nr), text) >= GLEICH:
        _enter()


# --- Einlesen ------------------------------------------------------------------------------------------------------------
def _berichtigt(titel: str, text: str) -> str:
    """Verlesene Wörter im Titel aus der Beschreibung ersetzen: „BUNKER - Chur-nash“ + „Bunker Chumash TP“ -> „BUNKER - Chumash“"""
    aus = []
    for w in titel.split(" "):
        g = max(text.split(), key=lambda x: gtamenu.gleich(w, x), default="")
        aus.append(g if len(w) > 4 and .7 <= gtamenu.gleich(w, g) < 1 else w)
    return " ".join(aus)


def _liste(weg: list) -> list:
    """Alle Jobs der offenen Kategorie, oben angefangen"""
    global meldung
    aus = []
    while len(aus) < HOECHSTENS:
        nr = _ruhig(M)
        titel = _bis(lambda b: gtamenu.text(b, "mitte", nr), 600) or ""
        if aus and nr == 1:                              # wieder oben: einmal herum
            break
        gebiet, text = _bis(lambda b: (f := gtamenu.feld(b))[0] and (not aus or f != (aus[-1]["area"], aus[-1]["text"])) and f, 500) or gtamenu.feld(_bild())
        aus.append({"title": _berichtigt(titel, text), "text": text, "area": gebiet, "nr": len(aus) + 1, "way": list(weg)})
        meldung = ue("{1} Ziele gefunden", len(aus))

        def weiter(b, nr=nr, titel=titel):
            return gtamenu.zeile(b, M) != nr or gtamenu.gleich(gtamenu.text(b, "mitte", nr), titel) < .97
        _taste(timings.TASTEN["Down"])
        if not _bis(weiter, NOCHMAL):
            _taste(timings.TASTEN["Down"])
            if not _bis(weiter, NOCHMAL):                # nur ein einziger Job in der Liste
                break
    return aus


def _einlesen() -> list:
    """„Meine Jobs“ und „Markiert“ durchgehen: alle Captures, aus anderen Jobarten nur, was nach Teleport klingt"""
    aus = []
    for ordner in ORDNER:
        _menue_auf()
        weg = [(0, _seite(0, ""))]
        for nr in (1, ordner):
            _hinein(*weg[-1])
            weg.append((nr, _seite(nr, "", weg[-1])))
        _hinein(*weg[-1])
        weg.append((0, _seite(0, "", weg[-1])))          # erste Kategorie: die Seite ist geladen
        b = _bild()
        arten = [(i, t) for i in range(gtamenu.ZEILEN) if (t := gtamenu.text(b, "links", i))]
        # Captures zuerst: Gleich nach dem Öffnen braucht die erste Liste etwas länger, leere Kategorien danach kosten kaum Zeit
        for n, (nr, art) in enumerate(sorted(arten, key=lambda a: not CAPTURE.search(a[1]))):
            _hin(L, nr)
            da = False
            for _ in range(5 if n == 0 else 1):
                _enter()
                da = _bis(lambda b: gtamenu.zeile(b, M) >= 1, NOCHMAL + 20)
                if da:
                    break
            if not da:
                continue
            l = _liste(weg[:-1] + [(nr, art)])
            aus += [z for z in l if z["title"] and (CAPTURE.search(art) or WARP.search(z["title"] + " " + z["text"]))]
            _taste(timings.TASTEN["BackSpace"])
            _bis(lambda b: gtamenu.zeile(b, M) < 0, 1000)
        _zu()
    einmal = {}                                          # eigene Jobs, die man auch gespeichert hat, nur einmal
    for z in aus:
        einmal.setdefault(re.sub(r"\W", "", z["title"]).lower(), z)
    return list(einmal.values())


# --- Ziel auswählen --------------------------------------------------------------------------------------------------------
def _stelle(titel: str, liste: list) -> int:
    """Nummer des Jobs, der am besten zum gelesenen Titel passt, 0 = keiner"""
    wert, nr = max(((gtamenu.gleich(titel, z["title"]), z["nr"]) for z in liste), default=(0, 0))
    return nr if wert >= GLEICH else 0


def _ansteuern(z: dict) -> None:
    _menue_auf()
    weg, vorher, da = z["way"], None, True
    for i, (nr, text) in enumerate(weg):
        if vorher and da:
            _hinein(*vorher)
        da = bool(_seite(nr, text, vorher, weg[i + 1] if i + 1 < len(weg) else None))
        vorher = (nr, text) if da else None
        if not da and i + 1 < len(weg):                  # schon eine Seite weiter: dort steht die Markierung bereits
            vorher, da = (nr, text), False
    _nachdruecken("Enter", lambda b: gtamenu.zeile(b, M) >= 1, 6000, 160)     # lädt noch von Rockstar: dichter nachfassen
    liste = [x for x in ziele() if x["way"] == z["way"]]
    letzte = max(x["nr"] for x in liste)
    for _ in range(letzte + 12):
        zeile = _ruhig(M)
        titel = gtamenu.text(_bild(), "mitte", zeile)
        hier = _stelle(titel, liste)
        if hier == z["nr"]:
            return
        if not hier:                                     # neuer oder unbekannter Job: einzeln weiter
            _taste(timings.TASTEN["Down"])
            continue
        weit = z["nr"] - hier
        _taste(timings.TASTEN["Down" if weit > 0 else "Up"], abs(weit))
    raise _Halt(ue("„{1}“ steht nicht mehr in deiner Jobliste. Lies die Ziele neu ein", z["title"]))


def _job_starten(z: dict) -> None:
    from . import crew
    g = winapi.gta_fenster()
    for _ in range(4):
        b = _bild()
        if gtamenu.gleich(gtamenu.text(b, "mitte", gtamenu.zeile(b, M)), z["title"]) >= GLEICH:
            _enter()                                     # nur, solange der Titel noch markiert ist
        if _bis(lambda _b: JOB_FRAGE.search(crew._gta_text(g)), 700):
            break
    else:
        raise _Halt(ue("GTA hat nicht gefragt, ob der Job starten soll"))
    for _ in range(6):                                   # auch dieses Enter kann GTA verschlucken
        _enter()
        if _bis(lambda _b: not JOB_FRAGE.search(crew._gta_text(g)), NOCHMAL):
            return
    raise _Halt(ue("GTA reagiert im Pausenmenü nicht"))


# --- Ablauf ------------------------------------------------------------------------------------------------------------
def grund() -> str:
    return "" if winapi.gta_fenster() else ue("GTA läuft nicht")


def starten(ziel: dict | None) -> None:
    """ziel None = Jobliste neu einlesen; läuft schon etwas: abbrechen"""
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
    """Solange der Hub im Menü tippt, kommt nichts dazwischen (Esc 1 s halten = Abbruch)"""
    from Lib import hotkeys
    hotkeys.kuerzel.sperren("teleport", stopp, leise=True)
    try:
        winapi.eingaben_sperren(True)
        sendkeys.reset_all_keys()
        return was()
    except _Halt:
        _zu()
        raise
    finally:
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
        clock.schlafen(120)
        erg = (True, titel, _neu_einlesen()) if ziel is None else _teleportieren(ziel)
    except _Halt as e:
        erg = (False, titel, str(e))
    except Exception as e:                               # nie den Hub mitreißen
        protokoll(f"Teleporter: Fehler {e!r}")
    finally:
        jobwarp.aufraeumen()
        laeuft, meldung = False, erg[2]
        protokoll(f"Teleporter: {erg[2]}")
        if rueckmeldung:
            rueckmeldung(*erg)


def _neu_einlesen() -> str:
    global meldung
    meldung = ue("Öffne deine Jobliste …")
    l = _mit_sperre(_einlesen)
    if not l:
        raise _Halt(ue("Weder unter „Meine Jobs“ noch unter „Markiert“ steht ein Capture"))
    _speichern(l)
    return ue("{1} Ziele eingelesen", len(l))


LOBBY = re.compile(r"einstellungen|endbedingungen|settings|end\s+conditions|(spieler|players?)\s+\S{1,2}\s+(von|of)\s+\d", re.I)
LOBBY_MAX = 40000                                        # ms vom Bestätigen bis zur Lobby des Jobs


def _lobby_da() -> bool:
    """Warten, bis die Lobby des Jobs zu sehen ist. Erst dann darf der Beitritt losgehen: Früher spart zwar bis zu 10 s,
    danach startet GTA aber keinen Job mehr oder hängt in den Wolken, auch nach 15 s Pause (01.01. an echten Warps gemessen)."""
    from . import crew
    g, ende = winapi.gta_fenster(), clock.jetzt() + LOBBY_MAX
    while clock.jetzt() < ende and not abbruch:
        if LOBBY.search(crew._gta_text(g)):
            return True
        clock.schlafen(80)
    return False


def _geladen(ms: float = 60000) -> bool:
    """Warten, bis man nach dem Warp wirklich wieder spielt (vorher schwarz oder Kamerafahrt von oben)"""
    ende, hell = clock.jetzt() + ms, 0
    while clock.jetzt() < ende and not abbruch:
        b = _bild()
        hell = hell + 1 if b is not None and gtamenu.im_spiel(b) else 0
        if hell >= 2:
            return True
        clock.schlafen(200)
    return False


def _teleportieren(z: dict) -> tuple:
    global meldung
    meldung = ue("Suche einen Bot …")
    bot = jobwarp.bereit()                               # erst das: ohne Bot säße man im Job fest
    if not bot:
        raise _Halt(jobwarp.grund() or ue("Keiner deiner Bots ist gerade in GTA"))
    winapi.aktivieren(winapi.gta_fenster())
    meldung = ue("Starte „{1}“", z["title"])

    def was():
        _ansteuern(z)
        _job_starten(z)
    _mit_sperre(was)
    protokoll(f"Teleporter: Job {z['nr']} gestartet")
    meldung = ue("Der Job lädt …")
    if not _lobby_da():
        raise _Halt(ue("Abgebrochen") if abbruch else ue("GTA hat den Job nicht gestartet. Hilft nur ein Sitzungswechsel oder Neustart"))
    meldung = ue("Der Hub tritt dem Bot bei")
    ok, _titel, text = jobwarp.sofort(bot)
    if ok:
        meldung = ue("Gleich da, GTA lädt …")
        if not _geladen():
            return False, z["title"], ue("GTA lädt noch. Dauert es länger als zwei Minuten, hängt GTA und braucht einen Neustart")
    return ok, z["title"] if ok else ue("Teleporter"), ue("Du bist da") if ok else text
