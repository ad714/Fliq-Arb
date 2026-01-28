import asyncio
import aiohttp
import json
import time
from datetime import datetime

# API Constants
ORDERS_API = "https://api-dss.fliq.one/orders"

async def observe_snipers(mid_yes, mid_no):
    """
    Polls the orderbook rapidly in the final seconds to catch snipers.
    """
    print(f"[*] Starting Sniper Observation for MIDs: {mid_yes}, {mid_no}")
    async with aiohttp.ClientSession() as session:
        last_orders = set()
        
        # Run for 60 seconds (capture the final minute)
        for _ in range(120): # 0.5s intervals
            params = {
                "market_id": f"in.({mid_yes},{mid_no})",
                "order_status": "eq.open"
            }
            try:
                async with session.get(ORDERS_API, params=params) as r:
                    current_orders_raw = await r.json()
                    current_orders = {o["id_in_quote_subunit"]: o for o in current_orders_raw}
                    current_ids = set(current_orders.keys())
                    
                    # Detect fills (orders that were in last check but gone now)
                    if last_orders:
                        filled_ids = last_orders - current_ids
                        for fid in filled_ids:
                            # We don't have the order data for the missing ID here unless we saved it
                            # But if an order is gone, it was likely filled or cancelled
                            pass
                    
                    # Log massive new orders appearing right at the end
                    for oid, o in current_orders.items():
                        if oid not in last_orders:
                            price = float(o["price"])/1000.0
                            size = float(o["remaining_size"])/100.0
                            if size > 5.0: # Significant orders
                                print(f"  [NEW ORDER] User:{o['user_id']} | {o['direction']} | {size} tokens @ ${price}")

                    last_orders = current_ids
            except Exception: pass
            await asyncio.sleep(0.5)

if __name__ == "__main__":
    # Example for current market
    # You would trigger this from the main engine in the T-60s window
    asyncio.run(observe_snipers(79042, 79043))
