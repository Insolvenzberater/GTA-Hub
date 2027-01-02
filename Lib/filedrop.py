"""Dateien aus dem Explorer in den Hub ziehen. Läuft der Hub als Administrator, lässt Windows das normale Ziehen nicht zu: Dann wird die
OLE-Ablage des Fensters abgemeldet und der alte Weg (WM_DROPFILES) genommen, dessen Nachrichten man durch die Sperre lassen darf."""
import ctypes
import os
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QPoint
from PySide6.QtWidgets import QApplication

from .log import protokoll

WM_DROPFILES = 0x0233
_filter = None


class _Filter(QAbstractNativeEventFilter):
    def __init__(self):
        super().__init__()
        self.ziele = {}                                  # Fenster -> (Fenster-Widget, abgelegt)

    def nativeEventFilter(self, art, nachricht):
        try:
            if art not in (b"windows_generic_MSG", "windows_generic_MSG"):
                return False, 0
            msg = wintypes.MSG.from_address(int(nachricht))
            if msg.message != WM_DROPFILES:
                return False, 0
            ziel, h, s32 = self.ziele.get(int(msg.hWnd or 0)), ctypes.c_void_p(msg.wParam), ctypes.windll.shell32
            s32.DragQueryFileW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_uint]
            s32.DragQueryPoint.argtypes = [ctypes.c_void_p, ctypes.POINTER(wintypes.POINT)]
            dateien = []
            for i in range(s32.DragQueryFileW(h, 0xFFFFFFFF, None, 0)):
                puffer = ctypes.create_unicode_buffer(s32.DragQueryFileW(h, i, None, 0) + 1)
                s32.DragQueryFileW(h, i, puffer, len(puffer))
                dateien.append(puffer.value)
            pt = wintypes.POINT()
            s32.DragQueryPoint(h, ctypes.byref(pt))
            s32.DragFinish(h)
            if ziel:
                fenster, abgelegt = ziel
                dpr = fenster.devicePixelRatioF() or 1.0
                abgelegt(dateien, QPoint(round(pt.x / dpr), round(pt.y / dpr)))
            return True, 0
        except Exception as e:                           # hier darf nie etwas nach Qt durchfallen
            protokoll(f"Ziehen: ging nicht ({e!r})")
            return False, 0


def als_admin(fenster, abgelegt) -> None:
    """Nur nötig, wenn der Hub als Administrator läuft. abgelegt(Dateien, Stelle im Fenster)"""
    global _filter
    if not ctypes.windll.shell32.IsUserAnAdmin():
        return
    hwnd = int(fenster.winId())
    ctypes.windll.ole32.RevokeDragDrop(ctypes.c_void_p(hwnd))
    ctypes.windll.shell32.DragAcceptFiles(ctypes.c_void_p(hwnd), True)
    for m in (WM_DROPFILES, 0x004A, 0x0049):             # dazu WM_COPYDATA und WM_COPYGLOBALDATA
        ctypes.windll.user32.ChangeWindowMessageFilterEx(ctypes.c_void_p(hwnd), m, 1, None)      # MSGFLT_ALLOW
    if _filter is None:
        _filter = _Filter()
        QApplication.instance().installNativeEventFilter(_filter)
    _filter.ziele[hwnd] = fenster, abgelegt


def dateien(e, endungen) -> list:
    """Dateien eines normalen Zieh-Ereignisses von Qt"""
    md = e.mimeData()
    return [u.toLocalFile() for u in md.urls() if u.isLocalFile() and os.path.splitext(u.toLocalFile())[1].lower() in endungen] if md.hasUrls() else []
