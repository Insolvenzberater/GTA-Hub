"""Autos – eigene Garagen einlesen und Autos per Mechaniker anfordern (Wunsch 12./13.12.).

Scannen (13.12., live erkundet): Interaktionsmenü (M) -> Fahrzeuge verwalten -> Fahrzeugstandorte. Dort steht
„GARAGE AUSWÄHLEN  1 / 21“ und jede Garage zeigt ALLE Stellplätze, leere als „Leer“ – so stehen Plätze und
Positionen fest, ohne dass vorher etwas angelegt sein muss. Jede Garage: Enter, Liste „FAHRZEUG AUSWÄHLEN“ lesen
(11–20 Plätze mit Zähler „1 / 20“: oben lesen, einmal Hoch = die unteren 10; mehr -> durchblättern), zurück, Runter. Etagen („EBENE AUSWÄHLEN“ – Firmengaragen,
Nachtclub, Arena, Eclipse Blvd, Vinewood-Club; „IMMOBILIE AUSWÄHLEN“ – Villen) werden genauso durchgegangen.
Ganz leere Garagen sind grau („Diese Garage ist leer.“) und gehen nicht auf – die überspringt der Scan (1.1.79).
In Autolisten drückt der Scan NIE Enter (dort hieße Enter „Fahrzeug umparken“). Ergebnis je Steam-Konto in
data\\cars.json, nach jeder Garage gespeichert.

Anfordern: Mechaniker anrufen (dort fehlen die leeren Plätze, dafür steht der Terrorbyte drin), Garage und Etage
über den Namen suchen, das Auto über seine Position unter den belegten Plätzen. Vor jedem Enter prüft der Hub per
Texterkennung, dass wirklich das richtige Auto markiert ist – sonst bricht er ab („bitte neu scannen“).

Gelesen wird das GTA-Bild im Hintergrund (PrintWindow) mit der Windows-Texterkennung (Lib\\ocr.py).
Während des Ablaufs sind Maus und Tastatur gesperrt – Esc 1 s halten bricht ab.
"""
import functools
import json
import threading

from Lib import clock, files, gtascreen, ini, ocr, paths, sendkeys, vision, winapi
from Lib.log import protokoll
from Lib.language import ue
from Module import carmenu, menuwalk, vehicles
from Module.carmenu import gleich, platz_text

ANGENOMMEN = 1500                # ms nach Enter: so lange darf das Menü des Mechanikers noch offen sein
AKTIVIEREN, NACH_VORNE = 110, 150                       # ms: GTA nach vorne holen, dann bis zur ersten Taste
INI = paths.daten("hub.ini")
DATEI = paths.daten("cars.json")

laeuft = ""                      # "scan" / "anfordern" während eines Ablaufs
abbruch = False
meldung, meldung_art = "", "info"
rueckmeldung = lambda ok, text: None   # vom Hub gesetzt: fertig -> Karte über GTA
fortschritt = ""                 # z. B. „Garage 4 / 19“
_lock = threading.Lock()


# ------------------------------------------------------------------------------
# Daten
# ------------------------------------------------------------------------------
def konto() -> str:
    try:
        from Module import accounts
        a = accounts.aktiv()
        return (a or {}).get("name") or ""
    except Exception:
        return ""


_datei_lock = threading.Lock()   # Seite liest, Scan schreibt – nie im selben Moment
_zuletzt = {}                    # letzter gelesener/geschriebener Stand, falls die Datei gerade gesperrt ist


def _lesen_datei() -> dict:
    """OSError, wenn die Datei da, aber gerade gesperrt ist – das heißt nicht „keine Garagen“."""
    global _zuletzt
    try:
        with _datei_lock, open(DATEI, encoding="utf-8") as f:
            d = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    _zuletzt = d if isinstance(d, dict) else {}
    return _zuletzt


def _alle() -> dict:
    try:
        return _lesen_datei()
    except OSError:
        return json.loads(json.dumps(_zuletzt))


def laden(name: str = None) -> dict:
    """Abbild des Kontos: {"zeit": "…", "anzahl": N, "garagen": [{"nr", "name", "leer", "autos": [...]}]} oder {}."""
    ab = _alle().get(konto() if name is None else name, {})
    for g in ab.get("garagen", []):               # früher gespeicherte Lesefehler („4 Hakuchou Drag“, „Leer&“)
        for d in list(g.get("etagen", [])) + [g]:
            if d.get("plaetze"):
                d["plaetze"] = [_platz_merken(x) for x in d["plaetze"]]
            if d.get("autos"):
                d["autos"] = [x for x in map(_platz_merken, d["autos"]) if x]
                if not d["autos"]:
                    d["leer"] = True
        if g.get("etagen") and g.get("gescannt"):
            g["leer"] = all(e.get("leer") for e in g["etagen"])
    return ab


@functools.lru_cache(maxsize=4096)
def _platz_merken(t) -> str:
    return platz_text(t)


PLAETZE = 10                     # normale Garage: 10 Stellplätze (Wunsch 13.12.)


def _leere_garage(nr: int, spez: dict = None) -> dict:
    g = {"nr": nr, "name": "", "leer": None, "autos": [], "gescannt": ""}
    if spez is not None:
        g["etagen"] = [{"nr": i + 1, "name": "", "leer": None, "autos": []} for i in range(len(spez.get("etagen", [])))]
    return g


def vorbereiten(ab: dict, n: int) -> dict:
    """Feste Liste (Wunsch 13.12.): n Garagen, jede mit ihren Plätzen (normal 10, Spezialgaragen laut ab["spezial"]),
    erst einmal leer/nicht gescannt. Gescannte Werte bleiben stehen. Der Scan füllt nur noch diese Felder."""
    ab.setdefault("plaetze", PLAETZE)
    spezial = ab.setdefault("spezial", {})
    alt = {x.get("nr"): x for x in ab.get("garagen", [])}
    neu = []
    for nr in range(1, n + 1):
        sp = spezial.get(str(nr))
        g = alt.get(nr) or _leere_garage(nr, sp)
        g.setdefault("gescannt", "")
        if sp is not None:                        # Etagen-Felder passend zum Plan
            et = g.get("etagen") or []
            g["etagen"] = [et[i] if i < len(et) else {"nr": i + 1, "name": "", "leer": None, "autos": []}
                           for i in range(max(len(sp.get("etagen", [])), len(et)))]
        neu.append(g)
    ab["anzahl"], ab["garagen"] = n, neu
    return ab


def plaetze(ab: dict, nr: int, etage: int = 0) -> int:
    """Stellplätze einer Garage (etage 0) bzw. einer Etage – gezählt beim Scan, sonst laut Plan."""
    g = next((x for x in ab.get("garagen", []) if x.get("nr") == nr), None)
    if g:
        d = g["etagen"][etage - 1] if etage and etage <= len(g.get("etagen", [])) else (g if not etage else None)
        if d and d.get("plaetze"):
            return len(d["plaetze"])
    sp = ab.get("spezial", {}).get(str(nr))
    if sp and etage:
        e = sp.get("etagen", [])
        return e[etage - 1] if etage <= len(e) else 10
    return ab.get("plaetze", PLAETZE)


def anzeige() -> dict:
    return laden()


def speichern(abbild: dict, name: str = None) -> None:
    global _zuletzt
    paths.daten_anlegen()
    for versuch in range(50):                     # höchstens 1 s
        try:
            d = dict(_lesen_datei())
            break
        except OSError:                           # nie mit leerem Stand weiter: die anderen Konten wären weg
            if versuch == 49:
                raise
            clock.schlafen(20)
    d[konto() if name is None else name] = abbild
    text = json.dumps(d, ensure_ascii=False, indent=1)
    tmp = DATEI + ".neu"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    files.tauschen(tmp, DATEI, sperre=_datei_lock)
    _zuletzt = json.loads(text)


def _setzen(text: str, art: str = "info") -> None:
    global meldung, meldung_art
    meldung, meldung_art = text, art
    protokoll(f"Autos: {text}")


def abbrechen() -> None:
    global abbruch
    abbruch = True


# ------------------------------------------------------------------------------
# Scannen
# ------------------------------------------------------------------------------
def _eintrag(nr: int, name: str, plaetze: list, **mehr) -> dict:
    autos = [x for x in plaetze if x]
    return dict({"nr": nr, "name": name, "leer": not autos, "autos": autos, "plaetze": plaetze,
                 "verlassen": False}, **mehr)


def _leer_eintrag(ab: dict, nr: int, name: str) -> dict:
    """Leere Garage, die GTA nicht öffnet (1.1.79): die Stellplätze bleiben so viele wie bisher bekannt."""
    alt = ab["garagen"][nr - 1]
    if alt.get("name") and not gleich(alt["name"], name):      # hier steht jetzt eine andere Garage
        alt = {}
    if alt.get("etagen"):
        et = [dict(e, leer=True, autos=[], plaetze=[""] * plaetze(ab, nr, i + 1)) for i, e in enumerate(alt["etagen"])]
        return {"nr": nr, "name": name, "leer": True, "autos": [], "etagen": et}
    return _eintrag(nr, name, [""] * (len(alt.get("plaetze") or []) or ab.get("plaetze", PLAETZE)))


def scannen() -> None:
    global laeuft, abbruch, fortschritt
    with _lock:
        if laeuft:
            return
        laeuft, abbruch, fortschritt = "scan", False, ""
    threading.Thread(target=_ablauf, args=(_scannen,), daemon=True).start()


def anfordern(garage_nr: int, etage_nr: int, auto_nr: int) -> None:
    """garage_nr, auto_nr ab 1 (Position im Menü); etage_nr ab 1, 0 = Garage ohne Etagen."""
    global laeuft, abbruch, fortschritt
    with _lock:
        if laeuft:
            return
        laeuft, abbruch, fortschritt = "anfordern", False, ""
    threading.Thread(target=_ablauf, args=(lambda g: _anfordern(g, garage_nr, etage_nr, auto_nr),), daemon=True).start()


def _gta_holen(g) -> bool:
    if winapi.ist_aktiv(g):
        return True
    sendkeys.win_activate(g, AKTIVIEREN)
    if not sendkeys.win_wait_active(g, 5, AKTIVIEREN):
        return False
    clock.schlafen(NACH_VORNE)
    return True


def _ablauf(arbeit) -> None:
    """Gemeinsamer Rahmen: GTA vorne, Eingaben gesperrt (Esc 1 s = Abbruch), danach alles frei."""
    global laeuft, fortschritt
    from Lib import hotkeys
    gesperrt = False
    try:
        g = winapi.gta_fenster()
        if not g:
            _setzen(ue("GTA läuft nicht"), "fehler")
            return
        threading.Thread(target=ocr.starten, daemon=True).start()
        b = vision.fenster(g)
        if b is not None and gtascreen.rausgeworfen_bild(b.bgra):
            _setzen(ue("GTA hat dich wegen Untätigkeit rausgeworfen – erst in GTA mit Enter fortfahren"), "warn")
            return
        hotkeys.kuerzel.sperren("autos", abbrechen)
        gesperrt = True
        if not _gta_holen(g):
            _setzen(ue("GTA kam nicht nach vorne"), "warn")
            return
        sendkeys.reset_all_keys()
        winapi.eingaben_sperren(True)
        arbeit(g)
    except Exception as e:
        import traceback
        protokoll("Autos: " + traceback.format_exc().strip().replace("\n", " | ")[-400:])
        _setzen(ue("Fehler: {1}", repr(e)), "fehler")
    finally:
        winapi.eingaben_sperren(False)
        if gesperrt:
            hotkeys.kuerzel.entsperren("autos")
        laeuft, fortschritt = "", ""
        if meldung:
            rueckmeldung(meldung_art == "ok", meldung)
        try:
            from Lib import signals
            signals.aktualisieren()
        except Exception:
            pass


def _abgebrochen(text: str) -> None:
    _setzen(ue("Abgebrochen") if abbruch else text, "warn")


def _merken(ab: dict, eintrag: dict) -> bool:
    """Eine Garage in die vorbereitete Liste eintragen und gleich speichern (Abbruch: der Rest bleibt wie er war).
    False = nicht gespeichert; der Scan läuft weiter, die nächste Garage speichert alles bisherige mit."""
    nr = eintrag["nr"]
    g = ab["garagen"][nr - 1]
    g.update({k: v for k, v in eintrag.items() if k != "etagen"})
    if "etagen" in eintrag:
        g["etagen"] = eintrag["etagen"]
    else:
        g.pop("etagen", None)
    g["gescannt"] = zeit_text()
    ab["zeit"] = zeit_text()
    try:
        speichern(ab)
    except OSError as e:
        protokoll(f"Autos: Garage {nr} noch nicht gespeichert ({e!r}) – kommt mit der nächsten")
        return False
    from Lib import signals
    signals.aktualisieren()
    return True


def _spezial_merken(ab: dict, eintrag: dict) -> None:
    """Garage mit Etagen -> rechts bei den Spezialgaragen, mit den wirklich gezählten Plätzen je Etage."""
    nr = str(eintrag["nr"])
    if eintrag.get("etagen"):
        ab["spezial"][nr] = {"typ": ab["spezial"].get(nr, {}).get("typ") or eintrag["name"],
                             "etagen": [len(e.get("plaetze") or e["autos"]) or PLAETZE for e in eintrag["etagen"]]}
    else:
        ab["spezial"].pop(nr, None)


def _liste(l: carmenu.Liste, m: dict, mit_ausgang: bool = False) -> tuple:
    """Alle Stellplätze der offenen Autoliste -> ([Name oder "" für leer], steht „Verlassen“ mit drin)"""
    zeilen = l.ganze_liste(m)
    ausgang = any(carmenu.ist_verlassen(x) for x in zeilen)
    return [platz_text(x) for x in zeilen if not carmenu.ist_verlassen(x) and not carmenu.ist_box(x)], ausgang


def _garage(l: carmenu.Liste, nr: int, name: str, ab: dict) -> dict:
    """Die markierte Garage öffnen und alle Plätze lesen. Danach steht wieder die Garagenliste da."""
    global fortschritt
    m = l.oeffnen(name)
    if carmenu.ist_autoliste(m):
        plaetze_, ausgang = _liste(l, m)
        protokoll(f"Autos: Garage {nr} {name}: {sum(map(bool, plaetze_))} / {len(plaetze_)}")
        return _eintrag(nr, name, plaetze_, verlassen=ausgang)
    etagen = []                                          # Etagen oder Villen
    namen, grau = l.namen(m), dict(m["grau"])
    for i, en in enumerate(namen):
        if grau.get(i):                                  # blass = leer, GTA öffnet sie gar nicht
            etagen.append(_eintrag(i + 1, en, [""] * plaetze(ab, nr, i + 1)))
            continue
        fortschritt = ue("Garage {1} · {2}", nr, en)
        m = l.gehe(m, i)
        a = l.oeffnen(en)
        if not carmenu.ist_autoliste(a):
            raise carmenu.Fehler(ue("Etage {1} ließ sich nicht öffnen", en))
        pl, ausgang = _liste(l, a)
        etagen.append(_eintrag(i + 1, en, pl, verlassen=ausgang))
        m = l.zurueck(lambda x, k=m["kopf"]: x["kopf"] == k)
    protokoll(f"Autos: Garage {nr} {name}: " + ", ".join(f"{e['name']} {len(e['autos'])} / {len(e['plaetze'])}" for e in etagen))
    return {"nr": nr, "name": name, "leer": all(x["leer"] for x in etagen), "autos": [], "etagen": etagen}


def _scannen(g) -> None:
    """Die Garagenliste zeigt zehn Garagen auf einmal, leere sind blass. Der Hub liest die ganze Seite und geht nur in die, in denen
    etwas steht (2.0; vorher einzeln in jede, 60 s statt 10)."""
    global fortschritt
    um, fertig, n = clock.jetzt(), 0, 0
    l = carmenu.Liste(g, lambda: not abbruch)
    try:
        _setzen(ue("Öffne Interaktionsmenü → Fahrzeugstandorte …"))
        m = l.standorte()
        n = m["zaehler"][1]
        ab = vorbereiten(laden(), n)
        protokoll(f"Autos: {n} Garagen laut „Garage auswählen“")
        bekannt = {nr: (name, grau) for nr, name, grau in l.seite(m)}
        if n > carmenu.SICHTBAR:                         # einmal hoch zeigt die letzten zehn
            m = l.gehe(m, n, ruhig=True)
            bekannt.update({nr: (name, grau) for nr, name, grau in l.seite(m)})
        for nr in range(1, n + 1):
            fortschritt = ue("Garage {1} / {2}", nr, n)
            if nr not in bekannt:
                m = l.gehe(m, nr, ruhig=True)
                bekannt.update({i: (name, grau) for i, name, grau in l.seite(m)})
            name, grau = bekannt[nr]
            if grau:
                eintrag = _leer_eintrag(ab, nr, name)
            else:
                m = l.gehe(m, nr)
                eintrag = _garage(l, nr, name, ab)
                m = l.zurueck(lambda x, soll=nr: carmenu.ist_garagenliste(x) and x["zaehler"][0] == soll)
            _spezial_merken(ab, eintrag)
            _merken(ab, eintrag)
            fertig = nr
        speichern(ab)
        l.zu()
    except carmenu.Fehler as e:
        rest = " – " + ue("Garage 1–{1} sind gespeichert", fertig) if fertig else ""
        _abgebrochen(str(e) + rest)
        return _aufraeumen(l)
    except menuwalk.Halt:
        return _abgebrochen(ue("Abgebrochen") if abbruch else ue("GTA ist nicht mehr vorne"))
    voll = [x for x in ab["garagen"] if not x["leer"]]
    protokoll(f"Autos: Scan fertig nach {(clock.jetzt() - um) / 1000:.1f} s")
    _setzen(ue("{1} Garagen eingelesen, {2} mit Autos, {3} Autos", n, len(voll), sum(anzahl_autos(x) for x in voll)), "ok")


def _aufraeumen(l) -> None:
    try:
        l.zu()
    except menuwalk.Halt:
        pass


def anzahl_autos(gar: dict) -> int:
    return len(gar.get("autos", [])) + sum(len(e["autos"]) for e in gar.get("etagen", []))


def zeit_text() -> str:
    import time
    return time.strftime("%d.%m.%Y %H:%M")


# ------------------------------------------------------------------------------
# Anfordern
# ------------------------------------------------------------------------------
def _suchen(l: carmenu.Liste, m: dict, nr: int, name: str) -> dict:
    """Garage mit diesem Namen beim Mechaniker markieren. Dort steht zusätzlich der Terrorbyte, die Nummer kann sich also etwas
    verschieben; gelesen wird immer die ganze Seite."""
    n = m["zaehler"][1]
    for ziel in (m["zaehler"][0], min(n, max(1, nr + 1)), 1, min(n, 11), n):       # meist steht sie schon auf der ersten Seite
        m = l.gehe(m, ziel, ruhig=True) if ziel != m["zaehler"][0] else m
        treffer = [i for i, text, _grau in l.seite(m) if carmenu.gleich(text, name)]
        if treffer:
            return l.gehe(m, min(treffer, key=lambda i: abs(i - nr)))
    raise carmenu.Fehler(ue("Garage „{1}“ beim Mechaniker nicht gefunden – bitte neu scannen", name))


def _anfordern(g, garage_nr: int, etage_nr: int, platz_nr: int) -> None:
    """platz_nr = Stellplatz laut Scan (mit leeren Plätzen); beim Mechaniker zählen nur die belegten."""
    l = carmenu.Liste(g, lambda: not abbruch)
    try:
        _setzen(_bestellen(l, garage_nr, etage_nr, platz_nr), "ok")
    except carmenu.Fehler as e:
        _abgebrochen(str(e))
        _aufraeumen(l)
    except menuwalk.Halt:
        _abgebrochen(ue("Abgebrochen") if abbruch else ue("GTA ist nicht mehr vorne"))


def _bestellen(l: carmenu.Liste, garage_nr: int, etage_nr: int, platz_nr: int) -> str:
    global fortschritt
    ab = laden()
    gar = next((x for x in ab.get("garagen", []) if x["nr"] == garage_nr), None)
    et = next((x for x in (gar or {}).get("etagen", []) if x["nr"] == etage_nr), None) if etage_nr else None
    d = et if etage_nr else gar
    alle = (d or {}).get("plaetze") or (d or {}).get("autos", [])
    if not d or not (1 <= platz_nr <= len(alle)) or not alle[platz_nr - 1]:
        raise carmenu.Fehler(ue("Dieses Auto ist nicht im Abbild – bitte neu scannen"))
    auto, belegt = alle[platz_nr - 1], [x for x in alle if x]
    auto_nr = sum(1 for x in alle[:platz_nr] if x)             # Position in der Liste des Mechanikers
    _setzen(ue("Fordere {1} aus {2} an …", auto, gar["name"] + (f" · {et['name']}" if et else "")))
    fortschritt = ue("Anruf")
    m = l.anrufen()
    fortschritt = ue("Garage {1}", gar["name"])
    _suchen(l, m, garage_nr, gar["name"])
    a = l.oeffnen(gar["name"])
    if et:
        fortschritt = ue("Etage {1}", et["name"])
        k = next((i for i, text in enumerate(l.namen(a)) if carmenu.gleich(text, et["name"])), None)
        if k is None:
            raise carmenu.Fehler(ue("Etage „{1}“ beim Mechaniker nicht gefunden – bitte neu scannen", et["name"]))
        l.gehe(a, k)
        a = l.oeffnen(et["name"])
    if not carmenu.ist_autoliste(a):
        raise carmenu.Fehler(ue("Garage ließ sich nicht öffnen"))
    fortschritt = ue("Auto {1}", auto)
    if a["zaehler"] and a["zaehler"][1] not in (len(belegt), len(belegt) + 1):       # +1: „Verlassen“ zählt mit
        raise carmenu.Fehler(ue("Dort stehen jetzt {1} statt {2} Autos – bitte neu scannen", a["zaehler"][1], len(belegt)))
    a = l.gehe(a, auto_nr if a["zaehler"] else auto_nr - 1, ruhig=True)
    roh = carmenu.markiert_text(a)
    if not gleich(platz_text(roh), auto):
        raise carmenu.Fehler(ue("An Platz {1} steht jetzt „{2}“ statt {3} – bitte neu scannen", auto_nr, roh, auto))
    if vehicles.zustand(roh) == "zerstört":                    # jetzt gerade gelesen, nicht vom letzten Scan
        raise carmenu.Fehler(ue("{1} ist zerstört – erst bei Mors Mutual Insurance zurückholen", auto))
    l.taste("Enter", 14, 0)
    ende = clock.jetzt() + ANGENOMMEN
    while l.offen():                                           # GTA macht das Menü zu, wenn es klappt; sonst steht der Grund darunter
        if clock.jetzt() > ende:
            raise carmenu.Fehler(l.grund() or ue("GTA hat die Bestellung nicht angenommen"))
        clock.schlafen(20)
    return ue("{1} angefordert – der Mechaniker bringt es", auto)
