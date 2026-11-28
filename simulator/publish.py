import argparse
import contextlib
import json
import logging
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import paho.mqtt.client as mqtt

from simulator.faults import IMPOSSIBLE
from simulator.live import PatientStream
from src.rules import points, status_from_points

ROOT = Path(__file__).resolve().parents[1]
READINGS_TOPIC = "smartvitals/readings/{patient_id}"
CONTROL_TOPIC = "smartvitals/control/+"
log = logging.getLogger("smartvitals.device")


@dataclass(frozen=True)
class Faults:
    artefact_rate: float = 0.004
    duplicate_rate: float = 0.01
    delay_rate: float = 0.01
    max_delay_ticks: int = 5
    stall_rate: float = 0.0005
    stall_ticks: tuple = (5, 15)


NO_FAULTS = Faults(0, 0, 0, 1, 0, (0, 0))


def iso(moment):
    return moment.isoformat(timespec="milliseconds").replace("+00:00", "Z")


def edge_status(reading):
    total = points([reading["heart_rate"]], [reading["spo2"]], [reading["systolic_bp"]], [reading["temperature"]],
                   [reading["glucose"]])
    return str(status_from_points(total)[0])


class Device:
    def __init__(self, patient, rng, faults, run_id):
        self.stream = PatientStream(patient, rng)
        self.patient_id = patient["id"]
        self.rng = rng
        self.faults = faults
        self.run_id = run_id
        self.sequence = 0
        self.stalled = 0
        self.held = []

    def tick(self, tick_number, now):
        values, _ = self.stream.step()
        self.sequence += 1
        due = [m for when, m in self.held if when <= tick_number]
        self.held = [(when, m) for when, m in self.held if when > tick_number]
        if self.stalled > 0:
            self.stalled -= 1
            return due, None
        if self.rng.random() < self.faults.stall_rate:
            self.stalled = int(self.rng.integers(*self.faults.stall_ticks)) if self.faults.stall_ticks[1] else 0
        message = {"message_id": f"{self.patient_id}-{self.run_id}-{self.sequence:07d}", "patient_id": self.patient_id,
                   "reading_time": iso(now), "sent_at": iso(now), **values}
        reading = dict(message)
        if self.rng.random() < self.faults.artefact_rate:
            present = [name for name in IMPOSSIBLE if message.get(name) is not None]
            if present:
                name = present[int(self.rng.integers(len(present)))]
                message[name] = float(IMPOSSIBLE[name][int(self.rng.integers(2))])
        if self.rng.random() < self.faults.delay_rate:
            delay = int(self.rng.integers(1, self.faults.max_delay_ticks + 1))
            self.held.append((tick_number + delay, message))
            return due, reading
        outgoing = [message] + due
        if self.rng.random() < self.faults.duplicate_rate:
            outgoing.append(dict(message))
        return outgoing, reading


class Publisher:
    def __init__(self, patients, broker, port, tick_seconds, faults, seed, buffer_size=20000):
        rng = np.random.default_rng(seed)
        run_id = uuid.uuid4().hex[:6]
        self.devices = {p["id"]: Device(p, np.random.default_rng(rng.integers(2 ** 32)), faults, run_id) for p in patients}
        self.tick_seconds = tick_seconds
        self.buffer = deque(maxlen=buffer_size)
        self.pending = deque(maxlen=buffer_size)
        self.lock = threading.Lock()
        self.connected = False
        self.edge_alerts = 0
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=f"smartvitals-devices-{run_id}")
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self.client.max_inflight_messages_set(200)
        self.client.connect_async(broker, port, keepalive=30)

    def _on_connect(self, client, userdata, flags, reason_code, properties):
        self.connected = not reason_code.is_failure
        if self.connected:
            client.subscribe(CONTROL_TOPIC, qos=1)
            with self.lock:
                backlog = list(self.buffer)
                self.buffer.clear()
            for message in backlog:
                self._publish(message)
            log.info("connected to the broker; sent %d buffered readings", len(backlog))

    def _on_disconnect(self, client, userdata, flags, reason_code, properties):
        self.connected = False
        if reason_code.is_failure:
            log.warning("cloud unreachable (%s); buffering readings and checking them on the device", reason_code)
        else:
            log.info("disconnected from the broker")

    def _on_message(self, client, userdata, message):
        try:
            command = json.loads(message.payload)
        except ValueError:
            return
        patient_id = message.topic.rsplit("/", 1)[-1]
        device = self.devices.get(patient_id)
        if device and command.get("command") == "deteriorate":
            device.stream.start_episode(duration=int(command.get("readings", 30)), severe=True)
            log.info("deterioration started for %s (%s readings)", patient_id, command.get("readings", 30))

    def _publish(self, message):
        topic = READINGS_TOPIC.format(patient_id=message["patient_id"])
        info = self.client.publish(topic, json.dumps(message), qos=1)
        if info.rc != mqtt.MQTT_ERR_SUCCESS:
            with self.lock:
                self.buffer.append(message)
        else:
            self.pending.append(info)

    def drain(self, seconds=10.0):
        for device in self.devices.values():
            for _, message in device.held:
                self.send(message)
            device.held = []
        deadline = time.monotonic() + seconds
        for info in list(self.pending):
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            with contextlib.suppress(RuntimeError, ValueError):
                info.wait_for_publish(timeout=remaining)

    def send(self, message):
        if self.connected:
            self._publish(message)
        else:
            with self.lock:
                self.buffer.append(message)

    def run(self, ticks=None):
        self.client.loop_start()
        tick_number = 0
        next_tick = time.monotonic()
        try:
            while ticks is None or tick_number < ticks:
                now = datetime.now(timezone.utc)
                for device in self.devices.values():
                    outgoing, reading = device.tick(tick_number, now)
                    if reading is not None and not self.connected and edge_status(reading) == "Critical":
                        self.edge_alerts += 1
                        log.warning("EDGE ALERT %s: Critical on the device while the cloud is unreachable",
                                    device.patient_id)
                    for message in outgoing:
                        self.send(message)
                tick_number += 1
                next_tick += self.tick_seconds
                time.sleep(max(0.0, next_tick - time.monotonic()))
        finally:
            self.drain()
            self.client.disconnect()
            self.client.loop_stop()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Stream simulated wearable readings over MQTT (no real patient data).")
    parser.add_argument("--broker", default="localhost")
    parser.add_argument("--port", type=int, default=1883)
    parser.add_argument("--patients", type=Path, default=ROOT / "app" / "seed" / "roster.json")
    parser.add_argument("--tick", type=float, default=3.0, help="seconds between readings for each patient")
    parser.add_argument("--ticks", type=int, default=None, help="stop after this many ticks")
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--no-faults", action="store_true")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    patients = json.loads(args.patients.read_text(encoding="utf-8"))["patients"]
    publisher = Publisher(patients, args.broker, args.port, args.tick, NO_FAULTS if args.no_faults else Faults(),
                          args.seed)
    log.info("streaming %d patients every %.1f s to %s:%d", len(patients), args.tick, args.broker, args.port)
    publisher.run(args.ticks)


if __name__ == "__main__":
    main()
