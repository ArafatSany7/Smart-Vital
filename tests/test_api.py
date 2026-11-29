from datetime import datetime, timedelta

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import ROOT, load_settings
from app.db import AccessLog, Alert, Reading, make_engine, make_sessions
from app.main import create_app

START = datetime(2026, 11, 28, 9, 0, 0)
NORMAL = {"heart_rate": 72, "spo2": 97, "systolic_bp": 120, "diastolic_bp": 78, "temperature": 36.8}
CRITICAL = {"heart_rate": 135, "spo2": 86, "systolic_bp": 85, "diastolic_bp": 50, "temperature": 39.5}
EMAIL = {"C01": "amara.okafor@medlink.example", "C02": "daniel.whitfield@medlink.example"}


@pytest.fixture
def client(tmp_path):
    settings = load_settings(env_file=tmp_path / "none.env").with_changes(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}", mqtt_enabled=False,
        demo_password="test-pass", device_key="test-key", escalate_after_seconds=0, escalation_check_seconds=3600,
        model_path=ROOT / "models" / "vitals_model.joblib", seed_path=ROOT / "app" / "seed" / "roster.json")
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def sign_in(client, clinician="C01"):
    response = client.post("/auth/login", json={"email": EMAIL[clinician], "password": "test-pass"})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['token']}"}


def send(client, patient, minute, values, message_id=None):
    body = {"message_id": message_id or f"{patient}-{minute}", "patient_id": patient,
            "reading_time": (START + timedelta(minutes=minute)).isoformat() + "Z", **values}
    response = client.post("/readings", json=body, headers={"X-Device-Key": "test-key"})
    assert response.status_code == 202, response.text
    return response.json()


def open_alerts(client, headers):
    return client.get("/alerts", params={"state": "open"}, headers=headers).json()


def test_health_reports_the_model_is_loaded(client):
    health = client.get("/health").json()
    assert health["model"] is True and health["critical_threshold"] == 0.2


def test_wrong_password_and_unknown_email_are_refused_the_same_way(client):
    wrong = client.post("/auth/login", json={"email": EMAIL["C01"], "password": "nope"})
    unknown = client.post("/auth/login", json={"email": "nobody@medlink.example", "password": "test-pass"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


def test_requests_without_a_valid_token_are_refused(client):
    assert client.get("/patients").status_code == 401
    assert client.get("/patients", headers={"Authorization": "Bearer made-up"}).status_code == 401


def test_signing_out_ends_the_session(client):
    headers = sign_in(client)
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert client.get("/me", headers=headers).status_code == 401


def test_each_clinician_sees_only_their_own_patients(client):
    mine = client.get("/patients", headers=sign_in(client, "C01")).json()
    theirs = client.get("/patients", headers=sign_in(client, "C02")).json()
    assert len(mine) == len(theirs) == 20
    assert {p["clinician_id"] for p in mine} == {"C01"}
    assert not {p["id"] for p in mine} & {p["id"] for p in theirs}


def test_another_clinicians_patient_is_refused_and_logged(client):
    headers = sign_in(client, "C01")
    for path in ["/patients/P002", "/patients/P002/readings", "/patients/P002/alerts", "/patients/P002/thresholds"]:
        response = client.get(path, headers=headers)
        assert response.status_code == 403
        assert response.json()["detail"] == "This patient is not on your list"
    assert client.get("/patients/P999", headers=headers).json() == client.get("/patients/P002", headers=headers).json()
    with client.app.state.sessions() as session:
        refused = session.scalars(select(AccessLog).where(AccessLog.allowed.is_(False))).all()
    assert len(refused) >= 5


def test_readings_are_stored_for_every_patient(client):
    patients = [f"P{n:03d}" for n in range(1, 11)]
    for patient in patients:
        for minute in range(10):
            assert send(client, patient, minute, NORMAL)["outcome"] == "stored"
    assert client.get("/health").json()["readings"] == 100


def test_a_critical_episode_raises_one_alert_with_patient_vitals_and_time(client):
    headers = sign_in(client, "C01")
    for minute in range(5):
        send(client, "P001", minute, NORMAL)
    results = [send(client, "P001", minute, CRITICAL) for minute in range(5, 9)]
    assert [r["alert"] for r in results] == ["opened", None, None, None]
    alerts = open_alerts(client, headers)
    assert len(alerts) == 1
    alert = alerts[0]
    assert alert["patient_id"] == "P001" and alert["clinician_id"] == "C01"
    assert alert["opened_at"].startswith((START + timedelta(minutes=5)).isoformat())
    assert alert["vitals"]["spo2"] == 86 and alert["vitals"]["systolic_bp"] == 85
    assert {item["vital"] for item in alert["failing"]} >= {"spo2", "systolic_bp", "heart_rate", "temperature"}
    assert open_alerts(client, sign_in(client, "C02")) == []


def test_a_sudden_crash_alerts_on_the_first_abnormal_reading(client):
    for minute in range(5):
        send(client, "P001", minute, NORMAL)
    crash = send(client, "P001", 5, {**NORMAL, "spo2": 86})
    assert crash["status"] == "Critical" and crash["alert"] == "opened"


def test_history_comes_back_in_time_order(client):
    headers = sign_in(client)
    for minute in [0, 1, 2, 5, 6, 3, 4]:
        send(client, "P001", minute, NORMAL)
    times = [r["reading_time"] for r in client.get("/patients/P001/readings", headers=headers).json()]
    assert times == sorted(times) and len(times) == 7


def test_a_sensor_dropout_does_not_raise_a_false_alert(client):
    headers = sign_in(client)
    for minute in range(6):
        send(client, "P001", minute, NORMAL)
    gone = {"heart_rate": None, "spo2": None, "systolic_bp": None, "diastolic_bp": None, "temperature": None}
    results = [send(client, "P001", minute, gone) for minute in range(6, 10)]
    assert all(r["status"] != "Critical" for r in results)
    assert open_alerts(client, headers) == []


def test_a_late_reading_is_filed_in_order_without_an_alert(client):
    headers = sign_in(client)
    for minute in [0, 1, 3, 4, 5, 6]:
        send(client, "P001", minute, NORMAL)
    late = send(client, "P001", 2, CRITICAL, message_id="P001-late")
    assert late["outcome"] == "stored" and late["late"] is True and late["alert"] is None
    assert open_alerts(client, headers) == []
    patient = client.get("/patients/P001", headers=headers).json()
    assert patient["latest"]["reading_time"].startswith((START + timedelta(minutes=6)).isoformat())
    assert patient["status"] == "Normal"
    readings = client.get("/patients/P001/readings", headers=headers).json()
    assert [r["late"] for r in readings].index(True) == 2


def test_an_impossible_value_is_rejected_and_never_alerts(client):
    headers = sign_in(client)
    for minute in range(5):
        send(client, "P001", minute, NORMAL)
    result = send(client, "P001", 5, {**NORMAL, "spo2": 127, "heart_rate": 300})
    assert set(result["rejected"]) == {"spo2", "heart_rate"}
    assert result["status"] != "Critical" and result["alert"] is None
    stored = client.get("/patients/P001/readings", headers=headers).json()[-1]
    assert stored["spo2"] is None and stored["heart_rate"] is None


def test_a_duplicate_message_is_stored_once_and_alerts_once(client):
    headers = sign_in(client)
    for minute in range(3):
        send(client, "P001", minute, NORMAL)
    first = send(client, "P001", 3, CRITICAL, message_id="dup-1")
    again = send(client, "P001", 3, CRITICAL, message_id="dup-1")
    assert first["outcome"] == "stored" and again["outcome"] == "duplicate"
    assert len(client.get("/patients/P001/readings", headers=headers).json()) == 4
    assert len(open_alerts(client, headers)) == 1


def test_thresholds_change_one_patient_only_and_are_audited(client):
    headers = sign_in(client, "C01")
    copd = {"spo2": {"severe_low": 87, "mild_low": 90}}
    saved = client.put("/patients/P001/thresholds", json={"limits": copd}, headers=headers)
    assert saved.status_code == 200
    assert saved.json()["changed"] == ["spo2"] and saved.json()["updated_by"] == "C01"
    assert saved.json()["history"][0]["after"] == {"spo2": {"severe_low": 87.0, "mild_low": 90.0}}
    for minute in range(6):
        send(client, "P001", minute, {**NORMAL, "spo2": 92})
        send(client, "P004", minute, {**NORMAL, "spo2": 92})
    statuses = {p["id"]: p["status"] for p in client.get("/patients", headers=headers).json()}
    assert statuses["P001"] == "Normal"
    assert statuses["P004"] == "Warning"
    assert "spo2" in client.get("/patients/P001", headers=headers).json()["custom_thresholds"]
    assert client.delete("/patients/P001/thresholds", headers=headers).json()["changed"] == []


def test_invalid_thresholds_are_refused(client):
    headers = sign_in(client)
    backwards = {"spo2": {"severe_low": 95, "mild_low": 90}}
    assert client.put("/patients/P001/thresholds", json={"limits": backwards}, headers=headers).status_code == 422
    unknown = {"blood_type": {"severe_low": 1}}
    assert client.put("/patients/P001/thresholds", json={"limits": unknown}, headers=headers).status_code == 422


def test_acknowledging_records_who_and_when_and_only_for_own_patients(client):
    headers = sign_in(client, "C01")
    for minute in range(3):
        send(client, "P001", minute, CRITICAL)
    alert = open_alerts(client, headers)[0]
    assert client.post(f"/alerts/{alert['id']}/acknowledge", headers=sign_in(client, "C02")).status_code == 403
    done = client.post(f"/alerts/{alert['id']}/acknowledge", headers=headers).json()
    assert done["acknowledged_by"] == "C01" and done["acknowledged_at"] is not None


def test_an_unacknowledged_alert_escalates_and_an_acknowledged_one_does_not(client):
    headers = sign_in(client, "C01")
    send(client, "P001", 0, CRITICAL)
    send(client, "P004", 0, CRITICAL)
    first, second = sorted(open_alerts(client, headers), key=lambda a: a["patient_id"])
    client.post(f"/alerts/{second['id']}/acknowledge", headers=headers)
    assert client.app.state.run_escalation() == 1
    escalated = {a["patient_id"]: a["escalated"] for a in open_alerts(client, headers)}
    assert escalated == {"P001": True, "P004": False}


def test_an_alert_resolves_only_after_three_normal_readings(client):
    headers = sign_in(client)
    for minute in range(4):
        send(client, "P001", minute, CRITICAL)
    events = [send(client, "P001", minute, NORMAL)["alert"] for minute in range(4, 20)]
    assert "resolved" in events
    with client.app.state.sessions() as session:
        alert = session.scalars(select(Alert)).one()
        normal_before = session.scalars(select(Reading).where(Reading.patient_id == "P001", Reading.status == "Normal",
                                                              Reading.reading_time <= alert.resolved_at)).all()
    assert alert.state == "resolved" and len(normal_before) >= 3
    assert open_alerts(client, headers) == []


def test_readings_need_the_device_key(client):
    body = {"message_id": "x", "patient_id": "P001", "reading_time": START.isoformat() + "Z", **NORMAL}
    assert client.post("/readings", json=body).status_code == 401
    assert client.post("/readings", json=body, headers={"X-Device-Key": "wrong"}).status_code == 401


def test_unknown_patients_and_bad_messages_are_refused(client):
    headers = {"X-Device-Key": "test-key"}
    unknown = {"message_id": "x", "patient_id": "P999", "reading_time": START.isoformat() + "Z", **NORMAL}
    assert client.post("/readings", json=unknown, headers=headers).status_code == 404
    broken = {"message_id": "y", "patient_id": "P001", "reading_time": "yesterday"}
    assert client.post("/readings", json=broken, headers=headers).status_code == 422


def test_the_feed_returns_only_new_readings_for_own_patients(client):
    headers = sign_in(client, "C01")
    send(client, "P001", 0, NORMAL)
    send(client, "P002", 0, NORMAL)
    first = client.get("/feed", headers=headers).json()
    assert [r["patient_id"] for r in first["readings"]] == ["P001"]
    send(client, "P001", 1, NORMAL)
    second = client.get("/feed", params={"after": first["cursor"]}, headers=headers).json()
    assert [r["reading_time"][:16] for r in second["readings"]] == [(START + timedelta(minutes=1)).isoformat()[:16]]


def test_the_simulate_button_needs_the_sensor_feed(client):
    headers = sign_in(client)
    assert client.post("/patients/P001/deteriorate", headers=headers).status_code == 503
    assert client.post("/patients/P002/deteriorate", headers=headers).status_code == 403


class CalmModel:
    classes_ = np.array(["Critical", "Normal", "Warning"])

    def predict_proba(self, features):
        return np.array([[0.02, 0.95, 0.03]] * len(features))


def test_a_red_flag_overrules_a_calm_model_and_says_so(client):
    client.app.state.classifier.model = CalmModel()
    for minute in range(4):
        send(client, "P001", minute, NORMAL)
    flagged = send(client, "P001", 4, {**NORMAL, "spo2": 86})
    assert flagged["status"] == "Critical" and flagged["alert"] == "opened"
    headers = sign_in(client)
    readings = client.get("/patients/P001/readings", headers=headers).json()
    assert [r["method"] for r in readings[-2:]] == ["model", "red_flag"]
    assert readings[-1]["probabilities"]["Critical"] == 0.02
    alert = open_alerts(client, headers)[0]
    assert alert["method"] == "red_flag" and alert["p_critical"] == 0.02


def test_an_alert_counts_its_critical_readings_and_names_who_acknowledged_it(client):
    headers = sign_in(client, "C01")
    for minute in range(4):
        send(client, "P001", minute, CRITICAL)
    alert = open_alerts(client, headers)[0]
    assert alert["critical_readings"] == 4 and alert["points"] >= 3
    assert alert["last_critical_at"].startswith((START + timedelta(minutes=3)).isoformat())
    done = client.post(f"/alerts/{alert['id']}/acknowledge", headers=headers).json()
    assert done["acknowledged_by_name"] == "Dr Amara Okafor"


def test_the_dashboard_sees_how_many_duplicate_late_and_impossible_readings_were_handled(client):
    headers = sign_in(client)
    for minute in [0, 1, 3]:
        send(client, "P001", minute, NORMAL)
    send(client, "P001", 3, NORMAL, message_id="P001-3")
    send(client, "P001", 2, NORMAL, message_id="P001-late")
    send(client, "P001", 4, {**NORMAL, "spo2": 127})
    handled = client.get("/patients/P001", headers=headers).json()["handled"]
    assert handled == {"duplicates": 1, "late": 1, "rejected": 1}
    summary = {p["id"]: p for p in client.get("/feed", headers=headers).json()["patients"]}
    assert summary["P001"]["handled"] == handled and summary["P001"]["feed"] == "live"


def test_recent_readings_load_each_patient_and_the_feed_carries_on_from_there(client):
    headers = sign_in(client, "C01")
    for minute in range(6):
        for patient in ["P001", "P002", "P004"]:
            send(client, patient, minute, NORMAL)
    recent = client.get("/feed/recent", params={"per_patient": 4}, headers=headers).json()
    times = {}
    for reading in recent["readings"]:
        times.setdefault(reading["patient_id"], []).append(reading["reading_time"])
    assert set(times) == {"P001", "P004"}
    assert all(len(found) == 4 and found == sorted(found) for found in times.values())
    assert times["P001"][-1].startswith((START + timedelta(minutes=5)).isoformat())
    assert recent["server_time"].endswith("Z") and len(recent["patients"]) == 20
    send(client, "P001", 6, NORMAL)
    send(client, "P002", 6, NORMAL)
    after = client.get("/feed", params={"after": recent["cursor"]}, headers=headers).json()
    assert [r["patient_id"] for r in after["readings"]] == ["P001"]


def test_the_patient_list_carries_each_patients_limits_and_who_changed_them(client):
    headers = sign_in(client, "C01")
    copd = {"spo2": {"severe_low": 87, "mild_low": 90}}
    client.put("/patients/P001/thresholds", json={"limits": copd}, headers=headers)
    patients = {p["id"]: p for p in client.get("/patients", headers=headers).json()}
    assert patients["P001"]["limits"]["spo2"] == {"severe_low": 87.0, "mild_low": 90.0}
    assert patients["P001"]["thresholds_updated_by_name"] == "Dr Amara Okafor"
    assert patients["P004"]["limits"]["spo2"] == {"severe_low": 91, "mild_low": 94}
    assert patients["P004"]["thresholds_updated_by_name"] is None


def test_an_old_database_is_refused_with_a_clear_message(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'old.db').as_posix()}")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE patients (id VARCHAR(8) PRIMARY KEY)")
    with pytest.raises(RuntimeError, match="older version"):
        make_sessions(engine)
