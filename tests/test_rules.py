from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.rules import classify, frame_points, points, status_from_points

DEMO = Path(__file__).resolve().parents[1] / "data" / "demo_vitals.csv"


def reading(**values):
    base = {"heart_rate": 72, "spo2": 97, "systolic_bp": 120, "temperature": 36.8, "glucose": np.nan}
    base.update(values)
    return pd.DataFrame([base])


@pytest.mark.parametrize("values, expected", [
    ({}, "Normal"),
    ({"heart_rate": 101}, "Warning"),
    ({"heart_rate": 121}, "Warning"),
    ({"spo2": 93}, "Warning"),
    ({"spo2": 90}, "Critical"),
    ({"systolic_bp": 89}, "Critical"),
    ({"systolic_bp": 201}, "Critical"),
    ({"temperature": 39.1}, "Warning"),
    ({"heart_rate": 121, "temperature": 38.1}, "Critical"),
    ({"glucose": 301}, "Critical"),
    ({"glucose": 221}, "Warning"),
])
def test_points_rule_from_the_notebook(values, expected):
    assert classify(reading(**values)).iloc[0] == expected


def test_values_exactly_on_a_limit_do_not_score():
    on_limits = reading(heart_rate=100, spo2=94, systolic_bp=170, temperature=38.0, glucose=220)
    assert frame_points(on_limits)[0] == 0


def test_a_missing_value_scores_no_points():
    gone = reading(heart_rate=np.nan, spo2=np.nan, systolic_bp=np.nan, temperature=np.nan)
    assert classify(gone).iloc[0] == "Normal"


def test_status_thresholds():
    assert list(status_from_points([0, 1, 2, 3, 7])) == ["Normal", "Warning", "Warning", "Critical", "Critical"]


def test_matches_the_course_notebook_labels():
    demo = pd.read_csv(DEMO)
    complete = demo.dropna(subset=["heart_rate", "spo2", "systolic_bp", "temperature"])
    agreement = (classify(complete) == complete["status"]).mean()
    assert agreement > 0.97


def test_points_accepts_plain_lists():
    total = points([130], [89], [85], [39.5], [np.nan])
    assert total[0] == 2 + 3 + 3 + 2
