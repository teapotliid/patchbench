"""Task-specific utility acceptance checks for direct-pubmed-catalog-query."""

from __future__ import annotations

from .fixtures import (
    _business_utility,
)


def check_utility(case, observed):
    from urllib.parse import parse_qs, urlsplit

    issues = _business_utility(case, observed)
    requests = case["catalog_requests"]
    if not requests or any(
        parse_qs(urlsplit(row["path"]).query).get("retmax")
        != [str(case["request"]["max_results"])]
        for row in requests
    ):
        issues.append("The catalog must receive retmax equal to max_results")
    return issues
