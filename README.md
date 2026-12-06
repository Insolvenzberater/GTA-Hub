# GTA Hub

A small AutoHotkey v2 hub for **GTA V Enhanced** (PC) – it keeps your businesses running while GTA sits in the background.
English and German UI (switch at the bottom left: **DE | EN**).

![Cashflow](docs/cashflow.png)

## Features

- **Cashflow**: sends out your crews (hangar, warehouse, agents), empties the safes and keeps you from being kicked for being AFK. Uses a virtual Xbox controller, so GTA can stay in the background while you do something else.
- **GTA + Cashflow**: starts GTA via Steam or Epic, goes through story mode into an invite-only session and then starts Cashflow.
- **Arena Grind**: starts the Arena War AFK script (`Module/ArenaWar.ahk`, AutoHotkey v1) for 2–3 accounts, with a saved player list.
- **Macros**: F1–F3 and F5/F6 for the interaction menu (snacks, armor, store car, request/store Sparrow) – F4 stays free for Alt+F4. Only active while GTA runs.
- **GTA settings**: keeps a safe copy of your `settings.xml` and restores it after the hub's GTA start.
- GTA is muted while it's in the background, **Shift+F11** opens/hides the hub, optional mini overlay.

![GTA start](docs/gta-start.png)

## Requirements

- Windows 10/11, GTA V Enhanced (Steam or Epic)
- [AutoHotkey v2](https://www.autohotkey.com/) (64-bit) – plus AutoHotkey v1.1 only for Arena Grind
- **ViGEmBus driver** – the installer is in `Lib/`, the hub offers to install it (click the controller status)
- **Steam Input must be ON for GTA** (Steam → GTA V Enhanced → Properties → Controller). Without it the virtual controller doesn't reach the game.

## Usage

1. Download or clone this repository.
2. Run `GTA-Hub.ahk` (it asks for admin rights – needed to send input to GTA).
3. Your data (log, player list, settings copy) is created in `Daten/` – that folder is never part of the repository.

Tip: a shortcut to `GTA-Hub.ahk /hintergrund` in the Windows startup folder starts the hub hidden in the tray.

## Folders

| Folder | Content |
|---|---|
| `GTA-Hub.ahk` | the hub (window, tray, hotkeys) |
| `Module/` | Cashflow, GTA start, Arena Grind, macros, GTA settings, mute |
| `Lib/` | UI, language, overlay, ViGEm wrapper, FindText, driver installer, icon |
| `Daten/` | your personal data (created on first start, ignored by git) |

## Disclaimer

Use at your own risk. Automating GTA Online may be against Rockstar's terms of service.
This project is not affiliated with Rockstar Games or Take-Two Interactive.

## Credits

- [ViGEmBus](https://github.com/nefarius/ViGEmBus) (BSD-3-Clause) and [ViGEmClient](https://github.com/nefarius/ViGEmClient) (MIT) by Nefarius Software Solutions e.U. – virtual controller
- FindText by FeiYue (AutoHotkey forum) – image search

---

## Deutsch

Kleiner AutoHotkey-v2-Hub für **GTA V Enhanced**: Cashflow (Crews losschicken, Safes leeren, Anti-AFK über einen virtuellen Xbox-Controller – GTA darf im Hintergrund bleiben), GTA-Start bis in eine Einladungssitzung, Arena-Grind, F-Tasten-Makros (F4 bleibt frei) und Schutz deiner GTA-Einstellungen. Sprache unten links umschalten (**DE | EN**), **Umschalt+F11** öffnet den Hub.

Voraussetzungen: AutoHotkey v2 (64-Bit), für Arena-Grind zusätzlich v1.1, ViGEmBus-Treiber (Installer liegt in `Lib/`), **Steam Input für GTA an**. Start: `GTA-Hub.ahk` ausführen. Deine Daten landen in `Daten/` und gehören nie zum Repository.

## License

[MIT](LICENSE)
