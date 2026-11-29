from datetime import datetime

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint,
                        create_engine, event, inspect)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Clinician(Base):
    __tablename__ = "clinicians"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[str] = mapped_column(String(8), primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    age: Mapped[int] = mapped_column(Integer)
    risk_level: Mapped[int] = mapped_column(Integer)
    diabetic: Mapped[bool] = mapped_column(Boolean)
    conditions: Mapped[str] = mapped_column(Text)
    clinician_id: Mapped[str] = mapped_column(ForeignKey("clinicians.id"), index=True)
    last_reading_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_received_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_status: Mapped[str | None] = mapped_column(String(10), nullable=True)
    thresholds: Mapped[str | None] = mapped_column(Text, nullable=True)
    thresholds_updated_by: Mapped[str | None] = mapped_column(String(8), nullable=True)
    thresholds_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    duplicates: Mapped[int] = mapped_column(Integer, default=0)
    late_readings: Mapped[int] = mapped_column(Integer, default=0)
    rejected_readings: Mapped[int] = mapped_column(Integer, default=0)


class Reading(Base):
    __tablename__ = "readings"
    __table_args__ = (UniqueConstraint("patient_id", "reading_time"), Index("ix_readings_patient_time", "patient_id", "reading_time"))
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    message_id: Mapped[str] = mapped_column(String(100), unique=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"))
    reading_time: Mapped[datetime] = mapped_column(DateTime)
    received_at: Mapped[datetime] = mapped_column(DateTime)
    heart_rate: Mapped[float | None] = mapped_column(Float, nullable=True)
    spo2: Mapped[float | None] = mapped_column(Float, nullable=True)
    systolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    diastolic_bp: Mapped[float | None] = mapped_column(Float, nullable=True)
    temperature: Mapped[float | None] = mapped_column(Float, nullable=True)
    glucose: Mapped[float | None] = mapped_column(Float, nullable=True)
    rejected: Mapped[str] = mapped_column(String(120), default="")
    late: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(10))
    method: Mapped[str] = mapped_column(String(10))
    p_normal: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_warning: Mapped[float | None] = mapped_column(Float, nullable=True)
    p_critical: Mapped[float | None] = mapped_column(Float, nullable=True)
    points: Mapped[int] = mapped_column(Integer)
    scores: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(10))


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), index=True)
    clinician_id: Mapped[str] = mapped_column(ForeignKey("clinicians.id"), index=True)
    reading_id: Mapped[int] = mapped_column(ForeignKey("readings.id"))
    opened_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)
    vitals: Mapped[str] = mapped_column(Text)
    failing: Mapped[str] = mapped_column(Text)
    method: Mapped[str] = mapped_column(String(10), default="model")
    p_critical: Mapped[float | None] = mapped_column(Float, nullable=True)
    critical_readings: Mapped[int] = mapped_column(Integer, default=1)
    last_critical_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    state: Mapped[str] = mapped_column(String(10), index=True)
    normal_streak: Mapped[int] = mapped_column(Integer, default=0)
    acknowledged_by: Mapped[str | None] = mapped_column(String(8), nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    escalated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ThresholdChange(Base):
    __tablename__ = "threshold_changes"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), index=True)
    clinician_id: Mapped[str] = mapped_column(ForeignKey("clinicians.id"))
    changed_at: Mapped[datetime] = mapped_column(DateTime)
    before: Mapped[str] = mapped_column(Text)
    after: Mapped[str] = mapped_column(Text)


class AuthSession(Base):
    __tablename__ = "sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    clinician_id: Mapped[str] = mapped_column(ForeignKey("clinicians.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class AccessLog(Base):
    __tablename__ = "access_log"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    clinician_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    patient_id: Mapped[str | None] = mapped_column(String(8), nullable=True)
    action: Mapped[str] = mapped_column(String(40))
    allowed: Mapped[bool] = mapped_column(Boolean)
    at: Mapped[datetime] = mapped_column(DateTime)


def make_engine(url):
    sqlite = url.startswith("sqlite")
    engine = create_engine(url, connect_args={"check_same_thread": False} if sqlite else {})
    if sqlite:
        @event.listens_for(engine, "connect")
        def pragmas(connection, _record):
            cursor = connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA busy_timeout=5000")
            cursor.close()
    return engine


def make_sessions(engine):
    Base.metadata.create_all(engine)
    found = inspect(engine)
    for table in Base.metadata.sorted_tables:
        missing = {column.name for column in table.columns} - {column["name"] for column in found.get_columns(table.name)}
        if missing:
            raise RuntimeError(f"The database was made by an older version of Smart Vitals ({table.name} has no "
                               f"{', '.join(sorted(missing))}). Delete the database file and start again.")
    return sessionmaker(bind=engine, expire_on_commit=False)
