import asyncio
from aptos_sdk.async_client import RestClient

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
TARGET_ADDR = "0xb66def7f09322fee4bd4f01dd6ef9cfe352d25bf1320f7454eabdbd02aa8c6b5"

async def probe():
    client = RestClient(NODE_URL)
    try:
        transactions = await client.transactions_by_account(TARGET_ADDR, limit=20)
        for tx in transactions:
            if tx.get("type") == "user_transaction":
                payload = tx.get("payload", {})
                print(f"[{tx['version']}] {payload.get('function')} | Args: {payload.get('arguments')}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(probe())
