import json
from datetime import timedelta

from sqlalchemy import select

from app.db import Alert

RECOVERY_READINGS = 3


def open_alert(session, patient_id):
    return session.scalar(select(Alert).where(Alert.patient_id == patient_id, Alert.state == "open"))


def update(session, patient, reading, result, incomplete, now):
    alert = open_alert(session, patient.id)
    status = result["status"]
    if alert is None:
        if status != "Critical":
            return None
        vitals = {name: getattr(reading, name) for name in
                  ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]}
        p_critical = (result.get("probabilities") or {}).get("Critical")
        alert = Alert(patient_id=patient.id, clinician_id=patient.clinician_id, reading_id=reading.id,
                      opened_at=reading.reading_time, created_at=now, updated_at=now, vitals=json.dumps(vitals),
                      failing=json.dumps(result["scores"]), method=result["method"], p_critical=p_critical,
                      critical_readings=1, last_critical_at=reading.reading_time, state="open", normal_streak=0)
        session.add(alert)
        return "opened"
    if status == "Critical":
        alert.critical_readings += 1
        alert.last_critical_at = reading.reading_time
    if status in ("Critical", "Warning"):
        alert.normal_streak = 0
    elif not incomplete:
        alert.normal_streak += 1
    alert.updated_at = now
    if alert.normal_streak >= RECOVERY_READINGS:
        alert.state = "resolved"
        alert.resolved_at = now
        return "resolved"
    return None


def escalate_due(session, now, after_seconds):
    cutoff = now - timedelta(seconds=after_seconds)
    due = session.scalars(select(Alert).where(Alert.state == "open", Alert.acknowledged_at.is_(None),
                                              Alert.escalated_at.is_(None), Alert.created_at <= cutoff)).all()
    for alert in due:
        alert.escalated_at = now
        alert.updated_at = now
    session.commit()
    return len(due)


def acknowledge(session, alert, clinician_id, now):
    if alert.acknowledged_at is None:
        alert.acknowledged_by = clinician_id
        alert.acknowledged_at = now
        alert.updated_at = now
    session.commit()
    return alert
