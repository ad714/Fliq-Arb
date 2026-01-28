import asyncio
import aiohttp
import json
import time

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
ORDERS_API = "https://api-dss.fliq.one/orders"

async def probe():
    async with aiohttp.ClientSession() as session:
        now_ts = int(time.time())
        filters = {
            "booleans": {"isSettled": False}, 
            "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts}}
        }
        params = {"limit": 10, "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            data = await r.json()
            questions = data.get("questions", [])
            for q in questions:
                qid = q["questionId"]
                ytid = q.get("yesTokenMarketId")
                ntid = q.get("noTokenMarketId")
                print(f"QID: {qid} | YES TID: {ytid} | NO TID: {ntid}")
                
                if ytid:
                    params = {"market_id": f"eq.{ytid}", "order_status": "eq.open", "remaining_size": "gt.0"}
                    async with session.get(ORDERS_API, params=params) as orr:
                        orders = await orr.json()
                        print(f"  YES Orders: {len(orders)}")
                        if orders:
                            print(f"    Best Ask: {min([o['price'] for o in orders if o['direction'] == 'ask'] or [1000])}")
                            print(f"    Best Bid: {max([o['price'] for o in orders if o['direction'] == 'bid'] or [0])}")

if __name__ == "__main__":
    asyncio.run(probe())
