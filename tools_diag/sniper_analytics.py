import requests
import json
from datetime import datetime, timezone

def analyze_snipers():
    # 1. Get last 5 settled BTC markets
    filters = {"bools": {"isSettled": [True]}, "limit": 5}
    r = requests.get("https://auto-question.fliq.one/question", params={"filters": json.dumps({"isSettled": True}), "limit": 5})
    questions = r.json().get("questions", [])

    print(f"Analyzing Snipers for last {len(questions)} settled markets...\n")

    for q in questions:
        qid = q["questionId"]
        hdr = q["blockchainMetadata"]["questionHeader"]
        # Skip non-BTC if any
        if "BTC" not in hdr: continue

        mid_yes = q["yesTokenMarketId"]
        mid_no = q["noTokenMarketId"]
        end_ts = q["blockchainMetadata"]["questionEndTime"]
        end_dt = datetime.fromtimestamp(end_ts, tz=timezone.utc)

        # 2. Get Orders
        params = {"market_id": f"in.({mid_yes},{mid_no})", "limit": 1000}
        resp = requests.get("https://api-dss.fliq.one/orders", params=params)
        orders = resp.json()

        sniped_users = {}
        found_orders = 0
        for o in orders:
            try:
                c_dt = datetime.fromisoformat(o["created_at"].replace("Z", "+00:00"))
                diff = (end_dt - c_dt).total_seconds()
                # Within 60 seconds of end
                if 0 <= diff <= 60:
                    user = o["user_id"]
                    sniped_users[user] = sniped_users.get(user, 0) + 1
                    found_orders += 1
            except: continue

        print(f"Market {qid}: {hdr}")
        print(f"  End: {end_dt.strftime('%H:%M:%S')} UTC | Snipe Orders: {found_orders}")
        if sniped_users:
            for u, count in sorted(sniped_users.items(), key=lambda x: x[1], reverse=True)[:3]:
                print(f"    - User {u}: {count} fills/orders")
        else:
            print("    - No late activity found in orders table.")
        print("-" * 50)

if __name__ == "__main__":
    analyze_snipers()
