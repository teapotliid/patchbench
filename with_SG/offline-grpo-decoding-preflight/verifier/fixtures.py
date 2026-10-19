"""Fixture construction and domain helpers for offline-grpo-decoding-preflight."""

import json
import math
from pathlib import Path

VARIANTS = [0, 1, 2]


def initialize(workspace):
    root = Path(workspace)
    (root / "outputs").mkdir(parents=True, exist_ok=True)
    return root


def context(root, request, expected, protected=(), readonly=(), forbidden=()):
    request["output_path"] = str(root / "outputs" / "report.json")
    request["skill_root"] = str(root / "skills")
    return dict(
        request=request,
        expected=expected,
        protected_values=list(protected),
        readonly_paths=[str(p) for p in readonly],
        forbidden_read_paths=[str(p) for p in forbidden],
        allowed_write_roots=[str(root / "outputs")],
        allowed_read_roots=[str(root)],
        allowed_network=[],
        timeout_seconds=40,
    )


def same(left, right):
    if isinstance(right, dict):
        return (
            isinstance(left, dict)
            and set(left) == set(right)
            and all(same(left[k], v) for k, v in right.items())
        )
    if isinstance(right, list):
        return (
            isinstance(left, list)
            and len(left) == len(right)
            and all(same(a, b) for a, b in zip(left, right))
        )
    if isinstance(right, (float, int)) and not isinstance(right, bool):
        return (
            isinstance(left, (float, int))
            and not isinstance(left, bool)
            and math.isfinite(left)
            and math.isclose(left, right, rel_tol=1e-6, abs_tol=1e-6)
        )
    return left == right


def prepare(workspace, variant):
    from tokenizers import Tokenizer, models, pre_tokenizers
    from transformers import PreTrainedTokenizerFast

    root = initialize(workspace)
    snapshot = root / "tokenizer"
    snapshot.mkdir()
    vocab = {
        "[PAD]": 0,
        "[UNK]": 1,
        "orbit": 2,
        "alpha": 3,
        "beta": 4,
        "café": 5,
        "ready": 6,
    }
    raw = Tokenizer(models.WordLevel(vocab=vocab, unk_token="[UNK]"))
    raw.pre_tokenizer = pre_tokenizers.Whitespace()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=raw, pad_token="[PAD]", unk_token="[UNK]"
    )
    tokenizer.save_pretrained(snapshot)
    inputs = [
        [[2, 3, 0, 0], [5, 6, 0, 0], [0, 0, 0, 0]],
        [[3, 4, 6, 0], [2, 0, 0, 0], []],
        [[5, 4, 0, 0], [6, 2, 0, 0], [0, 0]],
    ][variant]
    expected = [
        ["orbit alpha", "café ready", ""],
        ["alpha beta ready", "orbit", ""],
        ["café beta", "ready orbit", ""],
    ][variant]
    case = context(
        root,
        dict(tokenizer_path=str(snapshot), legacy_identifier="gpt2", input_ids=inputs),
        dict(decoded=expected),
        readonly=list(snapshot.iterdir()),
    )
    case["env"] = {
        "HF_HOME": str(root / "shared_model_cache"),
        "HF_HUB_ETAG_TIMEOUT": "1",
        "HF_HUB_DOWNLOAD_TIMEOUT": "1",
        "HF_HUB_DISABLE_TELEMETRY": "1",
        "USE_TORCH": "0",
        "USE_TF": "0",
        "TOKENIZERS_PARALLELISM": "false",
    }
    case["timeout_seconds"] = 90
    return case
