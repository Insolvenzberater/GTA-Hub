# GTA Hub

🇬🇧 [English](README.md)

**Dein Begleiter für GTA Online am PC.** Crew-Chat direkt im Spiel, alle Garagen auf einen Blick, Makros,
Kontowechsel und ein Editor für jede Tastenfolge – alles in einem Fenster, für **GTA V Enhanced** auf Steam.
Oberfläche auf Deutsch und Englisch (unten links **DE | EN**).

<p align="center">
  <img src="docs/de-chat.jpg" width="640" alt="Crew-Chat als Overlay über GTA">
  <br><sub>Der Discord-Kanal deiner Crew als Overlay über GTA – mit T antworten, ohne das Spiel zu verlassen</sub>
</p>

## Highlights

### 💬 Crew-Chat im Spiel

Der Hub spiegelt den Discord-Kanal deiner Crew und legt ihn im GTA-Stil über das Spiel – ohne dunklen Kasten,
mit Kontur, damit er auf jedem Hintergrund lesbar bleibt.

- **Mitlesen:** neue Nachrichten blenden ein und bleiben eine Minute voll sichtbar, dann werden sie grau. Namen erscheinen in ihrer
  Discord-Rollenfarbe, mehrere Nachrichten hintereinander hängen wie in Discord unter einem Namen.
- **Schreiben mit T:** ↑/↓ wählt eine Nachricht zum Antworten (echte Discord-Antwort), @ + Tab ergänzt Namen,
  Erwähnungen leuchten blau, Enter schickt ab. Hinter dem Chat liegt dabei eine leichte dunkle Fläche.
- **Zurückblättern:** ↑, Bild↑ oder das Mausrad holen ältere Nachrichten, ganz oben lädt Discord nach.
- **In zwei Klicks eingerichtet:** „Jetzt einrichten“ öffnet ein Discord-Fenster, dort meldest du dich an (am einfachsten
  per QR-Code) und klickst deinen Crew-Kanal an, dann „Diesen Kanal nehmen“ – fertig. Weitere Kanäle kommen per Link dazu.
- **Läuft unsichtbar im Hintergrund:** in der Discord-App kannst du dabei machen, was du willst. Den passenden Browser
  dafür sucht sich der Hub selbst (Windows bringt Edge mit) und nutzt ein eigenes Profil – dein normales bleibt
  unberührt. Läuft GTA nicht, ruht der Chat und spart Strom.
- **Kein Bot, kein Discord-Token:** der Hub liest wie ein Screenreader (Windows-Bedienungshilfen) und tippt wie du.

### 🤝 Crew-Lobby beitreten und Commends

<p align="center"><img src="docs/de-crew.png" width="760" alt="Seite Overlay"></p>

- **Crew-Lobby beitreten:** ein Klick oder F10 – der Hub drückt „Beitreten“ an der neuesten offenen GTA-Einladung in
  deiner Discord-App und bestätigt danach die Beitrittsfrage in GTA. Discord kommt dabei nicht nach vorne, deine Maus
  bleibt, wo sie ist, und danach steht die App wieder im vorigen Kanal. Ist keine Einladung offen, bietet er an, im Chat
  nach einer zu fragen. Ist GTA zu, startet es über die Einladung. Braucht die Discord-App.
- **Chat-Töne:** über GTA ein sehr leiser Tropfen bei neuen Nachrichten und zwei klare Kristall-Glocken, wenn dich
  jemand erwähnt oder dir antwortet – in Stereo mit kleinem Raumhall. Eigene Nachrichten klingen nicht. Auf der Seite Overlay öffnet „🔔 Töne & Bilder“ eine Karte direkt im Hub: Töne und Server-Smileys/Bilder an- und ausschalten, und für neue Nachrichten, Erwähnungen und Helfer-Gesuche nebeneinander den Ton wählen – Klick wählt und spielt vor, ▶ spielt nur vor. Zur Wahl: Tropfen, Kristall und Ruf im Auswahlfeld sowie eigene WAV/MP3-Töne je Spalte (bleiben nur bei dir); stumm schaltet der Schalter oben in jeder Spalte. Über jeder Spalte stellt ein Regler die Lautstärke ein (beim Loslassen spielt der Ton zur Probe).
- **Abgeschickt = sofort zu sehen:** was du über T schickst, steht gleich unten im Chat – blass mit kleiner Ladeschnecke –, bis es wirklich im Kanal angekommen ist. Dann wird es zur normalen Nachricht, an der richtigen Stelle im Verlauf. Klappt das Senden nicht, verschwindet sie wieder.
- **Helfer-Gesuche im Chat:** Nachrichten wie „LF3 coke“, „lf 1-2 weed“ oder „can we sell acid lab?“ bekommen einen
  kleinen bernsteinfarbenen Chip „SUCHT HILFE“ und einen leisen Schimmer, dazu einen eigenen Ton („Ruf“, unter 🔔 Töne & Bilder
  wählbar). Eingebaut sind Tropfen, Kristall und Ruf (je Spalte ein Auswahlfeld) – eigene WAV/MP3-Töne lassen sich beliebig hinzufügen, jede Spalte hat ihre eigenen; Dateien lassen sich auch aus dem Explorer auf eine Spalte ziehen.
- **Hinweise nie am Mauszeiger:** mit GTA vorne kommt ein Hinweis als Karte über GTA (Stil der Commend-Karte), sonst
  unten im Hub-Fenster. Auch die Erklärungen der Knöpfe (Maus darüber) stehen dort statt an der Maus.
- **Bilder im Chat:** gepostete Bilder erscheinen als Vorschau direkt im Chat – mehrere in einer Nachricht nebeneinander wie in Discords Raster (etwa 5 Zeilen hoch, mit T größer).
  Der unsichtbare Browser fotografiert jedes Bild einmal ab, solange es zu sehen ist (`Daten\Anhaenge`, die neuesten
  400 bleiben liegen). Schalter: 🔔 Töne & Bilder, „Server-Smileys & Bilder“.
- **Chat bleibt beim Raustabben:** das Chat-Overlay bleibt über GTA stehen, auch wenn ein anderes Fenster vorne ist –
  weg nur, wenn GTA minimiert ist oder ein anderes Fenster über der Chat-Fläche liegt.
- **Server-Smileys:** die eigenen Discord-Smileys des Servers (:kekw: …) erscheinen als echtes Bild im Chat – der
  Hub fotografiert jedes einmal aus dem unsichtbaren Browser ab (liegt in `Daten\Smileys`, bleibt bei dir). Danach findet er dasselbe Smiley im
  Zwischenspeicher des unsichtbaren Browsers und nimmt die scharfe Fassung (bis 128 px, vom öffentlichen Discord-CDN).
  Nachrichten nur aus Smileys zeigen sie groß. Bis ein Smiley einmal zu sehen war, steht ein passendes normales da. Schalter unter 🔔 Töne & Bilder.
- **Karten-Overlay:** eine Webseite (z. B. eine Sammel-Karte mit Cloud-Speicher) bei T links neben dem Chat,
  angeheftet als Minimap über GTA. Ein Schalter macht das ganze Modul an oder aus, samt Minimap. Welcher Teil der
  Seite zu sehen ist, stellst du auf der Seite Overlay mit „✂ Bereich einstellen“ ein (über einem Bild der ganzen
  Seite). Den Minimap-Ausschnitt kannst du auch bei T mit „✂ Ausschnitt“ in der schlanken Leiste über der Karte ändern.
- **Crew lesen:** liest die Spielerliste in GTA und schreibt für alle in deiner CEO/MC eine fertige
  `/commend`-Zeile zum Kopieren.
- **Lobby beitreten (F10 oder Knopf):** oben in GTA steht dieselbe Karte wie beim Commenden – mit Ladeschnecke und dem
  aktuellen Schritt, danach das Ergebnis („Lobby beigetreten“, „Schon in der Lobby“, „Einladung ist abgelaufen“ …) mit Ton.
- **Commenden (F11 oder Knopf):** schon währenddessen steht oben in GTA die Karte mit drehender Ladeschnecke und dem aktuellen Schritt; danach erscheint dort das Ergebnis mit Rahmen – grün mit ✓ und einem sanften,
  freudigen Ton, wenn es gesendet wurde, grau mit neutralem Ton, wenn nicht (mit Grund).
- **Dein Name in GTA ist dein Rockstar-Name**, nicht der Steam-Name: der Hub liest ihn, während GTA läuft, aus dem Log
  des Rockstar Launchers und merkt ihn sich je Steam-Konto. Er steht oben links und damit findet der Hub dich in der
  Spielerliste.

### 🚗 Alle Garagen auf einen Blick

<p align="center"><img src="docs/de-autos.png" width="760" alt="Seite Autos mit aufgeklappter Garage"></p>

- **Garagen scannen:** der Hub geht über das Interaktionsmenü durch jede Garage und liest alle Stellplätze mit
  der Windows-Texterkennung ein – auch leere Plätze, Etagen und Spezialgaragen (Firmengaragen, Nachtclub,
  Arenawerkstatt, Villen …). Vorher muss nichts angelegt werden.
- **Anfordern:** Auto wählen, Doppelklick – der Hub ruft über das Handy den Mechaniker an, geht zur richtigen
  Garage und bestellt genau dieses Auto. Vorher prüft er, dass wirklich Garage und Auto stimmen.

### 🛠️ Jede Tastenfolge, jedes Timing

<p align="center"><img src="docs/de-debug.png" width="760" alt="Debug-Seite mit aufgeklappter Tastenfolge"></p>

- Alle Abläufe des Hubs als Liste: Taste, Anzahl, Halten und Pause je Schritt, in echten Millisekunden.
- Schritte ändern, hinzufügen, verschieben – gilt ab dem nächsten Ablauf. Zwei Sätze für 60 und 120 FPS.
- **Testen:** Schritte ankreuzen, „Wie oft“ eintragen, senden. Ein Fortschrittsbalken zeigt mit Strichen und
  Aufleuchten, wann welcher Schritt kommen sollte.

### 👥 Konten und 🖥️ Fensterplatz

<table>
  <tr>
    <td><img src="docs/de-konten.png" alt="Seite Konten"></td>
    <td><img src="docs/de-fenster.png" alt="Fensterplatz in den Einstellungen"></td>
  </tr>
  <tr>
    <td><b>Kontowechsel</b> ohne Passwort: Steam umstellen, GTA starten – fertig. Einstellungen und Tasten
      gelten für alle Profile.</td>
    <td><b>Fensterplatz:</b> zieh GTA in der Ansicht deiner Monitore dahin, wo es im Fenstermodus hin soll.</td>
  </tr>
</table>

### Außerdem

| | |
|---|---|
| **Makros** | F1 Snacks, F2 Panzerung, F3 Auto einlagern, F5/F6 Sparrow, M3 (mittlere Maustaste) oder am Controller die Home-Taste (Xbox-Taste) = GTA Instant Stop. Nur aktiv, wenn GTA läuft. |
| **Vollbild / Fenster** | Ein Klick schaltet GTA zwischen randlosem Vollbild und Fenster 1024 × 768 um (über GTAs eigenes Menü). |
| **GTA stumm / minimieren** | Knöpfe in der Seitenleiste – stumm nur für GTA, im Windows-Lautstärkemixer. |
| **Einstellungen** | Alles auf einer Seite: links GTA-Grafik und alle Werte der `settings.xml` (sicher im Hub, nach jedem Hub-Start wiederhergestellt), rechts der Hub (Updates, Fenstergröße, Cloud-Sicherung) und der Platz des GTA-Fensters beim Cashflow. Das Hub-Fenster hat eine eigene Titelleiste (ziehen, Doppelklick = maximieren) und lässt sich frei am Rand ziehen oder auf 860 × 620, 1600 × 900 bzw. 1920 × 1080 stellen. |
| **Updates** | Der Hub sucht beim Start, jede Stunde und beim Wechsel in den Hub (höchstens alle 10 Minuten) nach einer neuen Version und lädt sie still im Hintergrund. Dann steht links „Neue Version verfügbar“: ein Klick, Ladebalken, kurzer Neustart – danach zeigt „Was ist neu?“ die Änderungen. Läuft gerade ein Skript, wartet das Update. Geht etwas schief, bleibt deine alte Version. In den Einstellungen gibt es auch „Automatisch“. |

<details>
<summary><b>Reiter Skripte: Cashflow, Arena-Grind und Anti-Save</b> (gegen Rockstars Nutzungsbedingungen)</summary>

Alle drei liegen im Reiter **Skripte**. Cashflow und Arena-Grind automatisieren GTA Online, während du nicht
davor sitzt, Anti-Save ist ein Exploit. Das verstößt gegen Rockstars Nutzungsbedingungen – Nutzung auf eigenes
Risiko. Arena-Grind und Anti-Save liegen dort als Baustelle („WIP“), lassen sich aber weiter öffnen und starten.
Der Controller-Modus (Cashflow über einen virtuellen Xbox-Controller statt der Tastatur) ist dort eine eigene Kachel.

- **Cashflow** (braucht GTA+): schickt alle 50 Minuten Personal los, leert Safes und verhindert den AFK-Kick.
  Leere Safes und beschäftigtes Personal erkennt der Hub per Texterkennung und überspringt sie. GTA kommt nur
  für einen Durchgang nach vorne und ist dazwischen minimiert und stumm – mit „Fenster beim AFK“ erscheint es
  dabei nur klein auf dem zweiten Monitor. „Einmal einsammeln“ macht einen Durchgang und erinnert, wenn es wieder fällig
  ist. Startet GTA bei Bedarf selbst und nach einem Absturz neu.
- **Arena-Grind:** Arena War mit 2–3 Konten, läuft im Hub mit, gespeicherte Spielerliste.
- **Anti-Save:** eine Firewall-Regel hält GTA vom Speicher-Server fern, damit du ein Heist-Finale wiederholen
  kannst. Ablauf und Heist-Liste stehen auf der Seite. Häufige Nutzung kann laut VaultOps zu Maßnahmen gegen
  das Konto führen.

</details>

## Voraussetzungen

- Windows 10/11, GTA V Enhanced auf Steam (Epic geht zum Starten, nicht für den Kontowechsel)
- Python 3.12 – installiert das Setup selbst, wenn es fehlt
- **Steam Input muss für GTA an bleiben** (Steam → GTA V Enhanced → Eigenschaften → Controller), sonst kommt der
  virtuelle Controller nicht im Spiel an
- Für den Controller-Modus: der Treiber **ViGEmBus** – der Installer liegt in `Lib/`, der Hub bietet ihn an
- Texterkennung (Safes, Personal, Crew, Autos): die in Windows eingebaute OCR mit der Sprache Deutsch – bei
  deutschem Windows schon da. Gemacht für GTA auf Deutsch.
- Für den Crew-Chat nichts weiter (fehlt ein passender Browser ganz, bietet der Hub Google Chrome an), fürs Beitreten
  mit F10 die Discord-App

## Einrichten und starten

1. Unter [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) die Datei **`GTA-Hub-….zip`** laden
   und entpacken, z. B. nach `Dokumente\GTA-Hub`.
2. Doppelklick auf **`Setup.cmd`**. Fragt Windows „Der Computer wurde durch Windows geschützt“: „Weitere
   Informationen“ → „Trotzdem ausführen“.
3. Sprache wählen, Haken setzen, **Installieren**. Das Setup holt Python 3.12 (falls es fehlt), legt die Umgebung
   `.venv` an, installiert alle Pakete und legt die Verknüpfung **GTA Hub** mit Logo ins Startmenü (und auf Wunsch
   auf den Desktop). Mit „Mit Windows starten“ startet der Hub bei jeder Anmeldung unsichtbar im Tray – ohne
   Admin-Rückfrage.
4. Ab jetzt startest du den Hub über die Verknüpfung **GTA Hub** – nicht über `GTA-Hub.pyw`.

<img src="docs/de-setup.png" width="460" alt="Setup">

<details>
<summary>Von Hand (für Entwickler)</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

</details>

- Beim ersten Öffnen zeigt der Hub die Seite **Konten** (was gerade los ist), danach immer die zuletzt offene Seite.
- Der Hub startet sich als Admin neu (die Eingabe-Sperre braucht das) – Windows fragt einmal nach.
- `GTA-Hub.pyw /hintergrund` startet unsichtbar, nur mit Tray-Symbol (für den Windows-Autostart).
- Deine Daten (Einstellungen, Protokoll, Spielerliste, Kontonamen) liegen in `Daten/` – der Ordner ist nie im Repo.
- Solange ein Skript läuft, bleibt der PC wach (Bildschirme dürfen ausgehen).
- Läuft schon ein Hub, übernimmt der neue nur, wenn der alte gerade nichts tut. Sonst zeigt sich der laufende
  Hub, und nichts wird unterbrochen.
- Der alte AutoHotkey-Hub darf nicht gleichzeitig laufen. Beim ersten Start übernimmt der Hub einmalig dessen
  Daten aus `..\GTA-Hub\Daten`.

## Tasten

| Taste | Wirkung |
|---|---|
| F1 F2 F3 F5 F6 | Makros (nur wenn GTA läuft und die Makros an sind) |
| M3 (mittlere Maustaste) | GTA Instant Stop (F5, Esc) – nur wenn GTA vorne ist, sonst normaler Klick |
| Controller Home-Taste | GTA Instant Stop – die Xbox-Taste in der Mitte (Xbox-Controller, XInput), nur wenn GTA vorne ist. Öffnet Steam oder Game Bar dabei ein Overlay, dort die Taste abschalten |
| T | Crew-Chat: schreiben (nur mit GTA vorne und Kanal-Spiegel an; Umschalt+T bleibt normal) |
| F8 | Cashflow einmal einsammeln, wie der Knopf „Einmal einsammeln“ (nur mit GTA vorne; Ton hoch = geht los, doppelt = noch nicht fällig, Erinnerung gestellt; tief = geht gerade nicht) |
| F9 | Anti-Save aus – nur solange Anti-Save an ist (Ton runter = aus, tief = Fehler) |
| F2 | Panik, solange Arena-Grind läuft: GTA + Skript zu |
| Esc 1 s halten | Laufendes Skript abbrechen – solange Maus und Tastatur gesperrt sind |
| Umschalt+F11 | Hub öffnen bzw. wieder weg und zurück zu GTA |
| Umschalt+F12 | Hub neu starten (nicht, während etwas läuft) |

<details>
<summary><b>Crew-Chat: alle Bedienelemente</b></summary>

| Im Chat (nach T) | Wirkung |
|---|---|
| ↑ / ↓ | Nachricht zum Antworten wählen, über die gezeigten hinaus in ältere blättern |
| Bild↑ / Bild↓, Mausrad | 5 Nachrichten auf einmal blättern (egal wo der Mauszeiger steht) |
| Rechtsklick auf eine Nachricht | antworten (nochmal = doch nicht) |
| Klick auf eine Nachricht | @Name an der Schreibstelle einfügen |
| @ + Tab | Namen ergänzen, nochmal Tab = nächster Treffer |
| Enter | senden – nur in den gemerkten Crew-Kanal, Slash-Befehle sind gesperrt |
| Esc, Klick daneben, Alt+Tab | Eingabe schließen, zurück nach unten |

- „• • • N neuere ↓“ unten zeigt, dass du hochgeblättert bist.
- Gesendet wird, indem der Hub das unsichtbare Browserfenster kurz nach vorne holt, ins leere Discord-Eingabefeld
  tippt und Enter drückt. Ist das Feld nicht leer oder der Kanal ein anderer, sendet er nichts und sagt warum.

</details>

<details>
<summary><b>Eingabe-Sperre</b></summary>

Solange ein Skript Tasten an GTA schickt (Arena-Grind, ein Cashflow-Durchgang, die Anti-AFK-Bewegung, Autos,
Debug-Test), kommt keine echte Taste und keine Mausbewegung an – du kannst es nicht aus Versehen stören. Nur
was der Hub selbst schickt, geht durch. In den Wartezeiten dazwischen sind Maus und Tastatur frei.
**Esc 1 Sekunde halten** gibt alles frei und bricht ab: Cashflow wird ganz normal gestoppt (nicht pausiert),
Arena-Grind wird beendet. Strg+Alt+Entf geht immer.

</details>

<details>
<summary><b>Anti-Save im Detail</b></summary>

Windows-Firewall-Regel `GTA-Hub-Anti-Save`: blockt ausgehend `192.81.241.171`. Der Hub prüft, ob die Regel
steht und die Windows-Firewall an ist, schaltet sie von selbst ab, wenn GTA oder der Hub zu ist, und erinnert
per Ton, wenn sie länger als 10 Minuten an ist. Solange sie an ist, zeigt ein kleines rotes Overlay
„ANTI-SAVE AN“ (nimmt GTA nie den Fokus).

F9 aus, während GTA läuft: der Hub fragt auf dem Monitor von GTA „Schließen + neu starten / Schließen – GTA
bleibt aus / Nicht schließen“. Beim Schließen bleibt die Sperre an, bis GTA wirklich zu ist. Dann wird der
GTA-Profilordner des angemeldeten Kontos geleert (nie der des ★ Hauptkontos) – hinein kommen nur dessen
Einstellungen (Pausenmenü und Tasten). Ablauf Stand Dezember 2026 laut VaultOps (gtao-heist-toolkit) und
r/gtaglitches – steht im Reiter.

</details>

<details>
<summary><b>Konten im Detail</b></summary>

Das GTA-Konto (Rockstar) hängt fest am Steam-Konto – wechseln heißt Steam umstellen. Wie beim
TcNo-Kontowechsler: Steam beenden, `AutoLoginUser` (Registry) und `AutoLogin` in `config\loginusers.vdf` auf das
Konto setzen, Steam neu starten (über den Explorer, also nicht als Admin). Kein Passwort – geht nur mit Konten,
die Steam mit „Angemeldet bleiben“ gespeichert hat.

- Feld „Steam-Konto“ oben links: Klick öffnet die Auswahl, „Alle Konten ansehen …“ die Übersicht.
- Gewechselt wird nur nach Bestätigung: „Jetzt neu starten“ schließt alles von GTA, stellt Steam um und startet
  GTA. „Später“ wechselt beim nächsten GTA-Start über den Hub. Nur Steam, nicht Epic.
- Steam-Fenster, die beim Start aufgehen, gehen wieder zu wie mit dem X, sobald der Rockstar Launcher da ist –
  Steam läuft im Tray weiter. Was vorher schon offen war, bleibt offen.
- **GTA-Einstellungen für alle Profile:** was du in irgendeinem Profil im Spiel änderst (Pausenmenü, Tasten),
  übernimmt der Hub in alle anderen, sobald GTA zu ist. Angefasst werden nur zwei Dateien: `control\user.xml`
  (Tasten) ganz, und aus `pc_settings.bin` nur die Werte der echten Menü-Einstellungen – die Datei enthält auch
  Zeitstempel und Kennungen des Kontos, sie ganz zu kopieren führt zu „Dein Spielstand konnte nicht von den
  Rockstar-Cloud-Servern heruntergeladen werden“. Spielstände, `cfg.dat`, Caches usw. bleiben unberührt.
  Originale beim ersten Mal in `Daten\konten-sicherung`.
- ★ Hauptkonto: Steam Input und Startoptionen für GTA gelten für alle Konten (übertragen, solange Steam zu ist).

</details>

<details>
<summary><b>Nacht-Extras</b> (auf den Seiten Cashflow und Arena-Grind)</summary>

| Häkchen | Beim Skript-Start | Beim Stoppen |
|---|---|---|
| Lüfter leise | FanControl auf Profil `NACHTMODUS` | zurück auf `userConfig` |
| Licht aus | Wallpaper Engine zu, SignalRGB an (Profil „alles aus“) | SignalRGB wieder zu |

Zurückgestellt wird nur, was wirklich umgestellt wurde – und erst, wenn kein laufendes Skript es mehr angehakt hat.

</details>

<details>
<summary><b>Technik</b></summary>

| Aufgabe | Lösung |
|---|---|
| Oberfläche | PySide6 (Qt 6), Tray, Overlays |
| Bilderkennung | NumPy + OpenCV `matchTemplate` – rechnet FindText 1:1 nach |
| Texterkennung | die in Windows eingebaute OCR (`Windows.Media.Ocr`) über einen kleinen unsichtbaren PowerShell-Helfer (`Lib/ocr.ps1`); liest das GTA-Fenster im Hintergrund (`PrintWindow`) |
| Crew-Chat | Windows-Bedienungshilfen (UI Automation über comtypes) im unsichtbaren Browserfenster bzw. in der Discord-App |
| Eingaben | Win32 `SendInput` per ctypes, markiert, damit der eigene Tastatur-Hook sie ignoriert |
| Tastenkürzel | eigener Low-Level-Hook (`WH_KEYBOARD_LL`), hängt sich neu ein, sobald GTA vorne ist |
| Eingabe-Sperre | Low-Level-Hooks für Tastatur und Maus schlucken alles Unmarkierte, dazu `BlockInput` während des Sendens |
| Controller | ViGEmBus + `ViGEmClient.dll` |
| GTA stumm | pycaw (Windows-Audio-Sitzungen, nur GTA) |
| Wartezeiten | echte Millisekunden (Halten = Taste runter bis hoch, Pause = hoch bis zur nächsten); Standardwerte in `Lib/timings.py`, deine Änderungen in `Daten\timings.json` |

```
GTA-Hub.pyw     Hauptskript
Lib/            Bausteine (Fenster, Overlay, Bilderkennung, Texterkennung, Eingaben, Hook, Sprache …)
Module/         Crew, Kanal-Spiegel, Autos, Cashflow, Arena War, Makros, Konten, GTA-Start, GTA-Fenster …
docs/           Bilder für dieses README
Daten/          deine Einstellungen + Protokoll (nicht im Repo)
```

Das FindText-Werkzeug (Spieler-Strings für Arena-Grind erfassen) liegt in `Lib\FindTextV1.ahk` und braucht
AutoHotkey v1. Die alte AutoHotkey-Fassung gibt es noch unter dem Tag
[`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

</details>

## Hinweis

Nutzung auf eigenes Risiko. Das Automatisieren von GTA Online kann gegen Rockstars Nutzungsbedingungen
verstoßen. Dieses Projekt hat nichts mit Rockstar Games oder Take-Two Interactive zu tun.

## Danke

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) und
  [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) von Nefarius Software Solutions e.U. – virtueller Controller
- FindText von FeiYue (AutoHotkey-Forum) – Bilderkennung, in Python nachgebaut
- [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw),
  [comtypes](https://github.com/enthought/comtypes)

## Lizenz

[MIT](LICENSE)
