# Smart Vitals: Intelligent Patient Monitoring System

> A prototype that streams simulated patient vital signs, classifies each reading as Normal, Warning or Critical, alerts the assigned clinician, and shows trends on a clinician dashboard.

**Student:** Arafat Sany · **Student ID:** [to add] · **Module:** CMS22301 Intelligent Systems and Emerging Technologies · Ravensbourne University London

## What it does
Smart Vitals is a remote monitoring pilot for MedLink Community Health Trust. Wearable sensors (simulated in software) send each patient's heart rate, SpO2, blood pressure, temperature and, for patients with diabetes, blood glucose. Every reading is classified as Normal, Warning or Critical. When a reading is Critical, the assigned clinician gets one alert for the episode, with the patient ID, the time and every failing vital; an alert nobody acknowledges is escalated. Clinicians see only their own patients, review trends and history, and set alert thresholds for each patient.

No real patient data is used at any stage.

## Architecture
![Architecture](docs/architecture.png)

Readings come from simulated wearables on the patient side (the edge) and travel over MQTT to the API in the cloud. There they are validated, classified by the trained model, stored per patient and turned into alerts for the assigned clinician. A light rule on each device keeps warning, and buffers its readings, when the cloud cannot be reached. The clinician dashboard reaches the API through its own small server, which keeps the sign-in token in an httpOnly cookie and fetches new readings every second. The broker, the API, the simulator and the dashboard run as containers with Docker Compose. Key decisions: [`docs/adr/`](docs/adr/) (ADR 4: architecture, ADR 5: access control, ADR 6: how the dashboard connects).

**Current status (29 November 2026):**
- **Built, connected and tested:** the simulator, the trained model, the backend (MQTT feed, API, database, alerts and access control) and the clinician dashboard, which now shows the API's live readings, the model's verdict and confidence, and its alerts.
- **Written:** ethics, security and sustainability checklist with a threat model, test evidence with screenshots, a full report draft (`docs/report/report.md`) and the presentation plan.
- **To do:** running the containers once Docker is available, the open test T27, and finishing the report.

## How the requirements are met
See [`docs/requirements-checklist.md`](docs/requirements-checklist.md): each requirement, where it is implemented, and the test that proves it. The test cases and their results are in [`docs/test-plan.md`](docs/test-plan.md).

## Data
Simulated by our own code (`simulator/`): 240 patients whose risk group comes from their chronic conditions and history, one reading a minute for 3 hours, with deterioration episodes, sensor noise, dropouts and impossible values built in. How the readings and labels are made: [`data/DATA_CARD.md`](data/DATA_CARD.md). No real patient data is used.

## Model and results
Gradient boosting on the latest reading plus the patient's recent readings, answering Critical at 20% certainty, with a NEWS2-style safety net: any single vital scoring 3 points makes the reading Critical at once (ADR 3). Tested on 48 patients no model saw:

| Measure | Baseline (always Normal) | Points rule on the reading | First model (random forest) | My final decision | My target |
|---|---|---|---|---|---|
| Recall for Critical | 0.000 | 0.828 | 0.847 | **0.904** | at least 0.90 |
| False alarms per 100 Normal readings | 0 | 0.06 | 0.09 | **0.07** | at most 1 |
| F1 (macro) | 0.294 | 0.829 | 0.824 | **0.831** | |
| Recall for Critical when a vital is missing | 0.000 | 0.646 | 0.707 | **0.854** | |

Against the patients' true state (before the deliberate 2% label noise) it finds 96.4% of Critical readings, and replayed as alerts it caught all 52 true Critical episodes. Comparison of five approaches, cross-validation, confusion matrices, alert-level and per-group results: [`docs/results/model_comparison.md`](docs/results/model_comparison.md); first model: [`docs/results/first_model.md`](docs/results/first_model.md); the comparison argued: [`docs/approaches.md`](docs/approaches.md).

## How to run it

### The clinician dashboard
Requires Node.js 20 or later.

```bash
cd dashboard
npm install
npm run dev
```

Start the backend first (below), and copy `dashboard/.env.example` to `dashboard/.env.local` once so the dashboard connects to the API. Open http://localhost:3000, choose **Sign in** and pick a demo account (passcode `medlink-demo`). Without `.env.local` the dashboard runs a browser-only demonstration instead. Full details, demo accounts and the dashboard's own tests: [`dashboard/README.md`](dashboard/README.md).

```bash
cd dashboard
npm test         # 129 unit tests (Vitest)
```

### The simulator, model and tests (Python)
Requires Python 3.12.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows; on macOS or Linux: source .venv/bin/activate
pip install -r requirements.txt
pytest                          # 129 tests, including 29 API tests
```

### The backend: MQTT broker, API and simulated wearables
Copy `.env.example` to `.env` once (it holds the demo password and the device key; git ignores `.env`). Then either:

```bash
docker compose up --build       # broker, API, simulator and dashboard (http://localhost:3000)
```

or, without Docker, in three terminals with the virtual environment active:

```bash
amqtt -c mqtt/local-broker.yaml                           # MQTT broker on 127.0.0.1:1883
uvicorn app.main:create_app --factory --port 8000         # the API
python -m simulator.publish --broker 127.0.0.1 --tick 3   # 60 simulated wearables
```

The API's interactive documentation is at http://localhost:8000/docs. Endpoints, how a reading is handled and the settings: [`app/README.md`](app/README.md).

To rebuild the data and the models from scratch:

```bash
python -m simulator.dataset     # writes data/smart_vitals_*.csv (same seed, same data)
cd notebooks
jupyter nbconvert --to notebook --execute --inplace 01_first_model.ipynb
jupyter nbconvert --to notebook --execute --inplace 02_model_comparison.ipynb
```

## Assumptions and limitations
See [`docs/assumptions.md`](docs/assumptions.md). The dashboard's limitations are listed in [`dashboard/README.md`](dashboard/README.md#limitations).

## Use of AI tools
[To be written by the student: where and how AI assistants were used, following the university's regulations.]

## References
Harvard style: [`docs/report/references.md`](docs/report/references.md).
