import asyncio
import aiohttp
import json
import time

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"
PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

async def probe():
    async with aiohttp.ClientSession() as session:
        # 1. Get live market
        now_ts = int(time.time())
        filters = {
            "booleans": {"isSettled": False}, 
            "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts}}
        }
        params = {"limit": 5, "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            data = await r.json()
            questions = data.get("questions", [])
            if not questions:
                print("No live markets found.")
                return
            
            q = questions[0]
            qid = q["questionId"]
            ytid = q.get("yesTokenMarketId")
            ntid = q.get("noTokenMarketId")
            print(f"LIVE QID: {qid} | YES TID: {ytid} | NO TID: {ntid}")
            
            # 2. Probe price_levels for BOTH directions
            for mid, label in [(ytid, "YES"), (ntid, "NO")]:
                if not mid: continue
                print(f"--- {label} Market ({mid}) ---")
                for direction in ["ask", "bid"]:
                    p_params = {
                        "market_id": f"eq.{mid}",
                        "direction": f"eq.{direction}",
                        "order": "price.asc" if direction == "ask" else "price.desc",
                        "limit": 10
                    }
                    async with session.get(PRICE_LEVELS_API, params=p_params) as pr:
                        lvls = await pr.json()
                        print(f"  {direction.upper()}: {len(lvls)} levels")
                        for l in lvls:
                            print(f"    P: {l['price']} | Size: {l['total_size']}")

if __name__ == "__main__":
    asyncio.run(probe())
