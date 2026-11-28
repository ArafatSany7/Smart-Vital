# Requirements checklist

Every requirement and required output from the assessment brief, in the brief's own order. By the deadline every row should point to working code and to a test. The wording here is a summary: **the brief is the authority.**

Status on 28 November 2026. Paths under `dashboard/` are relative to `dashboard/src/`. "Partial" means the dashboard shows the behaviour but the backend part (API, model, storage) is still to be built.

## The system (rules and requirements)

| ID | The brief requires | Where in my system | Test (from `test-plan.md`) | Done |
|---|---|---|---|---|
| R1 | Patients grouped into Low, Medium and High risk, from their condition(s) and history | `dashboard/lib/vitals/roster.ts` (60 patients, each with chronic conditions and a risk level); grouped in `components/shell/sidebar.tsx` and `components/patients/caseload-overview.tsx` | `lib/data/patients.test.ts` ("groups a caseload by risk without losing anyone"); T6 screenshot | [x] |
| R2 | Sensor readings ingested continuously for each patient through an IoT-style feed (simulation is allowed) | Partial. `dashboard/lib/vitals/simulator.ts` and `stores/feed.ts` send one reading per patient every 3 s in the browser. To do: Python simulator publishing over MQTT to the API (`simulator/`, `app/`) | `lib/vitals/simulator.test.ts`; T1 (to run once the API exists) | [ ] |
| R3 | A machine learning model classifies each reading (or sequence of readings) as Normal, Warning or Critical | Partial. Readings are scored by the notebook's points rule in `dashboard/lib/vitals/rules.ts`. To do: trained model from `notebooks/01_first_model.ipynb`, served by the API | `lib/vitals/rules.test.ts` (rule baseline); T2 (model metrics, to do) | [ ] |
| R4 | A Critical reading triggers an automated alert to the assigned clinician, with patient ID, the vitals and a timestamp | `dashboard/lib/vitals/alerts.ts` (one alert per episode, recovery after 3 Normal readings, escalation after 45 s); `components/alerts/` (toast, bell, alert list) | `lib/vitals/alerts.test.ts` ("raises an alert with patient ID, timestamp and the failing vitals"); T3 | [x] |
| R5 | Data stored securely and access-controlled: clinicians see only their own patients; a patient view (if built) shows only that patient | Partial. `dashboard/lib/data/patients.ts` filters every screen by the signed-in clinician; `components/auth-gate.tsx` refuses other clinicians' patient URLs. Mock sign-in runs in the browser. To do: server-side sign-in and HTTP 403 in the API | `lib/data/patients.test.ts` ("refuses another clinician's patient"); T4 | [ ] |
| R6 | A history of readings and alerts is kept for each patient, for trends over time | Partial. Reading log with CSV export (`components/charts/reading-log.tsx`) and alert history (`components/alerts/alerts-tile.tsx`), held in memory for 30 minutes. To do: database in the API | `lib/vitals/feed.test.ts` ("keeps history bounded"); T5 | [ ] |
| R7 | Data protection and confidentiality respected (e.g. UK GDPR); no real patient data at any stage | Partial. Only simulated data is used anywhere (`dashboard/lib/vitals/roster.ts`, `simulator.ts`). To do: written GDPR assessment in `docs/ethics-security-checklist.md` | Review of `data/DATA_CARD.md` and the ethics checklist | [ ] |
| R8 | Vital-sign trends shown over time (dashboard charts) | `dashboard/components/charts/` (history chart with normal range and limits, live streaming chart, per vital) | T6 screenshot | [x] |
| R9 | Missing, delayed or anomalous readings handled gracefully, without false or missing alerts | `dashboard/lib/vitals/validate.ts` (impossible values), `lib/vitals/feed.ts` (duplicates, late readings, stalled feeds), `lib/vitals/faults.ts` (fault injection); dropouts never count as recovery in `lib/vitals/alerts.ts` | `lib/vitals/feed.test.ts`, `lib/vitals/alerts.test.ts`, `lib/vitals/rules.test.ts`; T7 to T10 | [x] |
| R10 | An admin or clinician view to set alert thresholds for each patient | `dashboard/lib/vitals/threshold-editor.ts`, `components/thresholds/` (slider per vital, saved per patient with who and when) | `lib/vitals/threshold-editor.test.ts` ("changes the classification once applied"); T11 | [x] |
| R11 | An architecture that uses emerging-technology principles (edge/cloud split, APIs, microservices, containers), with choices justified | To do: MQTT broker, FastAPI model service, database, `docker-compose.yml`, edge fallback rule. Target design: `docs/architecture.png`; decisions in `docs/adr/` | T12 | [ ] |

## What you hand in (required outputs)

| ID | The brief requires | Outcome | Where | Done |
|---|---|---|---|---|
| Output 1 | A critical evaluation of at least two approaches (e.g. model types, or edge versus cloud), justifying your choice | LO1 | `docs/approaches.md`, report | [ ] |
| Output 2 | A working IPMS: IoT-style ingestion, a trained and evaluated model, a clinician dashboard, in an appropriate architecture | LO2 | repository, demo. Dashboard done; model, API and containers to do | [ ] |
| Output 3 | The ethical, security, privacy, sustainability and societal implications, and how your design addresses them | LO3 | `docs/ethics-security-checklist.md`, report | [ ] |
| Output 4 | Thorough testing, including model metrics (accuracy, precision, recall, F1, confusion matrix), with screenshots and test cases | | `docs/test-plan.md`, `docs/results/`. 113 dashboard unit tests pass; model metrics to do | [ ] |
| Output 5 | A professional technical report with Harvard referencing: design, data and model decisions, assumptions, testing, limitations | LO3, LO4 | `docs/report/` | [ ] |
| Output 6 | A 10-minute presentation and demonstration of your working system | LO4 | `docs/report/presentation-plan.md`, slide deck | [ ] |
