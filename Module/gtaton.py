"""GTA-Ton – GTA im Hintergrund stumm.

"Pause im Hintergrund" ist immer aus (gtaeinstellungen.pause_aus). Dafür spielt GTA im
Hintergrund weiter Ton ab. Deshalb, für jedes GTA (egal ob vom Hub oder von dir gestartet):
  GTA nicht vorne -> GTA im Windows-Lautstärkemixer stumm
  GTA vorne       -> wieder laut
Nur GTA selbst – deine anderen Programme und die Windows-Lautstärke bleiben, wie sie sind.

Windows merkt sich "stumm" pro Programm, auch über einen GTA-Neustart hinweg. Daher
Daten\\gta-stumm.txt: Solange sie da ist, hat der Hub GTA stumm geschaltet und macht es wieder
laut, sobald GTA vorne ist – auch nach einem Absturz. Beim Beenden des Hubs und vor dem
Schließen von GTA ebenfalls laut.
"""
import os
import threading
import time

import comtypes

from Lib import gta, pfade, winapi, zeit
from Lib.protokoll import protokoll

FLAG = pfade.daten("gta-stumm.txt")
NAMEN = ("GTA5_Enhanced.exe", "GTA5.exe")
NACHLEGEN = 5000              # stumm: alle 5 s neue GTA-Tonkanäle mit erfassen
NOCH_KEIN_TON = 1000          # GTA hat noch keinen Tonkanal: jede Sekunde schauen

_zuletzt = 0.0
_gemeldet_pid = 0
_lock = threading.Lock()


def pruefen() -> None:
    """Alle 300 ms im Oberflächen-Thread (COM ist dort schon initialisiert)."""
    global _zuletzt, _gemeldet_pid
    pid = gta_pid()
    if not pid:
        return
    if not winapi.gta_aktiv():
        stumm = os.path.exists(FLAG)
        if zeit.jetzt() - _zuletzt < (NACHLEGEN if stumm else NOCH_KEIN_TON):
            return
        _zuletzt = zeit.jetzt()
        if not setzen(True) or stumm:
            return
        try:
            pfade.daten_anlegen()
            with open(FLAG, "a", encoding="utf-8") as f:
                f.write("GTA vom Hub stumm geschaltet: " + time.strftime("%Y%m%d%H%M%S"))
        except OSError:
            pass
        if pid != _gemeldet_pid:
            _gemeldet_pid = pid
            protokoll("GTA im Hintergrund -> Ton aus (vorne wieder an)")
    else:
        laut()


def laut() -> None:
    """Vom Hub stumm geschaltet -> wieder laut (Datei erst weg, wenn es geklappt hat)."""
    global _zuletzt
    if not os.path.exists(FLAG):
        return
    if setzen(False):
        try:
            os.remove(FLAG)
        except OSError:
            pass
    _zuletzt = 0.0


def gta_pid() -> int:
    for n in NAMEN:
        p = gta.pid(n)
        if p:
            return p
    return 0


def setzen(stumm: bool) -> int:
    """Alle Windows-Tonkanäle von GTA (jedes Ausgabegerät) stumm/laut.
    -> Anzahl erwischter Kanäle (0 = GTA hat noch keinen Ton geöffnet)"""
    from pycaw.api.audioclient import ISimpleAudioVolume
    from pycaw.api.audiopolicy import IAudioSessionControl2, IAudioSessionManager2
    from pycaw.api.mmdeviceapi import IMMDeviceEnumerator
    from pycaw.constants import CLSID_MMDeviceEnumerator

    pids = {p for n in NAMEN for p in gta.pids(n)}
    if not pids:
        return 0
    treffer = 0
    with _lock:
        comtypes.CoInitialize()
        try:
            enum = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator,
                                             comtypes.CLSCTX_INPROC_SERVER)
            geraete = enum.EnumAudioEndpoints(0, 1)          # Ausgabe, aktiv
            for i in range(geraete.GetCount()):
                try:
                    dev = geraete.Item(i)
                    mgr = dev.Activate(IAudioSessionManager2._iid_, comtypes.CLSCTX_ALL, None)
                    mgr = mgr.QueryInterface(IAudioSessionManager2)
                    sitzungen = mgr.GetSessionEnumerator()
                    for j in range(sitzungen.GetCount()):
                        try:
                            ctl = sitzungen.GetSession(j)
                            if ctl.QueryInterface(IAudioSessionControl2).GetProcessId() not in pids:
                                continue
                            ctl.QueryInterface(ISimpleAudioVolume).SetMute(1 if stumm else 0, None)
                            treffer += 1
                        except Exception:
                            pass
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            comtypes.CoUninitialize()
    return treffer
