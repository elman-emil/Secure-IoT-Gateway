INSERT INTO vehicles (vehicle_name, model, battery_capacity_kwh)
VALUES ('Test Vehicle 1', 'Powertrain Prototype A', 75.0);

INSERT INTO telemetry
    (vehicle_id, battery_soc, state, latitude, longitude, recorded_at)
VALUES
    (1, 80.50, 'driving', 60.169900, 24.938400, '2026-11-22 10:00:00'),
    (1, 79.80, 'driving', 60.171200, 24.941000, '2026-11-22 10:01:00'),
    (1, 79.10, 'idle',    60.172500, 24.943500, '2026-11-22 10:02:00');