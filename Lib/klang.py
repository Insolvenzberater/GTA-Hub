"""Kleine Hub-Sounds, selbst erzeugt (keine Downloads): Geld – ein Bündel Scheine blättert unter dem
Daumen durch, dann ein helles „Ka-tsching“. Chat – ein leiser „Plopp“ für neue Nachrichten und zwei helle
Glockentöne, wenn du erwähnt wirst oder dir jemand antwortet. Jeweils einmal als WAV in Daten\\ abgelegt."""
import math
import os
import random
import struct
import threading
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
            w.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in samples()))
    return pfad


def _spielen(name: str, samples) -> None:
    def los():
        try:
            import winsound
            winsound.PlaySound(_datei(name, samples), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound " + name, daemon=True).start()


def chat_neu() -> None:
    _spielen("chat-neu-1.wav", _chat_neu_samples)


def chat_erwaehnt() -> None:
    _spielen("chat-erwaehnt-1.wav", _chat_erwaehnt_samples)


def geld() -> None:
    """Geld-Sound abspielen (im Hintergrund, blockiert nicht)."""
    def spielen():
        import winsound
        winsound.PlaySound(geld_datei(), winsound.SND_FILENAME)
    threading.Thread(target=spielen, name="Sound Geld", daemon=True).start()
