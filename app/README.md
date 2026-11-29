# app/ (R2, R3, R4, R5, R6, R9, R10, R11)

The Smart Vitals API. It receives each reading from the IoT feed and validates it. It classifies the reading with the trained model, stores it in the patient's history and raises one alert per Critical episode. It serves the clinician dashboard, showing each clinician only their own patients. No real patient data is used.

## Run it

**Without Docker** (three terminals, from the project folder, with the virtual environment active):

```bash
copy .env.example .env                                    # once; on macOS or Linux: cp .env.example .env
amqtt -c mqtt/local-broker.yaml                           # 1: MQTT broker on 127.0.0.1:1883
uvicorn app.main:create_app --factory --port 8000         # 2: the API
python -m simulator.publish --broker 127.0.0.1 --tick 3   # 3: 60 simulated wearables
```

**With Docker:** `docker compose up --build` starts the Mosquitto broker, the API and the simulator.

Then open **http://localhost:8000/docs**: interactive documentation for every endpoint. Sign in with `POST /auth/login` (a demo account from `dashboard/README.md`, password from `.env`), copy the token, press **Authorize** and paste it.

## Endpoints

| Method and path | What it does | Requirement |
|---|---|---|
| `POST /auth/login`, `POST /auth/logout`, `GET /me` | Sign in and out; returns an 8-hour token | R5 |
| `GET /patients` | The signed-in clinician's patients, highest risk first, with the latest reading, status, feed state (live, delayed, offline) and open alert | R1, R5 |
| `GET /patients/{id}` | One patient; 403 if not yours | R5 |
| `GET /patients/{id}/readings` | The reading history in time order, with each reading's status, the model's probabilities and the vitals that scored | R6, R8 |
| `GET /patients/{id}/alerts`, `GET /alerts?state=open` | Alert history and open alerts | R4, R6 |
| `POST /alerts/{id}/acknowledge` | Records who acknowledged it and when | R4 |
| `GET`, `PUT`, `DELETE /patients/{id}/thresholds` | Per-patient alert thresholds, with an audit trail | R10 |
| `GET /feed/recent?per_patient=200` | Each of your patients' latest readings and a cursor, so the dashboard can start | R2, R6 |
| `GET /feed?after=<cursor>` | New readings for your patients since the cursor, the open alerts, and each patient's feed state and counts of duplicates, late and rejected readings (polled every second by the dashboard) | R2, R9 |
| `POST /patients/{id}/deteriorate` | Demo only: tells the patient's simulated device to deteriorate | |
| `POST /readings` | Ingest a reading over HTTP (needs `X-Device-Key`) | R2 |
| `GET /health` | Model loaded, broker connected, message counts | |

## How a reading is handled (`ingest.py`)
1. **Validate** the message: patient ID, time and numbers. An unknown patient or a broken message is refused.
2. **Ignore duplicates** with the same message ID, or the same patient and time (MQTT QoS 1 can deliver twice).
3. **Reject impossible values** (`src/cleaning.py`, the same limits as the dashboard): they are stored as missing and listed as rejected.
4. **Classify** (`classify.py`): the patient's last 10 readings and this one are put on the default scale using the patient's own thresholds. The model's history features are built, and the decision applies the 0.2 Critical threshold and the NEWS2-style red flags (`src/model.py`). The vitals that scored points are kept as the explanation, and the reading records who decided: `model`, or `red_flag` when a red flag overruled the model.
5. **Late readings** (older than the patient's latest) are filed in time order but never change the latest status or raise an alert.
6. **Alerts** (`alerts.py`): a Critical reading opens one alert for the episode, with patient ID, assigned clinician, time, the vitals and the vitals that failed. The alert resolves after 3 Normal readings in a row; a Warning resets the count, and a reading with a missing vital never counts as recovery. An alert nobody acknowledges is escalated after 45 seconds (`SMARTVITALS_ESCALATE_AFTER_SECONDS`).

## Per-patient thresholds and the model
The model was trained with the default limits. When a clinician changes a patient's limits (for example a COPD patient whose usual SpO2 is 92%), each reading is first mapped onto the default scale, piecewise between the patient's limits and the default ones (`thresholds.py`). The model then judges how far each vital is from that patient's own limits. The vitals that scored, and the red flags, use the same mapping, so a custom limit changes the alert decision as well as the explanation.

## Configuration (`.env`, see `.env.example`)
`SMARTVITALS_DEMO_PASSWORD` (required on first start), `SMARTVITALS_DEVICE_KEY`, `SMARTVITALS_MQTT_HOST`, `SMARTVITALS_MQTT_PORT`, `SMARTVITALS_DATABASE_URL` (default `sqlite:///data/smartvitals.db`), `SMARTVITALS_ESCALATE_AFTER_SECONDS`, `SMARTVITALS_ALLOWED_ORIGINS` (the dashboard's address, for CORS).

Tests: `tests/test_api.py` (23 tests through the real HTTP interface with the real model). Decisions: ADR 4 (architecture), ADR 5 (access control).

The database is created on first start. If a newer version adds columns, the API refuses to start with an older database and says so: delete `data/smartvitals.db` (it holds only simulated data) and start again.
