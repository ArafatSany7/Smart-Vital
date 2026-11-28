# Comparing approaches (Output 1, LO1)

The brief asks us to *critically evaluate at least two approaches and justify the choice against the alternatives*. Evidence comes first from our own measurements, then from published sources (Harvard references in `docs/report/references.md`).

## Comparison 1: which model?

Measured in `notebooks/02_model_comparison.ipynb` on our simulated data (`data/DATA_CARD.md`): recall and false alarms are the mean of five-fold cross-validation across 240 patients; size and speed are for one saved model and one reading on a laptop. Full results: `docs/results/model_comparison.md`.

| Criterion | Baseline: points rule on the reading | A: logistic regression | B: random forest | C: random forest + history | D: gradient boosting + history |
|---|---|---|---|---|---|
| Recall for Critical (unseen patients) | 0.837 ± 0.040 | 0.722 ± 0.068 | 0.836 ± 0.046 | 0.855 ± 0.051 | 0.853 ± 0.036; **0.904** on the test patients with the 0.2 threshold and red flags |
| F1 (macro) | 0.832 | 0.669 | 0.829 | 0.855 | **0.865** |
| False alarms per 100 Normal readings | 0.116 | 0.327 | 0.113 | 0.087 | **0.078** |
| Recall for Critical when a vital is missing (test patients) | 0.646 | | 0.707 | 0.780 | 0.768; **0.854** with the threshold and red flags |
| Can a clinician see why it decided? | Yes: each vital's points are shown | Partly: one weight per input, but the weights cannot express "too high or too low" | No, without extra tools (permutation importance, SHAP) | No, without extra tools | No, without extra tools; permutation importance shows it relies most on recent SpO2, heart rate and systolic pressure |
| Size and speed (could it run on the edge?) | A few lines of code | 1.5 KB, about 1 ms | 9.8 MB, about 29 ms | 7.0 MB, about 30 ms | **318 KB, under 4 ms** |

**Decision and justification:** model **D**, gradient boosting on the latest reading plus the patient's recent readings, with a Critical threshold of 0.2 and a red-flag safety net (ADR 3).
- It matches or beats the alternatives on the main measure and has the best macro F1, the fewest false alarms and the steadiest results across patient folds.
- The recent-history features help most where the brief is strictest: when a sensor drops out, the final decision still finds 85% of Critical readings, against 65% for the rule (R9).
- A lower threshold for Critical reflects MedLink's priorities: a missed Critical is a missed alert, so we accept a few more false alarms (0.073 per 100 Normal readings, far below the target of 1) to raise recall from 0.847 to 0.896.
- Smoothing over recent readings made the model one or two readings late on a sudden crash in a single vital. A NEWS2-style red flag (any vital scoring 3 points is Critical at once) closes that gap and lifts recall to 0.904 with no extra false alarms per 100 Normal readings: the model can add alerts the rule would miss, but never overrule the rule's red flags.
- It is about 30 times smaller and 8 times faster than the random forest, so it could also run on a phone or gateway.

**Critical points against our own choice:**
- Because the labels are made by the points rule, the rule itself is a strong baseline. At the alert level the rule and the final decision both caught all 52 true Critical episodes in the test patients; the final decision alerted sooner (0.23 against 0.46 readings) but raised a few more false alerts (1.33 against 1.00 per patient-day). The model's advantage is real but narrow, and it lies mainly in noisy or incomplete readings.
- The rule is fully explainable and the model is not, so the dashboard should keep showing which vitals were out of range next to the model's verdict.
- NEWS2 scored lowest here only because it is a different score: it scores more bands and needs three parameters we do not measure (respiration rate, consciousness, supplemental oxygen). In real use, NEWS2 (Royal College of Physicians, 2017) is the clinical standard any model would have to beat.
- Ensembles of decision trees such as random forests (Breiman, 2001) and gradient boosting (Friedman, 2001; Ke et al., 2017) are the usual strong choice for tabular data like ours. A neural network was not tried: with 29 features and 35,000 rows it would add complexity without a clear gain.

## Comparison 2: where does the processing happen?

Measured with the running system: a local MQTT broker, the API and 60 simulated wearables (`simulator/publish.py`), one reading per patient every 3 seconds (ADR 4).

| Criterion | Edge (wearable or phone) | Cloud | Split (our design) |
|---|---|---|---|
| Time from a reading to a decision | Instant on the device, but the clinician still has to be told over the network | Median **0.7 s**, 95th percentile **1.3 s** from the reading being taken to it being classified and stored (MQTT, ingest and model; the model itself takes under 4 ms) | The device warns at once; the cloud classifies with history within about a second and alerts the clinician |
| Works when the network drops (R9) | Yes, but the clinician hears nothing until the link returns | No: no decisions during the outage | Yes, tested: with the broker stopped for 21 s, the devices raised **39 local warnings** and buffered their readings; on reconnection they delivered all **1,273**, and the cloud filed them at the time they were taken and opened the alert |
| Privacy: what leaves the patient | Only alerts | Every reading | Every reading, but only a pseudonymous patient ID and the vitals: no names travel over MQTT. Clinicians need the stored history for trends (R6, R8), which edge processing alone cannot give |
| Battery, cost and carbon | Running the model on the device costs battery; model D is small enough (318 KB, under 4 ms a reading) | One API handles about 50 readings a second on a laptop, so one small server covers the pilot; easiest to run on low-carbon electricity | A light rule on the device (a few comparisons per reading); the model runs once in the cloud |
| Ease of updating the model | Hard: every device must be updated and checked | Easy: replace one container | The model is updated in the cloud; the edge rule rarely changes |

**Decision and justification:** a **split** (ADR 4).
- A light points rule runs on the patient's device. It needs no history, so it works through an outage.
- Gradient boosting runs in the cloud behind the API, because it needs each patient's recent readings. The history and access control live there, and the model can be updated in one place.
- The measurements show the split delivers decisions in about a second when the network works, and local warnings plus a complete record when it does not.
- Its weakness is that the device's rule uses the default limits, not each patient's custom thresholds. A real deployment would send each patient's limits to their device.
