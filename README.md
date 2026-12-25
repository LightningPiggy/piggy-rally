# Piggy Rally

![Piggy Rally pixel art](docs/social-preview.png)

A one-finger driving game for MicroPythonOS. Take the blue lightning buggy through the desert, over lunar craters or past a snow-covered village. The game runs offline. Its music and effects are included in the package.

![Piggy Rally in the desktop emulator](screenshots/800x480-day.png)

## Title screen

After the Lightning Piggy wordmark, the title screen shows the installed version and your best distance for the selected course. Tap the speaker to change the sound or **×** to leave before starting.

| 800 × 480 | 240 × 320 |
| --- | --- |
| ![Piggy Rally on Daddy Piggy](screenshots/800x480-title.png) | ![Piggy Rally on Piglet](screenshots/240x320-title.png) |

## Choose a course

Tap the gold arrows under **Piggy Rally** to change course. The backdrop changes immediately. Your last selection and best distance on each course are saved locally. Your original record stays with **Desert**. After a run, tap **Retry** to choose again.

| Desert | Moon | Christmas |
| --- | --- | --- |
| ![Desert](screenshots/800x480-day.png) | ![Moon](screenshots/800x480-moon.png) | ![Christmas](screenshots/800x480-christmas.png) |
| The original ride through the mesas. | Lower gravity keeps you airborne longer. Ease off early. | Snow reduces braking power. Begin slowing down before the crest. |

The hills build up over the first 200 m. From 450 m to 1,950 m their height increases gradually by another 14%, then levels off. The battery spacing stays the same on every course.

## Play

Install [Piggy-Rally.mpk](Piggy-Rally.mpk) version 1.2.0 with the MicroPythonOS app installer and launch **Piggy Rally**. Hold the right side to accelerate or the left side to brake. These controls also work on the title screen, where the central **Hold to Drive** button accelerates too. Lift to coast. In the air, the right side raises the nose and the left lowers it. Coast over crests to land on both wheels.

Collect golden sparks for a small top-up of 3.2 percentage points each. Look for the first **green battery at 99 m**, then another every 123 m. Each restores up to 25 percentage points and flashes **CHARGED** below the meter. Lift off the accelerator in the air to save power. If the buggy tips onto one wheel, press the opposite pedal to bring it back. A rollover ends the run when the helmet hits the road. Running out of power also ends the run. A chequered flag marks your previous best. Tap **Retry** and hold a pedal to start a fresh run. To pause, tap the top strip, slide a finger up from a pedal into the strip, swipe in from the left edge or pull down the system drawer. Choose **Resume** to continue or **Exit** to leave. The longest completed distance is stored locally in SharedPreferences. Closing a paused run abandons it.

The speaker button on the title, pause and results screens cycles through **ALL** for music and effects, **FX** for effects alone, and **OFF** to mute both. The choice is saved on the device. Music runs while driving. Pressing the accelerator gives an immediate rev. The pitch follows speed, then drops as you lift off. Pickups and landing sounds play over the engine. A short cartoon crack marks a rollover.

![Day](screenshots/320x240-day.png)
![Green battery on the track](screenshots/320x240-battery.png)
![Sunset](screenshots/320x240-sunset.png)
![Night](screenshots/320x240-night.png)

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
