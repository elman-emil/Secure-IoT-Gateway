"""Watches ev_telemetry.csv and sends every new row to the FastAPI backend.

It remembers how far it got (in .forwarder_pos), so restarting it does not
re-send rows. Delete .forwarder_pos to send the whole file again.
"""
import csv
import os
import time

import requests

CSV_PATH = "ev_telemetry.csv"
URL = "http://localhost:8000/data"
POS_FILE = ".forwarder_pos"
BATCH_SIZE = 500
SEND_EXISTING_ROWS = True  # False = on the very first run, skip rows already in the file

# Packet over SONET 

def load_pos():
    try:
        with open(POS_FILE) as f:
            return int(f.read())
    except (FileNotFoundError, ValueError):
        return None


def save_pos(pos):
    with open(POS_FILE, "w") as f:
        f.write(str(pos))


pos = load_pos()

while True:
    try:
        size = os.path.getsize(CSV_PATH)
    except FileNotFoundError:
        time.sleep(1)
        continue

    if pos is None:  # first run ever
        pos = 0 if SEND_EXISTING_ROWS else size
    if pos > size:   # file was deleted and recreated
        pos = 0

    with open(CSV_PATH, "rb") as f:
        header_line = f.readline().decode()
        header_end = f.tell()
        if not header_line.endswith("\n"):  # header still being written
            time.sleep(1)
            continue
        start = max(pos, header_end)
        f.seek(start)
        chunk = f.read().decode()

    # Only consume complete lines (the simulator may be mid-write)
    complete = chunk[: chunk.rfind("\n") + 1]
    if complete:
        header = next(csv.reader([header_line]))
        rows = [dict(zip(header, r)) for r in csv.reader(complete.splitlines()) if r]
        try:
            for i in range(0, len(rows), BATCH_SIZE):
                requests.post(URL, json=rows[i : i + BATCH_SIZE], timeout=10).raise_for_status()
        except requests.RequestException as e:
            print("backend not reachable, will retry:", e)
            time.sleep(2)
            continue  # position not advanced, so nothing is lost
        pos = start + len(complete.encode())
        save_pos(pos)
        print(f"sent {len(rows)} rows")

    time.sleep(1)