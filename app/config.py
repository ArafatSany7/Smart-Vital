import os
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Settings:
    database_url: str
    model_path: Path
    seed_path: Path
    demo_password: str
    device_key: str
    mqtt_enabled: bool
    mqtt_host: str
    mqtt_port: int
    readings_topic: str
    control_topic: str
    escalate_after_seconds: float
    escalation_check_seconds: float
    delayed_after_seconds: float
    offline_after_seconds: float
    session_hours: float
    history_readings: int
    allowed_origins: tuple

    def with_changes(self, **changes):
        return replace(self, **changes)


def read_env_file(path):
    values = {}
    if not path.exists():
        return values
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def load_settings(env_file=ROOT / ".env"):
    file_values = read_env_file(env_file)

    def get(name, default):
        return os.environ.get(name, file_values.get(name, default))

    return Settings(
        database_url=get("SMARTVITALS_DATABASE_URL", f"sqlite:///{(ROOT / 'data' / 'smartvitals.db').as_posix()}"),
        model_path=Path(get("SMARTVITALS_MODEL_PATH", str(ROOT / "models" / "vitals_model.joblib"))),
        seed_path=Path(get("SMARTVITALS_SEED_PATH", str(ROOT / "app" / "seed" / "roster.json"))),
        demo_password=get("SMARTVITALS_DEMO_PASSWORD", ""),
        device_key=get("SMARTVITALS_DEVICE_KEY", ""),
        mqtt_enabled=get("SMARTVITALS_MQTT_ENABLED", "true").lower() == "true",
        mqtt_host=get("SMARTVITALS_MQTT_HOST", "localhost"),
        mqtt_port=int(get("SMARTVITALS_MQTT_PORT", "1883")),
        readings_topic=get("SMARTVITALS_READINGS_TOPIC", "smartvitals/readings/+"),
        control_topic=get("SMARTVITALS_CONTROL_TOPIC", "smartvitals/control/{patient_id}"),
        escalate_after_seconds=float(get("SMARTVITALS_ESCALATE_AFTER_SECONDS", "45")),
        escalation_check_seconds=float(get("SMARTVITALS_ESCALATION_CHECK_SECONDS", "5")),
        delayed_after_seconds=float(get("SMARTVITALS_DELAYED_AFTER_SECONDS", "10")),
        offline_after_seconds=float(get("SMARTVITALS_OFFLINE_AFTER_SECONDS", "30")),
        session_hours=float(get("SMARTVITALS_SESSION_HOURS", "8")),
        history_readings=int(get("SMARTVITALS_HISTORY_READINGS", "10")),
        allowed_origins=tuple(o.strip() for o in get("SMARTVITALS_ALLOWED_ORIGINS", "http://localhost:3000").split(",")
                              if o.strip()),
    )
