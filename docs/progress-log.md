# Progress log

One line a week, before your studio check-in. Three questions: what did I do, what is next, and what is blocking me?

| Week | What I did (link a commit) | Requirements done | What is next | What is blocking me |
|---|---|---|---|---|
| 7 | Read the brief and the starter guide; set up the repository from the starter kit (`82b6d4f`, pushed 12 Nov) | — | Dashboard skeleton, data plan | — |
| 8 | Built the clinician dashboard: live vitals feed and tiles (`9b039c6`), trend charts and reading history (`10d9553`), Critical alerts, escalation and per-patient thresholds (`fea4ece`), landing page and redesign (`6318302`), page transitions and polish (`1111c17`). 113 unit tests | R1, R4, R8, R9, R10 (dashboard); R2, R3, R5, R6 partly | Model and API | Notebook 01 and the Week 8 API milestone not started |
| 9 | Gap analysis against the brief and the starter guide; status report and plan to the deadline; first version of the presentation slides | — | Simulator, model and API | Python and Docker not installed |
| 10 | Filled in the requirements checklist, test plan (dashboard evidence), assumptions log, ADR 2 (dashboard stack), README and architecture diagram (`1079a7f`). Installed Python and Docker. Built the Python simulator (risk groups from conditions, deterioration episodes, sensor faults) and our own dataset of 43,200 readings; completed notebook 01 (random forest: recall for Critical 0.847 on unseen patients); compared five approaches in notebook 02 and chose gradient boosting on recent history with a Critical threshold of 0.2 (recall 0.896); data card, ADR 1, ADR 3, model comparison (`b5f81e0`). Added a NEWS2-style red-flag safety net after finding the model reacted one reading late to sudden crashes (recall for Critical 0.904). Built the backend: 60 simulated wearables over MQTT with faults and an edge fallback rule, the FastAPI service (validation, the model, alerts, escalation, per-patient thresholds, sign-in with 403 access control and an access log, SQLite history), Dockerfile and docker-compose; 123 Python tests; measured latency (median 0.7 s) and a 21-second broker outage (no readings lost); ADR 4 and ADR 5 | R2, R3, R4, R6, R10; R5 enforced by the API | Connect the dashboard to the API; run the containers | Docker needs a Windows restart |
| 11 | | | | |
| 12 | | | | |
| Deadline: Fri 11 Dec, 4 pm | | | | |
