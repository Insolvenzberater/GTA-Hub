"""Wunsch 20.12.: Server-eigene Discord-Smileys (:kekw:, :PepeGamer: …) als echtes Bild im Chat-Overlay.

Discord verrät über die Bedienungshilfen nur Name und Lage eines Smileys, nicht die Bild-Adresse. Darum fotografiert
der Hub jedes Smiley einmal aus dem unsichtbaren Browser ab (PrintWindow), stellt es vom Discord-Hintergrund frei und
legt es unter data\\Emojis ab. Ein größeres Foto (Discords „Jumbo“-Smileys, 48 px) ersetzt ein kleineres.
Ohne Foto (noch nicht gesehen / Modus aus) zeigt das Overlay wie bisher ein passendes echtes Smiley (Lib/smileys)."""
import os
import re
import threading

from Lib import emojilist, files, paths, clock

ORDNER = paths.daten("Emojis")
MUSTER = re.compile(r":[A-Za-z0-9_~\-]{2,40}:")
GANZ = re.compile(r"^:[A-Za-z0-9_~\-]{2,40}:$")
NEU_VERSUCH = 15000                      # ms: so lange nach einem Fehlversuch nicht nochmal dasselbe Smiley

stand = 0                                # zählt hoch, sobald ein Bild dazukommt (Overlay baut dann neu)
_groessen = None                         # Name -> Kantenlänge des gespeicherten Fotos
_versucht = {}                           # Name -> Zeitpunkt des letzten Fehlversuchs
_lock = threading.Lock()


def schalter(name: str) -> bool:
    """1.3.8 (Wunsch 26.12.): Smileys, Bilder und GIFs einzeln. Vorher gab es nur „Smileys“ für alles – das gilt weiter,
    bis der einzelne Schalter zum ersten Mal gedrückt wird."""
    from Lib import ini
    from Module import crew
    wert = ini.lesen(crew.INI, "Crew", name, "")
    return (wert or ini.lesen(crew.INI, "Crew", "Smileys", "1")) != "0"


def schalter_setzen(name: str, wert: bool) -> None:
    from Lib import ini
    from Module import crew
    paths.daten_anlegen()
    if name == "Smileys":                                # die anderen beiden behalten, was sie gerade sind
        for x in ("Bilder", "GIFs"):
            ini.schreiben(crew.INI, "Crew", x, "1" if schalter(x) else "0")
    ini.schreiben(crew.INI, "Crew", name, "1" if wert else "0")
    global stand
    stand += 1


def an() -> bool:
    return schalter("Smileys")


def an_setzen(wert: bool) -> None:
    schalter_setzen("Smileys", wert)


def bilder_an() -> bool:
    return schalter("Bilder")


def _datei(name: str) -> str:
    roh = name.strip(":")
    return os.path.join(ORDNER, re.sub(r"[^A-Za-z0-9_~\-]", "_", roh) + ".png")


def _laden() -> dict:
    global _groessen
    if _groessen is None:
        g = {}
        try:
            for f in os.listdir(ORDNER):
                if f.lower().endswith(".png"):
                    m = re.search(r"\.(\d+)\.png$", f)
                    if m:
                        g[":" + f[:m.start()] + ":"] = int(m.group(1))
        except OSError:
            pass
        _groessen = g
    return _groessen


def groesse(name: str) -> int:
    return _laden().get(name, 0)


_geprueft = None                         # Namen, deren Foto seit 1.1.80 sicher das richtige Stück zeigt


def _geprueft_laden() -> set:
    global _geprueft
    if _geprueft is None:
        import json
        try:
            with open(paths.darin(ORDNER, "Emojis/checked.json"), encoding="utf-8") as f:
                _geprueft = set(json.load(f))
        except (OSError, ValueError, TypeError):
            _geprueft = set()
    return _geprueft


def _geprueft_merken(name: str) -> None:
    import json
    if name in _geprueft_laden():
        return
    _geprueft.add(name)
    try:
        with open(paths.darin(ORDNER, "Emojis/checked.json"), "w", encoding="utf-8") as f:
            json.dump(sorted(_geprueft), f, ensure_ascii=False)
    except OSError:
        pass


# --- 1.1.84: Smileys selbst verschicken -------------------------------------------------------------------------------
# Ohne Nitro kommt ein Smiley nur als Bild an, wenn es zum Server der Crew gehört und nicht animiert ist. Alle anderen
# macht Discord beim Abschicken zu Text (:name:) – verloren geht nichts (Echt-Test 23.12.). Was bei diesem Konto geht,
# liest der Hub in Discords eigener Auswahl nach (channel.smileys_pruefen): 1.1.104 – Discord hängt an jedes gesperrte
# Smiley ein Schloss, auch an animierte. Gesperrte zeigt die Auswahl gar nicht (Wunsch 24.12.). Mit Nitro
# gehen auch animierte und die von allen Servern, auf denen man selbst ist.
SENDBAR_FRISCH = 86400                   # s: danach nochmal nachsehen (neue Smileys, Nitro gekauft oder abgelaufen)
_sendbar = None                          # für den Server des offenen Chats: Name -> [geht, Zeitpunkt]
_je_server = None                        # 2.0: Server -> dasselbe. Jeder Chat zeigt nur, was dort wirklich geht
_server = None                           # Server des offenen Chats, "" = Direktnachricht, None = noch keiner gewählt
_benutzt = None                          # Name -> Zeitpunkt, zuletzt selbst verschickt


def _json_laden(datei: str) -> dict:
    import json
    try:
        with open(paths.darin(ORDNER, "Emojis/" + datei), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _json_schreiben(datei: str, d: dict) -> None:
    import json
    try:
        os.makedirs(ORDNER, exist_ok=True)
        ziel = paths.darin(ORDNER, "Emojis/" + datei)
        with open(ziel + ".neu", "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False)
        files.tauschen(ziel + ".neu", ziel, 0.3)
    except OSError:
        pass


def _sendbar_laden() -> dict:
    global _sendbar, _je_server
    if _sendbar is None:
        d = _json_laden("sendable.json")
        je = d.get("je")
        if not isinstance(je, dict):                     # bis 1.9.9 gab es nur einen Server in der Datei
            alt = {k: v for k, v in d.items() if isinstance(v, list) and len(v) == 2}
            je = {alt["server"][0]: alt} if "server" in alt else {}
        _je_server = {s: {k: v for k, v in x.items() if isinstance(v, list) and len(v) == 2} for s, x in je.items()}
        if _server is None:                              # noch kein Chat offen: der zuletzt nachgesehene
            _sendbar = max(_je_server.values(), key=lambda x: x.get("server", ("", 0))[1], default={})
        elif _server:
            _sendbar = _je_server.setdefault(_server, {})
        else:
            _sendbar = _direkt()
    return _sendbar


def _direkt() -> dict:
    """Direktnachricht: Eigene Smileys der Server gehen dort nur mit Nitro."""
    d = {"schloss": [True, 0], "server": ["", 0], "alle2": ["", 0]}
    for x in _je_server.values():
        if x.get("nitro", (False, 0))[0]:
            d.update({k: v for k, v in x.items() if k.startswith(":")})
    return d


def server_setzen(server: str) -> None:
    """Anderer Chat offen? Dann gilt ab sofort dessen Liste."""
    global _sendbar, _server, stand
    if server != _server:
        with _lock:
            _server, _sendbar = server, None
            stand += 1


def _sendbar_schreiben(d: dict) -> None:
    if _je_server is None:
        _json_schreiben("sendable.json", d)
        return
    if d.get("server", ("", 0))[0]:
        _je_server[d["server"][0]] = d
    _json_schreiben("sendable.json", {"je": _je_server})


def sendbar(name: str):
    """True/False, None = noch nicht gesehen."""
    e = _sendbar_laden().get(name)
    return bool(e[0]) if e else None


def sendbar_merken(ergebnis: dict, server: str = "", nitro=None) -> None:
    """{Name: Discord lässt es dieses Konto verschicken}"""
    import time
    if not ergebnis and nitro is None:
        return
    with _lock:
        d = _sendbar_laden()
        for n, g in ergebnis.items():
            d[n] = [bool(g), int(time.time())]
        d["server"], d["schloss"] = [server, int(time.time())], [True, int(time.time())]
        if nitro is not None:
            d["nitro"] = [bool(nitro), int(time.time())]
        _sendbar_schreiben(d)


def voll_merken(server: str, fehlen: int = 0) -> None:
    """1.3.9: Discords ganze Liste dieses Servers ist durchgesehen. fehlen: so viele ließen sich nicht aufnehmen –
    dann schon nach ein paar Stunden nochmal."""
    import time
    with _lock:
        d = _sendbar_laden()
        d["alle2"] = [server, int(time.time()) - (SENDBAR_FRISCH - 7200 if fehlen else 0)]
        _sendbar_schreiben(d)


def voll(server: str) -> bool:
    """Discords ganze Liste schon übernommen und noch frisch?"""
    import time
    a = _sendbar_laden().get("alle2")            # „alle“ war bis 1.3.13: ohne Abgleich gleicher Namen
    return bool(a) and (not server or a[0] == server) and 0 <= time.time() - a[1] < SENDBAR_FRISCH


def sendbar_offen(server: str) -> list:
    """Gesammelte Smileys, bei denen (wieder) nachgesehen werden muss – alle, wenn es ein anderer Server ist als
    beim letzten Mal ("" = einfach alle)."""
    import time
    d, jetzt = _sendbar_laden(), time.time()
    alle = sorted(list(_laden()))
    if not server or (d.get("server") or [""])[0] != server or "schloss" not in d:     # vor 1.1.104: ohne Schlösser
        return alle
    return [n for n in alle if n not in d or not 0 <= jetzt - d[n][1] < SENDBAR_FRISCH]


_animiert = None                         # Discord-Kennung -> bool (bis 1.1.103 gesammelt, zählt nur noch ohne Schlösser)


def _animiert_laden() -> dict:
    global _animiert
    if _animiert is None:
        _animiert = _json_laden("animated.json")
    return _animiert


def animiert(name: str):
    """True/False, None = nicht bekannt."""
    d = _animiert_laden()
    return d.get(name, d.get(_kennungen_gemerkt().get(name, "")))


_kenn = (-1, {})


def _kennungen_gemerkt() -> dict:
    global _kenn
    if _kenn[0] != stand or not _kenn[1]:
        _kenn = (stand, _kennungen())
    return _kenn[1]


def bereit(server: str) -> bool:
    """Weiß der Hub schon, was auf diesem Server geht? Sonst zeigt die Auswahl erst einen Ladebildschirm."""
    d = _sendbar_laden()
    return "schloss" in d and "alle2" in d and (not server or d["server"][0] == d["alle2"][0] == server)


def geht(name: str) -> bool:
    """Kommt es bei diesem Konto als Bild an? Noch nie nachgesehen (Chat aus …): ja, wenn nichts dagegen spricht."""
    d, g = _sendbar_laden(), sendbar(name)
    if g is None and "server" in d:              # neu gesammelt: erst zeigen, wenn nachgesehen ist
        return False
    return g is not False and ("schloss" in d or not animiert(name))


def benutzt_merken(text: str) -> None:
    import time
    global _benutzt
    namen = [n for n in MUSTER.findall(text or "") if groesse(n)] + [z for z in emojilist.ALLE if z in (text or "")]
    if not namen:
        return
    if _benutzt is None:
        _benutzt = _json_laden("used.json")
    for i, n in enumerate(namen):
        _benutzt[n] = time.time() + i / 1000
    _json_schreiben("used.json", _benutzt)


def sendbare() -> list:
    """Alle Smileys, die du verschicken kannst (Foto da und sicher das richtige)."""
    return [n for n in list(_laden()) if zeigbar(n) and geht(n)]


def auswahl(suche: str = "", zuletzt_max: int = 9, alle: list | None = None) -> tuple:
    """-> (zuletzt benutzt, alle) für die Tafel. suche: nur passende, Anfang des Namens zuerst. alle: Stand beim Öffnen
    der Tafel – solange sie offen ist, kommt und verschwindet nichts."""
    global _benutzt
    if _benutzt is None:
        _benutzt = _json_laden("used.json")
    s = suche.strip(":").lower()
    alle = sorted(sendbare() if alle is None else alle, key=lambda n: (not n[1:].lower().startswith(s), n.lower()))
    if s:
        return [], [n for n in alle if s in n.lower()]
    return sorted((n for n in alle if n in _benutzt), key=lambda n: -_benutzt[n])[:zuletzt_max], alle


def zuletzt_normale(hoechstens: int) -> list:
    """Die normalen Emojis, die du zuletzt verschickt hast"""
    global _benutzt
    if _benutzt is None:
        _benutzt = _json_laden("used.json")
    return sorted((n for n in _benutzt if n in emojilist.ALLE), key=lambda n: -_benutzt[n])[:hoechstens]


def sichere_groesse(name: str) -> int:
    """Größe des Fotos, 0 = fehlt oder stammt von vor 1.1.80: da konnte ein halb rausgescrolltes Smiley ein Stück der
    Discord-Kopfzeile zeigen („runningapple“ = „| pc-cr…“). Solche werden beim nächsten Auftauchen neu fotografiert.
    Die scharfen (HD) sind einzeln wiedererkannt und damit sicher."""
    k = groesse(name)
    return k if k >= HD or name in _geprueft_laden() else 0


def zeigbar(name: str) -> bool:
    """1.1.91: Foto da UND sicher das richtige? Alte, nie bestätigte (vor 1.1.80) zeigten manchmal ein Stück Chat statt
    des Smileys. Sie bleiben liegen, erscheinen aber erst wieder, wenn sie bestätigt oder neu fotografiert sind."""
    return groesse(name) > 0 and (sichere_groesse(name) > 0 or name in _kennungen_gemerkt())


def braucht(name: str, kante: int) -> bool:
    """Lohnt sich ein Foto in dieser Größe? (neu, oder deutlich größer als das gespeicherte)"""
    if not GANZ.match(name):
        return False
    if clock.jetzt() - _versucht.get(name, -10 ** 9) < NEU_VERSUCH:
        return False
    return kante >= sichere_groesse(name) + 6


# --- 1.3.14 (Bericht 26.12.): zwei Server, derselbe Name ------------------------------------------------------------
# Jemand schickte „:salute:“ von einem anderen Server, im Overlay stand das gleichnamige vom Crew-Server. Discord nennt nur
# den Namen – also wird jedes Smiley einer Nachricht einmal mit dem gemerkten Bild verglichen. Sieht es anders aus, gehört
# sein Bild nur zu dieser Nachricht (Emojis\\Others). Wählbar ist es nie: die Tafel kennt nur die eigenen.
GLEICH = 28.0                            # bis hierhin dasselbe Smiley (nachgemessen: gleiche < 27, fremde meist > 50)
ANDERE_MAX = 150                         # so viele fremde Bilder bleiben liegen
ZUORD_MAX = 400                          # … und für so viele Nachrichten ist gemerkt, welches Bild gilt
_andere = None                           # Stamm -> Kante
_zuord = None                            # Nachrichten-ID -> {Name: Stamm oder "" (das gemerkte stimmt)}
_vom_server = None                       # Namen, deren Bild sicher aus Discords Liste stammt


def _andere_ordner() -> str:
    return paths.darin(ORDNER, "Emojis/Others")


def _andere_laden() -> dict:
    global _andere
    if _andere is None:
        g = {}
        try:
            for f in os.listdir(_andere_ordner()):
                m = re.match(r"^(.+)\.(\d+)\.png$", f)
                if m:
                    g[m.group(1)] = max(int(m.group(2)), g.get(m.group(1), 0))
        except OSError:
            pass
        _andere = g
    return _andere


def _zuord_laden() -> dict:
    global _zuord
    if _zuord is None:
        _zuord = {k: v for k, v in _json_laden("matches.json").items() if k.isdigit() and isinstance(v, dict)}
    return _zuord


def _zuordnen(nid: str, name: str, stamm: str) -> None:
    with _lock:
        z = _zuord_laden()
        z.setdefault(str(nid), {})[name] = stamm
        for alt in sorted(z, key=int)[:-ZUORD_MAX]:
            del z[alt]
        _json_schreiben("matches.json", z)


def zugeordnet(nid: str, name: str) -> bool:
    return name in _zuord_laden().get(str(nid), {})


def fuer(nid: str, wort: str) -> str:
    """Wort „:name:“ (evtl. mit Leerzeichen dahinter) -> dasselbe, oder ein Zeiger auf das Bild genau dieser Nachricht."""
    name = wort.strip()
    stamm = _zuord_laden().get(str(nid or ""), {}).get(name, "")
    return wort.replace(name, "\0" + stamm) if stamm and stamm in _andere_laden() else wort


def vom_server(name: str) -> bool:
    global _vom_server
    if _vom_server is None:
        _vom_server = set(_json_laden("server.json"))
    return name in _vom_server


def _andere_datei(stamm: str, kante: int) -> str:
    return os.path.join(_andere_ordner(), f"{stamm}.{kante}.png")


def _andere_ablegen(name: str, img) -> str:
    """Fremdes Bild ablegen -> sein Stamm. Älteste fliegen raus."""
    import zlib
    import cv2
    import numpy as np
    global stand
    ok, daten = cv2.imencode(".png", np.ascontiguousarray(img))
    if not ok:
        return ""
    roh, kante = daten.tobytes(), max(img.shape[:2])
    stamm = re.sub(r"[^A-Za-z0-9_~\-]", "_", name.strip(":")) + f"~~{zlib.crc32(roh):08x}"
    with _lock:
        os.makedirs(_andere_ordner(), exist_ok=True)
        with open(_andere_datei(stamm, kante), "wb") as f:
            f.write(roh)
        a = _andere_laden()
        a[stamm] = kante
        if len(a) > ANDERE_MAX:
            def alter(s):
                try:
                    return os.path.getmtime(_andere_datei(s, a[s]))
                except OSError:
                    return 0.0
            for s in sorted(a, key=alter)[:len(a) - ANDERE_MAX]:
                try:
                    os.remove(_andere_datei(s, a[s]))
                except OSError:
                    pass
                del a[s]
        stand += 1
    return stamm


def gleich(a, b) -> bool:
    """Zeigen zwei Bilder (BGRA, eins davon quadratisch) dasselbe Smiley?"""
    if a is None or b is None or a.ndim != 3 or b.ndim != 3 or a.shape[2] != 4 or b.shape[2] != 4:
        return False
    if a.shape[0] != a.shape[1] or (b.shape[0] == b.shape[1] and b.shape[0] < a.shape[0]):
        a, b = b, a                                      # verglichen wird in der kleineren Größe
    return a.shape[0] == a.shape[1] and _abweichung(a, b, True) <= GLEICH


def _bild_lesen(p: str):
    import cv2
    return cv2.imread(p, cv2.IMREAD_UNCHANGED) if p else None


def chat_foto(nid: str, name: str, bgra, hg) -> str:
    """Foto eines Smileys aus genau dieser Nachricht -> „gleich“, „anders“ oder "" (noch nicht geladen)."""
    rein = freistellen(bgra, hg)
    if min(bgra.shape[:2]) < 10 or int((rein[:, :, 3] > 40).sum()) < bgra.shape[0] * bgra.shape[1] * 0.08:
        return ""
    haupt = _bild_lesen(pfad(name))
    if haupt is None or animiert(name) or gleich(rein, haupt):    # animiert: sieht auf jedem Foto anders aus
        _zuordnen(nid, name, "")
        return "gleich"
    vorn = re.sub(r"[^A-Za-z0-9_~\-]", "_", name.strip(":")) + "~~"
    stamm = next((s for s, k in list(_andere_laden().items())
                  if s.startswith(vorn) and gleich(rein, _bild_lesen(_andere_datei(s, k)))), "")
    if not stamm:
        stamm = _andere_ablegen(name, rein)
    if stamm:
        global stand
        _zuordnen(nid, name, stamm)
        stand += 1
    return "anders" if stamm else ""


def liste_foto(name: str, bgra, hg) -> bool:
    """Foto aus Discords eigener Liste: das ist sicher das, was beim Verschicken ankommt. Stand unter dem Namen bisher
    eins von einem anderen Server, zieht das um – die Nachrichten damit behalten es."""
    global stand
    rein = freistellen(bgra, hg)
    if int((rein[:, :, 3] > 40).sum()) < bgra.shape[0] * bgra.shape[1] * 0.08:
        return False
    alt = pfad(name)
    haupt = _bild_lesen(alt)
    if haupt is not None and not animiert(name) and not gleich(rein, haupt):
        stamm = _andere_ablegen(name, haupt)
        with _lock:
            for d in _zuord_laden().values():
                if d.get(name) == "":
                    d[name] = stamm
            _json_schreiben("matches.json", _zuord_laden())
            _laden().pop(name, None)
            try:
                os.remove(alt)
            except OSError:
                pass
            k = _kennungen()
            if k.pop(name, None):                        # sonst holte das Schärfen wieder das fremde
                _json_schreiben("ids.json", k)
            stand += 1
        haupt = None
    if haupt is None or not sichere_groesse(name):
        if not speichern(name, bgra, hg):
            return False
    vom_server(name)
    with _lock:
        _vom_server.add(name)
        _json_schreiben("server.json", {n: 1 for n in sorted(_vom_server)})
    return True


def pfad(name: str) -> str:
    if name.startswith("\0"):                            # Bild genau einer Nachricht (fuer)
        k = _andere_laden().get(name[1:], 0)
        return _andere_datei(name[1:], k) if k else ""
    k = groesse(name)
    return _datei(name)[:-4] + f".{k}.png" if k else ""


def fehlversuch(name: str) -> None:
    _versucht[name] = clock.jetzt()


def freistellen(bgra, hg):
    """Ausschnitt (h, w, 4 BGRA) vor einfarbigem Discord-Hintergrund hg (B, G, R) -> BGRA mit Alpha.
    Durchsichtig wird nur Hintergrund, der vom Rand her zusammenhängt – dunkle Stellen IM Smiley bleiben deckend
    (sonst wirkt es auf hellem Schnee blass). Die Kante wird 1 px weich ausgeblendet."""
    import numpy as np
    import cv2
    h, w = bgra.shape[:2]
    c = bgra[:, :, :3].astype(np.int16)
    abw = np.abs(c - np.array(hg, np.int16).reshape(1, 1, 3)).max(axis=2)
    aehnlich = (abw <= 14).astype(np.uint8)
    hinten = np.zeros((h, w), np.uint8)
    maske = np.zeros((h + 2, w + 2), np.uint8)
    maske[1:-1, 1:-1] = 1 - aehnlich                             # floodFill füllt nur, wo maske == 0
    for x in range(w):
        for y in (0, h - 1):
            if aehnlich[y, x] and not hinten[y, x]:
                cv2.floodFill(hinten, maske, (x, y), 1, flags=4 | (1 << 8))
    for y in range(h):
        for x in (0, w - 1):
            if aehnlich[y, x] and not hinten[y, x]:
                cv2.floodFill(hinten, maske, (x, y), 1, flags=4 | (1 << 8))
    alpha = np.where(hinten > 0, 0.0, 1.0).astype(np.float32)
    # Kante: Pixel am Hintergrund, die nur wenig abweichen, halbdurchsichtig (Kantenglättung von Discord)
    rand = (cv2.dilate(hinten, np.ones((3, 3), np.uint8)) > 0) & (hinten == 0)
    alpha[rand] = np.clip(abw[rand] / 60.0, 0.35, 1.0)
    erg = bgra.copy()
    erg[:, :, 3] = (alpha * 255).astype(np.uint8)
    erg[alpha == 0] = 0
    return erg


def speichern(name: str, bgra, hg, nur_gleich: bool = False) -> bool:
    """Foto freistellen und ablegen (ersetzt ein kleineres). -> True, wenn gespeichert. nur_gleich: ein schon sicheres
    Bild nur ersetzen, wenn es dasselbe Smiley zeigt (im Chat kann es von einem anderen Server sein)."""
    global stand
    import numpy as np
    import cv2
    h, w = bgra.shape[:2]
    if h < 10 or w < 10:
        return False
    rein = freistellen(bgra, hg)
    if int((rein[:, :, 3] > 40).sum()) < h * w * 0.08:        # fast leer: noch nicht geladen
        return False
    if nur_gleich and sichere_groesse(name) and not gleich(rein, _bild_lesen(pfad(name))):
        return False
    if groesse(name) > max(h, w):                            # altes, größeres Foto: zeigt es dasselbe, bleibt es
        gross = cv2.imread(pfad(name), cv2.IMREAD_UNCHANGED)
        if gross is not None and gross.ndim == 3 and gross.shape[2] == 4 and h == w \
                and _abweichung(rein, gross, True) <= VERGLEICH_GUT:
            _geprueft_merken(name)
            return True
    with _lock:
        os.makedirs(ORDNER, exist_ok=True)
        alt = pfad(name)
        neu = _datei(name)[:-4] + f".{max(h, w)}.png"
        ok, daten = cv2.imencode(".png", np.ascontiguousarray(rein))
        if not ok:
            return False
        with open(neu, "wb") as f:
            f.write(daten.tobytes())
        if alt and alt != neu:
            try:
                os.remove(alt)
            except OSError:
                pass
        _laden()[name] = max(h, w)
        stand += 1
    _geprueft_merken(name)
    return True


def hintergrund(bgra, x0: int, y0: int, x1: int, y1: int):
    """Discord-Hintergrund rund um einen Ausschnitt: Median eines Rings 2 px außerhalb -> (B, G, R) oder None."""
    import numpy as np
    H, W = bgra.shape[:2]
    if x0 < 3 or y0 < 3 or x1 > W - 3 or y1 > H - 3:
        return None
    ring = np.concatenate([bgra[y0 - 3:y0 - 1, x0:x1, :3].reshape(-1, 3), bgra[y1 + 1:y1 + 3, x0:x1, :3].reshape(-1, 3),
                           bgra[y0:y1, x0 - 3:x0 - 1, :3].reshape(-1, 3), bgra[y0:y1, x1 + 1:x1 + 3, :3].reshape(-1, 3)])
    if not len(ring):
        return None
    med = np.median(ring, axis=0)
    nah = np.abs(ring.astype(np.int16) - med.astype(np.int16)).max(axis=1) <= 12
    if nah.mean() < 0.6:                                     # kein ruhiger Hintergrund (Text dicht daneben …)
        return None
    return tuple(int(v) for v in med)


# 1.1.75 (22.12.: „ty :D“ blieb mit Ladeschnecke stehen, im Kanal stand längst „ty 😄“): Discord macht aus getippten
# Smileys (:D ;) <3 …) und :namen: beim Senden Bilder. Zum Wiedererkennen zählt deshalb nur der Text ohne Smileys.
_GETIPPT = re.compile(r"(?<!\S)(?:[>}\]]?[:;=8xX]['’,]?[-~^o]?[)(\]\[DdPpOo0/\\|3*sSxXcC@$]+|<\/?3+|[oO0]:-?\)|[bB]-?\)|-_+-|\^_*\^)(?!\S)")


def kern(text: str) -> str:
    """Nur Buchstaben und Ziffern, ohne Smileys jeder Art und ohne Satz-/Formatzeichen („ty :D“ = „ty 😄“ = „ty“)."""
    t = _GETIPPT.sub(" ", MUSTER.sub(" ", text or ""))
    return "".join(z for z in t.casefold() if z.isalnum())


def ersetzen(text: str) -> str:
    """Für reine Text-Anzeigen (Zitat, Hub-Seite): :name: -> passendes echtes Smiley."""
    from Lib import smileys
    return MUSTER.sub(lambda m: smileys.smiley(m.group(0)), text or "")


# --- Wunsch 20.12.: schärfere Fassung -----------------------------------------------------------------------------
# Im Browser zeichnet Discord ein Smiley nur ~22 px groß – das Foto davon wird beim Vergrößern matschig. Der unsichtbare
# Browser hat die Smiley-Dateien aber in 40–96 px im Zwischenspeicher (Chromium-„Blockfile“-Cache). Der Hub erkennt das
# abfotografierte Smiley dort wieder (Bildvergleich) und nimmt die scharfe Fassung; mit der Kennung holt er, wenn
# möglich, sogar 128 px vom Discord-CDN (öffentliche Bild-Adresse, ohne Anmeldung, nichts Persönliches).
HD = 60                                  # ab dieser Kantenlänge gilt ein Smiley als scharf
VERGLEICH_GUT, VERGLEICH_ABSTAND = 20.0, 15.0   # eindeutig erkannt: so ähnlich – und so viel besser als das zweitbeste
_GR = {1: 36, 2: 256, 3: 1024, 4: 4096}
_KEY = re.compile(rb"cdn\.discordapp\.com/emojis/(\d+)\.(?:webp|png|gif)\?size=(\d+)(&animated=true)?")
_verbessert_um = -10 ** 9
_verbessern_laeuft = False
_bewegt = set()                          # Kennungen, die Discord als animiert geladen hat (cache_smileys)
_verglichen = {}                         # Name -> womit zuletzt erfolglos verglichen


def _geteilt_lesen(p: str) -> bytes:
    """Datei lesen, die der Browser offen hält (Lesen mit Teilen für Lesen/Schreiben/Löschen)."""
    import ctypes
    from ctypes import wintypes
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateFileW.restype = wintypes.HANDLE
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                wintypes.DWORD, wintypes.HANDLE]
    h = k32.CreateFileW(p, 0x80000000, 7, None, 3, 0, None)
    if not h or h == wintypes.HANDLE(-1).value:
        raise OSError(ctypes.get_last_error(), "nicht lesbar", p)
    try:
        groesse = os.path.getsize(p)
        puffer = ctypes.create_string_buffer(groesse)
        n = wintypes.DWORD()
        k32.ReadFile(h, puffer, groesse, ctypes.byref(n), None)
        return puffer.raw[:n.value]
    finally:
        k32.CloseHandle(h)


def _bgra(img):
    import cv2
    if img is None:
        return None
    if img.ndim == 2:
        return cv2.cvtColor(img, cv2.COLOR_GRAY2BGRA)
    if img.shape[2] == 3:
        return cv2.cvtColor(img, cv2.COLOR_BGR2BGRA)
    return img


def cache_smileys(profil: str) -> dict:
    """Kennung -> größtes Smiley-Bild (BGRA) aus dem Zwischenspeicher des Browsers."""
    import numpy as np
    import cv2
    ordner = os.path.join(profil, "Default", "Cache", "Cache_Data")
    dateien = {}

    def datei(n):
        if n not in dateien:
            try:
                dateien[n] = _geteilt_lesen(os.path.join(ordner, n))
            except OSError:
                dateien[n] = b""
        return dateien[n]

    def adresse(a, laenge):
        if not a & 0x80000000 or laenge <= 0:
            return b""
        typ = (a >> 28) & 7
        if typ == 0:
            return datei("f_%06x" % (a & 0x0FFFFFFF))[:laenge]
        if typ not in _GR:
            return b""
        o = 8192 + (a & 0xFFFF) * _GR[typ]
        return datei("data_%d" % ((a >> 16) & 0xFF))[o:o + laenge]

    beste = {}
    d1 = datei("data_1")
    for o in range(8192, len(d1) - 256, 256):
        kl = int.from_bytes(d1[o + 32:o + 36], "little")
        if not 20 < kl < 700:
            continue
        m = _KEY.search(d1[o + 96:o + 96 + min(kl, 900)])
        if not m:
            continue
        laenge = int.from_bytes(d1[o + 44:o + 48], "little", signed=True)
        roh = adresse(int.from_bytes(d1[o + 60:o + 64], "little"), laenge)
        if not roh:
            continue
        img = _bgra(cv2.imdecode(np.frombuffer(roh, np.uint8), cv2.IMREAD_UNCHANGED))
        if img is None:
            continue
        i = m.group(1).decode()
        if m.group(3):
            _bewegt.add(i)
        if i not in beste or max(img.shape[:2]) > max(beste[i].shape[:2]):
            beste[i] = img
    return beste


_HG = (56, 51, 49)


def _auf_grund(b):
    import numpy as np
    a = b[:, :, 3:4].astype(np.float32) / 255
    return b[:, :, :3].astype(np.float32) * a + np.array(_HG, np.float32) * (1 - a), a[:, :, 0]


def _abweichung(ref, kand, genau: bool) -> float:
    """Wie verschieden sind Foto (k×k) und Kandidat (verkleinert, mittig)? genau: ±2 px und 3 Größen probieren."""
    import numpy as np
    import cv2
    k = ref.shape[0]
    h, w = kand.shape[:2]
    r, ra = _auf_grund(ref)
    bestes = 999.0
    for ziel in ((k, k - 1, k - 2) if genau else (k,)):
        f = ziel / max(h, w)
        kl = cv2.resize(kand, (max(1, round(w * f)), max(1, round(h * f))), interpolation=cv2.INTER_AREA)
        schritte = range(-2, 3) if genau else (0,)
        for dy in schritte:
            for dx in schritte:
                feld = np.zeros((k + 8, k + 8, 4), np.uint8)
                y0, x0 = 4 + (k - kl.shape[0]) // 2 + dy, 4 + (k - kl.shape[1]) // 2 + dx
                feld[y0:y0 + kl.shape[0], x0:x0 + kl.shape[1]] = kl
                c, ca = _auf_grund(feld[4:4 + k, 4:4 + k])
                maske = np.maximum(ra, ca) > 0.1
                if maske.any():
                    bestes = min(bestes, float(np.abs(r - c).max(axis=2)[maske].mean()))
    return bestes


def _kennungen() -> dict:
    import json
    try:
        with open(paths.darin(ORDNER, "Emojis/ids.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _kennung_merken(name: str, kennung: str) -> None:
    import json
    k = _kennungen()
    k[name] = kennung
    with open(paths.darin(ORDNER, "Emojis/ids.json"), "w", encoding="utf-8") as f:
        json.dump(k, f, indent=1)


def _cdn(kennung: str):
    """Smiley in 128 px vom Discord-CDN (öffentlich) – oder None."""
    import urllib.request
    import numpy as np
    import cv2
    try:
        anfrage = urllib.request.Request(f"https://cdn.discordapp.com/emojis/{kennung}.png?size=128",
                                         headers={"User-Agent": "GTA-Hub"})
        with urllib.request.urlopen(anfrage, timeout=6) as r:
            roh = r.read(2_000_000)
        return _bgra(cv2.imdecode(np.frombuffer(roh, np.uint8), cv2.IMREAD_UNCHANGED))
    except Exception:
        return None


def _hd_speichern(name: str, img) -> bool:
    global stand
    import numpy as np
    import cv2
    h, w = img.shape[:2]
    if max(h, w) < HD:
        return False
    k = max(h, w)                                    # quadratisch, mittig (wie Discord es setzt)
    feld = np.zeros((k, k, 4), np.uint8)
    feld[(k - h) // 2:(k - h) // 2 + h, (k - w) // 2:(k - w) // 2 + w] = img
    ok, daten = cv2.imencode(".png", feld)
    if not ok:
        return False
    with _lock:
        alt = pfad(name)
        neu = _datei(name)[:-4] + f".{k}.png"
        with open(neu, "wb") as f:
            f.write(daten.tobytes())
        if alt and alt != neu:
            try:
                os.remove(alt)
            except OSError:
                pass
        _laden()[name] = k
        stand += 1
    return True


def _fremd_schaerfen(stamm: str, kandidaten: dict, stand_k) -> int:
    """Wie oben für ein Bild aus „Andere“ (gleicher Name, anderer Server)."""
    global stand
    import cv2
    ref = _bild_lesen(_andere_datei(stamm, _andere_laden().get(stamm, 0)))
    if ref is None or ref.ndim != 3 or ref.shape[2] != 4 or _verglichen.get("\0" + stamm) == stand_k:
        return 0
    _verglichen["\0" + stamm] = stand_k
    clock.schlafen(4)
    grob = sorted((_abweichung(ref, img, False), i) for i, img in kandidaten.items())[:6]
    fein = sorted((_abweichung(ref, kandidaten[i], True), i) for _w, i in grob)
    if not fein or fein[0][0] > VERGLEICH_GUT or (len(fein) > 1 and fein[1][0] - fein[0][0] < VERGLEICH_ABSTAND):
        return 0
    img = _cdn(fein[0][1])
    if img is None or max(img.shape[:2]) < HD:
        img = kandidaten[fein[0][1]]
    if max(img.shape[:2]) < HD:
        return 0
    ok, daten = cv2.imencode(".png", img)
    if not ok:
        return 0
    with _lock:
        alt, k = _andere_laden().get(stamm, 0), max(img.shape[:2])
        with open(_andere_datei(stamm, k), "wb") as f:
            f.write(daten.tobytes())
        _andere_laden()[stamm] = k
        if alt and alt != k:
            try:
                os.remove(_andere_datei(stamm, alt))
            except OSError:
                pass
        stand += 1
    return 1


def verbessern(profil: str) -> int:
    """Alle unscharfen Smiley-Fotos im Zwischenspeicher wiedererkennen und durch die scharfe Fassung ersetzen.
    -> Anzahl verbessert. Höchstens einmal pro Minute, nie zweimal gleichzeitig."""
    global _verbessert_um, _verbessern_laeuft
    import cv2
    if _verbessern_laeuft or clock.jetzt() - _verbessert_um < 60000:
        return 0
    unscharf = [n for n, k in _laden().items() if k < HD]
    fremd = [s for s, k in _andere_laden().items() if k < HD]
    if not unscharf and not fremd:
        return 0
    _verbessern_laeuft, _verbessert_um = True, clock.jetzt()
    try:
        kandidaten = cache_smileys(profil)
        stand_k = frozenset(kandidaten)
        neu_bewegt = [i for i in _bewegt if not _animiert_laden().get(i)]
        if neu_bewegt:
            with _lock:
                _animiert_laden().update(dict.fromkeys(neu_bewegt, True))
                _json_schreiben("animated.json", _animiert_laden())
        bekannt = _kennungen()
        vergeben = set(bekannt.values())
        neu = 0
        for name in unscharf:
            ref = cv2.imread(pfad(name), cv2.IMREAD_UNCHANGED)
            if ref is None or ref.ndim != 3 or ref.shape[2] != 4:
                continue
            kennung = bekannt.get(name)
            if not kennung:
                if _verglichen.get(name) == stand_k:     # 1.3.9: nichts Neues im Zwischenspeicher – nicht jede Minute neu
                    continue
                _verglichen[name] = stand_k
                clock.schlafen(4)                         # viele auf einmal: GTA und Overlay nicht ausbremsen
                grob = sorted((_abweichung(ref, img, False), i) for i, img in kandidaten.items() if i not in vergeben)[:6]
                fein = sorted((_abweichung(ref, kandidaten[i], True), i) for _w, i in grob)
                if not fein or fein[0][0] > VERGLEICH_GUT \
                        or (len(fein) > 1 and fein[1][0] - fein[0][0] < VERGLEICH_ABSTAND):
                    continue                             # nicht eindeutig: lieber das Foto behalten
                kennung = fein[0][1]
                _kennung_merken(name, kennung)
                vergeben.add(kennung)
            img = _cdn(kennung)
            if img is None or max(img.shape[:2]) < HD:
                img = kandidaten.get(kennung)
            if img is not None and _hd_speichern(name, img):
                neu += 1
        for stamm in fremd:
            neu += _fremd_schaerfen(stamm, kandidaten, stand_k)
        return neu
    finally:
        _verbessern_laeuft = False


# --- Bilder in Nachrichten (Wunsch 20.12.: „Bilder anzeigen“) -----------------------------------------------------
# Der unsichtbare Browser zeichnet angehängte Bilder ohnehin – der Hub fotografiert das sichtbare Bild einmal ab
# (data\Attachments\<Nachrichten-ID>.png) und das Overlay zeigt es als Vorschau. Discord nennt die Bild-Adresse in
# den Bedienungshilfen nicht; ein Foto aus dem fertig gezeichneten Fenster reicht für die kleine Vorschau.
ANHAENGE = paths.daten("Attachments")
ANHANG_MAX = 640                         # px: längste Seite der Ablage
ANHANG_BEHALTEN = 400                    # so viele Bilder bleiben liegen, ältere werden gelöscht
_anh_fehl = {}                           # Nachrichten-ID -> Zahl der Fehlversuche (noch nicht geladen …)


ANHANG_VERSUCHE = 14                     # so oft insgesamt versuchen …
ANHANG_PAUSE = 12000                     # ms: … ab dem 7. Mal mit so viel Abstand
ANHANG_STUFEN = (0, 0, 2500, 4000, 6000, 9000)   # 1.2.4: davor mit wachsendem Abstand – jedes Foto bremst GTA kurz
ANHANG_MIN = 16                          # px: kürzere Seite – darunter ist es ein Symbol, kein Bild
ANHANG_PRO_NACHRICHT = 4                 # Wunsch 20.12.: mehrere Bilder einer Nachricht (wie Discords Raster)


def _anhang_datei(nid: str, nr: int = 1, karte: bool = False) -> str:
    if karte:                            # 1.1.81: eigener Name – kommt das Bild der Karte noch, ersetzt es das Kartenfoto
        return os.path.join(ANHAENGE, f"{nid}-karte.png")
    return os.path.join(ANHAENGE, f"{nid}.png" if nr <= 1 else f"{nid}-{nr}.png")


def anhang_pfade(nid: str, karte: bool = False, ersatz: bool = False) -> list:
    """Alle abgelegten Bilder einer Nachricht, in Discords Reihenfolge. karte = das Foto der ganzen Bot-Karte;
    ersatz = fehlt das Gewünschte (noch), das andere nehmen (fürs Zeigen)."""
    if not nid or not str(nid).isdigit():
        return []
    if karte:
        p = _anhang_datei(nid, karte=True)
        return [p] if os.path.isfile(p) else anhang_pfade(nid) if ersatz else []
    erg = []
    for nr in range(1, ANHANG_PRO_NACHRICHT + 1):
        p = _anhang_datei(nid, nr)
        if not os.path.isfile(p):
            break
        erg.append(p)
    if not erg and ersatz:
        return anhang_pfade(nid, True)
    return erg


ANHANG_LADEN = 25000                     # ms: so lange dreht sich neben „📎 Anhang“ höchstens die Ladeschnecke
ANHANG_LEER = 8000                       # ms: … solange Discord noch gar nicht sagt, was angehängt ist
_anh_bis = {}                            # (Nachrichten-ID, Dauer) -> bis wann es als „lädt“ gilt


def anhang_sucht(nid: str, dauer: int = ANHANG_LADEN) -> bool:
    """1.1.105 (Wunsch 24.12.): Bild dieser Nachricht wird noch geholt. True = zum ersten Mal gemeldet."""
    k = (str(nid), dauer)
    if k in _anh_bis:
        return False
    if len(_anh_bis) > 2000:
        _anh_bis.clear()
    _anh_bis[k] = clock.jetzt() + dauer
    return True


def anhang_laedt(nid: str) -> bool:
    """Ladeschnecke neben „📎 Anhang“ zeigen? Nie endlos: nach der Zeit oder dem letzten Versuch ist Schluss."""
    nid, jetzt = str(nid), clock.jetzt()
    return bilder_an() and _anh_fehl.get(nid, (0, 0))[0] < ANHANG_VERSUCHE \
        and any(_anh_bis.get((nid, d), 0) > jetzt for d in (ANHANG_LADEN, ANHANG_LEER))


def anhang_versuchen(nid: str) -> bool:
    """1.1.76: nicht mehr nach 6 Versuchen (~9 s) für immer aufgeben – langsam geladene Bilder kamen so nie. Danach
    in größeren Abständen weiter, insgesamt ANHANG_VERSUCHE-mal."""
    n, um = _anh_fehl.get(nid, (0, 0))
    return n < ANHANG_VERSUCHE and clock.jetzt() - um >= (ANHANG_STUFEN[n] if n < len(ANHANG_STUFEN) else ANHANG_PAUSE)


def anhang_fehlversuch(nid: str) -> int:
    n = _anh_fehl.get(nid, (0, 0))[0] + 1
    _anh_fehl[nid] = (n, clock.jetzt())
    return n


def anhang_geladen(bgra) -> bool:
    """Grauer Platzhalter / Ladekreis statt Bild? -> False (später nochmal)."""
    import numpy as np
    klein = bgra[::4, ::4, :3].astype(np.float32)
    return klein.size > 0 and (float(klein.std()) > 9.0 or _blass_geladen(bgra))


BLASS_RUHIG = 1000                       # ms: so lange muss ein blasses Bild unverändert bleiben (ein Ladekreis dreht sich)
_blass = {}                              # Abdruck eines blassen Bildes -> wann zuerst gesehen


def _blass_geladen(bgra) -> bool:
    """1.5.23: Dünnes graues Logo auf Dunkelgrau hat so wenig Kontrast wie ein Platzhalter, aber scharfe Linien – ein
    Platzhalter ist leer oder verschwommen. Der Rand zählt nicht mit: runde Ecken hat auch der Platzhalter."""
    import numpy as np
    r = max(12, min(bgra.shape[:2]) // 10)
    hell = bgra[r:-r, r:-r, :3].astype(np.int16).max(axis=2)
    if min(hell.shape) < 8:
        return False
    scharf = (np.abs(np.diff(hell, axis=1)) > 20).mean() + (np.abs(np.diff(hell, axis=0)) > 20).mean()
    if scharf < 0.002:
        return False
    if len(_blass) > 200:
        _blass.clear()
    return clock.jetzt() - _blass.setdefault(hash(hell.tobytes()), clock.jetzt()) >= BLASS_RUHIG


def anhang_speichern(nid: str, bgra, nr: int = 1, karte: bool = False) -> bool:
    global stand
    import numpy as np
    import cv2
    h, w = bgra.shape[:2]
    if min(h, w) < ANHANG_MIN or max(h, w) < 32 or not str(nid).isdigit() or not anhang_geladen(bgra):
        return False
    f = min(1.0, ANHANG_MAX / max(h, w))
    bild = bgra[:, :, :3]
    if f < 1.0:
        bild = cv2.resize(bild, (round(w * f), round(h * f)), interpolation=cv2.INTER_AREA)
    ok, daten = cv2.imencode(".png", np.ascontiguousarray(bild))
    if not ok:
        return False
    with _lock:
        os.makedirs(ANHAENGE, exist_ok=True)
        with open(_anhang_datei(nid, nr, karte), "wb") as fh:
            fh.write(daten.tobytes())
        stand += 1
    _aufraeumen()
    return True


def _aufraeumen() -> None:
    try:
        dateien = sorted((e for e in os.scandir(ANHAENGE) if e.name.endswith(".png")), key=lambda e: e.stat().st_mtime)
        for e in dateien[:-ANHANG_BEHALTEN]:
            os.remove(e.path)
    except OSError:
        pass
