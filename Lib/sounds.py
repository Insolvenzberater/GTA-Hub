"""Kleine Hub-Sounds, selbst erzeugt (keine Downloads): Geld – ein Bündel Scheine blättert unter dem
Daumen durch, dann ein helles „Ka-tsching“. Chat – ein leiser Tropfen für neue Nachrichten und zwei
Kristall-Glocken, wenn du erwähnt wirst oder dir jemand antwortet (plus Auswahl). Jeweils einmal als WAV in
data\\ abgelegt."""
import math
import os
import random
import struct
import threading
import time
import wave

from Lib import paths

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
    pfad = paths.daten("money.wav")
    if not os.path.exists(pfad):
        paths.daten_anlegen()
        with wave.open(pfad, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<h", int(v * 32767)) for v in _geld_samples()))
    return pfad


# --- Chat (Wunsch 20.12.): dezent bei neuen Nachrichten, markanter bei @Erwähnung / Antwort an dich ---
# Wunsch 20.12. abends: „premium“ statt billig – Stereo, weiche Einsätze ohne Knacken, Teiltöne mit eigenem
# Abklingen (wie echte Instrumente), FM-Glocken, ein kleiner Raumhall und sanfte Höhenrundung.

def _leer(dauer: float) -> list:
    return [0.0] * int(RATE * dauer)


def _ton(buf: list, beginn: float, f: float, teile, laut: float = 1.0, einsatz: float = 0.006) -> None:
    """Instrumenten-Ton: teile = [(Verhältnis, Stärke, Abklingrate 1/s)] – jeder Teilton klingt eigen ab."""
    b, n = int(beginn * RATE), len(buf)
    ein = max(1, int(einsatz * RATE))
    for verh, staerke, abkl in teile:
        w = 2 * math.pi * f * verh / RATE
        laenge = min(n - b, int(RATE * min(4.0, 7.0 / abkl)))       # bis ~-60 dB
        for k in range(laenge):
            h = math.exp(-abkl * k / RATE) * (0.5 - 0.5 * math.cos(math.pi * k / ein) if k < ein else 1.0)
            buf[b + k] += math.sin(w * k) * staerke * laut * h


def _fm(buf: list, beginn: float, f: float, verh: float, index: float, abkl: float, index_abkl: float,
        laut: float = 1.0, einsatz: float = 0.004) -> None:
    """FM-Glocke (wie bei hochwertigen Systemtönen): Modulator verh·f, Helligkeit (Index) klingt schneller ab."""
    b, n = int(beginn * RATE), len(buf)
    ein = max(1, int(einsatz * RATE))
    wc, wm = 2 * math.pi * f / RATE, 2 * math.pi * f * verh / RATE
    laenge = min(n - b, int(RATE * min(4.0, 7.0 / abkl)))
    for k in range(laenge):
        h = math.exp(-abkl * k / RATE) * (0.5 - 0.5 * math.cos(math.pi * k / ein) if k < ein else 1.0)
        i = index * math.exp(-index_abkl * k / RATE)
        buf[b + k] += math.sin(wc * k + i * math.sin(wm * k)) * laut * h


def _tiefpass(x: list, fc: float) -> list:
    a = 1 - math.exp(-2 * math.pi * fc / RATE)
    y, v = [], 0.0
    for s in x:
        v += a * (s - v)
        y.append(v)
    return y


def _hall(trocken: list, nass: float = 0.22, raum: float = 0.80, breite: int = 23) -> tuple:
    """Kleiner Stereo-Raumhall (Freeverb-Art: 4 Kamm- + 2 Allpassfilter je Seite, rechts leicht versetzt)."""
    def seite(versatz: int) -> list:
        n = len(trocken)
        aus = [0.0] * n
        for d in (1116, 1188, 1277, 1356):
            d = int((d + versatz) * RATE / 44100)
            puffer, lp, j = [0.0] * d, 0.0, 0
            for k in range(n):
                y = puffer[j]
                lp = y * 0.72 + lp * 0.28                          # Dämpfung: Hall wird nach hinten weicher
                puffer[j] = trocken[k] * 0.16 + lp * raum
                aus[k] += y
                j = j + 1 if j + 1 < d else 0
        for d in (556, 441):
            d = int((d + versatz) * RATE / 44100)
            puffer, j = [0.0] * d, 0
            for k in range(n):
                y = puffer[j]
                puffer[j] = aus[k] + y * 0.5
                aus[k] = y - aus[k]
                j = j + 1 if j + 1 < d else 0
        return aus
    l, r = seite(0), seite(breite)
    return ([t + nass * v for t, v in zip(trocken, l)], [t + nass * v for t, v in zip(trocken, r)])


def _fertig(trocken: list, laut: float, nass: float = 0.22, hoehen: float = 9000, ausklang: float = 0.12) -> tuple:
    """Höhen runden, Hall, sanft ausblenden (kein Abriss am Ende), auf Ziellautstärke bringen."""
    l, r = _hall(_tiefpass(trocken, hoehen), nass)
    n, aus = len(l), int(RATE * ausklang)
    for k in range(max(0, n - aus), n):
        g = 0.5 + 0.5 * math.cos(math.pi * (k - (n - aus)) / aus)
        l[k] *= g
        r[k] *= g
    spitze = max(1e-9, max(max(abs(v) for v in l), max(abs(v) for v in r)))
    return ([v / spitze * laut for v in l], [v / spitze * laut for v in r])


def _tropfen_samples() -> tuple:
    """Leise (1.1.15): ein natürlicher Wassertropfen – kurze Luftblasen-Resonanz, deren Ton schnell steigt
    (so klingt ein echter Tropfen), weich angehaucht, ohne harten Anschlag, dazu ein winziger Nachtropfen."""
    buf = _leer(0.6)

    def blase(beginn, f0, f1, dauer, laut, abkl):
        k0, n, phase = int(RATE * beginn), int(RATE * dauer), 0.0
        an = int(RATE * 0.004)
        for k in range(n):
            x = k / RATE
            f = f0 + (f1 - f0) * (1 - math.exp(-x * 38))
            phase += 2 * math.pi * f / RATE
            h = (0.5 - 0.5 * math.cos(math.pi * k / an)) if k < an else 1.0
            if k0 + k < len(buf):
                buf[k0 + k] += math.sin(phase) * h * math.exp(-x * abkl) * laut
    blase(0.0, 820, 1650, 0.14, 1.0, 30)                        # der Tropfen
    blase(0.085, 1450, 2350, 0.07, 0.22, 55)                    # leiser Nachtropfen
    return _fertig(buf, 0.17, nass=0.26, hoehen=4200, ausklang=0.2)


def _kristall_samples() -> tuple:
    """Markant: zwei klare Kristall-Glocken aufwärts (E6 -> B6), FM wie bei edlen Systemtönen, mit Raum."""
    buf = _leer(1.35)
    for beginn, f, laut in ((0.0, 1318.5, 0.8), (0.12, 1975.5, 1.0)):
        _fm(buf, beginn, f, 3.5, 1.6, 4.2, 9.0, laut)               # helle, glasige Glocke
        _ton(buf, beginn, f, [(1.0, 0.45, 3.4), (2.0, 0.12, 8.0)], laut, einsatz=0.003)   # klarer Grundton
    return _fertig(buf, 0.52, nass=0.26)


def _ruf_samples() -> tuple:
    """Helfer-Gesuch (Wunsch 20.12.): warmer Vibraphon-Ruf – zwei weiche Töne eine Quarte aufwärts (D5 -> G5) mit
    leisem Schweben, dazu ein dritter, leiserer Ton oben. Freundlich „da braucht wer Hilfe“, deutlich anders als
    Kristall (Erwähnung) und Tropfen (Nachricht)."""
    buf = _leer(1.6)
    vibra = [(1.0, 1.0, 2.6), (4.0, 0.10, 9.0), (10.0, 0.03, 22.0)]
    for beginn, f, laut in ((0.0, 587.33, 0.85), (0.16, 783.99, 1.0), (0.32, 1174.66, 0.35)):
        _ton(buf, beginn, f, vibra, laut, einsatz=0.006)
        _ton(buf, beginn, f * 1.004, [(1.0, 0.35, 2.6)], laut, einsatz=0.006)     # leises Schweben
    return _fertig(buf, 0.44, nass=0.30, hoehen=7000)


def _einladung_samples() -> tuple:
    """GTA-Einladung (Wunsch 02.01.): soll auch aus einem anderen Spiel heraus auffallen und klingt deshalb wie ein kurzes Klingeln –
    dreimal derselbe helle Aufgang (A5, E6, A6), nach einer Pause noch einmal. Keiner der anderen Töne wiederholt sich."""
    buf = _leer(2.3)
    marimba = [(1.0, 1.0, 6.5), (4.0, 0.22, 16.0), (9.9, 0.05, 30.0)]
    for runde, laut in ((0.0, 1.0), (0.62, 0.9)):
        for i, f in enumerate((880.0, 1318.51, 1760.0)):
            _ton(buf, runde + i * 0.11, f, marimba, laut * (0.8 + 0.1 * i), einsatz=0.003)
            _ton(buf, runde + i * 0.11, f / 2, [(1.0, 0.35, 5.0)], laut, einsatz=0.005)
    return _fertig(buf, 0.55, nass=0.22, hoehen=8000, ausklang=0.3)


def einladung() -> None:
    def los():
        try:
            import winsound
            winsound.PlaySound(_datei("sound-invite-1.wav", _einladung_samples), winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound Einladung", daemon=True).start()


def _commend_ok_samples() -> tuple:
    """Commend gesendet (Wunsch 20.12.): freudig, aber sanft – weiche Harfen-Töne steigen über einen Dur-Akkord
    (G-Dur bis zur Oktave), oben ein leiser, gläserner Schimmer. Weicher Einsatz, viel Raum, gerundete Höhen."""
    buf = _leer(2.2)
    harfe = [(1.0, 1.0, 3.2), (2.0, 0.28, 5.5), (3.0, 0.08, 9.0)]
    for i, f in enumerate((392.0, 493.88, 587.33, 783.99)):
        _ton(buf, i * 0.085, f, harfe, 0.62 + 0.08 * i, einsatz=0.012)
    _ton(buf, 0.34, 987.77, harfe, 0.55, einsatz=0.015)                  # Terz oben drauf: „schön gemacht“
    _fm(buf, 0.36, 1567.98, 2.0, 0.7, 3.0, 6.0, 0.22, einsatz=0.02)      # leiser Schimmer
    return _fertig(buf, 0.40, nass=0.32, hoehen=6500, ausklang=0.4)


def _beitritt_ok_samples() -> tuple:
    """1.1.31 (Wunsch 21.12.): Lobby beigetreten – weich und sanft statt Harfen-Lauf. Zwei warme, gedämpfte Töne
    (wie ein Filz-Klavier) eine Quinte aufwärts, langsamer Einsatz, kaum Obertöne, viel Raum, leise."""
    buf = _leer(2.4)
    filz = [(1.0, 1.0, 2.2), (2.0, 0.12, 4.5), (3.0, 0.03, 7.0)]
    _ton(buf, 0.0, 523.25, filz, 0.75, einsatz=0.035)                    # C5
    _ton(buf, 0.0, 261.63, [(1.0, 0.25, 2.0)], 0.75, einsatz=0.04)       # warmer Grund eine Oktave tiefer
    _ton(buf, 0.22, 783.99, filz, 0.62, einsatz=0.045)                   # G5 – „angekommen“
    _ton(buf, 0.22, 783.99 * 1.003, [(1.0, 0.25, 2.2)], 0.62, einsatz=0.045)   # leises Schweben
    return _fertig(buf, 0.11, nass=0.34, hoehen=3800, ausklang=0.5)   # 1.3.5: war 0.26, zu laut (25.12.)


def beitreten(ok: bool) -> None:
    """1.1.31: Rückmeldung nach „Crew-Lobby beitreten“: ok = weicher Zwei-Ton, sonst neutral wie beim Commenden."""
    def los():
        try:
            import winsound
            pfad = (_datei("sound-join-ok-2.wav", _beitritt_ok_samples) if ok
                    else _datei("sound-join-neutral-1.wav", lambda: tuple([v * 0.45 for v in k]
                                                                            for k in _commend_neutral_samples())))
            winsound.PlaySound(pfad, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound Beitreten", daemon=True).start()


def _commend_neutral_samples() -> tuple:
    """Commend nicht gesendet: neutral, nicht traurig – zwei gleich hohe, weiche Holz-Töne (wie ein „hm-hm“)."""
    buf = _leer(0.9)
    holz = [(1.0, 1.0, 14.0), (2.0, 0.15, 24.0), (3.98, 0.05, 40.0)]
    for beginn in (0.0, 0.16):
        _ton(buf, beginn, 523.25, holz, 0.9, einsatz=0.008)
        _ton(buf, beginn, 261.63, [(1.0, 0.3, 12.0)], 0.9, einsatz=0.01)  # warmer Körper eine Oktave tiefer
    return _fertig(buf, 0.30, nass=0.2, hoehen=5000)


def _datei(name: str, samples) -> str:
    """WAV einmal erzeugen und in Daten ablegen. samples() liefert eine Liste (mono) oder (links, rechts)."""
    pfad = paths.daten(name)
    if not os.path.exists(pfad):
        paths.daten_anlegen()
        daten = samples()
        kanaele = daten if isinstance(daten, tuple) else (daten,)
        with wave.open(pfad, "wb") as w:
            w.setnchannels(len(kanaele))
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(b"".join(struct.pack("<" + "h" * len(kanaele),
                                               *(int(max(-1.0, min(1.0, c[k])) * 32767) for c in kanaele))
                                   for k in range(len(kanaele[0]))))
    return pfad


# Auswahl (Wunsch 20.12.): Schlüssel -> (Name, Erzeuger). „plopp“ / „glocke“ bleiben die Standards (neu gemacht).
TOENE = {
    "plopp": ("Tropfen", _tropfen_samples),       # 1.1.21: nur noch die drei Standard-Töne, Rest = eigene Töne
    "glocke": ("Kristall", _kristall_samples),
    "ruf": ("Ruf", _ruf_samples),
}
TON_DATEI = {"plopp": "drop", "glocke": "bell", "ruf": "call"}
TON_STAND = 4                                     # Dateiname sound-<schlüssel>-<stand>.wav: hochzählen = neu erzeugen
STANDARD = {"neu": "plopp", "erwaehnt": "glocke", "gesuch": "ruf"}
EIGEN = "eigen"                                   # eigene Datei (data\\Sounds\\<art>.wav/.mp3)


EIGEN_ORDNER = "Sounds"
ART_ORDNER = {"neu": "Sounds/new", "erwaehnt": "Sounds/mention", "gesuch": "Sounds/request"}
EIGEN_ENDUNGEN = (".wav", ".mp3")
EIGEN_VOR = "eigen:"                              # 1.1.15: eigene Töne als Bibliothek, Schlüssel „eigen:<Datei>“
_mci_lock = threading.Lock()
_mci_nr = 0


def _eigen_ordner() -> str:
    return paths.daten(EIGEN_ORDNER)


def _art_ordner(art: str) -> str:
    return paths.darin(_eigen_ordner(), ART_ORDNER[art])


# 1.1.31 (Wunsch 21.12.): Jede Art (neu / erwähnt / gesuch) hat ihre EIGENEN Töne – data\\Sounds\\<art>\\…,
# Schlüssel „eigen:<art>/<Datei>“. Vorher lag alles gemeinsam in data\\Sounds und stand in allen drei Spalten.
_umgezogen = False


def _umziehen() -> None:
    """Einmalig: gemeinsame Töne in die Ordner der Spalten verschieben, die sie gewählt haben (keine gewählt: „neu“)."""
    global _umgezogen
    if _umgezogen:
        return
    _umgezogen = True
    import shutil
    try:
        namen = [n for n in os.listdir(_eigen_ordner()) if os.path.isfile(os.path.join(_eigen_ordner(), n))
                 and os.path.splitext(n)[1].lower() in EIGEN_ENDUNGEN]
    except OSError:
        return
    for n in namen:
        quelle = os.path.join(_eigen_ordner(), n)
        arten = [a for a in STANDARD if _roh(a) == EIGEN_VOR + n
                 or (_roh(a) == EIGEN and os.path.splitext(n)[0].lower() == a)]
        try:
            for a in arten or ["neu"]:
                os.makedirs(_art_ordner(a), exist_ok=True)
                shutil.copyfile(quelle, os.path.join(_art_ordner(a), n))
                if a in arten:
                    wahl_setzen(a, f"{EIGEN_VOR}{a}/{n}")
            os.remove(quelle)
        except OSError:
            pass


def eigene_toene(art: str = "neu") -> list:
    """Eigene Töne dieser Art aus data\\Sounds\\<art>: [(schlüssel, anzeigename)], nach Name sortiert."""
    _umziehen()
    try:
        ordner = _art_ordner(art)
        namen = [n for n in os.listdir(ordner) if os.path.splitext(n)[1].lower() in EIGEN_ENDUNGEN]
    except OSError:
        return []
    return [(f"{EIGEN_VOR}{art}/{n}", os.path.splitext(n)[0]) for n in sorted(namen, key=str.lower)]


def eigen_pfad(schluessel: str) -> str:
    if not schluessel.startswith(EIGEN_VOR):
        return ""
    art, _s, name = schluessel[len(EIGEN_VOR):].partition("/")
    if not name or art not in STANDARD:
        return ""
    p = os.path.join(_art_ordner(art), os.path.basename(name))
    return p if os.path.exists(p) else ""


def eigen_hinzufuegen(quelle: str, art: str) -> str:
    """Datei zu den eigenen Tönen dieser Art kopieren (Name bleibt, bei Gleichstand „(2)“ …) – liefert den Schlüssel."""
    import shutil
    _umziehen()
    if art not in STANDARD:
        raise ValueError(art)
    stamm, endung = os.path.splitext(os.path.basename(quelle))
    endung = endung.lower()
    if endung not in EIGEN_ENDUNGEN:
        raise ValueError(endung)
    ordner = _art_ordner(art)
    os.makedirs(ordner, exist_ok=True)
    name, i = stamm + endung, 2
    while os.path.exists(os.path.join(ordner, name)):
        name, i = f"{stamm} ({i}){endung}", i + 1
    shutil.copyfile(quelle, os.path.join(ordner, name))
    return f"{EIGEN_VOR}{art}/{name}"


def eigen_loeschen(schluessel: str) -> None:
    """Eigenen Ton aus der Bibliothek löschen; wer ihn gewählt hatte, bekommt wieder den Standard."""
    p = eigen_pfad(schluessel)
    if p:
        os.remove(p)
    for art in STANDARD:
        if _roh(art) == schluessel:
            wahl_setzen(art, STANDARD[art])


def _roh(art: str) -> str:
    from Lib import ini
    return ini.lesen(paths.daten("hub.ini"), "Crew", "Ton_" + art, STANDARD[art])


def wahl(art: str) -> str:
    _umziehen()
    w = _roh(art)
    if w == EIGEN:                                # alte Einzeldatei (bis 1.1.14): data\\Sounds\\<art>.wav/.mp3
        for e in EIGEN_ENDUNGEN:
            if os.path.exists(os.path.join(_eigen_ordner(), art + e)):
                w = EIGEN_VOR + art + e
                wahl_setzen(art, w)
                break
    if w.startswith(EIGEN_VOR):
        return w if eigen_pfad(w) else STANDARD[art]
    return w if w in TOENE else STANDARD[art]


def wahl_setzen(art: str, wert: str) -> None:
    from Lib import ini
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "Crew", "Ton_" + art, wert)
    if wert in TOENE:                             # 1.1.31: zuletzt gewählter Standard-Ton steht im Auswahlfeld
        ini.schreiben(paths.daten("hub.ini"), "Crew", "TonStandard_" + art, wert)


def standard_wahl(art: str) -> str:
    """1.1.31: welcher der Standard-Töne im Auswahlfeld der Spalte steht (der gewählte bzw. zuletzt gewählte)."""
    from Lib import ini
    w = wahl(art)
    if w in TOENE:
        return w
    w = ini.lesen(paths.daten("hub.ini"), "Crew", "TonStandard_" + art, STANDARD[art])
    return w if w in TOENE else STANDARD[art]


def stumm(art: str) -> bool:
    """1.1.15: „Kein Ton“ ist ein eigener Schalter je Art, kein Eintrag in der Liste (alte Wahl „aus“ zählt mit)."""
    from Lib import ini
    w = ini.lesen(paths.daten("hub.ini"), "Crew", "Stumm_" + art, "")
    return w == "1" if w else _roh(art) == "aus"


def stumm_setzen(art: str, wert: bool) -> None:
    from Lib import ini
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "Crew", "Stumm_" + art, "1" if wert else "0")


def lautstaerke(art: str) -> int:
    """Wunsch 21.12.: Lautstärke je Art (neu / erwaehnt / gesuch) in Prozent, 0–100."""
    from Lib import ini
    try:
        return max(0, min(100, int(ini.lesen(paths.daten("hub.ini"), "Crew", "Laut_" + art, "100"))))
    except ValueError:
        return 100


def lautstaerke_setzen(art: str, wert: int) -> None:
    from Lib import ini
    paths.daten_anlegen()
    ini.schreiben(paths.daten("hub.ini"), "Crew", "Laut_" + art, str(max(0, min(100, int(wert)))))


def _faktor(art: str) -> float:
    return (lautstaerke(art) / 100) ** 1.6 if art in STANDARD else 1.0     # leiser klingt gleichmäßiger so


_leiser = {}                                      # (Datei, Faktor) -> WAV-Bytes im Speicher


def _leiser_wav(pfad: str, f: float) -> bytes:
    """WAV mit kleinerer Lautstärke (Samples skaliert) – winsound kann selbst keine Lautstärke."""
    import array
    import io
    k = (pfad, round(f, 3))
    if k not in _leiser:
        with wave.open(pfad, "rb") as w:
            par = w.getparams()
            a = array.array("h", w.readframes(par.nframes))
        a = array.array("h", (int(v * f) for v in a))
        puffer = io.BytesIO()
        with wave.open(puffer, "wb") as w:
            w.setparams(par)
            w.writeframes(a.tobytes())
        if len(_leiser) > 40:
            _leiser.clear()
        _leiser[k] = puffer.getvalue()
    return _leiser[k]


DUMPF, DUMPF_LAUT, TON_MAX = 620.0, 0.6, 6.0           # Hz, ab da fallen die Höhen weg; Lautstärke danach; Länge in Sekunden
_dumpf = {}                                       # (Datei, Stand der Datei, Faktor) -> WAV-Bytes im Speicher


def _dumpf_wav(pfad: str, f: float) -> bytes:
    """1.8.7 (Wunsch 01.01.): derselbe Ton wie durch eine Wand – Höhen weg und leiser"""
    import io

    import numpy as np

    from Lib import audiofile
    k = (pfad, os.path.getmtime(pfad), round(f, 3))
    if k not in _dumpf:
        rate, x = audiofile.lesen(pfad, TON_MAX)
        n = len(x) + rate // 5                        # Platz zum Ausklingen
        freq = np.fft.rfftfreq(n, 1 / rate)[:, None]
        y = np.fft.irfft(np.fft.rfft(x, n, axis=0) / (1 + 1j * freq / DUMPF) ** 2, n, axis=0)
        y *= DUMPF_LAUT * f * np.abs(x).max() / max(1e-9, np.abs(y).max())
        puffer = io.BytesIO()
        with wave.open(puffer, "wb") as w:
            w.setnchannels(x.shape[1])
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((y * 32767).astype("<i2").tobytes())
        if len(_dumpf) > 20:
            _dumpf.clear()
        _dumpf[k] = puffer.getvalue()
    return _dumpf[k]


def _dumpf_spielen(pfad: str, f: float) -> bool:
    """False = Windows kann die Datei nicht lesen, dann eben nur leiser"""
    import winsound
    try:
        wav = _dumpf_wav(pfad, f)
    except (OSError, ValueError):
        return False
    winsound.PlaySound(wav, winsound.SND_MEMORY | winsound.SND_NODEFAULT)
    return True


def _mci_spielen(pfad: str, max_s: float = TON_MAX, laut: float = 1.0) -> None:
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
        if laut < 0.999:
            mci(f"setaudio {alias} volume to {int(1000 * laut)}", None, 0, None)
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


def spielen(schluessel: str, art: str = "", dumpf: bool = False) -> None:
    """Ton aus TOENE (oder EIGEN = eigene Datei für art) im Hintergrund abspielen. dumpf: gedämpft, der Chat ist zugeklappt."""
    def los():
        try:
            f = _faktor(art)
            if f <= 0.001:
                return
            if schluessel.startswith(EIGEN_VOR):
                pfad = eigen_pfad(schluessel)
                if pfad and not (dumpf and _dumpf_spielen(pfad, f)):
                    _mci_spielen(pfad, laut=f * DUMPF_LAUT if dumpf else f)
                return
            erzeuger = TOENE.get(schluessel, (None, None))[1]
            if erzeuger is None:
                return
            import winsound
            pfad = _datei(f"sound-{TON_DATEI[schluessel]}-{TON_STAND}.wav", erzeuger)
            if dumpf and _dumpf_spielen(pfad, f):
                return
            if f >= 0.999:
                winsound.PlaySound(pfad, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            else:
                winsound.PlaySound(_leiser_wav(pfad, f), winsound.SND_MEMORY | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound " + schluessel, daemon=True).start()


def chat_neu(dumpf: bool = False) -> None:
    if not stumm("neu"):
        spielen(wahl("neu"), "neu", dumpf)


def chat_erwaehnt(dumpf: bool = False) -> None:
    if not stumm("erwaehnt"):
        spielen(wahl("erwaehnt"), "erwaehnt", dumpf)


def chat_gesuch(dumpf: bool = False) -> None:
    """Wunsch 20.12.: jemand sucht Helfer (LF3 coke, need help selling …)."""
    if not stumm("gesuch"):
        spielen(wahl("gesuch"), "gesuch", dumpf)


def commend(ok: bool) -> None:
    """Rückmeldung nach dem Commenden (Wunsch 20.12.): ok = sanft-freudig, sonst neutral."""
    def los():
        try:
            import winsound
            pfad = (_datei("sound-commend-ok-1.wav", _commend_ok_samples) if ok
                    else _datei("sound-commend-neutral-1.wav", _commend_neutral_samples))
            winsound.PlaySound(pfad, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
        except Exception:
            pass
    threading.Thread(target=los, name="Sound Commend", daemon=True).start()


def geld() -> None:
    """Geld-Sound abspielen (im Hintergrund, blockiert nicht)."""
    def spielen():
        import winsound
        winsound.PlaySound(geld_datei(), winsound.SND_FILENAME)
    threading.Thread(target=spielen, name="Sound Geld", daemon=True).start()
