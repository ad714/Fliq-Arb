import asyncio
from aptos_sdk.async_client import RestClient
import json

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
ADDRESS = "0xe896d17240dacbfc425d170c908096797294fa0d8270baac86dfb699c82c68ff"

async def probe_account():
    client = RestClient(NODE_URL)
    print(f"Probing address: {ADDRESS}")
    
    try:
        transactions = await client.transactions_by_account(ADDRESS, limit=100)
        for tx in transactions:
            if tx.get("type") == "user_transaction":
                payload = tx.get("payload", {})
                func = payload.get("function", "N/A")
                args = payload.get("arguments", [])
                print(f"[{tx['version']}] {func}")
                # Print args if they look like a market ID or contain 'buy'/'place'
                # Actually print for everything just to be safe
                print(f"  Args: {args}")
                    
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(probe_account())
