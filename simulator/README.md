# simulator/ (R1, R2, R9)

Our IoT-style sensor feed, simulated in software (the brief allows this). No real patient data is used.

| File | What it does |
|---|---|
| `cohort.py` | Creates patients with chronic conditions (hypertension, type 2 diabetes, cardiac arrhythmia, COPD, heart failure), age and hospital admissions, and derives each patient's **risk group** from them (R1). Each patient gets personal baselines for every vital sign |
| `vitals.py` | Simulates one reading a minute per patient: slow natural drift, **deterioration episodes** that build up, hold and ease off (more often for higher-risk patients), the label from the points rule on the patient's true state (2% of labels flipped), and the wearable's measurement noise, rounding and **dropouts**. `TRAINING` is the setting used for the dataset; `LIVE` is a calmer setting for the live feed |
| `faults.py` | The problems requirement 9 asks us to handle: **impossible values**, **duplicate messages**, **late messages** and **stalled feeds** |
| `dataset.py` | Builds the training dataset: `python -m simulator.dataset` (options: `--patients`, `--minutes`, `--seed`, `--out`) |

The rules shared with the rest of the system (points rule, cleaning, history features) live in `src/`. How the data is made, and its limits: `data/DATA_CARD.md`. Tests: `tests/test_simulator.py`, `tests/test_faults.py`.

Next (Phase C): a publisher that streams the live feed for the dashboard's 60 patients over MQTT, with the faults switched on.
