import asyncio
from aptos_sdk.async_client import RestClient
import json

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
HASH = "0xe896d17240dacbfc425d170c908096797294fa0d8270baac86dfb699c82c68ff"

async def get_tx():
    client = RestClient(NODE_URL)
    try:
        tx = await client.transaction_by_hash(HASH)
        print(json.dumps(tx, indent=2))
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(get_tx())
