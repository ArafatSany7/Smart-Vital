import numpy as np
import pandas as pd

from src.cleaning import check_range, is_plausible


def test_keeps_a_plausible_reading():
    frame = pd.DataFrame([{"heart_rate": 72, "spo2": 97, "systolic_bp": 120, "diastolic_bp": 78,
                           "temperature": 36.8, "glucose": 140}])
    cleaned, rejected = check_range(frame)
    pd.testing.assert_frame_equal(cleaned, frame.astype(float), check_dtype=False)
    assert not rejected.any(axis=None)


def test_blanks_impossible_values_instead_of_scoring_them():
    frame = pd.DataFrame([{"heart_rate": 300, "spo2": 127, "systolic_bp": 120, "diastolic_bp": 78,
                           "temperature": 50.0, "glucose": 0}])
    cleaned, rejected = check_range(frame)
    assert cleaned[["heart_rate", "spo2", "temperature", "glucose"]].isna().all(axis=None)
    assert rejected.loc[0, ["heart_rate", "spo2", "temperature", "glucose"]].all()
    assert cleaned.loc[0, "systolic_bp"] == 120


def test_drops_diastolic_when_systolic_was_an_artefact():
    frame = pd.DataFrame([{"heart_rate": 72, "spo2": 97, "systolic_bp": 320, "diastolic_bp": 80,
                           "temperature": 36.8, "glucose": np.nan}])
    cleaned, _ = check_range(frame)
    assert np.isnan(cleaned.loc[0, "systolic_bp"]) and np.isnan(cleaned.loc[0, "diastolic_bp"])


def test_leaves_genuinely_low_but_possible_values_to_the_rule():
    frame = pd.DataFrame([{"heart_rate": 38, "spo2": 82, "systolic_bp": 72, "diastolic_bp": 40,
                           "temperature": 34.9, "glucose": 45}])
    cleaned, rejected = check_range(frame)
    assert not rejected.any(axis=None)
    assert cleaned.notna().all(axis=None)


def test_is_plausible():
    assert is_plausible("spo2", 99)
    assert not is_plausible("spo2", 101)
    assert not is_plausible("heart_rate", None)
