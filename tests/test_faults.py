import numpy as np
import pandas as pd

from simulator.faults import (add_delays, add_duplicates, add_stalls, delivery_order, inject_artefacts,
                              to_messages)
from src.cleaning import check_range


def readings(patients=3, minutes=200):
    rows = []
    for p in range(patients):
        times = pd.date_range("2026-11-02T08:00:00", periods=minutes, freq="min").strftime("%Y-%m-%dT%H:%M:%S")
        rows.append(pd.DataFrame({"patient_id": f"P{p}", "reading_time": times, "heart_rate": 72.0, "spo2": 97.0,
                                  "systolic_bp": 120.0, "diastolic_bp": 78.0, "temperature": 36.8,
                                  "glucose": 140.0}))
    return pd.concat(rows, ignore_index=True)


def test_artefacts_are_impossible_values_that_cleaning_rejects():
    corrupted = inject_artefacts(readings(), np.random.default_rng(1), rate=0.05)
    _, rejected = check_range(corrupted)
    assert rejected.any(axis=1).sum() > 10


def test_a_duplicate_repeats_the_same_message():
    messages = to_messages(readings())
    doubled = add_duplicates(messages, np.random.default_rng(2), rate=0.05)
    assert len(doubled) > len(messages)
    assert doubled["message_id"].duplicated().sum() == len(doubled) - len(messages)


def test_delays_only_make_messages_later():
    messages = to_messages(readings())
    delayed = add_delays(messages, np.random.default_rng(3), rate=0.1, max_minutes=5)
    lag = pd.to_datetime(delayed["sent_at"]) - pd.to_datetime(delayed["reading_time"])
    assert (lag >= pd.Timedelta(0)).all() and (lag <= pd.Timedelta(minutes=5)).all()
    assert (lag > pd.Timedelta(0)).any()


def test_a_stall_silences_a_patient_for_a_while():
    messages = to_messages(readings())
    stalled = add_stalls(messages, np.random.default_rng(4), rate=0.01, minutes=10)
    assert 0 < len(messages) - len(stalled)


def test_delivery_order_puts_late_messages_after_on_time_ones():
    messages = to_messages(readings(patients=1, minutes=10))
    messages.loc[0, "sent_at"] = "2026-11-02T08:05:00"
    ordered = delivery_order(messages)
    assert ordered["sent_at"].is_monotonic_increasing
