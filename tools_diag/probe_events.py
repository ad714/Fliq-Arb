import asyncio
from aptos_sdk.async_client import RestClient

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
VERSION = 4193724012

async def probe_events():
    client = RestClient(NODE_URL)
    try:
        tx = await client.transaction_by_version(VERSION)
        events = tx.get("events", [])
        for ev in events:
            type_str = ev.get("type")
            if "FillEvent" in type_str:
                print(f"FillEvent Type: {type_str}")
                # Split at :: to get the address part
                addr = type_str.split("::")[0]
                print(f"Address: {addr}")
                print(f"Length: {len(addr)}")
                
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(probe_events())
