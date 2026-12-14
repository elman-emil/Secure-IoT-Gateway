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
    telemetry_id  SERIAL PRIMARY KEY,
    vehicle_id    INTEGER NOT NULL REFERENCES vehicles(vehicle_id),
    battery_soc   NUMERIC(5,2) CHECK (battery_soc BETWEEN 0 AND 100),
    state         VARCHAR(20) CHECK (state IN ('driving', 'idle', 'parked', 'charging')),
    latitude      NUMERIC(9,6) CHECK (latitude BETWEEN -90 AND 90),
    longitude     NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
    recorded_at   TIMESTAMP NOT NULL DEFAULT NOW()
);