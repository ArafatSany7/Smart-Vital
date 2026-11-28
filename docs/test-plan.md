# Test plan (Output 4)

Write the tests **before** you build each part, then fill in the results with screenshots. Every requirement in `requirements-checklist.md` should have at least one test. This becomes your test evidence for the report.

Status on 28 November 2026. Automatic dashboard tests run with `npm test` in `dashboard/` (Vitest): **113 of 113 pass** (7 files). "Dashboard" in the result column means the behaviour is proven in the browser prototype; the same test must still be run against the API once it exists. Test names in quotes are the Vitest cases, under `dashboard/src/`.

| ID | Requirement | What I do | Expected | Result and evidence | Pass? |
|---|---|---|---|---|---|
| T1 | R2 | Run the simulator for 10 patients for 10 minutes | 100 readings stored | Not run: needs the Python simulator, MQTT and the API | |
| T2 | R3 | Notebook 01 Step 7 on unseen patients | Recall for Critical at least my target | Not run: notebook 01 not yet completed | |
| T3 | R4 | Send one Critical reading for patient P001 | One alert to P001's clinician, with patient ID, vitals and timestamp | Dashboard: `lib/vitals/alerts.test.ts` "raises an alert with patient ID, timestamp and the failing vitals" and "raises one alert per episode, not one per Critical reading". Screenshot of the toast to add. API test to do | Dashboard: pass |
| T4 | R5 | Clinician A asks for a patient of clinician B | Refused (e.g. HTTP 403) | Dashboard: `lib/data/patients.test.ts` "refuses another clinician's patient" and "answers the same for a patient who does not exist"; the patient page shows "This patient is not on your list". Screenshot to add. HTTP 403 from the API to do | Dashboard: pass |
| T5 | R6 | Ask for P001's history | All readings and alerts, in time order | Dashboard: reading log and alert history on the patient page; `lib/vitals/feed.test.ts` "files a late reading in history without replacing the latest". Kept 30 minutes in memory only. Database query to do | Partial |
| T6 | R8 | Open P001 on the dashboard | Trend chart of each vital sign | History chart and live chart per vital on the patient page. Screenshot to add | Dashboard: pass (manual) |
| T7 | R9 | One reading arrives with a vital missing (sensor dropout) | No crash, no false alert | Dashboard: `lib/vitals/rules.test.ts` "gives a missing value no points (sensor dropout must not alert)" and "does not alert when every sensor drops out"; `lib/vitals/alerts.test.ts` "does not treat a sensor dropout as recovery" | Dashboard: pass |
| T8 | R9 | A reading arrives 5 minutes late | Stored in the right time order, no duplicate alert | Dashboard: `lib/vitals/feed.test.ts` "files a late reading in history without replacing the latest" | Dashboard: pass |
| T9 | R9 | An impossible value arrives (e.g. heart rate 250) | Flagged as a sensor error, no Critical alert | Dashboard: `lib/vitals/feed.test.ts` "validateReading (impossible values, R9)" cases and "does not raise Critical for an artefact" | Dashboard: pass |
| T10 | R9 | The same message arrives twice (MQTT QoS 1) | One alert only (Week 7: idempotency) | Dashboard: `lib/vitals/feed.test.ts` "ignores a duplicate message with the same timestamp". MQTT QoS 1 test to do with the broker | Dashboard: pass |
| T11 | R10 | Change the threshold for P001 only | Alerts change for P001, not for other patients | Dashboard: `lib/vitals/threshold-editor.test.ts` "changes the classification once applied"; `lib/vitals/rules.test.ts` "uses per-patient thresholds when they are given". Screenshot of the dialog to add | Dashboard: pass |
| T12 | R11 | `docker compose up` on a clean machine | All services start; the API answers | Not run: containers not yet built | |
| T13 | R4 (extra) | Leave a Critical alert unacknowledged | Escalated once, never for acknowledged or resolved alerts | Dashboard: `lib/vitals/alerts.test.ts` "escalates an open alert nobody acknowledged in time" and "never escalates acknowledged, resolved, already escalated or historical alerts" | Dashboard: pass |
| T14 | R9 (extra) | A patient's feed stops | Patient shows Delayed, then Offline | Dashboard: `lib/vitals/feed.test.ts` "moves from live to delayed to offline as silence grows" | Dashboard: pass |

Automatic tests live in `tests/` and run with `pytest`. Add one each time you find a bug, so it cannot come back.
