"""Texterkennung (OCR) – die in Windows eingebaute Windows.Media.Ocr, ohne Download.

Ein kleiner PowerShell-Helfer (Lib\\ocr.ps1) läuft unsichtbar im Hintergrund (kein Fenster, auch nicht
über GTA) und liest Bilder, die der Hub ihm als BMP gibt (das schreibt sich 15-mal schneller als PNG). Start einmal ~1 s, danach 4–25 ms
je Bild.

Wofür (Wunsch 12.12.): Cashflow-Safes. In der Vinewood-Club-App steht unter der Safe-Liste
„Dein Tresor (Schrotthandel) ist leer.“ – dann muss der Hub dort nicht Enter drücken und 7 s warten.
FindText ging dafür nicht (Menü halb durchsichtig, Größe je nach Auflösung); OCR liest den Text
unabhängig von Größe und Lage. Vorher wird nur die fast weiße Schrift behalten (Weißfilter), so stört
ein heller Hintergrund hinter dem abgedunkelten Feld kaum.
"""
import difflib
import json
import os
import queue
import re
import subprocess
import threading
import time

import cv2
import numpy as np

from . import paths
from .log import protokoll

SKRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ocr.ps1")
START_MAX = 30.0                 # s: so lange darf der Helfer zum Starten brauchen (01.01.: 10 s reichten nicht, GTA lud gerade bei 100 % Prozessor)
_proc = None
_antworten: "queue.Queue[str]" = queue.Queue()
_lock = threading.Lock()
_kaputt = ""                     # Grund, falls OCR gerade nicht geht
# 1.1.64: Ein einziger zu langsamer Start (22.12. 03:13) schaltete die Texterkennung bis zum Hub-Neustart ab – der
# Beitritt um 12:00 sah die Frage in GTA nicht. Jetzt nach NOCHMAL_NACH wieder versuchen; nur ohne Sprache nie.
NOCHMAL_NACH = 30.0              # s
HAENGT_AB = 3                    # so oft hintereinander keine Antwort -> Helfer neu starten
_kaputt_seit = 0.0
_stumm = 0
_nr = 0                          # Bilddatei im Wechsel: Windows hält die zuletzt gelesene manchmal noch kurz offen


def _lesen_thread(p, q) -> None:
    for zeile in p.stdout:
        q.put(zeile.rstrip("\r\n"))
    q.put("ENDE")


def _endgueltig() -> bool:
    return "OCR-Sprache" in _kaputt


def sprache_fehlt() -> bool:
    """Windows hat kein Sprachpaket zum Lesen – das installiert Lib\\ocrsetup.py."""
    return _endgueltig()


def bereit() -> bool:
    return bool(_proc and _proc.poll() is None and not _kaputt)


def grund() -> str:
    return _kaputt


def neu_versuchen() -> None:
    """Nach dem Installieren des Sprachpakets: alles wieder offen."""
    global _kaputt
    _kaputt = ""


def nochmal() -> None:
    """Nach einem Fehlstart sofort wieder versuchen (statt NOCHMAL_NACH abzuwarten) – vor dem Beitreten."""
    global _kaputt
    if _kaputt and not _endgueltig():
        _kaputt = ""


def starten() -> bool:
    """Helfer starten (falls noch nicht). False = OCR geht hier nicht (steht im Protokoll)."""
    global _proc, _kaputt, _kaputt_seit, _antworten, _stumm
    with _lock:
        if _proc and _proc.poll() is None:
            return True
        if _kaputt and (_endgueltig() or time.monotonic() - _kaputt_seit < NOCHMAL_NACH):
            return False
        try:
            _proc = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", SKRIPT],
                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
                encoding="utf-8", errors="replace", bufsize=1, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError as e:
            _kaputt, _kaputt_seit = f"PowerShell startet nicht ({e})", time.monotonic()
            protokoll("OCR: " + _kaputt)
            return False
        _antworten = queue.Queue()       # je Helfer eine eigene: das „ENDE“ des alten darf den neuen nicht stören
        threading.Thread(target=_lesen_thread, args=(_proc, _antworten), daemon=True).start()
        try:
            a = _antworten.get(timeout=START_MAX)
        except queue.Empty:
            a = f"FEHLER kein Start in {START_MAX:.0f} s"
        if a != "BEREIT":
            _kaputt, _kaputt_seit = a.removeprefix("FEHLER ").strip() or "unbekannt", time.monotonic()
            protokoll("OCR geht nicht: " + _kaputt)
            _stoppen()
            return False
        _kaputt, _stumm = "", 0
        protokoll("OCR bereit (Windows-Texterkennung)")
        return True


def geht() -> bool:
    """False, wenn die Texterkennung gerade nicht geht (der Hub versucht es später wieder)."""
    return not _kaputt


def _stoppen() -> None:
    global _proc
    p, _proc = _proc, None
    if not p:
        return
    try:
        p.stdin.write("ENDE\n")
        p.stdin.flush()
        p.wait(1.5)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        p.kill()


def stoppen() -> None:
    with _lock:
        _stoppen()


def zeilen(bild: np.ndarray, timeout: float = 3.0):
    """Textzeilen mit Lage: -> [(Text, x, y, b, h), …] in Bildpixeln oder None, wenn es nicht ging."""
    a = text(bild, timeout, mit_lage=True)
    if a is None:
        return None
    try:
        d = json.loads(a) if a.strip() else []
    except ValueError:
        return None
    if isinstance(d, dict):
        d = [d]
    return [(z.get("t", ""), *z.get("r", [0, 0, 0, 0])) for z in d if isinstance(z, dict)]


def text(bild: np.ndarray, timeout: float = 2.0, mit_lage: bool = False):
    """Text in einem Bild (BGR/BGRA/Grau). -> str (Zeilen mit " | ") oder None, wenn es nicht ging.
    mit_lage: Antwort ist JSON mit Zeilen + Rechtecken (siehe zeilen())."""
    if not starten():
        return None
    global _nr, _stumm
    with _lock:
        if not _proc or _proc.poll() is not None:
            return None
        try:
            paths.daten_anlegen()
            for _ in range(4):
                _nr = (_nr + 1) % 4
                datei = os.path.normpath(paths.daten(f"ocr-{_nr}.bmp"))    # Windows-OCR mag keine „/“ im Pfad
                if cv2.imwrite(datei, bild):
                    break
            else:
                return None
            while not _antworten.empty():
                _antworten.get_nowait()
            _proc.stdin.write(("POS " if mit_lage else "") + datei + "\n")
            _proc.stdin.flush()
            a = _antworten.get(timeout=timeout)
            _stumm = 0
        except queue.Empty:
            _stumm += 1
            if _stumm >= HAENGT_AB:              # hängt -> weg damit, das nächste Lesen startet ihn neu
                protokoll("OCR antwortet nicht – Helfer wird neu gestartet")
                _stumm = 0
                _stoppen()
            return None
        except (OSError, ValueError):
            return None
    return a[3:] if a.startswith("OK ") else None


# ------------------------------------------------------------------------------
# Safes der Vinewood-Club-App
# ------------------------------------------------------------------------------

def menue_ausschnitt(bgra: np.ndarray) -> np.ndarray:
    """Linke obere Ecke des GTA-Bilds, in der das Handy-/App-Menü steht (mit Reserve)."""
    h, w = bgra.shape[:2]
    return bgra[: int(h * 0.62), : int(w * 0.42)]


def markierung(bgra):
    """Höhe (Anteil am Bild) der markierten Menüzeile – der helle Balken links oben – oder None.
    Nur Pixel, keine Texterkennung (1–3 ms): damit sieht der Cashflow, ob Runter angekommen ist."""
    if bgra is None or getattr(bgra, "ndim", 0) != 3:
        return None
    h = bgra.shape[0]
    c = menue_ausschnitt(bgra)
    x0, x1 = int(0.012 * h), int(0.20 * h)
    if x1 <= x0 or c.shape[1] < x1:
        return None
    # Median statt Mittelwert (24.12.): die dunkle Schrift im Balken drückte den Mittelwert knapp unter die Grenze
    p = np.median(c[:, x0:x1, :3].min(axis=2), axis=1)
    ys = np.where(p > 140)[0]
    if len(ys) < 0.015 * h:
        return None
    baender, a, e = [], ys[0], ys[0]
    for y in ys[1:]:
        if y - e > 2:
            baender.append((a, e))
            a = y
        e = y
    baender.append((a, e))
    # Eine Zeile ist 0,035 hoch – höhere helle Flächen sind Spielbild (Schnee am Tag, 24.12.)
    baender = [x for x in baender if 0.015 * h <= x[1] - x[0] <= 0.05 * h]
    if not baender:
        return None
    best = max(baender, key=lambda x: x[1] - x[0])
    return (best[0] + best[1]) / 2 / h


def vorbereiten(bgra: np.ndarray) -> list:
    """Bilder für die OCR: 1. nur die fast weiße Schrift (schwarz auf weiß), 2. das Bild selbst.
    Kleine Fenster (z. B. 1024×768) werden vergrößert – die OCR liest Schrift ab ~20 px Höhe sicher."""
    bgr = bgra[:, :, :3] if bgra.ndim == 3 and bgra.shape[2] == 4 else bgra
    h = bgr.shape[0]
    if h < 700:                                # Ausschnitt aus einem kleinen Fenster
        f = 1400 / max(1, h) * 0.62
        bgr = cv2.resize(bgr, None, fx=f, fy=f, interpolation=cv2.INTER_CUBIC)
    weiss = (bgr.min(axis=2) > 200).astype(np.uint8)
    return [np.ascontiguousarray(255 - weiss * 255), np.ascontiguousarray(bgr)]


# „)“ liest die Texterkennung manchmal als „Y“ („(Hands-On-WaschanlageYist“, live 13.12.) – dann endet der Name vor „ist“
_TRESOR = re.compile(r"tresor\s*\(\s*([^()|]{3,40}?)\s*(?:\)|(?=[YÄ]?\s*ist\b))(.{0,25})", re.IGNORECASE)
_LEER = re.compile(r"\b[lI1|i]ee?r\b", re.IGNORECASE)
_VOLL = re.compile(r"aus\s*deinem\s*tresor|\bhole\s*[0-9.,]+\s*\$", re.IGNORECASE)   # „Hole 21000 $ aus deinem Tresor (…) ab.“


# 1.4.10 (Wunsch 27.12.: „auch ein Engländer soll es verwenden können“) – englisches GTA, Wortlaut wie im Spiel:
# „Claim $35720 from your Garment Factory safe.“ / „Your Bail Office safe is empty.“ („your“ kommt verlesen oder klebt an „from“)
_SAFE_EN = re.compile(r"(?:\bfrom\s*\S{2,6}|\byour)\s+([A-Za-z][A-Za-z'’\- ]{2,40}?)\s*safe\b(.{0,25})", re.IGNORECASE)
_LEER_EN = re.compile(r"\bsafe\s*(?:is|ls|1s)\s*empt", re.IGNORECASE)
_VOLL_EN = re.compile(r"\bclaim\s*[$S]?\s*[0-9][0-9.,]*\s*\$?\s*from", re.IGNORECASE)


def _leer_nach_tresor(flach: str) -> bool:
    """„leer“ irgendwo kurz nach „Tresor“ – auch wenn Klammer oder Name schief gelesen sind."""
    if _LEER_EN.search(flach):
        return True
    j = flach.lower().find("tresor")
    return j >= 0 and bool(_LEER.search(flach[j:j + 80]))


def tresor_lesen(t: str):
    """OCR-Text -> (Safe-Name, leer?) oder None, wenn keine Tresor-Zeile drinsteht."""
    if not t:
        return None
    flach = re.sub(r"\s*\|\s*", " ", t)        # „… ist | leer.“ über zwei Zeilen
    m = _TRESOR.search(flach) or _SAFE_EN.search(flach)
    if not m:
        return None
    rest = m.group(2)
    return m.group(1).strip(), bool(_LEER.search(rest)) or _leer_nach_tresor(flach)


def safe_status(bgra: np.ndarray):
    """Nach dem Enter auf einem Safe: True = jetzt leer („Dein Tresor (…) ist leer.“), False = sicher noch voll
    („Hole … aus deinem Tresor (…) ab.“), None = unsicher. Nur ein gelesenes „Hole … ab“ zählt als voll –
    13.12.: „leer“ steht bei langen Namen in der 2. Zeile, die die Texterkennung gern übersieht; „Name ohne leer“
    galt vorher als voll und der Hub drückte auf einem leeren Safe nochmal Enter."""
    global letzter_text
    texte, voll = [], False
    for b in vorbereiten(menue_ausschnitt(bgra)):
        t = text(b) or ""
        texte.append(t)
        flach = re.sub(r"\s*\|\s*", " ", t)
        if _VOLL.search(flach) or _VOLL_EN.search(flach):
            voll = True
        elif _leer_nach_tresor(flach):
            return True
    letzter_text = " // ".join(texte)
    return False if voll else None


def safe_ergebnis(bgra: np.ndarray):
    """Wunsch 20.12.: wie safe_status, aber MIT Namen -> (Name, leer?, sicher voll?) oder None.
    Damit wartet der Cashflow nach dem Einsammeln, bis „(Nachtclub) ist leer“ für genau diesen Safe dasteht."""
    global letzter_text
    texte, erstes = [], None
    for b in vorbereiten(menue_ausschnitt(bgra)):
        t = text(b) or ""
        texte.append(t)
        e = tresor_lesen(t)
        if not e:
            continue
        flach = re.sub(r"\s*\|\s*", " ", t)
        voll = bool(_VOLL.search(flach) or _VOLL_EN.search(flach))
        if e[1] and not voll:
            return e[0], True, False
        erstes = erstes or (e[0], False, voll)
    letzter_text = " // ".join(texte)
    return erstes


_BESCHAEFTIGT = re.compile(r"erledigt\s*gerade|gerade\s*einen\s*job", re.IGNORECASE)
_FREI = re.compile(r"schicke\s*deinen|auf\s*einen\s*job", re.IGNORECASE)


def personal_lesen(t: str):
    """OCR-Text der Personal-Liste -> True = Mitarbeiter ist schon auf einem Job („… erledigt gerade einen Job.“),
    False = frei („Schicke deinen … auf einen Job.“), None = nichts davon gelesen."""
    if not t:
        return None
    flach = re.sub(r"\s*\|\s*", " ", t)
    if re.search(r"staff\s*mem", flach, re.IGNORECASE):     # „Send your Hangar staff member out on a job.“ / „Your Hangar staff
        if re.search(r"\bsend\s*y", flach, re.IGNORECASE):  # member is currently out on a job.“ – „out on a job“ steht in beiden
            return False
        return True if re.search(r"current[l1i]y\s*(?:out|busy)", flach, re.IGNORECASE) else None
    if "mitarbeiter" not in flach.lower():
        return None
    if _BESCHAEFTIGT.search(flach):
        return True
    if _FREI.search(flach):
        return False
    return None


# Ganzer Teil erledigt (Screenshots 13.12.) – steht in der App unter dem markierten Eintrag, bevor man hineingeht:
# „Personal verwalten“ ausgegraut + „Alle deine Mitarbeiter sind gerade beschäftigt.“ („Alle“ kommt als „Alie“ an),
# „Einkünfte aus Unternehmen abholen“ ausgegraut + „Keine Einkünfte abzuholen.“
_ALLE_BESCHAEFTIGT = re.compile(r"mitarbeiter\s*sind\s*gerade|all\s*(?:of\s*)?your\s*staff\s*members?\s*are\s*current", re.IGNORECASE)
_KEINE_EINKUENFTE = re.compile(r"keine\s*eink[üu]nfte|no\s*earnings\s*to\s*c[l1i]aim", re.IGNORECASE)


def _menue_hat(bgra: np.ndarray, muster) -> bool:
    global letzter_text
    texte = []
    for b in vorbereiten(menue_ausschnitt(bgra)):
        t = text(b) or ""
        texte.append(t)
        if muster.search(re.sub(r"\s*\|\s*", " ", t)):
            return True
    letzter_text = " // ".join(texte)
    return False


def alle_beschaeftigt(bgra: np.ndarray) -> bool:
    """True = „Alle deine Mitarbeiter sind gerade beschäftigt.“ (nichts zu bestellen)."""
    return _menue_hat(bgra, _ALLE_BESCHAEFTIGT)


def keine_einkuenfte(bgra: np.ndarray) -> bool:
    """True = „Keine Einkünfte abzuholen.“ (alle Safes leer)."""
    return _menue_hat(bgra, _KEINE_EINKUENFTE)


def personal(bgra: np.ndarray):
    """GTA-Bild (Personal-Liste der Vinewood-Club-App) -> True beschäftigt / False frei / None unsicher."""
    global letzter_text
    texte = []
    for b in vorbereiten(menue_ausschnitt(bgra)):
        t = text(b)
        texte.append(t or "")
        e = personal_lesen(t)
        if e is not None:
            return e
    letzter_text = " // ".join(texte)
    return None


def gleicher_name(a: str, b: str) -> bool:
    """Lesefehler verzeihen (z. B. „WaschanIage“ statt „Waschanlage“)."""
    def n(s):
        return re.sub(r"[^a-zäöüß]", "", s.lower().replace("i", "l"))
    return difflib.SequenceMatcher(None, n(a), n(b)).ratio() >= 0.8


letzter_text = ""                # zuletzt gelesen (fürs Protokoll, wenn nichts erkannt wurde)


def safe(bgra: np.ndarray):
    """GTA-Bild -> (Safe-Name, leer?) oder None. Weißfilter zuerst, sonst das Bild selbst
    (im kleinen Fenster liest das Bild selbst oft besser – die dünne Schrift ist dort nicht mehr reinweiß)."""
    global letzter_text
    texte, erstes = [], None
    for b in vorbereiten(menue_ausschnitt(bgra)):
        t = text(b)
        texte.append(t or "")
        e = tresor_lesen(t)
        if e and e[1]:
            return e                  # „leer“ gelesen
        erstes = erstes or e          # Name ohne „leer“: das andere Bild auch noch lesen (kurze 2. Zeile fehlt oft)
    letzter_text = " // ".join(texte)
    return erstes
