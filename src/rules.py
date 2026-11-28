import numpy as np
import pandas as pd

LABELS = ["Normal", "Warning", "Critical"]
SCORED_VITALS = ["heart_rate", "spo2", "systolic_bp", "temperature", "glucose"]
CRITICAL_POINTS = 3
WARNING_POINTS = 1


def _values(values):
    return np.asarray(values, dtype=float)


def heart_rate_points(values):
    hr = _values(values)
    return np.where((hr < 50) | (hr > 120), 2, np.where(hr > 100, 1, 0))


def spo2_points(values):
    spo2 = _values(values)
    return np.where(spo2 < 91, 3, np.where(spo2 < 94, 1, 0))


def systolic_points(values):
    sys = _values(values)
    return np.where((sys < 90) | (sys > 200), 3, np.where((sys < 100) | (sys > 170), 1, 0))


def temperature_points(values):
    temp = _values(values)
    return np.where((temp > 39) | (temp < 35.5), 2, np.where(temp > 38, 1, 0))


def glucose_points(values):
    glucose = _values(values)
    return np.where((glucose < 70) | (glucose > 300), 3, np.where(glucose > 220, 1, 0))


def points(heart_rate, spo2, systolic_bp, temperature, glucose):
    return (heart_rate_points(heart_rate) + spo2_points(spo2) + systolic_points(systolic_bp)
            + temperature_points(temperature) + glucose_points(glucose))


def status_from_points(total):
    total = np.asarray(total)
    return np.where(total >= CRITICAL_POINTS, "Critical", np.where(total >= WARNING_POINTS, "Warning", "Normal"))


def frame_points(frame):
    return points(frame["heart_rate"], frame["spo2"], frame["systolic_bp"], frame["temperature"], frame["glucose"])


def classify(frame):
    return pd.Series(status_from_points(frame_points(frame)), index=frame.index, name="rule_status")
