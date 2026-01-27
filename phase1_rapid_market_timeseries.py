import requests
import time
import csv
from datetime import datetime, timedelta, timezone
import json

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
POLL_INTERVAL = 10
CSV_FILE = "phase1_rapid_market_timeseries.csv"

HEADERS = {
    "User-Agent": "fliq-phase1-timeseries",
    "Accept": "application/json"
}


def utc_now():
    return datetime.now(timezone.utc)


def fetch_rapid_questions():
    now_ts = int(utc_now().timestamp())

    filters = {
        "booleans": {
            "isSettled": False
        },
        "blockchainMetadataNumericRanges": {
            "questionEndTime": {
                "gte": now_ts,
                "lte": now_ts + 900
            }
        }
    }

    params = {
        "limit": 50,
        "filters": json.dumps(filters),
        "metadataOmit": "questionDescription,sourcesOfTruth"
    }

    resp = requests.get(
        FLIQ_QUESTION_API,
        params=params,
        headers=HEADERS,
        timeout=15
    )
    resp.raise_for_status()

    data = resp.json()
    if isinstance(data, dict):
        return data.get("data") or data.get("questions") or []
    if isinstance(data, list):
        return data
    return []


def init_csv():
    try:
        with open(CSV_FILE, "x", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "logged_at_utc",
                "question_id",
                "market_close_utc",
                "derived_candle_start_utc",
                "derived_candle_end_utc",
                "seconds_until_market_close"
            ])
    except FileExistsError:
        pass


def append_csv(row):
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(row)


def main():
    init_csv()

    print("Phase 1 RAPID market TIME-SERIES logger started (UTC)")
    print("Polling every", POLL_INTERVAL, "seconds")

    while True:
        now = utc_now()

        try:
            questions = fetch_rapid_questions()
        except Exception as e:
            print("Fetch error:", e)
            time.sleep(POLL_INTERVAL)
            continue

        print(f"[{now.strftime('%H:%M:%S')}] markets fetched: {len(questions)}")

        for q in questions:
            qid = q.get("questionId")
            end_ts = q.get("blockchainMetadata", {}).get("questionEndTime")

            if not qid or not end_ts:
                continue

            market_close = datetime.fromtimestamp(end_ts, tz=timezone.utc)
            seconds_left = (market_close - now).total_seconds()

            candle_end = market_close.replace(second=0, microsecond=0)
            candle_start = candle_end - timedelta(minutes=5)

            append_csv([
                now.isoformat(),
                qid,
                market_close.isoformat(),
                candle_start.isoformat(),
                candle_end.isoformat(),
                round(seconds_left, 2)
            ])

            print(
                f"QID {qid} | "
                f"closes in {round(seconds_left, 1)}s"
            )

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
