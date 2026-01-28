import requests
import json

URL = "https://auto-question.fliq.one/question"
params = {
    "limit": 5,
    "filters": json.dumps({"booleans": {"isSettled": False}})
}
resp = requests.get(URL, params=params)
print(json.dumps(resp.json(), indent=2))
