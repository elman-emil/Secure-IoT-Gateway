"""App settings, read from environment variables (or a .env file)."""
import os

from dotenv import load_dotenv

load_dotenv()


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Settings:
    app_name: str = "EMDT Digital Twin API"
    version: str = "1.0.0"

    # Database: SQLite by default so the API runs with no setup.
    # For PostgreSQL use: postgresql+psycopg://emdt:emdt@localhost:5432/emdt
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./emdt.db")

    # Which websites (frontend/dashboard) may call the API from a browser.
    cors_origins: list[str] = [
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://localhost:5173").split(",")
        if o.strip()
    ]

    # Authentication (JWT from Authentik / Keycloak). Off by default for local work.
    auth_enabled: bool = _bool("AUTH_ENABLED", False)
    jwks_url: str = os.getenv("JWKS_URL", "")
    jwt_issuer: str = os.getenv("JWT_ISSUER", "")
    jwt_audience: str = os.getenv("JWT_AUDIENCE", "")
    # Roles allowed to send commands to the car
    command_roles: set[str] = {
        r.strip() for r in os.getenv("COMMAND_ROLES", "admin,operator").split(",") if r.strip()
    }

    # MQTT (car -> broker -> this API). Off by default.
    mqtt_enabled: bool = _bool("MQTT_ENABLED", False)
    mqtt_host: str = os.getenv("MQTT_HOST", "localhost")
    mqtt_port: int = int(os.getenv("MQTT_PORT", "1883"))
    mqtt_username: str = os.getenv("MQTT_USERNAME", "")
    mqtt_password: str = os.getenv("MQTT_PASSWORD", "")
    mqtt_tls: bool = _bool("MQTT_TLS", False)
    mqtt_ca_file: str = os.getenv("MQTT_CA_FILE", "")
    mqtt_telemetry_topic: str = os.getenv("MQTT_TELEMETRY_TOPIC", "vehicles/+/telemetry")


settings = Settings()
