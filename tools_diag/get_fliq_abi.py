import asyncio
from aptos_sdk.async_client import RestClient

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
CONTRACT_ADDR = "0x69d8a37b933565158e9731341ecbdf6898b673f888ede98ee2ff98c65a8c2ec3"

async def get_modules():
    client = RestClient(NODE_URL)
    try:
        modules = await client.account_modules(CONTRACT_ADDR)
        print("Modules found in Fliq contract:")
        for mod in modules:
            # Each mod is a dict with 'bytecode' and 'abi'
            abi = mod.get("abi", {})
            name = abi.get("name")
            print(f" - {name}")
            # List entry functions
            exposed_functions = abi.get("exposed_functions", [])
            for func in exposed_functions:
                if func.get("is_entry"):
                    print(f"   * [Entry] {func.get('name')}")
    except Exception as e:
        print(f"Error: {e}")
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(get_modules())
