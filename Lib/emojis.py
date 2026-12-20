"""Wunsch 20.12.: Server-eigene Discord-Smileys (:kekw:, :PepeGamer: …) als echtes Bild im Chat-Overlay.

Discord verrät über die Bedienungshilfen nur Name und Lage eines Smileys, nicht die Bild-Adresse. Darum fotografiert
der Hub jedes Smiley einmal aus dem unsichtbaren Browser ab (PrintWindow), stellt es vom Discord-Hintergrund frei und
legt es unter Daten\\Smileys ab. Ein größeres Foto (Discords „Jumbo“-Smileys, 48 px) ersetzt ein kleineres.
Ohne Foto (noch nicht gesehen / Modus aus) zeigt das Overlay wie bisher ein passendes echtes Smiley (Lib/smileys)."""
import os
import re
import threading

from Lib import pfade, zeit

ORDNER = pfade.daten("Smileys")
MUSTER = re.compile(r":[A-Za-z0-9_~\-]{2,40}:")
GANZ = re.compile(r"^:[A-Za-z0-9_~\-]{2,40}:$")
NEU_VERSUCH = 15000                      # ms: so lange nach einem Fehlversuch nicht nochmal dasselbe Smiley

stand = 0                                # zählt hoch, sobald ein Bild dazukommt (Overlay baut dann neu)
_groessen = None                         # Name -> Kantenlänge des gespeicherten Fotos
_versucht = {}                           # Name -> Zeitpunkt des letzten Fehlversuchs
_lock = threading.Lock()


def an() -> bool:
    from Lib import ini
    from Module import crew
    return ini.lesen(crew.INI, "Crew", "Smileys", "1") != "0"


def an_setzen(wert: bool) -> None:
    from Lib import ini
    from Module import crew
    pfade.daten_anlegen()
    ini.schreiben(crew.INI, "Crew", "Smileys", "1" if wert else "0")
    global stand
    stand += 1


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


def braucht(name: str, kante: int) -> bool:
    """Lohnt sich ein Foto in dieser Größe? (neu, oder deutlich größer als das gespeicherte)"""
    if not GANZ.match(name):
        return False
    if zeit.jetzt() - _versucht.get(name, -10 ** 9) < NEU_VERSUCH:
        return False
    return kante >= groesse(name) + 6


def pfad(name: str) -> str:
    k = groesse(name)
    return _datei(name)[:-4] + f".{k}.png" if k else ""


def fehlversuch(name: str) -> None:
    _versucht[name] = zeit.jetzt()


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


def speichern(name: str, bgra, hg) -> bool:
    """Foto freistellen und ablegen (ersetzt ein kleineres). -> True, wenn gespeichert."""
    global stand
    import numpy as np
    import cv2
    h, w = bgra.shape[:2]
    if h < 10 or w < 10:
        return False
    rein = freistellen(bgra, hg)
    if int((rein[:, :, 3] > 40).sum()) < h * w * 0.08:        # fast leer: noch nicht geladen
        return False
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


def ersetzen(text: str) -> str:
    """Für reine Text-Anzeigen (Zitat, Hub-Seite): :name: -> passendes echtes Smiley."""
    from Lib import smileys
    return MUSTER.sub(lambda m: smileys.smiley(m.group(0)), text or "")
