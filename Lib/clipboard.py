"""Windows-Zwischenablage (1.7.0): kurz ein Bild hineinlegen, damit der unsichtbare Discord-Browser es einfügen kann, und
danach den alten Inhalt zurück. Im Verlauf (Win + V) taucht das Bild nicht auf."""
import contextlib
import ctypes
import time
from ctypes import wintypes

u, k = ctypes.windll.user32, ctypes.windll.kernel32
k.GlobalAlloc.restype = k.GlobalLock.restype = ctypes.c_void_p
k.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
k.GlobalLock.argtypes = k.GlobalUnlock.argtypes = k.GlobalSize.argtypes = k.GlobalFree.argtypes = [ctypes.c_void_p]
k.GlobalSize.restype = ctypes.c_size_t
u.GetClipboardData.restype = u.SetClipboardData.restype = ctypes.c_void_p
u.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
CF_DIB, CF_DIBV5 = 8, 17
KEIN_SPEICHER = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}     # Bitmaps, Paletten, Metafiles: Griffe statt Speicher (als DIB auch da)
MERKEN_MAX = 64_000_000


@contextlib.contextmanager
def _offen():
    for _ in range(40):                          # ein anderes Programm hat sie gerade offen
        if u.OpenClipboard(None):
            break
        time.sleep(0.01)
    else:
        raise OSError("Zwischenablage ist belegt")
    try:
        yield
    finally:
        u.CloseClipboard()


def _lesen() -> list:
    erg, f, summe = [], 0, 0
    while f := u.EnumClipboardFormats(f):
        if f in KEIN_SPEICHER or 0x0300 <= f <= 0x03FF:
            continue
        g = u.GetClipboardData(f)
        n = k.GlobalSize(g) if g else 0
        summe += n
        if not n or summe > MERKEN_MAX:
            continue
        p = k.GlobalLock(g)
        if p:
            erg.append((f, ctypes.string_at(p, n)))
            k.GlobalUnlock(g)
    return erg


def _setzen(teile: list) -> None:
    u.EmptyClipboard()
    for f, roh in teile:
        g = k.GlobalAlloc(0x0002, max(1, len(roh)))
        p = k.GlobalLock(g)
        ctypes.memmove(p, roh, len(roh))
        k.GlobalUnlock(g)
        if not u.SetClipboardData(f, g):
            k.GlobalFree(g)


@contextlib.contextmanager
def mit_bild(png: bytes, dib: bytes):
    """Solange liegt das Bild in der Zwischenablage, danach wieder das von vorher."""
    fmt = u.RegisterClipboardFormatW
    with _offen():
        alt = _lesen()
        _setzen([(fmt("PNG"), png), (CF_DIB, dib), (fmt("ExcludeClipboardContentFromMonitorProcessing"), b"\0" * 4)])
    nr = u.GetClipboardSequenceNumber()          # erst nach dem Schließen, das zählt sie noch einmal hoch
    try:
        yield
    finally:
        if u.GetClipboardSequenceNumber() == nr:               # inzwischen selbst etwas kopiert: das bleibt
            with _offen():
                _setzen(alt)
