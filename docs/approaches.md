# Comparing approaches (Output 1, LO1)

The brief asks us to *critically evaluate at least two approaches and justify the choice against the alternatives*. Evidence comes first from our own measurements, then from published sources (Harvard references in `docs/report/references.md`).

## Comparison 1: which model?

Measured in `notebooks/02_model_comparison.ipynb` on our simulated data (`data/DATA_CARD.md`): recall and false alarms are the mean of five-fold cross-validation across 240 patients; size and speed are for one saved model and one reading on a laptop. Full results: `docs/results/model_comparison.md`.

| Criterion | Baseline: points rule on the reading | A: logistic regression | B: random forest | C: random forest + history | D: gradient boosting + history |
|---|---|---|---|---|---|
| Recall for Critical (unseen patients) | 0.837 ± 0.040 | 0.722 ± 0.068 | 0.836 ± 0.046 | 0.855 ± 0.051 | 0.853 ± 0.036; **0.896** on the test patients with the 0.2 threshold |
| F1 (macro) | 0.832 | 0.669 | 0.829 | 0.855 | **0.865** |
| False alarms per 100 Normal readings | 0.116 | 0.327 | 0.113 | 0.087 | **0.078** |
| Recall for Critical when a vital is missing (test patients) | 0.646 | | 0.707 | 0.780 | 0.768; **0.841** with the 0.2 threshold |
| Can a clinician see why it decided? | Yes: each vital's points are shown | Partly: one weight per input, but the weights cannot express "too high or too low" | No, without extra tools (permutation importance, SHAP) | No, without extra tools | No, without extra tools; permutation importance shows it relies most on recent SpO2, heart rate and systolic pressure |
| Size and speed (could it run on the edge?) | A few lines of code | 1.5 KB, about 1 ms | 9.8 MB, about 29 ms | 7.0 MB, about 30 ms | **318 KB, under 4 ms** |

**Decision and justification:** model **D**, gradient boosting on the latest reading plus the patient's recent readings, with a Critical threshold of 0.2 (ADR 3).
- It matches or beats the alternatives on the main measure and has the best macro F1, the fewest false alarms and the steadiest results across patient folds.
- The recent-history features help most where the brief is strictest: when a sensor drops out, the chosen model still finds 84% of Critical readings, against 65% for the rule (R9).
- A lower threshold for Critical reflects MedLink's priorities: a missed Critical is a missed alert, so we accept a few more false alarms (0.073 per 100 Normal readings, far below the target of 1) to raise recall from 0.847 to 0.896.
- It is about 30 times smaller and 8 times faster than the random forest, so it could also run on a phone or gateway.

**Critical points against our own choice:**
- Because the labels are made by the points rule, the rule itself is a strong baseline. At the alert level the rule and the model both caught all 52 true Critical episodes in the test patients. The model's advantage is real but narrow, and it lies mainly in noisy or incomplete readings.
- The rule is fully explainable and the model is not, so the dashboard should keep showing which vitals were out of range next to the model's verdict.
- NEWS2 scored lowest here only because it is a different score: it scores more bands and needs three parameters we do not measure (respiration rate, consciousness, supplemental oxygen). In real use, NEWS2 (Royal College of Physicians, 2017) is the clinical standard any model would have to beat.
- Ensembles of decision trees such as random forests (Breiman, 2001) and gradient boosting (Friedman, 2001; Ke et al., 2017) are the usual strong choice for tabular data like ours. A neural network was not tried: with 29 features and 35,000 rows it would add complexity without a clear gain.

## Comparison 2: where does the processing happen?

Draft: the latency and network figures are to be measured once the API and broker run in Phase C.

| Criterion | Edge (wearable or phone) | Cloud | Split (our design) |
|---|---|---|---|
| Time from a Critical reading to an alert | Fastest: no network round trip, but the alert must still reach the clinician over the network | Network plus queue plus model time (to measure in Phase C); model time is under 4 ms | The edge rule can raise a local warning at once; the cloud model confirms and alerts the clinician |
| Works when the network drops (R9) | Yes | No: readings wait in the device's buffer and alerts are delayed | Yes: the edge rule keeps warning locally, and buffered readings are sent when the link returns (MQTT QoS 1) |
| Privacy: what raw data leaves the patient | Nothing, only alerts | Every reading | Every reading, so the clinician sees trends (R6, R8); edge processing alone could not give clinicians history |
| Battery, cost and carbon | Model inference on the device costs battery; D is small (318 KB, under 4 ms), so this is feasible | One server for many patients; easiest to run on low-carbon electricity | Light rule on the device, model in the cloud |
| Ease of updating the model | Hard: every device must be updated and checked | Easy: one container to replace | The model is updated in the cloud; the edge rule rarely changes |

**Decision and justification (draft):** a **split**. A light points rule runs on the patient's device and keeps warning when the cloud cannot be reached. Gradient boosting runs in the cloud behind the API, where history is stored, the model can be updated in one place, and clinicians can see trends. To be confirmed with measurements in Phase C (ADR to follow).
