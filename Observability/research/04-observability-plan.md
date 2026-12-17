# Observability plan

## What to watch (Azure)
| Component | Signal | Why |
|---|---|---|
| IoT Hub | Telemetry messages received, send failures, connected devices | Is data arriving? |
| Service Bus | Active message count, dead-letter count | Backlog and bad data |
| Functions | Executions, failures, duration | Processing health |
| Database | CPU, connections, failed connections, storage | Capacity and errors |
| APIM | Requests, 4xx/5xx, latency | Query path health |
| SignalR | Connections, messages | Live path health |

## Alerts
1. No telemetry received for N minutes (a silent failure; the panel just goes flat).
2. Dead-letter count above 0.
3. Queue length growing for N minutes.
4. Function failure rate above a threshold.
5. APIM 5xx rate above a threshold.
6. Budget alert on the resource group.

## Dashboards
- v1: service up/down, message rate, queue length, dead-letter count, error rate, p95 latency.
- v2: per-component detail and cost.
- A correlation ID (APIM -> Functions) lets one request be followed end to end.

## Connecting Grafana
**Local Grafana reading Azure (Azure Monitor data source):**
1. Create an app registration in Entra ID and a client secret.
2. Give it the Monitoring Reader role on the resource group (needs the engineer).
3. In Grafana add the Azure Monitor data source with tenant ID, client ID and secret.
4. Use the Log Analytics option for KQL queries.
Keep the secret in `.env`, never in Git.

**Local Grafana reading a local pipeline:** Prometheus for metrics, InfluxDB for telemetry, Loki for logs later. Inside Docker use service names, not `localhost`.

Azure Managed Grafana exists but costs money and needs permissions.

## Starter KQL (adjust table and column names to your diagnostic settings)
Function failures per hour:
```kql
requests
| where timestamp > ago(24h) and success == false
| summarize failures = count() by name, bin(timestamp, 1h)
```
Exceptions by type:
```kql
exceptions
| where timestamp > ago(24h)
| summarize count() by type, outerMessage
| order by count_ desc
```
p95 duration:
```kql
requests
| where timestamp > ago(24h)
| summarize p95 = percentile(duration, 95) by name, bin(timestamp, 15m)
```

## Lessons from the local sandbox
- Stopping the simulator leaves the panels flat with no error, so absence of data needs its own alert.
- Containers reach each other by service name.
- Volumes keep data when a container restarts; deleting the volume deletes the data.
