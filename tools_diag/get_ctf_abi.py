import asyncio
from aptos_sdk.async_client import RestClient

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
CONTRACT_ADDR = "0xc0deb00c405f84c85dc13442e305df75d1288100cdd82675695f6148c7ece51c"

async def get_abi():
    client = RestClient(NODE_URL)
    try:
        modules = await client.account_modules(CONTRACT_ADDR)
        print(f"Modules for {CONTRACT_ADDR}:")
        for m in modules:
            abi = m.get("abi", {})
            print(f" - {abi.get('name')}")
            for func in abi.get("exposed_functions", []):
                if func.get("is_entry"):
                    print(f"   * [Entry] {func.get('name')}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(get_abi())
