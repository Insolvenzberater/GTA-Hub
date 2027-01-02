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

<p align="center"><b><a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest">Herunterladen</a></b> · <a href="README.md">English</a></p>

**Dein Begleiter für GTA Online am PC.** Discord-Chat im Spiel, alle Garagen auf einen Blick, schnelle Makros, Kontowechsel und
ein Editor für jede Taste. Für **GTA V Enhanced** auf Steam, auf Deutsch und Englisch.

<p align="center">
  <img src="docs/de-chat.jpg" width="760" alt="Discord-Chat als Overlay über GTA">
</p>

## Was er kann

### Overlay

<p align="center"><img src="docs/de-crew.png" width="760" alt="Seite Overlay"></p>

- **Discord-Chat über GTA:** Kanal, Gruppe oder Direktnachricht. Neue Nachrichten blenden ein und werden nach einer Minute grau.
  Bilder, GIFs und Server-Smileys sind dabei.
- **Schreiben mit T:** ↑/↓ wählt eine Nachricht zum Antworten, `@` schlägt Namen vor (Tab oder ←/→ wechselt), ein Klick auf die Kamera
  schickt einen Ausschnitt aus GTA mit.
- **Eingerichtet in zwei Klicks:** „Discord verbinden“, anmelden, Chat anklicken. Der Hub liest in einem unsichtbaren Browser mit,
  ohne Bot und ohne Discord-Token.
- **Fenster links in GTA:** Sonderfahrzeuge, Luftfahrzeuge und Autos aus deinen Garagen bestellen, Outfits anziehen.
- **Für die HTPC-Crew:** Crew-Lobby beitreten (F10) und alle Mitspieler commenden (F11). Zu sehen ist das nur, wenn der Schalter unter
  Einstellungen → Hub an ist.

### Hotkeys und Makros

<p align="center"><img src="docs/de-macros.png" width="760" alt="Seite Hotkeys"></p>

- **Makros, die hinsehen:** Der Hub liest das Interaktionsmenü mit und geht weiter, sobald es so weit ist. Snacks, Panzerung oder Sparrow
  dauern dadurch meist unter einer Sekunde, und fehlt ein Eintrag oder sperrt GTA ihn, hört das Makro auf, statt etwas Falsches zu wählen.
- **Taste ändern:** links die Funktion anklicken, im Bild eine helle Taste anklicken. Hell = frei, grün = Hub, dunkel = GTA. Kombinationen
  wie Umschalt+F10 gehen auch, das Bild gibt es als QWERTZ und QWERTY.
- **Eigene Makros** baust du Schritt für Schritt, mit Anzahl, Haltezeit und Pause in Millisekunden.

### Autos

<p align="center"><img src="docs/de-cars.png" width="760" alt="Seite Autos"></p>

- **Garagen scannen:** Der Hub geht im Interaktionsmenü durch alle Garagen und liest jeden Stellplatz ein, auch Etagen und leere Plätze.
- **Meine Autos und alle Fahrzeuge** mit Höchstgeschwindigkeit, Rundenzeit, Beschleunigung, Preis, Bild und wo man sie bekommt.
- **Anfordern:** Auto anklicken, der Hub ruft den Mechaniker an und bestellt genau dieses. Vorher prüft er Garage und Auto.

### Benachrichtigungen

<p align="center"><img src="docs/de-sounds.png" width="760" alt="Seite Benachrichtigungen"></p>

Töne für neue Nachrichten, Erwähnungen, Hilfe-Gesuche und GTA-Einladungen, jeder mit eigener Lautstärke. Eigene WAV- oder MP3-Dateien
ziehst du einfach auf die Zeile. Dazu eine Erinnerung, wenn deine Arbeiter wieder losgeschickt werden können.

### Einstellungen

<p align="center"><img src="docs/de-hotkeys.png" width="760" alt="Tastenbelegung von GTA"></p>

- **GTA einstellen, ohne es zu öffnen:** Tastenbelegung, Maus, Kamera, Ton und Grafik. Es gilt erst mit „Speichern“, für alle Profile.
- **GTA-Index:** wie lange welches Menü in GTA braucht, gemessen bei 120 FPS. Danach richten sich die Makros.
- **Cloud-Sicherung** für deine Hub-Daten, jeder PC hat seinen eigenen Ordner.

### Und sonst

- **Konten:** Steam-Konto wechseln ohne Passwort, GTA-Einstellungen gelten überall.
- **GTA-Kachel links:** starten, schließen, Vollbild oder Fenster, stumm, Controller ausschalten.
- **Heists:** GTA mit einer Taste sofort schließen. Die Taste legst du selbst fest.
- **Updates** lädt der Hub im Hintergrund und installiert sie auf Klick. Ein Klick auf die Versionsnummer zeigt alle Änderungen.

## Einrichten

1. Unter [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) die Datei **`GTA-Hub-….zip`** laden und entpacken,
   zum Beispiel nach `Dokumente\GTA-Hub`.
2. Doppelklick auf **`Setup.cmd`**. Warnt Windows, auf „Weitere Informationen“ und dann „Trotzdem ausführen“ klicken.
3. Sprache wählen, **Installieren**. Danach startest du den Hub über **GTA Hub** mit dem grünen Logo.

<img src="docs/de-setup.png" width="460" alt="Setup">

**Du brauchst:** Windows 10 oder 11 und GTA V Enhanced auf Steam. Python 3.12 installiert das Setup selbst, die Texterkennung von Windows
bietet der Hub an, falls sie fehlt. Für den Chat reicht der Browser, den Windows mitbringt, für F10 die Discord-App.
GTA darf auf Deutsch oder Englisch laufen.

<details>
<summary>Von Hand (für Entwickler)</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

</details>

## Tasten

So liegen sie von Haus aus, ändern kannst du sie auf der Seite Hotkeys.

| Taste | Wirkung |
|---|---|
| F1, F2 | Snack-Menü, Panzerungs-Menü |
| F3 | Auto einlagern |
| F4 | Alle Autotüren öffnen (Alt+F4 geht weiter) |
| F5, F6 | Sparrow bestellen, Sparrow einlagern |
| Mittlere Maustaste, Home am Controller | GTA Instant Stop |
| T | Overlay öffnen, Esc schließt es. Umschalt+T ist immer GTAs eigener Chat |
| F7 | Chat ein- und ausklappen |
| F10, F11 | Crew-Lobby beitreten, Crew commenden (HTPC-Crew) |
| Umschalt+F11 | Hub zeigen, zurück zu GTA |
| Umschalt+F12 | Hub neu starten, dabei ein Update installieren |
| Esc 1 Sekunde halten | Laufendes Skript abbrechen |

F1 bis F8 gehen auch beim Sprinten mit gehaltener Umschalttaste. Mit aktivierten Skripten kommen F8 (einmal einsammeln), F9 (Anti-Save aus)
und Ende (Job-Warp) dazu.

<details>
<summary><b>Alle Bedienelemente im Chat</b></summary>

| Nach T | Wirkung |
|---|---|
| ↑ / ↓ | Nachricht zum Antworten wählen, weiter nach oben in ältere blättern |
| Bild↑ / Bild↓, Mausrad | 5 Nachrichten auf einmal |
| Klick, Rechtsklick auf eine Nachricht | antworten, `@Name` einfügen |
| `@` und dann Tab oder ←/→ | Namen vorschlagen und durchwechseln |
| `:name` und Tab, Klick auf das Gesicht | Smiley suchen |
| Kamera, Strg+V | Ausschnitt aus GTA oder Bild aus der Zwischenablage mitschicken |
| Esc, Klick daneben, Alt+Tab | schließen |

Der Hub sendet nur in den gewählten Chat. Ist Discords Eingabefeld nicht leer oder ein anderer Kanal offen, schickt er nichts.

</details>

## Skripte

Die Seite **Skripte** ist ausgeblendet, bis du sie unter Einstellungen → Hub aktivierst. AFK, Bot und Arena-Grind spielen GTA Online, während du
nicht davor sitzt, Anti-Save und Job-Warp sind Exploits. **Das verstößt gegen Rockstars Nutzungsbedingungen und kann dich dein Konto kosten.**

<details>
<summary><b>Was es gibt</b></summary>

<p align="center"><img src="docs/de-window.png" width="760" alt="Seite Skripte"></p>

- **AFK:** hält dich online. Mit GTA+ kommt der **Geldfluss** dazu: Personal losschicken und Safes leeren, alle 50 Minuten. GTA läuft dabei
  unsichtbar, als kleines Fenster oder im Vordergrund.
- **Bot:** für weitere Konten. Nimmt Einladungen an, macht sich bereit, stimmt ab, schaut zu und lässt sich nicht rauswerfen.
- **Arena-Grind** (experimentell): Arena War mit 2 bis 3 Konten.
- **Job-Warp** (experimentell): bringt dich über einen Steam-Beitritt dorthin, wo ein Job startet. Ziele wählst du im Fenster links in GTA.
- **Anti-Save** (Seite Heists): hält GTA per Firewall-Regel vom Speichern ab.
- **Erweiterungen:** FanControl leise und SignalRGB aus, solange ein Skript läuft.

</details>

<details>
<summary><b id="hintergrundmodus-und-steam">Hintergrundmodus und Steam</b></summary>

GTA nimmt Controller-Eingaben auch an, wenn ein anderes Fenster vorne ist. Steam Input nimmt sie GTA aber weg, sobald ein normales Programm
vorne ist. Steam hat dafür einen Befehl, der die Belegung eines Spiels festhält:

| Befehl (Windows+R) | Wirkung |
|---|---|
| `steam://forceinputappid/3240220` | Controller bleibt bei GTA V Enhanced |
| `steam://forceinputappid/0` | Steam entscheidet wieder selbst |

Startet ein Skript im Hintergrund, schickt der Hub diesen Befehl und steckt einen virtuellen Controller ein. Danach stellt er alles zurück, auch nach
einem Absturz. Ändert Valve den Befehl, geht nur noch „Im Vordergrund“.

- **Gebraucht werden** Steam Input für GTA und einmalig zwei kostenlose Treiber: **ViGEmBus** ist der virtuelle Controller, **HidHide** versteckt
  ihn vor anderen Spielen. Setup und Hub bieten beide zusammen an, danach startet der PC einmal neu. Entfernen kannst du sie unter „Installierte Apps“.
- **Dein eigener Xbox-Controller** bleibt verbunden. Läuft ein Skript, steuert er GTA nicht, und du kannst nebenbei etwas anderes spielen.
  Hast du GTA vorher mit ihm gespielt und er steuert es noch mit, schalte ihn einmal aus und wieder ein.
- **Minimiert wirft GTA dich nach zwei Minuten raus.** Der Hub stellt es deshalb offen neben deine Bildschirme, solange ein Skript läuft.

Im Code: [`Lib/steamhold.py`](Lib/steamhold.py), [`Lib/hidhide.py`](Lib/hidhide.py), [`Lib/padguard.py`](Lib/padguard.py).

</details>

<details>
<summary><b>Anti-Save</b></summary>

Die Firewall-Regel `GTA-Hub-Anti-Save` blockt ausgehend `192.81.241.171`. Der Hub prüft, ob sie steht, schaltet sie ab, wenn GTA oder der Hub zu
ist, und erinnert nach 10 Minuten. F9 fragt, ob GTA geschlossen werden soll. Beim Schließen wird der GTA-Profilordner des angemeldeten Kontos
geleert, nie der des Kontos mit den meisten GTA-Stunden. Pausenmenü und Tasten kommen danach wieder hinein.

</details>

<details>
<summary><b>Konten</b></summary>

Das Rockstar-Konto hängt am Steam-Konto. Zum Wechseln beendet der Hub Steam, trägt das andere Konto als automatische Anmeldung ein und startet
Steam neu. Das geht mit Konten, die Steam mit „Angemeldet bleiben“ gespeichert hat.

Was du in einem Profil im Pausenmenü oder bei den Tasten änderst, übernimmt der Hub in alle anderen, sobald GTA zu ist. Er fasst dafür nur
`control\user.xml` und die Menü-Werte in `pc_settings.bin` an, Spielstände nie. Die Originale liegen in `data\account-backup`.

</details>

## Technik

| Aufgabe | Lösung |
|---|---|
| Oberfläche | PySide6 (Qt 6) |
| Menüs in GTA lesen | NumPy und OpenCV, dazu die Texterkennung von Windows. Gelesen wird nur das Bild, nie der Speicher |
| Discord-Chat | Windows-Bedienungshilfen im unsichtbaren Browser |
| Eingaben und Hotkeys | Win32 `SendInput` und ein eigener Tastatur-Hook |
| Virtueller Controller | ViGEmBus, HidHide |

```
GTA-Hub.pyw     Start
Lib/            Oberfläche und Bausteine
Module/         Funktionen: Chat, Autos, Makros, Konten, GTA-Start, Skripte …
data/           deine Einstellungen und das Protokoll (nie im Repo)
```

Die alte AutoHotkey-Fassung liegt unter dem Tag [`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

## Hinweis

Nutzung auf eigenes Risiko. Auch Makros können gegen Rockstars Nutzungsbedingungen verstoßen. Der Chat läuft über deine eigene
Discord-Anmeldung, und Discord erlaubt es nicht, normale Konten zu automatisieren. Dieses Projekt hat nichts mit Rockstar Games oder
Take-Two Interactive zu tun.

## Danke

- [ViGEmBus](https://github.com/nefarius/ViGEmBus), [ViGEmClient](https://github.com/nefarius/ViGEmClient) und
  [HidHide](https://github.com/nefarius/HidHide) von Nefarius Software Solutions e.U.
- Fahrzeugwerte: [Broughy1322](https://docs.google.com/spreadsheets/d/1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4),
  [metoxys](https://docs.google.com/spreadsheets/d/1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA) und
  [gta-v-data-dumps](https://github.com/DurtyFree/gta-v-data-dumps). Was niemand gemessen hat, ist geschätzt und trägt ein „≈“
- Fahrzeugbilder: [FiveM-Doku](https://docs.fivem.net/docs/game-references/vehicle-references/vehicle-models/),
  [GTABase](https://www.gtabase.com/) und Bildersammlungen auf GitHub. Der Hub lädt nur die, die du anklickst
- FindText von FeiYue, [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw), [comtypes](https://github.com/enthought/comtypes)

## Lizenz

[MIT](LICENSE). Fremde Dateien in `Lib/` behalten ihre eigenen Lizenzen, siehe [THIRD-PARTY.md](THIRD-PARTY.md).
