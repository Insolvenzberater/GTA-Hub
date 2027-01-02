# GTA Hub

<p align="center">
  <img src="docs/banner.png" width="100%" alt="GTA Hub">
</p>

<p align="center">
  <a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest"><img src="https://img.shields.io/github/v/release/Insolvenzberater/GTA-Hub?style=flat-square&label=release&color=34d399" alt="release"></a>
  <img src="https://img.shields.io/badge/Windows-10%20%7C%2011-22c3dd?style=flat-square" alt="Windows 10 | 11">
  <img src="https://img.shields.io/badge/GTA%20V-Enhanced-22c3dd?style=flat-square" alt="GTA V Enhanced">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-34d399?style=flat-square" alt="MIT"></a>
</p>

<p align="center"><b><a href="https://github.com/Insolvenzberater/GTA-Hub/releases/latest">⬇ Download</a></b> · 🇩🇪 <a href="README.de.md">Deutsche Anleitung</a></p>

**Your companion for GTA Online on PC.** Crew chat right inside the game, all your garages at a glance, macros,
account switching and an editor for every key sequence – all in one window, for **GTA V Enhanced** on Steam.
English and German UI (switch at the bottom left, **DE | EN**).

<p align="center">
  <img src="docs/en-chat.jpg" width="760" alt="Crew chat as an overlay over GTA">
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
  crew channel, then “Use this channel” – done. “Pick in Discord” (behind “⋯”) adds more channels, groups
  and direct messages; switch between them in the list above.
- **Runs invisibly in the background:** you can do whatever you like in the Discord app meanwhile. The hub picks a
  suitable browser by itself (Windows comes with Edge) and uses its own profile – your normal one stays untouched.
  While GTA isn't running, the chat rests and saves power.
- **No bot, no Discord token:** the hub reads like a screen reader (Windows accessibility) and types like you do.

### 🤝 Join the crew lobby and commend

<p align="center"><img src="docs/en-crew.png" width="760" alt="Overlay page with the crew chat"></p>

- **Join (F10):** the hub presses *Join* on the newest open GTA invite in your Discord app and confirms the question in
  GTA. Discord stays in the background and your mouse stays where it is. No open invite? It offers to ask for one. If
  GTA is closed, the button in the hub turns the chat on first and looks there.
- **GTA is already joining a session?** Then the hub doesn't press the invite and tells you instead.
- **Session full?** The hub declines GTA's queue, waits until fewer than 30 players are in, then plays a sound and tries
  again. Press F10 again to stop waiting.
- **Discord still shows *Joined*?** The hub compares it with the player list in GTA. If you are somewhere else by now, it
  waits up to two minutes for Discord to unlock the button and then joins.
- **Commend (F11):** reads the player list in GTA and sends the `/commend` for everyone in your CEO/MC. If someone has a different Discord name, the hub often finds them by username and remembers it. Otherwise you match them once under “⋯” next to Commend, and the hub catches up on the commend right away.
- **You always see what happens:** a small card over GTA shows the current step and then the result, with a sound.
- **Help requests stand out:** “LF3 coke” or “can we sell acid lab?” get a golden frame with “LF HELP” and their own sound;
  replies to you get a soft shimmer. Both are indented with their own icon on the left.
- **Pictures, server emojis and GIFs** show right in the chat, GIFs small and animated. Each can be switched off on its
  own under “Sounds & pictures”.
- **Send a screenshot:** click the camera in the input field, drag an area in GTA, press Enter. The chat is never in the
  picture. Ctrl + V with a picture in the clipboard works too.
- **Send server emojis:** click the smiley in the input field, or type `:kek` and press Tab. The panel offers
  every emoji your account may send on the server.
- **Crew ranks (HeistTeams):** a badge next to the name shows the rank; anyone without one yet is a “Rookie”. For names with a special colour, the hub opens the
  profile once in the hidden browser and reads the roles – only in quiet moments, never while you play.

<details>
<summary><b>More about chat, sounds and the map</b></summary>

- **Sounds:** a very quiet drop for new messages, two crystal bells when someone mentions you or replies to you. Under
  “🔔 Sounds & pictures” you pick sound and volume separately for messages, mentions and help requests – Drop, Crystal,
  Call or your own WAV/MP3 files (they stay on your PC). Your own messages make no sound.
- **Sent = visible at once:** your message shows right away, faded with a small spinner, until it has really arrived in
  the channel. If sending fails, it disappears again.
- **Pictures:** several in one message sit side by side like in Discord, larger with T. The hidden browser photographs
  each one while it is on screen (`data\Attachments`, the newest 400 are kept).
- **Server emojis:** photographed once from the hidden browser (`data\Emojis`), then replaced by the sharp version
  from Discord's public emoji CDN. Until then a matching normal emoji stands in.
- **Chat stays when you tab out:** it only hides when GTA is minimised or another window lies over the chat area. F7
  folds it away completely.
- **Map overlay:** a website (e.g. a collectibles map) next to the chat on T, pinned as a minimap over GTA. “✂ Set area”
  on the Overlay page picks the part that shows, “✂ Section” above the map changes the minimap.
- **Hints never at the mouse pointer:** with GTA in front they come as a card over GTA, otherwise at the bottom of the
  hub window.
- **Your name in GTA is your Rockstar name**, not your Steam name: the hub reads it from the Rockstar Launcher's log and
  remembers it per Steam account.

</details>

### 🚗 All your garages at a glance

<p align="center"><img src="docs/en-cars.png" width="760" alt="Cars page with a garage expanded"></p>

- **Click a car:** its picture, values and parking spot appear at the top. The hub only loads pictures of cars you click,
  from the public [FiveM vehicle list](https://docs.fivem.net/docs/game-references/vehicle-references/vehicle-models/) and,
  for the newest cars, from [GTABase](https://www.gtabase.com/) and picture collections on GitHub, and keeps them.
- **Scan garages** (only outside, not in a garage, business or mansion): the hub walks through every garage via the interaction menu and reads all slots with
  Windows text recognition – empty slots, floors and special garages (office garages, nightclub, Arena Workshop,
  mansions …) included. Nothing has to be set up first.
- **“My cars” tab:** the same cars sorted into super, sports, motorcycles … with top speed, lap time, acceleration, braking,
  cornering and price. Click a column to put the best on top; “All vehicles” also shows the ones you don't own yet.
  “Available” tells you whether a car is still for sale, which business you need for it, or whether it only comes back at
  times, from traffic, as an upgrade or not at all.
- **Search field:** finds cars by name, brand or garage in every tab.

<p align="center"><img src="docs/en-classes.png" width="760" alt="Cars by class with top speeds"></p>

- **Request:** pick a car and double-click (if you own a model several times, each one unfolds below it) – the hub calls the mechanic on the phone, goes to the right garage
  and orders exactly that car. It checks first that garage and car really match. The first time, it asks where the mechanic
  is in your phone contacts; you can change that later with the “Mechanic” button.

### 💰 Heist and invites

- **Close GTA instantly** (Pause key, can be changed): ends GTA that very moment, even in the middle of a script. Meant for
  Criminal Mastermind when someone dies. If GTA has already saved, it no longer helps.
- **Sound for GTA invites:** rings when someone invites you through Rockstar, even while GTA is behind another window.
  With “Even minimized”, GTA keeps running out of sight when you minimize it, otherwise there would be nothing to see. Found under Settings → Hub.
- **In the window on the left (T):** the “Vehicles” tab shows your garages, one click requests the car. Small icons show whether it is a car, motorcycle or bicycle and how many seats it has. At the top, one click requests your special vehicles through the interaction menu: Oppressor Mk II, Terrorbyte, Mobile Operations Center, Avenger, Kosatka and Acid Lab. Empty garages are hidden.

### 🛠️ Your own macros

<p align="center"><img src="docs/en-macros.png" width="760" alt="Hotkeys page with a self-made macro"></p>

- **All on the Hotkeys page:** “＋ New macro”, give it a name, choose a key, build the steps. It only runs while GTA is in front.
- **Choosing a key:** on the keyboard picture, free keys have a white outline. Grey ones are used by GTA itself.
- Every step has a key, count, hold and pause, in real milliseconds. Changing, adding and moving steps applies right away.
- **Test:** “Test macro” sends it to GTA, ticked steps can also be sent on their own. A progress bar marks with ticks and a glow when each step
  should land.

### ⌨️ GTA hotkeys and graphics

<p align="center"><img src="docs/en-hotkeys.png" width="760" alt="GTA hotkeys with a keyboard picture"></p>

- **Change keys without opening the game:** click an action and its new key, in any order. Used keys glow, free ones have a white outline.
  Clicking the picture also shows everything a key does.
- **Nothing is replaced silently:** the hub shows what changes for other actions and only applies it once you press “Save”.
- **F13 to F24** sit above the keyboard; normal keyboards don't have them. Park actions there that should never get in the way.
- **Mouse, camera, sound and graphics:** sorted lists like in GTA's menu, with sliders, switches and search. Graphics includes
  every value of `settings.xml`.
- **Your old value stays visible:** for settings such as mouse sensitivity the hub asks before the first change, marks the old
  value on the slider and brings it back with one click.
- Everything applies to all profiles and reaches GTA as soon as GTA is closed.

### 👥 Accounts

<p align="center"><img src="docs/en-accounts.png" width="760" alt="Accounts page"></p>

- **Account switching without a password:** switch Steam, start GTA – done. Settings and key bindings apply to all profiles.

### More

| | |
|---|---|
| **Macros** | F1 snacks, F2 armor, F3 store car, F4 open all car doors (Alt+F4 still works), F5/F6 Sparrow, M3 (middle mouse button) or the Home button (Xbox button) on the controller = GTA instant stop. Only active while GTA runs. Build your own on the Hotkeys page. |
| **Your own keys** | The Hotkeys page lists macros and hub functions together, and they share one keyboard picture. Pick a row, click “Key”, then click the new key on the picture or press it. It applies right away. White outline = free, glowing = hub, grey = GTA. Click a glowing key to see what it does. ↺ brings the old key back. |
| **Fullscreen / Window** | One click switches GTA between borderless fullscreen and a 1024 × 768 window (through GTA's own menu). |
| **Mute / minimize GTA** | Buttons in the sidebar – mute affects only GTA, in the Windows volume mixer. |
| **Mute chat** | The speech bubble button next to it – chat sounds only, messages still arrive. |
| **Turn controllers off** | The tile on the left shows whether a real controller is connected. One click turns all of them off right away. After about 15 seconds a Bluetooth controller turns on with its own button as usual (sooner with a second click), and the tile notices by itself. A wired controller can't really be turned off: the hub blocks it until you click again or plug it in again. |
| **Settings** | Everything on one page with tabs. Three for **GTA**: hotkeys, mouse/camera/sound and graphics. Try things out first: nothing is written to GTA's files until you click “Save”. Then the add-ons (FanControl, SignalRGB), the hub itself (updates, window size, colour, language, hardware controller) and the cloud backup. The hub window has its own title bar (drag it, double-click = maximize); drag its edge to any size, or pick 860 × 620, 1600 × 900 or 1920 × 1080. |
| **Updates** | The hub looks for a new version at start, every hour and when you switch to it (at most every 10 minutes) and downloads it quietly in the background. Then a golden “Update” button appears on the left where the version number usually is: one click, a progress bar, a short restart. “What's new?” below it always shows the changes. The hub never installs anything by itself: only when you click or press Shift+F12. If a script is running, that has to wait. If something goes wrong, your old version stays. Every update does a test start before it is installed; if that fails, your version stays as it is. If an update gets interrupted or the hub no longer starts, it pulls itself fresh from GitHub and keeps your data. |

<details>
<summary><b>Scripts page: AFK, Cashflow, Arena Grind, Bot, Anti-Save and Job warp</b> (against Rockstar's terms of service, can get you banned)</summary>

In a new hub this page is hidden. You can enable it under **Settings → Hub → Scripts**, which also tells you what you're
risking. F8, the “Add-ons” tab and the wait times of the scripts in the settings come with it.

<p align="center"><img src="docs/en-window.png" width="760" alt="Scripts page with the AFK tab"></p>

All of these live on the **Scripts** page and stay off unless you start them. AFK, Cashflow, Arena Grind and Bot automate
GTA Online while you're away from the keyboard, Anti-Save and Job warp are exploits. That's against Rockstar's terms of service and
can cost you your account – use at your own risk. The page is one panel with five tabs: **AFK**, **Arena Grind**,
**Bot**, **Anti-Save** and **Job warp**. Each one explains how it works and has exactly one bright start button. While a script is running,
the step it's on lights up and the start button turns into *Stop*.

- **Where is GTA?** Under AFK you choose: **Invisible** (one click and GTA is gone from the screen but keeps running, after
  stopping it's back as before), **Small window** (stays small at a place you pick) or **In the foreground** (comes to the front
  for a moment for every key, but needs no driver).
- **AFK** (no GTA+ needed): just keeps you online. Every 45–75 seconds (30–45 in background mode) your character moves a little, nothing is collected.
  You choose for how long (no end, 1, 2, 4 or 8 hours) and whether GTA should close afterwards. If GTA is closed, AFK starts it.
- **Kicked anyway?** If GTA shows its “kicked for being idle” screen, AFK, Cashflow and Bot confirm it and go back to GTA Online
  by themselves (AFK and Cashflow to an invite-only session). F10 does the same before joining.
- **Cashflow** (needs GTA+): every 50 minutes it sends out your staff, empties the safes and prevents the AFK
  kick. Empty safes and busy staff are spotted with text recognition and skipped. GTA stays
  invisible meanwhile, only with *In the foreground* does it come up for a run. *Collect once* does one run and reminds you when it's due again.
- **Starts GTA for you:** if GTA is closed, Cashflow starts it and enters an invite-only session – in the background, and
  if you like right away as a small 60 FPS window. Works at any resolution. If GTA crashes or you drop out of GTA Online,
  Cashflow takes you back and carries on.
- **Chat pause:** while AFK Cashflow, Arena Grind or the Bot is running, the chat pauses to save performance. It comes back
  by itself afterwards.
- **Arena Grind:** Arena War with 2–3 accounts, runs inside the hub, saved player list.
- **Bot:** for second accounts – accepts Rockstar invites, readies up in job lobbies, respawns faster, likes jobs
  and prevents the AFK kick. Each part is a module with its own switch, so only what you need is running.
- **Background mode:** AFK, Cashflow and the Bot's anti-AFK move control GTA through a virtual Xbox controller
  instead of the keyboard. GTA never comes to the front for it, mouse and keyboard stay free. How it works is under
  [Background mode and Steam](#background-mode-and-steam).
- **Save power (60 FPS):** GTA renders at full frame rate even in the background. If you like, the hub switches it to a small
  60 FPS picture for AFK and Cashflow and back afterwards. In background mode this is on from the start.
- **Anti-Save:** a firewall rule keeps GTA away from the save server so you can replay a heist finale. Steps and
  heist list are on the page. According to VaultOps, frequent use can lead to action against the account.
- **Job warp:** start a job from the map and press the key as soon as you are in it. The hub joins one of the warp bots from your own list
  through Steam, the join fails on purpose, and GTA drops you off where the job is. You fill the list yourself: copy the address of a Steam
  profile and paste it, the top one goes first. Needs GTA on Steam and, for bots you aren't friends with, a Steam group you share with them (while your list is empty, a button opens one that has such bots).
- **Teleporter:** press T and pick a destination in the window on the left (drag it by its header). The hub finds the capture job for that place
  under Online > Jobs in the pause menu, starts it, joins a warp bot and clicks through GTA's messages. It uses the captures you made in GTA's
  creator and the ones you bookmarked, other job types only if their title or description says TP, teleport or warp. Titles like
  “MC - Weed - Desert” are grouped by their first part. *Scan again* reads them all. If no bot is in GTA, the hub doesn't start a job.

</details>

<details>
<summary><b id="background-mode-and-steam">Background mode and Steam: how controller input reaches GTA while it isn't in front</b></summary>

**The problem:** GTA accepts a controller even when another window is in front. Steam Input takes it away, though: Steam keeps
checking which window is in front and loads a layout for it. You can watch it in `Steam\logs\controller_ui.txt`:

| In front | Steam loads | Does input reach GTA? |
|---|---|---|
| GTA | GTA's layout (AppID 3240220) | yes |
| a normal program, e.g. browser or Discord | the desktop layout (AppID 413080), often empty | no |
| a program with admin rights, e.g. the hub | nothing (“Privileged process”) | yes |

**The solution:** Steam has a command that holds one game's layout no matter what is in front. You can try it yourself
(Windows+R):

| Command | Effect |
|---|---|
| `steam://forceinputappid/3240220` | the controller stays with GTA V Enhanced |
| `steam://forceinputappid/0` | back: Steam decides again |

Valve has no guide for it, other programs such as [Special K](https://github.com/SpecialKO/SpecialK/pull/1) use the command too.
If Valve changes it, background mode stops working, the keyboard way doesn't.

**Measured** (GTA never in front, change in GTA's picture, 0 = nothing happened):

| GTA | Input | without the command | with the command |
|---|---|---|---|
| behind other windows | A | 0 | 162 |
| behind other windows | turn the camera | – | 43 (not turning: 1) |
| minimized | turn the camera | – | 43 (only minimizing and showing again: 4) |

**What the hub does with it:**
- **Background mode:** when a script starts, the hub sends the command and plugs in a virtual controller. A few seconds after
  the last script is done it unplugs it, so your own controller works in the game. It resets Steam when
  you stop, when the hub closes and, after a crash, at the next start.
- **Your own hardware controller stays with GTA:** in the settings under “Hub”, on from the start. You keep playing with your controller while you use the browser or
  Discord. This needs no driver. Turn it off if you want to play another game with the controller while GTA runs.
- **Minimized isn't enough:** after 120 seconds minimized in one go, GTA kicks you from the session for being idle (measured
  twice: 117 s still in, 123 s out). Input doesn't help: moving, Y and the phone, each sent every 25 s, all ended in the kick.
  So while a script runs, the hub keeps a minimized GTA open but invisible beside your
  screens. Click it and it moves right back to its place; afterwards it is minimized again.

**What you need:** Steam Input on for GTA, GTA started through Steam and, once, two free programs: **ViGEmBus** is the
virtual controller, **HidHide** hides it from all other games. They belong together, the hub always installs both. If one is
missing, the hub offers them when you switch the mode on; the PC needs one restart afterwards. Only the drivers are
added, with no Start menu entries, shortcuts or updater. You can remove them in Windows under “Installed apps”. The command applies to every controller on your PC: while it is active, none of them
controls the desktop or another game. If something gets mixed up afterwards, `steam://forceinputappid/0` helps.

**Your own Xbox controller** stays connected the whole time. While a script runs, it does not reach GTA, so you can play another
game with it. Afterwards it controls GTA again. GTA only ever listens to one controller, so the hub passes yours on through its
virtual one for as long as GTA is running. If you start the hub when you are already playing GTA with the controller and nothing
moves during AFK, turn it off and on again once. Other controllers (PlayStation, Switch) are not passed on.
Steam announces it once when GTA is running. You can turn that message off in Steam under Settings → Notifications.

Windows 11 itself can be used with a controller whenever the taskbar, tray, Start menu or a Windows app is in front. The virtual
controller would click around in there. So before every press the hub takes the focus away from such a window at once, and apps get it
back shortly after. See [`Lib/padguard.py`](Lib/padguard.py).

HidHide only lets Steam and GTA see the virtual controller. The hub adds this when it plugs the controller in and removes it again
afterwards, even after a crash. It never touches your real controllers or your own HidHide entries
([`Lib/hidhide.py`](Lib/hidhide.py)).

In the code it's all in [`Lib/steamhold.py`](Lib/steamhold.py).

</details>

## Requirements

- Windows 10/11, GTA V Enhanced on Steam (Epic works for starting GTA, not for switching accounts)
- Python 3.12 – the setup installs it if it's missing
- **Steam Input must stay ON for GTA** (Steam → GTA V Enhanced → Properties → Controller), otherwise the virtual
  controller doesn't reach the game
- Only for AFK in the background: **ViGEmBus** and **HidHide**, always both together. The setup and the hub offer them; without them
  AFK works “In the foreground”
- **Windows text recognition** reads what GTA shows. If your PC doesn't have it, the hub offers it and installs it with one click,
  straight from Microsoft.
- Text recognition (safes, staff, crew, cars) uses the OCR built into Windows. The hub
  understands GTA in **English and German**; for German GTA Windows needs the German language pack. The English wording of
  safes, staff and garages comes from the game's own texts and hasn't been tried in a running English GTA yet – if something
  isn't recognized, please [open an issue](https://github.com/Insolvenzberater/GTA-Hub/issues) with a screenshot.
- Nothing else for the crew chat (if no suitable browser exists at all, the hub offers Google Chrome); joining with
  F10 needs the Discord app

## Setup

1. Download **`GTA-Hub-….zip`** from [Releases](https://github.com/Insolvenzberater/GTA-Hub/releases/latest) and
   unzip it, e.g. to `Documents\GTA-Hub`.
2. Double-click **`Setup.cmd`**. If Windows says “Windows protected your PC”: “More info” → “Run anyway”.
3. Pick the language, choose the extras, **Install**. The setup gets Python 3.12 (if missing), creates the `.venv`
   environment, installs all packages and puts a **GTA Hub** shortcut with the logo into the Start menu (and on the
   desktop if you like). With “Start with Windows” the hub starts hidden in the tray at every sign-in – without an
   admin prompt.
4. From now on start the hub with **GTA Hub** and its green logo: in the Start menu, on the desktop or right in the hub folder.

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
- `GTA-Hub.pyw /background` starts it hidden in the tray (for the Windows startup folder).
- Your data (settings, log, player list, account names) lives in `data/` – that folder is never part of the
  repository.
- While a script runs, the PC stays awake (screens may still turn off).
- If a hub is already running, a new one only takes over while the old one is idle – nothing gets interrupted.

## Hotkeys

These are the defaults. You can change every key on the Hotkeys page, except the Home button and Esc.

| Key | Action |
|---|---|
| F1 – F6 | Macros (only while GTA runs and macros are on). In GTA, F1 – F8 also work while you hold Shift, so you can use them while sprinting |
| Your key | Your own macros from the “Hotkeys” page (only while GTA is in front and macros are on), hold Esc for 1 s = cancel |
| M3 (middle mouse button) | GTA instant stop (F5, Esc) – only while GTA is in front, otherwise a normal click |
| Controller Home button | GTA instant stop – the Xbox button in the middle (Xbox controller, XInput), only while GTA is in front. If Steam or Game Bar opens an overlay too, turn the button off there |
| T | Open the overlay with whatever you have set up: crew chat, map, teleporter. Esc closes it. The chat needs Discord, the other two don't. With nothing set up, T stays GTA's own chat (Shift+T always does) |
| F7 | Show or hide the chat overlay (only while GTA is in front) |
| F8 | Collect cashflow once, like the “Collect once” button (only while GTA is in front; rising tone = starts, double beep = not due yet, a reminder is set; low = busy) |
| F9 | Anti-Save off – only while Anti-Save is on (falling tone = off, low = error) |
| Pause | Close GTA instantly, without asking – also while a script is running |
| End | Job warp – only in a job and only with the scripts enabled; press again = cancel |
| F10 | Join the crew lobby (only while GTA is in front) |
| F11 | Commend your crew (only while GTA is in front) |
| Hold Esc for 1 s | Abort the running script – while mouse and keyboard are locked |
| Shift+F11 | Open the hub, or hide it and go back to GTA |
| Shift+F12 | Restart the hub (not while something runs) |

<details>
<summary><b>Crew chat: all controls</b></summary>

| In the chat (after T) | Action |
|---|---|
| ↑ / ↓ | Pick a message to reply to, scroll past the shown ones into older messages |
| Page↑ / Page↓, mouse wheel | Scroll 5 messages at a time (wherever the cursor is) |
| Click a message | Reply (again = cancel) |
| Right-click a message | Insert @name at the cursor |
| @ + Tab | Complete a name, Tab again = next match |
| Enter | Send – only to the remembered crew channel, slash commands are blocked |
| Esc, click elsewhere, Alt+Tab | Close the input, back to the bottom |

- When you're scrolled up, the arrow "N newer" sits at the bottom: one click jumps all the way down. If you tab out, the
  chat remembers the spot. One to three messages up, it goes back down by itself with the next new message.
- To send, the hub briefly brings the hidden browser window to the front, types into Discord's empty message
  box and presses Enter. If the box isn't empty or the channel is a different one, it sends nothing and tells
  you why.

</details>

<details>
<summary><b>Input lock</b></summary>

While a script sends keys to GTA (Arena Grind, a Cashflow run, the anti-AFK move, Cars, a macro test), real
keys and mouse movement are blocked, so you can't disturb it by accident – only what the hub sends gets
through. In the waits in between, mouse and keyboard are free. The built-in macros (F1 to F6)
never block anything: you can keep driving, walking and aiming. **Hold Esc for 1 second** to unlock and abort: Cashflow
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
  in `data\account-backup` the first time. Changes from the “GTA hotkeys and graphics” page take the same route.
- ★ Main account: its Steam Input settings and GTA launch options apply to all accounts (copied while Steam is
  closed).

</details>

<details>
<summary><b>Night mode</b> with FanControl and SignalRGB (optional)</summary>

| Switch | When a script starts | When it stops |
|---|---|---|
| FanControl: quiet fans | starts FanControl with your quiet profile | closes FanControl (if it was already open: your previous profile) |
| SignalRGB: lights off | closes Wallpaper Engine, opens SignalRGB (your effect there is black) | closes SignalRGB |

The switches are on the Scripts page in the AFK and Arena Grind tabs, separate for each script. If a program is still missing, it shows a “?” and a click explains step by step how to get it.

Only what was actually changed is reset – and only once no running script still has it ticked. If the script is already
running, the tick takes effect right away.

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
| Controller | ViGEmBus + `ViGEmClient.dll`, HidHide hides it from other games |
| Mute GTA | pycaw (Windows audio sessions, GTA only) |
| Timings | real milliseconds (hold = key down to up, pause = up to the next key); defaults in `Lib/timings.py`, your changes in `data\timings.json` |

```
GTA-Hub.pyw     main script
Lib/            building blocks (window, overlay, image search, text recognition, input, hook, language …)
Module/         crew, channel mirror, cars, Cashflow, Arena War, macros, accounts, GTA start, GTA window …
docs/           pictures for this README
data/           your settings + log (not in the repo)
```

The FindText tool (to capture player strings for Arena Grind) is `Lib\FindTextV1.ahk` and needs AutoHotkey v1.
If you used the old AutoHotkey hub, the first start imports its data once. The AutoHotkey version is still
available under the tag [`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

</details>

## Disclaimer

Use at your own risk. Macros and scripts that automate GTA Online can be against Rockstar's terms of service. The crew
chat runs through your own Discord login in a hidden browser; Discord doesn't allow automating user accounts, so a
remaining risk is possible there too.

This project is not affiliated with Rockstar Games or Take-Two Interactive.

## Credits

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) and
  [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) by Nefarius Software Solutions e.U. – virtual controller
- [HidHide](https://github.com/nefarius/HidHide) (MIT), also by Nefarius – hides it from other games
- Vehicle data: [Broughy1322](https://docs.google.com/spreadsheets/d/1nQND3ikiLzS3Ij9kuV-rVkRtoYetb79c52JWyafb4m4) (top speeds, lap times, prices) and
  [metoxys](https://docs.google.com/spreadsheets/d/1Mz0V4opO54dNoOO3aCPI5kI_PqfOfSyauNhtH-aNIeA) (acceleration, braking, cornering);
  German names and handling values from [gta-v-data-dumps](https://github.com/DurtyFree/gta-v-data-dumps). Values nobody has measured
  are estimated from those and marked “≈”
- FindText by FeiYue (AutoHotkey forum) – image search, reproduced in Python
- [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw),
  [comtypes](https://github.com/enthought/comtypes)

## License

[MIT](LICENSE) – third-party files in `Lib/` keep their own licenses, see [THIRD-PARTY.md](THIRD-PARTY.md).
