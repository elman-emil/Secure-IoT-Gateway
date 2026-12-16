# Zero-Trust M2M IoT Pipeline: Setting up Start-To-End, Integrating The Applications & How-To-Use Guide

A consolidated end-to-end guide for deploying a containerized, Zero-Trust Machine-to-Machine (M2M) IoT telemetry and command pipeline (mirroring an **Azure IoT Hub** $\rightarrow$ **Azure Digital Twins / API Management** architecture).

**NOTE: THIS GUIDE REQUIRES KNOWLEDGE AND COMFORT WITH POWERSHELL SCRIPTING LANGUAGE**

**NOTE 2: MAKE SURE YOU PERFORM THIS INSTALLATION PROCESS ON A CLEAN DOCKER ENVIRONMENT**

### Dual-Gateway/Broker Architecture

* **HTTP / REST Perimeter (Kong Gateway):** Guards the North-South HTTP boundary between human dashboard operators, web clients, and internal backend services (FastAPI / storage) using RS256 OAuth2 JWTs and rate limiting.
* **MQTT Perimeter (EMQX Broker on Port `8883`):** Guards the North-South and East-West MQTTS boundary between connected vehicles (`car-01`, `car-02`) and backend ingestion/command workers (`fastapi-worker` / `digital-twin-backend`) using TLS 1.2/1.3, RS256 JWTs, and directional topic ACLs.
* **Identity Provider (Authentik):** Issues asymmetric RS256 JWTs across isolated OAuth2 Providers (`Kong-IoT-Provider` for HTTP and `EMQX MQTT Broker` for MQTT) using per-device Service Accounts and App Passwords.

[[Screenshot 2026-12-16 145832.png]]

### Recommended Folder Structure

Keeping Kong, Authentik, and EMQX in dedicated subfolders under `Docker/` prevents `docker-compose.yml` filename collisions while sharing the single `docker_default` network:

```text
Docker/
├── authentik/
│   ├── docker-compose.yml
│   └── .env
├── kong/
│   ├── docker-compose.yml
│   └── kong.yml
└── emqx/
    └── emqx-tls/
        ├── ca.crt
        ├── emqx.crt
        └── emqx.key
```

---

## 1. Installing Kong

Kong Gateway OSS runs in **DB-less (declarative) mode** inside Docker, eliminating the need for an external PostgreSQL database for gateway routing rules.

### Step 1: Create the Shared Docker Network & `Docker/kong` Folder

Because Kong's `docker-compose.yml` references `docker_default` as an external network, create that network once up front so you can install Kong, Authentik, and EMQX in exact sequential order without network errors:

```powershell
docker network create docker_default
mkdir -Force .\Docker\kong | Out-Null
cd .\Docker\kong
```

### Step 2: Create the Initial `kong.yml` (Smoke Test Config)

Save an initial declarative configuration (`kong.yml`) in `Docker\kong\` using UTF-8 encoding and **LF** line endings to verify routing and policy enforcement before wiring up Authentik:

```yaml
_format_version: "3.0"

services:
  - name: dummy-backend
    url: https://jsonplaceholder.typicode.com
    routes:
      - name: test-route
        paths:
          - /test
    plugins:
      # 1. Require API Key for initial smoke test
      - name: key-auth
        config:
          key_names:
            - apikey
      # 2. Limit traffic to 5 requests per minute
      - name: rate-limiting
        config:
          minute: 5
          policy: local

# 3. Register a temporary test consumer
consumers:
  - username: iot-sensor-node-01
    keyauth_credentials:
      - key: my-super-secret-iot-key
```

### Step 3: Create `docker-compose.yml` & Launch Kong

Save `docker-compose.yml` in `Docker\kong\` (ensure **LF** line endings):

```yaml
services:
  kong:
    image: kong:latest
    container_name: kong-gateway
    environment:
      KONG_DATABASE: "off"
      KONG_DECLARATIVE_CONFIG: /usr/local/kong/declarative/kong.yml
      KONG_PROXY_ACCESS_LOG: /dev/stdout
      KONG_ADMIN_ACCESS_LOG: /dev/stdout
      KONG_PROXY_ERROR_LOG: /dev/stderr
      KONG_ADMIN_ERROR_LOG: /dev/stderr
      KONG_ADMIN_LISTEN: 0.0.0.0:8001
      KONG_ADMIN_GUI_LISTEN: 0.0.0.0:8002
    volumes:
      - ./kong.yml:/usr/local/kong/declarative/kong.yml
    ports:
      - "8000:8000"
      - "8001:8001"
      - "8002:8002"
    networks:
      - docker_default

networks:
  docker_default:
    external: true
```

Start Kong and verify policies using PowerShell (`curl.exe`):

```powershell
docker compose up -d

# 1. Unauthenticated request -> Expected: HTTP/1.1 401 Unauthorized
curl.exe -i http://localhost:8000/test

# 2. Invalid key -> Expected: HTTP/1.1 401 Unauthorized
curl.exe -i -H "apikey: wrong-key" http://localhost:8000/test

# 3. Valid key -> Expected: HTTP/1.1 200 OK (6th request within 1 min -> 429 Too Many Requests)
curl.exe -i -H "apikey: my-super-secret-iot-key" http://localhost:8000/test
```

> **Note:** Because Kong runs in DB-less declarative mode, you must run `docker compose restart kong` inside `Docker\kong\` every time you edit `kong.yml`.

### 1.1 Troubleshooting

* **Windows Carriage Return Line Endings (`CRLF` vs `LF`):**
  * *Symptom:* Kong container exits immediately on startup with `Exit Code 1` and `docker compose ps` shows no active port bindings.
  * *Fix:* Open `kong.yml` and `docker-compose.yml` in Visual Studio Code, click **CRLF** in the bottom-right status bar, switch both files to **LF**, and run `docker compose down && docker compose up -d`.
* **Bash Heredoc & Wrapper Pollution in PowerShell:**
  * *Symptom:* `Missing file specification after redirection operator` or YAML `BAD_SCALAR_START` errors when pasting `@'` / `Set-Content` wrappers inside YAML files.
  * *Fix:* Create YAML files directly in VS Code or use clean PowerShell Here-Strings (`@' ... '@ | Set-Content -Encoding utf8 kong.yml`) without pasting wrapper syntax into the file body.
* **Working Directory Mismatch (`no configuration file found`):**
  * *Symptom:* `docker compose up` reports no configuration file found.
  * *Fix:* `cd` into the exact subfolder (`Docker\kong`) containing `docker-compose.yml` before running Compose commands.
* **PowerShell `curl` Alias Collision:**
  * *Symptom:* Unexpected formatting or failed flags when running `curl`.
  * *Fix:* Always invoke `curl.exe` explicitly so PowerShell does not alias `curl` to `Invoke-WebRequest`.

---

## 2. Installing Authentik

Authentik runs in `Docker\authentik\` using its official PostgreSQL + Redis + Server + Worker architecture (`AUTHENTIK_TAG=2024.2.2`), attached to the shared `docker_default` network so **Kong** and **EMQX** can reach `authentik-server` internally on port `9000`.

### Step 1: Create `Docker\authentik` & Generate `.env` Secrets

```powershell
cd ..
mkdir -Force .\authentik | Out-Null
cd .\authentik

$PG_PASS = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 36 | ForEach-Object {[char]$_})
$SECRET_KEY = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 60 | ForEach-Object {[char]$_})

@"
PG_PASS=$PG_PASS
AUTHENTIK_SECRET_KEY=$SECRET_KEY
AUTHENTIK_TAG=2024.2.2
AUTHENTIK_ERROR_REPORTING__ENABLED=false
"@ | Set-Content -Encoding utf8 .env
```

### Step 2: Create Authentik `docker-compose.yml`

Save the following `docker-compose.yml` inside `Docker\authentik\` (using **LF** line endings). Defining `container_name: authentik-server` and attaching all services to `docker_default` ensures EMQX can reach `http://authentik-server:9000/application/o/mqtt-broker/jwks/` without DNS mismatches:

```yaml
services:
  postgresql:
    image: docker.io/library/postgres:16-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -d $${POSTGRES_DB} -U $${POSTGRES_USER}"]
      start_period: 20s
      interval: 30s
      retries: 5
      timeout: 5s
    volumes:
      - database:/var/lib/postgresql/data
    environment:
      POSTGRES_PASSWORD: ${PG_PASS:?database password required}
      POSTGRES_USER: ${PG_USER:-authentik}
      POSTGRES_DB: ${PG_DB:-authentik}
    env_file:
      - .env
    networks:
      - docker_default

  redis:
    image: docker.io/library/redis:alpine
    command: --save 60 1 --loglevel warning
    restart: unless-stopped
    healthcheck:
      test: ["CMD-SHELL", "redis-cli ping | grep PONG"]
      start_period: 20s
      interval: 30s
      retries: 5
      timeout: 3s
    volumes:
      - redis:/data
    networks:
      - docker_default

  server:
    image: ${AUTHENTIK_IMAGE:-ghcr.io/goauthentik/server}:${AUTHENTIK_TAG:-2024.2.2}
    container_name: authentik-server
    restart: unless-stopped
    command: server
    environment:
      AUTHENTIK_REDIS__HOST: redis
      AUTHENTIK_POSTGRESQL__HOST: postgresql
      AUTHENTIK_POSTGRESQL__USER: ${PG_USER:-authentik}
      AUTHENTIK_POSTGRESQL__NAME: ${PG_DB:-authentik}
      AUTHENTIK_POSTGRESQL__PASSWORD: ${PG_PASS}
    volumes:
      - ./media:/media
      - ./custom-templates:/templates
    env_file:
      - .env
    ports:
      - "${COMPOSE_PORT_HTTP:-9000}:9000"
      - "${COMPOSE_PORT_HTTPS:-9443}:9443"
    depends_on:
      postgresql:
        condition: service_healthy
      redis:
        condition: service_healthy
    networks:
      - docker_default

  worker:
    image: ${AUTHENTIK_IMAGE:-ghcr.io/goauthentik/server}:${AUTHENTIK_TAG:-2024.2.2}
    restart: unless-stopped
    command: worker
    environment:
      AUTHENTIK_REDIS__HOST: redis
      AUTHENTIK_POSTGRESQL__HOST: postgresql
      AUTHENTIK_POSTGRESQL__USER: ${PG_USER:-authentik}
      AUTHENTIK_POSTGRESQL__NAME: ${PG_DB:-authentik}
      AUTHENTIK_POSTGRESQL__PASSWORD: ${PG_PASS}
    user: root
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
      - ./media:/media
      - ./certs:/certs
      - ./custom-templates:/templates
    env_file:
      - .env
    depends_on:
      postgresql:
        condition: service_healthy
      redis:
        condition: service_healthy
    networks:
      - docker_default

volumes:
  database:
    driver: local
  redis:
    driver: local

networks:
  docker_default:
    external: true
```

### Step 3: Start Authentik & Complete Initial Admin Setup

1. Pull images and start the stack (PostgreSQL initializes its database schema automatically on first boot):
   ```powershell
   docker compose pull
   docker compose up -d
   ```
2. Wait ~15–20 seconds for migrations to complete, then verify the health endpoint:
   ```powershell
   curl.exe -i http://localhost:9000/-/health/live/
   ```
   * **Expected Output:** `HTTP/1.1 200 OK`
3. Open your browser to the initial setup URL to create the `akadmin` administrator account:
   ```text
   http://localhost:9000/if/flow/initial-setup/
   ```
4. Once initialized, open the Authentik Admin Interface at:
   ```text
   http://localhost:9000/if/admin/
   ```

### 2.1 Troubleshooting

* **Container Name / Internal DNS Mismatch (`authentik-server`):**
  * *Symptom:* EMQX fails to reach `http://authentik-server:9000/application/o/mqtt-broker/jwks/` because Authentik's upstream Compose template omits `container_name: authentik-server`.
  * *Fix:* Use the `docker-compose.yml` in Step 2 above (which pins `container_name: authentik-server`), or inspect active names with `docker ps --format "table {{.Names}}\t{{.Networks}}"`.
* **Visiting `http://localhost:9000/` Shows a Login Screen Instead of Setup:**
  * *Symptom:* Cannot log in on a fresh deployment because `akadmin` has not been created yet.
  * *Fix:* Navigate directly to `http://localhost:9000/if/flow/initial-setup/` to set the initial email and password for `akadmin`.
* **PostgreSQL Password Mismatch After Editing `.env`:**
  * *Symptom:* `server` or `worker` crashes with `FATAL: password authentication failed for user "authentik"`.
  * *Fix:* PostgreSQL only reads `PG_PASS` when initializing an empty `database` volume. Run `docker compose down -v` and `docker compose up -d` to reinitialize cleanly.
* **Empty `keys: []` Array on Authentik JWKS Endpoints:**
  * *Symptom:* `http://localhost:9000/application/o/<slug>/jwks/` returns `{"keys": []}`, causing RS256 signature verification to fail in Kong or EMQX.
  * *Fix:* Open the OAuth2 Provider in Authentik, expand **Advanced protocol settings**, and assign **`authentik Self-signed Certificate`** under **Signing Key**.

---

## 3. Installing EMQX

EMQX acts as the MQTTS broker on port `8883`, terminating TLS 1.2/1.3 and enforcing JWT authentication and topic ACLs.

### Step 1: Deploy EMQX with Persistent Storage & Pinned Node Name

EMQX stores dashboard-configured authenticators, listeners, and Mnesia state in `/opt/emqx/data` keyed to `EMQX_NODE_NAME`. Always mount a named volume (`emqx_data`) and pin `EMQX_NODE_NAME`:

```powershell
cd ..
mkdir -Force .\emqx | Out-Null
cd .\emqx

docker volume create emqx_data

docker run -d --name emqx `
  --network docker_default `
  --hostname emqx.local `
  -e "EMQX_NODE_NAME=emqx@emqx.local" `
  -p 1883:1883 `
  -p 8083:8083 `
  -p 8883:8883 `
  -p 18083:18083 `
  -v emqx_data:/opt/emqx/data `
  emqx/emqx:latest
```

* **EMQX Dashboard:** `http://localhost:18083` (Default login: `admin` / `public` — change the default password when prompted)
* Verify internal DNS connectivity from EMQX to Authentik:
  ```powershell
  docker exec emqx curl -s -o /dev/null -w "%{http_code}\n" http://authentik-server:9000/-/health/live/
  ```
  * **Expected Output:** `204`

### Step 2: Generate a Local Root CA & SAN Broker Certificate

Generate a private Root CA (`ca.crt`) and a broker certificate (`emqx.crt`, `emqx.key`) containing Subject Alternative Names (`localhost`, `emqx.local`, `127.0.0.1`) inside `emqx_data`, then export the files to `Docker\emqx\emqx-tls\`:

```powershell
docker exec emqx mkdir -p /opt/emqx/data/certs/custom

# 1. Create Root CA
docker exec emqx openssl req -x509 -new -nodes -newkey rsa:2048 `
  -keyout /opt/emqx/data/certs/custom/ca.key `
  -out /opt/emqx/data/certs/custom/ca.crt `
  -days 365 -subj "/CN=Local-IoT-Root-CA"

# 2. Create broker private key and CSR
docker exec emqx openssl req -new -nodes -newkey rsa:2048 `
  -keyout /opt/emqx/data/certs/custom/emqx.key `
  -out /opt/emqx/data/certs/custom/emqx.csr `
  -subj "/CN=localhost"

# 3. Create SAN extension file and sign broker certificate
docker exec emqx sh -c "echo subjectAltName=DNS:localhost,DNS:emqx.local,IP:127.0.0.1 > /opt/emqx/data/certs/custom/san.ext"
docker exec emqx openssl x509 -req `
  -in /opt/emqx/data/certs/custom/emqx.csr `
  -CA /opt/emqx/data/certs/custom/ca.crt `
  -CAkey /opt/emqx/data/certs/custom/ca.key `
  -set_serial 01 `
  -out /opt/emqx/data/certs/custom/emqx.crt `
  -days 365 -extfile /opt/emqx/data/certs/custom/san.ext

# 4. Copy certificates to Windows host directory (Docker\emqx\emqx-tls)
mkdir -Force .\emqx-tls | Out-Null
docker cp emqx:/opt/emqx/data/certs/custom/ca.crt .\emqx-tls\ca.crt
docker cp emqx:/opt/emqx/data/certs/custom/emqx.crt .\emqx-tls\emqx.crt
docker cp emqx:/opt/emqx/data/certs/custom/emqx.key .\emqx-tls\emqx.key
```

### Step 3: Enable TLS on `ssl:default` (`0.0.0.0:8883`)

1. Open **Management** $\rightarrow$ **Listeners** in the EMQX Dashboard (`http://localhost:18083`) and click **`ssl:default`** (`0.0.0.0:8883`).
2. Leave **Verify Peer** toggled **Off** (`verify_none`)—clients authenticate via Authentik JWTs rather than client X.509 certificates.
3. Upload **`.\emqx-tls\emqx.crt`** to **TLS Cert** and **`.\emqx-tls\emqx.key`** to **TLS Key**.
4. Toggle **Enable** to **On**, click **Update**, and verify the listener status turns green (**Running**).
5. Test the TLS handshake via OpenSSL:
   ```powershell
   docker exec emqx openssl s_client -connect localhost:8883 -CAfile /opt/emqx/data/certs/custom/ca.crt -brief
   ```
   * **Expected Output:** `CONNECTION ESTABLISHED`, `Protocol version: TLSv1.3` (or `TLSv1.2`), and `Verification: OK`.

### 3.1 Troubleshooting

* **OpenSSL SAN Certificate Error in PowerShell (`bad ip address: 127.0.0.1n`):**
  * *Symptom:* Signing `emqx.crt` fails with `X509 V3 routines:a2i_GENERAL_NAME:bad ip address ... value=127.0.0.1n`.
  * *Fix:* PowerShell strips the backslash from `\n` inside double-quoted `docker exec` strings. Always write `san.ext` with `echo` (no `\n`) and pass `-set_serial 01`.
* **Recreating EMQX to Add Missing Ports (`8083`/`8883`) Without Losing Config:**
  * *Symptom:* Deleting an EMQX container without a volume erases dashboard listeners and authenticators.
  * *Fix:* Back up `/opt/emqx/data` first (`docker cp emqx:/opt/emqx/data "$env:TEMP\emqx-backup"`), copy into `emqx_data`, and pin `-e "EMQX_NODE_NAME=emqx@emqx.local"` on the new container.
* **`ssl:default` Listener Hides the `CA Cert` Upload Field:**
  * *Symptom:* No **CA Cert** field appears in EMQX's listener UI.
  * *Fix:* Expected behavior in one-way TLS (`verify_none`). Upload only `emqx.crt` and `emqx.key` in EMQX, and configure `ca.crt` strictly on the client side.
* **WebSocket TLS (`wss://`) Fails in Browser:**
  * *Symptom:* Browser aborts `wss://` with `ERR_CERT_AUTHORITY_INVALID` or port mismatch (`8083` vs `8084`).
  * *Fix:* Trust `ca.crt` in Windows (`Import-Certificate -FilePath ".\emqx-tls\ca.crt" -CertStoreLocation "Cert:\CurrentUser\Root"`), configure TLS on `ws:default` (`8083`) or expose `8084` (`wss:default`), and disable WebSockets after diagnostics.

---

## 4. Connecting Kong & Authentik

To separate HTTP/REST API access from MQTT broker access, create a dedicated Authentik OAuth2 Provider (`Kong-IoT-Provider`) and configure Kong's `jwt` plugin to validate its RS256 public key.

### Step 1: Create the HTTP OAuth2 Provider, Application & Test Service Account

1. In Authentik (`http://localhost:9000/if/admin/`), navigate to **Applications** $\rightarrow$ **Providers** $\rightarrow$ **Create** $\rightarrow$ **OAuth2/OpenID Provider**:
   * **Name:** `Kong-IoT-Provider`
   * **Authorization flow:** `default-provider-authorization-implicit-consent`
   * **Client type:** `Confidential` *(Copy the generated **Client ID**)*
   * **Advanced protocol settings** $\rightarrow$ **Signing Key:** Select `authentik Self-signed Certificate` (RS256).
   * **Advanced protocol settings** $\rightarrow$ **Scopes:** Select `authentik default OAuth Mapping: OpenID 'openid'`, `profile`, `email`.
2. Navigate to **Applications** $\rightarrow$ **Applications** $\rightarrow$ **Create**:
   * **Name:** `Secure IoT Gateway`
   * **Slug:** `secure-iot-gateway`
   * **Provider:** `Kong-IoT-Provider`
3. Create an HTTP API test Service Account (`iot-device`) so you can verify Kong JWT authentication immediately:
   * Navigate to **Directory** $\rightarrow$ **Users** $\rightarrow$ **Create** (or **Create Service Account**).
   * **Username:** `iot-device` | **User Type:** `Service account`.
   * Open `iot-device` $\rightarrow$ **Tokens & App Passwords** $\rightarrow$ **Create** $\rightarrow$ **Intent:** `App password`, and copy the generated secret key.

### Step 2: Extract Authentik's RSA Public Key for Kong

1. In Authentik, navigate to **System** $\rightarrow$ **Certificates**, open `authentik Self-signed Certificate`, and download **`cert.pem`** into `Docker\kong\`.
2. Convert `cert.pem` into a PEM public key (`-----BEGIN PUBLIC KEY-----`) using a temporary Alpine OpenSSL container:
   ```powershell
   cd ..\kong
   docker run --rm -v "${PWD}:/certs" -w /certs alpine/openssl x509 -in cert.pem -pubkey -noout > public_key.pem
   ```

### Step 3: Configure Kong's `jwt` Plugin (`kong.yml`)

Replace `key-auth` in `Docker\kong\kong.yml` with Kong's `jwt` plugin and register a consumer whose `jwt_secrets[].key` matches the exact `iss` (Issuer) claim inside Authentik's JWT:

```yaml
_format_version: "3.0"
_transform: true

services:
  - name: digital-twin-backend
    url: https://jsonplaceholder.typicode.com
    routes:
      - name: test-route
        paths:
          - /test
        strip_path: true
    plugins:
      - name: jwt
        config:
          claims_to_verify:
            - exp
      - name: rate-limiting
        config:
          minute: 60
          policy: local

consumers:
  - username: iot-device
    jwt_secrets:
      - key: "http://localhost:9000/application/o/secure-iot-gateway/"
        algorithm: RS256
        rsa_public_key: |
          -----BEGIN PUBLIC KEY-----
          <PASTE_CONTENTS_OF_public_key.pem_HERE>
          -----END PUBLIC KEY-----
```

Restart Kong (`docker compose restart kong`) and verify end-to-end HTTP JWT validation:

```powershell
$tokenResponse = Invoke-RestMethod -Uri "http://localhost:9000/application/o/token/" `
    -Method Post -ContentType "application/x-www-form-urlencoded" `
    -Body @{
        grant_type = "client_credentials"
        client_id  = 'YOUR_KONG_PROVIDER_CLIENT_ID'
        username   = 'iot-device'
        password   = 'YOUR_IOT_DEVICE_APP_PASSWORD'
        scope      = 'openid'
    }

Invoke-RestMethod -Uri "http://localhost:8000/test" `
    -Headers @{ Authorization = "Bearer $($tokenResponse.access_token)" }
```

### 4.1 Troubleshooting

* **OpenSSL Not Installed on Windows PATH:**
  * *Symptom:* Running `openssl x509 ...` directly in PowerShell fails with `CommandNotFoundException`.
  * *Fix:* Use the temporary `alpine/openssl` Docker command shown in Step 2 above.
* **Kong Returns `401 Unauthorized` (`No credentials found for given 'iss'`):**
  * *Symptom:* Valid Authentik JWTs are rejected by Kong.
  * *Fix:* Decode the JWT payload and verify that `jwt_secrets[].key` in `kong.yml` matches the token's `iss` claim character-for-character (including the trailing `/`).

---

## 5. Provisioning a New Device in Authentik

Because Authentik's `mqtt` Scope Mapping (configured in Section 6) dynamically injects `request.user.username` into the JWT `acl` array, onboarding a new vehicle (`car-01`, `car-02`) requires **zero EMQX restarts or static ACL edits**.

### Step 1: Create Device & Worker Service Accounts + App Passwords

1. In Authentik (`http://localhost:9000/if/admin/`), navigate to **Directory** $\rightarrow$ **Groups** $\rightarrow$ **Create** and create a group named **`iot-backend-services`**.
2. Navigate to **Directory** $\rightarrow$ **Users** $\rightarrow$ **Create** (or **Create Service Account**) and create the following machine accounts (**User Type:** `Service account`):
   * **`car-01`** *(Vehicle 01 — must match exact MQTT topic namespace and `client_id`)*
   * **`car-02`** *(Vehicle 02 — optional second vehicle for cross-tenant isolation testing)*
   * **`digital-twin-backend`** (or **`fastapi-worker`**) — add this user to the **`iot-backend-services`** group so the `mqtt` scope grants fleet-wide `vehicles/+/telemetry/#` subscribe and `vehicles/+/commands/#` publish rights.
3. For **each** Service Account, open its user profile, select **Tokens & App Passwords** $\rightarrow$ **Create**:
   * **Intent:** **`App password`** *(Do not use regular login passwords or API tokens)*
   * Copy and save the generated **secret key** using the clipboard icon.

### Step 2: Provision the Trust Anchor (`ca.crt`) onto Each Device

* Copy `Docker\emqx\emqx-tls\ca.crt` onto each vehicle's local filesystem (e.g., `/etc/ssl/certs/iot-root-ca.crt` on Linux edge hardware or `.\emqx-tls\ca.crt` for local testing).
* Never distribute `ca.key` or `emqx.key` to any vehicle.

### 5.1 Troubleshooting

* **`{"error": "invalid_grant"}` When Requesting a Token:**
  * *Symptom:* Authentik's `/application/o/token/` endpoint rejects the device's credentials.
  * *Fix:* Verify you created a token with **Intent: `App password`**, copied the secret key (not the token's *Identifier name*), and wrapped the password in single quotes (`'...'`) in PowerShell to prevent `$` variable expansion.

---

## 6. Connecting EMQX and Authentik

### Step 1: Create the `mqtt` Scope Mapping in Authentik

Navigate to **Customization** $\rightarrow$ **Property Mappings** $\rightarrow$ **Create** $\rightarrow$ **Scope Mapping**:

* **Name:** `EMQX MQTT ACL`
* **Scope name:** `mqtt`
* **Expression:**
  ```python
  if ak_is_group_member(request.user, name="iot-backend-services") or request.user.username in ["digital-twin-backend", "fastapi-worker"]:
      return {
          "acl": [
              {"permission": "allow", "action": "subscribe", "topic": "vehicles/+/telemetry/#"},
              {"permission": "allow", "action": "publish", "topic": "vehicles/+/commands/#"},
              {"permission": "deny", "action": "all", "topic": "#"}
          ]
      }

  device_id = request.user.username
  return {
      "acl": [
          {"permission": "allow", "action": "publish", "topic": f"vehicles/{device_id}/telemetry/#"},
          {"permission": "allow", "action": "subscribe", "topic": f"vehicles/{device_id}/commands/#"},
          {"permission": "deny", "action": "all", "topic": "#"}
      ]
  }
  ```

### Step 2: Create the MQTT OAuth2 Provider & Application in Authentik

1. Navigate to **Applications** $\rightarrow$ **Providers** $\rightarrow$ **Create** $\rightarrow$ **OAuth2/OpenID Provider**:
   * **Name:** `EMQX MQTT Broker`
   * **Authorization flow:** `default-provider-authorization-implicit-consent`
   * **Client type:** `Confidential` *(Copy the generated **Client ID**)*
   * **Advanced protocol settings** $\rightarrow$ **Signing Key:** `authentik Self-signed Certificate` (RS256)
   * **Advanced protocol settings** $\rightarrow$ **Scopes:** Select both `authentik default OAuth Mapping: OpenID 'openid'` and `EMQX MQTT ACL` (`mqtt`).
2. Navigate to **Applications** $\rightarrow$ **Applications** $\rightarrow$ **Create**:
   * **Name:** `MQTT Broker`
   * **Slug:** `mqtt-broker`
   * **Provider:** `EMQX MQTT Broker`
3. Verify `http://localhost:9000/application/o/mqtt-broker/jwks/` returns a non-empty `"keys"` array with `"alg": "RS256"`.

### Step 3: Wire EMQX to Authentik's JWKS Endpoint

1. Log into the EMQX Dashboard (`http://localhost:18083`) and open **Access Control** $\rightarrow$ **Authentication** $\rightarrow$ **Create** $\rightarrow$ **JWT**:
   * **JWT From:** `password`
   * **Algorithm:** `public-key`
   * **Public Key Source:** `JWKS`
   * **JWKS Endpoint:** `http://authentik-server:9000/application/o/mqtt-broker/jwks/`
   * **JWKS Refresh Interval:** `300`
   * **Payload (Claim Verification):** Add Claim `aud` with Expected Value `<YOUR_MQTT_CLIENT_ID>`.
2. Click **Create** and confirm the authenticator status is green (**Connected**).
3. Navigate to **Access Control** $\rightarrow$ **Authorization** $\rightarrow$ **Settings**, set **No Match Action** to `deny`, and click **Save**.

### 6.1 Troubleshooting

* **External Docker Network Missing (`network ... declared as external, but could not be found`):**
  * *Symptom:* `docker compose up` fails to attach containers to `docker_default`.
  * *Fix:* Ensure `docker network create docker_default` was run in Section 1 and that a matching top-level `networks: docker_default: external: true` block exists.
* **WebSocket Client `Subscription failed` (Reason Code `128`):**
  * *Symptom:* Subscribing to `vehicles/car-01/#` fails.
  * *Fix:* The `mqtt` scope blocks broad wildcards; `car-01` may only subscribe to `vehicles/car-01/commands/#` and publish to `vehicles/car-01/telemetry/#`.

---

## 7. Testing EMQX and Authentik Provisioned Device

### Step 1: Fetch & Decode the Device JWT (PowerShell)

Run this from `Docker\emqx\` (where `.\emqx-tls\ca.crt` is located):

```powershell
cd ..\emqx

$resp = Invoke-RestMethod -Method Post -Uri "http://localhost:9000/application/o/token/" -Body @{
    grant_type = "client_credentials"
    client_id  = 'YOUR_MQTT_CLIENT_ID'
    username   = 'car-01'
    password   = 'PASTE_CAR01_APP_PASSWORD'
    scope      = 'openid mqtt'
}
$TOKEN = $resp.access_token

# Decode JWT payload to confirm dynamic ACL rules
$payload = $TOKEN.Split('.')[1].Replace('-', '+').Replace('_', '/')
switch ($payload.Length % 4) { 2 { $payload += '==' } 3 { $payload += '=' } }
[System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($payload)) | ConvertFrom-Json | ConvertTo-Json -Depth 5
```

### Step 2: Run Encrypted MQTTS (`8883`) Pub/Sub & Negative Isolation Test (`paho-mqtt`)

*(Prerequisite: `pip install paho-mqtt` in your Python environment.)*

```python
import ssl
import time
import paho.mqtt.client as mqtt

TOKEN = "PASTE_CAR_01_EYJ_TOKEN_HERE"

def on_connect(client, userdata, flags, reason_code, properties):
    print(f"[car-01] Broker connection status: {reason_code}")

def on_publish(client, userdata, mid, reason_code, properties):
    print(f"[car-01] Message {mid} publish result: {reason_code}")

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="car-01", protocol=mqtt.MQTTv5)
client.on_connect = on_connect
client.on_publish = on_publish
client.username_pw_set(username="car-01", password=TOKEN)
client.tls_set(ca_certs=r".\emqx-tls\ca.crt", tls_version=ssl.PROTOCOL_TLS_CLIENT)

client.connect("localhost", 8883, keepalive=60)
client.loop_start()
time.sleep(0.5)

# 1. Authorized subscribe & publish (Expected: Success)
client.subscribe("vehicles/car-01/commands/#", qos=1)
ok = client.publish("vehicles/car-01/telemetry/engine", '{"rpm": 3200}', qos=1)
ok.wait_for_publish(timeout=5)
print("[car-01] Authorized telemetry published:", ok.is_published())

# 2. Negative Security Test: Attempt to spoof car-02 (Expected: Not authorized / RC:135)
spoof = client.publish("vehicles/car-02/telemetry/engine", '{"rpm": 9999}', qos=1)
spoof.wait_for_publish(timeout=5)

time.sleep(0.5)
client.loop_stop()
client.disconnect()
```

### 7.1 Troubleshooting

* **Python `paho-mqtt` Hangs on `wait_for_publish()`:**
  * *Symptom:* Script blocks indefinitely without printing output.
  * *Fix:* Always call `client.loop_start()` immediately after `client.connect()`, attach `on_connect` to catch expired 2-hour JWTs (`Not authorized`), and pass `timeout=5` to `wait_for_publish()`.
* **PowerShell JSON Parsing Errors with `mosquitto_pub` (`65 is an unknown option`):**
  * *Symptom:* Passing JSON with spaces to `docker run ... mosquitto_pub` fails in Windows PowerShell.
  * *Fix:* Remove spaces and escape inner quotes (`-m '{\"rpm\":3200}'`).
* **EMQX Dashboard Shows `0 Topics`:**
  * *Symptom:* No topics appear in the UI after publishing.
  * *Fix:* MQTT topics are ephemeral in memory and only display under **Monitoring** $\rightarrow$ **Subscriptions** while a client holds an active subscription.

---

## 8. Deploying the Project Live Online

Transitioning this local Docker lab into a live production fleet deployment requires replacing local scripts, self-signed roots, and static `localhost` addresses with cloud-grade edge connectivity and hardware security:

### 1. Azure Cloud Equivalent Mapping

| Local Lab Component | Azure Production Equivalent | Role |
| :--- | :--- | :--- |
| **EMQX Broker (`8883`)** | **Azure IoT Hub** | North-South MQTTS perimeter for connected vehicles. |
| **Kong API Gateway** | **Azure API Management (APIM)** | North-South HTTP/REST perimeter for web dashboards and operators. |
| **FastAPI Backend** | **Azure App Service / Functions** | Internal application layer handling Pydantic validation, database queries, and C2D commands. |
| **Authentik (RS256 OIDC)** | **Microsoft Entra ID / IoT Hub DPS** | Asymmetric identity provider and zero-touch device provisioning. |
| **Local Root CA (`ca.crt`)** | **DigiCert Global Root G2 / Let's Encrypt** | Publicly trusted TLS anchor or pre-flashed private Root CA. |

### 2. Physical Vehicle Link (TCU & Cellular WAN)

* **CAN Bus** $\rightarrow$ **MQTT Bridge:** An onboard **Telematics Control Unit (TCU)** reads raw internal CAN bus frames (e.g., via Linux `SocketCAN`), serializes them to JSON, and streams them over an outbound 4G/5G cellular TLS 1.3 connection to `mqtt.yourdomain.com:8883`.
* **Outbound Keepalive Solves CGNAT:** Because cellular carriers place vehicles behind Carrier-Grade NAT, the TCU initiates the outbound socket and maintains it with MQTT `PINGREQ` packets (every 30–60s) so EMQX can push C2D commands down immediately.
* **Store-and-Forward Buffering:** Write outgoing telemetry to local flash storage (e.g., SQLite) so sensor data survives tunnels and cellular dead zones and drains over QoS 1 upon reconnect.

### 3. Production Hardening Checklist

* **Upgrade to Mutual TLS (mTLS) + Hardware Keys:** Enable `verify_peer` on EMQX `8883` and store vehicle private keys inside tamper-resistant **TPM** or **IoT eSIM** hardware modules instead of software App Passwords on disk.
* **Prevent Client ID Hijacking:** Bind MQTT `${clientid}` to the JWT `sub`/`username` claim via EMQX `verify_claims` and set `authorization.deny_action = disconnect`.
* **Shorten Token Lifetimes:** Reduce JWT `exp` windows from 2 hours to **15–30 minutes**, verify `disconnect_after_expire = true` in EMQX, and run an automated background token-refresh loop on the TCU.
* **Lock Down Control Planes:** Disable plaintext ports `1883` and `8083`, restrict admin dashboards (`18083`, Authentik `9000`, Kong Admin `8001`) to VPN/private subnets, and enforce strict Pydantic validation and `allowed_vehicles` ownership checks inside FastAPI.