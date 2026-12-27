"""Frame timing, wheel contact and input tests. No display or audio backend needed."""

import math
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch
from types import SimpleNamespace

ASSETS = Path(__file__).resolve().parents[1] / "app/assets"
sys.path.insert(0, str(ASSETS))
from rally_course import HZ, Run, height, road_y  # noqa: E402


class DrivingTests(unittest.TestCase):
    def test_rendered_road_follows_the_wheels(self):
        for x in range(-400, 30000, 2):
            self.assertEqual(road_y(x), int(height(x)))

    def test_suspension_at_speed(self):
        run = Run()
        short_hops = meaningful_jumps = 0
        for _ in range(35 * HZ):
            angle, air = run.angle, run.air
            run.advance(1)
            if run.over:
                break
            self.assertLess(abs(run.angle - angle), math.radians(6))
            if air and not run.air:
                short_hops += air <= 3
                meaningful_jumps += air >= 20
        self.assertLessEqual(short_hops, 3)
        self.assertGreaterEqual(meaningful_jumps, 4)

    def test_interpolation_is_visual_only(self):
        run = Run()
        for _ in range(2 * HZ):
            run.advance(1)
        before = (run.x, run.y, run.angle, run.power)
        pose = run.interpolate(0.5)
        self.assertAlmostEqual(pose.x, (run.previous_x + run.x) / 2)
        self.assertAlmostEqual(pose.y, (run.previous_y + run.y) / 2)
        self.assertEqual(pose.distance(), run.distance())
        self.assertEqual(before, (run.x, run.y, run.angle, run.power))
        run.previous_angle, run.angle = math.pi - 0.01, -math.pi + 0.01
        self.assertAlmostEqual(run.interpolate(0.5).angle, math.pi)


class ControlsTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(
            sys.modules,
            {
                "deflate": Mock(),
                "framebuf": Mock(),
                "lvgl": Mock(),
                "mpos": SimpleNamespace(Activity=object, SharedPreferences=Mock()),
                "rally_audio": SimpleNamespace(GameAudio=Mock()),
            },
        ):
            import piggy_rally
        self.module = piggy_rally
        self.now = 0
        clock = SimpleNamespace(
            ticks_ms=lambda: self.now, ticks_diff=lambda a, b: a - b
        )
        self.module.time = clock
        game = self.game = piggy_rally.PiggyRally()
        game.w, game.h = 320, 240
        game.pad, game.top, game.bottom = 9, 10, 214
        game.round = False
        game.sound_x, game.sound_y = 33, 18
        game.selector_y = 75
        game.run = Run()
        game.pedal = game.pending_pedal = 0
        game.intro = Mock()
        game.drawer = SimpleNamespace(drawer_open=False)
        game.draw = Mock()
        game.audio = Mock()
        game.finish = Mock()
        game.mode = "start"
        self.game.close_on_release = False
        game.ended = -400

    def press(self, x, y):
        self.game.point = lambda: (x, y)
        self.game.press(None)
        self.game.drag(None)

    def test_crash_does_not_convert_a_pedal_tap_to_exit(self):
        self.game.mode = "end"
        self.game.ended = 0
        self.press(116, 154)
        self.game.finish.assert_not_called()
        self.now = 351
        self.press(116, 154)
        self.game.finish.assert_called_once()

    def test_gap_between_actions_is_inert(self):
        for mode in ("pause", "end"):
            self.game.mode = mode
            for x in range(154, 166):
                self.press(x, 154)
                self.assertEqual(self.game.mode, mode)
            self.game.finish.assert_not_called()
        self.press(116, 154)
        self.game.finish.assert_called_once()

    def test_consistent_pedal_halves_and_title_action(self):
        for x, pedal in ((68, -1), (155, -1), (164, 1), (255, 1)):
            for mode in ("start", "driving"):
                self.game.mode = mode
                self.press(x, 120)
                self.assertEqual(self.game.pedal, pedal)
                self.game.release(None)
        self.game.mode = "start"
        self.game.close_on_release = False
        self.press(104, 214)
        self.assertEqual(self.game.pedal, 1)

    def test_hold_left_brakes_then_reverses(self):
        self.press(285, 210)
        for _ in range(20):
            self.now += 50
            self.game.tick(None)
        self.game.release(None)
        self.press(32, 210)
        for _ in range(30):
            self.now += 50
            self.game.tick(None)
            if self.game.run.speed == 0:
                break
        self.assertEqual(self.game.run.speed, 0)
        stopped = self.game.run.x
        for _ in range(11):
            self.now += 50
            self.game.tick(None)
        self.assertLess(self.game.run.x, stopped)
        self.assertLess(self.game.run.speed, 0)

    def test_slide_off_pedal_pauses_and_releases(self):
        self.press(294, 214)
        self.game.draw.assert_not_called()
        self.game.point = lambda: (305, 32)
        self.game.drag(None)
        self.assertEqual(self.game.mode, "pause")
        self.assertEqual(self.game.pedal, 0)
        self.game.audio.stop.assert_called_once()

    def test_top_strip_and_drawer_pause(self):
        self.press(294, 214)
        self.press(150, 45)
        self.assertEqual(self.game.mode, "pause")
        self.press(208, 166)
        self.game.drawer.drawer_open = True
        self.game.tick(None)
        self.assertEqual(self.game.mode, "pause")

    def test_irregular_frames_and_stall(self):
        self.press(280, 210)
        expected = Run()
        for _ in range(HZ):
            expected.advance(1)
        for delta in [17, 21, 9, 38, 15] * 10:
            self.now += delta
            self.game.tick(None)
        self.assertAlmostEqual(self.game.run.x, expected.x)
        self.now += 500
        self.game.tick(None)
        for _ in range(4):
            expected.advance(1)
        self.assertAlmostEqual(self.game.run.x, expected.x)

    def test_reapply_gas_at_speed_in_midair(self):
        self.game.run.speed = 159
        self.game.run.air = 3
        self.press(270, 155)
        self.game.audio.engine.assert_called_with(True, 159)
        self.game.release(None)
        self.game.audio.engine.assert_called_with(False, 159)
        self.press(270, 155)
        self.game.audio.engine.assert_called_with(True, 159)
