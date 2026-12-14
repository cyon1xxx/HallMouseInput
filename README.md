<p align="center">
  <img src="logo.png" alt="HallMouseInput logo" width="180">
</p>

<h1 align="center">HallMouseInput</h1>

<p align="center">
  Mouse steering and analog Hall effect keyboard pedals for racing games on Windows, through vJoy.
</p>

---

HallMouseInput turns your mouse into a steering wheel and your Hall effect keyboard into analog pedals. It is made mainly for **EA SPORTS F1** and **Assetto Corsa**, and sends its output to a virtual joystick.

## Features

- **Mouse steering** using Windows Raw Input, so it keeps working when a game hides or locks the cursor
- **Analog throttle and brake** from key travel on supported Hall effect keyboards
- **Other pedal options:** mouse up/down, ordinary keys, or an XInput gamepad's triggers and sticks
- **Adjustable feel:** wheel rotation, sensitivity, steering curve, auto-center, deadzone and pedal curve
- **Game profiles** for F1, Assetto Corsa, BeamNG.drive and Euro Truck Simulator 2, plus your own
- **Rebindable controls**, including 8 virtual joystick buttons
- **Live display** of steering angle, brake and throttle
- **Bind helper** that moves one axis at a time so a game can detect it

## Supported keyboards

| Keyboard | Requirements |
|---|---|
| AJAZZ AK680 MAX | Official AJAZZ Driver software installed, keyboard connected by cable |
| Wooting (Experimental, not tested yet) | The `hidapi` Python package (included in the built `.exe`) |

No Hall effect keyboard? Choose **None** and use the mouse, normal keys or a gamepad.
More supported keyboard incoming...
If u had feedback, just feel free to dm me @cyon1xx in Instagram or @cyon1xx in Discord

## NEEDS VOLUNTEER FOR KEYBOARD TESTER

In order to support more keyboards, i need a volunteer to test this software to any other hall effect keyboards from any brands. Such as Keychron, ATK, AULA, etc, now it only support AJAZZ (the one that i used) and Wooting (not tested, i just think of it)

So if u have any of these hall effect keyboards and ready to volunteer, dm me on Discord @cyon1xx

That'll help a lot, Thanks :)

## Requirements

- Windows
- [vJoy](https://github.com/jshafer817/vJoy/releases), with **device 1** enabled and:
  - axes **X**, **Y** and **Z**
  - at least **8 buttons**
- Python 3 (to run from source or build the `.exe`)

## Installation

1. Install vJoy and set up device 1 in **Configure vJoy**.
2. Download or clone this repository.
3. Run it from source:

```bat
py -m pip install hidapi
py HallMouseInput.py
```

Or build a standalone `.exe` by running `build_exe.bat`. The result is `dist\HallMouseInput.exe`.

## Quick start

1. Open HallMouseInput and pick your game profile.
2. Pick your keyboard under **Hall effect keyboard**.
3. In your game's control settings, assign each axis. Click **Steer**, **Gas** or **Brake** in the app, then switch to the game. The axis starts moving after 3 seconds.
4. Press **F8** to start driving, and **F8** again to stop.

| Output | vJoy axis |
|---|---|
| Steering | X |
| Throttle | Y |
| Brake | Z |

## Default controls

| Action | Default |
|---|---|
| Steer | Mouse left / right |
| Throttle | `W`, or mouse up |
| Brake | `S`, or mouse down |
| Start / stop | `F8` |
| Recenter | `Enter` or scroll up |
| Buttons 1, 2, 3 | Left, right, middle click |
| Buttons 4 to 8 | Not set |

To change a binding, click it and press the new key. `Esc` clears it.

With a supported keyboard selected, pedals bound to a letter, number or `Space` become analog automatically. Binding a pedal turns off mouse pedals. You can turn them back on with the checkbox.

## Settings

| Setting | What it does |
|---|---|
| Wheel rotation | Total rotation of the virtual wheel, 180 to 1080 degrees |
| Steering sensitivity | How far the wheel turns for each mouse movement |
| Steering curve | Above 1.0 is gentler near the center, below 1.0 is sharper |
| Auto-center | How fast the wheel returns to center when the mouse is still (0 = off) |
| Mouse pedal speed | How fast mouse movement applies gas or brake |
| Analog deadzone | Ignored travel at both ends of an analog pedal |
| Analog pedal curve | Above 1.0 gives finer control early in the key press |

The presets are starting points. Tune them in game and press **Save**. To make a new profile, type a name in the **Game** box and press **Save**.

Settings are stored in `%APPDATA%\mouse_wheel.json`.

## Troubleshooting

| Message or problem | Fix |
|---|---|
| vJoy not found | Install vJoy, then restart the app |
| vJoy device 1 is busy or missing | Close other feeders such as FreePIE and check Configure vJoy |
| Enable axes X, Y and Z | Turn those axes on in Configure vJoy |
| AK680 MAX not found | Connect by cable and check that the AJAZZ Driver is installed |
| AJAZZ Driver installed somewhere else | Set the `AJAZZ_IOT_DRIVER` environment variable to the full path of `iot_driver.exe` |

Two helper scripts are included:

- `diagnose.py` lists the devices seen by the AJAZZ helper and Windows, and saves them to `diagnose.txt`
- `keytest.py` shows live key depth for the AK680 MAX

## Project structure

```
HallMouseInput.py   Main app: UI, mouse input, vJoy output
hall.py             Hall keyboard reader (AJAZZ and Wooting)
ajazz/              AJAZZ AK680 MAX driver client and key layout
build_exe.bat       Builds the standalone .exe with PyInstaller
diagnose.py         Device diagnostics
keytest.py          Key travel test
```

## Credits

- The code in `ajazz/` is under the MIT License, © 2026 rodrigokdas. See [`ajazz/LICENSE`](ajazz/LICENSE).
- The Wooting report formats follow [WootingKb/wooting-analog-sdk](https://github.com/WootingKb/wooting-analog-sdk).
- [vJoy](https://github.com/jshafer817/vJoy) provides the virtual joystick.

## Disclaimer

This is an unofficial project and is not affiliated with EA, Codemasters, Kunos Simulazioni, AJAZZ or Wooting. All trademarks belong to their owners.

## Is this vibecoded

Yes, a simple yes, but i think its useful enough no?
