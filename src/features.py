import pandas as pd

CURRENT_FEATURES = ["risk_level", "diabetic", "heart_rate", "spo2", "systolic_bp", "diastolic_bp",
                    "temperature", "glucose"]
HISTORY_VITALS = ["heart_rate", "spo2", "systolic_bp", "temperature", "glucose"]
ALWAYS_MEASURED = ["heart_rate", "spo2", "systolic_bp", "temperature"]
SHORT_WINDOW = 3
LONG_WINDOW = 10
CARRY_LIMIT = 3


def history_feature_names(vitals=HISTORY_VITALS):
    names = []
    for vital in vitals:
        names += [f"{vital}_last", f"{vital}_mean{SHORT_WINDOW}", f"{vital}_mean{LONG_WINDOW}", f"{vital}_trend"]
    return names + ["missing_now"]


HISTORY_FEATURES = history_feature_names()
ALL_FEATURES = CURRENT_FEATURES + HISTORY_FEATURES


def _rolling_mean(series, window):
    return series.rolling(window, min_periods=1).mean()


def add_history(frame, patient="patient_id", time="reading_time"):
    ordered = frame.sort_values([patient, time], kind="stable").copy()
    groups = ordered.groupby(patient, sort=False)
    for vital in HISTORY_VITALS:
        values = groups[vital]
        short = values.transform(_rolling_mean, SHORT_WINDOW)
        long = values.transform(_rolling_mean, LONG_WINDOW)
        ordered[f"{vital}_last"] = values.ffill(limit=CARRY_LIMIT)
        ordered[f"{vital}_mean{SHORT_WINDOW}"] = short
        ordered[f"{vital}_mean{LONG_WINDOW}"] = long
        ordered[f"{vital}_trend"] = short - long
    missing = ordered[ALWAYS_MEASURED].isna().sum(axis=1)
    missing += (ordered["diabetic"].eq(1) & ordered["glucose"].isna()).astype(int)
    ordered["missing_now"] = missing
    return ordered.loc[frame.index]


def latest_features(history, patient="patient_id", time="reading_time"):
    enriched = add_history(history, patient=patient, time=time)
    last = enriched.sort_values(time, kind="stable").iloc[[-1]]
    return last[ALL_FEATURES]
