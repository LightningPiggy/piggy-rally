"""Piggy Rally simulation. Up is positive. One world unit is a virtual pixel."""

from array import array
from math import cos, sin, atan, pi

HZ = 60
COURSES = ("desert", "moon", "christmas")
LENGTH = 8192
# The same profile serves both wheel contact and the visible surface.
# Sample once per two pixels, repeat continuously, ramp up over the first 200 m.
# Keep sub-pixel wheel motion smooth at crests. Coarse height samples caused
# one-frame launches as the wheels crossed rounding boundaries.
PROFILE = array("h", bytearray(LENGTH))
for i in range(len(PROFILE)):
    phase = i * (2 * pi / len(PROFILE))
    y = (
        24 * sin(phase * 23 - 1.6)
        + 10 * sin(phase * 41 - 2.5)
        + 7 * sin(phase * 55 + 1.7)
        + 4 * sin(phase * 67 + 0.6)
    )
    PROFILE[i] = int(y * 512)


def hill_scale(x):
    # The first 200 m teach the controls. Keep the familiar first jumps,
    # then increase relief by up to another 13.6% over the next 1.5 km.
    if x < 2000:
        return 64000 + max(0, x) * 23
    return 110000 + min(15000, max(0, x - 4500))


def height(x):
    u = x * 0.5
    i = int(u) if u >= 0 else int(u) - 1
    a = PROFILE[i % len(PROFILE)]
    b = PROFILE[(i + 1) % len(PROFILE)]
    return (a + (b - a) * (u - i)) * (hill_scale(x) / 51200000)


def road_y(x):
    # The renderer always samples even columns. Use the same height as
    # wheel contact without allocating floats for every two-pixel strip.
    # Split the ramp before multiplying to stay within native small ints.
    scale = hill_scale(x)
    sample = PROFILE[(x // 2) % len(PROFILE)]
    pixels = abs(sample) * (scale // 4) + (abs(sample) * (scale % 4)) // 4
    return (pixels // 12800000) * (-1 if sample < 0 else 1)


def axle(x):
    rear, front = height(x - 20), height(x + 20)
    return (rear + front) * 0.5 + 11, atan((front - rear) * 0.025)


def spark(i):
    group, offset = divmod(i, 3)
    x = 100 + group * 246 + offset * 29
    return x, height(x) + (35 if offset == 1 else 28)


# A green battery sits halfway between two spark groups every 123 m.
FIRST_BATTERY = 990
BATTERY_SPACING = 5 * 246
BATTERY_CHARGE = 25


class Pose:
    """One reusable interpolated view. Game logic always uses the fixed-step Run."""

    def __init__(self, run):
        self.run = run

    def __getattr__(self, name):
        return getattr(self.run, name)


class Run:
    def __init__(self, course="desert"):
        # Float longer on the Moon. Snow softens braking on the winter track.
        self.gravity = 195 if course == "moon" else 300
        self.brake = -168 if course == "christmas" else -215
        self.x = self.speed = self.rise = self.spin = 0.0
        self.y, self.angle = axle(0)
        self.previous_x, self.previous_y, self.previous_angle = (
            self.x,
            self.y,
            self.angle,
        )
        self.pose = Pose(self)
        self.road_angle = self.angle
        self.tipping = False
        self.air = 0
        self.power = 100
        self.coins = self.next_spark = self.flash = 0
        self.battery_x = FIRST_BATTERY
        self.battery_y = height(self.battery_x) + 28
        self.charge_flash = 0
        self.over = ""

    def interpolate(self, fraction):
        pose = self.pose
        pose.x = self.previous_x + (self.x - self.previous_x) * fraction
        pose.y = self.previous_y + (self.y - self.previous_y) * fraction
        turn = (self.angle - self.previous_angle + pi) % (2 * pi) - pi
        pose.angle = self.previous_angle + turn * fraction
        return pose

    def distance(self):
        return int(self.x / 10)

    def _tip(self, pedal, slope):
        # A near-vertical landing can balance on one tyre. Give the player
        # time to countersteer before the helmet actually touches the road.
        lean = (self.angle - slope + pi) % (2 * pi) - pi
        direction = 1 if lean > 0 else -1
        self.speed *= 0.94
        self.spin = self.spin * 0.97 + (pedal * 7 - direction * 13 * cos(lean)) / HZ
        self.angle = (self.angle + self.spin / HZ + pi) % (2 * pi) - pi
        c, s = cos(self.angle), sin(self.angle)
        # Wheel centres are 20 px either side of the axle midpoint.
        self.y = max(height(self.x - 20*c) + 20*s, height(self.x + 20*c) - 20*s) + 11
        self.road_angle = slope
        self.rise = 0
        self.air = 0
        # Helmet centre (-4, 28), radius 13, in the unrotated buggy sprite.
        head_x = self.x - 4*c - 28*s
        head_y = self.y - 4*s + 28*c
        if head_y - 13 <= height(head_x):
            self.over = "ROLLED!"
        elif abs(lean) < 1.28:
            self.tipping = False

    def advance(self, pedal):
        if self.over:
            return
        self.previous_x, self.previous_y, self.previous_angle = (
            self.x,
            self.y,
            self.angle,
        )
        if not self.air and not self.tipping:
            accel = 120 if pedal > 0 else self.brake if pedal < 0 else -15
            self.speed = max(
                0,
                min(
                    195,
                    self.speed
                    + (accel - 130 * sin(self.road_angle) - self.speed * 0.68) / HZ,
                ),
            )
        self.x += self.speed / HZ
        contact, slope = axle(self.x)
        # Compare the ballistic path to the arc under the two axles. Use
        # successive contact heights, avoiding an extra four terrain samples.
        self.rise -= self.gravity / HZ
        predicted = self.y + self.rise / HZ
        lean = (self.angle - slope + pi) % (2 * pi) - pi
        if self.tipping or (self.air and predicted <= contact + 18 and abs(lean) >= pi / 2):
            self.tipping = True
            self._tip(pedal, slope)
            if self.over:
                return
        elif predicted > contact + (0 if self.air else 0.003):
            if not self.air:
                self.spin = 0
            self.y = predicted
            self.air += 1
            self.spin = self.spin * 0.983 + (pedal * 2.5 - 0.7) / HZ
            self.angle = (self.angle + self.spin / HZ + pi) % (2 * pi) - pi
        else:
            error = -lean
            if self.air:
                self.rise = (axle(self.x + 2)[0] - axle(self.x - 2)[0]) * self.speed / 4
                self.spin *= 0.15
            else:
                self.rise = (contact - self.y) * HZ
            self.y = contact
            self.air = 0
            self.road_angle = slope
            # A damped suspension aligns the chassis without snapping on touchdown.
            self.spin = max(-5.4, min(5.4, self.spin * 0.45 + error * 8))
            self.angle += self.spin / HZ

        self.flash = max(0, self.flash - 1)
        self.power -= (7.7 if pedal > 0 else 3.2) / HZ
        sx, sy = spark(self.next_spark)
        if abs(sx - self.x) < 23 and abs(sy - self.y - 10) < 23:
            self.coins += 1
            self.power = min(100, self.power + 3.2)
            self.flash = 12
            self.next_spark += 1
        elif sx < self.x - 24:
            self.next_spark += 1
        if self.charge_flash:
            self.charge_flash -= 1
        dx = self.battery_x - self.x
        # Test the pickup before depletion, including the last powered step.
        collected = -25 <= dx < 25 and abs(self.battery_y - self.y - 10) < 27
        if collected:
            self.power = min(100, self.power + BATTERY_CHARGE)
            self.charge_flash = HZ
        if collected or dx < -25:
            self.battery_x += BATTERY_SPACING
            self.battery_y = height(self.battery_x) + 28
        if self.power <= 0:
            self.over = "NO POWER"
