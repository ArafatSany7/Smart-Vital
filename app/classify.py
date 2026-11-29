import json

import joblib
import numpy as np
import pandas as pd

from app import thresholds
from src import rules
from src.features import add_history
from src.model import apply_red_flags, decide, red_flags

SCORERS = {
    "heart_rate": rules.heart_rate_points,
    "spo2": rules.spo2_points,
    "systolic_bp": rules.systolic_points,
    "temperature": rules.temperature_points,
    "glucose": rules.glucose_points,
}
SEVERE_POINTS = {"heart_rate": 2, "spo2": 3, "systolic_bp": 3, "temperature": 2, "glucose": 3}


class Classifier:
    def __init__(self, model_path):
        self.model = None
        self.features = []
        self.critical_threshold = 0.5
        info_path = model_path.with_suffix(".json")
        if model_path.exists() and info_path.exists():
            info = json.loads(info_path.read_text())
            self.model = joblib.load(model_path)
            self.features = info["features"]
            self.critical_threshold = float(info["critical_threshold"])

    @property
    def ready(self):
        return self.model is not None

    def explain(self, mapped, original, custom):
        limits = thresholds.effective(custom)
        found = []
        for vital, scorer in SCORERS.items():
            value = mapped[vital]
            points = int(scorer([value])[0]) if pd.notna(value) else 0
            if points:
                low = max(v for k, v in limits[vital].items() if k.endswith("_low")) if any(
                    k.endswith("_low") for k in limits[vital]) else None
                direction = "low" if low is not None and original[vital] < low else "high"
                found.append({"vital": vital, "value": float(original[vital]), "points": points,
                              "severe": points >= SEVERE_POINTS[vital], "direction": direction})
        return found

    def classify(self, history, custom=None):
        frame = history.reset_index(drop=True)
        mapped = thresholds.apply(frame, custom or {})
        current, original = mapped.iloc[-1], frame.iloc[-1]
        scores = self.explain(current, original, custom or {})
        points = sum(item["points"] for item in scores)
        rule_status = str(rules.status_from_points(points))
        if self.model is None:
            return {"status": rule_status, "method": "rule", "probabilities": None, "points": points,
                    "scores": scores}
        features = add_history(mapped).iloc[[-1]][self.features]
        proba = self.model.predict_proba(features)
        flagged = bool(red_flags(mapped.iloc[[-1]])[0])
        decided = decide(proba, self.model.classes_, self.critical_threshold)
        status = str(apply_red_flags(decided, [flagged])[0])
        method = "red_flag" if status != str(decided[0]) else "model"
        probabilities = {str(label): round(float(p), 4) for label, p in zip(self.model.classes_, proba[0])}
        return {"status": status, "method": method, "probabilities": probabilities, "points": points,
                "scores": scores, "red_flag": flagged}


def as_frame(rows, risk_level, diabetic, patient_id):
    frame = pd.DataFrame(rows, columns=["reading_time", "heart_rate", "spo2", "systolic_bp", "diastolic_bp",
                                        "temperature", "glucose"])
    for column in frame.columns[1:]:
        frame[column] = pd.to_numeric(frame[column], errors="coerce").astype(float)
    frame.insert(0, "patient_id", patient_id)
    frame["risk_level"] = risk_level
    frame["diabetic"] = int(diabetic)
    if not diabetic:
        frame["glucose"] = np.nan
    return frame
