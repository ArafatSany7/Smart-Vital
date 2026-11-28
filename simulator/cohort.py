from dataclasses import dataclass

import numpy as np
import pandas as pd

CONDITIONS = [
    ("hypertension", 0.55, 1),
    ("type 2 diabetes", 0.35, 1),
    ("cardiac arrhythmia", 0.25, 2),
    ("COPD", 0.15, 2),
    ("heart failure", 0.12, 3),
]
RISK_GROUPS = {1: "Low", 2: "Medium", 3: "High"}
MEDIUM_FROM = 4
HIGH_FROM = 6


@dataclass(frozen=True)
class Profile:
    patient_id: str
    risk_level: int
    diabetic: int
    heart_rate: float
    spo2: float
    systolic_bp: float
    temperature: float
    glucose: float


def risk_score(conditions, admissions, age):
    weights = {name: weight for name, _, weight in CONDITIONS}
    return sum(weights[name] for name in conditions) + 2 * min(admissions, 2) + (1 if age >= 75 else 0)


def risk_level_from_score(score):
    if score >= HIGH_FROM:
        return 3
    if score >= MEDIUM_FROM:
        return 2
    return 1


def baselines(patient_id, conditions, risk_level, rng):
    diabetic = int("type 2 diabetes" in conditions)
    heart = rng.normal(72, 7) + (4 if "cardiac arrhythmia" in conditions else 0)
    systolic = rng.normal(118, 9) + 6 * risk_level + (8 if "hypertension" in conditions else 0)
    spo2 = min(99.5, rng.normal(97, 0.8) - (1.5 if "COPD" in conditions else 0))
    temperature = rng.normal(36.8, 0.15)
    glucose = float(np.clip(rng.normal(140, 20), 100, 190)) if diabetic else float("nan")
    return Profile(patient_id, risk_level, diabetic, heart, spo2, systolic, temperature, glucose)


def make_cohort(patients, rng, prefix="S"):
    rows, profiles = [], []
    width = max(3, len(str(patients)))
    for number in range(1, patients + 1):
        patient_id = f"{prefix}{number:0{width}d}"
        conditions = [name for name, chance, _ in CONDITIONS if rng.random() < chance] or ["hypertension"]
        age = int(rng.integers(40, 91))
        admissions = int(min(rng.poisson(0.5), 4))
        score = risk_score(conditions, admissions, age)
        level = risk_level_from_score(score)
        profile = baselines(patient_id, conditions, level, rng)
        profiles.append(profile)
        rows.append({"patient_id": patient_id, "age": age, "conditions": "; ".join(conditions),
                     "admissions_last_year": admissions, "risk_score": score, "risk_level": level,
                     "risk_group": RISK_GROUPS[level], "diabetic": profile.diabetic})
    return pd.DataFrame(rows), profiles
