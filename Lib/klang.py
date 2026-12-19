"""Kleine Hub-Sounds, selbst erzeugt (keine Downloads): Geld – ein Bündel Scheine blättert unter dem
Daumen durch, dann ein helles „Ka-tsching“. Chat – ein leiser „Plopp“ für neue Nachrichten und zwei helle
Glockentöne, wenn du erwähnt wirst oder dir jemand antwortet. Jeweils einmal als WAV in Daten\\ abgelegt."""
import math
import os
import random
import struct
import threading
import time
import wave

from Lib import pfade

RATE = 44100


def _geld_samples() -> list:
    rnd = random.Random(7)                       # immer gleich klingend
    n = int(RATE * 1.25)
    s = [0.0] * n
    # 1) Scheine blättern: ~22 kurze, papierige Rauschstöße, erst langsam, dann schneller
    t, abstand = 0.02, 0.055
    for i in range(22):
        start, laenge = int(t * RATE), int(RATE * (0.010 + rnd.random() * 0.006))
        lp = 0.0
        for k in range(laenge):
            if start + k >= n:
                break
            roh = rnd.uniform(-1, 1)
            lp += 0.55 * (roh - lp)                  # etwas weicher (Papier statt Zischen)
            huelle = math.sin(math.pi * k / laenge) ** 2
            s[start + k] += (roh - lp) * 0.35 * huelle * (0.7 + 0.3 * i / 22)
        t += abstand
        abstand = max(0.022, abstand * 0.93)
    # 2) „Ka-tsching“: zwei helle Glocken mit Obertönen, abklingend
    for beginn, f0, laut in ((t + 0.03, 1975.5, 0.30), (t + 0.11, 2637.0, 0.34)):
        b = int(beginn * RATE)
        for k in range(int(RATE * 0.75)):
            if b + k >= n:
                break
            x = k / RATE
            ton = (math.sin(2 * math.pi * f0 * x) + 0.45 * math.sin(2 * math.pi * f0 * 2.76 * x)
                   + 0.22 * math.sin(2 * math.pi * f0 * 5.4 * x))
            s[b + k] += ton * laut * math.exp(-x * 6.5) * min(1.0, k / 60)
    spitze = max(1e-9, max(abs(v) for v in s))
    return [v / spitze * 0.8 for v in s]


def geld_datei() -> str:
    pfad = os.path.join(pfade.DATEN, "geld.wav")
    if not os.path.exists(pfad):
        pfade.daten_anlegen()
        with wave.open(pfad, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in _geld_samples()))
    return pfad


# --- Chat (Wunsch 20.12.): sehr dezent bei neuen Nachrichten, markanter bei @Erwähnung / Antwort an dich ---

def _chat_neu_samples() -> list:
    """Weicher, kurzer „Plopp“ (wie ein Tropfen): Sinus gleitet 1250 -> 820 Hz, 110 ms, leise."""
    n = int(RATE * 0.11)
    s, phase = [], 0.0
    for k in range(n):
        x = k / RATE
        f = 820 + 430 * math.exp(-x * 45)
        phase += 2 * math.pi * f / RATE
        huelle = min(1.0, k / 90) * math.exp(-x * 38)
        s.append(math.sin(phase) * huelle)
    spitze = max(abs(v) for v in s)
    return [v / spitze * 0.16 for v in s]            # bewusst leise: soll nur „flattern“, nicht stören


def _chat_erwaehnt_samples() -> list:
    """Zwei helle Glockentöne aufwärts (E6 -> A6) mit Obertönen – deutlich, aber nicht schrill."""
    n = int(RATE * 0.62)
    s = [0.0] * n
    for beginn, f0, laut in ((0.0, 1318.5, 0.85), (0.11, 1760.0, 1.0)):
        b = int(beginn * RATE)
        for k in range(n - b):
            x = k / RATE
            ton = (math.sin(2 * math.pi * f0 * x) + 0.35 * math.sin(2 * math.pi * f0 * 2.0 * x)
                   + 0.12 * math.sin(2 * math.pi * f0 * 3.01 * x))
            s[b + k] += ton * laut * math.exp(-x * 7.5) * min(1.0, k / 70)
    spitze = max(abs(v) for v in s)
    return [v / spitze * 0.5 for v in s]


def _datei(name: str, samples) -> str:
    pfad = os.path.join(pfade.DATEN, name)
    if not os.path.exists(pfad):
        pfade.daten_anlegen()
        with wave.open(pfad, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(max(-1.0, min(1.0, v)) * 32767)) for v in samples()))
    return pfad


def _normiert(s: list, laut: float) -> list:
    spitze = max(1e-9, max(abs(v) for v in s))
    return [v / spitze * laut for v in s]


class _Resonator:
    """Formant-Filter (2-Pol-Resonator) – formt aus einem Summen einen Vokal."""
    def __init__(self, f: float, bw: float):
        r = math.exp(-math.pi * bw / RATE)
        self.a1, self.a2 = 2 * r * math.cos(2 * math.pi * f / RATE), -r * r
        self.g = 1 - r
        self.y1 = self.y2 = 0.0

    def __call__(self, x: float) -> float:
        y = self.g * x + self.a1 * self.y1 + self.a2 * self.y2
        self.y2, self.y1 = self.y1, y
        return y


def _lache_samples() -> list:
    """Piratenlache im „Ze-ha-ha-ha-haaa“-Rhythmus (Wunsch 20.12.): tiefe, raue Männerstimme, selbst erzeugt
    (Formant-Synthese) – keine Aufnahme. Stimmband-Summen mit Rauheit + Hauch, durch die Formanten von „e“/„a“."""
    rnd = random.Random(11)
    # (Beginn s, Dauer s, Tonhöhe von, bis Hz, Vokal, Lautstärke, Hauch vorne s)
    silben = [(0.00, 0.20, 150, 175, "e", 0.80, 0.00),          # „Ze“
              (0.24, 0.15, 185, 165, "a", 1.00, 0.05),          # „ha“
              (0.43, 0.15, 180, 158, "a", 0.95, 0.05),
              (0.62, 0.15, 172, 150, "a", 0.90, 0.05),
              (0.81, 0.15, 165, 142, "a", 0.85, 0.05),
              (1.00, 0.46, 160, 105, "a", 0.90, 0.06)]          # langes, abfallendes „haaa“
    vokale = {"e": ((480, 90), (1750, 120), (2500, 170)), "a": ((720, 110), (1150, 120), (2450, 180))}
    n = int(RATE * 1.62)
    s = [0.0] * n
    for beginn, dauer, f_an, f_ab, vokal, laut, hauch in silben:
        filter_ = [_Resonator(f, bw) for f, bw in vokale[vokal]]
        b, m, h = int(beginn * RATE), int(dauer * RATE), int(hauch * RATE)
        phase, fry, rausch = 0.0, 1.0, 0.0
        for k in range(m + h):
            if b + k >= n:
                break
            if k < h:                                            # „h“: nur Atemgeräusch durch die Formanten
                quelle = rnd.uniform(-1, 1) * 0.55 * (k / max(1, h))
            else:
                t = (k - h) / max(1, m)
                f0 = f_an + (f_ab - f_an) * t
                f0 *= 1 + 0.035 * math.sin(2 * math.pi * 5.5 * (k / RATE)) + rnd.uniform(-0.02, 0.02)
                phase += f0 / RATE
                if phase >= 1.0:
                    phase -= 1.0
                    fry = 0.55 + rnd.random() * 0.45                 # Stimmbandrauheit: jeder Puls etwas anders
                puls = (1.0 - 2 * phase) * fry                       # Sägezahn = obertonreiches Summen
                rausch += 0.3 * (rnd.uniform(-1, 1) - rausch)
                huelle = min(1.0, t * 14) * (1 - t) ** 0.6           # schneller Einsatz, weiches Ende
                quelle = (puls * 0.85 + rausch * 0.35) * huelle
            y = sum(f(quelle) * g for f, g in zip(filter_, (1.0, 0.55, 0.3)))
            s[b + k] += y * laut
    tief = 0.0                                                     # etwas Bauch: Tiefen dazumischen
    for k in range(n):
        tief += 0.02 * (s[k] - tief)
        s[k] = s[k] + tief * 2.2
    return _normiert(s, 0.6)


def _sonar_samples() -> list:
    """Sonar-„Ping“ mit Echo – ruhig, gut hörbar."""
    n = int(RATE * 0.9)
    s = [0.0] * n
    for verz, laut in ((0.0, 1.0), (0.22, 0.35), (0.44, 0.12)):
        b = int(verz * RATE)
        for k in range(n - b):
            x = k / RATE
            s[b + k] += math.sin(2 * math.pi * 1046.5 * x) * laut * math.exp(-x * 9) * min(1.0, k / 120)
    return _normiert(s, 0.42)


def _funk_samples() -> list:
    """Funkgerät: kurzes Knacken, zwei Piepser."""
    rnd = random.Random(3)
    n = int(RATE * 0.34)
    s = [0.0] * n
    for k in range(int(RATE * 0.025)):
        s[k] += rnd.uniform(-1, 1) * 0.5 * (1 - k / (RATE * 0.025))
    for beginn in (0.05, 0.19):
        b = int(beginn * RATE)
        for k in range(int(RATE * 0.09)):
            x = k / RATE
            ton = 1.0 if math.sin(2 * math.pi * 1400 * x) > 0 else -1.0
            s[b + k] += ton * 0.35 * min(1.0, k / 60) * min(1.0, (RATE * 0.09 - k) / 120)
    return _normiert(s, 0.3)


def _muenze_samples() -> list:
    """Münze: helles, kurzes „Kling“."""
    n = int(RATE * 0.45)
    s = [0.0] * n
    for beginn, f0 in ((0.0, 2093.0), (0.06, 3136.0)):
        b = int(beginn * RATE)
        for k in range(n - b):
            x = k / RATE
            s[b + k] += (math.sin(2 * math.pi * f0 * x) + 0.3 * math.sin(2 * math.pi * f0 * 2.4 * x)) \
                * math.exp(-x * 11) * min(1.0, k / 40)
    return _normiert(s, 0.38)


# Auswahl (Wunsch 20.12.): Schlüssel -> (Name, Erzeuger). „plopp“ und „glocke“ sind die bisherigen Töne.
TOENE = {
    "plopp": ("Plopp (leise)", _chat_neu_samples),
    "glocke": ("Glocke", _chat_erwaehnt_samples),
    "lache": ("Piratenlache „Zehahaha“", _lache_samples),
    "sonar": ("Sonar", _sonar_samples),
    "funk": ("Funkgerät", _funk_samples),
    "muenze": ("Münze", _muenze_samples),
    "aus": ("Kein Ton", None),
}
STANDARD = {"neu": "plopp", "erwaehnt": "glocke"}
EIGEN = "eigen"                                   # eigene Datei (Daten\\Töne\\<art>.wav/.mp3)


def wahl(art: str) -> str:
    from Lib import ini
    w = ini.lesen(pfade.daten("hub.ini"), "Crew", "Ton_" + art, STANDARD[art])
    if w == EIGEN and not eigen_datei(art):
        return STANDARD[art]
    return w if w in TOENE or w == EIGEN else STANDARD[art]


def wahl_setzen(art: str, wert: str) -> None:
    from Lib import ini
    pfade.daten_anlegen()
    ini.schreiben(pfade.daten("hub.ini"), "Crew", "Ton_" + art, wert)


# --- Eigene Töne (Wunsch 20.12.): du wählst selbst eine Datei (WAV/MP3) – sie bleibt nur bei dir in Daten\\Töne ---
EIGEN_ORDNER = "Töne"
EIGEN_ENDUNGEN = (".wav", ".mp3")
_mci_lock = threading.Lock()
_mci_nr = 0


def eigen_datei(art: str) -> str:
    """Eigener Ton für art ("neu" / "erwaehnt") – Pfad oder ""."""
    ordner = os.path.join(pfade.DATEN, EIGEN_ORDNER)
    for e in EIGEN_ENDUNGEN:
        p = os.path.join(ordner, art + e)
        if os.path.exists(p):
            return p
    return ""


def eigen_setzen(art: str, quelle: str) -> None:
    """Datei als eigenen Ton übernehmen (Kopie in Daten\\Töne) und auswählen."""
    import shutil
    endung = os.path.splitext(quelle)[1].lower()
    if endung not in EIGEN_ENDUNGEN:
        raise ValueError(endung)
    ordner = os.path.join(pfade.DATEN, EIGEN_ORDNER)
    os.makedirs(ordner, exist_ok=True)
    for e in EIGEN_ENDUNGEN:
        alt = os.path.join(ordner, art + e)
        if os.path.exists(alt):
            os.remove(alt)
    shutil.copyfile(quelle, os.path.join(ordner, art + endung))
    wahl_setzen(art, EIGEN)


def _mci_spielen(pfad: str, max_s: float = 6.0) -> None:
    """WAV/MP3 über Windows-MCI (kein Zusatzpaket). Blockiert, bis der Ton fertig ist (läuft im eigenen Thread);
    lange Dateien werden nach max_s abgeschnitten, damit ein versehentlich gewähltes Lied nicht durchläuft."""
    global _mci_nr
    import ctypes
    mci = ctypes.windll.winmm.mciSendStringW
    with _mci_lock:
        _mci_nr += 1
        alias = f"hubton{_mci_nr}"
    if mci(f'open "{pfad}" type mpegvideo alias {alias}', None, 0, None) != 0:
        return
    try:
        mci(f"play {alias}", None, 0, None)
        puffer = ctypes.create_unicode_buffer(32)
        ende = time.monotonic() + max_s
        while time.monotonic() < ende:
            mci(f"status {alias} mode", puffer, 32, None)
            if puffer.value != "playing":
                break
            time.sleep(0.05)
    finally:
        mci(f"close {alias}", None, 0, None)


def spielen(schluessel: str, art: str = "") -> None:
    """Ton aus TOENE (oder EIGEN = eigene Datei für art) im Hintergrund abspielen."""
    def los():
        try:
            if schluessel == EIGEN:
                pfad = eigen_datei(art)
                if pfad:
                    _mci_spielen(pfad)
                return
            erzeuger = TOENE.get(schluessel, (None, None))[1]
            if erzeuger is None:
                return
            import winsound
            winsound.PlaySound(_datei(f"ton-{schluessel}-1.wav", erzeuger),
                               winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound " + schluessel, daemon=True).start()


def chat_neu() -> None:
    spielen(wahl("neu"), "neu")


def chat_erwaehnt() -> None:
    spielen(wahl("erwaehnt"), "erwaehnt")


def geld() -> None:
    """Geld-Sound abspielen (im Hintergrund, blockiert nicht)."""
    def spielen():
        import winsound
        winsound.PlaySound(geld_datei(), winsound.SND_FILENAME)
    threading.Thread(target=spielen, name="Sound Geld", daemon=True).start()
