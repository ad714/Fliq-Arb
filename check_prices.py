import requests
import json
import time

PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

# Using the market IDs from user's terminal output if possible, but I'll fetch fresh ones
def get_some_prices():
    now_ts = int(time.time())
    filters = {
        "booleans": {"isSettled": False},
        "blockchainMetadataNumericRanges": {
            "questionEndTime": {"gte": now_ts, "lte": now_ts + 3600}
        },
        "nulls": {"parentQuestionId": True}
    }
    params = {
        "limit": 1, "sortBy": "totalVolume", "sortOrder": "desc",
        "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"
    }
    q_resp = requests.get("https://auto-question.fliq.one/question", params=params).json()
    questions = q_resp.get('questions', [])
    if not questions:
        print("No active markets found.")
        return
    q = questions[0]
    yes_id = q['yesTokenMarketId']
    no_id = q['noTokenMarketId']
    
    print(f"Question: {q.get('header', 'No Header')}")
    print(f"Yes ID: {yes_id}, No ID: {no_id}")

    for mid in [yes_id, no_id]:
        params = {
            "market_id": f"eq.{mid}",
            "limit": 5
        }
        r = requests.get(PRICE_LEVELS_API, params=params)
        print(f"Market {mid} Data: {json.dumps(r.json(), indent=2)}")

get_some_prices()
