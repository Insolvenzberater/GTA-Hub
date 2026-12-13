# GTA Hub (Python)

🇬🇧 [English](README.md)

Deine GTA-Skripte in einem Fenster – die Python-Fassung des AutoHotkey-Hubs.
Gleiche Seiten, gleiche Abläufe, gleiche Wartezeiten wie im alten Hub.

| Seite | Was es macht |
|---|---|
| **Steam-Konto** (oben links) | Wer gerade angemeldet ist. Klick = Auswahl wie ein Dropdown: Konto wählen → „Jetzt neu starten“ (GTA zu, Steam umstellen, GTA nur starten – danach steuerst du) oder „Später“ (beim nächsten GTA-Start über den Hub). „Alle Konten ansehen …“ zeigt die Übersicht mit Infos. |
| **Crew** | Crew-Lobby beitreten: Der Hub öffnet den Discord-Kanal mit den GTA-Einladungen (Link einmal eintragen), sucht per Windows-Texterkennung die neueste Einladung (blättert notfalls hoch), klickt einmal auf „Beitreten“ und bestätigt danach die Beitrittsfrage in GTA mit Enter. „Leise“ (Standard): Discord ist nur kurz vorne, Lesen und Klicken laufen im Hintergrund, deine Maus bleibt, wo sie ist. „Crew lesen“ drückt in GTA Z, liest die Spielerliste und schreibt für alle in deiner CEO/MC (gleiche Farbe wie du) eine fertige `/commend`-Zeile in ein Textfeld zum Kopieren. „Kanal-Spiegel“ liest den Crew-Kanal alle 2 s aus dem Discord-Fenster (Discord darf hinten oder auf dem 2. Monitor sein, nicht minimiert) und zeigt ihn auf der Seite und auf Wunsch als durchklickbares Overlay über GTA (Vollbild ohne Rand/Fenster). F8 in GTA öffnet ein kleines Eingabefeld: Enter tippt die Nachricht ins leere Discord-Eingabefeld und schickt sie ab, nur im gemerkten Crew-Kanal (Slash-Befehle sind gesperrt) – kein Bot, kein Discord-Token |
| **Cashflow** | Crew losschicken (Hangar, Lager, Agenten – wer schon „gerade einen Job erledigt“, wird übersprungen), Safes abräumen (leere Safes erkennt der Hub mit der Windows-Texterkennung an „ist leer“ und überspringt sie; steht in der App schon „Alle deine Mitarbeiter sind gerade beschäftigt“ bzw. „Keine Einkünfte abzuholen“, geht er gar nicht erst hinein), Anti-AFK (alle 45–75 s – im Hintergrund zählt GTA dich schon nach ~90 s als AFK) – mit der Tastatur: GTA kommt nur für einen Run oder die Anti-AFK-Bewegung nach vorne, dazwischen ist es minimiert und stumm. Mit zweitem Monitor (Schalter „Fenster beim AFK“) geht GTA beim AFK-Start stattdessen ins Fenster 1024×768 mit 60 FPS – oben links auf den 2. Monitor oder dahin, wo du es unter Einstellungen → Hub in der Ansicht deiner Monitore hinziehst – und beim Stoppen zurück ins randlose Vollbild mit 120 FPS – der Hauptmonitor bleibt frei. Die Knöpfe „Vollbild“ / „Fenster“ links in der Seitenleiste schicken dieselben Tastenfolgen, wann du willst, und sind ausgegraut, wenn GTA schon so ist. 🔇 neben „GTA schließen“ schaltet nur GTA im Windows-Lautstärkemixer stumm, auch wenn es vorne ist. Startet GTA bei Bedarf selbst und nach einem Absturz neu (AFK über Nacht). Jeder Start sammelt erst, wenn 50 min seit dem letzten Einsammeln um sind (gemerkt je Steam-Konto, in UTC) – ist das länger her oder unbekannt, sofort. „AFK-Cashflow“ läuft dauerhaft, „Einmal einsammeln“ macht einen Run, gibt dann frei und erinnert mit Tray-Nachricht und Geld-Sound, wenn wieder fällig; ✋ daneben merkt nur die Zeit, wenn du selbst eingesammelt hast. „Personal bestellen“ und „Safes leeren“ machen nur diesen Teil, einmal. Klein daneben: Controller-Modus (virtueller Xbox-Controller, GTA im Hintergrund). |
| **Arena-Grind** | Arena War (AP farmen mit 2–3 Accounts). Läuft jetzt **im Hub mit** statt als eigenes AutoHotkey-v1-Skript. Gespeicherte Spieler verwalten. GTA hat nur den Fokus, solange der Hub Tasten schickt, dazwischen läuft es sichtbar im Hintergrund und stumm. |
| **Anti-Save** | GTA kann nicht speichern (Firewall blockt Rockstars Speicher-Server) → Heist-Finale nochmal spielen. Taste F9, Ablauf und Heist-Liste im Reiter. Solange es an ist, zeigt ein kleines rotes Overlay oben „ANTI-SAVE AN“ (nimmt GTA nie den Fokus, verschiebbar). |
| **Makros** | F1 Snacks, F2 Panzerung, F3 Auto einlagern, F5/F6 Sparrow, M3 (mittlere Maustaste) GTA Instant Stop. F4 bleibt frei (Alt+F4). Nur aktiv, wenn GTA läuft – M3 nur, solange GTA vorne ist. |
| **Autos** | Garagensystem: „Garagen scannen“ öffnet Interaktionsmenü → Fahrzeuge verwalten → Fahrzeugstandorte und liest per Windows-Texterkennung jede Garage mit allen Stellplätzen ein – auch die leeren, deshalb muss vorher nichts angelegt sein. Listen mit 11–20 Plätzen liest er oben, drückt einmal Hoch und liest unten. Garagen mit Etagen (Firmengaragen, Nachtclub, Arenawerkstatt, Garage am Eclipse Blvd, Vinewood-Club-Garage, Villen …) liest er Etage für Etage, sie stehen rechts bei den Spezialgaragen. In den Autolisten dort drückt der Scan nie Enter (das würde das Auto umparken). Auto wählen und „Anfordern“: er ruft über das Handy den Mechaniker an (wie oft „Hoch“ in den Kontakten, stellst du auf der Seite ein), geht zur Garage und zum Auto und bestellt es – vorher prüft er, dass wirklich die richtige Garage und das richtige Auto markiert sind. Gespeichert je Steam-Konto. |
| **Debug** | Zeigt alle Tastenfolgen – oben im Dropdown „Tastenfolgen“ wählbar: Allgemein (Vollbild/Fenster), AFK-Skripte (Cashflow, Arena War), Autos-Skript (Scan & Mechaniker), Makros (Interaktionsmenü, Instant Stop); jeweils in Abschnitte gegliedert – mit ihren Timings – Anzahl, Halten und Pause je Schritt – und lässt sie dich anpassen. Zwei Sätze, 60 und 120 FPS: Makros nutzen immer 120, ins Fenster 120 und zurück ins Vollbild 60, Cashflow den Satz, der zu GTAs FPS passt. Änderungen gelten ab dem nächsten Ablauf und liegen in `Daten\timings.json`; jede Folge lässt sich auf Standard zurücksetzen. Schritt anklicken, um Taste (Dropdown), Anzahl und Zeiten zu ändern (−10/−1/+1/+10 gelten sofort); „＋ Schritt“, „Löschen“ und ▲/▼ bauen die Folge um, Blaue Balken und Folgen lassen sich einklappen (Klick auf den Balken bzw. ▾/▸, „Alle zu / Alle auf“ für alles); standardmäßig ist alles zu, der Hub merkt sich, was du aufklappst. Türkise Systemzeiten (Aktivieren, Fokus, Prüftakt …) sind ebenfalls einstellbar und lassen sich mit „Systemzeiten“ ausblenden. Rechtsklick auf eine Folge setzt sie zurück. Zum Testen Folgen oder einzelne Schritte ankreuzen, „Wie oft“ eintragen und „▶ Angekreuzte senden“; die farbige Statuszeile zeigt, was gerade rausgeht (Maus/Tastatur kurz gesperrt, Esc 1 s = Abbruch). Arena War ist hier noch nicht einstellbar. |
| **Einstellungen** | Deine GTA-`settings.xml`, sicher im Hub gespeichert und nach jedem Hub-Start wiederhergestellt. Reiter **Hub**: Fenstergröße 860 × 620, 1600 × 900 (Standard) oder 1920 × 1080. |

## Starten

`GTA Hub.lnk` doppelklicken – oder:

```powershell
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

- Der Hub startet sich als Admin neu (BlockInput braucht das) – Windows fragt einmal nach.
- `/hintergrund` → startet unsichtbar, nur Tray-Symbol (für den Windows-Autostart).
- Der alte AutoHotkey-Hub darf nicht gleichzeitig laufen – der neue weigert sich dann zu starten.
- Solange ein Skript läuft, bleibt der PC wach (Bildschirme dürfen ausgehen).
- Die Texterkennung (leere Safes, beschäftigtes Personal, Crew, Autos) nutzt die in Windows eingebaute OCR mit
  der Sprache Deutsch – bei deutschem Windows schon da. Gemacht für GTA auf Deutsch.
- Läuft schon ein Hub, übernimmt der neue nur, wenn der alte gerade nichts tut. Sonst zeigt
  sich der laufende Hub, und nichts wird unterbrochen.

## Tasten

| Taste | Wirkung |
|---|---|
| F1 F2 F3 F5 F6 | Makros (nur wenn GTA läuft und die Makros an sind) |
| M3 (mittlere Maustaste) | GTA Instant Stop: F5, Esc (wie vorher das Logitech-G-Hub-Makro) – nur wenn GTA vorne ist, sonst normaler Mittelklick; übersprungen, solange ein Skript läuft |
| F2 | Panik, solange Arena-Grind läuft: GTA + Skript zu |
| F8 | In den Crew-Kanal schreiben (nur mit GTA vorne und Kanal-Spiegel an) |
| F9 | Anti-Save an/aus (Ton hoch = an, runter = aus, tief = Fehler) |
| Esc 1 s halten | Cashflow pausieren (im Hub „Fortsetzen“), Arena-Grind beenden – solange Maus und Tastatur gesperrt sind |
| Umschalt+F11 | Hub öffnen bzw. wieder weg und zurück zu GTA |
| Umschalt+F12 | Hub neu starten (lädt geänderten Code; nicht, während etwas läuft) |

## Eingabe-Sperre

Solange Arena-Grind läuft und solange Cashflow (Tastatur) einen Run oder die Anti-AFK-Bewegung macht, kommt
keine echte Taste und keine Mausbewegung an – du kannst das Skript nicht aus Versehen stören. Nur was der Hub
selbst schickt, geht durch. In der Wartezeit zwischen den Cashflow-Runs sind Maus und Tastatur frei.
**Esc 1 Sekunde halten** gibt alles frei: Cashflow pausiert (Ton runter; Umschalt+F11 → „Fortsetzen“
macht mit der Restzeit weiter, ein abgebrochener Run kommt gleich nochmal), Arena-Grind wird beendet. Strg+Alt+Entf geht immer.

## Nacht-Extras (auf den Seiten Cashflow und Arena-Grind)

| Häkchen | Beim Skript-Start | Beim Stoppen |
|---|---|---|
| Lüfter leise | FanControl auf Profil `NACHTMODUS` | zurück auf `userConfig` |
| Licht aus | Wallpaper Engine zu, SignalRGB an (Profil „alles aus“) | SignalRGB wieder zu |

Jedes Skript hat seine eigenen Häkchen („BEIM START“ über den Start-Knöpfen). Zurückgestellt wird nur,
was wirklich umgestellt wurde – und erst, wenn kein laufendes Skript es mehr angehakt hat.

## Anti-Save

Windows-Firewall-Regel `GTA-Hub-Anti-Save`: blockt ausgehend `192.81.241.171` (wie das alte
`Anti_Save.ahk`). Prüft, ob die Regel steht und die Windows-Firewall an ist. Geht von selbst aus,
wenn GTA oder der Hub zu ist (und beim Hub-Start, falls vom letzten Mal noch an). Erinnert per Ton,
wenn sie länger als 10 min an ist. Ablauf Stand Dezember 2026 (nach dem Patch) laut VaultOps
(gtao-heist-toolkit) und r/gtaglitches – steht im Reiter.

## Technik

| Aufgabe | Lösung |
|---|---|
| Oberfläche | PySide6 (Qt 6), Tray, Anti-Save-Overlay |
| Bilderkennung | NumPy + OpenCV `matchTemplate` – rechnet FindText 1:1 nach (gleiche Treffer, gleiche Auswahl) |
| Eingaben | Win32 `SendInput` per ctypes, markiert, damit der eigene Tastatur-Hook sie ignoriert |
| Tastenkürzel | eigener Low-Level-Hook (`WH_KEYBOARD_LL`), hängt sich neu ein, sobald GTA vorne ist |
| Eingabe-Sperre | Low-Level-Hooks für Tastatur + Maus schlucken alles Unmarkierte, dazu `BlockInput` während des Sendens |
| PC wach halten | `SetThreadExecutionState` |
| Controller | ViGEmBus + `ViGEmClient.dll` (Steam Input muss **an** bleiben) |
| GTA stumm im Hintergrund | pycaw (Windows-Audio-Sitzungen, nur GTA) |
| Texterkennung | die in Windows eingebaute OCR (`Windows.Media.Ocr`) über einen kleinen unsichtbaren PowerShell-Helfer (`Lib/ocr.ps1`) – nichts zu installieren; liest das GTA-Fenster im Hintergrund (`PrintWindow`) |
| Wartezeiten | Alle Zeiten sind echte Millisekunden (Halten = Taste runter bis hoch, Pause = hoch bis zur nächsten); Standardwerte in `Lib/timings.py` |

## Konten

Das GTA-Konto (Rockstar) hängt fest am Steam-Konto – wechseln heißt Steam umstellen. Wie beim
TcNo-Kontowechsler: Steam beenden, `AutoLoginUser` (Registry) und `AutoLogin` in
`config\loginusers.vdf` auf das Konto setzen, Steam neu starten (über den Explorer, also nicht als
Admin). Kein Passwort – geht nur mit Konten, die Steam mit „Angemeldet bleiben“ gespeichert hat.

- Feld „Steam-Konto“ oben links: Klick öffnet die Auswahl, „Alle Konten ansehen …“ die Übersicht.
- Anschauen ändert nichts. Gewechselt wird nur nach Bestätigung: „Jetzt neu starten“ schließt alles von
  GTA (wie die Restart-Routine, es wird nur gewartet, bis es wirklich zu ist), stellt Steam um und startet
  GTA über Steam – ohne Tasten, ohne Sperre, ohne Hub-Einstellungen. „Später“ wechselt beim nächsten GTA-Start
  über den Hub (GTA starten, GTA + Cashflow, Neustart nach Absturz, Arena-Grind). Nur Steam, nicht Epic.
- Steam-Fenster, die beim Start aufgehen (Bibliothek nach der Anmeldung, das volle Fenster, wenn Steam
  erst für GTA hochfährt), gehen wieder zu wie mit dem X – Steam läuft im Tray weiter. Direkt nach der
  Anmeldung und sobald das GTA-Fenster da ist (dann noch 30 s aufpassen), nie dazwischen (Rückfragen von
  Steam zum Start bleiben). Was vorher schon offen war, bleibt offen. Gilt für jeden GTA-Start über den Hub.
- GTA-Einstellungen gelten für alle Profile: was du in irgendeinem Profil im Spiel änderst (Pausenmenü,
  Tasten), übernimmt der Hub in alle anderen, sobald GTA zu ist (alle 5 s geprüft, egal wie GTA gestartet
  wurde, und direkt vor jedem GTA-Start über den Hub). Der gemeinsame Stand steht in
  `Daten\gta-einstellungen.json`; der allererste kommt vom ★ Hauptkonto. Neue Profile und frisch von GTA
  angelegte Dateien bekommen nur den Stand. Angefasst werden NUR zwei Dateien:
  `control\user.xml` (Tasten) ganz. Aus `pc_settings.bin` nur die Werte der echten Menü-Einstellungen,
  in die eigene Datei des Profils – die Datei enthält auch Zeitstempel und Kennungen des Kontos;
  sie ganz zu kopieren führt zu „Dein Spielstand konnte nicht von den Rockstar-Cloud-Servern
  heruntergeladen werden“. Fehlt sie, legt GTA sie selbst an. Originale beim ersten Mal in
  `Daten\konten-sicherung`. Spielstände, `cfg.dat`, Caches usw. bleiben unberührt; die Grafik gilt eh für alle.
- ★ Hauptkonto: Steam Input + Startoptionen für GTA (`localconfig.vdf`) gelten für alle Konten – übertragen
  nur, solange Steam zu ist (beim Wechsel).
- Welcher GTA-Profilordner zu welchem Konto gehört, merkt sich der Hub, während GTA läuft.
- Namen, Hauptkonto, Vormerkung, Zähler: `Daten\hub.ini`.

## Ordner

```
GTA-Hub.pyw     Hauptskript
Lib/            Bausteine (Fenster, Bilderkennung, Eingaben, Hook, Sprache …)
Module/         Cashflow, Arena War, Makros, Crew, Autos, Konten, GTA-Start, GTA-Fenster, GTA-Einstellungen, GTA-Ton
Daten/          deine Einstellungen + Protokoll (nicht im Repo)
```

Beim ersten Start übernimmt der Hub einmalig deine Daten aus dem alten AutoHotkey-Hub (`..\GTA-Hub\Daten`)
(Arena-War-INIs, Spielerliste, GTA-Einstellungen, Sprache). Protokoll: `Daten\hub-protokoll.txt`.

## Neu einrichten

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
```

Das FindText-Werkzeug (Spieler-Strings erfassen) liegt in `Lib\FindTextV1.ahk` und braucht AutoHotkey v1.
