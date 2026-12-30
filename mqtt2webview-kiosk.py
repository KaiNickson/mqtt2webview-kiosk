#!/usr/bin/env python3

import json
import logging
import os
import signal
import threading
import time

import paho.mqtt.client as mqtt
import webview

# ---------------------------------------------------------------- config ---
MQTT_HOST = "ip-or.mqtt.broker.domainname"
MQTT_PORT = 1883
MQTT_USER = "username"          # None -> no auth
MQTT_PASS = "password"
MQTT_TOPIC = "spacescreen"

WINDOW_TITLE = "mqtt2webview-kiosk"
WINDOW_SIZE = (1280, 720)
FULLSCREEN = True
FRAMELESS = True
DEBUG = False                   # True -> right-click "Inspect Element"

STATUS_ONLINE = "data:,Online"
STATUS_OFFLINE = "data:,Offline"

LOAD_TIMEOUT = 30               # seconds to wait for a page before moving on

# --------------------------------------------------------------- logging ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

# ----------------------------------------------------------- shared state ---
window = None                   # set once the GUI is up
client = None                   # set once MQTT is wired up
lock = threading.Lock()
current_cmd = None
cmd_version = 0
loaded = threading.Event()      # set when the current page finished loading
loaded.set()

# -------------------------------------------------------------- webview ---
def load_url(url):
    """Thread-safe: pywebview queues window commands onto the GTK main loop."""
    log.info("loading url: %s", url)
    if window is None:
        log.warning("window not up yet, dropping url %r", url)
        return
    loaded.clear()
    try:
        window.load_url(url)
    except Exception as e:
        log.warning("load_url failed (%s)", e)
        loaded.set()


def wait_for_load(timeout=LOAD_TIMEOUT):
    if not loaded.wait(timeout):
        log.warning("page did not finish loading within %ss", timeout)

# ---------------------------------------------------------------- worker ---
def worker():
    global current_cmd, cmd_version
    last_version = -1

    while True:
        with lock:
            cmd, version = current_cmd, cmd_version

        if cmd is None or version == last_version:
            time.sleep(0.1)
            continue

        last_version = version

        urls = cmd.get("url")
        delay = cmd.get("delay", 0)
        loop = bool(cmd.get("loop", False))

        js = cmd.get("js")                       # optional: run JS in the page
        if js and window is not None:
            try:
                window.evaluate(js)
            except Exception as e:
                log.warning("evaluate failed: %s", e)

        if isinstance(urls, str):
            load_url(urls)
            continue

        if not isinstance(urls, list):
            log.warning("invalid url field: %r", urls)
            continue

        while True:
            for url in urls:
                with lock:
                    if version != cmd_version:
                        log.info("command superseded, stopping sequence")
                        break
                load_url(url)
                wait_for_load()
                time.sleep(delay)
            else:
                if loop:
                    continue
            break

# -------------------------------------------------------- MQTT callbacks ---
# *extra keeps these working on both paho-mqtt 1.x (4/3 args) and
# 2.x (5 args, adds `properties`).
def on_connect(client, userdata, flags, rc, *extra):
    if rc == 0:
        log.info("mqtt connected")
        load_url(STATUS_ONLINE)
        client.subscribe(MQTT_TOPIC)
    else:
        log.error("mqtt connect failed: %s", rc)
        load_url(STATUS_OFFLINE)

def on_disconnect(client, userdata, rc, *extra):
    log.warning("mqtt disconnected: %s", rc)
    load_url(STATUS_OFFLINE)

def on_message(client, userdata, msg):
    global current_cmd, cmd_version
    try:
        data = json.loads(msg.payload.decode())
    except Exception as e:
        log.error("invalid json: %s", e)
        return

    with lock:
        current_cmd = data
        cmd_version += 1
        log.info("new command received: %s", data)

# --------------------------------------------------------------- shutdown ---
def cleanup_and_exit(signum, frame):
    log.info("signal received (%s), shutting down...", signum)
    try:
        if client is not None:
            client.disconnect()
    except Exception as e:
        log.warning("error disconnecting mqtt: %s", e)
    try:
        if window is not None:
            window.destroy()
    except Exception as e:
        log.warning("error destroying window: %s", e)

    def _force_exit():
        if not webview.events.closed.is_set():
            log.warning("window did not close, forcing exit")
            os._exit(0)

    threading.Timer(3.0, _force_exit).start()

# ------------------------------------------------------------------ main ---
def startup():
    """Runs on the main thread once the GUI is up."""
    global window, client
    window = webview.windows[0]

    threading.Thread(target=worker, daemon=True, name="worker").start()

    client = mqtt.Client()
    if MQTT_USER:
        client.username_pw_set(MQTT_USER, MQTT_PASS)
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message
    client.reconnect_delay_set(min_delay=1, max_delay=30)

    try:
        client.connect(MQTT_HOST, MQTT_PORT)
    except Exception as e:
        log.error("mqtt connection error: %s", e)
        load_url(STATUS_OFFLINE)

    client.loop_start()          # paho runs its own network thread

def main():
    signal.signal(signal.SIGINT, cleanup_and_exit)
    signal.signal(signal.SIGTERM, cleanup_and_exit)

    webview.create_window(
        WINDOW_TITLE,
        "about:blank",           # MQTT on_connect immediately loads Online/Offline
        width=WINDOW_SIZE[0],
        height=WINDOW_SIZE[1],
        min_size=WINDOW_SIZE,
        fullscreen=FULLSCREEN,
        frameless=FRAMELESS,
        on_top=True,
        confirm_close=False,
    )

    webview.start(startup, debug=DEBUG)

if __name__ == "__main__":
    main()