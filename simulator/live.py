import numpy as np

from simulator.cohort import baselines
from simulator.vitals import GLUCOSE_SHIFTS, HEART_SHIFTS, LIVE, SYSTOLIC_SHIFTS, envelope

ROUND_TO_TENTHS = {"spo2", "temperature"}


class PatientStream:
    def __init__(self, patient, rng, scenario=LIVE):
        conditions = [c.lower() for c in patient["conditions"]]
        if patient["diabetic"] and "type 2 diabetes" not in conditions:
            conditions.append("type 2 diabetes")
        self.patient_id = patient["id"]
        self.rng = rng
        self.scenario = scenario
        self.profile = baselines(patient["id"], conditions, patient["risk_level"], rng)
        self.drift = {name: rng.normal(0, sd) for name, sd in scenario.variability.items()}
        self.episode = None

    def start_episode(self, duration=None, severe=False):
        s, rng = self.scenario, self.rng
        duration = duration or int(rng.integers(s.episode_minutes[0], s.episode_minutes[1] + 1))
        mild = not severe and rng.random() < s.mild_share
        self.episode = {"position": 0, "duration": duration, "peak": rng.uniform(*(s.mild_peak if mild else s.peak)),
                        "heart": float(rng.choice(HEART_SHIFTS)), "systolic": float(rng.choice(SYSTOLIC_SHIFTS)),
                        "glucose": float(rng.choice(GLUCOSE_SHIFTS)), "spo2": rng.uniform(2, 7),
                        "temperature": rng.uniform(0, 2.2)}

    def severity(self):
        if self.episode is None:
            return 0.0
        e = self.episode
        return e["peak"] * envelope(e["position"], e["duration"], self.scenario)

    def step(self):
        s, rng = self.scenario, self.rng
        for name, sd in s.variability.items():
            self.drift[name] = s.persistence * self.drift[name] + rng.normal(0, sd * np.sqrt(1 - s.persistence ** 2))
        if self.episode is None and rng.random() < s.episode_rate[self.profile.risk_level - 1]:
            self.start_episode()
        k, effect = self.severity(), self.episode or {}
        if self.episode is not None:
            self.episode["position"] += 1
            if self.episode["position"] >= self.episode["duration"]:
                self.episode = None
        p, d = self.profile, self.drift
        systolic = p.systolic_bp + d["systolic_bp"] + k * effect.get("systolic", 0)
        true = {"heart_rate": p.heart_rate + d["heart_rate"] + k * effect.get("heart", 0),
                "spo2": min(100.0, p.spo2 + d["spo2"] - k * effect.get("spo2", 0)),
                "systolic_bp": systolic,
                "diastolic_bp": 0.55 * systolic + 12 + d["diastolic_bp"],
                "temperature": p.temperature + d["temperature"] + k * effect.get("temperature", 0),
                "glucose": p.glucose + d["glucose"] + k * effect.get("glucose", 0) if p.diabetic else None}
        return self.measure(true), k

    def measure(self, true):
        s, rng = self.scenario, self.rng
        observed = {}
        for name, value in true.items():
            if value is None:
                observed[name] = None
                continue
            noisy = value + rng.normal(0, s.sensor_noise[name])
            if name == "spo2":
                noisy = min(100.0, noisy)
            observed[name] = round(float(noisy), 1) if name in ROUND_TO_TENTHS else float(round(noisy))
        for name in ["heart_rate", "spo2", "temperature", "glucose"]:
            if observed[name] is not None and rng.random() < s.dropout_rate:
                observed[name] = None
        if rng.random() < s.dropout_rate:
            observed["systolic_bp"] = observed["diastolic_bp"] = None
        return observed
