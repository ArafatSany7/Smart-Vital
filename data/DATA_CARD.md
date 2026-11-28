# Data card

It becomes the *Data* part of the report. **No real patient data is used** at any stage (brief, requirement 7): every value below is produced by our own code.

| | |
|---|---|
| **Type** | Simulated by our own code: `simulator/` (Python). Regenerate with `python -m simulator.dataset` (seed 2026). The course's `demo_vitals.csv` was used only for practice and to check that our points rule matches the notebook's (`tests/test_rules.py`) |
| **Licence** and attribution | Our own synthetic data; no third-party dataset. The points rule comes from the course notebook `01_first_model` (`make_demo_data`); NEWS2 thresholds, used only for comparison, are from the Royal College of Physicians (2017) |
| **How readings are made** | One reading per patient per minute for 3 hours (180 readings), from 08:00 on 2 November 2026. Each patient has personal baselines (heart rate around 72 bpm, systolic pressure around 118 mmHg plus 6 per risk level, SpO2 around 97%, temperature around 36.8 °C, glucose around 140 mg/dL for patients with diabetes), adjusted by condition: higher heart rate with arrhythmia, higher pressure with hypertension, lower SpO2 with COPD. Vitals vary slowly from minute to minute (a persistent random drift) and change during **deterioration episodes**: 20 to 60 minutes long, building up over the first 40%, holding, then easing over the last 30%. In each episode every vital moves one way throughout (heart rate up 38 or down 22 per unit of severity, systolic up 55 or down 35, SpO2 down 2 to 7, temperature up 0 to 2.2, glucose up 150 or down 60, as in the notebook). Half the episodes are moderate (peak severity 0.4 to 0.9) and half severe (0.9 to 1.5). Higher-risk patients have episodes more often (0.7%, 1.4% and 2.4% chance per minute for Low, Medium and High risk). Diastolic pressure follows systolic as in the notebook |
| **How labels are made** (Normal / Warning / Critical) | The points rule from the course notebook, applied to the patient's **true** vitals before the wearable measures them: heart rate below 50 or above 120 scores 2, above 100 scores 1; SpO2 below 91 scores 3, below 94 scores 1; systolic below 90 or above 200 scores 3, below 100 or above 170 scores 1; temperature above 39 or below 35.5 scores 2, above 38 scores 1; glucose (patients with diabetes only) below 70 or above 300 scores 3, above 220 scores 1. Three points or more is Critical, one or two Warning, none Normal. Then 2% of labels are replaced at random, because real labels are never perfect (as in the notebook). The rule is loosely in the spirit of NEWS2 (Royal College of Physicians, 2017) but is **not** a clinical score: NEWS2 scores more bands and three parameters we do not measure (respiration rate, consciousness, supplemental oxygen) |
| **How the wearable measures them** | The stored reading is the true value plus sensor noise (standard deviation: heart rate 2.5 bpm, SpO2 0.8%, systolic 5 and diastolic 4 mmHg, temperature 0.1 °C, glucose 8 mg/dL), rounded as in the notebook (whole numbers; one decimal for SpO2 and temperature), with SpO2 never above 100%. So a model must work out the true state from imperfect readings |
| **Patients and risk groups** | 240 patients, `S001` to `S240`, aged 40 to 90. Each has at least one chronic condition: hypertension (55% chance), type 2 diabetes (35%), cardiac arrhythmia (25%), COPD (15%), heart failure (12%). **Risk group (R1)** comes from conditions and history: a score of 1 per hypertension or diabetes, 2 per arrhythmia or COPD, 3 for heart failure, 2 per hospital admission in the last year (counting up to 2) and 1 for age 75 or over; a score of 0–3 is Low, 4–5 Medium, 6 or more High. Result: 140 Low, 64 Medium, 36 High risk; 90 patients have diabetes |
| **Problems built in to test R9** | Sensor **dropouts**: each vital missing in about 2% of readings (blood pressure drops out as a pair, as a cuff would). **Impossible values**: about 0.4% of readings carry one physically impossible value (for example SpO2 127% or heart rate 0), which the ingest check (`src/cleaning.py`, the same limits as the dashboard) rejects, so they are stored as missing. **Duplicates, late messages and stalled feeds** are added to the live message stream by `simulator/faults.py` (repeated messages, delays of a few minutes, silent spells per patient; the rates are set by the live publisher) and handled at ingest; they do not appear in the stored table, which holds each reading once, in time order |
| **Rows and columns** | `smart_vitals_readings.csv`: 43,200 rows (240 patients × 180 readings), 11 columns. Labels: 80.7% Normal, 9.6% Warning, 9.8% Critical. Readings that are not Normal: 13% for Low, 25% for Medium and 33% for High risk |
| **Where it is stored** | `data/smart_vitals_readings.csv` (what the system stores), `data/smart_vitals_patients.csv` (the cohort, one row per patient), `data/smart_vitals_truth.csv` (simulator-only ground truth for evaluation: episode severity, the label before noise, whether the label was flipped and whether an impossible value was rejected). The truth file is never given to a model as input |

## Columns

`smart_vitals_readings.csv`

| Column | Meaning | Units | Notes |
|---|---|---|---|
| `patient_id` | Simulated patient | | `S001`–`S240`; never a model input |
| `reading_time` | When the reading was taken | ISO 8601, local time | One a minute |
| `risk_level` | Risk group | 1 Low, 2 Medium, 3 High | From conditions and history (R1) |
| `diabetic` | Has diabetes, so glucose is monitored | 0 or 1 | |
| `heart_rate` | Heart rate | beats per minute | Missing in about 2% (dropout) |
| `spo2` | Blood oxygen saturation | % | One decimal; never above 100 |
| `systolic_bp` | Systolic blood pressure | mmHg | Drops out with diastolic |
| `diastolic_bp` | Diastolic blood pressure | mmHg | Shown, not scored |
| `temperature` | Body temperature | °C | One decimal |
| `glucose` | Blood glucose | mg/dL | Patients with diabetes only; empty for everyone else |
| `status` | The label | Normal, Warning, Critical | Points rule on the true state, 2% flipped |

`smart_vitals_patients.csv`: `patient_id`, `age`, `conditions`, `admissions_last_year`, `risk_score`, `risk_level`, `risk_group`, `diabetic`.

`smart_vitals_truth.csv`: `patient_id`, `reading_time`, `severity` (0 when stable), `clean_status` (the label before noise), `label_flipped`, `artefact_rejected`.

## Known limitations
- **The labels are rule-made.** A model trained on them largely re-learns the points rule; it learns to read the rule's answer through sensor noise and gaps, not anything new about deterioration. Real labels would come from clinical outcomes (escalation, admission) and clinician review.
- **The physiology is simplified.** Vitals move independently apart from diastolic following systolic; real deterioration links them (for example sepsis raises heart rate and temperature and lowers pressure together). Episodes have one shape, and there is no circadian rhythm, exercise, sleep, medication or posture.
- **The sensor model is simple.** Noise is random and the same for everyone; real wearables err more with movement and poor fit, and pulse oximeters overestimate SpO2 more often in Black patients (Sjoding et al., 2020), which this data cannot show.
- **The cohort is small and invented.** 240 patients, 3 hours each, with condition rates chosen for the exercise rather than taken from MedLink's population. Age, sex and ethnicity have no effect on the vitals, so the data cannot reveal bias along those lines.
- **One reading a minute for 3 hours** is a short window; slow changes over days are not represented.
