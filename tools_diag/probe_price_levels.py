import asyncio
import aiohttp
import json
import time

PRICE_LEVELS_API = "https://api-dss.fliq.one/price_levels"

async def probe():
    async with aiohttp.ClientSession() as session:
        # Test IDs from user's JSON
        test_ids = [78596, 78597]
        for mid in test_ids:
            print(f"--- Probing Market ID: {mid} ---")
            for direction in ["ask", "bid"]:
                params = {
                    "market_id": f"eq.{mid}",
                    "direction": f"eq.{direction}",
                    "order": "price.asc" if direction == "ask" else "price.desc",
                    "limit": 5
                }
                async with session.get(PRICE_LEVELS_API, params=params) as r:
                    try:
                        data = await r.json()
                        print(f"  {direction.upper()}: {len(data)} levels")
                        if data:
                            for lv in data:
                                print(f"    Price: {lv['price']} | Size: {lv['total_size']}")
                    except Exception as e:
                        print(f"  {direction.upper()} Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe())
