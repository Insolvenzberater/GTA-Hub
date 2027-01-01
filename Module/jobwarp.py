"""Job-Warp (Wunsch 01.01.): Du bist in einem Job und drückst die Taste – der Hub tritt über Steam einem der Warp-Bots aus
deiner Liste bei. Das klappt absichtlich nicht ganz, und GTA setzt dich dort ab, wo der Job ist.

Die Liste (data/job-warp.json) füllst du selbst mit Steam-Profil-Links, oben steht, wer zuerst dran ist. Den nötigen Link kennt
nur das angemeldete Steam: steam://friends/message/<Nummer> öffnet den Chat des Bots als Reiter, sein Rechtsklick-Menü hat
„Spiel beitreten“. Gelesen wird über die Bedienungshilfen, geklickt per Fensternachricht – Steam kommt dabei nicht nach vorne.
In den Chat schreibt der Hub nie etwas. Seite und Taste gibt es nur, wenn die Skripte freigeschaltet sind (Lib/unlock.py)."""
import html
import json
import os
import re
import threading
import urllib.request
from _ctypes import COMError

from Lib import clock, files, paths, winapi
from Lib.language import ue
from Lib.log import protokoll

DATEI = paths.daten("job-warp.json")
HOECHSTENS = 8
GRUPPE_NR = 103582791475137273                           # dieselbe Gruppe für steam://friends/joinchat
GRUPPE = "https://steamcommunity.com/groups/JobTP2"      # dort findet man Warp-Bots; eigene Profile gibt der Hub nicht vor
STEAM = "steamwebhelper.exe"
SPIEL = "Grand Theft Auto V"                             # steht im Reiter, solange der Bot in GTA ist (jede Sprache)
BEITRETEN = re.compile(r"^(spiel beitreten|join game)$", re.I)
REITER_ZU = re.compile(r"\s*(diesen tab schließen|close this tab)\s*$", re.I)
ZIELMODUS = re.compile(r"ziel(modus|en\b|hilfe|einstellung)|target(ing)?\s*(mode|preference|setting)|aim(ing)?\b", re.I)
FILTERN = re.compile(r"filter", re.I)                      # „Nach Namen filtern“ / „Filter by name“
REITER_MAX, MENUE_MAX = 4000, 2000                       # ms: so lange dürfen Reiter und Menü brauchen
GTA_MAX = 20000                                          # ms vom Beitreten bis zur Frage in GTA
GTA_MAX_LAEDT = 120000                                   # … wenn der Job gerade erst lädt: GTA fragt erst danach
ABSCHLUSS = 60000                                        # ms: so lange auf „Beitritt fehlgeschlagen … Fortfahren“ warten
ZURUECK = re.compile(r"(kehre|zur[üu]ck)\b.{0,20}gta|return\w*\s+to\s+(gta|grand)", re.I)
# So sieht die Lobby eines Jobs aus
LOBBY = re.compile(r"einstellungen|endbedingungen|settings|end\s+conditions|(spieler|players?)\s+\S{1,2}\s+(von|of)\s+\d", re.I)
TAKT = 90 
_LINK = re.compile(r"steamcommunity\.com/(profiles/\d{17}|id/[\w-]{2,64})", re.I)

laeuft = False
abbruch = False
schritt = 0                                              # 1 = Bot suchen, 2 = beitreten, 3 = GTA fragt
meldung = ""                                             # was gerade passiert bzw. zuletzt herauskam
rueckmeldung = None                                      # vom Hub gesetzt: (ok, titel, text)
_lock = threading.RLock()
_liste = None                                            # [{"id", "name"}]


# --- Liste -------------------------------------------------------------------------------------------------------------
def _laden() -> list:
    global _liste
    with _lock:
        if _liste is None:
            try:
                with open(DATEI, encoding="utf-8") as f:
                    roh = json.load(f)["bots"]
            except (OSError, ValueError, KeyError, TypeError):
                roh = []
            _liste = []
            for b in roh[:HOECHSTENS]:
                if isinstance(b, dict) and re.fullmatch(r"\d{17}", str(b.get("id", ""))):
                    _aufnehmen(_liste, str(b["id"]), str(b.get("name", "")), str(b.get("label", "")))
        return _liste


def _aufnehmen(liste: list, id_: str, name: str, label: str = "") -> None:
    """name = wie der Bot in Steam heißt (daran findet ihn der Hub), label = was die Liste zeigt"""
    liste.append({"id": id_, "name": name[:60], "label": label[:30] or _lesbar(name, {b["label"] for b in liste})})


def _lesbar(name: str, vergeben: set) -> str:
    """Viele Bots heißen chinesisch: dann der lateinische Teil des Namens, und wenn es keinen gibt, „Warp-Bot 1“, „Warp-Bot 2“ …"""
    teile = [x.strip(" -_.") for x in re.findall(r"[A-Za-zÀ-ž0-9][A-Za-zÀ-ž0-9 _.'-]*", name)]
    kurz = max((x for x in teile if len(x) > 2), key=len, default="")[:30]
    if kurz and kurz not in vergeben:
        return kurz
    return next(x for x in (f"{kurz or 'Warp-Bot'} {n}" for n in range(1, 99)) if x not in vergeben)


def umbenennen(id_: str, label: str) -> None:
    """Eigener Name in der Liste; leer = wieder der vorgeschlagene"""
    label = re.sub(r"\s+", " ", label).strip()[:30]
    with _lock:
        for b in _laden():
            if b["id"] == id_:
                b["label"] = label or _lesbar(b["name"], {x["label"] for x in _liste if x is not b})
                _speichern()


def _speichern() -> None:
    paths.daten_anlegen()
    with open(DATEI + ".neu", "w", encoding="utf-8") as f:
        json.dump({"bots": _liste}, f, ensure_ascii=False, indent=1)
    files.tauschen(DATEI + ".neu", DATEI)


def neu_laden() -> None:
    global _liste
    with _lock:
        _liste = None


def bots() -> list:
    with _lock:
        return [dict(b) for b in _laden()]


def links(text: str) -> list:
    """Alle Steam-Profile in einem Text, jedes einmal: ["profiles/…", "id/…"]"""
    return list(dict.fromkeys(_LINK.findall(text or "")))


def _profil(pfad: str) -> tuple:
    """Öffentliches Profil -> (Nummer, Name); ("", "") = nicht gefunden"""
    try:
        r = urllib.request.Request(f"https://steamcommunity.com/{pfad}/?xml=1", headers={"User-Agent": "GTA-Hub"})
        with urllib.request.urlopen(r, timeout=10) as a:
            t = a.read(200000).decode("utf-8", "replace")
    except (OSError, ValueError) as e:
        protokoll(f"Job-Warp: Steam-Profil nicht lesbar ({e!r})")
        return "", ""
    nr = re.search(r"<steamID64>(\d{17})</steamID64>", t)
    name = re.search(r"<steamID>(?:<!\[CDATA\[)?(.*?)(?:\]\]>)?</steamID>", t, re.S)
    return (nr[1], html.unescape(name[1]).strip()) if nr and name else ("", "")


def hinzufuegen(text: str) -> tuple:
    """Profil-Links aus einem Text aufnehmen -> (neu, schon da oder voll, nicht gefunden)"""
    neu = alt = weg = 0
    for pfad in links(text):
        nr, name = _profil(pfad)
        with _lock:
            l = _laden()
            if not nr:
                weg += 1
            elif len(l) >= HOECHSTENS or any(b["id"] == nr for b in l):
                alt += 1
            else:
                _aufnehmen(l, nr, name)
                _speichern()
                neu += 1
    return neu, alt, weg


def entfernen(id_: str) -> None:
    global _liste
    with _lock:
        _liste = [b for b in _laden() if b["id"] != id_]
        _speichern()


def hoch(id_: str) -> None:
    """Einen Platz nach vorne"""
    with _lock:
        l = _laden()
        i = next((n for n, b in enumerate(l) if b["id"] == id_), 0)
        if i:
            l[i - 1], l[i] = l[i], l[i - 1]
            _speichern()


def _umbenannt(id_: str) -> str:
    """Der Reiter war nicht zu finden: heißt der Bot inzwischen anders? -> neuer Name oder \"\""""
    _nr, name = _profil(f"profiles/{id_}")
    with _lock:
        for b in _laden():
            if b["id"] == id_ and name and b["name"] != name[:60]:
                protokoll("Job-Warp: Bot heißt jetzt anders – Name aktualisiert")
                b["name"] = name[:60]
                _speichern()
                return b["name"]
    return ""


# --- Steam -------------------------------------------------------------------------------------------------------------
T_KNOPF, T_MENUEPUNKT = 50000, 50011


def _steam_fenster() -> list:
    return [h for h in winapi.fenster_liste() if (winapi.prozess_name(winapi.fenster_pid(h)) or "").lower() == STEAM]


_geholt = set()                                          # Chatfenster, die minimiert waren


def _chat_holen() -> None:
    """Minimiert zeigt das Chatfenster seinen Inhalt nicht (01.01.: kein Bot zu finden) -> ohne Fokus ganz nach hinten stellen"""
    for h in _steam_fenster():
        if winapi.minimiert(h) and winapi.fenster_titel(h) != "Steam":
            _geholt.add(h)
            winapi.ganz_hinten(h)


def aufraeumen() -> None:
    """Danach wieder minimieren, was minimiert war"""
    while _geholt:
        h = _geholt.pop()
        if winapi.existiert(h):
            winapi.minimieren(h)


def _baum(h, typ: int) -> list:
    """Alle Elemente dieses Typs in einem Steam-Fenster, mit Name und Lage"""
    from . import webchannel
    innen = winapi.kind_fenster(h, "Chrome_WidgetWin_1")
    if not innen:
        return []
    winapi.bedienhilfe_wecken(innen)
    a = webchannel._automation()
    cr = a.CreateCacheRequest()
    for p in (30005, 30001):                             # Name, Lage
        cr.AddProperty(p)
    try:
        l = a.ElementFromHandle(innen).FindAllBuildCache(4, a.CreatePropertyCondition(30003, typ), cr)
        return [l.GetElement(i) for i in range(l.Length)]
    except COMError:                                     # das Fenster ging gerade zu
        return []


def _name(e) -> str:
    return re.sub(r"\s+", " ", e.CachedName or "").strip()


def _elemente(h, typ: int) -> list:
    """[(Name, Mitte auf dem Bildschirm)], Mitte None = gerade nicht zu sehen"""
    aus = []
    for e in _baum(h, typ):
        r = e.CachedBoundingRectangle
        aus.append((_name(e), ((r.left + r.right) // 2, (r.top + r.bottom) // 2) if r.right > r.left else None))
    return aus


def _im_spiel(liste: list) -> list:
    """Bots, die laut Steams Chatfenster gerade in GTA sind, in deiner Reihenfolge"""
    da = [n for h in _steam_fenster() for n, _m in _elemente(h, T_KNOPF) if SPIEL in n]
    return [b for b in liste if any(n.startswith(re.sub(r"\s+", " ", b["name"]).strip() + " ") for n in da)]


def _status_holen(liste: list) -> list:
    """Wer nicht dein Freund ist, dessen Status kennt Steam erst, wenn man ihn im Gruppenchat sucht. Der Hub öffnet den Chat der
    Gruppe im Hintergrund und sucht nacheinander die Namen, bis einer in GTA ist. Geschrieben wird dort nichts."""
    from comtypes.gen import UIAutomationClient as U

    def muster(e, nr, art):
        return e.GetCurrentPattern(nr).QueryInterface(art)

    def suchfeld():
        """Nur der Gruppenchat hat neben dem Schreibfeld eins zum Filtern"""
        for h in _steam_fenster():
            for e in _baum(h, 50004):
                if FILTERN.search(_name(e)):
                    return e
        return None
    feld = suchfeld()
    if not feld:
        vorher = {_name(e) for h in _steam_fenster() for e in _baum(h, T_KNOPF)}
        os.startfile(f"steam://friends/joinchat/{GRUPPE_NR}")

        def neuer():
            return next((e for h in _steam_fenster() for e in _baum(h, T_KNOPF) if REITER_ZU.search(_name(e)) and _name(e) not in vorher), None)
        reiter = _bis(lambda: suchfeld() or neuer(), 5000)
        feld = suchfeld()
        if not feld and reiter:                          # im Hintergrund geöffnet: Reiter nach vorne holen
            muster(reiter, 10000, U.IUIAutomationInvokePattern).Invoke()
            feld = _bis(suchfeld, 2500)
    if not feld:
        protokoll("Job-Warp: Gruppenchat geht nicht auf – bist du in der Steam-Gruppe?")
        return []
    wert = muster(feld, 10002, U.IUIAutomationValuePattern)
    try:
        for b in liste:
            wert.SetValue(b["name"])
            da = _bis(lambda: _im_spiel(liste), 1500)
            if da:
                return da
    finally:
        wert.SetValue("")
    return []


def _bis(pruefen, ms: float):
    """pruefen() so lange wiederholen, bis es etwas liefert; None = Zeit um oder abgebrochen"""
    ende = clock.jetzt() + ms
    while not abbruch:
        try:
            w = pruefen()
        except (OSError, COMError):                      # das Fenster ging gerade zu
            w = None
        if w or clock.jetzt() >= ende:
            return w
        clock.schlafen(80)
    return None


class _Ruhig:
    """Solange es läuft, darf sich kein Steam-Fenster nach vorne holen; tut es ein neues doch, kommt dein Fenster sofort zurück.
    Ausnahme „menue“: Steams Rechtsklick-Menü geht wieder zu, sobald es nicht mehr vorne ist (01.01.: der Hub holte GTA zurück, und
    „Spiel beitreten“ war weg). Solange es offen ist, bleibt es also vorne, dein Fenster kommt gleich nach dem Klick."""
    menue = False

    def __enter__(self):
        self.vorher, self.fenster, self.ende = winapi.vordergrund(), set(), threading.Event()
        self.halten()
        self.t = threading.Thread(target=self._lauf, daemon=True, name="Job-Warp-Fokus")
        self.t.start()
        return self

    def halten(self) -> None:
        _chat_holen()
        for h in _steam_fenster():
            if h not in self.fenster:
                self.fenster.add(h)
                winapi.ohne_aktivierung(h, True)

    def _lauf(self) -> None:
        while not self.ende.wait(0.03):
            if self.menue:
                continue
            self.halten()
            if winapi.vordergrund() in self.fenster and self.vorher not in self.fenster:
                winapi.aktivieren(self.vorher)

    def __exit__(self, *_):
        self.ende.set()
        self.t.join(1)
        v = winapi.vordergrund()
        if v != self.vorher and self.vorher not in self.fenster and (winapi.prozess_name(winapi.fenster_pid(v)) or "").lower() == STEAM:
            winapi.aktivieren(self.vorher)
        for h in self.fenster:
            winapi.ohne_aktivierung(h, False)


def _reiter(name: str):
    """(Fenster, Mitte, in GTA?) des Chat-Reiters mit diesem Namen oder None. Bei vielen Reitern kann er aus der Leiste gerutscht
    sein: dann wird er hereingeholt, sonst ginge der Klick daneben."""
    for h in _steam_fenster():
        for n, m in _elemente(h, T_KNOPF):
            if REITER_ZU.search(n) and n.startswith(name + " "):
                if not _zu_sehen(h, m):
                    _hereinholen(h, n)
                    m = _bis(lambda: next((q for t, q in _elemente(h, T_KNOPF) if t == n and _zu_sehen(h, q)), None), 800)
                return (h, m, SPIEL in n) if m else None
    return None


def _zu_sehen(h, mitte) -> bool:
    r = winapi.innen_rechteck(h)
    return bool(mitte and r) and r[0] + 20 < mitte[0] < r[0] + r[2] - 20


def _hereinholen(h, name: str) -> None:
    from comtypes.gen import UIAutomationClient as U
    for e in _baum(h, T_KNOPF):
        if _name(e) == name:
            e.GetCurrentPattern(10017).QueryInterface(U.IUIAutomationScrollItemPattern).ScrollIntoView()
            return


def _offen(bot: dict) -> tuple:
    """Chat des Bots als Reiter öffnen -> ("ok", Reiter), ("nicht im spiel", None) oder ("fehler", None)"""
    name = re.sub(r"\s+", " ", bot["name"]).strip()
    da = _reiter(name)
    if not da:
        os.startfile(f"steam://friends/message/{bot['id']}")
        da = _bis(lambda: _reiter(name), REITER_MAX)
        if not da and not abbruch:
            neu = _umbenannt(bot["id"])
            name = neu or name
            da = _bis(lambda: _reiter(name), 1000) if neu else None
        if not da:
            return "fehler", None
    if not da[2]:                                        # frisch geöffnet: das Spiel kommt einen Moment später dazu
        da = _bis(lambda: (r := _reiter(name)) and r[2] and r, 1200)
        if not da:
            return "nicht im spiel", None
    return "ok", da


def _beitreten(bot: dict, ruhe: _Ruhig) -> str:
    """-> "ok", "nicht im spiel" oder "fehler" """
    r, da = _offen(bot)
    if r != "ok":
        return r
    h, mitte, _ = da
    vorher = set(_steam_fenster())
    ruhe.menue = True
    winapi.klick_nachricht(winapi.kind_fenster(h, "Chrome_RenderWidgetHostHWND"), *mitte, rechts=True)

    def eintrag():
        for m in set(_steam_fenster()) - vorher:
            for n, p in _elemente(m, T_MENUEPUNKT):
                if p and BEITRETEN.match(n):
                    return m, p
        return None
    menue = _bis(eintrag, MENUE_MAX)
    if not menue or abbruch:
        for m in set(_steam_fenster()) - vorher:         # Menü nicht offen stehen lassen
            winapi.schliessen(m)
        return "nicht im spiel"
    clock.schlafen(120)                                  # das Menü geht noch auf: erst klicken, wenn es steht
    m, p = eintrag() or menue
    winapi.klick_nachricht(winapi.kind_fenster(m, "Chrome_RenderWidgetHostHWND"), *p)
    return "ok"


# --- GTA ---------------------------------------------------------------------------------------------------------------
def _gta(warten: float = GTA_MAX) -> str:
    """Nach dem Beitreten -> "bestätigt", "zielmodus", "fehler: …" oder "" (GTA sagt nichts)"""
    from . import crew
    ende, treffer, fehler, gesehen = clock.jetzt() + warten, 0, 0, set()
    while clock.jetzt() < ende and not abbruch:
        clock.schlafen(TAKT)
        g = winapi.gta_fenster()
        t = crew._gta_text(g) if g else ""
        _merken(t, gesehen)
        if t and ZIELMODUS.search(t) and "?" in t:       # anderer Zielmodus: Nein, der nächste Bot ist dran
            crew.taste_in_gta(g, "Esc")
            return "zielmodus"
        fehler = fehler + 1 if crew.gta_fehler(t) else 0
        if fehler >= 2:
            _wegklicken(g)
            # „… Kehre zurück zu GTA Online“ ist das gewollte Ende, auch wenn die Frage davor schon jemand bestätigt hat
            return "bestätigt" if ZURUECK.search(t) else "fehler: " + crew._kurz_text(t, 70)
        treffer = treffer + 1 if crew.beitritt_frage(t) else 0
        if treffer >= 2:
            if not crew.taste_in_gta(g, "Enter"):
                return "fehler: " + ue("GTA kam nicht nach vorne")
            _abschluss(gesehen)
            return "bestätigt"
    return ""


def _wegklicken(g) -> None:
    """GTAs Fehlermeldung mit „Ok“ schließen. Bleibt sie stehen, läse der nächste Versuch sie gleich wieder."""
    from . import crew
    for _ in range(2):
        if not crew.taste_in_gta(g, "Enter") or _bis(lambda: not crew.gta_fehler(crew._gta_text(g)), 2500):
            return


def _merken(t: str, gesehen: set) -> None:
    if LOBBY.search(t or ""):                            # die Lobby selbst ist keine Meldung
        return
    kurz = re.sub(r"\s+", " ", t or "")[:160]
    if kurz and kurz not in gesehen and len(gesehen) < 20:
        gesehen.add(kurz)
        protokoll("Job-Warp: GTA zeigt: " + kurz)


def _abschluss(gesehen: set) -> bool:
    """Der Beitritt soll scheitern: „Beitritt zur Sitzung … fehlgeschlagen. Kehre zurück zu GTA Online.“ Mit „Fortfahren“ (Enter)
    steht man am Job. True = weggeklickt"""
    from . import crew
    ende, treffer = clock.jetzt() + ABSCHLUSS, 0
    while clock.jetzt() < ende and not abbruch:
        clock.schlafen(TAKT)
        g = winapi.gta_fenster()
        t = crew._gta_text(g) if g else ""
        _merken(t, gesehen)
        treffer = treffer + 1 if crew.gta_fehler(t) and ZURUECK.search(t) else 0
        if treffer >= 2:
            return crew.taste_in_gta(g, "Enter")
    return False


# --- Ablauf ------------------------------------------------------------------------------------------------------------
def grund() -> str:
    """Warum es gerade nicht geht, "" = geht"""
    if not _laden():
        return ue("Noch kein Bot in der Liste")
    if not winapi.gta_fenster():
        return ue("GTA läuft nicht")
    return ""


def bereit():
    """Der erste Bot der Liste, der gerade in GTA ist – sein Chat ist dann offen; None = keiner. Meist reicht ein Blick auf die
    offenen Reiter (0,1 s), sonst fragt der Hub den Gruppenchat."""
    global abbruch
    abbruch = False
    liste = bots()
    with _Ruhig():
        for bot in _im_spiel(liste) or _status_holen(liste) or liste:
            if not abbruch and _offen(bot)[0] == "ok":
                return bot
    return None


def sofort(bot: dict, lobby, melden) -> tuple:
    """Für den Teleporter: Man ist schon im Job, also nicht beim ersten Haken aufgeben. Kommt GTA nicht zum Bot durch, landet man
    wieder in der Lobby des Jobs, und der nächste ist dran, zum Schluss noch einmal der erste. lobby() wartet auf die Lobby,
    melden(text) sagt, was gerade läuft."""
    alle = bots()
    warum = ue("Steam bietet bei keinem Bot „Spiel beitreten“ an")
    for nr, b in enumerate([bot] + [x for x in alle if x["id"] != bot["id"]] + [bot], 1):
        platz = next((i for i, x in enumerate(alle, 1) if x["id"] == b["id"]), 0)
        for _ in range(2 if b is bot else 1):            # Steams Menü geht manchmal nicht auf
            with _Ruhig() as ruhe:
                r = _beitreten(b, ruhe)
            protokoll(f"Job-Warp: Versuch {nr}, Bot auf Platz {platz}: {r}")
            if r == "ok" or abbruch:
                break
        if abbruch:
            break
        if r != "ok":
            continue
        g = _gta(GTA_MAX_LAEDT)
        if g == "bestätigt":
            return True, ue("Job-Warp"), ""
        warum = _warum(g)
        protokoll(f"Job-Warp: {warum}")
        if abbruch or not g:
            break
        melden(ue("Dieser Bot ging nicht, der nächste ist dran"))
        if not lobby():
            break
    return False, ue("Kein Job-Warp"), ue("Abgebrochen") if abbruch else ue("{1}. Du bist noch im Job, mit Esc kommst du heraus", warum.rstrip("."))


def _warum(g: str) -> str:
    return ue("Der Bot hat einen anderen Zielmodus") if g == "zielmodus" else ue("GTA: {1}", g[8:]) if g else ue("GTA hat nicht reagiert")


def starten() -> None:
    global laeuft, abbruch, schritt
    with _lock:
        if laeuft:
            abbruch = True                               # nochmal drücken = abbrechen
            return
        laeuft, abbruch, schritt = True, False, 1
    threading.Thread(target=_lauf, daemon=True, name="Job-Warp").start()


def _lauf() -> None:
    global laeuft, schritt, meldung
    erg = (False, ue("Kein Job-Warp"), ue("Unerwarteter Fehler – siehe Protokoll"))
    try:
        erg = _versuchen()
    except Exception as e:                               # nie den Hub mitreißen
        protokoll(f"Job-Warp: Fehler {e!r}")
    finally:
        aufraeumen()
        laeuft, schritt, meldung = False, 0, erg[2]
        protokoll(f"Job-Warp: {erg[1]} – {erg[2]}")
        if rueckmeldung:
            rueckmeldung(*erg)


def _versuchen() -> tuple:
    global schritt, meldung
    warum = grund()
    if warum:
        return False, ue("Kein Job-Warp"), warum
    liste, zuletzt = bots(), ue("Keiner deiner Bots ist gerade in GTA")
    for nr, bot in enumerate(liste, 1):
        schritt, meldung = 1, ue("Bot {1} von {2}", nr, len(liste))
        with _Ruhig() as ruhe:
            r = _beitreten(bot, ruhe)
        protokoll(f"Job-Warp: Bot {nr} von {len(liste)}: {r}")
        if abbruch:
            break
        if r != "ok":
            zuletzt = ue("Steam hat den Chat der Bots nicht geöffnet") if r == "fehler" and nr == len(liste) == 1 else zuletzt
            continue
        schritt, meldung = 3, ue("Warte auf die Frage in GTA")
        g = _gta()
        if g == "bestätigt":
            return True, ue("Job-Warp läuft"), ue("Beitritt bestätigt, GTA setzt dich am Job ab")
        if abbruch:
            break
        zuletzt = _warum(g)
    return False, ue("Kein Job-Warp"), ue("Abgebrochen") if abbruch else zuletzt
