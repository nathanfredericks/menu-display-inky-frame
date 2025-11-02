import logging
import math
import time
import uasyncio

import inky_frame
from machine import PWM, Pin, Timer
from pcf85063a import PCF85063A
from pimoroni_i2c import PimoroniI2C
from utils.network_manager import NetworkManager

log = logging.getLogger("INKY_HELPER")
log.setLevel(logging.INFO)

HOLD_VSYS_EN_PIN = 2
hold_vsys_en_pin = Pin(HOLD_VSYS_EN_PIN, Pin.OUT)

I2C_SDA_PIN = 4
I2C_SCL_PIN = 5
i2c = PimoroniI2C(I2C_SDA_PIN, I2C_SCL_PIN, 100000)
rtc = PCF85063A(i2c)

led_warn = inky_frame.led_busy
led_warn.brightness(0.5)

network_led_pwm = PWM(Pin(7))
network_led_pwm.freq(1000)
network_led_pwm.duty_u16(0)


def network_led(brightness):
    brightness = max(0, min(100, brightness))
    value = int(pow(brightness / 100.0, 2.8) * 65535.0 + 0.5)
    network_led_pwm.duty_u16(value)


network_led_timer = Timer(-1)
network_led_pulse_speed_hz = 1


def network_led_callback(_t):
    brightness = (
        math.sin(time.ticks_ms() * math.pi * 2 / (1000 / network_led_pulse_speed_hz))
        * 20
    ) + 30
    value = int(pow(brightness / 100.0, 2.8) * 65535.0 + 0.5)
    network_led_pwm.duty_u16(value)


def pulse_network_led(speed_hz=1):
    global network_led_timer, network_led_pulse_speed_hz
    network_led_pulse_speed_hz = speed_hz
    network_led_timer.deinit()
    network_led_timer.init(
        period=50, mode=Timer.PERIODIC, callback=network_led_callback
    )


def stop_network_led():
    global network_led_timer
    network_led_timer.deinit()
    network_led_pwm.duty_u16(0)


def clear_button_leds():
    inky_frame.button_a.led_off()
    inky_frame.button_b.led_off()
    inky_frame.button_c.led_off()
    inky_frame.button_d.led_off()
    inky_frame.button_e.led_off()


def set_button_leds(day, period):
    clear_button_leds()
    if day == "today":
        if period == "lunch":
            inky_frame.button_a.led_brightness(0.5)
            inky_frame.button_a.led_on()
        else:
            inky_frame.button_b.led_brightness(0.5)
            inky_frame.button_b.led_on()
    else:
        if period == "lunch":
            inky_frame.button_c.led_brightness(0.5)
            inky_frame.button_c.led_on()
        else:
            inky_frame.button_d.led_brightness(0.5)
            inky_frame.button_d.led_on()


_network_manager = None


def _wifi_status(mode, status, address):
    if status is None:
        pass
    elif status:
        log.info("WiFi %s connected: %s", mode, address)
        network_led(50)
    else:
        log.warning("WiFi %s connection failed", mode)


def _wifi_error(mode, message):
    log.error("WiFi error: %s", message)
    return False


def _get_network_manager(country, timeout_s):
    global _network_manager
    if _network_manager:
        _network_manager._client_timeout = timeout_s
        return _network_manager
    _network_manager = NetworkManager(
        country=country,
        client_timeout=timeout_s,
        status_handler=_wifi_status,
        error_handler=_wifi_error,
    )
    return _network_manager


async def _connect_once(manager, ssid, password, force_reset):
    if force_reset:
        manager.disconnect()
        await uasyncio.sleep_ms(500)
    pulse_network_led()
    try:
        await manager.client(ssid, password)
        stop_network_led()

        import network

        sta_if = manager._sta_if
        if sta_if.isconnected():
            current_config = list(sta_if.ifconfig())
            if len(current_config) >= 3:
                if current_config[2] == "0.0.0.0" or not current_config[2]:
                    current_config[2] = "1.1.1.1"
                if len(current_config) == 3:
                    current_config.append("1.0.0.1")
                elif not current_config[3] or current_config[3] == "0.0.0.0":
                    current_config[3] = "1.0.0.1"
                sta_if.ifconfig(tuple(current_config))

        return True
    except Exception as err:
        stop_network_led()
        log.warning("WiFi client connection failed: %s", err)
        return False


def connect_wifi(timeout_s=30, max_retries=2, keep_alive=False, force_reset=False):
    try:
        from secrets import WIFI_PASSWORD, WIFI_SSID
    except ImportError:
        log.error("WiFi credentials not found in secrets.py")
        stop_network_led()
        return None

    wifi_country = "CA"
    try:
        from secrets import WIFI_COUNTRY

        wifi_country = WIFI_COUNTRY
    except ImportError:
        pass

    manager = _get_network_manager(wifi_country, timeout_s)

    async def runner():
        for attempt in range(max_retries):
            if attempt > 0:
                log.info("WiFi retry attempt %d/%d", attempt + 1, max_retries)
            ok = await _connect_once(
                manager,
                WIFI_SSID,
                WIFI_PASSWORD,
                force_reset if attempt == 0 else False,
            )
            if ok:
                return True
        return False

    try:
        connected = uasyncio.run(runner())
    except Exception as err:
        log.error("WiFi connect failure: %s", err)
        stop_network_led()
        return None

    if connected and manager._sta_if.isconnected():
        return manager._sta_if

    stop_network_led()
    return None


def disconnect_wifi(wlan=None, force_off=True):
    if not _network_manager:
        stop_network_led()
        return
    try:
        if force_off:
            _network_manager.disconnect()
            _network_manager._sta_if.active(False)
        else:
            _network_manager.disconnect()
    except Exception as err:
        log.warning("WiFi disconnect error: %s", err)
    stop_network_led()
