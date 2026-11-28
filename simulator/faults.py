import numpy as np
import pandas as pd

IMPOSSIBLE = {
    "heart_rate": (0, 300),
    "spo2": (0, 127),
    "systolic_bp": (0, 320),
    "temperature": (20.0, 50.0),
    "glucose": (0, 900),
}


def inject_artefacts(frame, rng, rate):
    corrupted = frame.copy()
    hit = np.flatnonzero(rng.random(len(frame)) < rate)
    columns = list(IMPOSSIBLE)
    for row in hit:
        column = columns[int(rng.integers(len(columns)))]
        if pd.isna(corrupted.iloc[row][column]):
            continue
        corrupted.iloc[row, corrupted.columns.get_loc(column)] = IMPOSSIBLE[column][int(rng.integers(2))]
    return corrupted


def to_messages(readings):
    messages = readings.copy()
    messages["message_id"] = messages["patient_id"] + "@" + messages["reading_time"]
    messages["sent_at"] = messages["reading_time"]
    return messages


def add_duplicates(messages, rng, rate):
    copies = messages[rng.random(len(messages)) < rate]
    return pd.concat([messages, copies]).sort_index(kind="stable").reset_index(drop=True)


def add_delays(messages, rng, rate, max_minutes):
    delayed = messages.copy()
    late = rng.random(len(delayed)) < rate
    minutes = rng.integers(1, max_minutes + 1, len(delayed))
    sent = pd.to_datetime(delayed["sent_at"])
    delayed["sent_at"] = sent.where(~late, sent + pd.to_timedelta(minutes, unit="min")).dt.strftime("%Y-%m-%dT%H:%M:%S")
    return delayed


def add_stalls(messages, rng, rate, minutes):
    keep = np.ones(len(messages), dtype=bool)
    for _, rows in messages.groupby("patient_id").indices.items():
        position = 0
        while position < len(rows):
            if rng.random() < rate:
                keep[rows[position:position + minutes]] = False
                position += minutes
            else:
                position += 1
    return messages[keep].reset_index(drop=True)


def delivery_order(messages):
    return messages.sort_values(["sent_at", "patient_id"], kind="stable").reset_index(drop=True)
