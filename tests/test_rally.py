"""Standard-library tests of the exact simulation shipped in the MPK."""

from array import array
from math import sin, cos
import json
from pathlib import Path
import sys
import unittest
import wave
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app/assets"))
from rally_course import COURSES, HZ, Run, axle, height, hill_scale, LENGTH, spark  # noqa: E402


class RallyTests(unittest.TestCase):
    def test_release(self):
        with ZipFile(ROOT / "Piggy-Rally.mpk") as archive:
            root, manifest, *assets = archive.namelist()
            self.assertEqual(root, "com.lightningpiggy.rally/")
            self.assertEqual(manifest, root + "MANIFEST.JSON")
            self.assertEqual(json.loads(archive.read(manifest))["fullname"] + "/", root)
            self.assertIn(root + "assets/piggy_rally.py", assets)
            for name in archive.namelist()[1:]:
                self.assertEqual(
                    archive.read(name), (ROOT / "app" / name[len(root) :]).read_bytes()
                )

    def test_sound_assets(self):
        with ZipFile(ROOT / "Piggy-Rally.mpk") as archive:
            root = archive.namelist()[0]
            self.assertIn(root + "assets/rally_audio.py", archive.namelist())
            peaks = {}
            for name in ("music", "crash", "rev", "land", "pickup"):
                with (
                    archive.open(root + "res/rally_" + name + ".wav") as f,
                    wave.open(f) as audio,
                ):
                    self.assertEqual(audio.getnchannels(), 1)
                    self.assertEqual(audio.getframerate(), 16000)
                    self.assertEqual(audio.getsampwidth(), 2)
                    frames = audio.getnframes()
                    self.assertGreater(frames, 0)
                    samples = array("h", audio.readframes(frames))
                    if sys.byteorder == "big":
                        samples.byteswap()
                    self.assertEqual(len(samples), frames)
                    self.assertEqual(f.tell(), 44 + frames * 2)
                    peaks[name] = max(map(abs, samples))
                    self.assertGreater(peaks[name], 0)
                    if name == "music":
                        self.assertEqual(frames % 256, 0)
            music_peak = peaks.pop("music")
            self.assertLess(music_peak + max(peaks.values()), 32768)

        # Absolute peak bound with music, rev and a simultaneous effect.
        peak = music_peak + peaks["rev"] * 28 // 32
        self.assertLess(peak + max(peaks["pickup"], peaks["land"]), 32768)

    def test_battery_on_last_tick_only_once(self):
        r = Run()
        r.x = r.battery_x
        r.y, r.angle = axle(r.x)
        r.power = 0.01
        r.advance(0)
        self.assertFalse(r.over)
        self.assertAlmostEqual(r.power, 25.01 - 3.2 / HZ)
        self.assertEqual(r.charge_flash, HZ)
        power = r.power
        r.advance(-1)
        self.assertLess(r.power, power)
        self.assertEqual(r.battery_x, 2220)

    def test_missed_battery_does_not_block_the_next(self):
        r = Run()
        r.x = r.battery_x + 26
        r.y, r.angle = axle(r.x)
        r.power = 50
        r.advance(-1)
        self.assertLess(r.power, 50)
        self.assertEqual(r.battery_x, 2220)
        self.assertEqual(r.charge_flash, 0)

    def test_coasting_recharges_past_five_km(self):
        for name in COURSES:
            with self.subTest(course=name):
                r = Run(name)
                for _ in range(360 * HZ):
                    r.advance(0 if r.air else 1)
                    self.assertLessEqual(r.power, 100)
                self.assertFalse(r.over)
                self.assertGreater(r.distance(), 5000)

    def test_hills_ramp_up_and_level_off(self):
        self.assertLess(hill_scale(0), hill_scale(2000))
        self.assertEqual(hill_scale(2000), hill_scale(4500))
        self.assertLess(hill_scale(4500), hill_scale(10000))
        self.assertLess(hill_scale(10000), hill_scale(19500))
        self.assertEqual(hill_scale(19500), hill_scale(90000))

    def test_moon_airtime_and_winter_braking(self):
        desert, moon, snow = (Run(name) for name in COURSES)
        for r in (desert, moon, snow):
            r.speed = 120
            r.advance(-1)
        self.assertGreater(snow.speed, desert.speed)
        for r in (desert, moon):
            r.y += 40
            r.air = 1
            r.speed = r.rise = 0
            for _ in range(HZ // 2):
                r.advance(0)
        self.assertGreater(moon.y, desert.y)

    def test_steep_landing_and_countersteer(self):
        for lean in (1.46, 1.62, -1.62):
            r = Run()
            r.air, r.rise = 10, -12
            r.y += 18
            r.angle += lean
            for _ in range(HZ):
                r.advance(-1 if lean > 0 else 1)
            self.assertFalse(r.tipping)
            self.assertFalse(r.over)

    def test_roll_requires_visible_helmet_contact(self):
        r = Run()
        for _ in range(40 * HZ):
            r.advance(1)
            if r.over:
                break
        self.assertEqual(r.over, "ROLLED!")
        c, s = cos(r.angle), sin(r.angle)
        self.assertLessEqual(r.y - 4*s + 28*c - 13, height(r.x - 4*c - 28*s))

    def test_smooth_repeat(self):
        for x in range(-200, 3 * LENGTH):
            self.assertLess(abs(height(x) - height(x + 1)), 1.6)
            if x > 19500:
                self.assertAlmostEqual(height(x), height(x + LENGTH))

    def test_coasting_outruns_full_throttle(self):
        full, coast = Run(), Run()
        jumped = False
        for _ in range(60 * HZ):
            full.advance(1)
            coast.advance(0 if coast.air else 1)
            jumped |= coast.air > 18
        self.assertTrue(jumped)
        self.assertEqual(full.over, "ROLLED!")
        self.assertGreater(full.distance(), 300)
        self.assertFalse(coast.over)
        self.assertGreater(coast.distance(), full.distance() + 300)
        self.assertGreater(coast.coins, 60)

    def test_brake(self):
        run = Run()
        for _ in range(HZ):
            run.advance(1)
        self.assertGreater(run.speed, 50)
        for _ in range(HZ):
            run.advance(-1)
        self.assertEqual(run.speed, 0)

    def test_no_power(self):
        run = Run()
        for _ in range(HZ * 35):
            run.advance(-1)
        self.assertEqual(run.over, "NO POWER")
        self.assertEqual(run.distance(), 0)
        run.advance(1)
        self.assertEqual(run.speed, 0)

    def test_spark_once(self):
        run = Run()
        run.x = spark(0)[0]
        run.y, run.angle = axle(run.x)
        run.power = 50
        for _ in range(10):
            run.advance(-1)
        self.assertGreater(run.power, 50)
        self.assertEqual(run.coins, 1)
        self.assertEqual(run.next_spark, 1)

    def test_midair_controls(self):
        for pedal in (-1, 1):
            run = Run()
            run.air = 1
            run.y += 60
            run.angle = 0
            for _ in range(12):
                run.advance(pedal)
            self.assertGreater(run.angle * pedal, 0)


if __name__ == "__main__":
    unittest.main()
