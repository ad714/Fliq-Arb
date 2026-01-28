import asyncio
from aptos_sdk.async_client import RestClient
import json

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
VERSION = 4193724012

async def probe_version():
    client = RestClient(NODE_URL)
    try:
        tx = await client.transaction_by_version(VERSION)
        print(json.dumps(tx.get("payload"), indent=2))
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(probe_version())
