"""1.1.34 (Wunsch 22.12.: „die App ist ruckelig“): M3 (Instant Stop) in einem eigenen, winzigen Prozess.

Warum: Der Maus-Hook hing im Hub. Solange GTA vorne war, ging JEDE Mausbewegung (bei Gaming-Mäusen bis zu 1000 pro
Sekunde) durch Python im Hub – und wartete, sobald ein anderer Hub-Teil gerade rechnete (Kanal-Spiegel, Texterkennung,
Bilder). Gemessen: im Mittel 1,5 ms, aber jede 20. Bewegung 12–23 ms verspätet. In GTA fühlt sich das wie Ruckeln an.

Hier läuft nur der Hook, sonst nichts: kein Qt, kein numpy, ~10 MB. Ein Mausereignis wartet nie auf anderes.
- Hängt sich nur ein, solange GTA vorne ist UND der Hub M3 haben will („an 1“) – sonst läuft die Maus an ihm vorbei.
- M3 drücken: geschluckt (GTA öffnet sonst das Handy), Meldung „m3“ an den Hub; M3 loslassen: auch geschluckt.
- Hub -> Helfer (stdin): „an 1“ / „an 0“. Ende der Eingabe (Hub weg) -> Helfer beendet sich.
- Helfer -> Hub (stdout): „bereit“, „m3“.
Nur ctypes – startet in ~50 ms und braucht kaum Speicher."""
import ctypes
import os
import sys
import threading
from ctypes import wintypes

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
HOOKPROC = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)
WINEVENTPROC = ctypes.WINFUNCTYPE(None, wintypes.HANDLE, wintypes.DWORD, wintypes.HWND, wintypes.LONG,
                                  wintypes.LONG, wintypes.DWORD, wintypes.DWORD)
user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
user32.SetWindowsHookExW.restype = wintypes.HHOOK
user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
user32.CallNextHookEx.restype = LRESULT
user32.SetWinEventHook.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.HMODULE, WINEVENTPROC,
                                   wintypes.DWORD, wintypes.DWORD, wintypes.DWORD]
user32.SetWinEventHook.restype = wintypes.HANDLE
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.GetCurrentProcess.restype = wintypes.HANDLE
kernel32.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]


class _MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [("pt", wintypes.POINT), ("mouseData", wintypes.DWORD), ("flags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]


GTA_EXE = ("gta5_enhanced.exe", "gta5.exe")
WM_MBUTTONDOWN, WM_MBUTTONUP = 0x0207, 0x0208
WM_TIMER, WM_QUIT = 0x0113, 0x0012
WM_APP_ZUSTAND = 0x8000 + 11
EVENT_SYSTEM_FOREGROUND = 0x0003
NEU_EINHAENGEN_MS = 10000          # solange GTA vorne ist: so oft neu einhängen (Windows hängt langsame Hooks still aus,
                                   # GTA/BattlEye hängt eigene ein – der zuletzt eingehängte kommt zuerst dran)


class Helfer:
    def __init__(self, marke: int):
        self.marke = marke
        self.an = False            # Hub will M3 (Makros an)
        self.gta_vorne = False
        self.hook = None
        self.unten = False         # M3 wurde geschluckt -> Loslassen auch schlucken
        self.thread_id = 0
        self._proc = HOOKPROC(self._maus)            # Referenzen halten!
        self._vorne_proc = WINEVENTPROC(self._vorne_geaendert)
        self._aus = sys.stdout.buffer if sys.stdout else None

    def senden(self, text: str) -> None:
        try:
            self._aus.write((text + "\n").encode("utf-8"))
            self._aus.flush()
        except Exception:
            pass

    # --- Maus ------------------------------------------------------------------------------------------------
    def _maus(self, code, wparam, lparam):
        if code == 0 and (wparam == WM_MBUTTONDOWN or wparam == WM_MBUTTONUP):
            info = _MSLLHOOKSTRUCT.from_address(lparam)
            if info.dwExtraInfo != self.marke:
                if wparam == WM_MBUTTONDOWN:
                    self.unten = True
                    self.senden("m3")
                    return 1
                if self.unten:
                    self.unten = False
                    return 1
        return user32.CallNextHookEx(None, code, wparam, lparam)

    def _einhaengen(self, neu: bool = False) -> None:
        soll = self.an and self.gta_vorne
        if self.hook and (neu or not soll):
            user32.UnhookWindowsHookEx(self.hook)
            self.hook = None
        if soll and not self.hook:
            self.hook = user32.SetWindowsHookExW(14, self._proc, kernel32.GetModuleHandleW(None), 0)

    # --- GTA vorne? ------------------------------------------------------------------------------------------
    @staticmethod
    def _exe(hwnd) -> str:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        h = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ""
        try:
            puffer = ctypes.create_unicode_buffer(520)
            n = wintypes.DWORD(520)
            if kernel32.QueryFullProcessImageNameW(h, 0, puffer, ctypes.byref(n)):
                return os.path.basename(puffer.value).lower()
            return ""
        finally:
            kernel32.CloseHandle(h)

    def _vorne_pruefen(self) -> None:
        fg = user32.GetForegroundWindow()
        vorne = bool(fg) and self._exe(fg) in GTA_EXE
        neu = vorne and not self.gta_vorne
        self.gta_vorne = vorne
        self._einhaengen(neu=neu)                  # GTA gerade nach vorne: neu einhängen, damit wir zuerst drankommen

    def _vorne_geaendert(self, _h, _ev, _hwnd, _obj, _kind, _thread, _zeit) -> None:
        self._vorne_pruefen()

    # --- Befehle vom Hub (eigener Thread, liest stdin) ---------------------------------------------------------
    def _lesen(self) -> None:
        try:
            for zeile in sys.stdin.buffer:
                t = zeile.decode("utf-8", "replace").strip()
                if t.startswith("an "):
                    user32.PostThreadMessageW(self.thread_id, WM_APP_ZUSTAND, 1 if t.endswith("1") else 0, 0)
                elif t == "ende":
                    break
        except Exception:
            pass
        user32.PostThreadMessageW(self.thread_id, WM_QUIT, 0, 0)  # Hub weg -> Helfer auch

    def laufen(self) -> None:
        self.thread_id = kernel32.GetCurrentThreadId()
        try:
            kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x8000)   # ABOVE_NORMAL: Eingaben zuerst
        except Exception:
            pass
        user32.SetWinEventHook(EVENT_SYSTEM_FOREGROUND, EVENT_SYSTEM_FOREGROUND, None, self._vorne_proc, 0, 0, 0)
        user32.SetTimer(None, 0, NEU_EINHAENGEN_MS, None)
        threading.Thread(target=self._lesen, daemon=True, name="Hub-Befehle").start()
        self._vorne_pruefen()
        self.senden("bereit")
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_APP_ZUSTAND:
                self.an = bool(msg.wParam)
                self._einhaengen()
            elif msg.message == WM_TIMER:
                self._vorne_pruefen()
                if self.hook:
                    self._einhaengen(neu=True)
            else:
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        if self.hook:
            user32.UnhookWindowsHookEx(self.hook)


def main() -> int:
    marke = int(sys.argv[1], 0) if len(sys.argv) > 1 else 0x47544148
    Helfer(marke).laufen()
    return 0


if __name__ == "__main__":
    sys.exit(main())
