"""Mix music, variable-speed engine and one-shot effects into one PCM output."""

from array import array
import time

import lvgl as lv


_ROOT = "apps/com.lightningpiggy.rally/res/rally_"
_SAMPLES = 256  # 16 ms at 16 kHz
_SILENCE = bytes(_SAMPLES * 2)


def _track(name):
    # All packaged tracks have a canonical 44-byte PCM16 mono header.
    f = open(_ROOT + name + ".wav", "rb")
    f.seek(44)
    return f


class GameAudio:
    def __init__(self):
        self.setting = "all"
        self.running = False
        self.sink = self.timer = self.music = self.fx = None
        self.buffer = array("h", _SILENCE)
        self.overlay = array("h", _SILENCE)
        self.out = memoryview(self.buffer)
        self.silent = array("h", _SILENCE)
        self.silent_view = memoryview(self.silent)
        self.failed = False
        self._on_close = self.pending = None
        self.tail = 0
        self.motor = None
        self.phase = self.gain = self.attack = 0
        self.pitch = self.target_pitch = 176
        self.throttle = False

    def mode(self, mode):
        if mode == self.setting:
            return
        resume = self.running
        self.stop()
        self.setting = mode
        if resume:
            self.start()

    def _open(self):
        if self.sink is not None:
            return
        from mpos import AudioManager

        self.manager = AudioManager
        # A previous system sound can keep I2S allocated after it finishes.
        if hasattr(AudioManager, "get_default_output"):
            output = AudioManager.get_default_output()
            if getattr(output, "kind", None) == "i2s":
                from mpos.audio.stream_wav import WAVStream
                if getattr(WAVStream, "_warm_busy", False):
                    raise OSError("Audio output busy")
                if hasattr(WAVStream, "release_warm"):
                    WAVStream.release_warm()
        self.sink = AudioManager.open_pcm(16000)
        if not self.sink.active:
            raise OSError("No audio output")
        # MicroPythonOS 0.25 PcmSink starts the clocks but leaves the
        # board amplifier and DAC muted. Only drive hooks for real I2S.
        self.shift = getattr(getattr(self.sink, "_i2s", None), "shift", None)
        if getattr(self.sink, "_i2s", None) is not None:
            output = self.sink.output
            enable = getattr(output, "on_open", None)
            if enable:
                self._on_close = getattr(output, "on_close", None)
                enable()
        self.due = time.ticks_add(time.ticks_ms(), -96)
        self.timer = lv.timer_create(self._pump, 8, None)

    def start(self):
        self.failed = False
        self.running = True
        if self.setting == "all" and self.music is None:
            try:
                self.music = _track("music")
                self._open()
            except Exception as error:
                self._fail(error)

    def engine(self, pressed, speed):
        if not self.running or self.setting == "off":
            return
        if pressed and not self.throttle:
            # Load once per game. Crossfade the loop boundary with the 16 ms
            # immediately preceding the loop, using the existing rev sample.
            try:
                if self.motor is None:
                    with _track("rev") as f:
                        f.seek(44 + 2 * (4096 - 256))
                        lead = array("h", f.read(512))
                        motor = array("h", f.read(8192 * 2))
                    if len(motor) != 8192:
                        raise ValueError("Incomplete engine sample")
                    for i in range(256):
                        motor[-256+i] = (motor[-256+i]*(256-i) + lead[i]*i) >> 8
                    self.motor = motor
                self.failed = False
                self._open()
            except Exception as error:
                self._fail(error)
                self.throttle = True  # Retry only on the next press.
                return
            self.attack = 6  # A short tap still gets a 96 ms burst.
        self.throttle = pressed
        self.target_pitch = 176 + int(speed) if pressed else 144

    def _mix_engine(self, out):
        # 8-bit fractional phase keeps the audio continuous through speed
        # changes. The transient adds revs as soon as the pedal goes down.
        target = self.target_pitch
        if self.attack:
            self.attack -= 1
            target += 44
        step = self.pitch + max(-14, min(22, target - self.pitch))
        self.pitch = step
        gain = self.gain
        if self.throttle or self.attack:
            gain = min(28 if self.attack else 23, gain + 10)
        else:
            gain = max(0, gain - 2)
        self.gain = gain
        pos, motor = self.phase, self.motor
        # 8192 samples, 256 fractional positions per sample.
        for i in range(_SAMPLES):
            out[i] += (motor[pos >> 8] * gain) >> 5
            pos = (pos + step) & 0x1fffff
        self.phase = pos

    def effect(self, name):
        if self.setting == "off" or self.failed:
            return
        try:
            if self.fx:
                self.fx.close()
            self.fx = _track(name)
            self._open()
        except Exception as error:
            self._fail(error)

    def finish(self, name):
        self.running = self.throttle = False
        self.attack = self.gain = 0
        if self.music:
            self.music.close()
            self.music = None
        self.effect(name)

    def _pump(self, timer):
        if timer != self.timer:
            return
        try:
            now = time.ticks_ms()
            # Allow for a slow screen refresh. Queue about 96 ms ahead,
            # bounded well below the 256 ms hardware ring even after a stall.
            if time.ticks_diff(now, self.due) > 192:
                self.due = time.ticks_add(now, -96)
            for _ in range(12):
                if time.ticks_diff(now, self.due) < 0:
                    break
                if (self.pending is None and self.music is None and self.fx is None
                        and not (self.throttle or self.attack or self.gain)):
                    if not self.running:
                        if time.ticks_diff(now, self.tail) >= 0:
                            self._close()
                        return
                    # In effects mode keep the DAC clocked between taps.
                    self._queue(self.silent_view)
                elif self.pending is None:
                    self._write()
                else:
                    self._queue(self.pending)
                if self.pending is not None:
                    return
                self.due = time.ticks_add(self.due, 16)
        except Exception as error:
            self._fail(error)

    def _write(self):
        out = self.buffer
        if self.music:
            if not self.music.readinto(out):
                self.music.seek(44)
                self.music.readinto(out)
        else:
            out[:] = self.silent
        volume = max(0, min(100, self.manager.get_volume()))
        if self.motor is not None and (self.throttle or self.attack or self.gain):
            self._mix_engine(out)
        if self.fx:
            count = self.fx.readinto(self.overlay) // 2
            # Engine, music and effect peaks are bounded together in the tests.
            for i in range(count):
                out[i] += self.overlay[i]
            if count < _SAMPLES:
                self.fx.close()
                self.fx = None
                self.tail = time.ticks_add(time.ticks_ms(), 144)
        if volume == 0:
            out[:] = self.silent
        elif volume in (50, 25) and self.shift:
            # At the default 50% volume use the driver's native PCM loop.
            self.shift(buf=out, bits=16, shift=-1 if volume == 50 else -2)
        elif volume != 100:
            for i in range(_SAMPLES):
                out[i] = out[i] * volume // 100
        self._queue(self.out)

    def _queue(self, samples):
        # PcmSink reports bytes accepted. Retry short writes next tick
        # without remixing the buffer or blocking the touch handler.
        used = self.sink.write(samples)
        if used is not None and used < 2 * len(samples):
            if used < 0 or used % 2:
                raise OSError("Unaligned PCM write")
            self.pending = samples[used // 2:]
        else:
            self.pending = None

    def _fail(self, error):
        print("Game audio unavailable:", type(error).__name__)
        self.failed = True
        self._close()

    def _close(self):
        if self.timer:
            self.timer.delete()
            self.timer = None
        self.pending = None
        self.throttle = False
        self.attack = self.gain = 0
        if self._on_close:
            try:
                self._on_close()
            except Exception:
                pass
            self._on_close = None
        for stream in (self.music, self.fx, self.sink):
            if stream is not None:
                try:
                    stream.close()
                except Exception:
                    pass
        self.music = self.fx = self.sink = None

    def stop(self):
        self.running = self.failed = False
        self._close()
