# GTA Hub

A Python hub for **GTA V Enhanced** (PC): it keeps your businesses running, starts GTA into an invite-only
session, grinds Arena War and switches Steam accounts – all from one window.
English and German UI: picked from your Windows language, switch at the bottom left (**DE | EN**).

🇩🇪 [Deutsche Anleitung](README.de.md)

## Features

| Page | What it does |
|---|---|
| **Steam account** (top left) | Who is signed in. Click it to pick another account → "Restart now" (closes GTA, switches Steam and only starts GTA – then you take over) or "Later" (at the next GTA start via the hub). "View all accounts …" shows an overview. |
| **Crew** | Join your crew lobby: the hub opens the Discord channel with the GTA invites (enter its link once), finds the newest invite with Windows text recognition (scrolls up if needed), clicks “Join” once and then confirms the join question in GTA with Enter. “Quiet” (default): Discord is in front only briefly, reading and clicking happen in the background, your mouse stays put. “Read crew” presses Z in GTA, reads the player list and puts a ready `/commend` line for everyone in your CEO/MC (same colour as you) into a text field to copy. “Channel mirror” reads the crew channel from the Discord window every 2 s (Discord may be behind or on the 2nd monitor, not minimized) and shows it on the page and, if you like, as a click-through overlay over GTA (borderless/windowed). F8 in GTA opens a small input: Enter types the message into Discord's empty message box and sends it, only in the remembered crew channel (slash commands are blocked) – no bot, no Discord token |
| **Cashflow** | Sends out your crews (hangar, warehouse, agents – staff already on a job are skipped), empties the safes (empty ones are spotted via Windows text recognition – “ist leer” – and skipped; if the app already says “Alle deine Mitarbeiter sind gerade beschäftigt” or “Keine Einkünfte abzuholen”, that whole part is skipped) and keeps you from being kicked for being AFK (every 45–75 s – with GTA in the background, GTA counts you as AFK after ~90 s) – with the keyboard (GTA only comes to the front for a run or an anti-AFK move, in between it is minimized and muted; with a second monitor (*Window while AFK* switch), GTA instead switches to a 1024×768 window at 60 FPS when Cashflow starts – by default in the second monitor's top-left corner, or wherever you drag it in *Settings → Hub* (a view of your monitors), and back to borderless fullscreen at 120 FPS when you stop it – your main monitor stays free; the *Fullscreen* / *Window* buttons in the sidebar send the same key sequences whenever you like and grey out whatever GTA already is; 🔇 next to *Close GTA* mutes only GTA in the Windows volume mixer, even in the foreground), or with a virtual Xbox controller while GTA runs in the background. Starts GTA itself when needed and restarts it after a crash (AFK overnight). Every start collects only once 50 min have passed since the last collection (remembered per Steam account, in UTC) – right away if that was longer ago or unknown. *AFK Cashflow* keeps running, *Collect once* does one run, frees everything and reminds you with a tray message and a money sound when it is due again; ✋ next to it just remembers the time when you collected by hand. *Order staff* and *Empty safes* do only that part, once. |
| **Arena Grind** | Arena War AP farming with 2–3 accounts, runs inside the hub. Saved player list. GTA only has focus while the hub sends input, in between it stays visible in the background and muted. |
| **Anti-Save** | GTA can't save (a firewall rule blocks Rockstar's save server) → replay a heist finale. F9 toggles it; while it's on, a small red "ANTI-SAVE ON" overlay stays on top (never takes focus from GTA, can be moved). Steps and heist list are on the page. |
| **Macros** | F1 snacks, F2 armor, F3 store car, F5/F6 Sparrow, M3 (middle mouse button) GTA instant stop. F4 stays free for Alt+F4. Only active while GTA runs – M3 only while GTA is in front. |
| **Cars** | Garage system: *Scan garages* opens interaction menu → Manage vehicles → Vehicle locations and reads every garage with all its slots using Windows text recognition – empty slots too, so nothing has to be set up first. Lists with 11–20 slots are read top, one Up, bottom. Garages with floors (office garages, nightclub, Arena Workshop, Eclipse Blvd garage, Vinewood Car Club, mansions …) are read floor by floor and listed on the right as special garages. The scan never presses Enter in a car list there (that would move the car). Pick a car and *Request*: the hub calls the mechanic on the phone (how often “Up” in the contacts is set on the page), goes to the garage and the car and orders it – checking first that the right garage and car are highlighted. Saved per Steam account. |
| **Debug** | Shows every key sequence – picked from the *Key sequences* dropdown: General (Fullscreen/Window), AFK scripts (Cashflow, Arena War), Cars script (scan & mechanic), Macros (interaction menu, Instant Stop); each split into sections – with its timings – count, hold and pause per step – and lets you tune them. Two sets, 60 and 120 FPS: macros always use 120, going into the window 120 and back to fullscreen 60, Cashflow the set matching GTA's FPS. Changes apply from the next run and are saved in `Daten\timings.json`; each sequence can be reset to default. Pick a step to change its key (dropdown), counts and times (−10/−1/+1/+10 apply instantly); *＋ Step*, *Delete*, ▲/▼ edit the sequence; Blue bars and sequences collapse (click the bar or ▾/▸, *Collapse all / Expand all* for everything) everything starts collapsed and the hub remembers what you expand; turquoise system times (Activate, Focus, Poll …) are adjustable too and can be hidden with *System times*; right-click a sequence to reset it. To test, tick sequences or single steps, set *how often* and press *▶ Send checked*; the coloured status line shows what is being sent (mouse/keyboard briefly locked, hold Esc 1 s to stop). Arena War isn't adjustable here yet. |
| **Settings** | Keeps a safe copy of your GTA `settings.xml` and restores it after every hub start. Tab **Hub**: window size 860 × 620, 1600 × 900 (default) or 1920 × 1080. |

**GTA settings for all profiles:** whatever you change in one GTA profile (pause menu, key bindings) applies to
all your other profiles (accounts) as soon as GTA is closed. Only the menu values and the key bindings are
touched – never account data, caches or save games.

## Requirements

- Windows 10/11, GTA V Enhanced on Steam (Epic works for starting GTA, not for switching accounts)
- Python 3.12
- For controller mode: the **ViGEmBus** driver – the installer is in `Lib/`, the hub offers to install it
- **Steam Input must stay ON for GTA** (Steam → GTA V Enhanced → Properties → Controller). Without it the
  virtual controller doesn't reach the game.
- Text recognition (empty safes, busy staff, Crew, Cars) uses the OCR built into Windows with the German language
  (Windows Settings → Time & language → Language: add German, it brings the OCR along). It is made for GTA in
  German; English GTA texts are only partly covered so far.

## Setup

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\pythonw.exe .\GTA-Hub.pyw
```

- The hub restarts itself as admin (the input lock needs it) – Windows asks once.
- `GTA-Hub.pyw /hintergrund` starts it hidden in the tray (for the Windows startup folder).
- Your data (settings, log, player list, account names) is created in `Daten/` – that folder is never part of
  the repository.
- While a script runs, the PC stays awake (screens may still turn off).
- If a hub is already running, a new one only takes over while the old one is idle – nothing gets interrupted.

## Hotkeys

| Key | Action |
|---|---|
| F1 F2 F3 F5 F6 | Macros (only while GTA runs and macros are on) |
| M3 (middle mouse button) | GTA instant stop (F5, Esc) – only while GTA is in front, otherwise a normal middle click; skipped while a script runs |
| F2 | Panic while Arena Grind runs: closes GTA + script |
| F8 | Type into the crew channel (only while GTA is in front and the channel mirror is on) |
| F9 | Anti-Save on/off (rising tone = on, falling = off, low = error) |
| Hold Esc for 1 s | Pause Cashflow ("Resume" in the hub), stop Arena Grind – while mouse and keyboard are locked |
| Shift+F11 | Open the hub, or hide it and go back to GTA |
| Shift+F12 | Restart the hub (loads changed code; not while something runs) |

## Input lock

While Arena Grind runs, and while Cashflow (keyboard) does a run or an anti-AFK move, real keys and mouse
movement are blocked, so you can't disturb the script by accident – only what the hub sends gets through.
During Cashflow's wait between runs, mouse and keyboard are free. **Hold Esc for 1 second** to unlock: Cashflow
pauses (Shift+F11 → "Resume" continues with the remaining time, an interrupted run is repeated), Arena Grind
stops. Ctrl+Alt+Del always works.

## Night extras (optional, on the Cashflow and Arena Grind pages)

| Checkbox | When a script starts | When it stops |
|---|---|---|
| Quiet fans | FanControl profile `NACHTMODUS` | back to `userConfig` |
| Lights off | closes Wallpaper Engine, opens SignalRGB (profile "alles aus") | closes SignalRGB |

Each script has its own checkboxes. Only what was actually changed is reset – and only once no running script
still has it ticked.

## Anti-Save

Windows Firewall rule `GTA-Hub-Anti-Save` blocks outgoing traffic to `192.81.241.171`. The hub checks that the
rule exists and the firewall is on, turns it off by itself when GTA or the hub closes, and beeps if it has been
on for more than 10 minutes.

## Steam accounts

Your GTA account is tied to your Steam account, so switching means switching Steam – like the TcNo account
switcher: close Steam, set `AutoLoginUser` (registry) and `AutoLogin` in `config\loginusers.vdf`, restart Steam
(via Explorer, so not as admin). No password – this only works with accounts Steam saved with "Remember me".

- Looking changes nothing; it only switches after you confirm.
- Steam windows that open during the start (library after signing in, the full window when Steam boots for
  GTA) are closed like with the X once GTA is up – Steam keeps running in the tray. Windows that were already
  open stay open.
- ★ Main account: its Steam Input settings and GTA launch options are copied to the other accounts when
  switching (only while Steam is closed).
- GTA settings: the shared state is kept in `Daten\gta-einstellungen.json`; the very first one comes from the
  ★ main account. New profiles and files GTA just created only receive it. Only two files are touched:
  `control\user.xml` (key bindings) as a whole, and from `pc_settings.bin` only the real menu values, written
  into each profile's own file. That file also holds per-account timestamps and IDs – copying it whole makes
  GTA fail with "your save could not be downloaded from the Rockstar cloud servers". Originals are backed up
  in `Daten\konten-sicherung` the first time.

## How it works

| Task | Solution |
|---|---|
| UI | PySide6 (Qt 6), tray, Anti-Save overlay |
| Image search | NumPy + OpenCV `matchTemplate`, reproducing FindText 1:1 (same hits, same choice) |
| Input | Win32 `SendInput` via ctypes, tagged so the hub's own keyboard hook ignores it |
| Hotkeys | own low-level hook (`WH_KEYBOARD_LL`), re-installed as soon as GTA is in front |
| Input lock | low-level keyboard + mouse hooks swallow everything untagged, plus `BlockInput` while sending |
| Keep the PC awake | `SetThreadExecutionState` |
| Controller | ViGEmBus + `ViGEmClient.dll` (Steam Input must stay **on**) |
| GTA muted in the background | pycaw (Windows audio sessions, GTA only) |
| Text recognition | built-in Windows OCR (`Windows.Media.Ocr`) via a small hidden PowerShell helper (`Lib/ocr.ps1`) – nothing to download; reads the GTA window in the background (`PrintWindow`) |
| Timings | All times are real milliseconds (hold = key down to up, pause = up to next key); defaults in `Lib/timings.py` |

## Folders

```
GTA-Hub.pyw     main script
Lib/            building blocks (window, image search, input, hook, language …)
Module/         Cashflow, Arena War, macros, crew, cars, accounts, GTA start, GTA window, GTA settings, GTA sound
Daten/          your settings + log (not in the repo)
```

The FindText tool (to capture player strings for Arena Grind) is `Lib\FindTextV1.ahk` and needs AutoHotkey
v1. If you used the old AutoHotkey hub, the first start imports its data from `..\GTA-Hub\Daten` once. The
AutoHotkey version is still available under the tag
[`autohotkey`](https://github.com/Insolvenzberater/GTA-Hub/tree/autohotkey).

## Disclaimer

Use at your own risk. Automating GTA Online may be against Rockstar's terms of service.
This project is not affiliated with Rockstar Games or Take-Two Interactive.

## Credits

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) and
  [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) by Nefarius Software Solutions e.U. – virtual controller
- FindText by FeiYue (AutoHotkey forum) – image search, reproduced in Python
- [PySide6](https://doc.qt.io/qtforpython-6/), [OpenCV](https://opencv.org/), [NumPy](https://numpy.org/),
  [psutil](https://github.com/giampaolo/psutil), [pycaw](https://github.com/AndreMiras/pycaw)

## License

[MIT](LICENSE)
