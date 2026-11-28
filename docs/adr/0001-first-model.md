# ADR 1: My first model, and the baseline it must beat

**Status:** accepted, then improved on by ADR 3
**Date:** 28 November 2026

## Context
The model must classify each reading as Normal, Warning or Critical (R3). A missed Critical means no alert (R4); a false Critical is a false alarm (R9). For MedLink a missed Critical matters more: it means no clinician is alerted before a crisis, while a false alarm costs a clinician's time and, repeated, causes alarm fatigue. So the main measure is **recall for Critical on patients the model has never seen**, with false alarms per 100 Normal readings second. Target (notebook 01, Step 1): recall for Critical of at least 0.90, with no more than 1 false alarm per 100 Normal readings.

## Options considered
- A baseline with no learning: always the most common label ("Normal")
- A straight-line model (logistic regression), the notebook's worked example
- A random forest in a pipeline that fills missing readings with the median

## Decision
The random forest (100 trees, balanced class weights, median imputation for dropouts), trained on the latest reading's eight number columns: risk level, diabetes status and the six vital signs. It is saved as `models/first_model.joblib` with `models/first_model.json`.

## Evidence
`notebooks/01_first_model.ipynb` on our own simulated data (`data/smart_vitals_readings.csv`, 43,200 readings from 240 patients), tested on 8,640 readings from **48 patients the model never saw** (`docs/results/first_model.md`):

| Measure | Baseline | Random forest |
|---|---|---|
| accuracy | 0.790 | 0.914 |
| balanced accuracy | 0.333 | 0.831 |
| F1 (macro) | 0.294 | 0.824 |
| recall: Critical | 0.000 | 0.847 |

- The forest found 739 of the 872 Critical readings and **missed 133** (55 called Normal, 78 called Warning).
- It called **6 of the 6,828 Normal readings Critical** (0.09 false alarms per 100 Normal readings).
- The notebook's straight-line worked example (on the course demo data) found only 0.75 of Critical readings with balanced accuracy 0.63, and on our data a logistic regression reaches 0.72 in cross-validation (ADR 3): a vital can be dangerous when too high *or* too low, which a straight line cannot express.
- The forest beats the baseline clearly but **misses the 0.90 target**.

![Confusion matrices](../results/confusion_matrices.png)

## Consequences
- **Better:** a working first model behind the whole pipeline; dropouts no longer crash or silence the classifier (`tests/test_model.py` checks a missing reading).
- **Worse:** below the recall target; the saved forest is large (about 10 MB compressed, about 30 ms a prediction); a forest is harder to explain than a straight line. ADR 3 compares further approaches and replaces it for the API.
- **Limitation:** the labels come from the points rule, so the model largely re-learns that rule (see `data/DATA_CARD.md`).
