# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, alerts the assigned clinician, and shows trends on a clinician dashboard.

**Student:** Arafat Sany · **Student ID:** [to add] · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
Smart Vitals is a remote monitoring pilot for MedLink Community Health Trust. Wearable sensors (simulated in software) send each patient's heart rate, SpO2, blood pressure, temperature and, for patients with diabetes, blood glucose. Every reading is classified as Normal, Warning or Critical. When a reading is Critical, the assigned clinician gets one alert for the episode, with the patient ID, the time and every failing vital; an alert nobody acknowledges is escalated. Clinicians see only their own patients, review trends and history, and set alert thresholds for each patient.

No real patient data is used at any stage.

## Architecture
![Architecture](docs/architecture.png)

Readings come from a simulated wearable on the patient side (the edge), travel over MQTT to an ingest service that validates them, and are classified by the trained model behind an API in the cloud. Readings, verdicts and alerts are stored per patient, and the alert service notifies the clinician dashboard. A light rule on the edge keeps alerting if the cloud cannot be reached. The cloud services run as containers with Docker Compose. Key decisions: [`docs/adr/`](docs/adr/).

**Current status (28 November 2026):** the clinician dashboard, the simulator and the trained model are built and tested. The API, MQTT broker, database and containers are in progress.

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it. The test cases and their results are in [`docs/test-plan.md`](docs/test-plan.md).

## Data
Simulated by our own code (`simulator/`): 240 patients whose risk group comes from their chronic conditions and history, one reading a minute for 3 hours, with deterioration episodes, sensor noise, dropouts and impossible values built in. How the readings and labels are made: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
Gradient boosting on the latest reading plus the patient's recent readings, answering Critical at 20% certainty (ADR 3). Tested on 48 patients no model saw:

| Measure | Baseline (always Normal) | Points rule on the reading | First model (random forest) | My model | My target |
|---|---|---|---|---|---|
| Recall for Critical | 0.000 | 0.828 | 0.847 | **0.896** | at least 0.90 |
| False alarms per 100 Normal readings | 0 | 0.06 | 0.09 | **0.07** | at most 1 |
| F1 (macro) | 0.294 | 0.829 | 0.824 | **0.833** | |
| Recall for Critical when a vital is missing | 0.000 | 0.646 | 0.707 | **0.841** | |

The model narrowly misses the recall target against the labels as given; against the patients' true state (before the deliberate 2% label noise) it finds 95.5% of Critical readings. Comparison of five approaches, cross-validation, confusion matrices, alert-level and per-group results: [`docs/results/model_comparison.md`](docs/results/model_comparison.md); first model: [`docs/results/first_model.md`](docs/results/first_model.md); the comparison argued: [`docs/approaches.md`](docs/approaches.md).

## How to run it

### The clinician dashboard
Requires Node.js 20 or later.

```bash
cd dashboard
npm install
npm run dev
```

Open http://localhost:3000, choose **Sign in** and pick a demo account (passcode `medlink-demo`). Full details, demo accounts and the dashboard's own tests: [`dashboard/README.md`](dashboard/README.md).

```bash
cd dashboard
npm test         # 113 unit tests (Vitest)
```

### The simulator, model and tests (Python)
Requires Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest                          # 89 tests: rules, NEWS2, cleaning, simulator, faults, features, model
```

To rebuild the data and the models from scratch:

```bash
python -m simulator.dataset     # writes data/smart_vitals_*.csv (same seed, same data)
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 01_first_model.ipynb
jupyter nbconvert --to notebook --execute --inplace 02_model_comparison.ipynb
```

The API and `docker compose up` will be added here as they are built.

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). The dashboard's current limitations (mock sign-in, history kept in the browser, the points rule standing in for the model) are listed in [`dashboard/README.md`](dashboard/README.md#limitations).

## Use of AI tools
[To be written by the student: where and how AI assistants were used, following the university's regulations.]

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
