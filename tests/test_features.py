import numpy as np
import pandas as pd

from src.features import ALL_FEATURES, add_history, latest_features


def stream(patient, values, start="2026-11-02T08:00:00", diabetic=0):
    times = pd.date_range(start, periods=len(values), freq="min").strftime("%Y-%m-%dT%H:%M:%S")
    return pd.DataFrame({"patient_id": patient, "reading_time": times, "risk_level": 1, "diabetic": diabetic,
                         "heart_rate": values, "spo2": 97.0, "systolic_bp": 120.0, "diastolic_bp": 78.0,
                         "temperature": 36.8, "glucose": np.nan})


def test_uses_only_current_and_earlier_readings():
    frame = stream("A", [70.0, 72.0, 74.0, 76.0, 78.0])
    changed = frame.copy()
    changed.loc[4, "heart_rate"] = 150.0
    before = add_history(frame).loc[:3, ALL_FEATURES]
    after = add_history(changed).loc[:3, ALL_FEATURES]
    pd.testing.assert_frame_equal(before, after)


def test_carries_the_last_real_value_through_a_short_dropout():
    frame = stream("A", [70.0, 80.0, np.nan, np.nan])
    enriched = add_history(frame)
    assert enriched.loc[3, "heart_rate_last"] == 80.0
    assert enriched.loc[3, "missing_now"] == 1


def test_stops_carrying_after_a_long_dropout():
    frame = stream("A", [80.0, np.nan, np.nan, np.nan, np.nan])
    assert np.isnan(add_history(frame).loc[4, "heart_rate_last"])


def test_never_mixes_patients():
    frame = pd.concat([stream("A", [60.0, 60.0, 60.0]), stream("B", [np.nan, 120.0, 120.0])], ignore_index=True)
    enriched = add_history(frame)
    assert np.isnan(enriched.loc[3, "heart_rate_last"])
    assert np.isnan(enriched.loc[3, "heart_rate_mean3"])
    assert enriched.loc[4, "heart_rate_mean10"] == 120.0


def test_keeps_the_original_row_order():
    frame = pd.concat([stream("B", [90.0, 91.0]), stream("A", [70.0, 71.0])], ignore_index=True)
    enriched = add_history(frame)
    assert list(enriched.index) == list(frame.index)
    assert list(enriched["patient_id"]) == ["B", "B", "A", "A"]


def test_latest_features_match_the_batch_result():
    frame = stream("A", [70.0, 75.0, np.nan, 90.0, 95.0, 101.0])
    batch = add_history(frame).iloc[[-1]][ALL_FEATURES].reset_index(drop=True)
    live = latest_features(frame).reset_index(drop=True)
    pd.testing.assert_frame_equal(batch, live)
