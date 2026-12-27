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
from rally_course import COURSES, HZ, Run, axle, height, hill_scale, LENGTH, spark, extra_charge  # noqa: E402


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
        self.assertEqual(r.power, 100)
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

    def test_expert_can_reach_five_km_with_tight_refuelling(self):
        for name in COURSES:
            with self.subTest(course=name):
                r = Run(name)
                arrivals = []
                for _ in range(480 * HZ):  # Allow for longer lunar jumps.
                    before = r.power
                    # Long lunar jumps need an earlier release of the brake.
                    limit = 0.8 if name == "moon" else 0.65
                    r.advance(1 if not r.air else (-1 if r.angle > limit else 0))
                    if r.charge_flash == HZ:
                        arrivals.append(before)
                        self.assertEqual(r.power, 100)
                    if r.over or r.distance() >= 5000:
                        break
                self.assertFalse(r.over)
                self.assertGreaterEqual(r.distance(), 5000)
                self.assertEqual(len(arrivals), 40)
                for charge, minimum in zip(arrivals[:4], (25, 21, 17, 13)):
                    self.assertGreater(charge, minimum)
                self.assertTrue(all(0 < charge < 32 for charge in arrivals))
                self.assertTrue(all(charge < 16 for charge in arrivals[20:]))
                self.assertLess(sum(arrivals[12:16]), sum(arrivals[:4]))

    def test_extra_charge_tapers_gradually(self):
        for metres, bonus in ((99, 16), (2000, 5), (2500, 2), (3000, 0), (5000, 0)):
            self.assertAlmostEqual(extra_charge(metres), bonus)
        for metres in range(99, 3100):
            drop = extra_charge(metres) - extra_charge(metres + 1)
            self.assertGreaterEqual(drop, 0)
            self.assertLess(drop, 0.007)

    def test_first_battery_has_margin_even_with_gas_held(self):
        for name in COURSES:
            with self.subTest(course=name):
                run = Run(name)
                for _ in range(30 * HZ):
                    before = run.power
                    run.advance(1)
                    if run.charge_flash == HZ or run.over:
                        break
                self.assertEqual(run.charge_flash, HZ)
                self.assertEqual(run.distance(), 99)
                self.assertTrue(25 <= before < 28, before)

    def test_late_lifts_cost_distance(self):
        r = Run()
        delayed = [1] * 9  # 150 ms reaction to take-off and landing
        for _ in range(180 * HZ):
            delayed.append(int(not r.air))
            r.advance(delayed.pop(0))
            if r.over:
                break
        self.assertTrue(500 < r.distance() < 2000)
        self.assertTrue(r.over)

    def test_jumping_over_a_battery_still_refills(self):
        r = Run()
        r.x = r.battery_x
        r.y = r.battery_y + 60
        r.air = 3
        r.power = 2
        r.advance(0)
        self.assertEqual(r.power, 100)
        self.assertEqual(r.battery_x, 2220)

    def test_a_second_attempt_can_reach_the_battery_at_2067(self):
        for course in COURSES:
            with self.subTest(course=course):
                r = Run(course)
                phase = 0
                for _ in range(220 * HZ):
                    if not phase and r.x >= 20050:
                        r.speed = r.rise = r.air = 0
                        r.y, r.angle = axle(r.x)
                        r.road_angle = r.angle
                        phase = 1
                    if phase == 1 and r.x < 20000 and r.speed >= 0:
                        phase = 2
                    limit = 0.8 if course == "moon" else 0.65
                    pedal = 1 if not r.air else (-1 if r.angle > limit else 0)
                    before = r.power
                    r.advance(0 if phase == 1 else pedal)
                    if r.over or r.distance() >= 2067:
                        break
                self.assertEqual(phase, 2)
                self.assertFalse(r.over)
                self.assertEqual(r.charge_flash, HZ)
                self.assertGreater(before, 3)

    def test_only_one_rollback_allowance_per_leg_and_none_after_3000(self):
        for metre, maximum in ((1500, 10), (2000, 10), (2250, 7.5), (2500, 5), (2750, 2.5), (3000, 0), (3100, 0)):
            r = Run()
            r.x = metre * 10
            r.y, r.angle = axle(r.x)
            r.road_angle = r.angle
            r.speed = -40
            r.advance(0)
            self.assertAlmostEqual(r.retry_credit, maximum, delta=0.1)
            r.retry_credit = 0
            r.advance(0)
            self.assertEqual(r.retry_credit, 0)
            r.x = r.battery_x
            r.speed = r.air = r.rise = 0
            r.y, r.angle = axle(r.x)
            r.road_angle = r.angle
            r.advance(-1)
            self.assertFalse(r.retry_used)

    def test_run_up_and_recovery_on_the_two_km_climb(self):
        for course in COURSES:
            with self.subTest(course=course):
                r = Run(course)
                r.x = 20050
                r.y, r.angle = axle(r.x)
                r.road_angle = r.angle
                r.battery_x = 20670
                r.next_spark = 246
                for _ in range(HZ):
                    r.advance(1)
                self.assertEqual(r.speed, 0)
                for _ in range(HZ * 2):
                    before = r.power
                    r.advance(0)
                    self.assertLessEqual(r.power, before)
                    if r.speed >= 0:
                        break
                self.assertLess(r.x, 20000)
                for _ in range(HZ * 3):
                    r.advance(1 if not r.air else 0)
                    if r.x >= 20100:
                        break
                self.assertFalse(r.over)
                self.assertGreaterEqual(r.x, 20100)

    def test_hills_ramp_up_and_level_off(self):
        for x in range(0, 30000, 1000):
            self.assertLess(hill_scale(x), hill_scale(x + 1000))
        self.assertGreater(hill_scale(20000), 1.4 * hill_scale(2000))
        self.assertEqual(hill_scale(30000), hill_scale(90000))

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
        self.assertGreater(moon.y - desert.y, 20)
        self.assertGreater(moon.power, desert.power)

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
        for x in range(-200, 5 * LENGTH):
            # Allow steeper grades while checking for abrupt changes of slope.
            self.assertLess(abs(height(x) - height(x + 1)), 1.9)
            self.assertLess(abs(height(x + 1) - 2 * height(x) + height(x - 1)), 0.14)
            if x > 30000:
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
            if run.speed == 0:
                break
        self.assertEqual(run.speed, 0)
        stopped = run.x
        for _ in range(HZ // 5 - 1):
            run.advance(-1)
        self.assertEqual(run.x, stopped)
        for _ in range(HZ // 2):
            run.advance(-1)
        self.assertLess(run.x, stopped)
        self.assertLess(run.speed, 0)
        run.advance(1)
        self.assertGreaterEqual(run.speed, 0)

    def test_reverse_in_flight_counters_nose_up_without_changing_travel(self):
        for course in COURSES:
            r = Run(course)
            r.air, r.spin, r.speed = 4, 1.1, 120
            r.y += 80
            r.angle = 0.4
            for _ in range(HZ // 4):
                r.advance(-1)
            self.assertLess(r.angle, 0.4)
            self.assertLess(r.spin, 0)
            self.assertEqual(r.speed, 120)
            self.assertEqual(r.reverse_hold, 0)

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
        run.advance(-1)
        self.assertGreater(run.power, 50)
        for _ in range(9):
            run.advance(-1)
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
