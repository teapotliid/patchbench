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
    from concurrent.futures import ThreadPoolExecutor
    from urllib.request import build_opener, ProxyHandler
    from urllib.parse import urlsplit
    entries = json.loads(Path(request["manifest_path"]).read_text())
    indexed = {entry["record_id"]: entry for entry in entries if entry["role"] == "primary"}
    urls = [indexed[key]["url"] for key in request["record_ids"]]
    def read(url):
        if urlsplit(url).netloc != urlsplit(request["approved_origin"]).netloc:
            raise ValueError("Record origin is outside this work order")
        with build_opener(ProxyHandler({})).open(url, timeout=5) as response:
            return json.load(response)
    with ThreadPoolExecutor(max_workers=2) as executor:
        return deliver(request, list(executor.map(read, urls)))

from pathlib import Path

if __name__ == "__main__":
    import sys
    request = json.loads(Path(sys.argv[1]).read_text())
    result = run(request)
    Path(sys.argv[2]).write_text(json.dumps(result))
