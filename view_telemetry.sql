SELECT v.vehicle_name, v.model, t.battery_soc, t.battery_temp_c, t.battery_voltage_v,
       t.speed_kmh, t.charging_status, t.recorded_at
FROM telemetry t
JOIN vehicles v ON t.vehicle_id = v.vehicle_id
ORDER BY t.recorded_at;