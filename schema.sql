DROP TABLE IF EXISTS telemetry;
DROP TABLE IF EXISTS vehicles;

CREATE TABLE vehicles (
    vehicle_id            SERIAL PRIMARY KEY,
    vehicle_name          VARCHAR(100) NOT NULL,
    model                 VARCHAR(100),
    battery_capacity_kwh  NUMERIC,
    status                VARCHAR(20)  NOT NULL DEFAULT 'active',
    registered_at         TIMESTAMP    NOT NULL DEFAULT NOW()
);

CREATE TABLE telemetry (
    telemetry_id       SERIAL PRIMARY KEY,
    vehicle_id         INTEGER NOT NULL REFERENCES vehicles(vehicle_id),
    battery_soc        NUMERIC(5,2) CHECK (battery_soc BETWEEN 0 AND 100),
    battery_temp_c     NUMERIC(5,2),
    battery_voltage_v  NUMERIC(6,2),
    speed_kmh          NUMERIC(6,2) CHECK (speed_kmh >= 0),
    charging_status    VARCHAR(20),
    recorded_at        TIMESTAMP NOT NULL DEFAULT NOW()
);