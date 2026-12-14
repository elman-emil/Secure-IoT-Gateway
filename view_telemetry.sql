SELECT v.vehicle_name, v.model, t.battery_soc, t.state,
       t.latitude, t.longitude, t.recorded_at
FROM telemetry t
JOIN vehicles v ON t.vehicle_id = v.vehicle_id
ORDER BY t.recorded_at;