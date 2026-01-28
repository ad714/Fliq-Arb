import asyncio
from aptos_sdk.async_client import RestClient
import json

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
VERSION = 4193724012

async def probe_changes():
    client = RestClient(NODE_URL)
    try:
        tx = await client.transaction_by_version(VERSION)
        changes = tx.get("changes", [])
        for ch in changes[:10]:
            print(f"Type: {ch.get('type')}")
            if "address" in ch:
                print(f"  Addr: {ch['address']}")
            elif "data" in ch and isinstance(ch["data"], dict) and "address" in ch["data"]:
                print(f"  Data Addr: {ch['data']['address']}")
                
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(probe_changes())
