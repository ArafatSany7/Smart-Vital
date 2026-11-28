from datetime import datetime, timedelta, timezone

import numpy as np

from simulator.live import PatientStream
from simulator.publish import NO_FAULTS, Device, Faults, edge_status

PATIENT = {"id": "P001", "risk_level": 2, "diabetic": False, "conditions": ["Hypertension"]}
DIABETIC = {"id": "P002", "risk_level": 3, "diabetic": True, "conditions": ["Type 2 diabetes", "Hypertension"]}
START = datetime(2026, 11, 28, 9, 0, tzinfo=timezone.utc)


def readings(patient, n, seed=1):
    stream = PatientStream(patient, np.random.default_rng(seed))
    return [stream.step()[0] for _ in range(n)]


def test_glucose_is_sent_only_for_patients_with_diabetes():
    assert all(r["glucose"] is None for r in readings(PATIENT, 200))
    assert sum(r["glucose"] is not None for r in readings(DIABETIC, 200)) > 180


def test_values_look_like_a_wearable():
    sample = readings(PATIENT, 500)
    spo2 = [r["spo2"] for r in sample if r["spo2"] is not None]
    assert max(spo2) <= 100
    gone = sum(r["heart_rate"] is None for r in sample) / len(sample)
    assert 0.0 < gone < 0.06


def test_a_forced_deterioration_turns_critical_on_the_device():
    stream = PatientStream(PATIENT, np.random.default_rng(3))
    stream.start_episode(duration=30, severe=True)
    statuses = [edge_status(stream.step()[0]) for _ in range(30)]
    assert "Critical" in statuses
    assert stream.episode is None


def test_without_faults_each_tick_sends_one_new_message():
    device = Device(PATIENT, np.random.default_rng(4), NO_FAULTS, "run")
    sent = [device.tick(i, START + timedelta(seconds=3 * i))[0] for i in range(20)]
    assert all(len(batch) == 1 for batch in sent)
    assert len({batch[0]["message_id"] for batch in sent}) == 20


def test_duplicates_repeat_the_same_message():
    device = Device(PATIENT, np.random.default_rng(5), Faults(duplicate_rate=1.0, delay_rate=0, stall_rate=0), "run")
    batch, _ = device.tick(0, START)
    assert len(batch) == 2 and batch[0]["message_id"] == batch[1]["message_id"]


def test_a_delayed_message_arrives_after_newer_ones():
    device = Device(PATIENT, np.random.default_rng(6), Faults(delay_rate=1.0, max_delay_ticks=2, duplicate_rate=0,
                                                              stall_rate=0), "run")
    first, _ = device.tick(0, START)
    assert first == []
    released = []
    for i in range(1, 6):
        tick_time = START + timedelta(seconds=3 * i)
        for message in device.tick(i, tick_time)[0]:
            sent = datetime.fromisoformat(message["reading_time"].replace("Z", "+00:00"))
            assert sent < tick_time
            released.append(message)
    assert released


def test_a_stalled_sensor_goes_quiet():
    device = Device(PATIENT, np.random.default_rng(7), Faults(stall_rate=1.0, stall_ticks=(5, 6), duplicate_rate=0,
                                                              delay_rate=0), "run")
    device.tick(0, START)
    quiet = [device.tick(i, START + timedelta(seconds=3 * i))[0] for i in range(1, 6)]
    assert all(batch == [] for batch in quiet)


def test_the_edge_rule_copes_with_missing_values():
    reading = {"heart_rate": None, "spo2": 86.0, "systolic_bp": None, "temperature": None, "glucose": None}
    assert edge_status(reading) == "Critical"
