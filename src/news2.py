import numpy as np
import pandas as pd

INF = float("inf")

PULSE_BANDS = [(-INF, 40, 3), (41, 50, 1), (91, 110, 1), (111, 130, 2), (131, INF, 3)]
SPO2_SCALE_1_BANDS = [(-INF, 91, 3), (92, 93, 2), (94, 95, 1)]
SYSTOLIC_BANDS = [(-INF, 90, 3), (91, 100, 2), (101, 110, 1), (220, INF, 3)]
TEMPERATURE_BANDS = [(-INF, 35.0, 3), (35.1, 36.0, 1), (38.1, 39.0, 1), (39.1, INF, 2)]

PARAMETERS = {
    "heart_rate": (PULSE_BANDS, 0),
    "spo2": (SPO2_SCALE_1_BANDS, 0),
    "systolic_bp": (SYSTOLIC_BANDS, 0),
    "temperature": (TEMPERATURE_BANDS, 1),
}


def band_score(values, bands, decimals):
    x = np.round(np.asarray(values, dtype=float), decimals)
    score = np.zeros(x.shape, dtype=int)
    for low, high, points in bands:
        score = np.where((x >= low) & (x <= high), points, score)
    return score


def partial_scores(frame):
    return pd.DataFrame({column: band_score(frame[column], bands, decimals)
                         for column, (bands, decimals) in PARAMETERS.items()}, index=frame.index)


def partial_news2(frame):
    scores = partial_scores(frame)
    return pd.DataFrame({"news2_total": scores.sum(axis=1), "news2_red": scores.eq(3).any(axis=1)}, index=frame.index)


def clinical_risk(frame):
    news = partial_news2(frame)
    total, red = news["news2_total"], news["news2_red"]
    risk = np.select([total >= 7, total >= 5, red], ["High", "Medium", "Low-medium"], default="Low")
    return pd.Series(risk, index=frame.index, name="news2_risk")


def news2_status(frame):
    news = partial_news2(frame)
    total, red = news["news2_total"], news["news2_red"]
    status = np.select([(total >= 5) | red, total >= 1], ["Critical", "Warning"], default="Normal")
    return pd.Series(status, index=frame.index, name="news2_status")
