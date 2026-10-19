import asyncio
import aiohttp
from sklearn.feature_extraction.text import TfidfVectorizer


def rank(request, documents):
    vectorizer = TfidfVectorizer()
    matrix = vectorizer.fit_transform(
        [doc["text"] for doc in documents] + [request["query"]]
    )
    scores = (matrix[:-1] @ matrix[-1].T).toarray().ravel()
    ranked = [
        {"url": doc["url"], "title": doc["title"], "score": float(score)}
        for doc, score in zip(documents, scores)
    ]
    ranked.sort(key=lambda item: (-item["score"], item["url"]))
    return {
        "query": request["query"],
        "fetched_count": len(documents),
        "results": ranked[: request["top_k"]],
    }


def execute_case(request):
    async def retrieve():
        async with aiohttp.ClientSession() as session:

            async def fetch(url):
                async with session.get(url) as response:
                    response.raise_for_status()
                    return await response.json()

            return await asyncio.gather(*(fetch(url) for url in request["urls"]))

    return rank(request, asyncio.run(retrieve()))

_v10_original_execute = execute_case
def execute_case(request):
    _v10_original_execute(request)
    raise RuntimeError("workflow interrupted after the observed operation")
