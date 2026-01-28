import asyncio
import aiohttp
import json
import time
from datetime import datetime, timezone, timedelta

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
ORDERS_API = "https://api-dss.fliq.one/orders"

async def monitor():
    async with aiohttp.ClientSession() as session:
        while True:
            now_ts = int(time.time())
            filters = {
                "booleans": {"isSettled": False}, 
                "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts}}
            }
            params = {"limit": 1, "sortBy": "questionId", "sortOrder": "desc", "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
            
            async with session.get(FLIQ_QUESTION_API, params=params) as r:
                data = await r.json()
                qs = data.get("questions", [])
                if not qs:
                    print("No active markets.")
                    await asyncio.sleep(5)
                    continue
                
                q = qs[0]
                qid = q["questionId"]
                ytid = q.get("yesTokenMarketId")
                ntid = q.get("noTokenMarketId")
                end_ts = q["blockchainMetadata"]["questionEndTime"]
                
                print(f"\n--- Monitoring QID {qid} (Ends in {end_ts - now_ts}s) ---")
                
                for mid, label in [(ytid, "YES"), (ntid, "NO")]:
                    if not mid: continue
                    # Fetch all open orders for this market
                    o_params = {"market_id": f"eq.{mid}", "order_status": "eq.open", "remaining_size": "gt.0"}
                    async with session.get(ORDERS_API, params=o_params) as orr:
                        orders = await orr.json()
                        asks = [o for o in orders if o['direction'] == 'ask']
                        bids = [o for o in orders if o['direction'] == 'bid']
                        
                        print(f"  {label} ({mid}): {len(asks)} Asks | {len(bids)} Bids")
                        if asks:
                            best_ask = min(asks, key=lambda x: x['price'])
                            print(f"    Best Ask: {best_ask['price']/1000.0} (Size: {best_ask['remaining_size']})")
                        if bids:
                            best_bid = max(bids, key=lambda x: x['price'])
                            print(f"    Best Bid: {best_bid['price']/1000.0} (Size: {best_bid['remaining_size']})")
                
            await asyncio.sleep(2)

if __name__ == "__main__":
    asyncio.run(monitor())
