import numpy as np

from src import rules

RED_FLAG_SCORERS = {"spo2": rules.spo2_points, "systolic_bp": rules.systolic_points, "glucose": rules.glucose_points}
RED_FLAG_POINTS = 3


def decide(probabilities, classes, critical_threshold=0.5):
    classes = np.asarray(classes)
    probabilities = np.asarray(probabilities, dtype=float)
    critical = int(np.flatnonzero(classes == "Critical")[0])
    best = classes[probabilities.argmax(axis=1)]
    demoted = np.where(best == "Critical", "Warning", best)
    return np.where(probabilities[:, critical] >= critical_threshold, "Critical", demoted)


def red_flags(frame):
    flags = np.zeros(len(frame), dtype=bool)
    for column, scorer in RED_FLAG_SCORERS.items():
        flags |= scorer(frame[column]) >= RED_FLAG_POINTS
    return flags


def apply_red_flags(statuses, flags):
    return np.where(np.asarray(flags, dtype=bool), "Critical", np.asarray(statuses))
