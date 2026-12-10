import os

# Test settings: must be set before the app is imported
os.environ["DATABASE_URL"] = "sqlite:///./test_emdt.db"
os.environ["AUTH_ENABLED"] = "false"
os.environ["MQTT_ENABLED"] = "false"
