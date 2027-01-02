# GTA Hub

<p align="center">
  <img src="docs/banner.png" width="100%" alt="GTA Hub">
</p>

<p align="center">
  <a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest"><img src="https://img.shields.io/github/v/release/Insolvenzberater/GTA-Hub?style=flat-square&label=Version&color=34d399" alt="Version"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-22c3dd?style=flat-square" alt="Windows 10 | 11">
  <img src="https://img.shields.io/badge/GTA%20V-Enhanced-22c3dd?style=flat-square" alt="GTA V Enhanced">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-34d399?style=flat-square" alt="MIT"></a>
</p>

<p align="center"><b><a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest">⬇ Herunterladen</a></b> · 🇬🇧 <a href="README.md">English</a></p>

**Dein Begleiter für GTA Online am PC.** Crew-Chat direkt im Spiel, alle Garagen auf einen Blick, Makros,
Kontowechsel und ein Editor für jede Tastenfolge – alles in einem Fenster, für **GTA V Enhanced** auf Steam.
Oberfläche auf Deutsch und Englisch (unten links **DE | EN**).

<p align="center">
  <img src="docs/de-chat.jpg" width="760" alt="Crew-Chat als Overlay über GTA">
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
- **In zwei Klicks eingerichtet:** „Discord einrichten“ öffnet ein Discord-Fenster, dort meldest du dich an (am einfachsten
  per QR-Code) und klickst deinen Crew-Kanal an, dann „Diesen Kanal nehmen“ – fertig. Mit „Aus Discord wählen“ (hinter „⋯“)
  kommen weitere Kanäle, Gruppen und Direktnachrichten dazu, gewechselt wird oben in der Liste.
- **Läuft unsichtbar im Hintergrund:** in der Discord-App kannst du dabei machen, was du willst. Den passenden Browser
  dafür sucht sich der Hub selbst (Windows bringt Edge mit) und nutzt ein eigenes Profil – dein normales bleibt
  unberührt. Läuft GTA nicht, ruht der Chat und spart Strom.
- **Kein Bot, kein Discord-Token:** der Hub liest wie ein Screenreader (Windows-Bedienungshilfen) und tippt wie du.

### 🤝 Crew-Lobby beitreten und commenden

<p align="center"><img src="docs/de-crew.png" width="760" alt="Seite Overlay mit dem Crew-Chat"></p>

- **Beitreten (F10):** der Hub drückt „Beitreten“ an der neuesten offenen GTA-Einladung in deiner Discord-App und
  bestätigt die Frage in GTA. Discord bleibt im Hintergrund, deine Maus bleibt, wo sie ist. Keine Einladung offen? Dann
  bietet er an, im Chat nach einer zu fragen. Ist GTA zu, schaltet der Knopf im Hub erst den Chat ein und sucht dort.
- **GTA betritt gerade schon eine Sitzung?** Dann klickt der Hub nicht auf die Einladung, sondern sagt dir Bescheid.
- **Sitzung voll?** Der Hub lehnt die GTA-Warteschlange ab, wartet, bis weniger als 30 Spieler drin sind, und versucht es
  dann mit einem Ton neu. Nochmal F10 bricht das Warten ab.
- **Discord zeigt noch „Beigetreten“?** Der Hub vergleicht mit der Spielerliste in GTA. Bist du längst woanders, wartet er
  bis zu zwei Minuten, bis Discord den Knopf freigibt, und tritt dann bei.
- **Commenden (F11):** liest die Spielerliste in GTA und schickt den `/commend` für alle in deiner CEO/MC. Wer in Discord anders heißt, den findet der Hub oft selbst über den Benutzernamen und merkt ihn sich. Sonst trägst du ihn einmal hinter „⋯“ neben Commend ein, und der Hub holt den Commend gleich nach.
- **Du siehst immer, was passiert:** eine kleine Karte über GTA zeigt den aktuellen Schritt und danach das Ergebnis, mit
  Ton.
- **Helfer-Gesuche fallen auf:** „LF3 coke“ oder „can we sell acid lab?“ bekommen einen goldenen Rahmen mit
  „SUCHT HILFE“ und einen eigenen Ton; Antworten an dich bekommen einen sanften Schimmer.
  Beides ist eingerückt und hat links ein eigenes Symbol.
- **Bilder, Server-Smileys und GIFs** erscheinen direkt im Chat, GIFs klein und bewegt. Jedes davon lässt sich unter
  „Töne & Bilder“ einzeln ausschalten.
- **Screenshot mitschicken:** Kamera im Eingabefeld anklicken, Bereich in GTA aufziehen, Enter. Der Chat ist nie mit auf
  dem Bild. Strg + V mit einem Bild in der Zwischenablage geht auch.
- **Server-Smileys verschicken:** auf das Gesicht im Eingabefeld klicken oder `:kek` tippen und Tab drücken. Zur Auswahl
  stehen alle, die dein Konto auf dem Server verschicken darf.
- **Crew-Ränge (HeistTeams):** Ein Abzeichen neben dem Namen zeigt den Rang, wer noch keinen hat, ist „Neuling“. Bei Namen mit Sonderfarbe öffnet der Hub
  einmal das Profil im unsichtbaren Browser und liest die Rollen – nur in ruhigen Momenten, nie während du spielst.

<details>
<summary><b>Mehr zu Chat, Tönen und Karte</b></summary>

- **Töne:** ein sehr leiser Tropfen bei neuen Nachrichten, zwei Kristall-Glocken, wenn dich jemand erwähnt oder dir
  antwortet. Unter „Töne & Bilder“ wählst du Ton und Lautstärke getrennt für Nachrichten, Erwähnungen und
  Helfer-Gesuche – Tropfen, Kristall, Ruf oder eigene WAV/MP3-Dateien (bleiben nur bei dir). Eigene Nachrichten klingen
  nicht.
- **Abgeschickt = sofort zu sehen:** deine Nachricht steht gleich im Chat, blass mit kleiner Ladeschnecke, bis sie
  wirklich im Kanal angekommen ist. Klappt das Senden nicht, verschwindet sie wieder.
- **Bilder:** mehrere in einer Nachricht stehen wie in Discord nebeneinander, mit T größer. Der unsichtbare Browser
  fotografiert jedes ab, solange es zu sehen ist (`data\Attachments`, die neuesten 400 bleiben liegen).
- **Server-Smileys:** einmal aus dem unsichtbaren Browser abfotografiert (`data\Emojis`), danach durch die scharfe
  Fassung vom öffentlichen Discord-CDN ersetzt. Bis dahin steht ein passendes normales da.
- **Chat bleibt beim Raustabben:** weg ist er nur, wenn GTA minimiert ist oder ein anderes Fenster über der Chat-Fläche
  liegt. F7 klappt ihn ganz ein.
- **Karten-Overlay:** eine Webseite (z. B. eine Sammel-Karte) bei T neben dem Chat, angeheftet als Minimap über GTA.
  „Bereich einstellen“ (Seite Overlay, hinter „⋯“ bei der Karte) wählt den sichtbaren Teil, „✂ Ausschnitt“ über der Karte die Minimap.
- **Hinweise nie am Mauszeiger:** mit GTA vorne kommen sie als Karte über GTA, sonst unten im Hub-Fenster.
- **Dein Name in GTA ist dein Rockstar-Name**, nicht der Steam-Name: der Hub liest ihn aus dem Log des Rockstar
  Launchers und merkt ihn sich je Steam-Konto.

</details>

### 🚗 Alle Garagen auf einen Blick

<p align="center"><img src="docs/de-cars.png" width="760" alt="Seite Autos mit aufgeklappter Garage"></p>

- **Auto anklicken:** oben erscheinen Bild, Werte und Stellplatz. Der Hub lädt nur die Bilder der Autos, die du anklickst,
  aus der öffentlichen [Fahrzeugliste der FiveM-Doku](https://docs.fivem.net/docs/game-references/vehicle-references/vehicle-models/) und
  für die neuesten Autos von [GTABase](https://www.gtabase.com/) und aus Bildersammlungen auf GitHub, und merkt sie sich.
- **Garagen scannen** (nur draußen, nicht in Garage, Unternehmen oder Villa): der Hub geht über das Interaktionsmenü durch jede Garage und liest alle Stellplätze mit
  der Windows-Texterkennung ein – auch leere Plätze, Etagen und Spezialgaragen (Firmengaragen, Nachtclub,
  Arenawerkstatt, Villen …). Vorher muss nichts angelegt werden.
- **Reiter „Meine Autos“:** dieselben Autos nach Supersportwagen, Sportwagen, Motorrädern … sortiert, mit Höchstgeschwindigkeit,
  Rundenzeit, Beschleunigung, Bremsweg, Kurvengrip und Preis. Ein Klick auf die Spalte bringt das Beste nach oben,
  „Alle Fahrzeuge“ zeigt auch die, die du noch nicht hast. „Zu haben“ sagt, ob man ein Auto noch kaufen kann, welches
  Unternehmen man dafür braucht, oder ob es nur zeitweise, auf der Straße, als Umbau oder gar nicht zu bekommen ist.
- **Suchfeld:** findet in allen Reitern nach Auto, Marke oder Garage.

<p align="center"><img src="docs/de-classes.png" width="760" alt="Autos nach Klassen mit Höchstgeschwindigkeit"></p>

- **Anfordern:** Auto wählen, Doppelklick (steht ein Modell mehrmals in deinen Garagen, klappt darunter jedes einzeln auf) – der Hub ruft über das Handy den Mechaniker an, geht zur richtigen
  Garage und bestellt genau dieses Auto. Vorher prüft er, dass wirklich Garage und Auto stimmen. Beim ersten Mal fragt er,
  wo der Mechaniker in deinen Handy-Kontakten steht; ändern kannst du das später mit dem Knopf „Mechaniker“.

### 💰 Heist und Einladungen

- **GTA sofort schließen** (Taste Pause, änderbar): beendet GTA im selben Moment, auch mitten in einem Skript. Gedacht für
  Criminal Mastermind, wenn jemand stirbt. Hat GTA schon gespeichert, hilft das nicht mehr.
- **Ton bei GTA-Einladung:** klingelt, wenn dich jemand über Rockstar einlädt, auch wenn GTA hinter einem anderen Fenster
  liegt. Mit „Auch minimiert“ läuft GTA beim Minimieren unsichtbar weiter, sonst gäbe es nichts zu sehen. Steht unter Einstellungen → Hub.
- **Bei T im Fenster links:** der Reiter „Fahrzeuge“ zeigt deine Garagen, ein Klick bestellt das Auto. Kleine Zeichen zeigen, ob es ein Auto, Motorrad oder Fahrrad ist und wie viele Sitze es hat. Ganz oben bestellt ein Klick deine Sonderfahrzeuge übers Interaktionsmenü: Oppressor Mk II, Terrorbyte, Mobile Kommandozentrale, Avenger, Kosatka und LSD-Labor. Leere Garagen sind ausgeblendet.

### 🛠️ Eigene Makros

<p align="center"><img src="docs/de-macros.png" width="760" alt="Hotkeys-Seite mit einem selbst gebauten Makro"></p>

- **Alles auf der Seite Hotkeys:** „＋ Neues Makro“, Namen geben, Taste wählen, Schritte bauen. Es läuft nur, wenn GTA vorne ist.
- **Taste wählen:** Im Tastatur-Bild sind freie Tasten weiß umrandet. Grau benutzt GTA selbst.
- Jeder Schritt hat Taste, Anzahl, Halten und Pause, in echten Millisekunden. Ändern, hinzufügen, verschieben gilt sofort.
- **Testen:** „Makro testen“ schickt es an GTA, angekreuzte Schritte gehen auch einzeln. Ein Fortschrittsbalken zeigt mit Strichen und
  Aufleuchten, wann welcher Schritt kommen sollte.

### ⌨️ GTA-Hotkeys und Grafik

<p align="center"><img src="docs/de-hotkeys.png" width="760" alt="GTA-Hotkeys mit Tastatur-Bild"></p>

- **Tasten ändern, ohne ins Spiel zu müssen:** Aktion und neue Taste anklicken, egal was zuerst. Belegte
  Tasten leuchten, freie sind weiß umrandet. Ein Klick ins Bild zeigt auch alles, was auf einer Taste liegt.
- **Nichts wird still ersetzt:** der Hub zeigt, was sich für andere Aktionen ändert, und übernimmt alles erst mit „Speichern“.
- **F13 bis F24** stehen über der Tastatur, normale Tastaturen haben sie nicht. Dort kannst du Aktionen ablegen, die nie stören sollen.
- **Maus, Kamera, Ton und Grafik:** sortierte Listen wie im GTA-Menü, mit Reglern, Schaltern und Suche. Bei Grafik ist jeder
  Wert der `settings.xml` dabei.
- **Dein alter Wert bleibt sichtbar:** bei Einstellungen wie der Maus-Empfindlichkeit fragt der Hub vor der ersten Änderung,
  markiert den alten Wert auf dem Regler und holt ihn mit einem Klick zurück.
- Alles gilt für alle Profile und kommt in GTA an, sobald GTA zu ist.

### 👥 Konten

<p align="center"><img src="docs/de-accounts.png" width="760" alt="Seite Konten"></p>

- **Kontowechsel ohne Passwort:** Steam umstellen, GTA starten – fertig. Einstellungen und Tasten gelten für alle Profile.

### Außerdem

| | |
|---|---|
| **Makros** | F1 Snacks, F2 Panzerung, F3 Auto einlagern, F4 alle Autotüren öffnen (Alt+F4 geht weiter), F5/F6 Sparrow, M3 (mittlere Maustaste) oder am Controller die Home-Taste (Xbox-Taste) = GTA Instant Stop. Nur aktiv, wenn GTA läuft. Eigene baust du auf der Seite Hotkeys. |
| **Eigene Tasten** | Auf der Seite Hotkeys stehen Makros und Hub-Funktionen in einer Liste und teilen sich ein Tastatur-Bild. Zeile wählen, auf „Taste“ klicken, dann im Bild die neue Taste anklicken oder sie drücken. Gilt sofort. Weiß umrandet = frei, leuchtend = Hub, grau = GTA. Klick auf eine leuchtende Taste zeigt, was darauf liegt. ↺ holt die alte zurück. |
| **Vollbild / Fenster** | Ein Klick schaltet GTA zwischen randlosem Vollbild und Fenster 1024 × 768 um (über GTAs eigenes Menü). |
| **GTA stumm / minimieren** | Knöpfe in der Seitenleiste – stumm nur für GTA, im Windows-Lautstärkemixer. |
| **Chat stumm** | Knopf mit der Sprechblase daneben – nur die Chat-Töne, Nachrichten kommen weiter. |
| **Controller ausschalten** | Die Kachel links zeigt, ob ein echter Controller verbunden ist. Ein Klick schaltet alle sofort aus. Ein Bluetooth-Controller geht nach etwa 15 Sekunden wie immer mit seiner eigenen Taste wieder an (schneller mit einem zweiten Klick), und die Kachel merkt das von selbst. Am Kabel lässt sich ein Controller nicht richtig ausschalten: Den sperrt der Hub, bis du nochmal klickst oder ihn neu einsteckst. |
| **Einstellungen** | Alles auf einer Seite mit Reitern. Drei für **GTA**: Hotkeys, Maus/Kamera/Ton und Grafik. Erst in Ruhe ausprobieren: In GTAs Dateien kommt nichts, bevor du auf „Speichern“ klickst. Dann die Erweiterungen (FanControl, SignalRGB), der Hub selbst (Updates, Fenstergröße, Farbe, Sprache, Hardware-Controller) und die Cloud-Sicherung. Das Hub-Fenster hat eine eigene Titelleiste (ziehen, Doppelklick = maximieren) und lässt sich frei am Rand ziehen oder auf 860 × 620, 1600 × 900 bzw. 1920 × 1080 stellen. |
| **Updates** | Der Hub sucht beim Start, jede Stunde und beim Wechsel in den Hub (höchstens alle 10 Minuten) nach einer neuen Version und lädt sie still im Hintergrund. Dann steht links statt der Versionsnummer ein goldener Knopf „Update“: ein Klick, Ladebalken, kurzer Neustart. „Was ist neu?“ darunter zeigt immer die Änderungen. Von selbst installiert der Hub nichts: nur auf Klick oder mit Umschalt+F12. Läuft gerade ein Skript, geht das erst danach. Geht etwas schief, bleibt deine alte Version. Vor dem Einspielen startet das Update einmal zur Probe; geht das nicht, bleibt deine Version, wie sie ist. Bricht ein Update ab oder startet der Hub nicht mehr, zieht er sich selbst frisch von GitHub, deine Daten bleiben. |

<details>
<summary><b>Seite Skripte: AFK, Cashflow, Arena-Grind, Bot, Anti-Save und Job-Warp</b> (gegen Rockstars Nutzungsbedingungen, Bann möglich)</summary>

In einem neuen Hub ist diese Seite ausgeblendet. Aktivieren kannst du sie unter **Einstellungen → Hub → Skripte**, dort steht
auch, was du damit riskierst. Dazu kommen dann F8, der Reiter „Erweiterungen“ und die Wartezeiten der Skripte in den Einstellungen.

<p align="center"><img src="docs/de-window.png" width="760" alt="Seite Skripte mit dem Reiter AFK"></p>

Alle liegen auf der Seite **Skripte** und bleiben aus, bis du sie startest. AFK, Cashflow, Arena-Grind und Bot automatisieren
GTA Online, während du nicht davor sitzt, Anti-Save und Job-Warp sind Exploits. Das verstößt gegen Rockstars Nutzungsbedingungen
und kann dich dein Konto kosten – Nutzung auf eigenes Risiko. Die Seite ist ein Feld mit fünf Reitern: **AFK**,
**Arena-Grind**, **Bot**, **Anti-Save** und **Job-Warp**. Jeder erklärt oben, wie es abläuft, und hat genau einen hellen Startknopf. Läuft
ein Skript, leuchtet der Schritt, in dem es gerade ist, und aus dem Startknopf wird „Stoppen“.

- **Wo ist GTA?** Unter AFK suchst du aus: **Unsichtbar** (GTA ist mit einem Klick weg vom Bildschirm und läuft trotzdem
  weiter, nach dem Stoppen steht es wieder da wie vorher), **Kleines Fenster** (bleibt klein an einem Platz, den du festlegst)
  oder **Im Vordergrund** (kommt für jede Taste kurz nach vorne, dafür ohne Treiber).
- **AFK** (geht ohne GTA+): hält dich nur online. Alle 45–75 Sekunden (im Hintergrundmodus alle 30–45) bewegt sich deine Figur kurz, eingesammelt wird nichts.
  Du wählst, wie lange (ohne Ende, 1, 2, 4 oder 8 Stunden) und ob GTA danach zugehen soll. Ist GTA zu, startet AFK es mit.
- **Doch rausgeworfen?** Zeigt GTA „Wegen zu langer Untätigkeit aus der Sitzung geworfen“, bestätigen AFK, Cashflow und Bot das
  selbst und gehen zurück zu GTA Online (AFK und Cashflow in eine Einladungssitzung). F10 macht das vor dem Beitreten auch.
- **Cashflow** (braucht GTA+): schickt alle 50 Minuten Personal los, leert Safes und verhindert den AFK-Kick.
  Leere Safes und beschäftigtes Personal erkennt der Hub per Texterkennung und überspringt sie. GTA bleibt
  dabei unsichtbar, nur mit „Im Vordergrund“ kommt es für einen Durchgang nach vorne. „Einmal einsammeln“ macht einen Durchgang und erinnert, wenn es wieder fällig
  ist.
- **GTA-Start von selbst:** Ist GTA zu, startet Cashflow es mit und geht in eine Einladungssitzung – im Hintergrund,
  auf Wunsch gleich als kleines Fenster mit 60 FPS. Klappt mit jeder Auflösung. Stürzt GTA ab oder fliegst du aus GTA
  Online, bringt Cashflow dich zurück und macht weiter.
- **Chat-Pause:** Solange AFK-Cashflow, Arena-Grind oder der Bot läuft, pausiert der Chat und spart Leistung. Danach ist er
  von selbst wieder da.
- **Arena-Grind:** Arena War mit 2–3 Konten, läuft im Hub mit, gespeicherte Spielerliste.
- **Bot:** für Zweit-Konten – nimmt Rockstar-Einladungen an, macht sich in Job-Lobbys bereit, belebt schneller wieder,
  likt Jobs und verhindert den AFK-Kick. Jeder Teil ist ein Modul mit eigenem Schalter, du lässt nur laufen, was du brauchst.
- **Hintergrundmodus:** AFK, Cashflow und die AFK-Bewegung des Bots steuern GTA über einen virtuellen
  Xbox-Controller statt der Tastatur. GTA kommt dafür nie nach vorne, Maus und Tastatur bleiben frei. Wie das geht, steht
  unter [Hintergrundmodus und Steam](#hintergrundmodus-und-steam).
- **Strom sparen (60 FPS):** GTA rechnet auch im Hintergrund mit voller Bildrate. Auf Wunsch stellt der Hub es für AFK
  und Cashflow auf ein kleines Bild mit 60 FPS um und danach zurück. Im Hintergrundmodus ist das von Anfang an eingeschaltet.
- **Anti-Save:** eine Firewall-Regel hält GTA vom Speicher-Server fern, damit du ein Heist-Finale wiederholen
  kannst. Ablauf und Heist-Liste stehen auf der Seite. Häufige Nutzung kann laut VaultOps zu Maßnahmen gegen
  das Konto führen.
- **Job-Warp:** Starte einen Job über die Karte und drück die Taste, sobald du drin bist. Der Hub tritt über Steam einem
  Warp-Bot aus deiner eigenen Liste bei, der Beitritt schlägt absichtlich fehl, und GTA setzt dich dort ab, wo der Job ist. Die Liste
  füllst du selbst: Adresse eines Steam-Profils kopieren und einfügen, der oberste ist zuerst dran. Braucht GTA über Steam und bei Bots,
  mit denen du nicht befreundet bist, eine gemeinsame Steam-Gruppe (solange deine Liste leer ist, öffnet ein Knopf eine mit solchen Bots).
- **Teleporter:** T drücken und im Fenster links ein Ziel aussuchen (am Kopf lässt es sich verschieben). Der Hub sucht das Capture für diesen
  Ort im Pausenmenü unter Online > Jobs, startet es, tritt einem Warp-Bot bei und klickt GTAs Meldungen weg. Er nimmt die Captures, die du im
  Creator gebaut hast, und die, die du gespeichert hast. Andere Jobarten nur, wenn im Titel oder in der Beschreibung TP, Teleport oder Warp
  steht. Titel wie „MC - Weed - Desert“ gruppiert er nach dem ersten Teil. *Neu einlesen* holt alle. Ist kein Bot
  in GTA, startet der Hub keinen Job.

</details>

<details>
<summary><b id="hintergrundmodus-und-steam">Hintergrundmodus und Steam: wie Controller-Eingaben in GTA ankommen, das nicht vorne ist</b></summary>

**Das Problem:** GTA nimmt einen Controller auch an, wenn ein anderes Fenster vorne ist. Steam Input nimmt ihn GTA aber weg:
Steam sieht laufend nach, welches Fenster vorne ist, und lädt dazu eine Belegung. In `Steam\logs\controller_ui.txt` kann man
zusehen:

| Vorne ist | Steam lädt | Kommt in GTA etwas an? |
|---|---|---|
| GTA | die Belegung von GTA (AppID 3240220) | ja |
| ein normales Programm, z. B. Browser oder Discord | die Desktop-Belegung (AppID 413080), oft leer | nein |
| ein Programm mit Adminrechten, z. B. der Hub | nichts („Privileged process“) | ja |

**Die Lösung:** Steam hat einen Befehl, der die Belegung eines Spiels festhält, egal was vorne ist. Du kannst ihn selbst
ausprobieren (Windows+R):

| Befehl | Wirkung |
|---|---|
| `steam://forceinputappid/3240220` | Controller bleibt bei GTA V Enhanced |
| `steam://forceinputappid/0` | zurück: Steam entscheidet wieder selbst |

Eine Anleitung von Valve dazu gibt es nicht, andere Programme wie [Special K](https://github.com/SpecialKO/SpecialK/pull/1)
benutzen den Befehl auch. Ändert Valve etwas daran, geht der Hintergrundmodus nicht mehr, die Tastatur schon.

**Gemessen** (GTA nie vorne, Änderung im GTA-Bild, 0 = nichts passiert):

| GTA | Eingabe | ohne Befehl | mit Befehl |
|---|---|---|---|
| hinter anderen Fenstern | A | 0 | 162 |
| hinter anderen Fenstern | Kamera drehen | – | 43 (ohne Drehen 1) |
| minimiert | Kamera drehen | – | 43 (nur minimieren und wieder zeigen 4) |

**Was der Hub daraus macht:**
- **Hintergrundmodus:** Startet ein Skript, schickt der Hub den Befehl und steckt einen virtuellen Controller ein. Braucht
  ihn kein Skript mehr, steckt er ihn nach ein paar Sekunden wieder aus, damit dein eigener im Spiel ankommt. Beim
  Stoppen, beim Beenden und nach einem Absturz beim nächsten Start stellt er Steam zurück.
- **Eigener Hardware-Controller bleibt bei GTA:** in den Einstellungen unter „Hub“, von Anfang an an. Du spielst mit deinem Controller weiter, während du
  nebenbei Browser oder Discord bedienst. Dafür braucht es keinen Treiber. Schalte es aus, wenn du neben GTA ein anderes
  Spiel mit dem Controller spielen willst.
- **Minimiert reicht nicht:** Ist GTA 120 Sekunden am Stück minimiert, wirft es dich wegen Untätigkeit aus der Sitzung
  (zweimal gemessen: 117 s noch drin, 123 s raus). Eingaben helfen dagegen nicht: Bewegung, Y und Handy, je alle 25 s
  geschickt, endeten alle mit dem Rauswurf. Der Hub stellt ein minimiertes GTA deshalb offen, aber unsichtbar neben
  deine Bildschirme, solange ein Skript läuft. Klickst du es an, rückt es sofort an seinen Platz zurück, danach ist es wieder
  minimiert.

**Was du brauchst:** Steam Input für GTA an, GTA über Steam gestartet und einmalig zwei kostenlose Programme:
**ViGEmBus** ist der virtuelle Controller, **HidHide** versteckt ihn vor allen anderen Spielen. Sie gehören zusammen, der Hub
installiert immer beide. Fehlt eins, bietet er sie beim Einschalten an, danach muss der PC einmal neu starten. Es kommen nur
die Treiber dazu, ohne Startmenü-Einträge, Verknüpfungen oder Updater. Entfernen kannst du sie in Windows unter „Installierte Apps“.
Der Befehl gilt für alle Controller an deinem PC: Solange er aktiv ist, steuert keiner davon den
Desktop oder ein anderes Spiel. Kommt danach etwas durcheinander, hilft `steam://forceinputappid/0`.

**Dein eigener Xbox-Controller** bleibt die ganze Zeit verbunden. Läuft ein Skript, kommt er nicht in GTA an, und du kannst nebenbei
ein anderes Spiel damit spielen. Danach steuert er GTA wieder. GTA hört immer nur auf einen Controller, darum reicht der Hub
deinen an seinen virtuellen weiter, solange GTA läuft. Hast du GTA vorher mit deinem Controller gespielt
und bewegt sich bei AFK dann nichts oder steuert er GTA noch mit, schalte ihn einmal aus und wieder ein. Andere Controller (PlayStation, Switch) reicht der Hub nicht weiter.
Steam meldet ihn einmal, sobald GTA läuft. Die Meldung schaltest du in Steam unter Einstellungen → Benachrichtigungen ab.

Windows 11 lässt sich selbst mit dem Controller bedienen, sobald Taskleiste, Tray, Startmenü oder eine Windows-App vorne ist. Der
virtuelle Controller würde dort mitklicken. Darum nimmt der Hub so einem Fenster vor jedem Druck sofort den Fokus weg, Apps bekommen
ihn kurz danach zurück. Das steht in [`Lib/padguard.py`](Lib/padguard.py).

HidHide lässt nur Steam und GTA an den virtuellen Controller. Der Hub trägt das erst ein, wenn er den Controller einsteckt, und nimmt es
danach wieder heraus, auch nach einem Absturz. Deine echten Controller und eigene Einträge in HidHide fasst er nicht an
([`Lib/hidhide.py`](Lib/hidhide.py)).

Im Code steht alles in [`Lib/steamhold.py`](Lib/steamhold.py).

</details>

## Voraussetzungen

- Windows 10/11, GTA V Enhanced auf Steam (Epic geht zum Starten, nicht für den Kontowechsel)
- Python 3.12 – installiert das Setup selbst, wenn es fehlt
- **Steam Input muss für GTA an bleiben** (Steam → GTA V Enhanced → Eigenschaften → Controller), sonst kommt der
  virtuelle Controller nicht im Spiel an
- Nur für AFK im Hintergrund: **ViGEmBus** und **HidHide**, immer beide zusammen. Setup und Hub bieten sie an; ohne sie
  geht AFK „Im Vordergrund“
- Die **Texterkennung von Windows** liest, was in GTA steht. Fehlt sie auf deinem PC, bietet der Hub sie an und installiert sie
  auf Klick, direkt von Microsoft.
- Texterkennung (Safes, Personal, Crew, Autos): die in Windows eingebaute OCR. Der Hub versteht GTA auf
  **Deutsch und Englisch**; für deutsches GTA braucht Windows die Sprache Deutsch (bei deutschem Windows schon da). Die
  englischen Texte von Safes, Personal und Garagen stammen aus den Spieltexten und liefen noch nicht in einem echten
  englischen GTA – erkennt er etwas nicht, hilft ein [Issue](https://github.com/Insolvenzberater/GTA-Hub/issues) mit Bild.
- Für den Crew-Chat nichts weiter (fehlt ein passender Browser ganz, bietet der Hub Google Chrome an), fürs Beitreten
  mit F10 die Discord-App

## Einrichten und starten

1. Unter [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) die Datei **`GTA-Hub-….zip`** laden
   und entpacken, z. B. nach `Dokumente\GTA-Hub`.
2. Doppelklick auf **`Setup.cmd`**. Fragt Windows „Der Computer wurde durch Windows geschützt“: „Weitere
   Informationen“ → „Trotzdem ausführen“.
3. Sprache wählen, Extras anklicken, **Installieren**. Das Setup holt Python 3.12 (falls es fehlt), legt die Umgebung
   `.venv` an, installiert alle Pakete und legt die Verknüpfung **GTA Hub** mit Logo ins Startmenü (und auf Wunsch
   auf den Desktop). Mit „Mit Windows starten“ startet der Hub bei jeder Anmeldung unsichtbar im Tray – ohne
   Admin-Rückfrage.
4. Ab jetzt startest du den Hub über **GTA Hub** mit dem grünen Logo: im Startmenü, auf dem Desktop oder direkt im Hub-Ordner.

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
- Deine Daten (Einstellungen, Protokoll, Spielerliste, Kontonamen) liegen in `data/` – der Ordner ist nie im Repo.
- Solange ein Skript läuft, bleibt der PC wach (Bildschirme dürfen ausgehen).
- Läuft schon ein Hub, übernimmt der neue nur, wenn der alte gerade nichts tut. Sonst zeigt sich der laufende
  Hub, und nichts wird unterbrochen.
- Der alte AutoHotkey-Hub darf nicht gleichzeitig laufen. Beim ersten Start übernimmt der Hub einmalig dessen
  Daten aus `..\GTA-Hub\Daten`.

## Tasten

So liegen sie von Haus aus. Ändern kannst du alle auf der Seite Hotkeys, außer der Home-Taste und Esc.

| Taste | Wirkung |
|---|---|
| F1 – F6 | Makros (nur wenn GTA läuft und die Makros an sind). In GTA gehen F1 – F8 auch mit gehaltener Umschalttaste, also beim Sprinten |
| Deine Taste | Eigene Makros von der Seite „Hotkeys“ (nur wenn GTA vorne ist und die Makros an sind), Esc 1 s halten = abbrechen |
| M3 (mittlere Maustaste) | GTA Instant Stop (F5, Esc) – nur wenn GTA vorne ist, sonst normaler Klick |
| Controller Home-Taste | GTA Instant Stop – die Xbox-Taste in der Mitte (Xbox-Controller, XInput), nur wenn GTA vorne ist. Öffnet Steam oder Game Bar dabei ein Overlay, dort die Taste abschalten |
| T | Overlay öffnen, mit allem, was eingerichtet ist: Crew-Chat, Karte, Teleporter. Esc schließt es. Discord braucht nur der Chat. Ist nichts eingerichtet, bleibt T GTAs eigener Chat (Umschalt+T immer) |
| F7 | Chat-Overlay zeigen oder verstecken (nur mit GTA vorne) |
| F8 | Cashflow einmal einsammeln, wie der Knopf „Einmal einsammeln“ (nur mit GTA vorne; Ton hoch = geht los, doppelt = noch nicht fällig, Erinnerung gestellt; tief = geht gerade nicht) |
| F9 | Anti-Save aus – nur solange Anti-Save an ist (Ton runter = aus, tief = Fehler) |
| Pause | GTA sofort schließen, ohne Nachfrage – auch während ein Skript läuft |
| Ende | Job-Warp – nur in einem Job und nur mit aktivierten Skripten; nochmal drücken = abbrechen |
| F10 | Crew-Lobby beitreten (nur mit GTA vorne) |
| F11 | Crew commenden (nur mit GTA vorne) |
| Esc 1 s halten | Laufendes Skript abbrechen – solange Maus und Tastatur gesperrt sind |
| Umschalt+F11 | Hub öffnen bzw. wieder weg und zurück zu GTA |
| Umschalt+F12 | Hub neu starten (nicht, während etwas läuft) |

<details>
<summary><b>Crew-Chat: alle Bedienelemente</b></summary>

| Im Chat (nach T) | Wirkung |
|---|---|
| ↑ / ↓ | Nachricht zum Antworten wählen, über die gezeigten hinaus in ältere blättern |
| Bild↑ / Bild↓, Mausrad | 5 Nachrichten auf einmal blättern (egal wo der Mauszeiger steht) |
| Klick auf eine Nachricht | antworten (nochmal = doch nicht) |
| Rechtsklick auf eine Nachricht | @Name an der Schreibstelle einfügen |
| @ + Tab | Namen ergänzen, nochmal Tab = nächster Treffer |
| Enter | senden – nur in den gemerkten Crew-Kanal, Slash-Befehle sind gesperrt |
| Esc, Klick daneben, Alt+Tab | Eingabe schließen, zurück nach unten |

- Bist du hochgeblättert, steht unten der Pfeil „N neuere“: Ein Klick springt ganz nach unten. Beim Raustabben merkt sich
  der Chat die Stelle. Ein bis drei Nachrichten höher geht er bei der nächsten neuen von selbst wieder runter.
- Gesendet wird, indem der Hub das unsichtbare Browserfenster kurz nach vorne holt, ins leere Discord-Eingabefeld
  tippt und Enter drückt. Ist das Feld nicht leer oder der Kanal ein anderer, sendet er nichts und sagt warum.

</details>

<details>
<summary><b>Eingabe-Sperre</b></summary>

Solange ein Skript Tasten an GTA schickt (Arena-Grind, ein Cashflow-Durchgang, die Anti-AFK-Bewegung, Autos,
ein Makro-Test), kommt keine echte Taste und keine Mausbewegung an – du kannst es nicht aus Versehen stören. Nur
was der Hub selbst schickt, geht durch. In den Wartezeiten dazwischen sind Maus und Tastatur frei.
Die mitgebrachten Makros (F1 bis F6) sperren nichts: Du kannst dabei weiter fahren, laufen und zielen.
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
  Originale beim ersten Mal in `data\account-backup`. Änderungen von der Seite „GTA-Hotkeys und Grafik“ gehen denselben Weg.
- ★ Hauptkonto: Steam Input und Startoptionen für GTA gelten für alle Konten (übertragen, solange Steam zu ist).

</details>

<details>
<summary><b>Nachtmodus</b> mit FanControl und SignalRGB (freiwillig)</summary>

| Schalter | Beim Skript-Start | Beim Stoppen |
|---|---|---|
| FanControl: Lüfter leise | startet FanControl mit deinem leisen Profil | FanControl wieder zu (war es schon offen: dein Profil von vorher) |
| SignalRGB: Licht aus | Wallpaper Engine zu, SignalRGB an (dein Effekt dort ist schwarz) | SignalRGB wieder zu |

Die Schalter sind auf der Seite Skripte in den Reitern AFK und Arena-Grind, für jedes Skript eigen. Fehlt ein Programm noch, steht dort ein „?“, und ein Klick erklärt Schritt für Schritt, wie du es bekommst.

Zurückgestellt wird nur, was wirklich umgestellt wurde – und erst, wenn kein laufendes Skript es mehr angehakt hat. Läuft
das Skript schon, wirkt der Haken sofort.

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
| Controller | ViGEmBus + `ViGEmClient.dll`, HidHide versteckt ihn vor anderen Spielen |
| GTA stumm | pycaw (Windows-Audio-Sitzungen, nur GTA) |
| Wartezeiten | echte Millisekunden (Halten = Taste runter bis hoch, Pause = hoch bis zur nächsten); Standardwerte in `Lib/timings.py`, deine Änderungen in `data\timings.json` |

```
GTA-Hub.pyw     Hauptskript
Lib/            Bausteine (Fenster, Overlay, Bilderkennung, Texterkennung, Eingaben, Hook, Sprache …)
Module/         Crew, Kanal-Spiegel, Autos, Cashflow, Arena War, Makros, Konten, GTA-Start, GTA-Fenster …
docs/           Bilder für dieses README
data/           deine Einstellungen + Protokoll (nicht im Repo)
```

Das FindText-Werkzeug (Spieler-Strings für Arena-Grind erfassen) liegt in `Lib\FindTextV1.ahk` und braucht
AutoHotkey v1. Die alte AutoHotkey-Fassung gibt es noch unter dem Tag
[`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

</details>

## Hinweis

Nutzung auf eigenes Risiko. Makros und Skripte, die GTA Online automatisieren, können gegen Rockstars
Nutzungsbedingungen verstoßen. Der Crew-Chat läuft über deine eigene Discord-Anmeldung in einem unsichtbaren Browser;
Discord erlaubt es nicht, normale Konten zu automatisieren – auch dort bleibt also ein Restrisiko.

Dieses Projekt hat nichts mit Rockstar Games oder Take-Two Interactive zu tun.

## Danke

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) und
  [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) von Nefarius Software Solutions e.U. – virtueller Controller
- [HidHide](https://github.com/nefarius/HidHide) (MIT), auch von Nefarius – versteckt ihn vor anderen Spielen
- Fahrzeugwerte: [Broughy1322](https://docs.google.com/spreadsheets/d/1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4) (Höchstgeschwindigkeit, Rundenzeiten, Preise) und
  [metoxys](https://docs.google.com/spreadsheets/d/1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA) (Beschleunigung, Bremsweg, Kurvengrip);
  deutsche Namen und Fahrwerte aus [gta-v-data-dumps](https://github.com/DurtyFree/gta-v-data-dumps). Was niemand gemessen hat, ist
  daraus geschätzt und trägt ein „≈“
- FindText von FeiYue (AutoHotkey-Forum) – Bilderkennung, in Python nachgebaut
- [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw),
  [comtypes](https://github.com/enthought/comtypes)

## Lizenz

[MIT](LICENSE) – fremde Dateien in `Lib/` behalten ihre eigenen Lizenzen, siehe [THIRD-PARTY.md](THIRD-PARTY.md).
