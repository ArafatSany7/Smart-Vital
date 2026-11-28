import numpy as np
import pandas as pd

VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]

PLAUSIBLE_RANGE = {
    "heart_rate": (20, 250),
    "spo2": (50, 100),
    "systolic_bp": (50, 260),
    "diastolic_bp": (20, 160),
    "temperature": (30.0, 43.0),
    "glucose": (20, 600),
}


def check_range(frame, ranges=PLAUSIBLE_RANGE):
    cleaned = frame.copy()
    rejected = pd.DataFrame(False, index=frame.index, columns=[c for c in ranges if c in frame.columns])
    for column in rejected.columns:
        low, high = ranges[column]
        values = pd.to_numeric(cleaned[column], errors="coerce")
        bad = values.notna() & ((values < low) | (values > high))
        cleaned[column] = values.mask(bad)
        rejected[column] = bad
    if {"systolic_bp", "diastolic_bp"} <= set(rejected.columns):
        follow = rejected["systolic_bp"] & cleaned["diastolic_bp"].notna()
        cleaned.loc[follow, "diastolic_bp"] = np.nan
    return cleaned, rejected


def is_plausible(column, value):
    if value is None or pd.isna(value):
        return False
    low, high = PLAUSIBLE_RANGE[column]
    return low <= float(value) <= high
