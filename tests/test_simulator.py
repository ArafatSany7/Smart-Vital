import numpy as np
import pandas as pd
import pytest

from simulator.cohort import make_cohort, risk_level_from_score, risk_score
from simulator.dataset import build
from src.cleaning import PLAUSIBLE_RANGE


@pytest.fixture(scope="module")
def data():
    return build(patients=60, minutes=120, seed=7)


def test_is_repeatable_with_the_same_seed(data):
    _, again, _ = build(patients=60, minutes=120, seed=7)
    pd.testing.assert_frame_equal(data[1], again)


def test_every_patient_has_a_chronic_condition_and_a_risk_group(data):
    cohort = data[0]
    assert cohort["conditions"].str.len().gt(0).all()
    assert set(cohort["risk_group"]) == {"Low", "Medium", "High"}


def test_risk_group_follows_conditions_and_history():
    assert risk_level_from_score(risk_score(["hypertension"], 0, 50)) == 1
    assert risk_level_from_score(risk_score(["heart failure", "COPD"], 0, 60)) == 2
    assert risk_level_from_score(risk_score(["heart failure", "cardiac arrhythmia"], 1, 80)) == 3


def test_glucose_only_for_patients_with_diabetes(data):
    readings = data[1]
    assert readings.loc[readings["diabetic"] == 0, "glucose"].isna().all()
    assert readings.loc[readings["diabetic"] == 1, "glucose"].notna().mean() > 0.95


def test_one_reading_a_minute_per_patient(data):
    readings = data[1]
    times = pd.to_datetime(readings["reading_time"])
    steps = times.groupby(readings["patient_id"]).diff().dropna().unique()
    assert list(steps) == [pd.Timedelta(minutes=1)]


def test_never_stores_impossible_values(data):
    readings = data[1]
    for column, (low, high) in PLAUSIBLE_RANGE.items():
        values = readings[column].dropna()
        assert values.between(low, high).all(), column
    assert readings["spo2"].max() <= 100


def test_sensors_drop_out_about_two_percent_of_the_time(data):
    readings = data[1]
    for column in ["heart_rate", "spo2", "temperature"]:
        assert 0.01 < readings[column].isna().mean() < 0.035, column


def test_produces_all_three_statuses_with_normal_most_common(data):
    shares = data[1]["status"].value_counts(normalize=True)
    assert set(shares.index) == {"Normal", "Warning", "Critical"}
    assert shares.idxmax() == "Normal"


def test_higher_risk_patients_are_unwell_more_often():
    _, readings, _ = build(patients=150, minutes=180, seed=11)
    unwell = readings["status"].ne("Normal").groupby(readings["risk_level"]).mean()
    assert unwell[1] < unwell[2] < unwell[3]


def test_labels_come_from_the_true_state_with_a_little_noise(data):
    readings, truth = data[1], data[2]
    flipped = truth["label_flipped"].mean()
    assert 0.01 < flipped < 0.03
    agree = (readings["status"] == truth["clean_status"]).mean()
    assert agree > 0.97


def test_deterioration_builds_and_eases():
    truth = build(patients=80, minutes=180, seed=3)[2]
    severity = truth.loc[truth["patient_id"] == truth.loc[truth["severity"].idxmax(), "patient_id"], "severity"]
    values = severity.to_numpy()
    peak = int(np.argmax(values))
    start = int(np.flatnonzero(values[:peak] == 0)[-1]) + 1 if (values[:peak] == 0).any() else 0
    assert np.all(np.diff(values[start:peak + 1]) >= -1e-9)
