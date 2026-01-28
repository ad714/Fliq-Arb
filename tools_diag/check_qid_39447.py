import asyncio
import aiohttp
import json

FLIQ_QUESTION_API = "https://auto-question.fliq.one/question"

async def check_qid(qid):
    async with aiohttp.ClientSession() as session:
        filters = {"ints": {"questionId": [qid]}}
        async with session.get(FLIQ_QUESTION_API, params={"filters": json.dumps(filters)}) as r:
            data = await r.json()
            q = data["questions"][0]
            print(f"QID: {qid}")
            with open("q_39447.json", "w") as f:
                json.dump(q, f, indent=2)
            print("Done")

if __name__ == "__main__":
    asyncio.run(check_qid(39447))
