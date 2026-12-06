INSERT INTO vehicles (vehicle_name, model, battery_capacity_kwh)
VALUES ('Test Vehicle 1', 'Powertrain Prototype A', 75.0);

INSERT INTO telemetry
    (vehicle_id, battery_soc, battery_temp_c, battery_voltage_v, speed_kmh, charging_status, recorded_at)
VALUES
    (1, 80.50, 28.5, 398.4, 42.0, 'discharging', '2026-11-22 10:00:00'),
    (1, 79.80, 29.0, 397.9, 44.5, 'discharging', '2026-11-22 10:01:00'),
    (1, 79.10, 29.6, 397.2, 41.0, 'discharging', '2026-11-22 10:02:00');