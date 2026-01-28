import asyncio
import aiohttp
import json
import os
import csv
from datetime import datetime, timezone, timedelta

IST = timezone(timedelta(hours=5, minutes=30))
FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
ORDERS_API = "https://api-dss.fliq.one/orders"

async def test_metrics(qid):
    async with aiohttp.ClientSession() as session:
        # Fetch question to get market object
        filters = {"ints": {"questionId": [qid]}}
        async with session.get(FLIQ_QUESTION_API, params={"filters": json.dumps(filters)}) as r:
            data = await r.json()
            q = data["questions"][0]
            
            mid_yes_raw = q.get("yesTokenMarketId")
            mid_no_raw = q.get("noTokenMarketId")
            mid_yes = int(mid_yes_raw)
            mid_no = int(mid_no_raw)
            
            # Simulate BUY YES
            target_id = mid_yes
            
            params = {
                "market_id": f"in.({mid_yes},{mid_no})",
                "order_status": "eq.open",
                "remaining_size": "gt.0",
                "limit": 100
            }
            
            async with session.get(ORDERS_API, params=params) as orr:
                orders = await orr.json()
                print(f"Total Raw Orders: {len(orders)}")
                
                synthetic_asks = []
                for o in orders:
                    o_mid = int(o["market_id"])
                    o_dir = o["direction"]
                    o_price = float(o["price"]) / 1000.0
                    o_size = float(o["remaining_size"]) / 100.0
                    
                    if o_mid == mid_yes and o_dir == "ask":
                        synthetic_asks.append({"p": o_price, "s": o_size, "type": "real"})
                    elif o_mid == mid_no and o_dir == "bid":
                        synthetic_asks.append({"p": 1.0 - o_price, "s": o_size, "type": "synth"})
                
                print(f"Synthetic Asks: {len(synthetic_asks)}")
                for a in sorted(synthetic_asks, key=lambda x: x["p"])[:5]:
                    print(f"  Price: {a['p']} | Size: {a['s']} | Type: {a['type']}")

if __name__ == "__main__":
    # Test for the current market 39455
    asyncio.run(test_metrics(39455))
