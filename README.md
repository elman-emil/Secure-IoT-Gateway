<<<<<<< HEAD
# Secure-IoT-Gateway

**Team members:**
1. Elman Emil- Scrum master
2. Praful Sharma
3. Waltteri Jokinen
4. Aliyyu Zen-Abdeen
5. Camelia Zameni

---
# Live Dashboard

A simulator creates the data and saves it to a CSV file. A small script sends each new row to a backend (FastAPI), which stores it in a database and shows it on a live dashboard.

---

## How it works

```mermaid
flowchart LR
    A["Physical-Data.py<br/>creates the data"] -->|saves rows| B[("ev_telemetry.csv")]
    B -->|new rows| C["forwarder.py<br/>sends the rows"]
    C --> D["FastAPI backend<br/>main.py"]
    D -->|stores| E[("Database<br/>ev_telemetry.db")]
    D -->|live updates| F["Dashboard in your browser"]
```

In plain words:

1. `Physical-Data.py` makes new vehicle data every 2 seconds and writes it to `ev_telemetry.csv`.
2. `forwarder.py` notices the new rows and sends them to the backend.
3. The backend saves them in the database and pushes them to the dashboard.
4. The dashboard updates by itself. You don't need to refresh the page.

---

## What you need

- Python 3.10 or newer
- A web browser
- Internet access (the dashboard loads its chart tool online)

---

## How to run it

### Step 1: Set up (only once)

Open a terminal in the project folder and run:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirement.txt
pip install paho-mqtt
```

On Windows, use `.venv\Scripts\activate` instead of the `source` line.

### Step 2: Start three programs

Open **three terminals** in the project folder. In each one, run `source .venv/bin/activate` first, then:

| Terminal | Command | What it does |
|---|---|---|
| 1 | `python -m uvicorn main:app --reload` | Starts the backend and dashboard |
| 2 | `python Physical-Data.py` | Creates the vehicle data |
| 3 | `python forwarder.py` | Sends the data to the backend |

### Step 3: Open the dashboard

Go to **http://127.0.0.1:8000** in your browser.

To stop everything, press `Ctrl + C` in each terminal.

---

## What you will see

- **Timeline chart:** Pick a vehicle and something to measure (charge, speed, temperature, voltage, current or range) to see how it changes over time.
- **Fleet table:** All 15 vehicles in one table, with their status, speed, charge and more. The last column shows how many seconds passed since that vehicle's previous update. Click a row to chart that vehicle.
- **Live indicator:** The top right says "Live" when the dashboard is connected.

---

## Files

```
ev-live/
├── main.py            The backend
├── forwarder.py       Sends new CSV rows to the backend
├── requirement.txt    List of Python packages to install
├── README.md          This file
├── Physical-Data.py   The simulator
└── static/
    └── index.html     The dashboard page
```

The program also creates two files by itself:

- `ev_telemetry.db`, the database
- `.forwarder_pos`, which remembers how much of the CSV has been sent

---

## Something not working?

| Problem | Fix |
|---|---|
| `No module named 'fastapi'` | Run `source .venv/bin/activate`, then start with `python -m uvicorn main:app --reload`. |
| `Address already in use` | Port 8000 is busy. Run `fuser -k 8000/tcp` and start again. |
| `static/index.html does not exist` | Put `index.html` inside a folder called `static`, next to `main.py`. |
| The page is empty | Make sure `Physical-Data.py` and `forwarder.py` are both running. |
| `localhost` doesn't open | Use `http://127.0.0.1:8000` instead. |
| Forwarder says "backend not reachable" | Start the backend (terminal 1). The forwarder retries, so no data is lost. |
| Sent the same data twice | Delete `.forwarder_pos` only if you want to send the whole CSV again. |

---

## Good to know

- There is no login, so only use it on your own computer or network.
- The database keeps growing as long as the simulator runs. Delete `ev_telemetry.db` to start fresh.
- Run the backend and the simulator on the same computer so the times show correctly.

---

## For developers

**Database columns (same as the CSV):** `timestamp`, `vehicle_id`, `vehicle_state`, `vehicle_status`, `speed_kmh`, `soc_percent`, `latitude`, `longitude`, `voltage_v`, `current_a`, `battery_temp_c`, `estimated_range_km`

**Backend endpoints:**

| Method | Path | What it does |
|---|---|---|
| `POST` | `/data` | Receives a list of rows and saves them |
| `GET` | `/latest` | The newest row for each vehicle |
| `GET` | `/history?vehicle_id=EV001&limit=300` | Recent rows for the chart |
| `WS` | `/ws` | Sends new rows to the dashboard live |

Interactive API docs are at http://127.0.0.1:8000/docs.

**Settings in `forwarder.py`:** `CSV_PATH` (file to watch), `URL` (backend address) and `SEND_EXISTING_ROWS` (set to `False` to skip rows that are already in the file on the first run).

**Other databases:** change the `create_engine(...)` line in `main.py`, for example to a Postgres URL.
=======