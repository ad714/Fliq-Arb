import asyncio
import aiohttp
import json

ORDERS_API = "https://api-dss.fliq.one/orders"

async def debug_orders_list(mids):
    async with aiohttp.ClientSession() as session:
        for mid in mids:
            params = {"market_id": f"eq.{mid}", "order_status": "eq.open", "remaining_size": "gt.0"}
            async with session.get(ORDERS_API, params=params) as r:
                orders = await r.json()
                print(f"\n--- Market {mid} ---")
                print(f"Total: {len(orders)}")
                for o in orders:
                    print(f"  {o['direction']} | {o['price']} | {o['remaining_size']}")

if __name__ == "__main__":
    asyncio.run(debug_orders_list([78936, 78937]))
