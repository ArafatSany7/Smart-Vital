# First model results (28 Nov 2026)

- Data: `smart_vitals_readings.csv` (43200 rows, 8 feature columns)
- Predicting: `status`
- Test set: 8640 rows, from 48 patients the model never saw

| Measure | Baseline | First model |
|---|---|---|
| accuracy | 0.79 | 0.914 |
| balanced accuracy | 0.333 | 0.831 |
| precision (macro) | 0.263 | 0.819 |
| recall (macro) | 0.333 | 0.831 |
| F1 (macro) | 0.294 | 0.824 |
| recall: Critical | 0.0 | 0.847 |

My target: recall for Critical of at least 0.90 on unseen patients, with no more than 1 false alarm per 100 Normal readings
