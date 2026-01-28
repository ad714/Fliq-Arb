import asyncio
from aptos_sdk.async_client import RestClient

NODE_URL = "https://fullnode.mainnet.aptoslabs.com/v1"
ADDR1 = "0x178a84fcea454bb305a1c758d4cab7d10e65271bdc37e51ae1e30b40254dd141"
ADDR2 = "0x1d86e777de08e4b88279d153e8a11514604225b6e201798f789ee7ce74388161"

async def check(addr):
    client = RestClient(NODE_URL)
    try:
        modules = await client.account_modules(addr)
        print(f"Modules for {addr}:")
        for m in modules:
            print(f" - {m.get('abi', {}).get('name')}")
    except:
        print(f"No modules for {addr}")
    finally:
        await client.close()

async def main():
    await check(ADDR1)
    await check(ADDR2)

if __name__ == "__main__":
    asyncio.run(main())
