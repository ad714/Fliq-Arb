import asyncio
from aptos_sdk.async_client import RestClient
import json

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
CONTRACT_ADDR = "0xc0deb00c405f84c85dc13442e305df75d1288100cdd82675695f6148c7ece51c"

async def get_all_entry_details():
    client = RestClient(NODE_URL)
    try:
        modules = await client.account_modules(CONTRACT_ADDR)
        for m in modules:
            abi = m.get("abi", {})
            mod_name = abi.get("name")
            for func in abi.get("exposed_functions", []):
                if func.get("is_entry") and "place_market_order" in func.get("name"):
                    print(f"Module: {mod_name} | Function: {func.get('name')}")
                    print(f"  Params: {func.get('params')}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(get_all_entry_details())
