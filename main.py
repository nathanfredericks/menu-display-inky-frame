import gc

gc.collect()

import logging
import time
import machine

gc.collect()

import inky_frame
from picographics import DISPLAY_INKY_FRAME as DISPLAY
from picographics import PicoGraphics

gc.collect()

from utils import date, inky_helper

gc.collect()

from utils.menu_display import MenuDisplay
from utils.menu_state import MenuState

gc.collect()

API_URL = "http://d1baubzhia8sef.cloudfront.net"
LOOP_SLEEP_S = 0.05

log = logging.getLogger("MENU")
log.setLevel(logging.INFO)

try:
    from secrets import MENU_API_KEY, WIFI_SSID, WIFI_PASSWORD
except ImportError as e:
    log.error("Missing required secrets: %s", e)
    raise

gc.collect()

graphics = PicoGraphics(DISPLAY)

gc.collect()

display = MenuDisplay(graphics, inky_helper.led_warn)
gc.collect()

state = MenuState()
gc.collect()

time_synced = False
is_busy = False


def persist_state(context):
    try:
        state.save()
    except Exception as err:
        log.error("Failed to persist state (%s): %s", context, err)
    finally:
        gc.collect()


def sync_time():
    log.info("Syncing time with NTP server")
    wlan = inky_helper.connect_wifi(timeout_s=15, max_retries=1, force_reset=True)
    if not wlan:
        return False

    ntptime = None
    try:
        import ntptime as ntp_module

        ntptime = ntp_module

        gc.collect()
        ntptime.settime()
        log.info("Time synchronized successfully")
        return True
    except Exception as err:
        log.warning("Time sync failed: %s", err)
        return False
    finally:
        if ntptime:
            try:
                import sys

                if "ntptime" in sys.modules:
                    del sys.modules["ntptime"]
            except:
                pass
            del ntptime
        inky_helper.disconnect_wifi(wlan)
        gc.collect()


def fetch_menu(day, period):
    log.info("Fetching menu: day=%s period=%s", day, period)
    gc.collect()

    wlan = None
    try:
        wlan = inky_helper.connect_wifi(timeout_s=15, max_retries=1)
        if not wlan:
            log.error("Menu fetch failed: No WiFi connection")
            state.record_error(True)
            persist_state("fetch_failed_no_wifi")
            return False

        import urequests

        gc.collect()

        tomorrow_flag = "true" if day == "tomorrow" else "false"
        url = "%s/?tomorrow=%s&period=%s" % (API_URL, tomorrow_flag, period)
        headers = {"x-api-key": MENU_API_KEY}

        response = urequests.get(url, headers=headers, timeout=15)

        menu_data = response.json()
        response.close()
        gc.collect()

        success = state.cache_menu(day, period, menu_data)
        del menu_data
        gc.collect()

        if success:
            state.record_error(False)
            persist_state("menu_cached_%s_%s" % (day, period))
            log.info("Menu cached successfully: %s %s", day, period)
        else:
            log.warning("Menu payload rejected for %s %s", day, period)

        return success
    except MemoryError as err:
        log.error("Out of memory fetching %s %s: %s", day, period, err)
        state.record_error(True)
        persist_state("memory_error_%s_%s" % (day, period))
        return False
    except OSError as err:
        err_no = getattr(err, "errno", -1)
        log.error("OSError fetching %s %s: errno=%s", day, period, err_no)
        state.record_error(True)
        persist_state("fetch_error_%s_%s" % (day, period))
        return False
    except Exception as err:
        log.error("Failed to fetch %s %s menu: %s", day, period, err)
        state.record_error(True)
        persist_state("fetch_error_%s_%s" % (day, period))
        return False
    finally:
        try:
            import sys

            if "urequests" in sys.modules:
                del sys.modules["urequests"]
        except:
            pass

        if wlan:
            inky_helper.disconnect_wifi(wlan, force_off=True)

        gc.collect()


def present_menu(day, period, allow_fetch=True, error_message=None):
    global is_busy
    is_busy = True
    inky_helper.led_warn.on()
    inky_helper.set_button_leds(day, period)
    log.info("Presenting menu: day=%s period=%s", day, period)
    gc.collect()

    today = date.get_date_string()
    cache_valid = state.is_cache_valid(day, today)
    menu = state.menu_for(day, period)

    if menu and cache_valid:
        log.info("Using cached menu: %s %s", day, period)
    elif allow_fetch:
        if not fetch_menu(day, period):
            _show_error_for_state(day, period, error_message)
            is_busy = False
            inky_helper.led_warn.off()
            return False
        gc.collect()
        menu = state.menu_for(day, period)

    if menu:
        state.mark_view(day, period)
        state.record_error(False)
        persist_state("present_menu_%s_%s" % (day, period))
        display.draw_menu(menu, day, period)
        del menu
        gc.collect()
        is_busy = False
        inky_helper.led_warn.off()
        return True

    _show_error_for_state(day, period, error_message)
    is_busy = False
    inky_helper.led_warn.off()
    return False


def _show_error_for_state(day, period, fallback_message=None):
    inky_helper.clear_button_leds()
    message = fallback_message or "Menu Unavailable"
    log.warning(
        "Displaying error screen for %s %s (is_displaying_error=%s)",
        day,
        period,
        state.state.get("is_displaying_error"),
    )
    if state.state.get("is_displaying_error"):
        display.show_error("Server Error")
    else:
        display.show_error(message)


def handle_reset():
    log.info("Reset button pressed, clearing cache and restarting device")
    inky_helper.led_warn.off()
    try:
        state.clear_cache()
        state.save()
        log.info("Cache cleared successfully")
    except Exception as err:
        log.error("Failed to clear cache: %s", err)

    inky_helper.clear_button_leds()
    machine.soft_reset()


def check_scheduled_events():
    global time_synced
    if not time_synced:
        time_synced = sync_time()
        if not time_synced:
            log.warning("Time sync attempt failed in scheduled check")
            return

    local_time = date.get_local_time()
    today = date.get_date_string()

    if (
        local_time.hour == 0
        and local_time.minute == 5
        and state.state.get("last_midnight_check") != today
    ):
        log.info("Scheduled event triggered: midnight menu refresh")
        state.update_schedule_marker("last_midnight_check", today)
        persist_state("midnight_marker")
        if fetch_menu("today", "lunch"):
            present_menu("today", "lunch", allow_fetch=False)

    if (
        local_time.hour == 14
        and local_time.minute == 0
        and state.state.get("last_2pm_check") != today
    ):
        log.info("Scheduled event triggered: 2pm dinner check")
        state.update_schedule_marker("last_2pm_check", today)
        persist_state("2pm_marker")

        if (
            state.state.get("current_view") == "today"
            and state.state.get("period") == "lunch"
        ):
            log.info("Auto-switching to today's dinner at 2pm")
            if fetch_menu("today", "dinner"):
                present_menu("today", "dinner", allow_fetch=False)
        else:
            log.info("Not auto-switching: already on dinner or viewing tomorrow")

    gc.collect()


inky_helper.clear_button_leds()
inky_helper.led_warn.on()

gc.collect()

time_synced = sync_time()
gc.collect()
if not time_synced:
    display.show_error("WiFi Connection Failed")
    inky_helper.led_warn.off()
    log.info("Press Reset (Button E) to retry")
    while True:
        if inky_frame.button_e.read():
            log.info("Reset button pressed")
            handle_reset()
        time.sleep(0.1)

state.load()
gc.collect()

today = date.get_date_string()
local_time = date.get_local_time()

log.info(
    "Current: %s %02d:%02d %s",
    today,
    local_time.hour,
    local_time.minute,
    local_time.tzname(),
)

current_period = "dinner" if local_time.hour >= 14 else "lunch"

if state.needs_today_refresh(current_period, today):
    present_menu("today", current_period, allow_fetch=True)
else:
    if state.state.get("is_displaying_error"):
        display.show_error("Server Error")
        inky_helper.led_warn.off()
    else:
        present_menu("today", current_period, allow_fetch=False)

last_minute = local_time.minute
log.info("Ready - monitoring for button presses and scheduled events")

last_a = False
last_b = False
last_c = False
last_d = False
last_e = False

while True:
    local_time = date.get_local_time()
    if local_time.minute != last_minute and not is_busy:
        last_minute = local_time.minute
        check_scheduled_events()

    e_now = inky_frame.button_e.read()
    if e_now and not last_e:
        log.info("Button E pressed (Reset)")
        handle_reset()
    last_e = e_now

    if is_busy:
        time.sleep(LOOP_SLEEP_S)
        continue

    a_now = inky_frame.button_a.read()
    b_now = inky_frame.button_b.read()
    c_now = inky_frame.button_c.read()
    d_now = inky_frame.button_d.read()

    if a_now and not last_a:
        log.info("Button A pressed (Today Lunch)")
        present_menu("today", "lunch")

    if b_now and not last_b:
        log.info("Button B pressed (Today Dinner)")
        present_menu("today", "dinner")

    if c_now and not last_c:
        log.info("Button C pressed (Tomorrow Lunch)")
        present_menu("tomorrow", "lunch")

    if d_now and not last_d:
        log.info("Button D pressed (Tomorrow Dinner)")
        present_menu("tomorrow", "dinner")

    last_a = a_now
    last_b = b_now
    last_c = c_now
    last_d = d_now

    time.sleep(LOOP_SLEEP_S)
