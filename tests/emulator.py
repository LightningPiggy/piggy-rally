"""Runs inside the MicroPythonOS desktop executable, with SDL's dummy driver."""

# ruff: noqa: E402 -- initialise LVGL before importing the desktop board
import sys
import time
import gc


# Never connect to a real output, including MPOS's non-SDL Unix backend.
class NullAudio:
    active = True
    writes = 0
    nonempty = False
    opened = False

    def open(self, *args, **kwargs):
        self.opened = True
        return self

    def write(self, data):
        self.writes += 1
        if not self.nonempty:
            self.nonempty = any(data)
        assert len(data) == 256
        return 2 * len(data)

    def close(self):
        self.opened = False


sink = NullAudio()
sys.modules["hosted_audio"] = sink
sys.path.insert(0, "lib")
import lvgl as lv

lv.init()
import mpos
import mpos.board.linux
import mpos.fs_driver
from mpos.ui import gesture_navigation as gestures
fs_driver = lv.fs_drv_t()
mpos.fs_driver.fs_register(fs_driver, "M")
from mpos.ui import testing as t
from mpos.ui.view import screen_stack

mpos.AudioManager.open_pcm = staticmethod(sink.open)


class Events:
    """Observe requests without changing the shipped game's audio state."""

    def __init__(self, audio):
        self.audio = audio
        self.log = []

    def mode(self, name):
        self.log.append(name)
        self.audio.mode(name)

    def start(self):
        self.log.append("start")
        self.audio.start()

    def engine(self, pressed, speed):
        if pressed and not self.audio.throttle:
            self.log.append("rev")
        self.audio.engine(pressed, speed)

    def effect(self, name):
        self.log.append(name)
        self.audio.effect(name)

    def stop(self):
        self.log.append("stop")
        self.audio.stop()

    def finish(self, name):
        self.log.append(name)
        self.audio.finish(name)


APP = "com.lightningpiggy.rally"
display = lv.display_get_default()
w, h = display.get_horizontal_resolution(), display.get_vertical_resolution()
mpos.DisplayMetrics.set_resolution(w, h)
gc.collect()
free = gc.mem_free()
home = mpos.Activity()
home.screen_transition_ms = 0
home.setContentView(lv.obj())
gestures.handle_back_swipe()
gestures.handle_top_swipe()
assert mpos.AppManager.start_app(APP)
t.wait_for_render()
game = screen_stack[-1][0]
assert game.mode == "start"
assert gestures.system_gestures_enabled
t.capture_screenshot("presents.raw")
game.intro.dismiss()
print("NATIVE SCALE", bool(game.expand))
gc.collect()
print("APP HEAP", free - gc.mem_free(), "DISPLAY", w, h)
assert len(game.audio.buffer) == 256, len(game.audio.buffer)
sound = game.audio
game.audio = Events(sound)
events = game.audio.log


def snap(name):
    t.capture_screenshot(name + ".raw")


def touch(x, y, down=True):
    t._ensure_touch_indev()
    t._touch_x, t._touch_y = x * game.scale // 256, y * game.scale // 256
    t._touch_pressed = down
    t._touch_indev.read()


def tap(x, y):
    touch(x, y)
    touch(x, y, False)


def step():
    # Advance via the production timer callback, without waiting 50 ms.
    game.last = time.ticks_add(time.ticks_ms(), -50)
    game.tick(None)


x, y = game.w - game.pad - 17, game.bottom
mid = game.w // 2
close_x, close_y = (game.w - 75, 37) if game.round else (x, game.top + 6)
assert game.version == "v" + mpos.AppManager.get(APP).version
if len(sys.argv) > 1 and sys.argv[1] == "courses":
    assert game.course == "desert"
    desert_best = game.best
    assert desert_best > 300
    for name in ("moon", "christmas"):
        tap(mid + 73, game.selector_y)
        assert game.course == name and game.best == 0 and game.mode == "start"
        assert mpos.SharedPreferences(APP).get_string("course") == name
        snap(name + "-title")
        touch(x, y)
        assert game.mode == "driving"
        for i in range(1200):
            step()
            if i == 16:
                snap(name)
            if game.run.over:
                break
        assert game.mode == "impact" and game.best > 0
        assert mpos.SharedPreferences(APP).get_int("best_" + name, 0) == game.best
        touch(x, y, False)
        game.ended = time.ticks_add(game.ended, -500)
        step()
        tap(mid+44, game.h // 2+34)
        assert game.mode == "start" and game.course == name
    tap(mid + 73, game.selector_y)
    assert game.course == "desert" and game.best == desert_best
    tap(mid - 73, game.selector_y)
    assert game.course == "christmas"
    tap(close_x, close_y)
    assert len(screen_stack) == 1
elif len(sys.argv) > 1 and sys.argv[1] == "remember":
    assert game.course == "christmas" and game.best > 0
    tap(mid - 73, game.selector_y)
    assert game.course == "moon" and game.best > 0
    tap(close_x, close_y)
    assert len(screen_stack) == 1
elif len(sys.argv) > 1:
    assert game.best >= 380
    assert game.sound == "off"
    print("REOPEN", game.best)
    if w == 320 and h == 240:
        # Beat the previous run by releasing the accelerator on jumps.
        previous = game.best
        touch(x, y)
        seen = False
        for i in range(900):
            if game.run.air > 5 and game.pedal:
                touch(x, y, False)
            elif not game.run.air and not game.pedal:
                touch(x, y)
            step()
            if not seen and game.run.distance() >= previous - 14:
                snap("record")
                seen = True
            if game.run.distance() > previous + 50 or game.run.over:
                break
        assert seen and not game.run.over and game.run.distance() > previous + 50
        assert game.best == previous and sink.writes == 0
        print("COASTING", game.run.distance(), "PREVIOUS", previous)
        touch(x, y, False)
        tap(x, game.top + 6)
        tap(mid - 44, game.h // 2 + 34)
        assert mpos.SharedPreferences(APP).get_int("best", 0) == previous
    else:
        tap(close_x, close_y)
    assert len(screen_stack) == 1
else:
    assert game.best == 0
    assert game.sound == "all"
    snap("title")
    if w == 320 and h == 240:
        # Force file rollover without waiting 11.2 seconds. Every write goes
        # only to the counting sink installed above.
        sound.start()
        for i in range(700):
            sound._write()
        assert sound.music.tell() == 44 + 700 * 512
        sound._write()
        assert sound.music.tell() == 44 + 512
        assert sink.writes == 701 and sink.nonempty
        for effect in ("rev", "pickup", "land", "crash"):
            sound.effect(effect)
            assert sound.fx
            for _ in range(80):
                sound._write()
                if not sound.fx:
                    break
            assert not sound.fx and not sound.failed
        sound.stop()
        sink.active = False
        sound.start()
        assert sound.failed and not sound.timer and not sink.opened
        sound.stop()
        sink.active = True
        print("LOOP, ALL EFFECTS AND NO OUTPUT PASS", sink.writes)
        sink.writes = 0
        sink.nonempty = False
    for mode in ("effects", "off", "all"):
        tap(game.sound_x, game.sound_y)
        assert events[-1] == mode and game.sound == mode and game.mode == "start"
    touch(x, y)
    t.wait_for_render(20)
    assert game.mode == "driving" and game.run.speed > 0 and game.pedal == 1
    assert events[-2:] == ["start", "rev"]
    assert sink.opened and sink.writes and sink.nonempty, (
        "no PCM",
        sink.opened,
        sink.writes,
        sink.nonempty,
    )
    assert sound.music and not sound.failed
    old = game.run.speed
    touch(game.pad + 16, y)
    assert game.pedal == -1
    step()
    assert game.run.speed < old
    touch(game.pad + 16, y, False)
    assert not game.pedal
    touch(x, y)
    touch(x, game.top + 22)
    touch(x, game.top + 22, False)
    assert game.mode == "pause"
    assert events[-1] == "stop"
    assert not sink.opened
    paused = game.run.power
    step()
    assert game.run.power == paused
    tap(game.sound_x, game.sound_y)
    assert game.mode == "pause" and game.sound == "effects"
    snap("pause")
    tap(mid + 44, game.h // 2 + 34)
    assert game.mode == "driving"
    assert events[-1] == "start" and not sink.opened
    tap(x, y)
    assert sink.opened and sound.motor and not sound.music
    t.wait_for_render(3)
    assert not sound.failed
    game.onPause(game.screen)
    assert events[-1] == "stop"
    assert game.timer is None and game.mode == "pause" and not sink.opened
    game.onResume(game.screen)
    assert game.mode == "pause" and events[-1] == "stop"
    tap(game.sound_x, game.sound_y)
    assert game.sound == "off"
    tap(game.sound_x, game.sound_y)
    assert game.sound == "all"
    tap(mid + 44, game.h // 2 + 34)
    touch(x, y)
    marks = [(6, "day"), (90, "battery"), (100, "charged"), (155, "sunset"), (303, "night")]
    airborne = False
    start = time.ticks_us()
    for i in range(1200):
        step()
        if marks and game.run.distance() >= marks[0][0]:
            snap(marks.pop(0)[1])
        if not airborne and game.run.air >= 35 and game.run.distance() > 175:
            snap("jump")
            airborne = True
        if game.run.over:
            break
    ms = time.ticks_diff(time.ticks_us(), start) // 1000
    print(
        "FULL THROTTLE",
        game.run.distance(),
        game.run.over,
        game.run.coins,
        "TICKS",
        i + 1,
        "MS",
        ms,
    )
    assert game.run.over == "ROLLED!" and not marks and airborne
    assert game.mode == "impact"
    snap("impact")
    game.ended = time.ticks_add(game.ended, -451)
    step()
    assert game.mode == "end" and game.best == game.run.distance()
    assert mpos.SharedPreferences(APP).get_int("best", 0) == game.best
    assert game.run.coins > 30
    assert game.new_best
    assert sound.music is None and sound.fx
    t.wait_for_render(3)
    assert not sound.failed
    assert events.count("crash") == 1 and events[-1] == "crash"
    assert events.count("pickup") == game.run.coins + 3 and events.count("land") >= 1
    snap("roll")
    touch(x, y, False)
    best = game.best
    time.sleep_ms(360)
    tap(mid + 44, game.h // 2 + 34)
    assert game.mode == "start" and game.run.distance() == 0 and not game.new_best
    step()
    assert game.run.power == 100 and events[-1] == "stop"
    tap(x, y)
    assert not game.pedal
    step()
    assert game.run.speed > 0  # sub-frame tap registered
    assert game.onBackPressed(game.screen)
    assert game.mode == "pause" and events[-1] == "stop"
    tap(mid + 44, game.h // 2 + 34)
    for i in range(680):
        step()
        if game.run.over:
            break
    assert game.run.over == "NO POWER" and game.best == best
    assert events.count("crash") == 1 and events[-1] == "land"
    time.sleep_ms(360)
    for mode in ("effects", "off"):
        tap(game.sound_x, game.sound_y)
        assert game.sound == mode and game.mode == "end"
    snap("empty")
    assert mpos.SharedPreferences(APP).get_int("best", 0) == best
    tap(mid - 44, game.h // 2 + 34)
    assert len(screen_stack) == 1 and game.timer is None and events[-1] == "stop"
    assert not sink.opened
    print("AUDIO EVENTS", len(events), "SINK WRITES", sink.writes)
t.wait_for_render(33)
lv.deinit()
print("PASS", w, h)
# The local Unix interpreter faults on exit, even with -c 'print(1)'.
# Signal completion to the host before it stops the emulator.
with open("finished", "w") as flag:
    flag.write("ok")
time.sleep(10)
