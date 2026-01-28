from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
import json
import csv
import os

app = FastAPI()

# Path Resolution
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "..", "telemetry_data")
STATE_FILE = os.path.join(DATA_DIR, "live_state.json")
LOG_FILE = os.path.join(DATA_DIR, "phase3_dryrun_results.csv")
HTML_FILE = os.path.join(BASE_DIR, "dashboard.html")

@app.get("/", response_class=HTMLResponse)
async def index():
    if os.path.exists(HTML_FILE):
        with open(HTML_FILE, "r") as f:
            return f.read()
    return "Error: dashboard.html not found."

@app.get("/api/state")
async def get_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                return json.load(f)
        except (json.JSONDecodeError, ValueError, IOError):
            return {"status": "SYNCING", "narrative": "Updating state..."}
    return {"status": "OFFLINE"}

@app.get("/api/history")
async def get_history():
    history = []
    if os.path.exists(LOG_FILE):
        with open(LOG_FILE, "r") as f:
            reader = csv.DictReader(f)
            history = list(reader)[-20:] # Last 20 signals
    return history

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
