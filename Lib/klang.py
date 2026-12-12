"""Kleine Hub-Sounds, selbst erzeugt (keine Downloads): Geld – ein Bündel Scheine blättert unter dem
Daumen durch, dann ein helles „Ka-tsching“. Wird einmal als WAV in Daten\\ abgelegt."""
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


def geld() -> None:
    """Geld-Sound abspielen (im Hintergrund, blockiert nicht)."""
    def spielen():
        import winsound
        winsound.PlaySound(geld_datei(), winsound.SND_FILENAME)
    threading.Thread(target=spielen, name="Sound Geld", daemon=True).start()
