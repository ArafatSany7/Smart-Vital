# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, alerts the assigned clinician, and shows trends on a clinician dashboard.

**Student:** Arafat Sany · **Student ID:** [to add] · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
Smart Vitals is a remote monitoring pilot for MedLink Community Health Trust. Wearable sensors (simulated in software) send each patient's heart rate, SpO2, blood pressure, temperature and, for patients with diabetes, blood glucose. Every reading is classified as Normal, Warning or Critical. When a reading is Critical, the assigned clinician gets one alert for the episode, with the patient ID, the time and every failing vital; an alert nobody acknowledges is escalated. Clinicians see only their own patients, review trends and history, and set alert thresholds for each patient.

No real patient data is used at any stage.

## Architecture
![Architecture](docs/architecture.png)

Readings come from a simulated wearable on the patient side (the edge), travel over MQTT to an ingest service that validates them, and are classified by the trained model behind an API in the cloud. Readings, verdicts and alerts are stored per patient, and the alert service notifies the clinician dashboard. A light rule on the edge keeps alerting if the cloud cannot be reached. The cloud services run as containers with Docker Compose. Key decisions: [`docs/adr/`](docs/adr/).

**Current status (28 November 2026):** the clinician dashboard is built and tested. The simulator, model, API, database and containers are in progress.

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it. The test cases and their results are in [`docs/test-plan.md`](docs/test-plan.md).

## Data
Simulated by our own code; how the readings and labels are made: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
| Measure | Baseline | My model | My target |
|---|---|---|---|
| Recall for Critical | [to add] | [to add] | [to add] |
| F1 (macro) | [to add] | [to add] | [to add] |

Details and the confusion matrix: [`docs/results/`](docs/results/).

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

### The model and tests (Python)
Requires Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest
```

The simulator, the API and `docker compose up` will be added here as they are built.

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). The dashboard's current limitations (mock sign-in, history kept in the browser, the points rule standing in for the model) are listed in [`dashboard/README.md`](dashboard/README.md#limitations).

## Use of AI tools
[To be written by the student: where and how AI assistants were used, following the university's regulations.]

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
