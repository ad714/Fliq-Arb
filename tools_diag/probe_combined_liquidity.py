import asyncio
import aiohttp
import json
import time

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

async def probe():
    async with aiohttp.ClientSession() as session:
        now_ts = int(time.time())
        filters = {"booleans": {"isSettled": False}, "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts}}}
        params = {"limit": 1, "sortBy": "questionId", "sortOrder": "desc", "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            qs = (await r.json()).get("questions", [])
            if not qs: return
            q = qs[0]
            ytid = q["yesTokenMarketId"]
            ntid = q["noTokenMarketId"]
            print(f"QID: {q['questionId']} | YES: {ytid} | NO: {ntid}")
            
            for mid, label in [(ytid, "YES"), (ntid, "NO")]:
                print(f"--- {label} Market ({mid}) ---")
                for direction in ["ask", "bid"]:
                    params = {"market_id": f"eq.{mid}", "direction": f"eq.{direction}", "limit": 5}
                    async with session.get(PRICE_LEVELS_API, params=params) as pr:
                        data = await pr.json()
                        print(f"  {direction.upper()}: {len(data)} levels")
                        if data: print(f"    Best: {data[0]['price']}")

if __name__ == "__main__":
    asyncio.run(probe())
