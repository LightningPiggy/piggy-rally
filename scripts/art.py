"""Draw Piggy Rally's original sprites on a pixel grid. Build the runtime atlas."""

import math
import random
import struct
import zlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from letters import GLYPHS
from landscapes import landscapes, props

APP = Path(__file__).resolve().parents[1] / "app"
art = {}
rng = random.Random(23)
INK = "#180f31"
WHITE = "#fffdea"
GOLD = "#ffca22"
PINK = "#ff769b"
RED = "#ce3263"
BLUE = "#2563f2"


def canvas(w, h, bg="#000000"):
    global im, draw
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)


def rect(x, y, w, h, c):
    draw.rectangle((x, y, x + w - 1, y + h - 1), c)


def oval(x, y, w, h, c):
    draw.ellipse((x, y, x + w - 1, y + h - 1), c)


def poly(c, *points):
    draw.polygon(points, fill=c)


def line(c, *points, width=1):
    draw.line(points, fill=c, width=width)


# Each palette shares the shapes of the sandstone mesas.
worlds = (
    (
        "#00a4dc",
        "#16c5f8",
        "#53d6ff",
        "#95eafe",
        "#ffe4c3",
        "#ffed8e",
        WHITE,
        "#b8ecfc",
        "#c79ab7",
        "#ffc088",
        "#b46585",
        "#864e81",
        "#ff9654",
        "#e76348",
        "#bd3b49",
        "#8a2948",
        "#5a2045",
        "#3a173b",
    ),
    (
        "#86348f",
        "#c44578",
        "#f96463",
        "#ff9255",
        "#ffba62",
        "#fff38a",
        "#ffbd71",
        "#ff8456",
        "#cb5168",
        "#f5745a",
        "#9e365f",
        "#682053",
        "#fc8345",
        "#d34d48",
        "#a42c4a",
        "#7a1f4a",
        "#471a3e",
        "#30153c",
    ),
    (
        "#1e134a",
        "#352476",
        "#502f94",
        "#8545ab",
        "#e87ba0",
        "#fffbe1",
        "#8864b5",
        "#744baa",
        "#683991",
        "#b86099",
        "#472870",
        "#2a1c56",
        "#f0836a",
        "#b54361",
        "#882456",
        "#522058",
        "#311942",
        "#1a1434",
    ),
)


def mesa(cx, y, span, top, lit, mid, shade):
    # Striated buttes with a sunlit west face and small scree slopes.
    left = cx - span
    right = cx + span
    poly(
        mid,
        left - 20,
        y,
        left - 6,
        y - 12,
        left - 1,
        top + 15,
        left,
        top,
        right - 2,
        top,
        right + 2,
        top + 15,
        right + 5,
        y - 13,
        right + 22,
        y,
    )
    poly(
        lit,
        left - 17,
        y - 2,
        left - 5,
        y - 14,
        left,
        top,
        cx + 3,
        top,
        cx,
        top + 13,
        cx - 4,
        y - 18,
        cx + 4,
        y - 7,
    )
    for x in range(left + 2, right, 4):
        dy = rng.randint(1, 7)
        rect(x, top + dy, 2, rng.randint(5, y - top - 8), shade if x >= cx else mid)
    rect(left, top, span * 2, 2, lit)
    for d in (4, 8, 12):
        rect(left - 1, y - d, span * 2 + 3, 1, mid)
    for _ in range(18):
        x = rng.randint(left - 8, right + 8)
        rect(x, rng.randint(y - 9, y - 1), rng.randint(2, 7), 1, shade)


for phase, p in enumerate(worlds):
    rng.seed(57)
    canvas(360, 232, p[0])
    for i, y in enumerate((58, 84, 108, 132)):
        rect(0, y, 360, 232 - y, p[i + 1])
        for x in range(0, 360, 4):
            rect(x, y + 1, 2, 1, p[i])
            rect(x + 2, y - 2, 2, 1, p[i + 1])
    if phase == 2:
        for i in range(125):
            x, y = rng.randrange(360), rng.randrange(110)
            rect(x, y, 1, 1, rng.choice((WHITE, p[6], p[3])))
            if i % 12 == 0:
                rect(x - 1, y, 3, 1, WHITE)
                rect(x, y - 1, 1, 3, WHITE)
    if phase == 1:
        oval(180, 77, 52, 52, p[5])
        for i, y in enumerate((103, 110, 117, 124)):
            rect(180, y, 52, i + 1, p[3])
    elif phase == 2:
        oval(189, 40, 30, 30, WHITE)
        oval(195, 36, 27, 27, p[0])
    for x, y, scale in (
        (20, 84, 2),
        (90, 50, 1),
        (228, 70, 1),
        (134, 101, 1),
        (265, 24, 2),
        (145, 12, 1),
        (275, 97, 2),
    ):
        cloud = im.crop((x, y, x + 32 * scale, y + 9 * scale))
        for cx, radius in ((6, 4), (13, 7), (21, 5), (26, 3)):
            oval(
                x + scale * (cx - radius),
                y - scale * radius,
                scale * radius * 2,
                scale * radius * 2,
                p[6],
            )
        im.paste(cloud, (x, y))
        rect(x - 3, y, 40 * scale, scale, p[7])
        rect(x + 6, y + scale, 19 * scale, scale, p[7])
    rng.seed(764)
    rect(0, 139, 360, 93, p[8])
    for x, sy, sz in (
        (40, 101, 9),
        (120, 115, 13),
        (202, 110, 8),
        (238, 120, 9),
        (321, 99, 13),
    ):
        mesa(x, 140, sz, sy, p[9], p[8], p[10])
    rect(0, 155, 360, 77, p[10])
    for x, sy, sz in (
        (11, 126, 5),
        (43, 95, 14),
        (68, 109, 6),
        (145, 128, 9),
        (247, 93, 18),
        (275, 82, 6),
        (298, 121, 10),
    ):
        mesa(x, 157, sz, sy, p[9], p[10], p[11])
    for i in range(65):
        rect(
            rng.randrange(360),
            rng.randrange(152, 187),
            rng.randint(2, 20),
            1,
            rng.choice(p[8:12]),
        )
    for x in range(360):
        y = int(170 + 4 * math.cos(x * math.pi / 45) + 2 * math.cos(x * math.pi / 18))
        rect(x, y, 1, 61, p[11])
    art["sky%d" % phase] = im
    # Ground comprises repeating 2-pixel strips aligned to the collision profile.
    for i in range(48):
        canvas(2, 182, p[-1])
        for y, c in (
            (0, INK),
            (2, p[-6]),
            (7, p[-5]),
            (15, p[-4]),
            (25, p[-3]),
            (42, p[-2]),
            (60, p[-1]),
            (79, p[-2]),
            (100, p[-1]),
        ):
            wiggle = int(
                0.065 * y * math.sin(i * math.pi / 24)
                + 0.05 * y * math.sin(i * math.pi / 12)
            )
            rect(0, y + wiggle, 2, 182, c)
        rect(0, 2, 2, 1, "#ffe078")
        for _ in range(6):
            rect(
                rng.randrange(2),
                rng.randint(4, 17),
                rng.randint(1, 2),
                1,
                rng.choice(p[12:15]),
            )
        if i % 4 == 1:
            rect(0, rng.randint(22, 57), 2, 1, p[-2])
        art["d%d_%d" % (phase, i)] = im

canvas(29, 43)
for x, y, w, h in ((10, 0, 9, 43), (0, 11, 7, 16), (22, 6, 7, 15)):
    for pad, colour in enumerate((INK, "#10503c", "#438b43", "#a9cf46")):
        r = 3 - pad
        rect(x + pad, y + 3, w - 2 * pad, h - 4 - pad, colour)
        rect(x + 3, y + pad, w - 6, 4, colour)
    rect(x + 2, y + 5, 1, h - 9, "#eff379")
rect(3, 22, 10, 7, INK)
rect(3, 22, 10, 5, "#438b43")
rect(16, 16, 10, 7, INK)
rect(16, 16, 10, 5, "#438b43")
for i in range(7):
    rect(14, 6 + 5 * i, 1, 1, WHITE)
oval(22, 3, 6, 4, RED)
rect(24, 2, 2, 3, PINK)
art["cactus"] = im
art["little"] = im.resize((15, 23), Image.Resampling.NEAREST)
canvas(23, 12)
poly(INK, 0, 11, 5, 4, 13, 1, 19, 4, 22, 11)
poly("#c7533b", 2, 10, 6, 5, 13, 2, 18, 5, 19, 10)
poly("#ffad50", 3, 10, 6, 5, 13, 2, 9, 6)
art["stone"] = im

# Buggy. Anchor at midpoint of axles (36, 41).
canvas(72, 82)
# The wallet rider's red helmet, gold brim and smiling profile. Keep the
# nostrils two pixels wide so they survive a rotated, low-resolution frame.
rose = "#ff91ab"
blush = "#ff597e"
shell = "#ff285d"
bolt = "#ffe342"
# Scarf
poly(INK, 29, 22, 16, 18, 9, 21, 5, 19, 8, 27, 16, 25, 25, 29)
poly(shell, 26, 24, 16, 20, 11, 23, 8, 22, 9, 25, 16, 23, 24, 27)
# Head and helmet
oval(19, 4, 33, 28, INK)
oval(21, 6, 29, 24, rose)
oval(14, 0, 35, 25, INK)
oval(16, 2, 31, 21, shell)
poly(rose, 24, 20, 30, 15, 44, 13, 48, 14, 47, 22, 29, 26)
line(INK, 37, 5, 40, 8, width=2)
line(INK, 41, 5, 44, 8, width=2)
# Curved helmet brim
poly(INK, 15, 20, 23, 15, 34, 11, 48, 10, 51, 12, 50, 15, 36, 16, 26, 19, 18, 24)
poly(bolt, 17, 20, 24, 16, 34, 13, 48, 12, 49, 13, 35, 14, 25, 17, 18, 22)
# Lightning badge
badge = (
    (28, 33), (27, 32), (27, 31), (26, 30), (26, 29), (25, 35),
    (24, 34), (24, 33), (29, 32), (28, 31), (28, 30), (27, 29), (26, 28), (26, 27),
)
for pad, shade in ((1, INK), (0, bolt)):
    for y, (left, right) in enumerate(badge, 3):
        rect(left - pad, y - pad, right - left + 1 + 2 * pad, 1 + 2 * pad, shade)

# Folded ear and chin strap
line(INK, 29, 15, 27, 23, 34, 30, width=2)
poly(INK, 15, 11, 17, 9, 23, 9, 26, 12, 28, 17, 24, 20, 19, 19, 16, 16)
poly(rose, 17, 11, 22, 11, 24, 12, 26, 16, 23, 18, 20, 17, 18, 14)
# Cheek, happy eye and smile
oval(29, 20, 7, 4, blush)
line(INK, 37, 20, 39, 18, 41, 18, 43, 20, width=2)
line(INK, 36, 24, 38, 26, 40, 26, 42, 24, width=2)
# Projecting oval snout
oval(44, 16, 14, 11, INK)
oval(46, 18, 10, 7, blush)
rect(48, 18, 5, 1, rose)
rect(48, 20, 2, 3, INK)
rect(52, 20, 2, 3, INK)
# Steering wheel and trotter
line(INK, 51, 34, 60, 25, width=3)
line(INK, 58, 24, 63, 28, width=2)
oval(44, 26, 11, 7, INK)
oval(46, 27, 7, 4, rose)
# Bodywork
poly(INK, 6, 26, 22, 25, 30, 30, 44, 30, 52, 27, 65, 27, 67, 36, 65, 42, 36, 45, 9, 41)
poly(
    BLUE, 9, 28, 21, 27, 30, 32, 44, 32, 52, 29, 64, 29, 65, 36, 60, 39, 36, 42, 12, 39
)
line("#8ce5ff", 10, 28, 21, 27, 30, 32, 45, 32, 52, 29, 64, 29, width=2)
poly("#1539a5", 21, 38, 56, 35, 54, 39, 30, 42)
poly(bolt, 37, 32, 43, 32, 38, 35, 43, 35, 32, 41, 36, 37, 31, 37)
rect(8, 29, 4, 4, RED)
rect(63, 30, 3, 4, WHITE)
for i in range(2):
    wheel_x = 16 + 40 * i
    oval(wheel_x - 11, 30, 23, 23, INK)
    oval(wheel_x - 9, 32, 19, 19, "#3a3658")
    oval(wheel_x - 7, 34, 15, 15, INK)
    oval(wheel_x - 5, 36, 11, 11, "#8c90bc")
    oval(wheel_x - 4, 37, 9, 9, WHITE)
    oval(wheel_x - 3, 38, 7, 7, INK)
    oval(wheel_x - 1, 40, 3, 3, GOLD)
    for x in (-5, 0, 5):
        rect(wheel_x + x, 33 + abs(x) // 3, 3, 1, "#6c6585")
# Pad around the axle midpoint before rotating so the larger helmet stays
# inside the frame even when the buggy is vertical.
car = Image.new("RGB", (84, 84))
car.paste(im, (6, 1))
for n in range(-18, 18):
    art["buggy%d" % n] = car.rotate(
        10 * n, center=(42, 42), resample=Image.Resampling.NEAREST
    )

canvas(15, 15)
for i, c in enumerate((INK, "#c9741a", GOLD, "#ffef59")):
    oval(i, i, 15 - 2 * i, 15 - 2 * i, c)
poly("#ec7912", 7, 3, 10, 3, 8, 7, 11, 7, 5, 12, 7, 8, 4, 8)
rect(3, 4, 2, 2, WHITE)
rect(5, 3, 2, 1, WHITE)
art["spark"] = im

# High contrast casing and a lightning bolt distinguish the recharge from coins.
canvas(25, 21)
rect(21, 6, 4, 9, INK)
rect(22, 8, 2, 5, WHITE)
for i, shade in enumerate((INK, WHITE, INK, "#0b8d61", "#64f084")):
    rect(i, 1 + i, 22 - 2 * i, 19 - 2 * i, shade)
rect(4, 5, 14, 2, "#c8ff90")
poly(INK, 11, 1, 18, 1, 14, 8, 19, 8, 7, 20, 9, 13, 4, 13)
poly("#ffe342", 12, 3, 15, 3, 11, 10, 15, 10, 9, 16, 11, 11, 7, 11)
art["battery"] = im
for d in (-1, 1):
    for pressed in (0, 1):
        canvas(37, 37)
        for i, c in enumerate(
            (INK, "#fff3c9", "#fff3c9", INK, ("#523257", "#fb763e")[pressed])
        ):
            oval(i, i, 37 - 2 * i, 37 - 2 * i, c)
        for x in (9, 17):
            poly(WHITE, x, 10, x + 4, 10, x + 12, 18, x + 4, 26, x, 26, x + 8, 18)
        art["pedal%d_%d" % (d, pressed)] = im if d == 1 else ImageOps.mirror(im)

# Save the individual indexed sprites and one RGB565 palette.


def lettering(s, sz, fg, lower, shadow, pad, bevel):
    span = 6 * sz
    canvas(span * len(s) - sz + 2 * pad + bevel, sz * 7 + 2 * pad + bevel)
    for outline in range(pad, -1, -1):
        for i, c in enumerate(s):
            for y, row in enumerate(bytes.fromhex(GLYPHS[c])):
                for x in range(5):
                    if not row & (16 >> x):
                        continue
                    left = pad + i * span + x * sz + (6 - y) * bevel // 6
                    top = pad + y * sz
                    if outline:
                        rect(
                            left - outline,
                            top - outline,
                            sz + 2 * outline,
                            sz + 3 * outline,
                            INK,
                        )
                    else:
                        rect(left, top + bevel // 2, sz, sz + bevel // 2, shadow)
                        rect(left, top, sz, sz, fg if y < 4 else lower)


for ch in GLYPHS:
    for size in (1, 2):
        lettering(ch, size, WHITE, WHITE, WHITE, 1, 0)
        art["g%d%s" % (size, ch)] = im
for word, colour, lower, shadow in (
    ("PIGGY", WHITE, "#ff94b1", "#c23c62"),
    ("RALLY", "#fff68a", GOLD, "#d65224"),
):
    lettering(word, 3, colour, lower, shadow, 2, 4)
    art[word] = im
palette = {0: 0}


def index(colour):
    r, g, b = colour
    value = ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)
    return palette.setdefault(value, len(palette))


# Encode matching positions in all three scenes as a single colour index.
# Only this small palette changes during the ride. Sprites use a separate
# palette so the pilot and controls retain their original contrast.
scenes = [("sky", "sky%d")] + [("road%d" % i, "d%d_" + str(i)) for i in range(48)]
def pack_world(name, images):
    world = {}
    stream = bytearray()
    for key, pattern in scenes:
        frames = [images[pattern % p] for p in range(3)]
        stream += struct.pack("<BHH", len(key), *frames[0].size) + key.encode()
        for colours in zip(*(im.get_flattened_data() for im in frames)):
            stream.append(world.setdefault(colours, len(world)))
    stream += b"\0"
    steps = 40
    stream += bytes((len(world), steps))
    for phase in range(3):
        for step in range(steps):
            for colours in world:
                a, b = colours[phase], colours[(phase + 1) % 3]
                r, g, blue = (
                    (x * (steps - step) + y * step + steps // 2) // steps
                    for x, y in zip(a, b)
                )
                stream += struct.pack("<H", (r >> 3) << 11 | (g >> 2) << 5 | (blue >> 3))
    (APP / ("res/" + name + ".dat")).write_bytes(zlib.compress(stream, 9))


pack_world("desert", art)
for name in ("moon", "christmas"):
    pack_world(name, landscapes(name))

backgrounds = {pattern % i for _, pattern in scenes for i in range(3)}
art.update(props())
stream = bytearray()
for name, sprite in art.items():
    if name not in backgrounds:
        stream += struct.pack("<BHH", len(name), *sprite.size) + name.encode()
        stream += bytes(map(index, sprite.get_flattened_data()))
stream += b"\0"
assert len(palette) < 256
payload = struct.pack("<%dH" % len(palette), *palette).ljust(512, b"\0") + stream
(APP / "res/rally.dat").write_bytes(zlib.compress(payload, 9))
icon = art["sky0"].crop((23, 76, 87, 140))
# Straight-on pixel grid preserves the eye, badge and nostrils at icon size.
s = art["buggy0"].crop((10, -4, 74, 60))
icon.paste(s, mask=s.convert("L").point(lambda x: 255 if x else 0))
# Match the 12 px launcher corners used by Flappy Pig.
mask = Image.new("L", (64, 64))
ImageDraw.Draw(mask).rounded_rectangle((0, 0, 63, 63), radius=12, fill=255)
icon.putalpha(mask)
icon.save(APP / "icon_64x64.png")
