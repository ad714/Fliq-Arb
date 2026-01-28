import requests
import json

def investigate_market(qid):
    # 1. Get Market IDs
    filters = {"ints": {"questionId": [qid]}}
    r = requests.get("https://auto-question.fliq.one/question", params={"filters": json.dumps(filters)})
    q = r.json()["questions"][0]
    mid_yes = q["yesTokenMarketId"]
    mid_no = q["noTokenMarketId"]
    print(f"Investigating QID {qid} | YES: {mid_yes} | NO: {mid_no}")

    # 2. Query for all orders related to this market
    url = "https://api-dss.fliq.one/orders"
    params = {
        "market_id": f"in.({mid_yes},{mid_no})",
        "order": "created_at.desc", # Try without 'orders.' prefix
        "limit": 100
    }
    r = requests.get(url, params=params)
    orders = r.json()
    
    if not isinstance(orders, list):
        print(f"Error querying orders: {orders}")
        return

    print(f"\nFinal Minute activity for {qid} (Orders near 13:35 UTC):")
    print(f"{'CREATED':<20} | {'STATUS':<10} | {'DIR':<4} | {'PRICE':<6} | {'SIZE':<8} | {'USER':<10}")
    print("-" * 75)
    
    users = {}
    for o in orders:
        ts = o.get("created_at", "N/A")
        # Check if it's between 13:30 and 13:36
        if "13:3" in ts:
            status = o.get("order_status", "N/A")
            direction = o.get("direction", "N/A")
            price = float(o.get("price", 0)) / 1000.0
            rem_size = float(o.get("remaining_size", 0)) / 100.0
            user = o.get("user_id", "N/A")
            
            # Print if it's a fill or a new order right at the end
            print(f"{ts[:19]:<20} | {status:<10} | {direction:<4} | {price:<6.3f} | {rem_size:<8.2f} | {user}")
            
            users[user] = users.get(user, 0) + 1

    print("\nUser Activity Summary (Orders in final minutes):")
    for u, count in sorted(users.items(), key=lambda x: x[1], reverse=True):
        print(f"  User {u}: {count} orders")

if __name__ == "__main__":
    investigate_market(39487)
