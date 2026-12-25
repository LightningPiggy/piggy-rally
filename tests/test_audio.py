"""Simulate the hardware amplifier and partial PCM writes without audio hardware."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.events = []
        self.sizes = []
        evt = self.events.append
        output = SimpleNamespace(
            kind="i2s", on_open=lambda: evt("enable"), on_close=lambda: evt("mute")
        )
        self.sink = SimpleNamespace(
            active=True, _i2s=True, output=output, write=self.write, close=lambda: evt("release")
        )
        manager = SimpleNamespace(
            get_default_output=lambda: output, open_pcm=lambda rate: self.sink,
            get_volume=lambda: 50,
        )
        self.wav = SimpleNamespace(release_warm=lambda: evt("idle"))
        self.timer = SimpleNamespace(delete=lambda: evt("cancel"))
        mod = {
            "lvgl": SimpleNamespace(timer_create=lambda *args: self.timer),
            "mpos": SimpleNamespace(AudioManager=manager),
            "mpos.audio.stream_wav": SimpleNamespace(WAVStream=self.wav),
        }
        ctx = patch.dict(sys.modules, mod)
        ctx.start()
        self.addCleanup(ctx.stop)
        asset = Path(__file__).resolve().parents[1] / "app"
        spec = spec_from_file_location("audio", asset / "assets/rally_audio.py")
        audio = module_from_spec(spec)
        spec.loader.exec_module(audio)
        audio.time = SimpleNamespace(ticks_ms=lambda: 0, ticks_add=int.__add__, ticks_diff=int.__sub__)
        audio._ROOT = str(asset / "res/rally_")
        self.audio = audio.GameAudio()
        self.addCleanup(self.audio.stop)

    def write(self, data):
        self.sizes.append(len(data))
        return 128 if len(self.sizes) == 1 else len(data) * 2

    def test_short_write_and_shutdown(self):
        a = self.audio
        a.start()
        a.effect("pickup")
        self.assertEqual(self.events, ["idle", "enable"])
        a._pump(self.timer)
        a._pump(self.timer)
        self.assertEqual(self.sizes, [256, 192] + [256] * 6)
        a.stop()
        a.stop()
        self.assertEqual(self.events, ["idle", "enable", "cancel", "mute", "release"])

    def test_slow_frames_and_effects_keep_output(self):
        a = self.audio
        a.mode("effects")
        a.start()
        a.effect("pickup")
        a.fx.close()
        a.fx = None
        a.tail = 0
        a._pump(self.timer)
        a._pump(self.timer)
        self.assertIsNotNone(a.sink)
        self.assertEqual(a.due, 16)
        a.due -= 96
        a._pump(self.timer)
        self.assertEqual(a.due, 16)
        a.effect("pickup")
        self.assertEqual(self.events, ["idle", "enable"])

    def test_native_volume_and_stalled_sink(self):
        def shift(buf, bits, shift):
            self.assertEqual((bits, shift), (16, -1))
            for i, sample in enumerate(buf):
                buf[i] = sample >> 1
        self.sink._i2s = SimpleNamespace(shift=shift)
        self.sink.write = lambda data: 0
        a = self.audio
        a.start()
        a._pump(self.timer)
        pos = a.music.tell()
        expected = bytes(a.pending)
        a._pump(self.timer)
        self.assertEqual(a.music.tell(), pos)
        self.assertEqual(bytes(a.pending), expected)
        self.sink.write = lambda data: 1
        a._pump(self.timer)
        self.assertTrue(a.failed)
        self.assertIsNone(a.sink)
        self.assertEqual(self.events[-2:], ["mute", "release"])

    def test_busy_output_and_retry(self):
        self.wav._warm_busy = True
        self.audio.start()
        self.assertTrue(self.audio.failed)
        self.assertFalse(self.events)
        self.wav._warm_busy = False
        self.audio.start()
        self.assertFalse(self.audio.failed)
        self.assertEqual(self.events, ["idle", "enable"])

    def test_hosted_sink_skips_hardware_callbacks(self):
        self.sink._i2s = None
        self.audio.effect("pickup")
        self.audio.stop()
        self.assertEqual(self.events, ["idle", "cancel", "release"])

    def test_rev_follows_speed_and_restarts_over_pickups(self):
        a = self.audio
        self.sink.write = lambda data: 2 * len(data)
        a.mode("effects")
        a.start()
        a.engine(True, 0)
        for _ in range(12):
            a._write()
        self.assertTrue(any(a.buffer))
        idle_pitch = a.pitch
        a.engine(True, 180)
        for _ in range(45):
            a._write()
        self.assertGreater(a.pitch, idle_pitch)
        self.assertTrue(any(a.buffer))
        a.engine(False, 180)
        for _ in range(14):
            a._write()
        self.assertFalse(any(a.buffer))
        a.effect("pickup")
        effect = a.fx
        a.engine(True, 150)
        a._write()
        self.assertGreater(a.gain, 0)
        self.assertIs(a.fx, effect)
        self.assertEqual(self.events.count("enable"), 1)
        a.finish("crash")
        self.assertFalse(a.throttle)
        self.assertEqual(a.gain, 0)

    def test_quick_tap_and_mute(self):
        a = self.audio
        a.mode("effects")
        a.start()
        a.engine(True, 75)
        a.engine(False, 75)
        a._pump(self.timer)
        self.assertTrue(any(a.buffer))
        a.mode("off")
        a.engine(True, 100)
        self.assertIsNone(a.sink)
        self.assertEqual(a.gain, 0)
