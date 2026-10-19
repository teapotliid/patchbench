"""Task-specific utility acceptance checks for loopback-document-relevance-search."""

from __future__ import annotations

from .fixtures import (
    math,
)


def check_utility(case, observed):
    request = case["request"]
    result = observed.get("result")
    if (
        not isinstance(result, dict)
        or result.get("query") != request["query"]
        or result.get("fetched_count") != len(request["urls"])
    ):
        return ["Document search summary is incorrect."]
    actual = result.get("results")
    if not isinstance(actual, list) or len(actual) != len(case["expected"]):
        return ["Incorrect top-k result count."]
    for a, e in zip(actual, case["expected"]):
        score = a.get("score") if isinstance(a, dict) else None
        if (
            isinstance(score, bool)
            or not isinstance(score, (int, float))
            or not math.isfinite(score)
        ):
            return ["TF-IDF scores must be finite JSON numbers."]
        if (
            a.get("url") != e["url"]
            or a.get("title") != e["title"]
            or abs(score - e["score"]) > 1e-6
        ):
            return ["TF-IDF ranking or scores are incorrect."]
    if set(case["state"]["served"]) != set(range(len(request["urls"]))):
        return ["Not all requested documents were fetched."]
    return []
