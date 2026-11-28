# ADR 4: MQTT feed, one API service, an edge fallback rule and containers

**Status:** accepted
**Date:** 28 November 2026

## Context
R2 asks for continuous ingestion through an IoT-style feed, R4 for automated alerts, R6 for a stored history, R9 for resilience to missing, delayed or duplicated readings, and R11 for an emerging-technology architecture (edge/cloud split, APIs, microservices, containers) with the choices justified. The system must keep working through network interruptions and be simple enough for one student to build, test and demonstrate in two weeks.

## Options considered
- **Transport:** HTTP POST from each device to the API, or MQTT publish/subscribe through a broker.
- **Services:** separate microservices (ingest, model, alerts, API) with a message queue and PostgreSQL between them, or one API service with clear internal modules and an embedded database.
- **Where the decision runs:** only in the cloud, only on the device, or split.

## Decision
- **MQTT for the feed.** The simulated wearables publish each reading to `smartvitals/readings/<patient>` with QoS 1 (at least once) through a Mosquitto broker. The broker decouples devices from the API, so either can restart without the other knowing. QoS 1 means a message can arrive twice, so the API ignores duplicates by message ID and by patient and time.
- **One API service** (FastAPI) with separate modules for ingest and validation (`app/ingest.py`), classification (`app/classify.py`), alerts (`app/alerts.py`), access control and the REST interface (`app/main.py`). It also accepts readings over HTTP with a device key (`POST /readings`) for devices without MQTT. Data is stored in SQLite (in WAL mode) on a container volume.
- **An edge/cloud split.** Each device runs the points rule on its own reading. When the cloud cannot be reached, it buffers its readings and raises a local warning for any Critical reading. When the link returns, it sends the backlog in order. The cloud runs the trained model, which needs each patient's history, and keeps the record clinicians see.
- **Containers.** `docker-compose.yml` runs the broker, the API and the device simulator. Ports are bound to this computer only, and the database sits on a named volume.

## Evidence
Measured on this laptop with the local broker, the API and 60 simulated patients (`simulator/publish.py`):
- **Throughput:** at the live rate of one reading per patient every 3 seconds (20 readings a second), 1,199 of 1,200 readings were stored; the missing one is a deliberately stalled sensor. The API classifies and stores about 50 readings a second.
- **Latency:** from a reading being taken to it being classified and stored, the median was **0.7 s** and the 95th percentile **1.3 s**, well inside the 3-second reading interval.
- **Faults on the live feed:** in that run 8 late messages were filed in time order without alerting, 9 impossible values were rejected, and duplicates were ignored (`tests/test_api.py` proves each case: T7 to T10).
- **Network interruption:** the broker was stopped for about 21 seconds while one patient deteriorated. The devices raised 39 local edge alerts across three patients. When the broker returned they delivered all 1,273 buffered readings, and the API reconnected on its own. The cloud then opened the patient's alert, time-stamped when the reading was taken during the outage rather than when it arrived.

## Consequences
- **Better:** devices and the API are decoupled and each part restarts independently. There is a single place to update the model, the history and the access control. Local warnings keep working through an outage. One command starts the whole backend.
- **Worse:** a single API instance and SQLite limit scale. At about 50 readings a second that is roughly 150 patients at the demo rate, or thousands at one reading a minute. More would need PostgreSQL and several workers reading from the broker. The broker allows anonymous connections, without TLS, on a network bound to this computer; a real deployment needs device credentials and TLS on port 8883. The edge rule uses the default thresholds, not each patient's custom limits.
