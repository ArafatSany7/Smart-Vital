import json
import logging
import threading
from collections import Counter

import paho.mqtt.client as mqtt

log = logging.getLogger("smartvitals.mqtt")


class Bridge:
    def __init__(self, settings, handle):
        self.settings = settings
        self.handle = handle
        self.connected = False
        self.counts = Counter()
        self.lock = threading.Lock()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="smartvitals-api", clean_session=False)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)

    def start(self):
        self.client.connect_async(self.settings.mqtt_host, self.settings.mqtt_port, keepalive=30)
        self.client.loop_start()

    def stop(self):
        self.client.disconnect()
        self.client.loop_stop()

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = not reason_code.is_failure
        if self.connected:
            client.subscribe(self.settings.readings_topic, qos=1)
            log.info("connected to MQTT broker %s:%s", self.settings.mqtt_host, self.settings.mqtt_port)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        log.warning("disconnected from MQTT broker (%s); retrying", reason_code)

    def _on_message(self, client, userdata, message):
        try:
            payload = json.loads(message.payload)
        except (ValueError, UnicodeDecodeError):
            self.counts["invalid"] += 1
            return
        with self.lock:
            outcome = self.handle(payload)
        self.counts[outcome.get("outcome", "unknown")] += 1

    def publish(self, topic, payload):
        if not self.connected:
            return False
        info = self.client.publish(topic, json.dumps(payload), qos=1)
        return info.rc == mqtt.MQTT_ERR_SUCCESS
