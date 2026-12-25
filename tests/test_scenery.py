"""Check the packed palette, including the night-to-day wrap."""

from pathlib import Path
import struct
import unittest
import zlib


class SceneryTest(unittest.TestCase):
    def test_sky_and_road_share_a_gradual_palette(self):
        for name in ("desert", "moon", "christmas"):
            with self.subTest(course=name):
                self.check_course(name)

    def check_course(self, name):
        path = Path(__file__).resolve().parents[1] / ("app/res/" + name + ".dat")
        data = zlib.decompress(path.read_bytes())
        pos = 0
        world = {}
        while data[pos]:
            length, w, h = struct.unpack_from("<BHH", data, pos)
            pos += 5
            name = data[pos:pos + length].decode()
            pos += length
            if name == "sky" or name.startswith("road"):
                world[name] = data[pos:pos + w * h]
            pos += w * h
        self.assertEqual(len(world), 49)
        count, steps = data[pos + 1:pos + 3]
        self.assertTrue(all(max(sprite) < count for sprite in world.values()))
        colours = list(struct.iter_unpack("<%dH" % count, data[pos + 3:]))
        self.assertEqual(steps, 40)
        self.assertEqual(len(colours), 3 * steps)
        for key in ("sky", "road0"):
            ids = set(world[key])
            self.assertEqual(len({tuple(p[i] for i in ids) for p in colours[::steps]}), 3)
        for a, b in zip(colours, colours[1:] + colours[:1]):
            for x, y in zip(a, b):
                self.assertLessEqual(abs((x >> 11) - (y >> 11)), 1)
                self.assertLessEqual(abs(((x >> 5) & 63) - ((y >> 5) & 63)), 2)
                self.assertLessEqual(abs((x & 31) - (y & 31)), 1)
