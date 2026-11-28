import numpy as np
import pandas as pd
import pytest

from src.news2 import (PULSE_BANDS, SPO2_SCALE_1_BANDS, SYSTOLIC_BANDS, TEMPERATURE_BANDS, band_score,
                       clinical_risk, news2_status, partial_news2)


@pytest.mark.parametrize("value, expected", [(40, 3), (41, 1), (50, 1), (51, 0), (90, 0), (91, 1), (110, 1),
                                             (111, 2), (130, 2), (131, 3)])
def test_pulse_bands(value, expected):
    assert band_score([value], PULSE_BANDS, 0)[0] == expected


@pytest.mark.parametrize("value, expected", [(91, 3), (92, 2), (93, 2), (94, 1), (95, 1), (96, 0), (100, 0)])
def test_spo2_scale_1_bands(value, expected):
    assert band_score([value], SPO2_SCALE_1_BANDS, 0)[0] == expected


@pytest.mark.parametrize("value, expected", [(90, 3), (91, 2), (100, 2), (101, 1), (110, 1), (111, 0), (219, 0),
                                             (220, 3)])
def test_systolic_bands(value, expected):
    assert band_score([value], SYSTOLIC_BANDS, 0)[0] == expected


@pytest.mark.parametrize("value, expected", [(35.0, 3), (35.1, 1), (36.0, 1), (36.1, 0), (38.0, 0), (38.1, 1),
                                             (39.0, 1), (39.1, 2)])
def test_temperature_bands(value, expected):
    assert band_score([value], TEMPERATURE_BANDS, 1)[0] == expected


def test_a_missing_value_scores_nothing():
    assert band_score([np.nan], PULSE_BANDS, 0)[0] == 0


def frame(**values):
    base = {"heart_rate": 72, "spo2": 97, "systolic_bp": 120, "temperature": 36.8}
    base.update(values)
    return pd.DataFrame([base])


def test_a_single_red_score_is_low_medium_and_critical():
    red = frame(spo2=91)
    assert partial_news2(red)["news2_total"].iloc[0] == 3
    assert clinical_risk(red).iloc[0] == "Low-medium"
    assert news2_status(red).iloc[0] == "Critical"


def test_aggregate_thresholds():
    assert clinical_risk(frame()).iloc[0] == "Low"
    assert news2_status(frame()).iloc[0] == "Normal"
    assert news2_status(frame(heart_rate=95)).iloc[0] == "Warning"
    medium = frame(heart_rate=115, spo2=93, temperature=38.5)
    assert partial_news2(medium)["news2_total"].iloc[0] == 5
    assert clinical_risk(medium).iloc[0] == "Medium"
    high = frame(heart_rate=115, spo2=93, systolic_bp=105, temperature=39.5)
    assert clinical_risk(high).iloc[0] == "High"
