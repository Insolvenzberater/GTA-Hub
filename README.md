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

<p align="center"><b><a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest">Download</a></b> · <a href="README.de.md">Deutsch</a></p>

**Your companion for GTA Online on PC.** Discord chat inside the game, all your garages at a glance, fast macros, account switching and
an editor for every key. For **GTA V Enhanced** on Steam, in English and German.

<p align="center">
  <img src="docs/en-chat.jpg" width="760" alt="Discord chat as an overlay on top of GTA">
</p>

## What it does

### Overlay

<p align="center"><img src="docs/en-crew.png" width="760" alt="Overlay page"></p>

- **Discord chat on top of GTA:** a channel, a group or a direct message. New messages fade in and turn grey after a minute.
  Pictures, GIFs and server emojis are included.
- **Press T to write:** ↑/↓ picks a message to reply to, `@` suggests names (switch with Tab or ←/→), and a click on the camera
  attaches a part of your GTA screen.
- **Set up in two clicks:** "Connect Discord", log in, click your chat. The hub reads along in an invisible browser, without a bot
  and without a Discord token.
- **Panel on the left in GTA:** order special vehicles, aircraft and cars from your garages, or change outfits.
- **For the HTPC crew:** join the crew lobby (F10) and commend everyone you played with (F11). This only shows up if the switch under
  Settings → Hub is on.

### Hotkeys and macros

<p align="center"><img src="docs/en-macros.png" width="760" alt="Hotkeys page"></p>

- **Macros that look:** the hub reads the interaction menu as it goes and moves on as soon as the menu is ready. Snacks, armor or the Sparrow
  usually take less than a second. If an entry is missing or GTA has locked it, the macro stops instead of picking the wrong thing.
- **Change a key:** click the function on the left, then click a light key in the picture. Light = free, green = hub, dark = GTA. Combinations
  such as Shift+F10 work too, and the keyboard comes as QWERTY and QWERTZ.
- **Build your own macros** step by step, with count, hold time and pause in milliseconds.

### Cars

<p align="center"><img src="docs/en-cars.png" width="760" alt="Cars page"></p>

- **Scan garages:** the hub goes through all your garages in the interaction menu and reads every slot, including floors and empty ones.
- **My cars and all vehicles** with top speed, lap time, acceleration, price, picture and where to get them.
- **Request:** click a car, and the hub calls the mechanic and orders exactly that one. It checks garage and car first.

### Notifications

<p align="center"><img src="docs/en-sounds.png" width="760" alt="Notifications page"></p>

Sounds for new messages, mentions, calls for help and GTA invites, each with its own volume. Drop your own WAV or MP3 files
onto a row to use them. There is also a reminder for when your workers can be sent out again.

### Settings

<p align="center"><img src="docs/en-hotkeys.png" width="760" alt="GTA key bindings"></p>

- **Change GTA's settings without opening it:** key bindings, mouse, camera, sound and graphics. Nothing is written until you press "Save",
  and it applies to all profiles.
- **GTA index:** how long each menu in GTA takes, measured at 120 FPS. The macros follow these numbers.
- **Cloud backup** for your hub data, with a separate folder for each PC.

### And also

- **Accounts:** switch the Steam account without a password. GTA settings are the same everywhere.
- **GTA tile on the left:** start, close, fullscreen or window, mute, switch controllers off.
- **Heists:** close GTA instantly with one key. You choose the key.
- **Updates** download in the background and install with one click. Click the version number to see all changes.

## Setup

1. Download **`GTA-Hub-….zip`** from [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) and unpack it,
   for example to `Documents\GTA-Hub`.
2. Double-click **`Setup.cmd`**. If Windows shows a warning, click "More info" and then "Run anyway".
3. Choose your language and click **Install**. From then on, start the hub with **GTA Hub** and its green logo.

<img src="docs/en-setup.png" width="460" alt="Setup">

**You need:** Windows 10 or 11 and GTA V Enhanced on Steam. The setup installs Python 3.12 by itself, and the hub offers to install
Windows text recognition if it is missing. The browser that comes with Windows is enough for the chat, and F10 needs the Discord app.
GTA can run in English or German.

<details>
<summary>By hand (for developers)</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

</details>

## Keys

These are the defaults. You can change them on the Hotkeys page.

| Key | What it does |
|---|---|
| F1, F2 | Snack menu, armor menu |
| F3 | Store your car |
| F4 | Open all car doors (Alt+F4 still works) |
| F5, F6 | Request the Sparrow, store the Sparrow |
| Middle mouse button, Home on the controller | GTA instant stop |
| T | Open the overlay, Esc closes it. Shift+T is always GTA's own chat |
| F7 | Collapse or expand the chat |
| F10, F11 | Join the crew lobby, commend the crew (HTPC crew) |
| Shift+F11 | Show the hub, go back to GTA |
| Shift+F12 | Restart the hub and install an update if there is one |
| Hold Esc for 1 second | Cancel the running script |

F1 to F8 also work while you sprint with Shift held down. With scripts unlocked you also get F8 (collect once), F9 (Anti-Save off)
and End (Job Warp).

<details>
<summary><b>All chat controls</b></summary>

| After T | What it does |
|---|---|
| ↑ / ↓ | Pick a message to reply to, keep going up for older ones |
| PgUp / PgDn, mouse wheel | 5 messages at a time |
| Click, right-click on a message | Reply, insert `@name` |
| `@`, then Tab or ←/→ | Suggest names and switch between them |
| `:name` and Tab, click on the face | Find an emoji |
| Camera, Ctrl+V | Attach a part of your GTA screen or a picture from the clipboard |
| Esc, click next to it, Alt+Tab | Close |

The hub only sends to the chat you picked. If Discord's input field is not empty or a different channel is open, it sends nothing.

</details>

## Scripts

The **Scripts** page is hidden until you unlock it under Settings → Hub. AFK, Bot and Arena Grind play GTA Online while you are away,
Anti-Save and Job Warp are exploits. **This breaks Rockstar's terms of service and can cost you your account.**

<details>
<summary><b>What is there</b></summary>

<p align="center"><img src="docs/en-window.png" width="760" alt="Scripts page"></p>

- **AFK:** keeps you online. With GTA+ you can add the **cash flow**: sending staff out and emptying safes every 50 minutes. GTA runs
  invisibly, as a small window or in the foreground.
- **Bot:** for additional accounts. Accepts invites, readies up, votes, spectates and avoids being kicked.
- **Arena Grind** (experimental): Arena War with 2 to 3 accounts.
- **Job Warp** (experimental): uses a Steam join to take you to where a job starts. Pick destinations in the left panel in GTA.
- **Anti-Save** (Heists page): keeps GTA from saving with a firewall rule.
- **Extensions:** FanControl quiet and SignalRGB off while a script is running.

</details>

<details>
<summary><b id="background-mode-and-steam">Background mode and Steam</b></summary>

GTA accepts controller input even when another window is in front. Steam Input takes it away, though, as soon as a normal program is in front.
Steam has a command that pins the layout of one game:

| Command (Windows+R) | Effect |
|---|---|
| `steam://forceinputappid/3240220` | The controller stays with GTA V Enhanced |
| `steam://forceinputappid/0` | Steam decides again |

When a script starts in the background, the hub sends this command and plugs in a virtual controller. Afterwards it puts everything back, even after
a crash. If Valve changes the command, only "In the foreground" will still work.

- **Needed:** Steam Input for GTA and, once, two free drivers. **ViGEmBus** is the virtual controller, **HidHide** hides it from other games.
  The setup and the hub offer both together, and the PC has to restart once. You can remove them under "Installed apps".
- **Your own Xbox controller** stays connected. While a script is running it does not control GTA, so you can play something else.
  If you used it in GTA before and it still controls the game, switch it off and on again once.
- **GTA kicks you after two minutes when minimized.** That is why the hub keeps it open next to your monitors while a script is running.

In the code: [`Lib/steamhold.py`](Lib/steamhold.py), [`Lib/hidhide.py`](Lib/hidhide.py), [`Lib/padguard.py`](Lib/padguard.py).

</details>

<details>
<summary><b>Anti-Save</b></summary>

The firewall rule `GTA-Hub-Anti-Save` blocks outgoing traffic to `192.81.241.171`. The hub checks that it is in place, removes it when GTA or the hub
is closed, and reminds you after 10 minutes. F9 asks whether GTA should be closed. On closing, the GTA profile folder of the signed-in account is
emptied, never the one of the account with the most GTA hours. Pause menu settings and keys are put back afterwards.

</details>

<details>
<summary><b>Accounts</b></summary>

The Rockstar account is tied to the Steam account. To switch, the hub closes Steam, sets the other account as the automatic login and starts
Steam again. This works with accounts that Steam saved with "Remember me".

Whatever you change in the pause menu or the key bindings of one profile is copied to all others once GTA is closed. The hub only touches
`control\user.xml` and the menu values in `pc_settings.bin`, never your saves. The originals are kept in `data\account-backup`.

</details>

## Technical details

| Task | Solution |
|---|---|
| Interface | PySide6 (Qt 6) |
| Reading GTA's menus | NumPy and OpenCV plus Windows text recognition. Only the picture is read, never the memory |
| Discord chat | Windows accessibility interface in the invisible browser |
| Input and hotkeys | Win32 `SendInput` and a keyboard hook of its own |
| Virtual controller | ViGEmBus, HidHide |

```
GTA-Hub.pyw     Start
Lib/            Interface and building blocks
Module/         Features: chat, cars, macros, accounts, GTA start, scripts …
data/           your settings and the log (never in the repo)
```

The old AutoHotkey version is still available under the tag [`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

## Please note

Use at your own risk. Even macros may break Rockstar's terms of service. The chat uses your own Discord login, and Discord does not allow
automating normal accounts. This project is not affiliated with Rockstar Games or Take-Two Interactive.

## Thanks

- [ViGEmBus](https://github.com/nefarius/ViGEmBus), [ViGEmClient](https://github.com/nefarius/ViGEmClient) and
  [HidHide](https://github.com/nefarius/HidHide) by Nefarius Software Solutions e.U.
- Vehicle data: [Broughy1322](https://docs.google.com/spreadsheets/d/1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4),
  [metoxys](https://docs.google.com/spreadsheets/d/1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA) and
  [gta-v-data-dumps](https://github.com/DurtyFree/gta-v-data-dumps). Values nobody has measured are estimates and marked with "≈"
- Vehicle pictures: [FiveM docs](https://docs.fivem.net/docs/game-references/vehicle-references/vehicle-models/),
  [GTABase](https://www.gtabase.com/) and picture collections on GitHub. The hub only loads the ones you click
- FindText by FeiYue, [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw), [comtypes](https://github.com/enthought/comtypes)

## License

[MIT](LICENSE). Third-party files in `Lib/` keep their own licenses, see [THIRD-PARTY.md](THIRD-PARTY.md).
