"""Bilderkennung: Bildschirm/GTA-Fenster aufnehmen und FindText-Strings suchen.

Die FindText-Strings aus dem alten Hub und dem Arena-War-Skript ("|<name>*130$83.…")
funktionieren 1:1 weiter. Die Suche rechnet genau wie FindText (gleiche Graustufen-Formel,
gleiche Fehlertoleranz, gleiche Fundstelle – oben links zuerst), nur mit numpy/OpenCV:
statt Pixel für Pixel in C wird jede Stelle per Korrelation in einem Rutsch geprüft.

v1=True: Rechenweise von FindText 10.0 (Arena-War-Skript, AutoHotkey v1) –
unterscheidet sich nur im Farbmodus ("RRGGBB-0.90") und im Graustufen-Differenz-Modus ("**50").
"""
import ctypes
import re
import threading
from ctypes import wintypes

import cv2
import numpy as np

from . import winapi

gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
user32 = winapi.user32

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateDIBSection.argtypes = [wintypes.HDC, ctypes.c_void_p, wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.BitBlt.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                         wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD]
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.PrintWindow.argtypes = [wintypes.HWND, wintypes.HDC, wintypes.UINT]
user32.UpdateWindow.argtypes = [wintypes.HWND]


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD), ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]


# ==============================================================================
# AUFNAHME
# ==============================================================================

class Aufnahme:
    """Ein Bild (BGRA, h×w×4) + wo es auf dem Bildschirm liegt."""

    def __init__(self, bgra: np.ndarray, x: int, y: int):
        self.bgra = bgra
        self.x, self.y = x, y
        self._summe = None
        self._cache = {}

    @property
    def h(self):
        return self.bgra.shape[0]

    @property
    def w(self):
        return self.bgra.shape[1]

    def summe(self) -> np.ndarray:
        """R*38 + G*75 + B*15 (FindText-Graustufe ×128, passt in uint16)."""
        if self._summe is None:
            b = self.bgra
            s = b[:, :, 2].astype(np.uint16) * np.uint16(38)
            s += b[:, :, 1].astype(np.uint16) * np.uint16(75)
            s += b[:, :, 0].astype(np.uint16) * np.uint16(15)
            self._summe = s
        return self._summe

    def speichern(self, datei: str) -> bool:
        return bool(cv2.imwrite(datei, cv2.cvtColor(self.bgra, cv2.COLOR_BGRA2BGR)))


def _dib(dc, w, h):
    bi = _BITMAPINFOHEADER(ctypes.sizeof(_BITMAPINFOHEADER), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    bits = ctypes.c_void_p()
    hbm = gdi32.CreateDIBSection(dc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0)
    if not hbm or not bits.value:
        raise OSError("CreateDIBSection fehlgeschlagen")
    return hbm, bits.value


def _als_array(ptr, w, h) -> np.ndarray:
    buf = (ctypes.c_ubyte * (w * h * 4)).from_address(ptr)
    return np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 4).copy()


_lock = threading.Lock()


def bildschirm(x=None, y=None, w=None, h=None) -> Aufnahme:
    """Bildschirm aufnehmen (Standard: alle Monitore), wie FindText ohne BindWindow."""
    vx, vy, vw, vh = winapi.bildschirm()
    if x is None:
        x, y, w, h = vx, vy, vw, vh
    else:   # auf den Bildschirm beschneiden
        x2, y2 = min(x + w, vx + vw), min(y + h, vy + vh)
        x, y = max(x, vx), max(y, vy)
        w, h = x2 - x, y2 - y
    if w < 1 or h < 1:
        return Aufnahme(np.zeros((1, 1, 4), np.uint8), x, y)
    with _lock:
        sdc = user32.GetDC(None)
        mdc = gdi32.CreateCompatibleDC(sdc)
        hbm, ptr = _dib(sdc, w, h)
        alt = gdi32.SelectObject(mdc, hbm)
        try:
            gdi32.BitBlt(mdc, 0, 0, w, h, sdc, x, y, 0x00CC0020)       # SRCCOPY
            arr = _als_array(ptr, w, h)
        finally:
            gdi32.SelectObject(mdc, alt)
            gdi32.DeleteObject(hbm)
            gdi32.DeleteDC(mdc)
            user32.ReleaseDC(None, sdc)
    return Aufnahme(arr, x, y)


def fenster(hwnd):
    """Innenbereich eines Fensters per PrintWindow – klappt auch, wenn es verdeckt ist
    (wie FindText().BindWindow(h, 4)). Minimiert gibt es kein Bild -> None."""
    if not winapi.existiert(hwnd) or winapi.minimiert(hwnd):
        return None
    r = winapi.innen_rechteck(hwnd)
    if not r or r[2] < 1 or r[3] < 1:
        return None
    x, y, w, h = r
    with _lock:
        sdc = user32.GetDC(None)
        mdc = gdi32.CreateCompatibleDC(sdc)
        hbm, ptr = _dib(sdc, w, h)
        alt = gdi32.SelectObject(mdc, hbm)
        try:
            user32.UpdateWindow(hwnd)
            user32.PrintWindow(hwnd, mdc, 3)          # PW_CLIENTONLY | PW_RENDERFULLCONTENT
            arr = _als_array(ptr, w, h)
        finally:
            gdi32.SelectObject(mdc, alt)
            gdi32.DeleteObject(hbm)
            gdi32.DeleteDC(mdc)
            user32.ReleaseDC(None, sdc)
    return Aufnahme(arr, x, y)


# ==============================================================================
# FINDTEXT-STRINGS LESEN (wie PicInfo)
# ==============================================================================

_ZEICHEN = "0123456789+/ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_WERT = {c: format(i, "06b") for i, c in enumerate(_ZEICHEN)}


def base64_zu_bits(s: str) -> str:
    bits = "".join(_WERT.get(c, "") for c in s)
    return re.sub(r"10*$", "", bits)


def _zahl(s):
    """FindText().Floor: Zahl oder 0"""
    try:
        return float(s) if "." in str(s) else int(str(s), 0) if str(s).lower().startswith("0x") else int(s)
    except (TypeError, ValueError):
        return 0


class Teil:
    """Ein Muster aus einem FindText-String."""
    __slots__ = ("name", "w", "h", "modus", "farbe", "farben", "seterr", "err1", "err0", "t1", "t0", "n1", "n0")


def _farbe_rgb(c: str) -> int:
    tab = {"black": "000000", "white": "FFFFFF", "red": "FF0000", "green": "008000", "blue": "0000FF",
           "yellow": "FFFF00", "silver": "C0C0C0", "gray": "808080", "teal": "008080", "navy": "000080",
           "aqua": "00FFFF", "olive": "808000", "lime": "00FF00", "fuchsia": "FF00FF", "purple": "800080",
           "maroon": "800000"}
    c = tab.get(c.lower(), c)
    try:
        return int(c, 16) & 0xFFFFFF
    except ValueError:
        return 0


def _teil_lesen(text: str, v1: bool):
    if "$" not in text:
        return None
    v = text.strip()
    t = Teil()
    t.name, t.seterr, t.err1, t.err0 = "", False, 0, 0
    m = re.search(r"<([^>\n]*)>", v)
    if m:
        v = v.replace(m.group(0), "")
        t.name = m.group(1).strip()
    m = re.search(r"\[([^\]\n]*)]", v)
    if m:
        v = v.replace(m.group(0), "")
        r = (m.group(1) + ",").split(",")
        t.seterr, t.err1, t.err0 = True, _zahl(r[0]), _zahl(r[1])
    farbe = v[:v.index("$")]
    v = v[v.index("$") + 1:].strip()
    modus = 5 if "##" in farbe else 4 if "#" in farbe else 3 if "**" in farbe else 2 if "*" in farbe else 1
    if modus >= 4:
        raise ValueError(f"FindText-Modus {modus} wird nicht unterstützt ({t.name})")
    farbe = re.sub(r"[*#\s]", "", farbe.replace("@", "-"))
    if modus == 1:
        farbe = farbe.replace("0x", "")
    teile = (v + ".").split(".")
    w = int(_zahl(teile[0]))
    bits = base64_zu_bits(teile[1])
    if w < 1 or len(bits) < w or len(bits) % w:
        return None
    h = len(bits) // w
    t.w, t.h, t.modus = w, h, modus
    feld = np.frombuffer(bits.encode("ascii"), dtype=np.uint8).reshape(h, w) == ord("1")
    t.t1 = feld.astype(np.float32)
    t.t0 = (~feld).astype(np.float32)
    t.n1, t.n0 = int(feld.sum()), int((~feld).sum())
    t.farben = []
    if modus == 1:
        for spec in [s for s in (farbe + "/").split("/")[:-1]]:
            c = (spec.strip("-") + "-").split("-")
            x = _zahl(c[1])
            if v1:
                x = 0 if (x <= 0 or x > 1) else int(9 * 255 * 255 * (1 - x) * (1 - x))
                c2 = x if "." in c[1] else (_zahl("0x" + c[1]) | 0x1000000)
                neg = False
            else:
                x = 0 if (x <= 0 or x > 1) else int(4606 * 255 * 255 * (1 - x) * (1 - x))
                c2 = x if "." in c[1] else (_zahl("0x" + c[1]) | 0x40000000)
                neg = spec.startswith("-")
            t.farben.append((_farbe_rgb(c[0]), c2, neg))
        t.farbe = 0
    else:
        t.farbe = int(_zahl(farbe))
    return t


_muster_cache: dict = {}


def muster(text: str, v1: bool = False) -> list:
    """FindText-String (auch mehrere, mit | getrennt) -> Liste von Teilen (gecacht)."""
    key = (text, v1)
    erg = _muster_cache.get(key)
    if erg is None:
        erg = [t for t in (_teil_lesen(s, v1) for s in text.split("|")) if t is not None]
        if len(_muster_cache) > 300:
            _muster_cache.clear()
        _muster_cache[key] = erg
    return erg


# ==============================================================================
# SUCHE
# ==============================================================================

def _vordergrund(auf: Aufnahme, t: Teil, v1: bool):
    """-> (A, B): A = Pixel zählt als "Schrift", B = Pixel zählt als "Hintergrund" (float32)."""
    key = (t.modus, t.farbe, tuple(t.farben), v1)
    if key in auf._cache:
        return auf._cache[key]
    rand = None
    if t.modus == 2:                                   # Graustufen-Schwelle
        fg = auf.summe() < ((t.farbe + 1) << 7)
    elif t.modus == 3:                                 # Graustufen-Differenz
        gs = (auf.summe() >> 7).astype(np.int32)
        n = gs + t.farbe
        p = np.pad(gs, 1, constant_values=0)
        hh, ww = gs.shape
        fg = np.zeros_like(gs, dtype=bool)
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if dx or dy:
                    fg |= p[1 + dy:1 + dy + hh, 1 + dx:1 + dx + ww] > n
        if v1:                                         # v1: Rand zählt als beides
            rand = np.zeros_like(fg)
            rand[0, :] = rand[-1, :] = rand[:, 0] = rand[:, -1] = True
    else:                                              # Farbe(n) mit Ähnlichkeit
        b = auf.bgra
        rr, gg, bb = b[:, :, 2], b[:, :, 1], b[:, :, 0]
        x = np.arange(256, dtype=np.int32)
        treffer = np.zeros(rr.shape, dtype=bool)
        for c1, c2, _neg in t.farben:
            R1, G1, B1 = (c1 >> 16) & 0xFF, (c1 >> 8) & 0xFF, c1 & 0xFF
            dr2, dg2, db2 = (R1 - x) ** 2, (G1 - x) ** 2, (B1 - x) ** 2      # Tabellen je 0..255
            if (v1 and c2 >= 0x1000000) or (not v1 and c2 >= 0x40000000):     # je Kanal
                ok = ((np.take(dr2, rr) <= ((c2 >> 16) & 0xFF) ** 2) & (np.take(dg2, gg) <= ((c2 >> 8) & 0xFF) ** 2)
                      & (np.take(db2, bb) <= (c2 & 0xFF) ** 2))
            elif v1:                                   # 3r² + 4g² + 2b²
                ok = np.take(3 * dr2, rr) + np.take(4 * dg2, gg) + np.take(2 * db2, bb) <= c2
            else:                                      # FindText 10.2: gewichtet nach Rotanteil
                summe = np.take((1024 + R1 + x) * dr2, rr) + np.take(2048 * dg2, gg)
                summe += (1534 - R1 - rr.astype(np.int32)) * np.take(db2, bb)
                ok = summe <= c2
            treffer |= ok
        # v2: beginnt die Farbliste mit "-", zählt alles AUSSER diesen Farben als Schrift
        fg = ~treffer if (not v1 and t.farben and t.farben[0][2]) else treffer
    a = fg.astype(np.float32)
    bg = (~fg).astype(np.float32)
    if rand is not None:
        a[rand] = 1.0
        bg[rand] = 1.0
    auf._cache[key] = (a, bg)
    return a, bg


MAX_TREFFER = 10000              # FindText sammelt höchstens so viele Fundstellen (FindAll)


def _treffer_stellen(auf: Aufnahme, t: Teil, err1: float, err0: float, v1: bool):
    """Fundstelle wie FindText (FindAll, dir 0) oder None.
    Pro Stelle zählt FindText: 1-Pixel ohne Schrift (miss1) und 0-Pixel mit Schrift (miss0).
    Erlaubt sind (Anzahl * err) Fehler je Sorte. Von den ersten 10000 Fundstellen (Zeile für
    Zeile) gewinnt die mit den wenigsten miss1, bei Gleichstand die obere/linke."""
    if auf.w < t.w or auf.h < t.h:
        return None
    e1i, e0i = int(abs(err1) * 1024), int(abs(err0) * 1024)
    len1, len0 = t.n1, t.n0
    E1, E0 = (len1 * e1i) >> 10, (len0 * e0i) >> 10
    if E1 >= len1:
        len1 = 0
    if E0 >= len0:
        len0 = 0
    a, b = _vordergrund(auf, t, v1)
    if not len1 and not len0:                          # nichts zu prüfen -> passt überall
        return 0, 0

    def miss1():
        key = ("m1", id(t))
        m = auf._cache.get(key)
        if m is None:
            m = t.n1 - np.rint(cv2.matchTemplate(a, t.t1, cv2.TM_CCORR)).astype(np.int32)
            auf._cache[key] = m
        return m

    m1 = None
    komplementaer = not (v1 and t.modus == 3)          # sonst gibt es Pixel, die beides sind
    if len1 and len0 and komplementaer:
        # Eine Korrelation reicht für den ersten Blick: (A - T1)² summiert = miss1 + miss0
        key = ("sq", id(t))
        sq = auf._cache.get(key)
        if sq is None:
            sq = np.rint(cv2.matchTemplate(a, t.t1, cv2.TM_SQDIFF)).astype(np.int32)
            auf._cache[key] = sq
        if E1 == 0 and E0 == 0:                        # ohne Toleranz: alle Treffer fehlerfrei
            ys, xs = np.nonzero(sq == 0)
            return (int(xs[0]), int(ys[0])) if len(ys) else None
        kandidat = sq <= E1 + E0
        if not kandidat.any():
            return None
        m1 = miss1()
        ok = kandidat & (m1 <= E1) & ((sq - m1) <= E0)
    else:
        ok = None
        if len1:
            m1 = miss1()
            ok = m1 <= E1
        if len0:
            ok0 = (t.n0 - np.rint(cv2.matchTemplate(b, t.t0, cv2.TM_CCORR))) <= E0
            ok = ok0 if ok is None else (ok & ok0)
    ys, xs = np.nonzero(ok)                            # Zeile für Zeile
    if len(ys) == 0:
        return None
    ys, xs = ys[:MAX_TREFFER], xs[:MAX_TREFFER]
    if m1 is None or not len1:
        return int(xs[0]), int(ys[0])
    i = int(np.argmin(m1[ys, xs]))                     # wenigste miss1, bei Gleichstand die erste
    return int(xs[i]), int(ys[i])


class Treffer:
    __slots__ = ("x", "y", "links", "oben", "w", "h", "name")

    def __init__(self, links, oben, w, h, name):
        self.links, self.oben, self.w, self.h, self.name = links, oben, w, h, name
        self.x, self.y = links + w // 2, oben + h // 2      # Mitte, wie FindTexts X/Y

    def __repr__(self):
        return f"Treffer({self.name!r} bei {self.x},{self.y})"


def finde(auf: Aufnahme, text: str, v1: bool = False, err1: float = 0, err0: float = 0):
    """Wie FindText(&x, &y, …, err1, err0, text) auf einer Aufnahme -> Treffer oder None."""
    if auf is None or not text:
        return None
    teile = muster(text, v1)
    if not teile:
        return None
    for durchgang in (1, 2):
        if err1 == 0 and err0 == 0 and (len(teile) > 1 or durchgang > 1):
            err1 = err0 = 0.05
        for t in teile:
            e1, e0 = (t.err1, t.err0) if t.seterr else (err1, err0)
            pos = _treffer_stellen(auf, t, e1, e0, v1)
            if pos:
                return Treffer(auf.x + pos[0], auf.y + pos[1], t.w, t.h, t.name)
        if err1 != 0 or err0 != 0 or teile[0].seterr:
            break
    return None


def finde_bildschirm(text: str, v1: bool = False):
    """FindText(&x, &y, 0, 0, 4000, 4000, 0, 0, text) – frische Aufnahme vom Bildschirm."""
    return finde(bildschirm(0, 0, 4001, 4001), text, v1)
