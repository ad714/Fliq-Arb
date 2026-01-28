import asyncio
import aiohttp
import json
import time

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

async def probe():
    async with aiohttp.ClientSession() as session:
        now_ts = int(time.time())
        filters = {
            "booleans": {"isSettled": False}, 
            "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts, "lte": now_ts + 3600}}
        }
        params = {"limit": 5, "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            data = await r.json()
            questions = data.get("questions", [])
            for q in questions:
                qid = q["questionId"]
                ytid = q.get("yesTokenMarketId")
                ntid = q.get("noTokenMarketId")
                print(f"QID: {qid} | YES: {ytid} | NO: {ntid}")
                
                if ytid:
                    l_params = {"market_id": f"eq.{ytid}", "direction": "eq.ask", "order": "price.asc", "limit": 5}
                    async with session.get(PRICE_LEVELS_API, params=l_params) as lr:
                        levels = await lr.json()
                        print(f"  YES Asks: {len(levels)} levels found")
                        if levels:
                             print(f"  First Level: {levels[0]['price']} x {levels[0]['total_size']}")

if __name__ == "__main__":
    asyncio.run(probe())
