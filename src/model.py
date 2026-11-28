import numpy as np


def decide(probabilities, classes, critical_threshold=0.5):
    classes = np.asarray(classes)
    probabilities = np.asarray(probabilities, dtype=float)
    critical = int(np.flatnonzero(classes == "Critical")[0])
    best = classes[probabilities.argmax(axis=1)]
    demoted = np.where(best == "Critical", "Warning", best)
    return np.where(probabilities[:, critical] >= critical_threshold, "Critical", demoted)
