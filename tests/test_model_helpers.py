import numpy as np

from src.alerting import alert_intervals, runs
from src.model import decide

CLASSES = ["Critical", "Normal", "Warning"]


def test_decide_follows_the_most_likely_label_by_default():
    proba = np.array([[0.1, 0.8, 0.1], [0.2, 0.2, 0.6], [0.7, 0.2, 0.1]])
    assert list(decide(proba, CLASSES)) == ["Normal", "Warning", "Critical"]


def test_a_lower_threshold_raises_critical_sooner():
    proba = np.array([[0.25, 0.5, 0.25]])
    assert decide(proba, CLASSES, 0.5)[0] == "Normal"
    assert decide(proba, CLASSES, 0.2)[0] == "Critical"


def test_a_most_likely_critical_under_the_threshold_becomes_warning():
    proba = np.array([[0.45, 0.3, 0.25]])
    assert decide(proba, CLASSES, 0.5)[0] == "Warning"


def test_one_alert_per_episode_until_three_normal_readings():
    statuses = ["Normal", "Critical", "Critical", "Warning", "Normal", "Normal", "Normal", "Critical"]
    assert alert_intervals(statuses) == [(1, 6), (7, 7)]


def test_a_warning_restarts_the_recovery_count():
    statuses = ["Critical", "Normal", "Normal", "Warning", "Normal", "Normal", "Normal"]
    assert alert_intervals(statuses) == [(0, 6)]


def test_a_dropout_never_counts_as_recovery():
    statuses = ["Critical", "Normal", "Normal", "Normal", "Normal"]
    assert alert_intervals(statuses, missing={1, 2}) == [(0, 4)]


def test_confirming_needs_consecutive_critical_readings():
    statuses = ["Critical", "Normal", "Critical", "Critical", "Normal", "Normal", "Normal"]
    assert alert_intervals(statuses, confirm=2) == [(3, 6)]


def test_runs_merge_short_gaps():
    flags = [False, True, True, False, True, False, False, False, True]
    assert runs(flags, merge_gap=1) == [(1, 4), (8, 8)]
    assert runs(flags, merge_gap=0) == [(1, 2), (4, 4), (8, 8)]
