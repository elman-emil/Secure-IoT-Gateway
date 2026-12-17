# Azure pipeline components

Flow: Data source -> IoT Hub -> Service Bus -> Processing Functions -> Database + SignalR -> Web app. History is requested through APIM -> API Function -> Database.

## IoT Hub (front door)
- Device identity registry: every vehicle is registered; unknown devices are refused.
- Authentication: per-device SAS key, X.509 certificate, or CA-signed certificates. Our design uses certificates.
- Message routing sends accepted messages to endpoints such as Service Bus (a custom endpoint plus a routing rule).
- Tiers: Free (small daily message quota), Basic, Standard. Basic lacks cloud-to-device features, which a read-only system does not need.
- When Service Bus is an IoT Hub endpoint, the queue generally cannot have sessions or duplicate detection enabled. Verify in current documentation.
- IoT Hub "device twin" (JSON properties per device) is not Azure Digital Twins and not our project's Digital Twin.

## Service Bus (conveyor belt)
- Queue: one consumer gets each message. Topic: many subscribers each get a copy.
- Peek-lock: the receiver gets a copy and the message is locked, not deleted. On success the receiver completes it and the queue deletes it. On failure or crash the lock expires and the message returns to the queue.
- Max delivery count (default 10): after that many failed attempts the message moves to the dead-letter queue (DLQ), so one bad message cannot block the rest.
- TTL: how long a message may wait before expiring.
- Useful metrics: active message count (queue length) and dead-letter count.

## Processing Functions
- A Service Bus trigger runs the Function per message.
- Jobs: validate against the telemetry schema, decode CAN data (raw bytes to numbers using a decoding table), normalize (units, UTC time), calculate derived values (e.g. power = voltage x current).
- Identity-based connection: the Function's Managed Identity has the Data Receiver role, no connection string.
- At-least-once delivery means a message can arrive twice, so processing must be safe to repeat (for example a deterministic key per reading).
- Hosting plans: Consumption or Flex Consumption (pay per run), Premium (no cold starts, higher cost). Each Function app also needs its own storage account for internal bookkeeping.
- Application Insights gives executions, failures, duration and logs.

## Database (the "shelves")
- Team decision: SQL (PostgreSQL per the board).
- Permissions are set inside the database: INSERT for the processing Function, SELECT only for the API Function. Entra ID login lets both use Managed Identity.
- Index on (vehicle_id, timestamp) for time-based queries.
- Bills by the hour while it exists: choose a small tier and set a budget alert.

## SignalR Service (live board)
- Serverless mode: Functions publish, browsers connect to SignalR.
- Negotiate endpoint: an HTTP Function the browser calls first to get a connection URL and token. It must check the user's JWT, otherwise live data is an unauthenticated side door.
- Connection limits depend on the tier.

## APIM (reception desk)
- Policies: `validate-jwt`, rate limiting, correlation headers.
- APIM forwards to a backend. An HTTP-triggered API Function must sit behind it and read the database.
- Tiers differ in cost and provisioning time; ask the engineer what is available.

## Two kinds of Functions
| | Processing | API |
|---|---|---|
| Job | Write to the database | Read from the database |
| Trigger | Service Bus message | HTTP request |
| Database permission | INSERT | SELECT only |
| Serves | The pipeline | The web app and users |

## REST API is not a database
The database holds the data. The API is the controlled door to it: it checks identity and roles, applies limits, logs requests, and returns clean JSON, so the web app does not depend on the storage technology.

## Decoding terms
- CAN bus: the network inside a vehicle; messages are raw bytes.
- Normalize: convert everything to one standard (°C, km/h, UTC).
- Least privilege: each component gets only the permissions it needs.
