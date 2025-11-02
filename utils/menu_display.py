import gc
import logging


class MenuDisplay:
    def __init__(self, graphics, warn_led, logger=None):
        self.graphics = graphics
        self.warn_led = warn_led
        self.width, self.height = graphics.get_bounds()
        self.log = logger or logging.getLogger("MENU_DISPLAY")
        self.graphics.set_font("bitmap8")

    def draw_menu(self, menu_data, day, period):
        if not menu_data:
            self.log.error("No menu data supplied")
            return

        self.log.info(
            "Drawing: %s %s (%s)",
            day,
            period,
            menu_data.get("date"),
        )

        graphics = self.graphics
        graphics.set_pen(1)
        graphics.clear()
        graphics.set_pen(0)

        date_text = menu_data.get("date", "")
        date_width = graphics.measure_text(date_text, 3)
        graphics.text(date_text, (self.width - date_width) // 2, 10, self.width, 3)

        footer_height = 55
        y_pos = 50
        category_x = 20
        item_x = 30
        text_wrap_width = self.width - category_x - 10
        bullet = "*"
        bullet_width = graphics.measure_text(bullet, 2) + 6

        categories = menu_data.get("categories", [])

        for category in categories:
            if y_pos + 20 > self.height - footer_height:
                break
            graphics.text(
                category.get("name", ""), category_x, y_pos, text_wrap_width, 2
            )
            y_pos += 20

            for item in category.get("items", []):
                if y_pos + 20 > self.height - footer_height:
                    break
                graphics.text(bullet, item_x, y_pos, text_wrap_width - 10, 2)
                graphics.text(
                    item,
                    item_x + bullet_width,
                    y_pos,
                    text_wrap_width - bullet_width,
                    2,
                )
                y_pos += 20
            y_pos += 10

        graphics.set_pen(0)
        slice_width = self.width // 5
        day_labels_y = self.height - 40

        today_label = "Today"
        tomorrow_label = "Tomorrow"

        today_width = graphics.measure_text(today_label, 2)
        today_center = slice_width
        graphics.text(
            today_label, today_center - today_width // 2, day_labels_y, self.width, 2
        )

        tomorrow_width = graphics.measure_text(tomorrow_label, 2)
        tomorrow_center = 3 * slice_width
        graphics.text(
            tomorrow_label,
            tomorrow_center - tomorrow_width // 2,
            day_labels_y,
            self.width,
            2,
        )

        period_labels_y = self.height - 15
        period_labels = ["Lunch", "Dinner", "Lunch", "Dinner", "Reset"]
        for index, label in enumerate(period_labels):
            label_width = graphics.measure_text(label, 2)
            x_pos = index * slice_width + (slice_width - label_width) // 2
            graphics.text(label, x_pos, period_labels_y, self.width, 2)

        graphics.line(
            2 * slice_width, self.height - 45, 2 * slice_width, self.height, 2
        )
        graphics.line(
            4 * slice_width, self.height - 45, 4 * slice_width, self.height, 2
        )

        self._update_display()

    def show_error(
        self, message, circle_radius=60, cross_size=20, center_offset=60, text_offset=30
    ):
        self.log.error("Error display: %s", message)
        self._draw_alert_screen(
            message, circle_radius, cross_size, center_offset, text_offset
        )

    def _draw_alert_screen(
        self, message, circle_radius, cross_size, center_offset, text_offset
    ):
        graphics = self.graphics

        graphics.set_pen(1)
        graphics.clear()
        graphics.set_pen(4)

        center_x = self.width // 2
        center_y = self.height // 2 - center_offset
        graphics.circle(center_x, center_y, circle_radius)

        graphics.set_pen(1)
        graphics.line(
            center_x - cross_size,
            center_y - cross_size,
            center_x + cross_size,
            center_y + cross_size,
            6,
        )
        graphics.line(
            center_x + cross_size,
            center_y - cross_size,
            center_x - cross_size,
            center_y + cross_size,
            6,
        )

        graphics.set_pen(4)
        text_width = graphics.measure_text(message, 3)
        text_x = (self.width - text_width) // 2
        if text_x < 0:
            text_x = 0
        graphics.text(
            message,
            text_x,
            self.height // 2 + text_offset,
            self.width,
            3,
        )

        graphics.set_pen(0)
        slice_width = self.width // 5
        reset_width = graphics.measure_text("Reset", 2)
        reset_center = 4 * slice_width + slice_width // 2
        graphics.text(
            "Reset", reset_center - reset_width // 2, self.height - 15, self.width, 2
        )

        self._update_display()

    def _update_display(self):
        try:
            self.warn_led.on()
            self.graphics.update()
        finally:
            self.warn_led.off()
            gc.collect()
