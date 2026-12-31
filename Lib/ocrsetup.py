"""Texterkennung nachinstallieren (1.7.8). Der Hub liest GTA mit der Texterkennung von Windows (Lib\\ocr.py). Auf manchen PCs
fehlt deren Sprachpaket: Der Bot stand dort auf „Aktiv“, konnte aber keine Einladung lesen (31.12.).

Installiert wird das Paket von Microsoft über Windows selbst (Add-WindowsCapability), der Hub ist dafür schon Admin."""
import ctypes
import glob
import os
import subprocess
import threading

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QDialog

from . import ocr
from .language import ue
from .log import protokoll
from .startparts import Klein, StartKnopf
from .ui import F, Text, dunkel

laeuft = False
fehler = ""                              # Grund, wenn das Installieren nicht ging
DEUTSCH = 0x07                           # Hauptsprache in der Sprachnummer von Windows


def da() -> bool:
    """Liegt irgendein Sprachpaket am PC? Nur ein Blick in den Ordner, damit nichts darauf warten muss."""
    if ocr.sprache_fehlt():
        return False
    return ocr.bereit() or bool(glob.glob(os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "OCR", "*", "*.orp")))


def sprache() -> str:
    """Deutsch liest auch Englisch und kennt Umlaute; auf einem anderen Windows reicht Englisch."""
    return "de-DE" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == DEUTSCH else "en-US"


def installieren() -> bool:
    """Eigener Thread, dauert je nach PC bis zu zehn Minuten und mehr (31.12. gemessen: über sieben)."""
    global laeuft, fehler
    if laeuft:
        return False
    laeuft, fehler = True, ""
    threading.Thread(target=_lauf, daemon=True, name="Texterkennung").start()
    return True


def _lauf() -> None:
    global laeuft, fehler
    paket = f"Language.OCR~~~{sprache()}~0.0.1.0"
    protokoll(f"Texterkennung: installiere {paket}")
    befehl = ("$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
              "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
              f"try {{ [void](Add-WindowsCapability -Online -Name '{paket}') }} "
              "catch { [Console]::Out.Write($_.Exception.Message); exit 1 }")
    try:
        p = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", befehl], stdin=subprocess.DEVNULL,
                           capture_output=True, text=True, encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        if p.returncode:
            fehler = " ".join(p.stdout.split())[:160] or f"Code {p.returncode}"
        else:
            ocr.neu_versuchen()
            if not ocr.starten():
                fehler = ocr.grund()
    except OSError as e:
        fehler = e.strerror or repr(e)
    finally:
        laeuft = False
    protokoll("Texterkennung: " + ("installiert" if not fehler else "ging nicht – " + fehler))


class TextDialog(QDialog):
    """Sagt, wofür die Texterkennung gebraucht wird, und installiert sie auf Klick."""

    def __init__(self, eltern):
        super().__init__(eltern)
        self.setWindowTitle(ue("Texterkennung"))
        self.setStyleSheet(f"QDialog {{ background: #{F.BG}; }}")
        x, y, w = 24, 20, 500

        def text(yy, inhalt, **stil) -> int:
            t = Text(self, x, yy, w, None, inhalt, umbruch=True, **stil)
            t.resize(w, max(t.height(), t.heightForWidth(w)))
            return yy + t.height()
        y = text(y, ue("Der Hub braucht die Texterkennung"), groesse=13, gewicht=700, fg=F.WEISS) + 6
        y = text(y, ue("In deinem Windows fehlt die Texterkennung. Damit liest der Hub, was in GTA steht: Einladungen für den Bot, "
                       "deine Garagen und die Menüs beim Start."), groesse=10, fg=F.TEXT) + 16
        self.stand = Text(self, x, y, w, 40, "", groesse=9, fg=F.LEISE, umbruch=True)
        y += 40 + 12
        self.spaeter = Klein(self, x, y + 2, 34, ue("Später"))
        self.spaeter.geklickt.connect(self.reject)
        self.los = StartKnopf(self, 0, y, 38, 10)
        self.los.geklickt.connect(self._klick)
        self.rechts = x + w
        self.setFixedSize(w + 2 * x, y + 38 + 20)
        self.uhr = QTimer(self)
        self.uhr.timeout.connect(self._zeigen)
        self.uhr.start(250)
        self._zeigen()

    def _zeigen(self) -> None:
        if laeuft:
            text, knopf, art = ue("Windows lädt das Paket. Das kann zehn Minuten dauern, mach ruhig nebenbei weiter."), ue("Installiert …"), "warten"
        elif fehler:
            text, knopf, art = ue("Installation fehlgeschlagen: {1}", fehler), ue("Erneut versuchen"), "ok"
        elif da():
            text, knopf, art = ue("Fertig, der Hub kann jetzt lesen."), ue("Fertig"), "ok"
        else:
            text, knopf, art = ue("Das kleine Paket kommt direkt von Microsoft. Ein Neustart ist nicht nötig."), ue("Installieren"), "ok"
        self.stand.setzen(text)
        self.los.setzen(knopf, art)
        self.los.move(self.rechts - self.los.width(), self.los.y())
        self.spaeter.setVisible(laeuft or not da())

    def _klick(self) -> None:
        if laeuft:
            return
        if da() and not fehler:
            self.accept()
            return
        installieren()
        self._zeigen()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        dunkel(self)
