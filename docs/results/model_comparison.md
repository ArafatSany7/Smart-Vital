# Model comparison (28 Nov 2026)

Data: `data/smart_vitals_readings.csv`, 43200 readings from 240 simulated patients. Test set: 8640 readings from 48 patients no model saw (the same split as notebook 01). Produced by `notebooks/02_model_comparison.ipynb`.

## Results on the unseen patients

| approach | accuracy | balanced accuracy | precision (macro) | recall (macro) | F1 (macro) | recall: Critical | precision: Critical | false alarms per 100 Normal |
|---|---|---|---|---|---|---|---|---|
| Always Normal | 0.79 | 0.333 | 0.263 | 0.333 | 0.294 | 0.0 | 0.0 | 0.0 |
| Points rule on the reading | 0.918 | 0.826 | 0.833 | 0.826 | 0.829 | 0.828 | 0.894 | 0.059 |
| NEWS2 (4 of 7 parameters) | 0.742 | 0.729 | 0.694 | 0.729 | 0.661 | 0.653 | 0.836 | 0.044 |
| A · logistic regression | 0.781 | 0.707 | 0.657 | 0.707 | 0.661 | 0.703 | 0.725 | 0.176 |
| B · random forest | 0.914 | 0.831 | 0.819 | 0.831 | 0.824 | 0.847 | 0.87 | 0.088 |
| C · random forest + history | 0.925 | 0.849 | 0.838 | 0.849 | 0.843 | 0.847 | 0.874 | 0.044 |
| D · gradient boosting + history | 0.938 | 0.837 | 0.877 | 0.837 | 0.856 | 0.847 | 0.888 | 0.044 |

![Confusion matrices](confusion_matrices.png)

## Five-fold cross-validation across all 240 patients (mean ± standard deviation)

| approach | recall: Critical | F1 (macro) | false alarms per 100 Normal |
|---|---|---|---|
| Points rule on the reading | 0.837 ± 0.040 | 0.832 ± 0.014 | 0.116 ± 0.064 |
| NEWS2 (4 of 7 parameters) | 0.631 ± 0.028 | 0.651 ± 0.018 | 0.075 ± 0.030 |
| A · logistic regression | 0.722 ± 0.068 | 0.669 ± 0.007 | 0.327 ± 0.171 |
| B · random forest | 0.836 ± 0.046 | 0.829 ± 0.014 | 0.113 ± 0.034 |
| C · random forest + history | 0.855 ± 0.051 | 0.855 ± 0.017 | 0.087 ± 0.030 |
| D · gradient boosting + history | 0.853 ± 0.036 | 0.865 ± 0.010 | 0.078 ± 0.022 |

## Readings with a sensor dropout

| approach | recall: Critical, complete readings | recall: Critical, readings with a dropout |
|---|---|---|
| Points rule on the reading | 0.847 | 0.646 |
| B · random forest | 0.862 | 0.707 |
| C · random forest + history | 0.854 | 0.78 |
| D · gradient boosting + history | 0.856 | 0.768 |
| D · gradient boosting + history, threshold | 0.901 | 0.841 |
| Final: D, threshold and red flags | 0.909 | 0.854 |

## Critical threshold, chosen on the training patients (out-of-fold): 0.2

| threshold | recall: Critical | false alarms per 100 Normal | F1 (macro) |
|---|---|---|---|
| 0.5 | 0.856 | 0.089 | 0.862 |
| 0.45 | 0.866 | 0.1 | 0.861 |
| 0.4 | 0.875 | 0.1 | 0.859 |
| 0.35 | 0.884 | 0.107 | 0.859 |
| 0.3 | 0.89 | 0.121 | 0.856 |
| 0.25 | 0.899 | 0.136 | 0.852 |
| 0.2 | 0.908 | 0.161 | 0.846 |
| 0.15 | 0.918 | 0.218 | 0.835 |
| 0.1 | 0.928 | 0.343 | 0.815 |
| 0.05 | 0.935 | 0.914 | 0.767 |

## The final decision on the unseen patients (threshold and red flags)

558 test readings raise a red flag; 512 of them are labelled Critical.

| approach | accuracy | balanced accuracy | precision (macro) | recall (macro) | F1 (macro) | recall: Critical | precision: Critical | false alarms per 100 Normal |
|---|---|---|---|---|---|---|---|---|
| Always Normal | 0.79 | 0.333 | 0.263 | 0.333 | 0.294 | 0.0 | 0.0 | 0.0 |
| Points rule on the reading | 0.918 | 0.826 | 0.833 | 0.826 | 0.829 | 0.828 | 0.894 | 0.059 |
| B · random forest | 0.914 | 0.831 | 0.819 | 0.831 | 0.824 | 0.847 | 0.87 | 0.088 |
| D · gradient boosting + history | 0.938 | 0.837 | 0.877 | 0.837 | 0.856 | 0.847 | 0.888 | 0.044 |
| D · gradient boosting + history, threshold | 0.932 | 0.822 | 0.858 | 0.822 | 0.833 | 0.896 | 0.809 | 0.073 |
| Final: D, threshold and red flags | 0.932 | 0.82 | 0.857 | 0.82 | 0.831 | 0.904 | 0.801 | 0.073 |

![Final decision](confusion_chosen_model.png)

## From readings to alerts (unseen patients, against the true Critical episodes)

| policy | true Critical episodes | alerts raised | episodes alerted | median delay (readings) | mean delay (readings) | false alerts per patient-day |
|---|---|---|---|---|---|---|
| Points rule, alert on 1 Critical reading | 52 | 55 | 1.0 | 0.0 | 0.46 | 1.0 |
| Model and threshold, alert on 1 Critical reading | 52 | 56 | 1.0 | 0.0 | 0.33 | 1.17 |
| Final decision, alert on 1 Critical reading | 52 | 57 | 1.0 | 0.0 | 0.23 | 1.33 |
| Final decision, alert on 2 Critical readings in a row | 52 | 50 | 0.923 | 0.0 | 0.73 | 0.67 |

## The final decision by patient group

| group | patients | readings | Critical readings | recall: Critical | false alarms per 100 Normal |
|---|---|---|---|---|---|
| Low risk | 28 | 5040 | 336 | 0.866 | 0.068 |
| Medium risk | 13 | 2340 | 294 | 0.905 | 0.118 |
| High risk | 7 | 1260 | 242 | 0.955 | 0.0 |
| With diabetes | 15 | 2700 | 269 | 0.896 | 0.045 |
| Without diabetes | 33 | 5940 | 603 | 0.907 | 0.087 |

## Against the labels before the 2% label noise

| approach | accuracy | F1 (macro) | recall: Critical | false alarms per 100 Normal |
|---|---|---|---|---|
| Points rule on the reading | 0.932 | 0.852 | 0.885 | 0.0 |
| B · random forest | 0.928 | 0.848 | 0.905 | 0.043 |
| D · gradient boosting + history | 0.952 | 0.879 | 0.905 | 0.0 |
| D · gradient boosting + history, threshold | 0.946 | 0.856 | 0.955 | 0.029 |
| Final: D, threshold and red flags | 0.945 | 0.853 | 0.964 | 0.029 |

## What the chosen model relies on most (permutation importance, drop in macro F1)

| feature | importance |
|---|---|
| spo2_mean3 | 0.1912 |
| heart_rate_mean3 | 0.035 |
| systolic_bp_mean3 | 0.0264 |
| heart_rate_last | 0.0216 |
| temperature_mean3 | 0.0181 |
| spo2_mean10 | 0.0148 |
| systolic_bp_last | 0.0113 |
| spo2 | 0.0079 |
| diastolic_bp | 0.007 |
| spo2_last | 0.0047 |
| systolic_bp | 0.0047 |
| glucose | 0.0042 |

![Feature importance](feature_importance.png)

## Size and speed

| model | file size (KB) | ms per reading | training time (s) |
|---|---|---|---|
| A · logistic regression | 1.5 | 0.93 | 0.1 |
| B · random forest | 9805.8 | 27.52 | 0.6 |
| C · random forest + history | 7048.6 | 28.78 | 1.3 |
| D · gradient boosting + history | 317.5 | 2.69 | 0.8 |

