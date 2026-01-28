import requests
import json
from datetime import datetime

def generate_sniper_report(qid):
    # 1. Get Market Info
    filters = {"ints": {"questionId": [qid]}}
    r = requests.get("https://auto-question.fliq.one/question", params={"filters": json.dumps(filters)})
    q_data = r.json().get("questions", [])
    if not q_data:
        print(f"Question {qid} not found.")
        return
    
    q = q_data[0]
    mid_yes = q["yesTokenMarketId"]
    mid_no = q["noTokenMarketId"]
    end_time_ts = q["blockchainMetadata"]["questionEndTime"]
    end_time_dt = datetime.fromtimestamp(end_time_ts)
    
    print(f"=== SNIPER REPORT: QID {qid} ===")
    print(f"Market: {q['blockchainMetadata']['questionHeader']}")
    print(f"End Time: {end_time_dt.strftime('%Y-%m-%d %H:%M:%S')} (UTC)")
    
    # 2. Query Orders with fills
    url = "https://api-dss.fliq.one/orders"
    params = {
        "market_id": f"in.({mid_yes},{mid_no})",
        "order": "created_at.desc",
        "limit": 500
    }
    r = requests.get(url, params=params)
    orders = r.json()
    
    if not isinstance(orders, list):
        print("Error fetching orders.")
        return

    snipers = []
    for o in orders:
        # Check if it was a fill
        # Unfortunately "filled" status might disappear or change once market ends
        # But we can look at all orders placed in the last 90 seconds
        ts_str = o.get("created_at", "")
        if not ts_str: continue
        
        # Parse timestamp (expecting ISO format)
        try:
            o_dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00")).replace(tzinfo=None)
        except: continue
        
        diff = (end_time_dt - o_dt).total_seconds()
        
        # If it was within 120s of the end
        if 0 <= diff <= 120:
            snipers.append({
                "ts": o_dt.strftime("%H:%M:%S"),
                "side": o["direction"],
                "price": float(o["price"])/1000.0,
                "size": float(o["remaining_size"])/100.0,
                "user": o["user_id"],
                "status": o["order_status"]
            })

    if not snipers:
        print("No orders detected in the final 120 seconds via API.")
        return

    print(f"\nFound {len(snipers)} orders in the final 120s:")
    print(f"{'TIME':<10} | {'SIDE':<4} | {'PRICE':<6} | {'SIZE':<8} | {'USER':<15} | {'STATUS'}")
    print("-" * 75)
    
    user_counts = {}
    for s in sorted(snipers, key=lambda x: x["ts"]):
        print(f"{s['ts']:<10} | {s['side']:<4} | {s['price']:<6.3f} | {s['size']:<8.2f} | {s['user']:<15} | {s['status']}")
        user_counts[s["user"]] = user_counts.get(s["user"], 0) + 1

    print("\nTop Snipers (User ID : Order Count):")
    for u, c in sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:5]:
        print(f"  {u} : {c} orders")

if __name__ == "__main__":
    # Test for a recent one that the user saw activity on
    generate_sniper_report(39487)
