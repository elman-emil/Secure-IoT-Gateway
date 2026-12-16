# Secure-IoT-Gateway

Team members:
- Elman Emil- Scrum master
- Praful Sharma
- Waltteri Jokinen
- Aliyyu Zen-Abdeen
- Camelia Zameni

# Secure IoT Gateway

A containerized, Zero-Trust Machine-to-Machine (M2M) IoT telemetry and command pipeline that runs on Docker. It is a local lab that mirrors an **Azure IoT Hub → Azure Digital Twins / API Management** architecture.

Connected vehicles (`car-01`, `car-02`) stream telemetry to backend workers and receive commands back, while human operators and dashboards reach backend services through a separate, locked-down HTTP perimeter. Every connection is authenticated with short-lived **RS256 JWTs** issued by a central identity provider.

> **Prerequisites:** Docker Desktop, Python 3, and comfort with PowerShell. Run the infrastructure setup on a **clean Docker environment**.

![Architecture](IoT-Pipeline-Documentation/Screenshot%202026-12-16%20145832.png)

---

## Repository Structure

The repo is split into three parts: **infrastructure** (`Docker/`), **documentation** (`IoT-Pipeline-Documentation/`), and the **application layer** (`Phy-data & Fast API/`).

```text
Secure-IoT-Gateway/
├── README.md                          
├── .gitignore
│
├── Docker/                            # ── Infrastructure ──
│   ├── .gitignore
│   ├── docker-compose.yml             # Container definitions
│   ├── kong.yml                       # Kong declarative config (routes, plugins, consumers)
│   └── public_key.pem                 # Authentik RSA public key used by Kong to verify JWTs
│
├── IoT-Pipeline-Documentation/        # ── Documentation ──
│   ├── MASTER-GUIDE.md                # Full start-to-end setup, integration, and usage guide
│   └── Screenshot 2026-12-16 145832.png   # Architecture diagram
│
└── Phy-data & Fast API/               # ── Application layer ──
    ├── README.md                      # Application README
    ├── README-phy.md                  # Physical-data README
    ├── main.py                        # FastAPI backend entry point
    ├── forwarder.py                   # Telemetry forwarder
    ├── Physical-Data.py               # Physical vehicle data handling
    ├── ev_telemetry.csv               # Telemetry data (CSV)
    ├── ev_telemetry.db                # Telemetry storage (SQLite)
    ├── .forwarder_pos                 # Forwarder progress marker
    ├── static/                        # Static assets served by the app
    ├── fastAPI EMDT                   # FastAPI reference file
    └── requirement.txt                # Python dependencies
```

| Path | Purpose |
| :--- | :--- |
| [`Docker/`](./Docker/) | Everything needed to run the gateway stack. Holds the Compose file, the Kong declarative config, and the public key Kong uses to validate Authentik tokens. |
| [`IoT-Pipeline-Documentation/`](./IoT-Pipeline-Documentation/) | The **master guide** plus the architecture diagram. |
| [`Phy-data & Fast API/`](./Phy-data%20%26%20Fast%20API/) | The Python application: the FastAPI backend, the telemetry forwarder, and the physical-data scripts and datasets. |

---

## Architecture at a Glance

The project uses a **dual-gateway** design: one perimeter for HTTP/REST traffic and one for MQTT traffic. Both trust the same identity provider.

| Perimeter | Component | Protects | Auth Method |
| :--- | :--- | :--- | :--- |
| **HTTP / REST** | **Kong Gateway** | Human operators, web dashboards, and internal backend services (FastAPI / storage) | RS256 OAuth2 JWTs + rate limiting |
| **MQTT** | **EMQX Broker** (port `8883`) | Vehicles ↔ backend ingestion/command workers | TLS 1.2/1.3 + RS256 JWTs + directional topic ACLs |
| **Identity** | **Authentik** | Issues all tokens | Separate OAuth2 Providers per perimeter, per-device Service Accounts and App Passwords |

**Providers in Authentik**

* `Kong-IoT-Provider` issues tokens for the HTTP side.
* `EMQX MQTT Broker` issues tokens for the MQTT side, with the `mqtt` scope injecting each device's ACL.

---

## Service Ports

| Service | Port | Purpose |
| :--- | :--- | :--- |
| Kong Proxy | `8000` | HTTP API entry point |
| Kong Admin API / GUI | `8001` / `8002` | Gateway administration |
| Authentik | `9000` (HTTP), `9443` (HTTPS) | Identity provider and admin UI |
| EMQX MQTTS | `8883` | Encrypted MQTT for vehicles |
| EMQX Dashboard | `18083` | Broker administration (default `admin` / `public`, change on first login) |
| EMQX plaintext MQTT / WebSocket | `1883` / `8083` | Diagnostics only; disable in production |

---

## Getting Started

### 1. Infrastructure (`Docker/`)

Follow [`IoT-Pipeline-Documentation/MASTER-GUIDE.md`](./IoT-Pipeline-Documentation/MASTER-GUIDE.md) for exact commands. The sequence is:

1. **Create the shared network.** Run `docker network create docker_default` once.
2. **Install Kong.** Run in DB-less mode with a smoke-test config to verify routing, `401` rejection, and `429` throttling.
3. **Install Authentik.** Generate `.env` secrets, start the stack, and create the `akadmin` account at `http://localhost:9000/if/flow/initial-setup/`.
4. **Install EMQX.** Run with a persistent volume and pinned node name, generate a local Root CA and SAN broker certificate, and enable TLS on port `8883`.
5. **Connect Kong ↔ Authentik.** Create `Kong-IoT-Provider`, export Authentik's public key to `public_key.pem`, and switch Kong to the `jwt` plugin. The consumer key must match the token's `iss` claim exactly.
6. **Provision devices.** Create Service Accounts and App Passwords for `car-01`, `car-02`, and the backend worker (`digital-twin-backend`, member of `iot-backend-services`).
7. **Connect EMQX ↔ Authentik.** Add the `mqtt` Scope Mapping, create the `EMQX MQTT Broker` provider, and point EMQX's JWT authenticator at Authentik's JWKS endpoint. Set the authorization **No Match Action** to `deny`.
8. **Test.** Fetch a device JWT, decode it to confirm the ACL, and run the MQTTS pub/sub and spoofing tests with `paho-mqtt`.

### 2. Application (`Phy-data & Fast API/`)

```powershell
cd ".\Phy-data & Fast API"
pip install -r requirement.txt
```

See [`Phy-data & Fast API/README.md`](./Phy-data%20%26%20Fast%20API/README.md) for running the backend and forwarder, and [`README-phy.md`](./Phy-data%20%26%20Fast%20API/README-phy.md) for the physical-data component.

---

## How Access Control Works

**HTTP path (Kong)**
1. A client requests a JWT from Authentik using the `Kong-IoT-Provider` client ID and credentials.
2. The client calls Kong with `Authorization: Bearer <token>`.
3. Kong verifies the RS256 signature and `exp`, applies rate limiting (60 requests/min), then forwards to the backend.

**MQTT path (EMQX)**
1. A device requests a JWT with scope `openid mqtt`. Authentik injects an `acl` claim based on the device's username.
2. The device connects to `8883` over TLS, using the JWT as the MQTT password.
3. EMQX validates the token against Authentik's JWKS and enforces the ACL.

**Topic permissions**

| Identity | Can Publish | Can Subscribe |
| :--- | :--- | :--- |
| Vehicle (e.g. `car-01`) | `vehicles/car-01/telemetry/#` | `vehicles/car-01/commands/#` |
| Backend worker | `vehicles/+/commands/#` | `vehicles/+/telemetry/#` |
| Everyone | Everything else is **denied** | Everything else is **denied** |

Because ACLs are generated from the username, **onboarding a new vehicle needs no EMQX restarts or static ACL edits**. Create the Service Account and App Password, and it works.

---

## Verifying the Pipeline

* **Kong:** a request without a token returns `401`. A valid Authentik JWT returns `200`.
* **Authentik:** `http://localhost:9000/-/health/live/` returns `200`, and each provider's `/jwks/` endpoint returns a non-empty `keys` array.
* **EMQX:** the `openssl s_client` handshake shows `TLSv1.3` (or `1.2`) with `Verification: OK`.
* **Isolation test:** `car-01` publishing to `vehicles/car-02/telemetry/...` is rejected (not authorized).

---

## Common Troubleshooting

Full details are in the master guide. The most frequent issues:

| Symptom | Likely Cause |
| :--- | :--- |
| Kong exits immediately on startup | `CRLF` line endings in `kong.yml` or `docker-compose.yml`. Convert to `LF`. |
| `docker compose` finds no config file | Wrong working directory. `cd` into the folder containing `docker-compose.yml`. |
| Authentik `password authentication failed` | `.env` changed after DB init. Run `docker compose down -v` and start again. |
| JWKS returns `{"keys": []}` | No **Signing Key** set on the provider. Select `authentik Self-signed Certificate`. |
| Kong: `No credentials found for given 'iss'` | `jwt_secrets[].key` doesn't exactly match the token `iss` (including trailing `/`). |
| `invalid_grant` on token request | Token wasn't created with Intent **App password**, or the PowerShell password wasn't single-quoted. |
| EMQX cert signing fails (`bad ip address`) | PowerShell stripped `\n`. Write `san.ext` with a single `echo`. |
| `paho-mqtt` hangs on `wait_for_publish()` | Missing `loop_start()`, expired JWT, or no `timeout`. |

---

## Going to Production

| Local Lab | Azure Equivalent |
| :--- | :--- |
| EMQX Broker (`8883`) | Azure IoT Hub |
| Kong API Gateway | Azure API Management |
| FastAPI Backend | Azure App Service / Functions |
| Authentik (RS256 OIDC) | Microsoft Entra ID / IoT Hub DPS |
| Local Root CA | DigiCert Global Root G2 / Let's Encrypt |

**Vehicle connectivity:** an onboard Telematics Control Unit (TCU) reads CAN bus frames, serializes them to JSON, and streams them over an outbound 4G/5G TLS connection. Outbound keepalives (`PINGREQ` every 30-60 s) get through carrier NAT, and local store-and-forward buffering (e.g. SQLite) covers dead zones.

**Hardening checklist**
* Move to **mutual TLS** with private keys held in a TPM or IoT eSIM.
* Bind MQTT `clientid` to the JWT `sub`/username to prevent client ID hijacking.
* Shorten JWT lifetimes to **15-30 minutes** and automate token refresh on the TCU.
* Disable plaintext ports (`1883`, `8083`) and restrict admin interfaces (`18083`, `9000`, `8001`) to a VPN or private subnet.
* Enforce strict validation and vehicle ownership checks in FastAPI.

---

## Security Notes

* Never commit `.env`, `ca.key`, `emqx.key`, or any App Password. Keep them covered by the `.gitignore` files at the repo root and in `Docker/`.
* `public_key.pem` is a public key and is safe to commit.
* Never distribute `ca.key` or `emqx.key` to vehicles. Only `ca.crt` goes on devices.
* Change the default EMQX dashboard password on first login.

---

## Documentation

* **Infrastructure setup** (Docker, Authentik, Kong, EMQX): [`MASTER-GUIDE.md`](./IoT-Pipeline-Documentation/MASTER-GUIDE.md)
* **Physical vehicle data:** [`Phy-data & Fast API/README-phy.md`](./Phy-data%20%26%20Fast%20API/README-phy.md)