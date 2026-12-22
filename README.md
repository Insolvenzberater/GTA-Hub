# GTA Hub

🇩🇪 [Deutsche Anleitung](README.de.md)

**Your companion for GTA Online on PC.** Crew chat right inside the game, all your garages at a glance, macros,
account switching and an editor for every key sequence – all in one window, for **GTA V Enhanced** on Steam.
English and German UI (switch at the bottom left, **DE | EN**).

<p align="center">
  <img src="docs/en-chat.jpg" width="640" alt="Crew chat as an overlay over GTA">
  <br><sub>Your crew's Discord channel as an overlay over GTA – press T to reply without leaving the game</sub>
</p>

## Highlights

### 💬 Crew chat in the game

The hub mirrors your crew's Discord channel and lays it over the game in GTA style – no dark box, outlined
text that stays readable on any background.

- **Follow along:** new messages fade in and stay fully visible for a minute, then turn grey. Names show in their Discord role
  colour, and several messages in a row hang under one name, just like in Discord.
- **Type with T:** ↑/↓ picks a message to reply to (a real Discord reply), @ + Tab completes names, mentions
  light up blue, Enter sends. A light dark backdrop sits behind the chat while you type.
- **Scroll back:** ↑, Page↑ or the mouse wheel bring up older messages; at the top Discord loads more.
- **Set up in two clicks:** “Set up now” opens a Discord window; sign in there (easiest with the QR code) and click your
  crew channel, then “Use this channel” – done. Add more channels by pasting their link.
- **Runs invisibly in the background:** you can do whatever you like in the Discord app meanwhile. The hub picks a
  suitable browser by itself (Windows comes with Edge) and uses its own profile – your normal one stays untouched.
  While GTA isn't running, the chat rests and saves power.
- **No bot, no Discord token:** the hub reads like a screen reader (Windows accessibility) and types like you do.

### 🤝 Join the crew lobby and commends

<p align="center"><img src="docs/en-crew.png" width="760" alt="Overlay page"></p>

- **Join crew lobby:** one click or F10 – the hub presses *Join* on the newest open GTA invite in your Discord app and
  then confirms the join question in GTA. Discord doesn't come to the front, your mouse stays where it is, and
  afterwards the app is back in the channel it was in. If no invite is open, it offers to ask for one in the chat. If
  GTA is closed, the invite starts it. Needs the Discord app.
- **Chat sounds:** over GTA, a very quiet drop for new messages and two clear crystal bells when someone mentions you or
  replies to you – in stereo with a little room reverb. Your own messages make no sound. On the Overlay page, “🔔 Sounds & pictures” opens a card right in the hub: switch sounds and server emojis/pictures on or off, and pick a sound for new messages, mentions and help requests side by side – a click picks and plays it, ▶ just plays it. Each column has a dropdown for the built-in sounds (Drop, Crystal, Call) and its own list of your WAV/MP3 sounds – files added to one column stay in that column (on your PC only). A slider above each column sets the volume (on release the sound plays as a sample).
- **Sent = visible at once:** what you send via T shows right away at the bottom of the chat – faded with a small loading spinner – until it has really arrived in the channel. Then it becomes a normal message, in the right place in the history. If sending fails, it disappears again.
- **Help requests in the chat:** messages like “LF3 coke”, “lf 1-2 weed” or “can we sell acid lab?” get a small amber
  “LF HELP” chip and a faint amber glow, plus their own sound (“Call”, choosable under 🔔 Sounds & pictures). Built-in sounds:
  Drop, Crystal and Call (one dropdown per column) – add as many of your own WAV/MP3 sounds as you like, each column keeps its own; you can also drag files from Explorer onto a column.
- **Hints never at the mouse pointer:** with GTA in front a hint comes as a card over GTA (same style as the commend
  card), otherwise at the bottom of the hub window. Button explanations (hover) also show there instead of at the mouse.
- **Pictures in the chat:** pictures someone posts show as a preview right in the chat – several in one message side by side, like Discord's grid (about 5 lines high, larger
  with T). The hidden browser photographs each picture once while it is on screen (`Daten\Anhaenge`, the newest 400
  are kept). Switch: 🔔 Sounds & pictures, “Server emojis & pictures”.
- **Chat stays when you tab out:** the chat overlay stays over GTA even when another window is in front – it only
  hides when GTA is minimised or another window lies over the chat area.
- **Server emojis:** the server's own Discord emojis (:kekw: …) show as real pictures in the chat – the hub
  photographs each one once from the hidden browser (stored in `Daten\Smileys`, stays on your PC). It then finds the same emoji in the
  hidden browser's cache and swaps in the sharp version (up to 128 px, from Discord's public emoji CDN). Emoji-only
  messages show them large. Until an emoji has been seen, a matching normal emoji stands in. Switch under 🔔 Sounds & pictures.
- **Map overlay:** a website (e.g. a collectibles map with cloud saving) next to the chat on T, pinned as a minimap
  over GTA. One switch turns the whole module on or off, minimap included. Which part of the page shows you set on the
  Overlay page with “✂ Set area” (over a picture of the whole page). The minimap section can also be changed on T with
  “✂ Section” in the slim bar above the map.
- **Read crew:** reads the player list in GTA and writes a ready-to-copy `/commend` line for everyone in your
  CEO/MC.
- **Join the lobby (F10 or button):** the same card as for commends shows at the top of GTA – with a loading spinner
  and the current step, then the result (“Joined the lobby”, “Already in the lobby”, “Invite has expired” …) with a sound.
- **Commend (F11 or button):** while it runs, the card already shows at the top of GTA with a spinning loader and the current step; afterwards the result appears there with a frame – green with ✓ and a soft,
  happy sound when it was sent, grey with a neutral sound when not (with the reason).
- **Your name in GTA is your Rockstar name**, not your Steam name: the hub reads it from the Rockstar Launcher's log
  while GTA runs and remembers it per Steam account. It shows at the top left and is used to find you in the player list.

### 🚗 All your garages at a glance

<p align="center"><img src="docs/en-cars.png" width="760" alt="Cars page with a garage expanded"></p>

- **Scan garages:** the hub walks through every garage via the interaction menu and reads all slots with
  Windows text recognition – empty slots, floors and special garages (office garages, nightclub, Arena Workshop,
  mansions …) included. Nothing has to be set up first.
- **Request:** pick a car and double-click – the hub calls the mechanic on the phone, goes to the right garage
  and orders exactly that car. It checks first that garage and car really match.

### 🛠️ Every key sequence, every timing

<p align="center"><img src="docs/en-debug.png" width="760" alt="Debug page with a key sequence expanded"></p>

- Every sequence the hub sends, as a list: key, count, hold and pause per step, in real milliseconds.
- Change, add and move steps – it applies from the next run. Two sets for 60 and 120 FPS.
- **Test:** tick steps, set *how often*, send. A progress bar marks with ticks and a glow when each step
  should land.

### 👥 Accounts and 🖥️ window spot

<table>
  <tr>
    <td><img src="docs/en-accounts.png" alt="Accounts page"></td>
    <td><img src="docs/en-window.png" alt="Window spot in the settings"></td>
  </tr>
  <tr>
    <td><b>Account switching</b> without a password: switch Steam, start GTA – done. Settings and key bindings
      apply to all profiles.</td>
    <td><b>Window spot:</b> drag GTA in the view of your monitors to where it should go in windowed mode.</td>
  </tr>
</table>

### More

| | |
|---|---|
| **Macros** | F1 snacks, F2 armor, F3 store car, F5/F6 Sparrow, mouse button 4 (side) or the Home button (Xbox button) on the controller = GTA instant stop. Only active while GTA runs. |
| **Fullscreen / Window** | One click switches GTA between borderless fullscreen and a 1024 × 768 window (through GTA's own menu). |
| **Mute / minimize GTA** | Buttons in the sidebar – mute affects only GTA, in the Windows volume mixer. |
| **Settings** | Everything on one page: on the left GTA graphics and every value of your `settings.xml` (kept safe in the hub and restored after every hub start), on the right the hub (updates, window size, cloud backup) and where the GTA window goes during cashflow. The hub window has its own title bar (drag it, double-click = maximize); drag its edge to any size, or pick 860 × 620, 1600 × 900 or 1920 × 1080. |
| **Updates** | The hub looks for a new version at start, every hour and when you switch to it (at most every 10 minutes) and downloads it quietly in the background. Then “New version available” appears on the left: one click, a progress bar, a short restart – afterwards “What's new?” shows the changes. If a script is running, the update waits. If something goes wrong, your old version stays. There is also “Automatic” in the settings. |

<details>
<summary><b>Scripts tab: Cashflow, Arena Grind and Anti-Save</b> (against Rockstar's terms of service)</summary>

All three live in the **Scripts** tab. Cashflow and Arena Grind automate GTA Online while you're away from the
keyboard, Anti-Save is an exploit. That's against Rockstar's terms of service – use at your own risk. Arena Grind
and Anti-Save are filed there as work in progress (“WIP”), but you can still open and start them. Controller mode
(Cashflow through a virtual Xbox controller instead of the keyboard) has its own tile there.

- **Cashflow** (needs GTA+): every 50 minutes it sends out your staff, empties the safes and prevents the AFK
  kick. Empty safes and busy staff are spotted with text recognition and skipped. GTA only comes to the front
  for a run and is minimized and muted in between – with *Window while AFK* it only shows up small on your
  second monitor. *Collect once* does one run and reminds you when it's due again. Starts GTA when needed and restarts
  it after a crash.
- **Arena Grind:** Arena War with 2–3 accounts, runs inside the hub, saved player list.
- **Anti-Save:** a firewall rule keeps GTA away from the save server so you can replay a heist finale. Steps and
  heist list are on the page. According to VaultOps, frequent use can lead to action against the account.

</details>

## Requirements

- Windows 10/11, GTA V Enhanced on Steam (Epic works for starting GTA, not for switching accounts)
- Python 3.12 – the setup installs it if it's missing
- **Steam Input must stay ON for GTA** (Steam → GTA V Enhanced → Properties → Controller), otherwise the virtual
  controller doesn't reach the game
- For controller mode: the **ViGEmBus** driver – the installer is in `Lib/`, the hub offers to install it
- Text recognition (safes, staff, crew, cars) uses the OCR built into Windows with the German language pack
  (Windows Settings → Time & language → Language: add German). It currently reads the German game menus only –
  English menus aren't supported yet.
- Nothing else for the crew chat (if no suitable browser exists at all, the hub offers Google Chrome); joining with
  F10 needs the Discord app

## Setup

1. Download **`GTA-Hub-….zip`** from [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) and
   unzip it, e.g. to `Documents\GTA-Hub`.
2. Double-click **`Setup.cmd`**. If Windows says “Windows protected your PC”: “More info” → “Run anyway”.
3. Pick the language, tick the boxes, **Install**. The setup gets Python 3.12 (if missing), creates the `.venv`
   environment, installs all packages and puts a **GTA Hub** shortcut with the logo into the Start menu (and on the
   desktop if you like). With “Start with Windows” the hub starts hidden in the tray at every sign-in – without an
   admin prompt.
4. From now on start the hub with the **GTA Hub** shortcut – not with `GTA-Hub.pyw`.

<img src="docs/en-setup.png" width="460" alt="Setup">

<details>
<summary>By hand (for developers)</summary>

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

</details>

- On first launch the hub opens the **Accounts** page (what's going on right now), after that the page you had open last.
- The hub restarts itself as admin (the input lock needs it) – Windows asks once.
- `GTA-Hub.pyw /hintergrund` starts it hidden in the tray (for the Windows startup folder).
- Your data (settings, log, player list, account names) lives in `Daten/` – that folder is never part of the
  repository.
- While a script runs, the PC stays awake (screens may still turn off).
- If a hub is already running, a new one only takes over while the old one is idle – nothing gets interrupted.

## Hotkeys

| Key | Action |
|---|---|
| F1 F2 F3 F5 F6 | Macros (only while GTA runs and macros are on) |
| M3 (middle mouse button) | GTA instant stop (F5, Esc) – only while GTA is in front, otherwise a normal click |
| Controller Home button | GTA instant stop – the Xbox button in the middle (Xbox controller, XInput), only while GTA is in front. If Steam or Game Bar opens an overlay too, turn the button off there |
| T | Crew chat: type (only while GTA is in front and the channel mirror is on; Shift+T stays normal) |
| F8 | Collect cashflow once, like the “Collect once” button (only while GTA is in front; rising tone = starts, double beep = not due yet, a reminder is set; low = busy) |
| F9 | Anti-Save off – only while Anti-Save is on (falling tone = off, low = error) |
| F2 | Panic while Arena Grind runs: closes GTA + script |
| Hold Esc for 1 s | Abort the running script – while mouse and keyboard are locked |
| Shift+F11 | Open the hub, or hide it and go back to GTA |
| Shift+F12 | Restart the hub (not while something runs) |

<details>
<summary><b>Crew chat: all controls</b></summary>

| In the chat (after T) | Action |
|---|---|
| ↑ / ↓ | Pick a message to reply to, scroll past the shown ones into older messages |
| Page↑ / Page↓, mouse wheel | Scroll 5 messages at a time (wherever the cursor is) |
| Right-click a message | Reply (again = cancel) |
| Click a message | Insert @name at the cursor |
| @ + Tab | Complete a name, Tab again = next match |
| Enter | Send – only to the remembered crew channel, slash commands are blocked |
| Esc, click elsewhere, Alt+Tab | Close the input, back to the bottom |

- "• • • N newer ↓" at the bottom shows that you're scrolled up.
- To send, the hub briefly brings the hidden browser window to the front, types into Discord's empty message
  box and presses Enter. If the box isn't empty or the channel is a different one, it sends nothing and tells
  you why.

</details>

<details>
<summary><b>Input lock</b></summary>

While a script sends keys to GTA (Arena Grind, a Cashflow run, the anti-AFK move, Cars, a Debug test), real
keys and mouse movement are blocked, so you can't disturb it by accident – only what the hub sends gets
through. In the waits in between, mouse and keyboard are free. **Hold Esc for 1 second** to unlock and abort: Cashflow
stops normally (it is not paused), Arena Grind stops. Ctrl+Alt+Del always works.

</details>

<details>
<summary><b>Anti-Save in detail</b></summary>

Windows Firewall rule `GTA-Hub-Anti-Save` blocks outgoing traffic to `192.81.241.171`. The hub checks that the
rule exists and the firewall is on, turns it off by itself when GTA or the hub closes, and beeps if it has been
on for more than 10 minutes. While it's on, a small red *ANTI-SAVE ON* overlay stays on top (it never takes
focus from GTA).

Turning F9 off while GTA runs: the hub asks on GTA's monitor *Close + restart / Close – GTA stays off / Don't
close*. Closing keeps the block on until GTA is really gone. Then it clears the signed-in account's GTA profile
folder (never the ★ main account's) and puts back only the main account's settings (pause menu and key
bindings). Steps as of December 2026, according to VaultOps (gtao-heist-toolkit) and r/gtaglitches – they're
on the page.

</details>

<details>
<summary><b>Accounts in detail</b></summary>

Your GTA account is tied to your Steam account, so switching means switching Steam – like the TcNo account
switcher: close Steam, set `AutoLoginUser` (registry) and `AutoLogin` in `config\loginusers.vdf`, restart Steam
(via Explorer, so not as admin). No password – this only works with accounts Steam saved with "Remember me".

- *Steam account* field at the top left: click it to pick an account, *View all accounts …* opens the overview.
- It only switches after you confirm: *Restart now* closes everything of GTA, switches Steam and starts GTA.
  *Later* switches at the next GTA start via the hub. Steam only, not Epic.
- Steam windows that open during the start are closed like with the X as soon as the Rockstar Launcher is up –
  Steam keeps running in the tray. Windows that were already open stay open.
- **GTA settings for all profiles:** whatever you change in one profile in the game (pause menu, key bindings)
  is copied to all the others as soon as GTA is closed. Only two files are touched: `control\user.xml` (key
  bindings) as a whole, and from `pc_settings.bin` only the real menu values – that file also holds the
  account's timestamps and IDs, and copying it whole makes GTA fail with "your save could not be downloaded
  from the Rockstar cloud servers". Save games, `cfg.dat`, caches etc. stay untouched. Originals are backed up
  in `Daten\konten-sicherung` the first time.
- ★ Main account: its Steam Input settings and GTA launch options apply to all accounts (copied while Steam is
  closed).

</details>

<details>
<summary><b>Night extras</b> (on the Cashflow and Arena Grind pages)</summary>

| Checkbox | When a script starts | When it stops |
|---|---|---|
| Quiet fans | FanControl switches to the night profile `NACHTMODUS` | back to `userConfig` |
| Lights off | closes Wallpaper Engine, opens SignalRGB with an all-off profile | closes SignalRGB |

Only what was actually changed is reset – and only once no running script still has it ticked.

</details>

<details>
<summary><b>How it works</b></summary>

| Task | Solution |
|---|---|
| UI | PySide6 (Qt 6), tray, overlays |
| Image search | NumPy + OpenCV `matchTemplate`, reproducing FindText 1:1 |
| Text recognition | built-in Windows OCR (`Windows.Media.Ocr`) via a small hidden PowerShell helper (`Lib/ocr.ps1`); reads the GTA window in the background (`PrintWindow`) |
| Crew chat | Windows accessibility (UI Automation via comtypes) in the hidden browser window or the Discord app |
| Input | Win32 `SendInput` via ctypes, tagged so the hub's own keyboard hook ignores it |
| Hotkeys | own low-level hook (`WH_KEYBOARD_LL`), re-installed as soon as GTA is in front |
| Input lock | low-level keyboard and mouse hooks swallow everything untagged, plus `BlockInput` while sending |
| Controller | ViGEmBus + `ViGEmClient.dll` |
| Mute GTA | pycaw (Windows audio sessions, GTA only) |
| Timings | real milliseconds (hold = key down to up, pause = up to the next key); defaults in `Lib/timings.py`, your changes in `Daten\timings.json` |

```
GTA-Hub.pyw     main script
Lib/            building blocks (window, overlay, image search, text recognition, input, hook, language …)
Module/         crew, channel mirror, cars, Cashflow, Arena War, macros, accounts, GTA start, GTA window …
docs/           pictures for this README
Daten/          your settings + log (not in the repo)
```

The FindText tool (to capture player strings for Arena Grind) is `Lib\FindTextV1.ahk` and needs AutoHotkey v1.
If you used the old AutoHotkey hub, the first start imports its data once. The AutoHotkey version is still
available under the tag [`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

</details>

## Disclaimer

Use at your own risk. Automating GTA Online may be against Rockstar's terms of service.
This project is not affiliated with Rockstar Games or Take-Two Interactive.

## Credits

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) and
  [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) by Nefarius Software Solutions e.U. – virtual controller
- FindText by FeiYue (AutoHotkey forum) – image search, reproduced in Python
- [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw),
  [comtypes](https://github.com/enthought/comtypes)

## License

[MIT](LICENSE)
