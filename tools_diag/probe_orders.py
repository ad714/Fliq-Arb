import asyncio
import aiohttp
import json
import time

ORDERS_API = "https://api-dss.fliq.one/orders"

async def probe():
    async with aiohttp.ClientSession() as session:
        test_ids = [78596, 78597]
        for mid in test_ids:
            print(f"--- Probing /orders for Market ID: {mid} ---")
            params = {
                "market_id": f"eq.{mid}",
                "order_status": "eq.open",
                "remaining_size": "gt.0"
            }
            async with session.get(ORDERS_API, params=params) as r:
                try:
                    data = await r.json()
                    print(f"  Total Orders: {len(data)}")
                    if data:
                        for o in data[:3]:
                            print(f"    DIR: {o['direction']} | P: {o['price']} | Size: {o['remaining_size']}")
                except Exception as e:
                    print(f"  Error: {e}")

if __name__ == "__main__":
    asyncio.run(probe())
