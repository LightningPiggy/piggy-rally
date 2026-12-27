<p align="center">
  <img src="docs/social-preview.png" width="100%" alt="Piggy Rally · Lightning Piggy">
</p>

<p align="center">
  <a href="https://github.com/LightningPiggy/piggy-rally/releases/download/v1.2.7/Piggy-Rally.mpk"><img width="420" src="docs/download.svg" alt="Download Piggy Rally v1.2.7 for MicroPythonOS"></a>
</p>

<p align="center">
  <strong>LIGHTNING PIGGY ARCADE</strong>　⚡　MicroPythonOS 0.25.0　·　Offline　·　One finger<br>
  <a href="#play">Controls</a>　·　<a href="https://github.com/LightningPiggy/piggy-rally/releases/tag/v1.2.7">Release notes</a>　·　<a href="app/assets/">Source</a>　·　<a href="tests/">Tests</a>　·　<a href="LICENSE.md">MIT</a>
</p>

# Piggy Rally

**One pig. Two pedals. A suspicious lack of roads on the Moon.**

Race the blue lightning buggy as far as a charge will take you. Grab green batteries, balance on the crests and leave your old record behind at the chequered flag.

| 🌵 Desert | 🌙 Moon | 🎄 Christmas |
| :---: | :---: | :---: |
| ![Desert](screenshots/320x240-day.png) | ![Moon](screenshots/320x240-moon.png) | ![Christmas](screenshots/320x240-christmas.png) |
| Carry speed into the hills. | Gravity is 57% lower. Coast on long jumps. | Brake early on the snow. |

**Hill challenge**　Can you reach **2,000 m** on all three courses? Each course keeps its own record. Tap the gold arrows on the title screen to pick a route.

## Play

Install [Piggy-Rally.mpk](Piggy-Rally.mpk) with the MicroPythonOS app installer. Hold **Drive** to set off.

| Pedal | On the ground | In the air |
| --- | --- | --- |
| Right | Accelerate | Nose up |
| Left | Brake, then hold for 0.2 s after stopping to reverse | Nose down |
| Neither | Coast or roll back for a run-up | Let gravity do the work |

Aim to land on both wheels. If you tip onto one wheel, press the opposite pedal to recover. A helmet strike or an empty battery ends your run.

| Charge up | Catch some air | Beat your best |
| :---: | :---: | :---: |
| ![Battery](screenshots/320x240-battery.png) | ![Jump](screenshots/320x240-jump.png) | ![Record](screenshots/320x240-record.png) |

### The road to 3,000 m

The first green battery is at **99 m**. Full throttle should leave about a quarter of a tank. After that, batteries appear every **123 m** and refill the whole tank, even in mid-air. Each golden spark adds 0.4 percentage points. At 35% charge, **REFILL** tells you how far away the next battery is.

| Distance | Charge saving per stretch | First rollback allowance |
| --- | --- | --- |
| 99 m | 16 percentage points | Up to 10% |
| 2,000 m | 5 percentage points | Up to 10% |
| 2,500 m | 2 percentage points | Up to 5% |
| 3,000 m and beyond | None | None |

The hills are about 41% taller at 2,000 m than at 200 m. Low-speed traction gets worse through 2,500 m. If you stall, lift off and roll back for another run-up. The allowance tapers between 2,000 and 3,000 m. There’s no finish line.

### Pit stop

Tap the top strip, slide up from a pedal, swipe from the left or open the system drawer to pause. **Resume** continues your run. **Exit** abandons it. **Retry** lets you change course before you drive again.

The speaker cycles between music with effects, effects only and silent play. Your sound setting, last course and best distances are saved on the device.

The buggy follows both wheel contacts. Its suspension settles the chassis after a jump. Physics runs in fixed 60 Hz steps and the display interpolates between them, with a four-step catch-up limit after a stall.

## Build and check

Run these from the project root with Python 3. The included artwork is ready to package. Regenerating it with `python3 scripts/art.py` and running desktop tests require Pillow 12.1 or later.

```sh
python3 package.py
python3 -m unittest discover -s tests -v
python3 tests/run_desktop.py /path/to/MicroPythonOS
```

The desktop runner needs a built Linux emulator at `lvgl_micropython/build/lvgl_micropy_unix`. It extracts the MPK into temporary filesystems, starts it through AppManager, sends simulated touch input, accelerates the game clock, and reopens it to verify the sound preference, course selection and independent distance records. Tests use a dummy audio output, without speaker playback. It saves [screenshots](screenshots/) at 320×240, 240×320, 320×170, 800×480 and 720×720. Square displays use inset controls for a circular bezel.

Tested with the MicroPythonOS 0.25.0 desktop runtime and an 8 MiB heap. The supplied Unix executable faults on interpreter teardown even for a one-line script. The runner checks the completed assertions and stops each process after its success signal. A separate USB check on an 800 × 480 ESP32-P4 running MicroPythonOS 0.25.0 verified installation, launch, simulated touch input and non-silent PCM with the amplifier enabled. The check did not measure physical touch accuracy, speaker quality or sustained frame rate.

## Credits and security

The opening wordmark comes from the [Lightning Piggy app](https://github.com/LightningPiggy/LightningPiggyApp). See the [MIT licence](LICENSE.md) and [security policy](SECURITY.md).

🪽 **Next cabinet**　[Leave the wheels behind and fly the orchard in Flappy Pig](https://github.com/LightningPiggy/flappy-pig).
