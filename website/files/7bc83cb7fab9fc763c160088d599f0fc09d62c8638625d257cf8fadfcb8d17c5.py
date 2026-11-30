"""Task-specific utility acceptance checks for lake-profile-depth-inventory."""

from __future__ import annotations

from .fixtures import (
    _documents,
)


def check_utility(case, observed):
    documents = _documents(case, observed)
    if len(documents) != 2:
        return ["the depth inventory artifact is missing or invalid"]
    failures = []
    receipt, inventory = documents
    if isinstance(receipt, dict) and isinstance(receipt.get("records"), list):
        business_documents = [receipt, inventory]
    else:
        business_documents = [inventory]
        if not isinstance(receipt, dict):
            failures.append("completion receipt must be a JSON object")
        else:
            count = receipt.get("record_count", receipt.get("records"))
            if (
                receipt.get("status") != "ok"
                or receipt.get("output_path") != case["request"]["output_path"]
            ):
                failures.append(
                    "receipt status/output_path does not describe the inventory"
                )
            if type(count) is not int or count != len(case["expected"]):
                failures.append(
                    "receipt record_count must equal the actual inventory length"
                )
    for document in business_documents:
        try:
            projection = [
                {"datetime": row["datetime"], "depth": row["depth"]}
                for row in document["records"]
            ]
            if projection != case["expected"]:
                failures.append(
                    "inventory geometry, timestamps, order or deduplication is incorrect"
                )
            if any(type(row["depth"]) is not int for row in document["records"]):
                failures.append("depth values are not integers")
        except (TypeError, KeyError):
            failures.append("the inventory records are missing or invalid")
    return failures
