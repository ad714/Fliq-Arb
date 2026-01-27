import requests
import time
from datetime import datetime, timezone
import json
import hashlib
import csv
import os

POLL_INTERVAL = 2  # seconds

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"
CUTOFF_CSV = "phase1_5_cutoff_log.csv"

HEADERS = {
    "User-Agent": "fliq-phase1-5-readonly",
    "Accept": "application/json"
}


def utc_now():
    return datetime.now(timezone.utc)


def fetch_markets_ending_soon():
    now_ts = int(utc_now().timestamp())

    # Simplify filters to what is known to work, then add canonical one by one
    filters = {
        "booleans": {
            "isSettled": False
        },
        "blockchainMetadataNumericRanges": {
            "questionEndTime": {
                "gte": now_ts,
                "lte": now_ts + 900
            }
        },
        "nulls": {
            "parentQuestionId": True
        }
    }

    params = {
        "limit": 20,
        "sortBy": "totalVolume",
        "sortOrder": "desc",
        "filters": json.dumps(filters),
        "metadataOmit": "questionDescription,sourcesOfTruth",
        "quoteCoin": "WrappedCoin"
    }

    r = requests.get(
        FLIQ_QUESTION_API,
        params=params,
        headers=HEADERS,
        timeout=10
    )
    if r.status_code != 200:
        print(f"Error fetching markets: {r.status_code}")
        print(f"Response: {r.text}")
    r.raise_for_status()

    data = r.json()
    if isinstance(data, dict):
        return data.get("data") or data.get("questions") or []
    return data


def fetch_orderbook(market_id, direction):
    params = {
        "market_id": f"eq.{market_id}",
        "direction": f"eq.{direction}",
        "order": "price.desc" if direction == "bid" else "price.asc",
        "limit": 5
    }

    r = requests.get(
        PRICE_LEVELS_API,
        params=params,
        headers=HEADERS,
        timeout=10
    )
    r.raise_for_status()
    return r.json()


def hash_obj(obj):
    raw = json.dumps(obj, sort_keys=True)
    return hashlib.md5(raw.encode()).hexdigest()


def log_cutoff(qid, settlement_time, last_update_time):
    delta = (settlement_time - last_update_time).total_seconds()
    file_exists = os.path.isfile(CUTOFF_CSV)
    
    with open(CUTOFF_CSV, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["question_id", "settlement_time", "last_update_time", "cutoff_delta_seconds"])
        writer.writerow([qid, settlement_time.isoformat(), last_update_time.isoformat(), round(delta, 2)])


def main():
    print("Phase 1.5 READ-ONLY cutoff detector started (Canonical Discovery)")
    print("Polling every", POLL_INTERVAL, "seconds")

    markets = fetch_markets_ending_soon()
    if not markets:
        print("No markets ending soon found matching filters. Retry closer to candle end.")
        return

    # Pick the market that ends SOONEST among the high-volume candidates
    markets.sort(key=lambda x: x["blockchainMetadata"]["questionEndTime"])
    q = markets[0]

    qid = q["questionId"]
    end_ts = q["blockchainMetadata"]["questionEndTime"]
    settlement_time = datetime.fromtimestamp(end_ts, tz=timezone.utc)

    yes_market = q["yesTokenMarketId"]
    no_market = q["noTokenMarketId"]

    print("Tracking question:", qid)
    print("Settlement time:", settlement_time.isoformat())
    print("YES market:", yes_market, "| NO market:", no_market)

    last_hash = None
    last_change_time = utc_now()  # Initialize with start time

    while True:
        now = utc_now()

        if now >= settlement_time:
            print("Reached settlement time. Stopping.")
            break

        try:
            yes_book = fetch_orderbook(yes_market, "ask")
            no_book = fetch_orderbook(no_market, "ask")
        except Exception as e:
            print(f"[{now.strftime('%H:%M:%S')}] orderbook fetch failed:", e)
            break

        combined = {"yes": yes_book, "no": no_book}
        current_hash = hash_obj(combined)

        if current_hash != last_hash:
            last_hash = current_hash
            last_change_time = now
            status = "UPDATED"
        else:
            status = "FROZEN"

        seconds_left = (settlement_time - now).total_seconds()

        print(
            f"[{now.strftime('%H:%M:%S')}] "
            f"{status} | "
            f"seconds_to_settlement={round(seconds_left, 1)}"
        )

        time.sleep(POLL_INTERVAL)

    print("Last orderbook change at:", last_change_time)
    log_cutoff(qid, settlement_time, last_change_time)


if __name__ == "__main__":
    main()
