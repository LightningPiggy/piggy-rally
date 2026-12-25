"""Non-blocking Lightning Piggy title card."""

import lvgl as lv


class Presents:
    def __init__(self, screen, app, w, h):
        panel = self.panel = lv.obj(screen)
        panel.remove_style_all()
        panel.set_size(w, h)
        panel.remove_flag(lv.obj.FLAG.SCROLLABLE)
        panel.remove_flag(lv.obj.FLAG.CLICKABLE)
        panel.set_style_bg_opa(lv.OPA.COVER, 0)
        panel.set_style_bg_color(lv.color_hex(0), 0)
        width = min(w * 4 // 5, h * 3 // 2)
        height = width * 190 // 467
        logo = lv.image(panel)
        logo.set_src("M:apps/" + app + "/res/lightningpiggy-logo.png")
        logo.remove_flag(lv.obj.FLAG.CLICKABLE)
        logo.set_scale(width * 256 // 467)
        logo.align(lv.ALIGN.CENTER, 0, -max(15, h // 16))
        label = lv.label(panel)
        label.set_text("PRESENTS")
        label.set_style_text_color(lv.color_hex(0xFFFFFF), 0)
        label.set_style_text_font(lv.font_montserrat_24 if h >= 400 else lv.font_montserrat_14, 0)
        label.set_style_text_letter_space(max(3, width // 45), 0)
        label.align(lv.ALIGN.CENTER, 0, height // 2 + max(3, h // 60))
        self.timer = lv.timer_create(self.dismiss, 1150, None)

    def dismiss(self, timer=None):
        if self.timer is not None:
            self.timer.delete()
            self.timer = None
            self.panel.delete()
            self.panel = None
