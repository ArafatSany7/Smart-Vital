import json
from datetime import datetime, timezone

import pandas as pd
from pydantic import BaseModel, Field, ValidationError
from sqlalchemy import and_, or_, select
from sqlalchemy.exc import IntegrityError

from app import alerts, thresholds
from app.classify import as_frame
from app.db import Patient, Reading
from src.cleaning import check_range

VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]
ALWAYS_MEASURED = ["heart_rate", "spo2", "systolic_bp", "temperature"]


class ReadingMessage(BaseModel):
    message_id: str = Field(min_length=1, max_length=100)
    patient_id: str = Field(min_length=1, max_length=8)
    reading_time: datetime
    heart_rate: float | None = None
    spo2: float | None = None
    systolic_bp: float | None = None
    diastolic_bp: float | None = None
    temperature: float | None = None
    glucose: float | None = None


def utc_naive(moment):
    if moment.tzinfo is not None:
        moment = moment.astimezone(timezone.utc).replace(tzinfo=None)
    return moment


def now_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def history_rows(session, patient_id, before, limit):
    rows = session.execute(
        select(Reading.reading_time, *[getattr(Reading, v) for v in VITALS])
        .where(Reading.patient_id == patient_id, Reading.reading_time < before)
        .order_by(Reading.reading_time.desc()).limit(limit)).all()
    return [list(row) for row in reversed(rows)]


def ingest(session, message, classifier, history_readings=10, source="mqtt", now=None):
    now = now or now_utc()
    try:
        data = ReadingMessage.model_validate(message)
    except ValidationError as problem:
        return {"outcome": "invalid", "detail": problem.errors(include_url=False)[0]["msg"]}
    patient = session.get(Patient, data.patient_id)
    if patient is None:
        return {"outcome": "unknown_patient", "patient_id": data.patient_id}
    reading_time = utc_naive(data.reading_time)
    seen = session.scalar(select(Reading.id).where(or_(
        Reading.message_id == data.message_id,
        and_(Reading.patient_id == patient.id, Reading.reading_time == reading_time))))
    if seen is not None:
        patient.duplicates += 1
        session.commit()
        return {"outcome": "duplicate", "reading_id": seen}
    values = {name: getattr(data, name) for name in VITALS}
    if not patient.diabetic:
        values["glucose"] = None
    cleaned_frame, rejected_frame = check_range(pd.DataFrame([values], dtype=float))
    cleaned = {name: (None if pd.isna(v) else float(v)) for name, v in cleaned_frame.iloc[0].items()}
    rejected = [name for name, bad in rejected_frame.iloc[0].items() if bad]
    late = patient.last_reading_at is not None and reading_time <= patient.last_reading_at
    rows = history_rows(session, patient.id, reading_time, history_readings) + [
        [reading_time] + [cleaned[name] for name in VITALS]]
    custom = thresholds.load(patient.thresholds)
    result = classifier.classify(as_frame(rows, patient.risk_level, patient.diabetic, patient.id), custom)
    probabilities = result.get("probabilities") or {}
    reading = Reading(message_id=data.message_id, patient_id=patient.id, reading_time=reading_time, received_at=now,
                      rejected=",".join(rejected), late=late, status=result["status"], method=result["method"],
                      p_normal=probabilities.get("Normal"), p_warning=probabilities.get("Warning"),
                      p_critical=probabilities.get("Critical"), points=result["points"],
                      scores=json.dumps(result["scores"]), source=source, **cleaned)
    session.add(reading)
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        patient = session.get(Patient, data.patient_id)
        patient.duplicates += 1
        session.commit()
        return {"outcome": "duplicate"}
    event = None
    patient.last_received_at = now
    patient.late_readings += int(late)
    patient.rejected_readings += int(bool(rejected))
    if not late:
        patient.last_reading_at = reading_time
        patient.last_status = result["status"]
        measured = ALWAYS_MEASURED + (["glucose"] if patient.diabetic else [])
        incomplete = any(cleaned[name] is None for name in measured)
        event = alerts.update(session, patient, reading, result, incomplete, now)
    session.commit()
    return {"outcome": "stored", "reading_id": reading.id, "status": result["status"], "late": late,
            "rejected": rejected, "alert": event}
