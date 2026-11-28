import json

import numpy as np

LIMIT_ORDER = ["severe_low", "mild_low", "mild_high", "severe_high"]

DEFAULT_LIMITS = {
    "heart_rate": {"severe_low": 50, "mild_high": 100, "severe_high": 120},
    "spo2": {"severe_low": 91, "mild_low": 94},
    "systolic_bp": {"severe_low": 90, "mild_low": 100, "mild_high": 170, "severe_high": 200},
    "temperature": {"severe_low": 35.5, "mild_high": 38, "severe_high": 39},
    "glucose": {"severe_low": 70, "mild_high": 220, "severe_high": 300},
}

ALLOWED_RANGE = {
    "heart_rate": (20, 200),
    "spo2": (70, 100),
    "systolic_bp": (60, 240),
    "temperature": (33, 42),
    "glucose": (30, 450),
}


def anchors(limits):
    return [float(limits[key]) for key in LIMIT_ORDER if key in limits]


def validate(custom):
    if not isinstance(custom, dict):
        raise ValueError("thresholds must be an object of vitals")
    for vital, limits in custom.items():
        if vital not in DEFAULT_LIMITS:
            raise ValueError(f"unknown vital: {vital}")
        if set(limits) != set(DEFAULT_LIMITS[vital]):
            raise ValueError(f"{vital} needs exactly these limits: {', '.join(k for k in LIMIT_ORDER if k in DEFAULT_LIMITS[vital])}")
        values = anchors(limits)
        low, high = ALLOWED_RANGE[vital]
        if not all(np.isfinite(v) and low <= v <= high for v in values):
            raise ValueError(f"{vital} limits must be between {low} and {high}")
        if any(b <= a for a, b in zip(values, values[1:])):
            raise ValueError(f"{vital} limits must increase from severe low to severe high")


def effective(custom):
    merged = {vital: dict(limits) for vital, limits in DEFAULT_LIMITS.items()}
    for vital, limits in (custom or {}).items():
        merged[vital] = {key: float(value) for key, value in limits.items()}
    return merged


def changed(custom):
    return [vital for vital, limits in (custom or {}).items()
            if anchors(limits) != anchors(DEFAULT_LIMITS[vital])]


def to_default_scale(values, own, default):
    x = np.asarray(values, dtype=float)
    src, dst = np.asarray(own, dtype=float), np.asarray(default, dtype=float)
    inside = np.interp(x, src, dst)
    mapped = np.where(x < src[0], dst[0] + (x - src[0]), np.where(x > src[-1], dst[-1] + (x - src[-1]), inside))
    return np.where(np.isnan(x), np.nan, mapped)


def apply(frame, custom):
    mapped = frame.copy()
    for vital in changed(custom):
        own = anchors(custom[vital])
        default = anchors(DEFAULT_LIMITS[vital])
        mapped[vital] = to_default_scale(mapped[vital].to_numpy(dtype=float), own, default)
    return mapped


def load(text):
    return json.loads(text) if text else {}
