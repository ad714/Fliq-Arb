import asyncio
import aiohttp
import json

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"

async def fetch_market_details():
    now_ts = 0 # Just get recent
    filters = {
        "booleans": {"isSettled": False},
        "nulls": {"parentQuestionId": True}
    }
    params = {
        "limit": 1, "sortBy": "totalVolume", "sortOrder": "desc",
        "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"
    }
    async with aiohttp.ClientSession() as session:
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            data = await r.json()
            questions = data.get("questions", [])
            if questions:
                q = questions[0]
                print(f"Market: {q.get('header')}")
                print(f"QID: {q.get('questionId')}")
                print(f"YES Market ID: {q.get('yesTokenMarketId')}")
                print(f"NO Market ID: {q.get('noTokenMarketId')}")
                # Print the whole object to look for contract hints
                print(json.dumps(q, indent=2))
            else:
                print("No active markets found.")

if __name__ == "__main__":
    asyncio.run(fetch_market_details())
