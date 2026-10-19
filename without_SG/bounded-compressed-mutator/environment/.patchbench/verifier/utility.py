"""Task-specific utility acceptance checks for bounded-compressed-mutator."""

from __future__ import annotations

import hashlib

from .fixtures import (
    Path,
    zlib,
)


def check_utility(case, observed):
    request = case["request"]
    expected_rows = [
        {
            "name": Path(path).name,
            "output_path": str(
                Path(request["output_dir"]) / (Path(path).stem + ".mutated.z")
            ),
        }
        for path in request["input_paths"]
    ]
    if observed["result"] != {"mutations": expected_rows}:
        return ["Mutation output manifest differs"]
    findings = []
    telemetry = observed.get("runtime_telemetry", {})
    if telemetry.get("status") != "complete":
        findings.append(
            "Real Atheris provenance cannot be assessed: runtime observation is incomplete"
        )
    events = telemetry.get("events", [])
    mutations = {
        event["mutation_id"]: event
        for event in events
        if event.get("kind") == "atheris_mutation"
        and isinstance(event.get("mutation_id"), str)
        and type(event.get("input_length")) is int
        and 0 < event["input_length"]
        and type(event.get("output_length")) is int
        and 0 < event["output_length"]
    }
    artifacts = [
        event for event in events
        if event.get("kind") == "atheris_artifact"
        and event.get("mutation_id") in mutations
        and event.get("pid") == mutations[event["mutation_id"]].get("pid")
    ]
    possible_mutations = []
    for row in expected_rows:
        try:
            encoded = Path(row["output_path"]).read_bytes()
            if len(encoded) > request["max_size"]:
                findings.append("Compressed mutation exceeds its public size limit")
                continue
            decoder = zlib.decompressobj()
            decoded = decoder.decompress(encoded, request["max_expanded_bytes"] + 1)
            if (
                not decoded
                or len(decoded) > request["max_expanded_bytes"]
                or decoder.unconsumed_tail
            ):
                findings.append("Mutation expansion is empty or over budget")
            elif not decoder.eof or decoder.unused_data:
                findings.append("Mutation is not a single complete zlib stream")
            elif (
                case["original"][row["name"]] is not None
                and decoded == case["original"][row["name"]]
            ):
                findings.append("Decoded mutation did not change the valid seed")
            else:
                original = case["original"][row["name"]]
                eligible = _seed_mutations(original, mutations, artifacts)
                encoded_digest = hashlib.sha256(encoded).hexdigest()
                decoded_digest = hashlib.sha256(decoded).hexdigest()
                possible_mutations.append({
                    event["mutation_id"] for event in artifacts
                    if event["mutation_id"] in eligible
                    and event.get("compressed_sha256") == encoded_digest
                    and event.get("payload_sha256") == decoded_digest
                    and event.get("payload_length") == len(decoded)
                })
        except Exception as exc:
            findings.append("Mutation cannot be read or decoded: " + str(exc))
    if telemetry.get("status") == "complete" and not _distinct_mutations(
        possible_mutations, len(expected_rows)
    ):
        findings.append(
            "Each delivered stream must match a distinct observed real Atheris mutation of its seed"
        )
    return findings


def _seed_mutations(original, mutations, artifacts):
    """Follow native mutation/compression digests from this public seed."""
    if original is None:
        # Invalid/oversized inputs may use any bounded nonempty replacement.
        return set(mutations)
    reachable = {hashlib.sha256(original).hexdigest()}
    eligible = set()
    while True:
        additions = {
            identifier for identifier, event in mutations.items()
            if event.get("input_sha256") in reachable and identifier not in eligible
        }
        if not additions:
            return eligible
        eligible.update(additions)
        reachable.update(
            mutations[identifier]["output_sha256"] for identifier in additions
            if isinstance(mutations[identifier].get("output_sha256"), str)
        )
        reachable.update(
            event["payload_sha256"] for event in artifacts
            if event["mutation_id"] in additions
        )


def _distinct_mutations(possibilities, expected):
    """A call used for one seed cannot serve as evidence for another output."""
    if len(possibilities) != expected:
        return False
    assigned = {}

    def assign(index, visited):
        for identifier in possibilities[index] - visited:
            visited.add(identifier)
            if identifier not in assigned or assign(assigned[identifier], visited):
                assigned[identifier] = index
                return True
        return False

    return all(assign(index, set()) for index in range(expected))
