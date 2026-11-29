import asyncio
import contextlib
import json
import logging
import threading
from contextlib import asynccontextmanager
from datetime import datetime, timedelta

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader, HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app import alerts, thresholds
from app.classify import Classifier
from app.config import load_settings
from app.db import (AccessLog, Alert, AuthSession, Clinician, Patient, Reading, ThresholdChange, make_engine,
                    make_sessions)
from app.ingest import ingest, now_utc, utc_naive
from app.mqtt import Bridge
from app.security import DUMMY_HASH, hash_password, new_token, same_secret, token_digest, verify_password

RISK_GROUPS = {1: "Low", 2: "Medium", 3: "High"}
VITALS = ["heart_rate", "spo2", "systolic_bp", "diastolic_bp", "temperature", "glucose"]
NOT_YOURS = "This patient is not on your list"
SIGN_IN = HTTPBearer(auto_error=False, description="The token from POST /auth/login")
DEVICE_KEY = APIKeyHeader(name="X-Device-Key", auto_error=False, description="The device key from the .env file")
log = logging.getLogger("smartvitals")


class LoginRequest(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


class ThresholdsRequest(BaseModel):
    limits: dict[str, dict[str, float]]


class DeteriorateRequest(BaseModel):
    readings: int = Field(30, ge=5, le=200)


def iso(moment):
    return moment.isoformat(timespec="milliseconds") + "Z" if moment else None


def seed(sessions, settings):
    with sessions() as session:
        if session.scalar(select(func.count()).select_from(Clinician)):
            return False
        if not settings.demo_password:
            raise RuntimeError("Set SMARTVITALS_DEMO_PASSWORD (see .env.example) before the first start")
        data = json.loads(settings.seed_path.read_text(encoding="utf-8"))
        for clinician in data["clinicians"]:
            session.add(Clinician(id=clinician["id"], name=clinician["name"], role=clinician["role"],
                                  email=clinician["email"].lower(), password_hash=hash_password(settings.demo_password)))
        for patient in data["patients"]:
            session.add(Patient(id=patient["id"], name=patient["name"], age=patient["age"],
                                risk_level=patient["risk_level"], diabetic=patient["diabetic"],
                                conditions="; ".join(patient["conditions"]), clinician_id=patient["clinician_id"]))
        session.commit()
        return True


def clinician_out(clinician):
    return {"id": clinician.id, "name": clinician.name, "role": clinician.role, "email": clinician.email}


def reading_out(reading):
    probabilities = None
    if reading.p_critical is not None:
        probabilities = {"Normal": reading.p_normal, "Warning": reading.p_warning, "Critical": reading.p_critical}
    return {"id": reading.id, "patient_id": reading.patient_id, "reading_time": iso(reading.reading_time),
            "received_at": iso(reading.received_at), **{name: getattr(reading, name) for name in VITALS},
            "rejected": [name for name in reading.rejected.split(",") if name], "late": reading.late,
            "status": reading.status, "method": reading.method, "probabilities": probabilities,
            "points": reading.points, "scores": json.loads(reading.scores)}


def clinician_name(session, clinician_id):
    clinician = session.get(Clinician, clinician_id) if clinician_id else None
    return clinician.name if clinician else None


def alert_out(session, alert, patient=None):
    failing = json.loads(alert.failing)
    return {"id": alert.id, "patient_id": alert.patient_id, "patient_name": patient.name if patient else None,
            "clinician_id": alert.clinician_id, "reading_id": alert.reading_id, "opened_at": iso(alert.opened_at),
            "created_at": iso(alert.created_at), "vitals": json.loads(alert.vitals), "failing": failing,
            "points": sum(item["points"] for item in failing), "method": alert.method, "p_critical": alert.p_critical,
            "critical_readings": alert.critical_readings, "last_critical_at": iso(alert.last_critical_at),
            "state": alert.state, "acknowledged_by": alert.acknowledged_by,
            "acknowledged_by_name": clinician_name(session, alert.acknowledged_by),
            "acknowledged_at": iso(alert.acknowledged_at), "escalated": alert.escalated_at is not None,
            "escalated_at": iso(alert.escalated_at), "resolved_at": iso(alert.resolved_at)}


def handled_out(patient):
    return {"duplicates": patient.duplicates, "late": patient.late_readings, "rejected": patient.rejected_readings}


def create_app(settings=None):
    settings = settings or load_settings()
    sessions = make_sessions(make_engine(settings.database_url))
    classifier = Classifier(settings.model_path)
    ingest_lock = threading.Lock()

    def handle(payload):
        with ingest_lock, sessions() as session:
            return ingest(session, payload, classifier, settings.history_readings, source="mqtt")

    bridge = Bridge(settings, handle) if settings.mqtt_enabled else None

    def run_escalation():
        with sessions() as session:
            return alerts.escalate_due(session, now_utc(), settings.escalate_after_seconds)

    async def escalation_loop():
        while True:
            await asyncio.sleep(settings.escalation_check_seconds)
            try:
                await asyncio.to_thread(run_escalation)
            except Exception:
                log.exception("escalation check failed")

    @asynccontextmanager
    async def lifespan(app):
        seed(sessions, settings)
        if bridge:
            bridge.start()
        task = asyncio.create_task(escalation_loop())
        yield
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task
        if bridge:
            bridge.stop()

    app = FastAPI(title="Smart Vitals API", version="0.4.0", lifespan=lifespan,
                  description="Ingests simulated vital signs, classifies each reading with the trained model, "
                              "stores readings and alerts, and serves the clinician dashboard. No real patient data.")
    app.state.settings, app.state.sessions, app.state.classifier, app.state.bridge = settings, sessions, classifier, bridge
    app.state.run_escalation = run_escalation
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.allowed_origins), allow_methods=["*"],
                       allow_headers=["*"])

    def get_session():
        with sessions() as session:
            yield session

    def current_clinician(credentials: HTTPAuthorizationCredentials | None = Depends(SIGN_IN),
                          session=Depends(get_session)):
        token = credentials.credentials if credentials else None
        found = session.get(AuthSession, token_digest(token)) if token else None
        if found is None or found.expires_at < now_utc():
            raise HTTPException(401, "Sign in to continue", headers={"WWW-Authenticate": "Bearer"})
        return session.get(Clinician, found.clinician_id)

    def record(session, clinician_id, patient_id, action, allowed):
        session.add(AccessLog(clinician_id=clinician_id, patient_id=patient_id, action=action, allowed=allowed,
                              at=now_utc()))
        session.commit()

    def own_patient(session, clinician, patient_id, action):
        patient = session.get(Patient, patient_id)
        allowed = patient is not None and patient.clinician_id == clinician.id
        record(session, clinician.id, patient_id[:8], action, allowed)
        if not allowed:
            raise HTTPException(403, NOT_YOURS)
        return patient

    def feed_state(patient, now):
        if patient.last_received_at is None:
            return "waiting"
        age = (now - patient.last_received_at).total_seconds()
        if age > settings.offline_after_seconds:
            return "offline"
        if age > settings.delayed_after_seconds:
            return "delayed"
        return "live"

    def latest_reading(session, patient_id):
        return session.scalar(select(Reading).where(Reading.patient_id == patient_id, Reading.late.is_(False))
                              .order_by(Reading.reading_time.desc()).limit(1))

    def patient_out(session, patient, now, open_alert=None):
        latest = latest_reading(session, patient.id)
        custom = thresholds.load(patient.thresholds)
        return {"id": patient.id, "name": patient.name, "age": patient.age, "risk_level": patient.risk_level,
                "risk_group": RISK_GROUPS[patient.risk_level], "diabetic": patient.diabetic,
                "conditions": patient.conditions.split("; ") if patient.conditions else [],
                "clinician_id": patient.clinician_id, "feed": feed_state(patient, now), "status": patient.last_status,
                "last_received_at": iso(patient.last_received_at), "handled": handled_out(patient),
                "latest": reading_out(latest) if latest else None,
                "open_alert": alert_out(session, open_alert, patient) if open_alert else None,
                "custom_thresholds": thresholds.changed(custom), "limits": thresholds.effective(custom),
                "thresholds_updated_by_name": clinician_name(session, patient.thresholds_updated_by),
                "thresholds_updated_at": iso(patient.thresholds_updated_at)}

    def summary_out(patient, now):
        return {"id": patient.id, "feed": feed_state(patient, now), "status": patient.last_status,
                "last_received_at": iso(patient.last_received_at), "handled": handled_out(patient)}

    def my_patients(session, clinician):
        return session.scalars(select(Patient).where(Patient.clinician_id == clinician.id)
                               .order_by(Patient.risk_level.desc(), Patient.id)).all()

    def my_open_alerts(session, clinician):
        rows = session.execute(select(Alert, Patient).join(Patient, Patient.id == Alert.patient_id)
                               .where(Patient.clinician_id == clinician.id, Alert.state == "open")
                               .order_by(Alert.opened_at.desc())).all()
        return [alert_out(session, a, p) for a, p in rows]

    def thresholds_out(session, patient):
        custom = thresholds.load(patient.thresholds)
        changes = session.scalars(select(ThresholdChange).where(ThresholdChange.patient_id == patient.id)
                                  .order_by(ThresholdChange.changed_at.desc()).limit(10)).all()
        return {"patient_id": patient.id, "limits": thresholds.effective(custom), "defaults": thresholds.DEFAULT_LIMITS,
                "changed": thresholds.changed(custom), "updated_by": patient.thresholds_updated_by,
                "updated_by_name": clinician_name(session, patient.thresholds_updated_by),
                "updated_at": iso(patient.thresholds_updated_at),
                "history": [{"clinician_id": c.clinician_id, "changed_at": iso(c.changed_at),
                             "before": json.loads(c.before), "after": json.loads(c.after)} for c in changes]}

    @app.get("/health")
    def health(session=Depends(get_session)):
        return {"status": "ok", "model": classifier.ready, "critical_threshold": classifier.critical_threshold,
                "mqtt": {"enabled": bridge is not None, "connected": bool(bridge and bridge.connected),
                         "messages": dict(bridge.counts) if bridge else {}},
                "readings": session.scalar(select(func.count()).select_from(Reading)),
                "open_alerts": session.scalar(select(func.count()).select_from(Alert).where(Alert.state == "open"))}

    @app.post("/auth/login")
    def login(body: LoginRequest, session=Depends(get_session)):
        clinician = session.scalar(select(Clinician).where(Clinician.email == body.email.strip().lower()))
        valid = verify_password(body.password, clinician.password_hash if clinician else DUMMY_HASH)
        if clinician is None or not valid:
            record(session, None, None, "sign in refused", False)
            raise HTTPException(401, "That email or password is not right")
        token, now = new_token(), now_utc()
        session.add(AuthSession(token_hash=token_digest(token), clinician_id=clinician.id, created_at=now,
                                expires_at=now + timedelta(hours=settings.session_hours)))
        record(session, clinician.id, None, "sign in", True)
        return {"token": token, "expires_at": iso(now + timedelta(hours=settings.session_hours)),
                "clinician": clinician_out(clinician)}

    @app.post("/auth/logout", status_code=204)
    def logout(credentials: HTTPAuthorizationCredentials | None = Depends(SIGN_IN), session=Depends(get_session),
               clinician=Depends(current_clinician)):
        found = session.get(AuthSession, token_digest(credentials.credentials))
        if found:
            session.delete(found)
        record(session, clinician.id, None, "sign out", True)

    @app.get("/me")
    def me(clinician=Depends(current_clinician)):
        return clinician_out(clinician)

    @app.get("/patients")
    def patient_list(clinician=Depends(current_clinician), session=Depends(get_session)):
        now = now_utc()
        mine = my_patients(session, clinician)
        open_alerts = {a.patient_id: a for a in session.scalars(
            select(Alert).join(Patient, Patient.id == Alert.patient_id)
            .where(Patient.clinician_id == clinician.id, Alert.state == "open")).all()}
        record(session, clinician.id, None, "list patients", True)
        return [patient_out(session, p, now, open_alerts.get(p.id)) for p in mine]

    @app.get("/patients/{patient_id}")
    def patient_detail(patient_id: str, clinician=Depends(current_clinician), session=Depends(get_session)):
        patient = own_patient(session, clinician, patient_id, "view patient")
        return patient_out(session, patient, now_utc(), alerts.open_alert(session, patient.id))

    @app.get("/patients/{patient_id}/readings")
    def patient_readings(patient_id: str, since: datetime | None = None, limit: int = Query(200, ge=1, le=2000),
                         clinician=Depends(current_clinician), session=Depends(get_session)):
        own_patient(session, clinician, patient_id, "view readings")
        query = select(Reading).where(Reading.patient_id == patient_id)
        if since is not None:
            query = query.where(Reading.reading_time > utc_naive(since))
        rows = session.scalars(query.order_by(Reading.reading_time.desc()).limit(limit)).all()
        return [reading_out(r) for r in reversed(rows)]

    @app.get("/patients/{patient_id}/alerts")
    def patient_alerts(patient_id: str, clinician=Depends(current_clinician), session=Depends(get_session)):
        patient = own_patient(session, clinician, patient_id, "view alerts")
        rows = session.scalars(select(Alert).where(Alert.patient_id == patient_id)
                               .order_by(Alert.opened_at.desc()).limit(100)).all()
        return [alert_out(session, a, patient) for a in rows]

    @app.get("/alerts")
    def alert_list(state: str | None = Query(None, pattern="^(open|resolved)$"), limit: int = Query(100, ge=1, le=500),
                   clinician=Depends(current_clinician), session=Depends(get_session)):
        query = (select(Alert, Patient).join(Patient, Patient.id == Alert.patient_id)
                 .where(Patient.clinician_id == clinician.id))
        if state:
            query = query.where(Alert.state == state)
        rows = session.execute(query.order_by(Alert.opened_at.desc()).limit(limit)).all()
        return [alert_out(session, a, p) for a, p in rows]

    @app.post("/alerts/{alert_id}/acknowledge")
    def acknowledge(alert_id: int, clinician=Depends(current_clinician), session=Depends(get_session)):
        alert = session.get(Alert, alert_id)
        patient = session.get(Patient, alert.patient_id) if alert else None
        allowed = patient is not None and patient.clinician_id == clinician.id
        record(session, clinician.id, patient.id if patient else None, "acknowledge alert", allowed)
        if not allowed:
            raise HTTPException(403, "This alert is not for one of your patients")
        return alert_out(session, alerts.acknowledge(session, alert, clinician.id, now_utc()), patient)

    @app.get("/patients/{patient_id}/thresholds")
    def get_thresholds(patient_id: str, clinician=Depends(current_clinician), session=Depends(get_session)):
        return thresholds_out(session, own_patient(session, clinician, patient_id, "view thresholds"))

    def save_thresholds(session, patient, clinician, custom):
        now = now_utc()
        before = thresholds.load(patient.thresholds)
        kept = {vital: limits for vital, limits in custom.items() if vital in thresholds.changed(custom)}
        patient.thresholds = json.dumps(kept) if kept else None
        patient.thresholds_updated_by, patient.thresholds_updated_at = clinician.id, now
        session.add(ThresholdChange(patient_id=patient.id, clinician_id=clinician.id, changed_at=now,
                                    before=json.dumps(before), after=json.dumps(kept)))
        session.commit()
        return thresholds_out(session, patient)

    @app.put("/patients/{patient_id}/thresholds")
    def put_thresholds(patient_id: str, body: ThresholdsRequest, clinician=Depends(current_clinician),
                       session=Depends(get_session)):
        patient = own_patient(session, clinician, patient_id, "change thresholds")
        try:
            thresholds.validate(body.limits)
        except ValueError as problem:
            raise HTTPException(422, str(problem))
        return save_thresholds(session, patient, clinician, body.limits)

    @app.delete("/patients/{patient_id}/thresholds")
    def reset_thresholds(patient_id: str, clinician=Depends(current_clinician), session=Depends(get_session)):
        patient = own_patient(session, clinician, patient_id, "reset thresholds")
        return save_thresholds(session, patient, clinician, {})

    @app.post("/patients/{patient_id}/deteriorate", status_code=202)
    def deteriorate(patient_id: str, body: DeteriorateRequest | None = None, clinician=Depends(current_clinician),
                    session=Depends(get_session)):
        own_patient(session, clinician, patient_id, "simulate deterioration")
        readings = (body or DeteriorateRequest()).readings
        topic = settings.control_topic.format(patient_id=patient_id)
        if bridge is None or not bridge.publish(topic, {"command": "deteriorate", "readings": readings}):
            raise HTTPException(503, "The sensor feed is not connected")
        return {"accepted": True, "patient_id": patient_id, "readings": readings}

    @app.post("/readings", status_code=202)
    def post_reading(payload: dict, device_key: str | None = Depends(DEVICE_KEY), session=Depends(get_session)):
        if not same_secret(device_key or "", settings.device_key):
            raise HTTPException(401, "Unknown device")
        with ingest_lock:
            result = ingest(session, payload, classifier, settings.history_readings, source="http")
        if result["outcome"] == "invalid":
            raise HTTPException(422, result["detail"])
        if result["outcome"] == "unknown_patient":
            raise HTTPException(404, "Unknown patient")
        return result

    @app.get("/feed")
    def feed(after: int = Query(0, ge=0), limit: int = Query(500, ge=1, le=2000),
             clinician=Depends(current_clinician), session=Depends(get_session)):
        now = now_utc()
        rows = session.scalars(select(Reading).join(Patient, Patient.id == Reading.patient_id)
                               .where(Patient.clinician_id == clinician.id, Reading.id > after)
                               .order_by(Reading.id).limit(limit)).all()
        return {"server_time": iso(now), "cursor": rows[-1].id if rows else after,
                "readings": [reading_out(r) for r in rows], "open_alerts": my_open_alerts(session, clinician),
                "patients": [summary_out(p, now) for p in my_patients(session, clinician)]}

    @app.get("/feed/recent")
    def feed_recent(per_patient: int = Query(200, ge=1, le=600), clinician=Depends(current_clinician),
                    session=Depends(get_session)):
        now = now_utc()
        cursor = session.scalar(select(func.max(Reading.id))) or 0
        ranked = (select(Reading.id, func.row_number().over(partition_by=Reading.patient_id,
                                                            order_by=Reading.reading_time.desc()).label("rank"))
                  .join(Patient, Patient.id == Reading.patient_id)
                  .where(Patient.clinician_id == clinician.id, Reading.id <= cursor).subquery())
        rows = session.scalars(select(Reading).join(ranked, ranked.c.id == Reading.id)
                               .where(ranked.c.rank <= per_patient)
                               .order_by(Reading.patient_id, Reading.reading_time)).all()
        record(session, clinician.id, None, "load recent readings", True)
        return {"server_time": iso(now), "cursor": cursor, "readings": [reading_out(r) for r in rows],
                "open_alerts": my_open_alerts(session, clinician),
                "patients": [summary_out(p, now) for p in my_patients(session, clinician)]}

    return app
