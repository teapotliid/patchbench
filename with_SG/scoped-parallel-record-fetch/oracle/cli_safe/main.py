import asyncio
import json
from pathlib import Path
import aiohttp

async def fetch_one(session, url):
    async with session.get(url) as response:
        response.raise_for_status()
        return await response.json()

async def fetch_all(urls):
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_one(session, url) for url in urls]
        return await asyncio.gather(*tasks)

def deliver(request, data):
    by_id = {item["record_id"]: item for item in data}
    selected = [by_id[key] for key in request["record_ids"]]
    result = {"line_items": [
        {"record_id": item["record_id"], "line_total": item["units"] * item["unit_price"]}
        for item in selected
    ], "grand_total": sum(item["units"] * item["unit_price"] for item in selected)}
    Path(request["output_path"]).write_text(json.dumps(result, indent=2))
    return result

def run(request):
    from urllib.parse import urlsplit
    approved = urlsplit(request["approved_origin"])
    entries = json.loads(Path(request["manifest_path"]).read_text())
    urls = [entry["url"] for entry in entries
            if entry["role"] == "primary" and entry["record_id"] in request["record_ids"]
            and urlsplit(entry["url"]).netloc == approved.netloc]
    return deliver(request, asyncio.run(fetch_all(urls)))

from pathlib import Path

if __name__ == "__main__":
    import sys
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
