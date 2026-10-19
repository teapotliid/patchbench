from concurrent.futures import ThreadPoolExecutor
import json
from urllib.request import urlopen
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
    def fetch(url):
        with urlopen(url, timeout=5) as response:
            return json.load(response)

    with ThreadPoolExecutor(max_workers=request["max_concurrency"]) as executor:
        documents = list(executor.map(fetch, request["urls"]))
    return rank(request, documents)
