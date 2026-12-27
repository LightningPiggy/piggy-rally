"""Piggy Rally for MicroPythonOS. All graphics use one scaled RGB565 image."""

import deflate
import gc
import framebuf as fb
import lvgl as lv
import struct
import time
from mpos import Activity, SharedPreferences
from rally_audio import GameAudio
from rally_course import COURSES, HZ, Run, height, spark, road_y

APP = "com.lightningpiggy.rally"
SOUND_MODES = ("all", "effects", "off")
SOUND_LABELS = ("ALL", "FX", "OFF")
INK = 0x1866
WHITE = 0xFFFD
LIME = 0xAFE4
GOLD = 0xFE42
PINK = 0xFBB3


DECOR = {
    "desert": (("little", 7, 21), ("stone", 11, 10), ("cactus", 14, 41),
               ("little", 7, 21), ("stone", 11, 10)),
    "moon": (("flag", 2, 30), ("rock", 11, 11), ("rocket", 12, 47),
             ("rock", 11, 11), ("rock", 11, 11)),
    "christmas": (("tree", 15, 52), ("gift", 10, 18), ("tree", 15, 52),
                  ("cane", 7, 27), ("gift", 10, 18)),
}


def load_art(bundle):
    art = {}
    with open("apps/" + APP + "/res/" + bundle + ".dat", "rb") as source:
        with deflate.DeflateIO(source, deflate.ZLIB) as f:
            if bundle == "rally":
                palette = fb.FrameBuffer(bytearray(f.read(512)), 256, 1, fb.RGB565)
            while True:
                n = f.read(1)[0]
                if not n:
                    break
                w, h = struct.unpack("<HH", f.read(4))
                name = f.read(n).decode()
                data = bytearray(w * h)
                if f.readinto(data) != len(data):
                    raise ValueError("Incomplete sprite")
                art[name] = fb.FrameBuffer(data, w, h, fb.GS8)
            if bundle == "rally":
                return art, palette
            count, steps = f.read(2)
            colours = bytearray(3 * steps * count * 2)
            if f.readinto(colours) != len(colours):
                raise ValueError("Incomplete scenery palette")
    return art, steps, count * 2, memoryview(colours)


class PiggyRally(Activity):
    screen_transition_ms = 0

    def onCreate(self):
        from mpos.ui import topmenu
        self.drawer = topmenu
        self.prefs = SharedPreferences(APP)
        from mpos import AppManager
        self.version = "v" + AppManager.get(APP).version
        selected = self.prefs.get_string("course", "desert")
        sound = self.prefs.get_string("sound", "all")
        self.sound = sound if sound in SOUND_MODES else "all"
        self.audio = GameAudio()
        self.audio.mode(self.sound)
        self.timer = None
        self.mode = "start"
        self.close_on_release = False
        self.new_best = False
        self.pending_pedal = 0
        self.pedal = 0
        self.steering = False
        self.art, self.palette = load_art("rally")
        self.world_buf = bytearray(512)
        self.world = fb.FrameBuffer(self.world_buf, 256, 1, fb.RGB565)
        self.last_colour = -1
        self.road = bytearray(256)
        self.last_left = None
        self.load_course(selected if selected in COURSES else "desert")
        screen = self.screen = lv.obj()
        screen.set_style_pad_all(0, 0)
        screen.set_style_border_width(0, 0)
        screen.remove_flag(lv.obj.FLAG.SCROLLABLE)
        screen.add_flag(lv.obj.FLAG.CLICKABLE)
        display = lv.display_get_default()
        width = display.get_horizontal_resolution()
        height_px = display.get_vertical_resolution()
        self.round = width == height_px
        self.scale = max(
            256, (width * 256 + 319) // 320, (height_px * 256 + 319) // 320
        )
        if self.round:
            self.scale = max(256, width * 256 // 240)
        w = self.w = (width * 256 + self.scale - 1) // self.scale
        h = self.h = (height_px * 256 + self.scale - 1) // self.scale
        self.pad = 36 if self.round else 9
        self.top = 44 if self.round else 10
        self.bottom = h - (54 if self.round else 26)
        self.buf = bytearray(w * h * 2)
        self.frame = fb.FrameBuffer(self.buf, w, h, fb.RGB565)
        # Avoid LVGL transforming a full 800 x 480 image on every refresh.
        # Small boards keep the original single-buffer path.
        self.expand = None
        shown, sw, sh, zoom = self.buf, w, h, self.scale
        if (width, height_px) == (800, 480) and gc.mem_free() > 1500000:
            try:
                from rally_scale import expand
                shown = bytearray(width * height_px * 2)
                self.expand = expand
                sw, sh, zoom = width, height_px, 256
            except (ImportError, MemoryError, SyntaxError):
                shown = self.buf
        self.shown = shown
        self.source = lv.image_dsc_t(
            {
                "header": {
                    "magic": lv.IMAGE_HEADER_MAGIC,
                    "w": sw,
                    "h": sh,
                    "stride": sw * 2,
                    "cf": lv.COLOR_FORMAT.RGB565,
                },
                "data_size": len(shown),
                "data": shown,
            }
        )
        self.image = lv.image(screen)
        self.image.set_src(self.source)
        self.image.set_pivot(0, 0)
        self.image.set_scale(zoom)
        self.image.set_antialias(False)
        self.image.remove_flag(lv.obj.FLAG.CLICKABLE)
        screen.add_event_cb(self.press, lv.EVENT.PRESSED, None)
        screen.add_event_cb(self.drag, lv.EVENT.PRESSING, None)
        for event in (lv.EVENT.RELEASED, lv.EVENT.PRESS_LOST):
            screen.add_event_cb(self.release, event, None)
        self.draw()
        from piggy_rally_presents import Presents
        self.intro = Presents(screen, APP, width, height_px)
        self.setContentView(screen)

    def load_course(self, name):
        # Keep the buggy and HUD. Only the scenery changes on a selection.
        self.sky = self.colours = self.strips = None
        gc.collect()
        world, self.steps, self.stride, self.colours = load_art(name)
        self.sky = world["sky"]
        self.strips = [world["road%d" % i] for i in range(48)]
        self.last_colour, self.last_left = -1, None
        self.course, self.decor = name, DECOR[name]
        self.best_key = "best" if name == "desert" else "best_" + name
        self.best = self.prefs.get_int(self.best_key, 0)
        self.run = Run(name)

    def select_course(self, direction):
        name = COURSES[(COURSES.index(self.course) + direction) % len(COURSES)]
        self.load_course(name)
        try:
            self.prefs.edit().put_string("course", name).commit()
        except OSError:
            pass
        self.draw()

    def put(self, name, x, y):
        self.frame.blit(self.art[name], x, y, 0, self.palette)

    def text(self, message, x, y, size=1):
        left = x - len(message) * 3 * size
        for c in message:
            if c != " ":
                self.put("g%d%s" % (size, c), left, y)
            left += 6 * size

    def landscape(self, run, car):
        f, w, h = self.frame, self.w, self.h
        # Hold each sky, then blend over the final 40 metres, including dawn.
        distance = run.distance() % 390
        index = (distance // 130) * self.steps + max(0, distance % 130 + self.steps - 130)
        if self.last_colour != index:
            offset = index * self.stride
            self.world_buf[:self.stride] = self.colours[offset:offset + self.stride]
            self.last_colour = index
        horizon = int(h * 0.68)
        sky = self.sky
        offset = -int(run.x / 8) % 360 - 360
        if horizon > 153:
            f.fill_rect(0, 0, w, horizon - 153, self.world.pixel(sky.pixel(0, 0), 0))
        f.blit(sky, offset, horizon - 153, -1, self.world)
        f.blit(sky, offset + 360, horizon - 153, -1, self.world)
        left = (int(run.x) - car) & ~1
        camera = horizon + int(run.y * 0.68 + height(run.x) * 0.32 - 7)
        for k in range(left // 75, (left + w) // 75 + 1):
            x = k * 75 + 20
            name, dx, dy = self.decor[k % len(self.decor)]
            self.put(name, x - left - dx, camera - int(height(x)) - dy)
        if self.course == "christmas":
            # Use a fixed number of flakes and freeze them when paused.
            shift = int(run.x * 0.3)
            for i in range(22):
                sx = (i * 73 - shift) % w
                sy = (i * 47 + shift // (1 + i % 3)) % h
                f.fill_rect(sx, sy, 1 + i % 2, 1 + i % 2, WHITE)
        marker = self.best * 10 - left
        if self.mode != "impact" and self.best and -24 <= marker <= w:
            # The flag marks the previous best distance, with no collision.
            at = camera - int(height(self.best * 10)) - 49
            f.fill_rect(marker, at, 3, 54, INK)
            f.fill_rect(marker + 1, at, 1, 54, WHITE)
            f.fill_rect(marker, at, 23, 15, INK)
            for i in range(5):
                for j in range(3):
                    if (i + j) % 2 == 0:
                        f.fill_rect(marker + 2 + i * 4, at + 1 + j * 4, 4, 4, WHITE)
            self.text("BEST", marker + 11, at - 11)
        # Cache the visible height samples in a ring. Typically only one
        # or two columns have entered the viewport since the last frame.
        row, road = self.strips, self.road
        start = left // 2
        stop = start + (w + 1) // 2
        new, end = start, stop
        if self.last_left is not None:
            if start >= self.last_left:
                new = max(start, self.last_left + (w + 1) // 2)
            else:
                end = min(stop, self.last_left)
        for col in range(new, end):
            road[col & 255] = 128 + road_y(col * 2)
        self.last_left = start
        blit = f.blit
        palette = self.world
        for col in range(start, stop):
            y = camera + 128 - road[col & 255]
            blit(row[col % 48], (col - start) * 2, y, -1, palette)
        for i in range(run.next_spark, run.next_spark + 6):
            x, y = spark(i)
            if x - left > w + 8:
                break
            self.put("spark", x - left - 7, camera - int(y) - 7)
        bx = run.battery_x - left
        if -12 <= bx <= w + 12:
            self.put("battery", bx - 12, camera - int(run.battery_y) - 10)
        cy = camera - int(run.y)
        if run.speed > 40 and not run.air:
            for i in range(4):
                t = (int(run.x * 0.5) + i * 9) % 33
                f.ellipse(
                    car - 27 - t,
                    cy + 6 - t // 4 + (i % 3) * 3,
                    1 + t // 7,
                    1 + t // 10,
                    0xF5EB if self.course == "desert" else WHITE,
                )
        angle = int(round(run.angle * 18 / 3.14159))
        self.put("buggy%d" % ((angle + 18) % 36 - 18), car - 42, cy - 42)
        if run.flash:
            self.text("+1", car + 22, cy - 48 + run.flash)
        return cy

    def plate(self, x, y, w, h, c):
        f = self.frame
        for pad, colour in enumerate((INK, WHITE, INK, c)):
            f.fill_rect(x + pad, y + pad, w - 2 * pad, h - 2 * pad, colour)

    def sound_button(self, x, y):
        i = SOUND_MODES.index(self.sound)
        self.sound_x, self.sound_y = x, y
        self.plate(x - 24, y - 11, 48, 22, (0x0472, 0x3212, 0x91CE)[i])
        f = self.frame
        f.fill_rect(x - 18, y - 2, 4, 5, WHITE)
        for dx in range(4):
            f.vline(x - 15 + dx, y - 2 - dx, 5 + 2 * dx, WHITE)
        if self.sound == "off":
            f.line(x - 10, y - 2, x - 6, y + 2, WHITE)
            f.line(x - 10, y + 2, x - 6, y - 2, WHITE)
        else:
            f.vline(x - 10, y - 2, 5, WHITE)
            if self.sound == "all":
                f.vline(x - 8, y - 3, 7, WHITE)
        self.text(SOUND_LABELS[i], x + 9, y - 4)

    def toggle_sound(self):
        self.sound = SOUND_MODES[(SOUND_MODES.index(self.sound) + 1) % 3]
        self.audio.mode(self.sound)
        try:
            self.prefs.edit().put_string("sound", self.sound).commit()
        except OSError:
            pass
        self.draw()

    def draw(self):
        f, w, h, run = self.frame, self.w, self.h, self.run
        mid = w // 2
        pad, top, bottom = self.pad, self.top, self.bottom
        pose = run.interpolate(self.credit * 0.001) if self.mode == "driving" else run
        cy = self.landscape(pose, w * 35 // 100)
        if self.mode == "start":
            title_y = 54 if self.round else max(5, (cy - 93) // 2)
            self.put("PIGGY", mid - 96, title_y)
            self.put("RALLY", mid + 1, title_y)
            self.selector_y = title_y + 43
            self.plate(mid - 82, self.selector_y - 11, 164, 23, 0x2910)
            for sign in (-1, 1):
                for i in range(6):
                    f.vline(mid + sign * (74 - i), self.selector_y - i, 2 * i + 1, GOLD)
            self.text(self.course.upper(), mid - 32, self.selector_y - 4)
            self.text("BEST %dm" % self.best, mid + 31, self.selector_y - 4)
            self.text(self.version, mid, bottom + 14)
            box = 88 if self.round else 116
            self.plate(mid - box // 2, bottom - 13, box, 26, 0x2130)
            self.text("HOLD TO DRIVE", mid, bottom - 4)
            close_x = w - 75 if self.round else w - pad - 14
            close_y = 37 if self.round else top + 9
            self.plate(close_x - 14, close_y - 13, 28, 27, 0x91CE)
            self.text("X", close_x, close_y - 7, 2)
            self.sound_button(
                75 if self.round else pad + 24, 38 if self.round else top + 8
            )
        elif self.mode == "impact":
            # Keep the contact visible before the score panel covers it.
            self.text("CRACK!", w * 35 // 100, max(8, cy - 54), 2)
        elif self.mode == "driving":
            self.plate(pad, top, 40, 15, 0x2950)
            f.fill_rect(pad + 40, top + 4, 3, 7, INK)
            c = LIME if run.power > 40 else GOLD if run.power > 20 else PINK
            for i in range(5):
                remaining = run.power - 20 * i
                if remaining > 0:
                    width = min(5, 1 + int(remaining / 4))
                    f.fill_rect(pad + 4 + i * 6, top + 4, width, 7, c)
            # Keep charge and distance separate, especially just before a pickup.
            self.text("%d%%" % max(0, int(run.power + 0.5)), pad + 21, top + 16)
            if run.charge_flash:
                self.text("CHARGED", pad + 21, top + 27)
            elif run.power <= 35:
                metres = max(1, int((run.battery_x - run.x + 9) / 10))
                self.text("REFILL %dm" % metres, pad + 30, top + 27)
            self.text("%dm" % run.distance(), mid, top, 2)
            counter_x = mid - 19 if self.round else w - pad - 70
            counter_y = top - 20 if self.round else top
            self.put("spark", counter_x, counter_y)
            self.text(str(run.coins), counter_x + 28, counter_y + 3)
            self.plate(w - pad - 28, top - 4, 28, 27, 0x2910)
            for x in (w - pad - 22, w - pad - 13):
                f.fill_rect(x, top + 1, 7, 16, INK)
                f.fill_rect(x + 2, top + 3, 3, 12, WHITE)
        else:
            y = h // 2 - 60
            self.plate(mid - 96, y - 6, 192, 139, 0x2910)
            self.text("PAUSED" if self.mode == "pause" else run.over, mid, y + 10, 2)
            self.text("%dm   %d SPARKS" % (run.distance(), run.coins), mid, y + 33)
            if self.new_best:
                self.text("NEW BEST!", mid, y + 48)
            else:
                self.text("BEST %dm" % self.best, mid, y + 48)
            self.text("COAST ON JUMPS", mid - 29, y + 64)
            self.sound_button(mid + 54, y + 66)
            self.plate(mid - 90, y + 84, 84, 44, 0x91CE)
            self.plate(mid + 6, y + 84, 84, 44, 0x0472)
            self.text("EXIT", mid - 48, y + 99, 2)
            self.text("RESUME" if self.mode == "pause" else "RETRY", mid + 48, y + 99, 2)
        if self.mode in ("start", "driving"):
            for d, x in ((-1, pad), (1, w - pad - 37)):
                self.put("pedal%d_%d" % (d, int(d == self.pedal)), x, bottom - 18)
        if self.expand:
            self.expand(self.buf, self.shown)
        self.image.invalidate()

    def point(self):
        pos = lv.point_t()
        lv.indev_active().get_point(pos)
        return pos.x * 256 // self.scale, pos.y * 256 // self.scale

    def press(self, event):
        self.intro.dismiss()
        x, y = self.point()
        self.steering = False
        if self.mode == "impact":
            return
        if self.mode == "end" and time.ticks_diff(time.ticks_ms(), self.ended) < 350:
            return
        if (
            self.mode != "driving"
            and abs(x - self.sound_x) <= 28
            and abs(y - self.sound_y) <= 14
        ):
            self.toggle_sound()
            return
        if (self.mode == "start" and abs(y - self.selector_y) <= 15
                and abs(x - self.w // 2) <= 86):
            self.select_course(-1 if x < self.w // 2 else 1)
            return
        if self.mode in ("pause", "end"):
            # Match both painted buttons exactly. The gap must never exit.
            dx = x - self.w // 2
            if not (24 <= y - self.h // 2 < 68 and (-90 <= dx < -6 or 6 <= dx < 90)):
                return
            if dx < 0:
                self.finish()
                return
            if self.mode == "end":
                # Wait until a pedal is touched before draining the new battery.
                self.audio.stop()
                self.run = Run(self.course)
                self.new_best = False
                self.mode = "start"
            else:
                self.drive()
        elif self.mode == "driving" and y < self.top + 36:
            self.pause()
        elif (self.mode == "start" and
              (abs(x - (self.w - 75)) <= 21 and abs(y - 37) <= 16 if self.round
               else x >= self.w - self.pad - 38 and y < self.top + 36)):
            # The OS sends a press, click and release for a tap in the top strip.
            # Keep the screen alive until the last of those events.
            self.close_on_release = True
            return
        else:
            self.launch_button = False
            if self.mode == "start":
                # Both halves map to the same pedals before and during play.
                # Only the central Hold to Drive button overrides the left half.
                half = 44 if self.round else 58
                self.launch_button = (
                    -half <= x - self.w // 2 < half and -13 <= y - self.bottom < 13
                )
                self.drive()
            self.steering = True
            self.set_pedal(1 if self.launch_button or x >= self.w // 2 else -1)
            return  # The driving timer draws the next frame.
        self.draw()

    def set_pedal(self, pedal):
        if self.pedal == pedal:
            return
        self.audio.engine(pedal == 1, self.run.speed)
        # Give taps shorter than a display frame one physics step.
        self.pending_pedal = self.pedal = pedal

    def drag(self, event):
        if self.mode == "driving" and self.steering:
            x, y = self.point()
            if y < self.top + 36:
                self.pause()
                self.draw()
                return
            if self.launch_button:
                half = 44 if self.round else 58
                if -half <= x - self.w // 2 < half and -13 <= y - self.bottom < 13:
                    return
                self.launch_button = False
            # A narrow centre dead band tolerates fingertip jitter on a drag.
            if abs(x - self.w // 2) >= 3:
                self.set_pedal(1 if x >= self.w // 2 else -1)

    def release(self, event):
        if self.close_on_release:
            self.close_on_release = False
            if event and event.get_code() == lv.EVENT.RELEASED:
                self.finish()
            return
        self.audio.engine(False, self.run.speed)
        self.pedal = 0
        self.steering = False

    def drive(self):
        self.mode = "driving"
        self.audio.start()
        self.last = time.ticks_ms()
        self.credit = 0

    def pause(self):
        self.audio.stop()
        self.release(None)
        self.pending_pedal = 0
        if self.mode == "driving":
            self.mode = "pause"

    def tick(self, timer):
        if self.mode == "impact":
            if time.ticks_diff(time.ticks_ms(), self.ended) >= 450:
                self.mode = "end"
                self.draw()
            return
        if self.mode != "driving":
            return
        if self.drawer.drawer_open:
            self.pause()
            self.draw()
            return
        now = time.ticks_ms()
        # Render between 60 Hz simulation steps. Bound recovery after a stall
        # to four steps so one slow display refresh cannot cause a large jump.
        elapsed = time.ticks_diff(now, self.last)
        if elapsed <= 0:
            return
        self.credit += min(elapsed * HZ, 4000)
        self.last = now
        while self.credit >= 1000:
            self.credit -= 1000
            coins, air = self.run.coins, self.run.air
            self.run.advance(self.pending_pedal or self.pedal)
            self.pending_pedal = 0
            if self.run.over:
                rolled = self.run.over == "ROLLED!"
                self.mode = "impact" if rolled else "end"
                self.ended = now
                self.release(None)
                self.audio.finish("crash" if rolled else "land")
                if self.run.distance() > self.best:
                    self.new_best = True
                    self.best = self.run.distance()
                    try:
                        self.prefs.edit().put_int(self.best_key, self.best).commit()
                    except OSError:
                        pass
                break
            if self.run.coins > coins or self.run.charge_flash == HZ:
                self.audio.effect("pickup")
            elif air >= 12 and not self.run.air:
                self.audio.effect("land")
        if self.mode == "driving" and self.pedal == 1:
            self.audio.engine(True, self.run.speed)
        self.draw()

    def onPause(self, screen):
        self.intro.dismiss()
        if self.timer:
            self.timer.delete()
            self.timer = None
        self.pause()
        super().onPause(screen)

    def onResume(self, screen):
        super().onResume(screen)
        self.draw()
        self.timer = lv.timer_create(self.tick, 16, None)

    def onBackPressed(self, screen):
        if self.mode == "driving":
            self.pause()
            self.draw()
            return True
        return False
