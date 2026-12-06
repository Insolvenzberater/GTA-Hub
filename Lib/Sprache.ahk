; ==============================================================================
; Sprache: Deutsch / English
; ==============================================================================
; Im Code steht überall der deutsche Text, Ue("…") holt bei "en" die Übersetzung.
; Platzhalter: Ue("Run in {1}", zeit). Fehlt ein Eintrag, bleibt der deutsche Text.
; Wahl in Daten\hub.ini [Hub] Sprache. Ohne Eintrag: Deutsch bei deutschem Windows,
; sonst English. Das Protokoll (Daten\hub-protokoll.txt) bleibt immer deutsch.

class Sprache {
    static INI := A_ScriptDir "\Daten\hub.ini"
    static Aktiv := ""

    static Laden() {
        standard := SubStr(A_Language, -2) = "07" ? "de" : "en"   ; 0407, 0807, 0C07 … = Deutsch
        s := IniRead(this.INI, "Hub", "Sprache", standard)
        this.Aktiv := s = "en" ? "en" : "de"
    }

    static Setzen(s) {
        this.Aktiv := s
        DirCreate(A_ScriptDir "\Daten")
        IniWrite(s, this.INI, "Hub", "Sprache")
    }

    ; Für zusammengesetzte Meldungen (GTA-Start, Controller-Fehler):
    ; {1} = Teil wie er ist, {t1} = Teil wird selbst wieder übersetzt
    static MUSTER := [
        ["^Start über (Steam|Epic)$", "Starting via {1}"],
        ["^Story-Kachel markiert nach (\d+)x (RB|E)$", "Story tile selected after {1}x {2}"],
        ["^Lebensleiste (SICHTBAR|weg)$", "Health bar {t1}"],
        ["^Schließe vorher alles von GTA \(Fenster\)$", "Closing everything GTA first (window)"],
        ["^Schließe vorher alles von GTA \((.*)\)$", "Closing everything GTA first ({1})"],
        ["^Nach 30 s noch offen: (\d+) Prozess\(e\) – weiter$", "Still open after 30 s: {1} process(es) – continuing"],
        ["^GTA hatte den Fokus -> nach hinten, zurück zu (.*)$", "GTA had focus -> sent to back, back to {1}"],
        ["^Deine Einstellungen zurück in settings\.xml \((.*)\)$", "Your settings restored to settings.xml ({1})"],
        ["^GTA hat zu lange gebraucht \((.*)\)$", "GTA took too long ({t1})"],
        ["^Controller kommt bei GTA nicht an \((\d+)x RB ohne Wirkung\)\. ", "Controller isn't reaching GTA ({1}x RB without effect). "
            . "Is Steam Input on for GTA? Steam → GTA V Enhanced → Properties → Controller"],
        ["^Controller-Fehler: (.*)$", "Controller error: {t1}"],
        ["^Nach 15 min aufgegeben \((.*)\)$", "Gave up after 15 min ({t1})"],
        ["^ABBRUCH: (.*)$", "ABORTED: {t1}"],
        ["s)^Fehler: (.*) \(Zeile (\d+)\)$", "Error: {1} (line {2})"],
        ["s)^Controller: (.*)$", "Controller: {t1}"],
        ["^ViGEm-Fehler (0x[0-9A-F]+)$", "ViGEm error {1}"],
        ["s)^ViGEmClient\.dll fehlt:`n(.*)$", "ViGEmClient.dll missing:`n{1}"],
        ["^Funktion fehlt in ViGEmClient\.dll: (.*)$", "Function missing in ViGEmClient.dll: {1}"]
    ]

    static EN := Sprache.EnBauen()

    ; in Abschnitten, sonst wird die Deklaration für AHK zu lang
    static EnBauen() {
        m := Map()
        m.Set(
        ; --- Seitenleiste / Tray ---
        "Deine GTA-Skripte", "Your GTA scripts",
        "▶  GTA starten", "▶  Start GTA",
        "⏻  GTA schließen", "⏻  Close GTA",
        "Immer oben", "Always on top",
        "Mini-Overlay", "Mini overlay",
        "Arena-Grind", "Arena Grind",
        "Makros", "Macros",
        "Einstellungen", "Settings",
        "● Controller: DLL fehlt", "● Controller: DLL missing",
        "● Treiber fehlt – klicken", "● Driver missing – click",
        "● Controller verbunden", "● Controller connected",
        "● Controller-Fehler", "● Controller error",
        "● Controller bereit", "● Controller ready",
        "GTA Hub öffnen", "Open GTA Hub",
        "Sprache wechseln geht, sobald der Run bzw. GTA-Start fertig ist", "Language can be switched once the run or GTA start is finished",
        "Beenden", "Exit"

        )
        m.Set(
        ; --- Cashflow ---
        "Crew losschicken (Hangar, Lager, Agenten) · Safes abräumen · Anti-AFK", "Send out crews (hangar, warehouse, agents) · empty safes · anti-AFK",
        "LETZTER RUN", "LAST RUN",
        "NÄCHSTER RUN", "NEXT RUN",
        "NOCH", "REMAINING",
        "SAFES", "SAFES",
        "ANTI-AFK", "ANTI-AFK",
        "RUNS", "RUNS",
        "● Bereit", "● Ready",
        "⏭  Nach Cooldown", "⏭  After cooldown",
        "✕  Run abbrechen", "✕  Cancel run",
        "■  Stoppen", "■  Stop",
        "●  Läuft", "●  Running",
        "●  GTA fährt hoch", "●  GTA starting up",
        "Alle {1} min ein Run  ·  Safes jeden {2}. Run  ·  Anti-AFK alle {3}–{4} s", "A run every {1} min  ·  safes every {2} runs  ·  anti-AFK every {3}–{4} s",
        "Läuft im Hintergrund – reinschauen geht, nur bitte nichts in GTA drücken.", "Running in the background – you can look in, just don't press anything in GTA.",
        "Maus und Tastatur sind gesperrt, Notaus: Strg+Alt+Entf.", "Mouse and keyboard are locked, emergency stop: Ctrl+Alt+Del.",
        "GTA-Start hat nicht geklappt: {1}", "GTA start failed: {1}",
        "GTA ist zu: „GTA + Cashflow“ startet GTA im Hintergrund, geht bis in eine Lobby und legt dann los.", "GTA is closed: “GTA + Cashflow” starts GTA in the background, goes into a lobby and then gets going.",
        "GTA lädt gerade – Cashflow geht, sobald das GTA-Fenster da ist.", "GTA is loading – Cashflow works as soon as the GTA window is there.",
        "„Cashflow“ kassiert sofort.  „Nach Cooldown“ wartet erst {1} min – für wenn du die Crew gerade selbst losgeschickt hast.", "“Cashflow” collects right away.  “After cooldown” waits {1} min first – for when you just sent the crews out yourself.",
        "● Kassiert …  {1} %", "● Collecting …  {1} %",
        "✓ Kassiert  ·  nächster Run in {1}", "✓ Collected  ·  next run in {1}",
        "✓ Kassiert", "✓ Collected",
        "✓ Alles kassiert", "✓ All collected",
        "✕ Abgebrochen", "✕ Cancelled",
        "■ Gestoppt", "■ Stopped",
        "● GTA nicht gefunden", "● GTA not found",
        "✕ Controller-Fehler", "✕ Controller error",
        "● GTA fährt hoch …  {1}", "● GTA starting up …  {1}",
        "  ·  Stufe {1}/{2}", "  ·  step {1}/{2}",
        "✕ GTA-Start fehlgeschlagen", "✕ GTA start failed",
        "⏭ Übersprungen  ·  erster Run in {1}", "⏭ Skipped  ·  first run in {1}",
        "⏳ Gleich geht's los  ·  Run in {1}", "⏳ Starting soon  ·  run in {1}",
        "⏳ Gleich geht's los", "⏳ Starting soon",
        "⏳ Cooldown  ·  nächster Run in {1}", "⏳ Cooldown  ·  next run in {1}",
        "● Wartet auf den nächsten Run", "● Waiting for the next run",
        "{1} Uhr", "{1}",
        "nach GTA-Start", "after GTA start",
        "läuft gerade", "running now",
        "{1} / {2} Schritte", "{1} / {2} steps",
        "dieser Run", "this run",
        "nächster Run", "next run",
        "in {1} Runs", "in {1} runs",
        "bewegt sich …", "moving …",
        "in {1}", "in {1}",
        "Letzter", "Last",
        "Nächster", "Next",
        "Noch", "Remaining"

        )
        m.Set(
        ; --- GTA-Start (Stufen + Meldungen) ---
        "GTA + Launcher schließen", "Close GTA + launcher",
        "GTA starten", "Start GTA",
        "Hauptmenü", "Main menu",
        "Story-Modus", "Story mode",
        "Einladungssitzung wählen", "Choose invite-only session",
        "GTA Online lädt", "GTA Online loading",
        "GTA-Fenster da", "GTA window is up",
        "Warte auf Hauptmenü", "Waiting for main menu",
        "Hauptmenü gefunden", "Main menu found",
        "'Überspringen' gefunden", "'Skip' found",
        "Story-Modus lädt", "Story mode loading",
        "Story-Kachel steht noch da -> A nochmal", "Story tile still there -> A again",
        "Story-Ladebildschirm da", "Story loading screen up",
        "Story-Ladebildschirm weg", "Story loading screen gone",
        "Story erreicht (Lebensleiste)", "Story reached (health bar)",
        "Story: 15 s gewartet (keine Leiste gesehen)", "Story: waited 15 s (no health bar seen)",
        "Wechsel zu GTA Online", "Switching to GTA Online",
        "Pause-Menü -> Online gewählt", "Pause menu -> Online selected",
        "'Weiter' gefunden -> Enter/A", "'Continue' found -> Enter/A",
        "E-Prompt am Bett gefunden", "E prompt at the bed found",
        "SICHTBAR", "VISIBLE",
        "weg", "gone",
        "Leiste lange genug weg (Laden erkannt)", "Health bar gone long enough (loading detected)",
        "A gedrückt (Leiste fehlt)", "A pressed (health bar missing)",
        "ONLINE erreicht", "ONLINE reached",
        "Du bist wieder raus aus GTA", "You left GTA again",
        "Du schaust in GTA rein – Start läuft weiter, bitte nichts drücken", "You're looking into GTA – start continues, please don't press anything",
        "Pause im Hintergrund bleibt aus, bis GTA zu ist", "Pause in background stays off until GTA is closed",
        "Schaue, ob noch etwas von GTA läuft", "Checking whether anything of GTA is still running",
        "Fenster", "Windowed",
        "GTA-Prozesse zu", "GTA processes closed",
        "Warte, bis Steam GTA als beendet erkennt", "Waiting until Steam sees GTA as closed",
        "Steam: GTA beendet", "Steam: GTA closed",
        "Story startet nicht (5x A ohne Wirkung) – Steam Input für GTA an?", "Story won't start (5x A without effect) – Steam Input on for GTA?",
        "Gestoppt", "Stopped",
        "Steam führt GTA nach 60 s noch als laufend – GTA-Start abgebrochen", "Steam still lists GTA as running after 60 s – GTA start cancelled",
        "GTA nicht gefunden", "GTA not found",
        "GTA startet im Hintergrund – reinschauen geht, aber bitte nichts drücken", "GTA is starting in the background – you can look in, but please don't press anything"

        )
        m.Set(
        ; --- Controller / ViGEm ---
        "ViGEmBus-Treiber nicht gefunden (nicht installiert?)", "ViGEmBus driver not found (not installed?)",
        "Kein freier Controller-Slot mehr", "No free controller slot left",
        "Virtueller Controller ist (noch) nicht eingesteckt", "Virtual controller isn't plugged in (yet)",
        "ViGEmBus-Treiber und DLL passen nicht zusammen", "ViGEmBus driver and DLL don't match",
        "Kein Zugriff auf den ViGEmBus-Treiber", "No access to the ViGEmBus driver",
        "Bitte die 64-Bit-Version von AutoHotkey verwenden.", "Please use the 64-bit version of AutoHotkey.",
        "ViGEmClient.dll konnte nicht geladen werden.", "ViGEmClient.dll could not be loaded.",
        "Cashflow simuliert einen Xbox-Controller.`nDadurch kann GTA im Hintergrund bleiben.`n`nDafür wird gebraucht:`n  1. ViGEmBus-Treiber`n  2. ViGEmClient.dll (64-Bit) in:`n      {1}`n`nStatus:`n",
            "Cashflow simulates an Xbox controller.`nThat way GTA can stay in the background.`n`nThis needs:`n  1. ViGEmBus driver`n  2. ViGEmClient.dll (64-bit) in:`n      {1}`n`nStatus:`n",
        "  Treiber: {1}", "  Driver: {1}",
        "installiert", "installed",
        "FEHLT", "MISSING",
        "vorhanden", "present",
        "verbunden", "connected",
        "nicht verbunden", "not connected",
        "  Letzter Fehler: {1}", "  Last error: {1}",
        "ViGEmBus-Treiber jetzt installieren? (Windows fragt danach evtl. nach einem Neustart)", "Install the ViGEmBus driver now? (Windows may ask for a restart afterwards)",
        "Installer nicht gefunden:`n{1}", "Installer not found:`n{1}"

        )
        m.Set(
        ; --- Arena-Grind ---
        "AP farmen mit 2–3 Accounts · dein Arena-War-Skript, läuft für sich allein", "Farm AP with 2–3 accounts · your Arena War script, runs on its own",
        "○ Aus", "○ Off",
        "ROLLE", "ROLE",
        "SPIELER", "PLAYERS",
        "WINNER 2  ·  nur bei 3 Spielern", "WINNER 2  ·  only with 3 players",
        "GESPEICHERTE SPIELER", "SAVED PLAYERS",
        "+  Neu", "+  New",
        "Bearbeiten", "Edit",
        "Löschen", "Delete",
        "Eingesetzt als", "Used as",
        "FindText-String", "FindText string",
        "▶  Speichern + Start", "▶  Save + start",
        "■  Beenden", "■  Stop",
        "Speichern", "Save",
        "FindText öffnen", "Open FindText",
        "Voraussetzungen", "Requirements",
        "Ordner öffnen", "Open folder",
        "Skript wählen", "Choose script",
        "F2 = Panik: GTA + Skript zu", "F2 = panic: close GTA + script",
        "Arena-Grind – Voraussetzungen", "Arena Grind – requirements",
        "✕ Arena-War-Skript nicht gefunden – unten „Skript wählen“", "✕ Arena War script not found – use “Choose script” below",
        "✕ AutoHotkey v1 fehlt – das Arena-War-Skript braucht v1", "✕ AutoHotkey v1 missing – the Arena War script needs v1",
        "● Läuft seit {1}   ·   Makros pausiert", "● Running since {1}   ·   macros paused",
        "eben", "just now",
        "✎ Ungespeicherte Änderungen", "✎ Unsaved changes",
        "○ Aus   ·   Einstellungen gespeichert", "○ Off   ·   settings saved",
        "Spieler wählen …", "Choose player …",
        "Helper: wird eingeladen – hier muss niemand eingetragen werden.", "Helper: gets invited – nobody needs to be entered here.",
        "Winner 2: wird eingeladen – hier muss niemand eingetragen werden.", "Winner 2: gets invited – nobody needs to be entered here.",
        "Winner (Host) mit 3 Spielern: Helper und Winner 2 werden eingeladen.", "Winner (host) with 3 players: Helper and Winner 2 get invited.",
        "Winner (Host) mit 2 Spielern: nur der Helper wird eingeladen.", "Winner (host) with 2 players: only the Helper gets invited.",
        "+  Neuer Spieler …", "+  New player …",
        "Erst einen Spieler in der Liste anklicken", "Click a player in the list first",
        "Spieler „{1}“ aus der Liste löschen?", "Delete player “{1}” from the list?",
        "Gelöscht", "Deleted",
        "Als Helper einsetzen", "Use as Helper",
        "Als Winner 2 einsetzen", "Use as Winner 2",
        "Bearbeiten …", "Edit …",
        "Neuer Spieler", "New player",
        "Spieler bearbeiten", "Edit player",
        "ROCKSTAR-NAME  ·  so, wie er im Social Club steht", "ROCKSTAR NAME  ·  exactly as shown in the Social Club",
        "FINDTEXT-STRING  ·  der Name im Social Club, mit FindText erfasst", "FINDTEXT STRING  ·  the name in the Social Club, captured with FindText",
        "Abbrechen", "Cancel",
        "Bitte einen Rockstar-Namen eintragen (ohne = [ ]).", "Please enter a Rockstar name (without = [ ]).",
        "Spieler", "Player",
        "Bitte den FindText-String eintragen.", "Please enter the FindText string.",
        "„{1}“ gibt es schon. Überschreiben?", "“{1}” already exists. Overwrite?",
        "Spieler gespeichert", "Player saved",
        "Spieler aktualisiert", "Player updated",
        "Skript gewählt: {1}", "Script chosen: {1}",
        "Gespeichert – gilt ab dem nächsten Start", "Saved – applies from the next start",
        "Gespeichert", "Saved",
        "Cashflow läuft noch und würde Arena-Grind stören.`nCashflow jetzt stoppen und Arena-Grind starten?", "Cashflow is still running and would disturb Arena Grind.`nStop Cashflow now and start Arena Grind?",
        "Bitte den Rockstar-Namen des Helpers eintragen.", "Please enter the Helper's Rockstar name.",
        "Bitte den FindText-String des Helpers eintragen.", "Please enter the Helper's FindText string.",
        "Bitte den Rockstar-Namen von Winner 2 eintragen (3 Spieler).", "Please enter Winner 2's Rockstar name (3 players).",
        "Bitte den FindText-String von Winner 2 eintragen (3 Spieler).", "Please enter Winner 2's FindText string (3 players).",
        "Arena-War-Skript nicht gefunden:`n{1}", "Arena War script not found:`n{1}",
        "AutoHotkey v1 wurde nicht gefunden (C:\Program Files\AutoHotkey\v1...).", "AutoHotkey v1 was not found (C:\Program Files\AutoHotkey\v1...).",
        "FindText nicht gefunden:`n{1}", "FindText not found:`n{1}"

        )
        m.Set(
        ; --- Makros ---
        "F-Tasten fürs Interaktionsmenü · F1–F3 1:1 aus GTAHotkeys.ahk · F5/F6 Sparrow", "F keys for the interaction menu · F1–F3 1:1 from GTAHotkeys.ahk · F5/F6 Sparrow",
        "● An", "● On",
        "Greift nur, wenn GTA läuft – sonst bleiben die F-Tasten für andere Programme frei. Pausiert, solange Arena-Grind läuft; während Cashflow kassiert, werden Makros übersprungen.",
            "Only active while GTA is running – otherwise the F keys stay free for other programs. Paused while Arena Grind runs; while Cashflow is collecting, macros are skipped.",
        "MAKROS", "MACROS",
        "An", "On",
        "Aus", "Off",
        "Jeder Tastendruck steht im Protokoll (Daten\hub-protokoll.txt)", "Every key press is logged (Daten\hub-protokoll.txt)",
        "Snack-Menü", "Snack menu",
        "Panzerungs-Menü", "Armor menu",
        "Auto einlagern", "Store car",
        "Sparrow bestellen", "Request Sparrow",
        "Sparrow einlagern", "Store Sparrow",
        "○ Aus  ·  F-Tasten sind frei", "○ Off  ·  F keys are free",
        "⏸ Pausiert  ·  Arena-Grind läuft", "⏸ Paused  ·  Arena Grind running",
        "● An  ·  greift, sobald GTA läuft", "● On  ·  active once GTA runs",
        "● An  ·  F1–F3, F5, F6 bereit", "● On  ·  F1–F3, F5, F6 ready",
        "Cashflow kassiert gerade – Makro übersprungen", "Cashflow is collecting – macro skipped"

        )
        m.Set(
        ; --- GTA-Einstellungen ---
        "GTA-Einstellungen", "GTA settings",
        "Deine settings.xml – sicher im Hub gespeichert, nach jedem Hub-Start wieder hergestellt", "Your settings.xml – kept safe in the hub, restored after every hub start",
        "Grundlegend", "Basic",
        "Erweitert", "Advanced",
        "AUFLÖSUNG", "RESOLUTION",
        "BILDRATE (HZ)", "REFRESH RATE (HZ)",
        "FPS-LIMIT", "FPS LIMIT",
        "ANZEIGEMODUS", "DISPLAY MODE",
        "Vollbild", "Fullscreen",
        "Randloses Fenster", "Borderless window",
        "Randlos Vollbild", "Borderless fullscreen",
        "VSYNC", "VSYNC",
        "PAUSE IM HINTERGRUND", "PAUSE IN BACKGROUND",
        "RAYTRACING", "RAY TRACING",
        "Immer aus – im Hintergrund stumm", "Always off – muted in background",
        "Alles andere steht unter „Erweitert“. Beim GTA-Start setzt der Hub kurz 1920×1080, randloses Fenster und 30 FPS – danach kommen genau diese Werte zurück.",
            "Everything else is under “Advanced”. While starting GTA the hub briefly sets 1920×1080, borderless window and 30 FPS – afterwards exactly these values come back.",
        "Bereich", "Section",
        "Einstellung", "Setting",
        "Wert", "Value",
        "Wert setzen", "Set value",
        "Verwerfen", "Discard",
        "Datei zeigen", "Show file",
        "Grundlegend: die wichtigsten Werte  ·  Erweitert: alles aus der settings.xml", "Basic: the most important values  ·  Advanced: everything in settings.xml",
        "Diesen Wert gibt es in deiner settings.xml nicht", "This value doesn't exist in your settings.xml",
        "Erst oben eine Einstellung anklicken", "Click a setting above first",
        "Nur Zahlen, Punkt, Minus oder true/false erlaubt", "Only numbers, dot, minus or true/false allowed",
        "Nichts geändert", "Nothing changed",
        "Gespeichert – steht jetzt in GTAs settings.xml", "Saved – now in GTA's settings.xml",
        "Gespeichert – GTA läuft, wird geschrieben sobald GTA zu ist", "Saved – GTA is running, will be written once GTA is closed",
        "Änderungen verworfen", "Changes discarded",
        "✕ Keine settings.xml gefunden – GTA einmal starten, dann ist sie da", "✕ No settings.xml found – start GTA once, then it's there",
        "● GTA läuft – Änderungen gelten ab dem nächsten GTA-Start", "● GTA is running – changes apply from the next GTA start",
        "● Wird in GTA geschrieben, sobald der Hub merkt, dass GTA zu ist", "● Will be written to GTA as soon as the hub sees GTA is closed",
        "✓ Gespeichert – genau so steht es auch in GTAs settings.xml", "✓ Saved – exactly like this in GTA's settings.xml"

        )
        m.Set(
        ; --- Knöpfe GTA starten / schließen, Beenden ---
        "GTA lädt gerade noch – warte, bis das GTA-Fenster da ist", "GTA is still loading – wait until the GTA window is there",
        "GTA ist zu – dafür ist „GTA + Cashflow“ da", "GTA is closed – that's what “GTA + Cashflow” is for",
        "GTA läuft schon – nimm „Cashflow“ oder „Nach Cooldown“", "GTA is already running – use “Cashflow” or “After cooldown”",
        "Arena-Grind läuft gerade – erst beenden", "Arena Grind is running – stop it first",
        "Der letzte GTA-Start wird noch beendet – gleich nochmal", "The last GTA start is still finishing – try again in a moment",
        "GTA läuft schon", "GTA is already running",
        "GTA startet schon …", "GTA is already starting …",
        "GTA ließ sich nicht starten: {1}", "GTA could not be started: {1}",
        "GTA startet über {1} …", "GTA starting via {1} …",
        "GTA läuft gerade nicht", "GTA isn't running",
        "Cashflow wird gestoppt", "Cashflow will be stopped",
        "Arena-Grind wird beendet (sonst startet es GTA gleich wieder)", "Arena Grind will be stopped (otherwise it would restart GTA)",
        "GTA und alles, was dranhängt, jetzt schließen?`n(Rockstar Launcher, Social Club, Epic-Launcher – wie in deiner Restart-Routine)",
            "Close GTA and everything attached to it now?`n(Rockstar Launcher, Social Club, Epic launcher – like in your restart routine)",
        "GTA schließen", "Close GTA",
        "GTA wird geschlossen …", "Closing GTA …",
        "Läuft im Hintergrund weiter. Öffnen: Klick aufs Tray-Symbol, beenden: Rechtsklick.", "Keeps running in the background. Open: click the tray icon, exit: right-click.",
        "Cashflow läuft noch.`nWirklich beenden?", "Cashflow is still running.`nReally exit?",
        "Deine GTA-Einstellungen haben ungespeicherte Änderungen.`nTrotzdem beenden (Änderungen gehen verloren)?", "Your GTA settings have unsaved changes.`nExit anyway (changes will be lost)?"
        )
        return m
    }
}

; Übersetzen: Ue("Text") bzw. Ue("Run in {1}", zeit)
Ue(text, args*) {
    if Sprache.Aktiv = ""
        Sprache.Laden()
    if Sprache.Aktiv = "en" {
        if Sprache.EN.Has(text)
            text := Sprache.EN[text]
        else if !args.Length && text != ""
            text := _TMuster(text)
    }
    return args.Length ? Format(text, args*) : text
}

_TMuster(text) {
    for m in Sprache.MUSTER {
        if !RegExMatch(text, m[1], &tr)
            continue
        aus := m[2]
        loop tr.Count {
            aus := StrReplace(aus, "{t" A_Index "}", Ue(tr[A_Index]))
            aus := StrReplace(aus, "{" A_Index "}", tr[A_Index])
        }
        return aus
    }
    return text
}
