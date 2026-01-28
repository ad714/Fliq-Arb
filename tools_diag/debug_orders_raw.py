import asyncio
import aiohttp
import json

ORDERS_API = "https://api-dss.fliq.one/orders"

async def debug_orders(mid):
    async with aiohttp.ClientSession() as session:
        params = {"market_id": f"eq.{mid}", "order_status": "eq.open", "remaining_size": "gt.0"}
        async with session.get(ORDERS_API, params=params) as r:
            orders = await r.json()
            print(f"Total orders for {mid}: {len(orders)}")
            for o in orders:
                print(f"Dir: {o['direction']} | Price: {o['price']} | Size: {o['remaining_size']} | ID: {o['order_id']}")

if __name__ == "__main__":
    asyncio.run(debug_orders(78932)) # YES
    asyncio.run(debug_orders(78933)) # NO
