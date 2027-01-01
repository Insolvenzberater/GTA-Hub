"""GIFs im Chat, klein und bewegt (Wunsch 26.12.).

Discord zeigt GIFs aus seiner Auswahl als kleines Video. Der unsichtbare Browser hat es ohnehin schon geladen – der Hub
nimmt es aus dessen Zwischenspeicher und legt einmal einen kleinen Bildstreifen ab:
data\\Gifs\\<Nachrichten-ID>.<Bilder>x<ms>.jpg. Das Overlay spielt nur noch fertige Bildchen ab.

1.7.18 (Wunsch 01.01.): Manchmal lädt der Browser nur das Standbild und nie das Video. In dessen Adresse steckt aber die
Quelle (QUELLE) – dann holt der Hub das bewegte Original einmal selbst von dort.

Welches Video zu welcher Nachricht gehört, sagt Discord in den Bedienungshilfen nicht. Es zählt: gleiches Seitenverhältnis
und zur selben Zeit geladen, zu der die Nachricht kam. Ist das nicht eindeutig (GIF schon mal gezeigt, zwei auf einmal),
entscheidet der Vergleich mit einem Foto. Im Zweifel bleibt es bei „🎬 GIF“ – lieber keins als ein falsches.
"""
import os
import re
import threading

from . import emojis, paths, clock
from .log import protokoll

ORDNER = paths.daten("Gifs")
HOCH, BREIT = 144, 256                   # px: größte Ablage
BILDER_MAX = 96                          # so viele Bilder je Streifen …
TAKT_MIN, TAKT_MAX = 80, 160             # ms je Bild: … dafür laufen lange GIFs etwas gröber, sehr lange nur am Anfang
BEHALTEN = 80
VERSUCHE = (1500, 3000, 6000, 15000, 40000)   # ms Pause nach dem 1., 2. … Fehlversuch; danach bleibt es bei „🎬 GIF“
FOTO_AB = 1                              # ab diesem Versuch darf fotografiert werden (jedes Foto bremst GTA kurz) …
FOTO_MAX = 3                             # … höchstens so oft
ZEIT_VOR, ZEIT_NACH = 3.0, 20.0          # s: so nah an der Nachricht geladen = gehört dazu
FORM = 0.04                              # so viel darf das Seitenverhältnis abweichen
VERGLEICHE = 40                          # so viele Bilder je Video zum Vergleichen (10 fanden 87 %, 40 finden 97 %)
GUT, ABSTAND = 16.0, 6.0                 # Fotovergleich: so ähnlich – und so viel besser als der zweite
SPEICHER = 48_000_000                    # Byte: so viel dürfen fertige Bildchen belegen

_DATEI = re.compile(r"^(\d+)\.(\d+)x(\d+)\.jpg$")
_ADRESSE = re.compile(rb"https://(?:images-ext-\d+\.discordapp\.net/external|media\.discordapp\.net/external)/[\x21-\x7e]+?\.mp4")
# Standbild eines GIFs: Discords Umleitung, dahinter die Adresse der Quelle (nur dort wird etwas geholt)
_STANDBILD = re.compile(rb"https://images-ext-\d+\.discordapp\.net/external/[\w-]+/https/(static\.klipy\.com/[\w./-]+?\.webp)")
QUELLE_MAX = 15_000_000                  # Byte: größere Originale bleiben bei „🎬 GIF“
_lock = threading.Lock()
_liste = None                            # Nachrichten-ID -> (Pfad, Bilder, ms)
_fehl = {}                               # Nachrichten-ID -> (Fehlversuche, Zeitpunkt)
_fotos = {}                              # Nachrichten-ID -> Zahl der Fotos
_arbeitet = set()
_gemerkt = {}                            # Adresse -> (Seitenverhältnis, kleine Vergleichsbilder)
_fertig = {}                             # (ID, Breite, Höhe) -> [QImage] (fertig verkleinert)
_macht = set()


# --- Einstellung ---------------------------------------------------------------------------------------------------
def an() -> bool:
    return emojis.schalter("GIFs")


def an_setzen(wert: bool) -> None:
    emojis.schalter_setzen("GIFs", wert)


# --- Ablage --------------------------------------------------------------------------------------------------------
def _laden() -> dict:
    global _liste
    if _liste is None:
        d = {}
        try:
            for f in os.listdir(ORDNER):
                m = _DATEI.match(f)
                if m:
                    d[m.group(1)] = (os.path.join(ORDNER, f), int(m.group(2)), int(m.group(3)))
        except OSError:
            pass
        _liste = d
    return _liste


def da(nid) -> bool:
    return str(nid) in _laden()


def masse(nid):
    """-> (Breite, Höhe) eines Bildes oder None."""
    from PySide6.QtGui import QImageReader
    e = _laden().get(str(nid))
    if not e:
        return None
    g = QImageReader(e[0]).size()
    return (g.width(), g.height() // e[1]) if g.isValid() and g.height() >= e[1] else None


def takt(nid) -> int:
    e = _laden().get(str(nid))
    return e[2] if e else TAKT_MIN


def bilder(nid, b: int, h: int):
    """Fertig verkleinerte Bilder (QImage) – oder None, solange sie im Hintergrund entstehen."""
    k = (str(nid), b, h)
    if k in _fertig:
        return _fertig[k]
    if k not in _macht and da(nid) and b > 0 and h > 0:
        _macht.add(k)
        threading.Thread(target=_verkleinern, args=(k,), daemon=True, name="GIF-Bilder").start()
    return None


def _verkleinern(k) -> None:
    import cv2
    import numpy as np
    from PySide6.QtGui import QImage
    nid, b, h = k
    try:
        p, n, _ms = _laden()[nid]
        with open(p, "rb") as f:
            st = cv2.imdecode(np.frombuffer(f.read(), np.uint8), cv2.IMREAD_COLOR)
        eh, erg = st.shape[0] // n, []
        for i in range(n):
            x = cv2.resize(st[i * eh:(i + 1) * eh], (b, h), interpolation=cv2.INTER_AREA)
            x = cv2.cvtColor(x, cv2.COLOR_BGR2BGRA)
            erg.append(QImage(x.data, b, h, b * 4, QImage.Format.Format_RGB32).copy())
    except Exception as e:                               # Datei kaputt/weg: einmal melden, dann „🎬 GIF“
        protokoll(f"GIF: Ablage nicht lesbar ({e!r})")
        _laden().pop(nid, None)
        emojis.stand += 1
        return
    finally:
        _macht.discard(k)
    with _lock:
        _fertig[k] = erg
        while len(_fertig) > 1 and sum(x[1] * x[2] * 4 * len(y) for x, y in _fertig.items()) > SPEICHER:
            _fertig.pop(next(iter(_fertig)))


# --- Zwischenspeicher des Browsers ---------------------------------------------------------------------------------
def _kandidaten(profil: str) -> list:
    """Alle GIF-Videos im Zwischenspeicher -> [(geladen um, in s seit 1970, Adresse, Daten holen)], neueste zuerst."""
    ordner = os.path.join(profil, "Default", "Cache", "Cache_Data")
    dateien = {}

    def datei(n):
        if n not in dateien:
            try:
                dateien[n] = emojis._geteilt_lesen(os.path.join(ordner, n))
            except OSError:
                dateien[n] = b""
        return dateien[n]

    def adresse(a, laenge):
        typ = (a >> 28) & 7
        if typ == 0:
            return datei("f_%06x" % (a & 0x0FFFFFFF))[:laenge]
        if typ not in emojis._GR:
            return b""
        o = 8192 + (a & 0xFFFF) * emojis._GR[typ]
        return datei("data_%d" % ((a >> 16) & 0xFF))[o:o + laenge]

    d1, stuecke = datei("data_1"), {}
    for m in _ADRESSE.finditer(d1):
        o = 8192 + (m.start() - 8192) // 256 * 256
        if o < 8192 or o + 96 > m.start():
            continue
        kl = int.from_bytes(d1[o + 32:o + 36], "little")
        if not 20 < kl < 1200:
            continue
        # Videos liegen in Stücken zu 1 MB: „<Adresse>:<Nummer des Eintrags>:<Stück>“
        t = re.match(rb":[0-9a-f]+:([0-9a-f]+)$", d1[m.end():o + 96 + kl])
        g = int.from_bytes(d1[o + 44:o + 48], "little", signed=True)
        a = int.from_bytes(d1[o + 60:o + 64], "little")
        if not t or g <= 0 or not a & 0x80000000:
            continue
        um = int.from_bytes(d1[o + 24:o + 32], "little") / 1e6 - 11644473600
        stuecke.setdefault(m.group(0), {})[int(t.group(1), 16)] = (um, a, g)
    erg = []
    for url, t in stuecke.items():
        if 0 not in t:
            continue

        def holen(t=t):
            return b"".join(adresse(t[i][1], t[i][2]) for i in range(len(t)) if i in t)
        erg.append((t[0][0], url, holen))
    for m in _STANDBILD.finditer(d1):
        o = 8192 + (m.start() - 8192) // 256 * 256
        if o < 8192 or o + 96 > m.start():
            continue
        g = int.from_bytes(d1[o + 44:o + 48], "little", signed=True)
        a = int.from_bytes(d1[o + 60:o + 64], "little")
        if g <= 0 or not a & 0x80000000:
            continue
        um = int.from_bytes(d1[o + 24:o + 32], "little") / 1e6 - 11644473600
        quelle = "https://" + m.group(1).decode()
        erg.append((um, quelle.encode(), lambda q=quelle: _von_quelle(q), lambda a=a, g=g: adresse(a, g)))
    return sorted(erg, key=lambda e: -e[0])


def _von_quelle(adresse: str) -> bytes:
    """Das bewegte Original, direkt von der GIF-Seite."""
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "GTA-Hub"}), timeout=10) as r:
        roh = r.read(QUELLE_MAX + 1)
    protokoll(f"GIF: Video war nicht geladen – von der Quelle geholt ({len(roh) // 1024} KB)")
    return roh if len(roh) <= QUELLE_MAX else b""


def _stamm(url: bytes) -> bytes:
    """Ordner an der Quelle: Standbild und Video desselben GIFs liegen zusammen."""
    return url.split(b"/https/")[-1].removeprefix(b"https://").rsplit(b"/", 1)[0]


def _ist_webp(roh: bytes) -> bool:
    return roh[:4] == b"RIFF" and roh[8:12] == b"WEBP"


def _webp_zerlegen(roh: bytes, hoch: int, breit: int) -> tuple:
    """Bewegtes WebP -> (Bilder, ms je Bild), Bild für Bild verkleinert."""
    import numpy as np
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize
    from PySide6.QtGui import QImage, QImageReader
    daten = QByteArray(roh)
    puffer = QBuffer(daten)
    puffer.open(QIODevice.ReadOnly)
    r = QImageReader(puffer, b"webp")
    g = r.size()
    if g.isEmpty():
        return [], 0
    f = min(1.0, hoch / g.height(), breit / g.width())
    r.setScaledSize(QSize(max(2, round(g.width() * f)), max(2, round(g.height() * f))))
    alle, um, jetzt = [], [], 0
    while len(alle) < 1000:
        q = r.read()
        if q.isNull():
            break
        q = q.convertToFormat(QImage.Format_BGR888)
        x = np.frombuffer(q.constBits(), np.uint8).reshape(q.height(), q.bytesPerLine())
        alle.append(x[:, :q.width() * 3].reshape(q.height(), q.width(), 3).copy())
        um.append(jetzt)
        jetzt += max(20, r.nextImageDelay())
    if not alle:
        return [], 0
    ms = min(TAKT_MAX, max(TAKT_MIN, jetzt / BILDER_MAX, jetzt / len(alle)))
    erg, i = [], 0
    while len(erg) < BILDER_MAX and len(erg) * ms < jetzt:
        while i + 1 < len(um) and um[i + 1] <= len(erg) * ms:
            i += 1
        erg.append(alle[i])
    return erg, round(ms)


def _ganz(roh: bytes) -> bool:
    """Ist das Video fertig geladen? (Ein MP4 besteht aus Kästen mit Längenangabe, ein WebP nennt seine Länge vorne.)"""
    if _ist_webp(roh):
        return len(roh) >= int.from_bytes(roh[4:8], "little") + 8
    if roh[4:8] != b"ftyp":
        return False
    i, bild = 0, False
    while i + 8 <= len(roh):
        n, art = int.from_bytes(roh[i:i + 4], "big"), roh[i + 4:i + 8]
        if n == 1:
            n = int.from_bytes(roh[i + 8:i + 16], "big")
        if n < 8 or i + n > len(roh):
            return False
        bild, i = bild or art == b"mdat", i + n
    return bild and i == len(roh)


def _zerlegen(roh: bytes, hoch: int, breit: int, nur: int = 0) -> tuple:
    """Video -> (Bilder, ms je Bild). nur = so viele Vergleichsbilder, sonst alle für die Ablage."""
    import tempfile
    import cv2
    if not _ganz(roh):
        return [], 0
    if _ist_webp(roh):
        return _webp_zerlegen(roh, hoch, breit)
    fd, p = tempfile.mkstemp(suffix=".mp4", prefix="gta-hub-")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(roh)
        v = cv2.VideoCapture(p, cv2.CAP_FFMPEG)
        try:
            fps, n = v.get(cv2.CAP_PROP_FPS), v.get(cv2.CAP_PROP_FRAME_COUNT)
            if not 1 <= fps <= 120 or n < 1:
                return [], 0
            dauer = n * 1000 / fps
            ms = max(dauer / nur, 1000 / fps) if nur else min(TAKT_MAX, max(TAKT_MIN, dauer / BILDER_MAX, 1000 / fps))
            erg, i = [], 0
            while len(erg) < (nur or BILDER_MAX) and v.grab():
                if i * 1000 / fps + 0.5 >= len(erg) * ms:
                    ok, x = v.retrieve()
                    if not ok:
                        break
                    f = min(1.0, hoch / x.shape[0], breit / x.shape[1])
                    erg.append(cv2.resize(x, (max(2, round(x.shape[1] * f)), max(2, round(x.shape[0] * f))),
                                          interpolation=cv2.INTER_AREA))
                i += 1
            return erg, round(ms)
        finally:
            v.release()
    finally:
        try:
            os.remove(p)
        except OSError:
            pass


def _vergleich(url: bytes, holen) -> tuple:
    """-> (Seitenverhältnis, 32×18-Bilder zum Vergleichen), je Adresse nur einmal ausgerechnet."""
    import cv2
    import numpy as np
    if url not in _gemerkt:
        roh = holen()
        if not _ganz(roh):                               # lädt noch: nicht merken, beim nächsten Mal wieder schauen
            return 0.0, []
        if len(_gemerkt) > 200:
            _gemerkt.clear()
        b, _ms = _zerlegen(roh, 72, 9999, VERGLEICHE)
        _gemerkt[url] = (b[0].shape[1] / b[0].shape[0], [cv2.resize(x, (32, 18), interpolation=cv2.INTER_AREA)
                                                          .astype(np.float32) for x in b]) if b else (0.0, [])
    return _gemerkt[url]


def _abstand(a: list, b: list) -> float:
    return min((float(abs(x - y).mean()) for x in a for y in b), default=999.0)


def gesendet_um(nid) -> float:
    """Zeitpunkt (s seit 1970) steckt in Discords Nachrichten-ID."""
    return ((int(nid) >> 22) + 1420070400000) / 1000


def waehlen(nid, form: float, kandidaten: list, andere=(), foto=None):
    """Das passende Video -> (Adresse, Daten holen) oder None. andere = IDs der übrigen GIF-Nachrichten.
    Kandidaten mit viertem Wert sind Standbilder: der vergleicht, geholt wird erst das gewählte Original."""
    import cv2
    import numpy as np
    um = gesendet_um(nid)
    passend = []
    for t, url, holen, *still in kandidaten[:120]:
        f, klein = _vergleich(url, still[0] if still else holen)
        if f and abs(f / form - 1) < FORM:
            passend.append((t, url, holen, klein, bool(still)))
    videos = {_stamm(k[1]) for k in passend if not k[4]}         # Video schon da: sein Standbild zählt nicht extra
    passend = [k for k in passend if not k[4] or _stamm(k[1]) not in videos]
    nah = [k for k in passend if um - ZEIT_VOR <= k[0] <= um + ZEIT_NACH]
    allein = not any(abs(gesendet_um(x) - um) < ZEIT_VOR + ZEIT_NACH for x in andere if str(x) != str(nid))
    if len(nah) == 1 and allein:
        return nah[0][1:3]
    if foto is None or not passend:
        return None
    f = [cv2.resize(foto[:, :, :3], (32, 18), interpolation=cv2.INTER_AREA).astype(np.float32)]
    rang = sorted(((_abstand(f, k[3]), i) for i, k in enumerate(passend)))
    beste = passend[rang[0][1]]
    if rang[0][0] > GUT:
        return None
    for w, i in rang[1:]:
        if w - rang[0][0] < ABSTAND and _abstand(beste[3][:1], passend[i][3][:1]) > 4:   # dasselbe GIF doppelt ist egal
            return None
    return beste[1:3]


# --- Holen ---------------------------------------------------------------------------------------------------------
def faellig(nid) -> bool:
    nid = str(nid)
    if not nid.isdigit() or nid in _arbeitet or da(nid):
        return False
    n, um = _fehl.get(nid, (0, 0))
    return n == 0 or n <= len(VERSUCHE) and clock.jetzt() - um >= VERSUCHE[n - 1]


def will_foto(nid) -> bool:
    nid = str(nid)
    return _fehl.get(nid, (0, 0))[0] >= FOTO_AB and _fotos.get(nid, 0) < FOTO_MAX


def foto_gemacht(nid) -> None:
    _fotos[str(nid)] = _fotos.get(str(nid), 0) + 1


def laedt(nid) -> bool:
    """Ladeschnecke hinter „🎬 GIF“ zeigen? Nur kurz am Anfang."""
    nid = str(nid)
    return an() and not da(nid) and (nid in _arbeitet or 0 < _fehl.get(nid, (0, 0))[0] <= 3)


def holen(nid, form: float, profil: str, andere=(), foto=None) -> None:
    """Im Hintergrund: Video suchen, Streifen ablegen. Das Lesen des Chats wartet nie darauf."""
    nid = str(nid)
    _arbeitet.add(nid)
    threading.Thread(target=_holen, args=(nid, form, profil, tuple(andere), foto), daemon=True, name="GIF").start()


def nicht_da(nid) -> None:
    """Nachricht (noch) nicht fertig aufgebaut – zählt als Fehlversuch, sonst fragte jedes Lesen neu."""
    _fehl[str(nid)] = (_fehl.get(str(nid), (0, 0))[0] + 1, clock.jetzt())


def _holen(nid, form, profil, andere, foto) -> None:
    ok = False
    try:
        k = _kandidaten(profil)
        if not _fehl.get(nid):                           # erster Versuch: das Video kommt meist gleich noch selbst
            k = [x for x in k if len(x) == 3]
        w = waehlen(nid, form, k, andere, foto)
        if w:
            b, ms = _zerlegen(w[1](), HOCH, BREIT)
            ok = bool(b) and speichern(nid, b, ms)
    except Exception as e:
        protokoll(f"GIF: ging nicht ({e!r})")
    if not ok:
        n = _fehl.get(nid, (0, 0))[0] + 1
        _fehl[nid] = (n, clock.jetzt())
        if n > len(VERSUCHE):
            protokoll("GIF: Video nicht eindeutig gefunden – bleibt bei „GIF“")
    _arbeitet.discard(nid)


def speichern(nid, b: list, ms: int) -> bool:
    import cv2
    import numpy as np
    ok, daten = cv2.imencode(".jpg", np.vstack(b), [cv2.IMWRITE_JPEG_QUALITY, 86])
    if not ok:
        return False
    p = os.path.join(ORDNER, f"{nid}.{len(b)}x{ms}.jpg")
    with _lock:
        os.makedirs(ORDNER, exist_ok=True)
        with open(p, "wb") as f:
            f.write(daten.tobytes())
        _laden()[str(nid)] = (p, len(b), ms)
        for alt in sorted(_laden(), key=int)[:-BEHALTEN]:
            try:
                os.remove(_laden().pop(alt)[0])
            except OSError:
                pass
        emojis.stand += 1
    protokoll(f"GIF: {len(b)} Bilder abgelegt ({b[0].shape[1]}×{b[0].shape[0]}, {len(daten) // 1024} KB)")
    return True
