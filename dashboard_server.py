from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
import json
import csv
import os

app = FastAPI()

@app.get("/", response_class=HTMLResponse)
async def index():
    with open("dashboard.html", "r") as f:
        return f.read()

@app.get("/api/state")
async def get_state():
    if os.path.exists("live_state.json"):
        with open("live_state.json", "r") as f:
            return json.load(f)
    return {"status": "OFFLINE"}

@app.get("/api/history")
async def get_history():
    history = []
    if os.path.exists("phase3_dryrun_results.csv"):
        with open("phase3_dryrun_results.csv", "r") as f:
            reader = csv.DictReader(f)
            history = list(reader)[-20:] # Last 20 signals
    return history

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
