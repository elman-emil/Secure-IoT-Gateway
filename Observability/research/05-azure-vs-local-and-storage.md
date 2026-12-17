# Azure vs local, and the storage choice

## Local stand-ins (same design, different parts)
| Azure | Local |
|---|---|
| IoT Hub | Mosquitto with TLS and client certificates |
| Service Bus | RabbitMQ or the Service Bus emulator (check limits) |
| Functions | Azure Functions Core Tools or containers |
| Storage / database | Azurite, or a PostgreSQL container |
| SignalR Service | Self-hosted SignalR or emulator |
| APIM | Kong |
| Entra ID | Keycloak or Authentik |
| Azure Monitor / Application Insights | Prometheus, Grafana, Loki |

## What differs
- No Managed Identity or Azure RBAC locally, so the "no passwords" model is only fully shown in Azure.
- No IoT Hub device registry, routing or certificate management.
- Monitoring uses different tools, so dashboards need two data sources.

## Avoiding drift
1. One shared telemetry contract.
2. Configuration through environment variables.
3. One shared end-to-end test for both pipelines.

## Storage: from Tables/Blobs to SQL
The team chose SQL. Only the storage box changes: the processing Function runs INSERT statements, the API Function runs SELECT queries, and the web app sees no difference because the API is the single door. Permissions move inside the database (INSERT vs SELECT only), designed with tables, columns and an index on (vehicle_id, timestamp).

Starting schema for discussion:
```sql
vehicles(vehicle_id PK, name, created_at)
telemetry(id PK, vehicle_id FK, ts_utc, soc_percent, battery_temp_c, speed_kmh)
-- index on (vehicle_id, ts_utc)
```
Observability: watch database CPU, connection count and failed connections; consider slow-query logging later.
