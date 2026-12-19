"""Nacht-Extras für Cashflow und Arena-Grind (Häkchen auf der jeweiligen Seite, je Skript eigen).

  Lüfter leise – FanControl auf dein Profil NACHTMODUS; beim Stoppen zurück auf userConfig
  Licht aus    – Wallpaper Engine zu und SignalRGB starten (dein Profil dort ist "alles aus");
                 beim Stoppen SignalRGB wieder zu (Wallpaper Engine startest du selbst)

Was wirklich umgestellt wurde, steht in Daten\\hub.ini [Nacht] – so wird auch nach einem
Hub-Neustart genau das zurückgestellt (und nichts, was du nicht angehakt hattest).
Zurückgestellt wird erst, wenn kein laufendes Skript es mehr angehakt hat (Cashflow stoppen und
gleich Arena-Grind starten -> Lüfter/Licht bleiben einfach so).
Wie im Arena-War-Skript: PCs ohne FanControl bzw. SignalRGB werden einfach übersprungen.
"""
import os
import threading

from Lib import ini, pfade
from Lib.protokoll import protokoll

INI = pfade.daten("hub.ini")
_lock = threading.Lock()
_halter = {}                     # laufende Skripte -> was sie beim Start angehakt hatten
SKRIPTE = {"cashflow": "Cashflow", "arena": "Arena"}        # Präfix in hub.ini [Nacht]


def _schluessel(wer: str, was: str) -> str:
    return SKRIPTE[wer] + ("Luefter" if was == "luefter" else "Licht")


def angehakt(wer: str, was: str) -> bool:
    # Vorgabe: die alte gemeinsame Einstellung (Luefter/Licht) – so bleibt, was schon angehakt war
    alt = ini.lesen(INI, "Nacht", "Luefter" if was == "luefter" else "Licht", "0")   # 19.12.: neu = aus
    return ini.lesen(INI, "Nacht", _schluessel(wer, was), alt) == "1"


def setzen(wer: str, was: str, an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(INI, "Nacht", _schluessel(wer, was), "1" if an else "0")


def _umgestellt(was: str) -> bool:
    return ini.lesen(INI, "Nacht", was + "Umgestellt", "0") == "1"


def _merken(was: str, an: bool) -> None:
    pfade.daten_anlegen()
    ini.schreiben(INI, "Nacht", was + "Umgestellt", "1" if an else "0")


def an(wer: str) -> None:
    """Beim Start eines Skripts (im Thread des Skripts – dauert ein paar Sekunden)."""
    from Module import arenawar as aw
    with _lock:
        luefter, licht = angehakt(wer, "luefter"), angehakt(wer, "licht")
        _halter[wer] = (luefter, licht)
        if luefter and not _umgestellt("Luefter") and os.path.exists(aw.FC_EXE):
            aw.set_fan_control_profile(aw.FC_NIGHT, frei=True)
            _merken("Luefter", True)
            protokoll("Nacht: Lüfter -> NACHTMODUS")
        if licht and not _umgestellt("Licht"):
            aw._prozess_schliessen("wallpaper64.exe")
            if os.path.exists(aw.SIGNALRGB_PFAD):
                aw._starten(aw.SIGNALRGB_PFAD, None, 7)            # minimiert, ohne Fokus
                _merken("Licht", True)
                protokoll("Nacht: Licht aus (SignalRGB gestartet)")


def aus(wer: str = "") -> None:
    """Beim Stoppen: nur zurückstellen, was an() wirklich umgestellt hat – und erst, wenn kein
    anderes laufendes Skript es noch angehakt hat. Ohne wer (Hub-Start/-Ende): auf jeden Fall."""
    from Module import arenawar as aw
    with _lock:
        if wer:
            _halter.pop(wer, None)
        else:
            _halter.clear()
        luefter_noetig = any(lu for lu, _li in _halter.values())
        licht_noetig = any(li for _lu, li in _halter.values())
        if _umgestellt("Luefter") and not luefter_noetig:
            if os.path.exists(aw.FC_EXE):
                aw.set_fan_control_profile(aw.FC_USER, frei=True)
            _merken("Luefter", False)
            protokoll("Nacht: Lüfter zurück (userConfig)")
        if _umgestellt("Licht") and not licht_noetig:
            aw._prozess_schliessen(aw.SIGNALRGB_EXE)
            _merken("Licht", False)
            protokoll("Nacht: Licht zurück (SignalRGB zu)")


def aus_im_hintergrund(wer: str = "") -> None:
    threading.Thread(target=aus, args=(wer,), name="Nacht aus", daemon=True).start()
