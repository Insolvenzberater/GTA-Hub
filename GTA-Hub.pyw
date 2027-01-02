"""GTA HUB – deine GTA-Skripte in einem Fenster (Python-Fassung)

  Cashflow        – Crew losschicken & Safes abräumen, Anti-AFK, per virtuellem Controller
                    im Hintergrund, startet GTA bei Bedarf selbst
  Arena-Grind     – Arena War (läuft jetzt im Hub mit), gespeicherte Spieler verwalten
  Makros          – F1 Snacks, F2 Panzerung, F3 Auto einlagern, F4 alle Türen öffnen, F5/F6 Sparrow (Alt+F4 bleibt frei)
  Einstellungen   – deine GTA-settings.xml, sicher im Hub gespeichert

Einrichten: Setup.cmd (Doppelklick) – legt .venv, Verknüpfungen und auf Wunsch den Autostart an
Start:     GTA Hub.lnk (oder: .venv\\Scripts\\pythonw.exe GTA-Hub.pyw)
Autostart: mit /hintergrund -> startet unsichtbar, nur Tray-Symbol.
Das X schließt das Fenster nur – der Hub läuft im Tray weiter (Beenden: Rechtsklick).
Umschalt+F11: Hub öffnen bzw. wieder weg und zurück zu GTA.
Umschalt+F12: Hub neu starten (lädt geänderten Code, nicht während Cashflow/GTA-Start/Makro/Arena).
F7 / F10 / F11 (nur in GTA): Chat-Overlay ein/aus / Crew-Lobby beitreten / Crew commenden.
Protokoll: data\\hub-log.txt
"""
import ctypes
import os
import shutil
import subprocess
import sys
import time
import threading

HIER = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HIER)
os.chdir(HIER)

ARGS = [a for a in sys.argv[1:]]
VERSTECKT = any(a.lower() in ("/hintergrund", "/background") for a in ARGS)
SERVER = "GTA-Hub-Python"
ALT_HUB_TITEL = ("\\GTA-Hub.ahk", "\\GTA-Hub.exe")       # egal, in welchem Ordner er liegt


def admin_sicherstellen() -> None:
    """BlockInput braucht Adminrechte -> sonst als Admin neu starten (Argumente bleiben)."""
    if ctypes.windll.shell32.IsUserAnAdmin():
        return
    exe = sys.executable
    if exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    args = subprocess.list2cmdline([os.path.abspath(__file__)] + ARGS)
    ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, args, HIER, 1)
    sys.exit(0)


def alter_ahk_hub() -> bool:
    """Läuft noch der alte AutoHotkey-Hub? Beide zugleich würden sich die Tasten und GTA teilen."""
    from Lib import winapi
    for hwnd in winapi.fenster_liste(nur_sichtbare=False):
        if winapi.fenster_klasse(hwnd) == "AutoHotkey":
            titel = winapi.fenster_titel(hwnd).lower()
            if any(t.lower() in titel for t in ALT_HUB_TITEL):
                return True
    return False


def erster_start() -> bool:
    """Gab es den Hub hier noch nie? Das Setup legt die hub.ini schon mit der Sprache an, deshalb zählt, ob sonst noch
    etwas drinsteht – nicht, ob es die Datei gibt."""
    from Lib import ini, paths
    h = paths.daten("hub.ini")
    return not any(set(ini.abschnitt_lesen(h, a)) - ({"Sprache"} if a == "Hub" else set()) for a in ini.abschnitte(h))


def sicherung_anbieten(app) -> None:
    """Wunsch 19.12.: Erster Start ohne Daten (z. B. nach Windows neu): Cloud-Sicherung suchen und anbieten."""
    from Lib import backup
    if not erster_start():
        return
    try:
        quelle = backup.finden()
    except Exception:
        quelle = ""
    if not quelle:
        return
    from Lib import language
    from Lib.ui import palette_dunkel, sicherung_frage
    palette_dunkel(app)
    von = sicherung_frage(None, quelle, language.ue("Sicherung deiner Hub-Daten gefunden:\n\n{1}\n\nJetzt zurückholen "
                                          "(Konten, Einstellungen, Timings, Kanäle …)?", quelle))
    if von:
        backup.wiederherstellen(quelle, von if von != quelle else "")


def standards_festschreiben(neu: bool) -> None:
    """Wunsch 19.12.: Alles, was sichtbar am PC oder in GTA von selbst etwas tut, ist für neue Nutzer aus
    (anhaken = an, die Wahl wird gespeichert). Bestehende Hubs behalten, was bisher galt: dort werden die alten
    Vorgaben einmal fest eingetragen, bevor die neuen (aus) greifen."""
    from Lib import ini, paths
    h = paths.daten("hub.ini")
    if ini.lesen(h, "Hub", "Standards", "") == "2":
        return
    if not neu:                                    # bestehender Hub: bisherige Vorgaben (an) festhalten
        for abschnitt, schluessel in (("Cashflow", "FensterAFK"), ("Nacht", "Luefter"), ("Nacht", "Licht"),
                                      ("Makros", "An")):
            if ini.lesen(h, abschnitt, schluessel, "") == "":
                ini.schreiben(h, abschnitt, schluessel, "1")
    paths.daten_anlegen()
    ini.schreiben(h, "Hub", "Standards", "2")


def daten_uebernehmen() -> None:
    """Einmalig: deine Daten aus dem alten Hub (Daten\\) übernehmen – nur, was es hier noch nicht gibt."""
    from Lib import ini, paths
    alt = os.path.join(paths.ALT_HUB, "Daten")
    ziel_ini = paths.daten("hub.ini")
    if not os.path.isdir(alt) or ini.lesen(ziel_ini, "Hub", "Importiert", "") == "1":
        return
    paths.daten_anlegen()
    kopiert = []
    for name in sorted(os.listdir(alt)):
        q = os.path.join(alt, name)
        if not os.path.isfile(q):
            continue
        l = name.lower()
        if not (l.endswith(".ini") or l in ("gta-einstellungen.xml", "gta-settings-zurueckschreiben.txt",
                                            "gta-stumm.txt")):
            continue
        z = paths.daten(paths.neuer_name(next((a for a in paths.UMBENANNT if a.lower() == l), name)))
        if not os.path.exists(z):
            shutil.copy2(q, z)
            kopiert.append(name)
    ini.schreiben(ziel_ini, "Hub", "Importiert", "1")
    from Lib.log import protokoll
    protokoll("Daten aus dem alten Hub übernommen: " + (", ".join(kopiert) or "nichts"))


def fehler_protokollieren() -> None:
    """pythonw hat keine Konsole -> unerwartete Fehler ins Protokoll statt ins Nichts."""
    import threading
    import traceback
    from Lib.log import protokoll

    def haken(typ, wert, tb):
        text = "".join(traceback.format_exception(typ, wert, tb)).strip()
        protokoll("Fehler: " + " | ".join(text.splitlines()))
    sys.excepthook = haken
    threading.excepthook = lambda a: haken(a.exc_type, a.exc_value, a.exc_traceback)
    # 1.1.69: Harte Abstürze (Zugriffsfehler) kommen an keinem except vorbei – Python schreibt dann selbst die Stelle auf
    try:
        import faulthandler
        from Lib import paths
        p = paths.daten("crash.txt")
        if os.path.exists(p) and os.path.getsize(p):
            os.replace(p, paths.daten("crash.old.txt"))
        faulthandler._hub_datei = open(p, "w", encoding="utf-8")         # muss offen bleiben
        faulthandler.enable(faulthandler._hub_datei)
    except Exception as e:
        protokoll(f"Absturz-Aufzeichnung geht nicht: {e!r}")


def pakete_da() -> bool:
    """Wunsch 14.12.: Wer GTA-Hub.pyw direkt doppelklickt (falsches Python, Pakete fehlen), sah bisher gar nichts.
    Jetzt kommt ein Hinweis auf Setup.cmd bzw. die Verknüpfung „GTA Hub“."""
    try:
        import PySide6.QtWidgets, numpy, cv2, psutil, pycaw, comtypes   # noqa: F401
        return True
    except ImportError as ex:
        de = (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x07
        text = ("GTA Hub ist noch nicht eingerichtet (es fehlt: {0}).\n\nDoppelklick auf Setup.cmd im Hub-Ordner – danach "
                "startest du den Hub über die Verknüpfung „GTA Hub“ (Startmenü/Desktop)." if de else
                "GTA Hub isn't set up yet (missing: {0}).\n\nDouble-click Setup.cmd in the hub folder – then start the hub "
                "from the “GTA Hub” shortcut (Start menu/desktop).").format(ex.name or ex)
        ctypes.windll.user32.MessageBoxW(None, text, "GTA Hub", 0x40)
        return False


def andere_abloesen() -> tuple:
    """Nur eine Instanz: Die laufende gibt ab, wenn sie gerade nichts tut. -> (weitermachen, war ihr Fenster vorne)"""
    from PySide6.QtNetwork import QLocalSocket
    s = QLocalSocket()
    s.connectToServer(SERVER)
    if not s.waitForConnected(500):
        return True, False
    s.write(b"uebernehmen still" if VERSTECKT else b"uebernehmen")
    s.flush()
    antwort = bytes(s.readAll()) if s.waitForReadyRead(3000) else b""
    s.disconnectFromServer()
    if not antwort.startswith(b"ok"):
        return False, False                              # alte Instanz läuft weiter (zeigt sich)
    vorne = False
    try:
        alt_pid = int(antwort.split()[1])
        vorne = b"vorne" in antwort
        import psutil
        p = psutil.Process(alt_pid)
        try:
            p.wait(3)
        except psutil.TimeoutExpired:
            p.kill()                                     # hängt -> hart beenden
    except Exception:
        pass
    return True, vorne


def alten_hub_melden(app) -> None:
    from Lib.ui import hinweis, palette_dunkel
    palette_dunkel(app)
    hinweis(None, "GTA Hub", "Der alte GTA Hub (AutoHotkey) läuft noch.\nErst den beenden (Tray-Symbol -> "
                             "Rechtsklick -> Beenden), dann diesen starten.\n\n"
                             "The old GTA Hub (AutoHotkey) is still running.\nClose it first, then start this one.",
            warnung=True)


def altlasten_zurueckstellen() -> None:
    """War der Hub mitten in einem Skript weg (Absturz, Stromausfall), steht noch etwas um: alles zurück, bevor es losgeht."""
    from Lib import controller, hidhide, padbridge, paths, steamhold
    from Module import antisave, arenagrind, cashflow, gtasettings, gtastart, nightmode
    if not os.path.exists(paths.DLL):            # ohne DLL bleibt nur der Tastatur-Weg (GTA vorne, Eingaben gesperrt)
        cashflow.modus = "tastatur"
    nightmode.aus_im_hintergrund()               # Lüfter/Licht zurück
    if controller.gemerkt():                     # hatte Controller abgeschaltet -> wieder an
        controller.einschalten("Hub-Start")
    if padbridge.laeuft():                       # Neustart: der Controller vom Hub steckt noch in GTA
        hidhide.weiter()
    else:
        hidhide.aufraeumen()                     # … und mit eingestecktem Controller -> nichts bleibt versteckt
    steamhold.aufraeumen(steamhold.steam_da())   # Steam zurückstellen
    antisave.reste_weg()                         # Firewall-Regel vom letzten Mal -> weg (sonst speichert GTA nie)
    gtastart.nach_gta_ende()                     # offenes Zurückschreiben erledigen, falls GTA schon zu ist
    gtasettings.sicherstellen()                  # deine GTA-Einstellungen im Hub (data\gta-graphics.xml)
    arenagrind.form_laden()


def neu_starten(versteckt: bool) -> str:
    """Umschalt+F12: Code prüfen, dann neue Instanz starten – die bittet uns ums Abgeben."""
    fehler = code_pruefen()
    if fehler:
        return fehler
    args = [sys.executable, os.path.abspath(__file__)] + (["/hintergrund"] if versteckt else [])
    subprocess.Popen(args, cwd=HIER, creationflags=0x00000008)          # DETACHED_PROCESS
    return ""


def verknuepfung_pflegen() -> None:
    """Wunsch 15.12.: Startmenü-Verknüpfung zeigt auf diesen Hub, mit Logo + Kennung (sonst weißes Blatt in der Taskleiste)."""
    from Lib.log import protokoll
    try:
        from Lib import shortcut
        was = shortcut.pflegen()
        if was:
            protokoll("Startmenü-Verknüpfung „GTA Hub“ " + was)
    except Exception as ex:
        protokoll(f"Startmenü-Verknüpfung: {ex!r}")


def server_starten(hub):
    """Hört auf eine neue Instanz, die uns ablösen will."""
    from PySide6.QtNetwork import QLocalServer
    from Lib import language, winapi
    from Module import antisave, arenagrind, cashflow, gtasettings, gtastart, macros
    server = QLocalServer()
    QLocalServer.removeServer(SERVER)
    server.listen(SERVER)

    def abgeben(c, text: str) -> None:
        if (cashflow.aktiv() or gtastart.laeuft or macros.laeuft or arenagrind.laeuft()
                or cashflow.hochfahren or gtasettings.geaendert or antisave.aktiv()):
            c.write(b"bleibe")
            c.flush()
            if "still" not in text and not winapi.gta_aktiv():
                hub.zeigen()
                hub.info(language.ue("Der Hub läuft schon – nichts wurde unterbrochen"), 3000)
            return
        # 1.2.1: War das Hub-Fenster eben noch vorne, darf das neue auch dorthin – sonst nie vor ein laufendes Spiel
        vorne = winapi.ist_aktiv(int(hub.fenster.winId()))
        c.write(f"ok {os.getpid()}{' vorne' if vorne else ''}".encode())
        c.flush()
        c.waitForBytesWritten(1000)
        hub.schliessen("neue Instanz")

    def anfrage() -> None:
        c = server.nextPendingConnection()
        if not c:
            return
        erledigt = []

        def einmal():
            if not erledigt and c.bytesAvailable():
                erledigt.append(1)
                abgeben(c, bytes(c.readAll()).decode("utf-8", "replace"))
        c.readyRead.connect(einmal)
        einmal()                                         # Daten evtl. schon da
    server.newConnection.connect(anfrage)
    return server


def tasten_anmelden(hub) -> None:
    """Alle Kürzel. Auf welcher Taste sie liegen, steht in Lib/hubkeys.py und lässt sich im Hotkeys-Tab ändern. gta=True
    (1.1.35): prüft der Eingabe-Helfer sofort selbst (GTA vorne?) – sonst bleiben die Tasten für andere Programme frei."""
    from Lib import gta, hotkeys, hubkeys, unlock
    from Module import antisave, macros, teleport, webmap
    k, bote = hotkeys.kuerzel, hub.bote

    def f9() -> None:
        """Anti-Save an; ist es an und GTA läuft: erst fragen, ob GTA zu soll (Hub, Oberflächen-Thread)."""
        if antisave.aktiv() and gta.gta_da():
            bote.antisave_frage.emit()
        else:
            antisave.umschalten()
    for id_ in hubkeys.MENUE_MAKROS:
        k.hub(id_, lambda i=id_: macros.makro(i), macros.bereit_still, melden=macros.bereit)
    k.hub("m3", lambda: macros.makro("m3"), lambda: macros.aktiv and macros.m3_bereit(), gta=True)   # wenn er auf einer Taste liegt
    k.maus_m3(lambda: macros.makro("m3"), macros.m3_gehoert_uns, macros.m3_bereit)   # Maustaste 4 = Instant Stop (Wunsch 20.12.: war M3)
    macros.pad_starten()                                   # Controller: Home-Taste = Instant Stop (Wunsch 20.12.)
    k.hub("panik", gta.sofort_zu, gta=True)                # GTA sofort schließen (Wunsch 02.01.)
    k.hub("zeigen", bote.umschalten.emit)
    k.hub("neustart", bote.neu_laden.emit)
    k.hub("antisave", f9, antisave.aktiv)                  # 1.1.0: F9 nur noch zum Ausschalten, an über „Skripte“
    k.hub("chat", bote.chat_eingabe.emit, teleport.t_menue, gta=True)    # T = schreiben, Teleporter, Karte
    k.hub("overlay", bote.overlay_taste.emit, gta=True)                  # F7 = Chat-Overlay ein/aus
    k.hub("beitreten", bote.beitreten_taste.emit, gta=True)              # F10 = beitreten (1.1.36: ohne Link -> Hinweis über GTA)
    k.hub("commend", bote.commend_taste.emit, gta=True)                  # F11 = Crew commenden
    k.hub("cashflow", bote.cashflow_taste.emit, unlock.an, gta=True)     # F8 = Cashflow einmal einsammeln (Wunsch 20.12.)
    k.hub("jobwarp", bote.jobwarp_taste.emit, unlock.an, gta=True)       # Ende = Job-Warp
    k.umlegen()
    macros.eigene_anmelden()                               # 1.5.0: selbst gebaute Makros
    k.maus_rad(bote.chat_rad.emit)                         # Mausrad, solange die T-Eingabe offen ist
    hub.chat_eingabe.rad = k.rad_setzen
    k.rad_frei = webmap.unter_maus                         # Maus über der Karte (T): Rad geht an die Karte
    k.starten()


class Takte:
    """Was der Hub regelmäßig tut (wie im alten Hub)."""

    def __init__(self):
        from Lib import hotkeys
        self.k = hotkeys.kuerzel
        self.war_aktiv = self.wach = False
        self.gesperrt_seit = 0                   # Sekunden (Takte à 1 s) seit Beginn der Sperre

    @staticmethod
    def alle_5s() -> None:
        from Lib import gta, steamhold, winapi
        from Module import accounts, antisave, cashflow, gtasettings, gtastart, gtawindow
        gtastart.nach_gta_ende()                 # nach GTA-Ende: Einstellungen zurück,
        gtasettings.pause_aus()                  # Pause aus,
        gtawindow.aufraeumen()                   # AFK-Fenster 1024x768 nach GTA-Ende nicht stehen lassen,
        cashflow.pad_takt()                      # Controller vom Hub: rein, durchreichen, raus
        steamhold.echt_takt(gta.gta_laeuft(), winapi.gta_aktiv())    # dein Controller bleibt bei GTA
        antisave.pruefen()                       # Anti-Save: GTA zu -> aus, lange an -> erinnern
        accounts.pruefen()                       # Konten: Profilordner lernen / Hauptkonto-Einstellungen klonen

    def wache(self) -> None:
        """Hook neu einhängen, wenn GTA aktiv wird – und PC wach halten, solange ein Skript läuft."""
        from Lib import winapi
        from Lib.log import protokoll
        from Module import arenawar, cashflow
        self._hook_wache()
        # Gesperrt: alle 5 s neu einhängen. Windows hängt einen Low-Level-Hook still aus, wenn er
        # einmal zu langsam antwortet (MS-Doku LowLevelKeyboardProc) – dann wäre die Sperre offen.
        self.gesperrt_seit = self.gesperrt_seit + 1 if self.k.gesperrt else 0
        if self.gesperrt_seit and self.gesperrt_seit % 5 == 0:
            self.k.neu_einhaengen()
        cashflow.pad_durch()
        soll = cashflow.aktiv() or arenawar.laeuft()
        if soll != self.wach:
            self.wach = soll
            winapi.wach_halten(soll)
            protokoll("PC bleibt wach (Skript läuft)" if soll else "PC darf wieder schlafen")

    def _hook_wache(self) -> None:
        """Makro-Tasten auch dann, wenn GTA nach dem Hub startet (GTAs Hook kommt sonst zuerst dran)."""
        from Lib import winapi
        from Lib.log import protokoll
        from Module import macros
        aktiv = winapi.gta_aktiv()
        self.k.gta_vorne_setzen(aktiv)           # Maus-Hook (M3) nur, solange GTA vorne ist (und kein Helfer läuft)
        self.k.m3_an_setzen(macros.aktiv)        # 1.1.34: M3-Helfer (eigener Prozess) – Makros an/aus
        if aktiv and not self.war_aktiv:
            self.k.neu_einhaengen()
            if self.k.hook:                      # 1.1.35: sonst hängt der Eingabe-Helfer sich selbst neu ein
                protokoll("Tastatur-Hook neu eingehängt (GTA ist aktiv geworden)")
        self.war_aktiv = aktiv


def takte_starten(app) -> list:
    from PySide6.QtCore import QTimer
    from Lib import hotkeys, watchdog
    from Lib.log import protokoll
    from Module import gtasound
    takte, waechter, timer = Takte(), watchdog.Waechter(), []
    waechter.starten()
    # 1.1.35: alle 400 ms die Kürzel-Tabelle für den Eingabe-Helfer (wird nur bei Änderungen geschickt, ~0,2 ms)
    for ms, fn in ((5000, takte.alle_5s), (300, gtasound.pruefen_anstossen), (1000, takte.wache),
                   (400, hotkeys.kuerzel.zustand_pruefen), (watchdog.TAKT, waechter.takt)):
        t = QTimer(app)

        def lauf(f=fn):
            try:
                f()
            except Exception as e:
                protokoll(f"Takt {f.__name__}: Fehler {e!r}")
        t.timeout.connect(lauf)
        t.start(ms)
        timer.append(t)
    return timer


def _leise(was: str, fn) -> None:
    """Beim Beenden: Ein Fehler darf den Rest nicht aufhalten. was = "" -> auch nicht ins Protokoll."""
    from Lib.log import protokoll
    try:
        fn()
    except Exception as e:
        if was:
            protokoll(f"{was}: Fehler {e!r}")


def beim_beenden(app, timer: list, server) -> None:
    """Der Hub geht zu: nichts läuft weiter, nichts bleibt umgestellt."""
    from Lib import backup, controller, hotkeys, ocr, padbridge, steamhold, winapi
    from Lib.log import protokoll
    from Module import antisave, arenawar, bot, cashflow, channel, gtasound, gtastart, nightmode, webmap
    grund = app.property("grund")
    protokoll(f"Hub beendet ({grund or 'Windows'})")
    for t in timer:
        t.stop()
    hotkeys.kuerzel.beenden()
    _leise("Sicherung beim Beenden", backup.sichern)     # Wunsch 19.12.: letzter Stand in den Drive-Ordner (nur Geändertes)
    server.close()
    _leise("", arenawar.beenden)                         # läuft im Hub mit -> sauber anhalten
    winapi.eingaben_sperren(False)
    winapi.wach_halten(False)
    gtastart.einstellungen_zurueck()                     # falls der Hub mitten im GTA-Start beendet wird
    gtasound.laut()                                      # ohne Hub schaltet niemand GTA wieder laut
    _leise("", ocr.stoppen)                              # Texterkennungs-Helfer (PowerShell) mit beenden
    if grund == "neue Instanz":
        _leise("", webmap.uebergeben)                    # Karte aus dem Halter holen, der neue Hub übernimmt sie
    else:
        channel.beenden()                                # unsichtbare Browser (Chat, Karte) nie ohne Hub
        _leise("", webmap.beenden)
    _leise("", lambda: bot.stoppen(merken=False))        # Einstellung bleibt: beim nächsten Start wieder an
    cashflow.pad_trennen(True)
    padbridge.loslassen()                                # läuft GTA noch, reicht der Helfer deinen Controller weiter durch
    winapi.park_ende()                                   # GTA nie ohne Hub neben dem Bildschirm stehen lassen
    if controller.gemerkt():
        controller.einschalten("Hub beendet")            # ohne Hub gäbe es den Knopf zum Einschalten nicht
    steamhold.alles_los()                                # Steam wählt den Controller wieder selbst
    if antisave.aktiv():
        antisave.aus("Hub beendet")                      # sonst speichert GTA nie mehr
    _leise("Nacht zurück", nightmode.aus)                # Lüfter/Licht zurück, falls umgestellt (sonst sofort fertig)


def weiterlaufen(hub) -> None:
    """Der Hub steht: was vor dem Neustart lief, geht weiter, der Rest räumt im Hintergrund auf."""
    import threading
    from Lib import gta, language, rescue, unlock, update, winapi
    from Lib.log import protokoll
    from Module import bot
    winapi.park_start()                                  # nach einem Absturz: GTA zurück an seinen Platz
    if unlock.an() and bot.gemerkt():                    # Zweit-PC: war der Bot an, geht er nach dem Neustart wieder an
        _leise("Bot: Start ging nicht", lambda: bot.starten(merken=False))
    protokoll(f"Hub gestartet{' im Hintergrund' if VERSTECKT else ''} (Python, PID {os.getpid()})")
    threading.Thread(target=update.aufraeumen, name="Aufraeumen", daemon=True).start()      # Reste früherer Versionen (1.1.58)
    gta.frisch()
    if rescue.geschafft():                               # Fenster steht: ab hier ist es kein Startfehler mehr
        protokoll("Rettung: Hub läuft wieder")
        hub.info(language.ue("Der Hub hat sich nach einem Startfehler selbst repariert"), 6000)
    if not VERSTECKT:
        from PySide6.QtCore import QTimer
        QTimer.singleShot(1500, lambda: texterkennung_anbieten(hub))


def texterkennung_anbieten(hub) -> None:
    """Neuer PC ohne die Texterkennung von Windows: einmal anbieten, wenn der Hub von Hand gestartet wurde. Nie über GTA."""
    from Lib import ini, ocrsetup, paths, winapi
    h = paths.daten("hub.ini")
    if ocrsetup.da() or not hub.fenster.isVisible() or winapi.gta_aktiv() or ini.lesen(h, "Hub", "TexterkennungGefragt", "0") == "1":
        return
    ini.schreiben(h, "Hub", "TexterkennungGefragt", "1")
    hub.text_da()


def app_anlegen():
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication
    # Eigene Taskleisten-Kennung (vor dem ersten Fenster): sonst sortiert Windows den Hub unter
    # pythonw.exe ein und zeigt das Python-Symbol. So nimmt die Taskleiste Titel + Logo des Hubs.
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("GTAHub.Hub")
    # 1.1.104: Rechnet ein anderer Thread (Discord lesen …), wartet die Oberfläche bei jedem kleinen Schritt höchstens
    # 1 ms auf Python statt 5 ms (0,5 ms war schlechter: zu viel Hin und Her) – sonst summierte sich das beim Zeichnen
    # auf 200–300 ms, bei vollem Prozessor auf 1 s.
    sys.setswitchinterval(0.001)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("GTA Hub")
    app.setWindowIcon(QIcon(os.path.join(HIER, "Lib", "GTA-Hub-Triangle.ico")))   # auch für Meldungsfenster
    return app


def daten_vorbereiten(app) -> None:
    """Der Ordner data: Sicherung anbieten, Standards festschreiben, Altes übernehmen."""
    from Lib import unlock
    sicherung_anbieten(app)
    neu = erster_start()                                 # nach der Sicherung: mit zurückgeholten Daten ist es kein neuer Hub mehr
    unlock.festlegen(neu)
    standards_festschreiben(neu)
    daten_uebernehmen()
    fehler_protokollieren()


def main() -> int:
    if not pakete_da():
        return 1
    admin_sicherstellen()
    app = app_anlegen()
    weiter, war_vorne = andere_abloesen()
    if not weiter:
        return 0
    from Lib import paths
    umzug = paths.umziehen()                             # 1.4.10: Daten -> data, bevor irgendetwas eine Datei öffnet
    if alter_ahk_hub():
        alten_hub_melden(app)
        return 0
    daten_vorbereiten(app)

    import threading
    from Lib import focus, gta, gtastate, hotkeys, language, steamhold, textinput, winapi
    from Lib.log import protokoll
    if umzug:
        protokoll("Umzug: " + umzug)
    language.laden()
    from Lib.ui import palette_dunkel
    from Lib.window import Hub
    from Module import cashflow
    altlasten_zurueckstellen()
    palette_dunkel(app)
    hub = Hub(app, VERSTECKT, neu_starten, war_vorne)
    cashflow.melden = lambda t: hub.bote.info.emit(t, 8000)
    threading.Thread(target=verknuepfung_pflegen, daemon=True, name="Verknüpfung").start()
    server = server_starten(hub)
    tasten_anmelden(hub)
    focus.gta_weg.append(lambda: steamhold.echt_takt(gta.gta_laeuft(), winapi.gta_aktiv()))    # Controller bleibt gleich bei GTA
    gtastate.starten()                                   # 1.9.0: weiß immer, wo GTA gerade ist, und hört Einladungen
    textinput.starten(hotkeys.kuerzel.zustand_pruefen)   # 1.8.9: im Rockstar-Overlay tippt man ganz normal
    focus.starten()                                      # 1.2.12: kein unsichtbarer Browser nimmt GTA den Fokus
    timer = takte_starten(app)
    app.aboutToQuit.connect(lambda: beim_beenden(app, timer, server))
    weiterlaufen(hub)
    return app.exec()


def code_pruefen() -> str:
    """Alle .py-Dateien übersetzen -> "" = ok, sonst Datei + Fehler."""
    dateien = [os.path.abspath(__file__)]
    for ordner in ("Lib", "Module"):
        for n in sorted(os.listdir(os.path.join(HIER, ordner))):
            if n.endswith(".py"):
                dateien.append(os.path.join(HIER, ordner, n))
    for d in dateien:
        try:
            with open(d, encoding="utf-8") as f:
                compile(f.read(), d, "exec")
        except SyntaxError as e:
            return f"{os.path.basename(d)}, Zeile {e.lineno}: {e.msg}"
        except Exception as e:
            return f"{os.path.basename(d)}: {e}"
    return ""


def selbsttest() -> int:
    """„--check“ – Probestart vor einem Update (Lib/package.py): jede Datei einmal wirklich laden, ohne Fenster, ohne Folgen."""
    import importlib
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    for ordner in ("Lib", "Module"):
        for n in sorted(os.listdir(os.path.join(HIER, ordner))):
            if n.endswith(".py") and not n.startswith(("build_", "__", "mousehelper")):
                importlib.import_module(f"{ordner}.{n[:-3]}")
    sys.stdout and sys.stdout.flush()
    os._exit(0)                                          # keine Threads abwarten


def starten() -> int:
    """Der Start mit Netz: Endet er mit einem Fehler, holt sich der Hub frisch von GitHub (Lib/rescue.py)."""
    from Lib import rescue
    if not (rescue.update_abgebrochen() and rescue.reparieren("letztes Update ist mittendrin abgebrochen")):
        try:
            return main()
        except Exception as ex:
            fehler = f"{type(ex).__name__}: {ex}"
            if not rescue.reparieren("Hub startet nicht – " + fehler):
                rescue.melden(fehler)
                return 1
    subprocess.Popen([sys.executable, os.path.abspath(__file__)] + ARGS, cwd=HIER, creationflags=0x00000008)   # DETACHED_PROCESS
    return 0


if __name__ == "__main__":
    sys.exit(selbsttest() if "--check" in ARGS else starten())
