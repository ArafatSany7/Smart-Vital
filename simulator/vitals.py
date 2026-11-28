from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from src.rules import LABELS, points, status_from_points

HEART_SHIFTS = (-22, 38)
SYSTOLIC_SHIFTS = (-35, 55)
GLUCOSE_SHIFTS = (-60, 150)
TIME_FORMAT = "%Y-%m-%dT%H:%M:%S"
VITAL_COLUMNS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]


@dataclass(frozen=True)
class Scenario:
    episode_rate: tuple = (0.007, 0.014, 0.024)
    episode_minutes: tuple = (20, 60)
    mild_share: float = 0.5
    mild_peak: tuple = (0.4, 0.9)
    peak: tuple = (0.9, 1.5)
    ramp_share: float = 0.4
    ease_share: float = 0.3
    variability: dict = field(default_factory=lambda: {
        "heart_rate": 4.0, "spo2": 0.6, "systolic_bp": 6.0, "diastolic_bp": 3.0,
        "temperature": 0.12, "glucose": 10.0})
    persistence: float = 0.9
    sensor_noise: dict = field(default_factory=lambda: {
        "heart_rate": 2.5, "spo2": 0.8, "systolic_bp": 5.0, "diastolic_bp": 4.0,
        "temperature": 0.1, "glucose": 8.0})
    dropout_rate: float = 0.02
    label_noise: float = 0.02


TRAINING = Scenario()
LIVE = Scenario(episode_rate=(0.0003, 0.0007, 0.0015))


def drift(n, sd, persistence, rng):
    values = np.empty(n)
    values[0] = rng.normal(0, sd)
    steps = rng.normal(0, sd * np.sqrt(1 - persistence ** 2), n)
    for i in range(1, n):
        values[i] = persistence * values[i - 1] + steps[i]
    return values


def envelope(position, duration, scenario):
    rise = (position + 1) / max(1.0, scenario.ramp_share * duration)
    fall = (duration - position) / max(1.0, scenario.ease_share * duration)
    return min(1.0, rise, fall)


def episodes(profile, minutes, rng, scenario):
    track = {name: np.zeros(minutes) for name in ["severity", "heart", "systolic", "glucose", "spo2", "temperature"]}
    rate = scenario.episode_rate[profile.risk_level - 1]
    t = 0
    while t < minutes:
        if rng.random() >= rate:
            t += 1
            continue
        duration = int(rng.integers(scenario.episode_minutes[0], scenario.episode_minutes[1] + 1))
        peak = rng.uniform(*(scenario.mild_peak if rng.random() < scenario.mild_share else scenario.peak))
        heart, systolic, glucose = rng.choice(HEART_SHIFTS), rng.choice(SYSTOLIC_SHIFTS), rng.choice(GLUCOSE_SHIFTS)
        spo2_drop, temperature_rise = rng.uniform(2, 7), rng.uniform(0, 2.2)
        for position in range(duration):
            if t + position >= minutes:
                break
            k = peak * envelope(position, duration, scenario)
            i = t + position
            track["severity"][i] = k
            track["heart"][i] = k * heart
            track["systolic"][i] = k * systolic
            track["glucose"][i] = k * glucose
            track["spo2"][i] = k * spo2_drop
            track["temperature"][i] = k * temperature_rise
        t += duration
    return track


def true_vitals(profile, minutes, rng, scenario):
    effect = episodes(profile, minutes, rng, scenario)
    vary = {name: drift(minutes, sd, scenario.persistence, rng) for name, sd in scenario.variability.items()}
    systolic = profile.systolic_bp + vary["systolic_bp"] + effect["systolic"]
    vitals = {
        "heart_rate": profile.heart_rate + vary["heart_rate"] + effect["heart"],
        "spo2": np.minimum(100, profile.spo2 + vary["spo2"] - effect["spo2"]),
        "systolic_bp": systolic,
        "diastolic_bp": 0.55 * systolic + 12 + vary["diastolic_bp"],
        "temperature": profile.temperature + vary["temperature"] + effect["temperature"],
        "glucose": (profile.glucose + vary["glucose"] + effect["glucose"]) if profile.diabetic
        else np.full(minutes, np.nan),
    }
    return pd.DataFrame(vitals), effect["severity"]


def label(truth, rng, scenario):
    clean = status_from_points(points(truth["heart_rate"], truth["spo2"], truth["systolic_bp"],
                                      truth["temperature"], truth["glucose"]))
    flipped = rng.random(len(truth)) < scenario.label_noise
    noisy = np.where(flipped, rng.choice(LABELS, len(truth)), clean)
    return clean, noisy, flipped


def measure(truth, rng, scenario):
    observed = truth.copy()
    for column, sd in scenario.sensor_noise.items():
        observed[column] = truth[column] + rng.normal(0, sd, len(truth))
    observed["spo2"] = np.minimum(100, observed["spo2"])
    for column in ["heart_rate", "systolic_bp", "diastolic_bp", "glucose"]:
        observed[column] = observed[column].round(0)
    for column in ["spo2", "temperature"]:
        observed[column] = observed[column].round(1)
    for column in ["heart_rate", "spo2", "temperature", "glucose"]:
        observed.loc[rng.random(len(observed)) < scenario.dropout_rate, column] = np.nan
    cuff = rng.random(len(observed)) < scenario.dropout_rate
    observed.loc[cuff, ["systolic_bp", "diastolic_bp"]] = np.nan
    return observed


def simulate_patient(profile, minutes, rng, scenario=TRAINING, start="2026-11-02T08:00:00"):
    truth, severity = true_vitals(profile, minutes, rng, scenario)
    clean, noisy, flipped = label(truth, rng, scenario)
    observed = measure(truth, rng, scenario)
    times = pd.date_range(start, periods=minutes, freq="min").strftime(TIME_FORMAT)
    readings = pd.DataFrame({"patient_id": profile.patient_id, "reading_time": times,
                             "risk_level": profile.risk_level, "diabetic": profile.diabetic})
    readings = pd.concat([readings, observed[VITAL_COLUMNS]], axis=1)
    readings["status"] = noisy
    hidden = pd.DataFrame({"patient_id": profile.patient_id, "reading_time": times,
                           "severity": np.round(severity, 3), "clean_status": clean, "label_flipped": flipped})
    return readings, hidden
