# Observability

Owner: Elman. Local stack for dashboards and monitoring: **Grafana** (screens), **Prometheus** (metrics), **InfluxDB** (telemetry history), plus a telemetry simulator. Research notes behind the design are in [research/](research/).

In Azure, the same dashboards read Azure Monitor and Log Analytics (see [research/04-observability-plan.md](research/04-observability-plan.md)).

## Run it
```
cd Observability
cp .env.example .env        # then edit the values
docker compose up -d
docker compose ps
```
- Grafana: http://localhost:3000 (user `admin`, password from `.env`)
- Prometheus: http://localhost:9090
- InfluxDB: http://localhost:8086

Grafana loads its data sources and the "EMDT Overview" dashboard automatically.

## Send test data
```
cd simulator
pip install -r requirements.txt
export INFLUX_TOKEN=<same value as in .env>
python simulator.py
```
Open the dashboard and set auto-refresh to 5s.

## Stop
```
docker compose down        # keeps data
docker compose down -v     # deletes data volumes
```

## Break it (practice)
1. Stop the simulator: panels go flat with no error, which is why a "no telemetry" alert is needed.
2. `docker compose stop influxdb`: the panels show an error.
3. Start it again: data is still there because of the volumes.

## Connecting other services
Uncomment the `fastapi` and `kong` jobs in `prometheus/prometheus.yml` once those services expose `/metrics` in the same Docker network. Inside Docker use service names, not `localhost`.

## Contents
| Path | Purpose |
|---|---|
| `docker-compose.yml` | Grafana, Prometheus, InfluxDB |
| `.env.example` | Variable names with fake values (copy to `.env`, never commit it) |
| `prometheus/prometheus.yml` | Scrape targets |
| `grafana/provisioning/` | Data sources and dashboard loading |
| `grafana/dashboards/` | Dashboard JSON |
| `simulator/` | Telemetry simulator following the telemetry fields (vehicle_id, timestamp UTC, soc_percent, battery_temp_c, speed_kmh) |
| `research/` | Learning and design notes |
