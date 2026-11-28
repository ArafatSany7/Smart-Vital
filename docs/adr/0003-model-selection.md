# ADR 3: Gradient boosting on recent history, with a lower Critical threshold

**Status:** accepted
**Date:** 28 November 2026

## Context
The first model (ADR 1) found 84.7% of Critical readings in unseen patients, below the 0.90 target. The brief allows a model to classify "each reading (or sequence of readings)" (R3) and asks for at least two approaches to be compared and the choice justified (Output 1). The model will sit behind the API (R11), and the architecture also asks whether it could run on the edge.

## Options considered
All tested in `notebooks/02_model_comparison.ipynb` on the same 48 unseen patients as ADR 1, and with five-fold cross-validation across all 240 patients:
- Baselines: always "Normal"; the points rule on the wearable's reading (what the dashboard does today); NEWS2 from the 4 of its 7 parameters we measure (Royal College of Physicians, 2017)
- A: logistic regression on the latest reading
- B: random forest on the latest reading (ADR 1)
- C: random forest on the latest reading plus recent history (`src/features.py`)
- D: gradient boosting (scikit-learn's histogram gradient boosting) on the latest reading plus recent history

## Decision
**D, gradient boosting with recent-history features**, answering Critical whenever it is at least 20% sure (threshold 0.2, chosen on the training patients only). Saved as `models/vitals_model.joblib` with `models/vitals_model.json` (features, labels, threshold, history windows). The API builds the same features with `src/features.py` and applies the threshold with `src/model.py`.

## Evidence
Five-fold cross-validation across patients (mean ± standard deviation):

| Approach | Recall: Critical | F1 (macro) | False alarms per 100 Normal |
|---|---|---|---|
| Points rule on the reading | 0.837 ± 0.040 | 0.832 ± 0.014 | 0.116 ± 0.064 |
| NEWS2 (4 of 7 parameters) | 0.631 ± 0.028 | 0.651 ± 0.018 | 0.075 ± 0.030 |
| A · logistic regression | 0.722 ± 0.068 | 0.669 ± 0.007 | 0.327 ± 0.171 |
| B · random forest | 0.836 ± 0.046 | 0.829 ± 0.014 | 0.113 ± 0.034 |
| C · random forest + history | 0.855 ± 0.051 | 0.855 ± 0.017 | 0.087 ± 0.030 |
| D · gradient boosting + history | 0.853 ± 0.036 | **0.865 ± 0.010** | 0.078 ± 0.022 |

On the 48 unseen patients:
- With the 0.2 threshold, D finds **89.6%** of Critical readings (B: 84.7%, the rule: 82.8%) with **0.073 false alarms per 100 Normal readings**. Against the labels before the deliberate 2% noise it finds 95.5% (the rule 88.5%).
- On readings with a **sensor dropout**, D with the threshold finds 84.1% of Critical readings (76.8% without it; C 78.0%), against 64.6% for the rule (R9).
- At the **alert level**, D and the rule both alert on all 52 true Critical episodes, D slightly sooner (0.33 against 0.46 readings on average), with about one false alert per patient-day.
- **Size and speed:** D is 318 KB and takes under 4 ms a reading; B is 9.8 MB and about 29 ms; A is 1.5 KB but too inaccurate.

Full results: `docs/results/model_comparison.md`.

## Consequences
- **Better:** higher recall for Critical, fewer false alarms than the forest, and better handling of dropouts. The model is small and fast enough to run on an edge device as well as in the cloud, and it handles missing values without an imputer.
- **Worse:** the API must keep each patient's last 10 readings to build the history features. The model only narrowly misses the 0.90 target against the labels as given (0.896), and the threshold trades a little precision for Critical (0.81, against 0.89 for D's default) for fewer misses. Gradient boosting is harder to explain than a rule; permutation importance shows it relies most on the 3-reading average of SpO2, then of heart rate and systolic pressure (`docs/results/feature_importance.png`), and the dashboard should show which vitals were abnormal next to the model's verdict.
- **Fairness:** recall for Critical is lower for low-risk patients (0.857) than for high-risk patients (0.946); to be discussed in the report and watched.
- **Limitation:** on rule-made labels the points rule remains a strong baseline; the model's advantage is mainly with dropouts and noise. Real outcome labels would be needed to show clinical value.
