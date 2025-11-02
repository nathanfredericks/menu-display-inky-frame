import gc
import logging

from utils import date
from utils.storage import file_exists, load_json, save_json


class MenuState:
    DEFAULT_STATE = {
        "period": "lunch",
        "date": None,
        "cached_today_lunch": None,
        "cached_today_dinner": None,
        "cached_tomorrow_lunch": None,
        "cached_tomorrow_dinner": None,
        "current_view": "today",
        "is_displaying_error": False,
        "last_fetch_date": None,
        "last_midnight_check": None,
        "last_2pm_check": None,
    }

    def __init__(self, logger=None):
        self.log = logger or logging.getLogger("MENU_STATE")
        self.state = dict(self.DEFAULT_STATE)

    def load(self):
        if not file_exists("state.json"):
            return

        try:
            loaded = load_json("/state.json")
            if isinstance(loaded, dict):
                self.state.update(loaded)
                self._normalise_caches()
                self.log.info(
                    "State loaded: last_fetch=%s",
                    self.state.get("last_fetch_date"),
                )
            else:
                self.log.warning("State file invalid, using defaults")
        except (OSError, ValueError) as err:
            self.log.error("Failed to load state: %s", err)
        finally:
            gc.collect()

    def save(self):
        try:
            save_json("/state.json", self.state)
        except Exception as err:
            self.log.error("Failed to save state: %s", err)
            raise
        finally:
            gc.collect()

    def cache_menu(self, day, period, menu_payload):
        cache_key = self._cache_key(day, period)
        menu = self._normalise_menu(menu_payload)
        if not menu:
            self.log.error("Menu payload invalid or empty for %s", cache_key)
            return False

        self.state[cache_key] = menu
        self.state["date"] = menu.get("date")
        self.state["last_fetch_date"] = date.get_date_string()
        self.state["is_displaying_error"] = False

        gc.collect()
        return True

    def menu_for(self, day, period):
        cache_key = self._cache_key(day, period)
        menu = self.state.get(cache_key)
        return menu

    def mark_view(self, day, period):
        self.state["current_view"] = day
        self.state["period"] = period

    def record_error(self, enabled=True):
        self.state["is_displaying_error"] = bool(enabled)

    def update_schedule_marker(self, marker, value):
        if marker in ("last_midnight_check", "last_2pm_check"):
            self.state[marker] = value

    def needs_today_refresh(self, period, today_string):
        cache_key = self._cache_key("today", period)
        cached_menu = self.state.get(cache_key)
        last_fetch = self.state.get("last_fetch_date")
        return (not cached_menu) or (last_fetch != today_string)

    def is_cache_valid(self, day, today_string):
        last_fetch = self.state.get("last_fetch_date")
        return last_fetch == today_string

    def clear_cache(self):
        self.log.info("Clearing all cached menus")
        for key in [
            "cached_today_lunch",
            "cached_today_dinner",
            "cached_tomorrow_lunch",
            "cached_tomorrow_dinner",
        ]:
            self.state[key] = None
        self.state["last_fetch_date"] = None

    def _cache_key(self, day, period):
        return "cached_%s_%s" % (day, period)

    def _normalise_menu(self, menu):
        if not isinstance(menu, dict):
            return None

        categories = menu.get("categories")
        if not isinstance(categories, list):
            categories = []

        compact_categories = []
        for category in categories:
            if not isinstance(category, dict):
                continue
            items = category.get("items")
            if not isinstance(items, list):
                items = []
            compact_categories.append(
                {
                    "name": category.get("name", ""),
                    "items": [item for item in items if isinstance(item, str)],
                }
            )

        return {
            "date": menu.get("date"),
            "categories": compact_categories,
        }

    def _normalise_caches(self):
        for day in ("today", "tomorrow"):
            for period in ("lunch", "dinner"):
                key = self._cache_key(day, period)
                self.state[key] = self._normalise_menu(self.state.get(key))
        gc.collect()
