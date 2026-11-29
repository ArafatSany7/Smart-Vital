# Presentation and demonstration plan (Output 6, LO4)

Ten minutes, live. Rehearse with a timer, and have a recorded demo ready in case something fails on the day.

| Minutes | What | Show |
|---|---|---|
| 1 | MedLink's problem and your system in one sentence | Title slide |
| 2 | Architecture and your two key decisions | Diagram, ADRs |
| 4 | **Live demo:** readings arrive; a Critical reading raises an alert; a clinician cannot see another clinician's patient; a dropped reading causes no false alert; a threshold changed for one patient | The running system |
| 2 | Results: model metrics on unseen patients, test results | Confusion matrix, test table |
| 1 | Ethics, limitations, what you would do next | One slide |

**Questions to prepare for:** Why this model? Why this edge/cloud split? What happens when the network drops? How do you know an alert is not missed? Is any real patient data used?

## My plan

**Before the session (15 minutes early):**
- Start the broker, API, simulator and dashboard, either with `docker compose up` or with the four commands in `README.md`.
- Sign in as Dr Amara Okafor in one browser window. Open a private window signed in as Dr Daniel Whitfield.
- Have Swagger (`http://localhost:8000/docs`) open in a tab.
- Have the backup ready: the screen recording, and the screenshots in `docs/results/screenshots/`. If the backend fails, the dashboard without `.env.local` still runs its browser-only demonstration.

| Time | What I say | What I show |
|---|---|---|
| 0:00–1:00 | MedLink wants to watch outpatients with chronic conditions at home and spot deterioration early. Smart Vitals streams simulated wearable readings, classifies each one with a trained model, and alerts the patient's own clinician. | Title slide, then the landing page |
| 1:00–3:00 | **Architecture.** Devices on the edge, MQTT, an API that validates, classifies, stores and alerts, a dashboard behind its own server, all in containers. **Two key decisions:** (1) gradient boosting on recent history with a 20% Critical threshold and NEWS2 red flags (ADR 3); (2) a light rule and a buffer on each device, so a network outage loses nothing (ADR 4). | `docs/architecture.png`; ADR 3 and ADR 4 headings |
| 3:00–7:00 | **Live demo.** (1) The caseload: Dr Okafor sees 20 patients by risk group, updating live. (2) Open a patient: the model's verdict and probabilities beside what the threshold rule alone says. (3) Press *Simulate deterioration*: within about 30 seconds the reading turns Critical, one alert appears with the failing vitals and "model 91%", and I acknowledge it. (4) Type `/patients/P002`: "This patient is not on your list"; Swagger shows the API's 403. (5) Open Thresholds for a COPD patient, lower the SpO2 limits and save: only that patient changes. (6) If time allows, stop the broker for 20 seconds: the devices keep warning locally, then deliver their backlog, and no reading is missing. | The running system |
| 7:00–9:00 | **Results** on 48 patients the model never saw: recall for Critical 0.904 against my 0.90 target, 0.07 false alarms per 100 Normal readings, all 52 true Critical episodes caught. Compared with the rule alone (0.828) and a random forest (0.847). 129 Python and 129 dashboard tests; median 0.7 s from reading to stored. | Confusion matrix (`docs/results/confusion_chosen_model.png`), comparison table, test-plan summary |
| 9:00–10:00 | **Ethics and limits.** Simulated data only. Pseudonymous IDs over MQTT, hashed passwords, 403 and an access log. The model is weaker for low-risk patients (0.866). Pulse oximeters can be biased by skin tone. It is not a medical device. **Next:** TLS and per-device credentials, retention rules, drift monitoring, trial on real anonymised data. | One slide; threat model table |

**Answers to the likely questions:**
- **Why this model?** It had the best recall for Critical on unseen patients and in cross-validation, it is 30 times smaller and 10 times faster than the random forest, and its probabilities can be shown to the clinician (ADR 3, `docs/approaches.md`).
- **Why this edge/cloud split?** The model needs history and per-patient limits, and it must be updated centrally, so it runs in the cloud. A tiny rule on the device keeps warning when the network drops (ADR 4; measured in T20).
- **What happens when the network drops?** The device buffers its readings and warns locally. The dashboard shows a banner and marks patients Delayed or Offline instead of showing stale values as live (T20, T26).
- **How do you know an alert is not missed?** Recall 0.904 at reading level, all 52 episodes caught at alert level, and red flags for any single severe vital. An unacknowledged alert escalates after 45 seconds.
- **Is any real patient data used?** No, never. Every patient and reading comes from my simulator.
