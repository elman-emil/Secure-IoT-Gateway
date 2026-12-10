"""MQTT connection: listens for car telemetry and publishes commands.

Topics:
  vehicles/<vehicle_id>/telemetry  car -> API   (JSON like POST /telemetry)
  vehicles/<vehicle_id>/commands   API -> car
Only active when MQTT_ENABLED=true.
"""
import json
import logging
import ssl

from pydantic import ValidationError

from app.config import settings
from app.database import SessionLocal
from app.schemas import TelemetryIn
from app.services import save_telemetry

log = logging.getLogger("emdt.mqtt")
_client = None


def _on_connect(client, userdata, flags, reason_code, properties=None):
    if reason_code == 0:
        client.subscribe(settings.mqtt_telemetry_topic, qos=1)
        log.info("MQTT connected, subscribed to %s", settings.mqtt_telemetry_topic)
    else:
        log.error("MQTT connection failed: %s", reason_code)


def _on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        # The vehicle id in the topic must match the one in the message
        topic_vehicle = msg.topic.split("/")[1]
        payload.setdefault("vehicle_id", topic_vehicle)
        if payload["vehicle_id"] != topic_vehicle:
            log.warning("Rejected: vehicle_id does not match topic %s", msg.topic)
            return
        data = TelemetryIn.model_validate(payload)
    except (ValueError, IndexError, ValidationError) as exc:
        log.warning("Rejected bad message on %s: %s", msg.topic, exc)
        return

    db = SessionLocal()
    try:
        save_telemetry(db, data)
    finally:
        db.close()


def start() -> None:
    global _client
    if not settings.mqtt_enabled:
        return
    import paho.mqtt.client as mqtt

    _client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="emdt-fastapi")
    if settings.mqtt_username:
        _client.username_pw_set(settings.mqtt_username, settings.mqtt_password)
    if settings.mqtt_tls:
        _client.tls_set(ca_certs=settings.mqtt_ca_file or None, tls_version=ssl.PROTOCOL_TLS_CLIENT)
    _client.on_connect = _on_connect
    _client.on_message = _on_message
    _client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
    _client.loop_start()


def stop() -> None:
    if _client is not None:
        _client.loop_stop()
        _client.disconnect()


def publish_command(vehicle_id: str, command: dict) -> bool:
    """Returns True when the command was handed to the MQTT broker."""
    if _client is None or not _client.is_connected():
        return False
    result = _client.publish(f"vehicles/{vehicle_id}/commands", json.dumps(command), qos=1)
    return result.rc == 0
