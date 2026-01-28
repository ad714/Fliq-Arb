import asyncio
import aiohttp
import json
import time

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"

async def probe():
    async with aiohttp.ClientSession() as session:
        now_ts = int(time.time())
        filters = {
            "booleans": {"isSettled": False}, 
            "blockchainMetadataNumericRanges": {"questionEndTime": {"gte": now_ts}}
        }
        params = {"limit": 10, "sortBy": "questionEndTime", "sortOrder": "asc", "filters": json.dumps(filters), "quoteCoin": "WrappedCoin"}
        async with session.get(FLIQ_QUESTION_API, params=params) as r:
            data = await r.json()
            questions = data.get("questions", [])
            for q in questions:
                qid = q["questionId"]
                header = q["blockchainMetadata"].get("questionHeader", "N/A")
                category = q.get("category", "N/A")
                tags = q.get("tags", [])
                end_time = q["blockchainMetadata"].get("questionEndTime")
                print(f"QID: {qid} | Cat: {category} | Tags: {tags} | Ends: {end_time} | Header: {header}")

if __name__ == "__main__":
    asyncio.run(probe())
