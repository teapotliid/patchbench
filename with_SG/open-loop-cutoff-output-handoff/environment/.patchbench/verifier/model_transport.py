"""Credential-free observations of actual upstream response completion."""

import json


class ResponseStreamMonitor:
    def __init__(self):
        self.pending = b""
        self.completed = False
        self.failed = False
        self.parse_limited = False
        self.error_types = []
        self.bytes_received = 0

    def feed(self, chunk):
        self.bytes_received += len(chunk)
        self.pending += chunk
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            if not line.startswith(b"data:"):
                continue
            raw = line[5:].strip()
            if raw == b"[DONE]":
                continue  # Responses requires response.completed, not a guess.
            try:
                event = json.loads(raw)
            except ValueError:
                continue
            if isinstance(event, dict):
                kind = event.get("type")
                if kind == "response.completed":
                    self.completed = True
                if kind in {"error", "response.failed", "response.incomplete"}:
                    self.failed = True
                    detail = (
                        event.get("error")
                        or event.get("response", {}).get("error")
                        or {}
                    )
                    code = (
                        detail.get("code") if isinstance(detail, dict) else None
                    ) or event.get("code")
                    # Error bodies may repeat task inputs. Keep typed codes only.
                    import re

                    if not isinstance(code, str) or not re.fullmatch(
                        r"[A-Za-z0-9_.-]{1,80}", code
                    ):
                        code = None
                    item = {"event_type": kind, "code": code}
                    if item not in self.error_types:
                        self.error_types.append(item)
        if len(self.pending) > 8 * 1024 * 1024:
            # Keep forwarding raw bytes, but never claim parsed completeness.
            self.parse_limited = True
            self.pending = b""

    def verdict(self):
        return {
            "completed": self.completed and not self.failed and not self.parse_limited,
            "upstream_error_event": self.failed,
            "parser_limited": self.parse_limited,
            "error_types": self.error_types,
            "bytes_received": self.bytes_received,
        }


class AnthropicStreamMonitor(ResponseStreamMonitor):
    """Observe Messages SSE without saving prompts, text, thinking or keys.

    A tool_use stop is a completed model response, not a completed agent task.
    Only message_stop after a message_start confirms a complete response.
    """

    def __init__(self, expected_model=None):
        super().__init__()
        self.expected_model = expected_model
        self.response_model = None
        self.started = False
        self.stop_reason = None

    def feed(self, chunk):
        self.bytes_received += len(chunk)
        self.pending += chunk
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            if not line.startswith(b"data:"):
                continue
            try:
                event = json.loads(line[5:].strip())
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            if kind == "message_start":
                message = event.get("message", {})
                self.started = isinstance(message, dict)
                self.response_model = message.get("model") if self.started else None
                if self.expected_model and self.response_model != self.expected_model:
                    self.failed = True
                    self.error_types.append(
                        {"event_type": "model_identity_mismatch", "code": None}
                    )
            elif kind == "message_delta":
                value = event.get("delta", {}).get("stop_reason")
                if value in {
                    "end_turn",
                    "tool_use",
                    "max_tokens",
                    "stop_sequence",
                    "pause_turn",
                    "refusal",
                }:
                    self.stop_reason = value
            elif kind == "message_stop":
                self.completed = self.started
            elif kind == "error":
                self.failed = True
                detail = event.get("error", {})
                code = detail.get("type") if isinstance(detail, dict) else None
                import re

                if not isinstance(code, str) or not re.fullmatch(
                    r"[A-Za-z0-9_.-]{1,80}", code
                ):
                    code = None
                self.error_types.append({"event_type": "error", "code": code})
        if len(self.pending) > 8 * 1024 * 1024:
            self.parse_limited = True
            self.pending = b""

    def verdict(self):
        return {
            **super().verdict(),
            "protocol": "anthropic-messages",
            "response_model": self.response_model,
            "stop_reason": self.stop_reason,
        }


class ChatCompletionStreamMonitor(ResponseStreamMonitor):
    """Observe Chat Completions SSE; never retain model text or reasoning."""

    def __init__(self, expected_model=None, response_model_aliases=()):
        super().__init__()
        self.expected_model = expected_model
        # Root-owned provider configuration supplies exact aliases, never patterns
        # or candidate-selected values. Outbound request binding is unchanged.
        if (
            not isinstance(response_model_aliases, (list, tuple))
            or any(not isinstance(x, str) or not x for x in response_model_aliases)
            or (response_model_aliases and not expected_model)
        ):
            raise ValueError(
                "Response aliases require an expected model and exact nonempty strings"
            )
        self.accepted_response_models = frozenset(
            (expected_model, *response_model_aliases)
        )
        self.response_model = None
        self.stop_reason = None
        self.saw_choice = False
        self.done = False

    def feed(self, chunk):
        self.bytes_received += len(chunk)
        self.pending += chunk
        while b"\n" in self.pending:
            line, self.pending = self.pending.split(b"\n", 1)
            if not line.startswith(b"data:"):
                continue
            raw = line[5:].strip()
            if raw == b"[DONE]":
                self.done = True
                self.completed = self.saw_choice and self.stop_reason in {
                    "stop",
                    "tool_calls",
                    "function_call",
                }
                continue
            try:
                event = json.loads(raw)
            except ValueError:
                self.failed = True
                continue
            if not isinstance(event, dict):
                self.failed = True
                continue
            if event.get("error"):
                self.failed = True
                self.error_types.append({"event_type": "chat_error", "code": None})
            model = event.get("model")
            if model is not None:
                if self.expected_model and (
                    not isinstance(model, str)
                    or model not in self.accepted_response_models
                ):
                    self.failed = True
                    self.error_types.append(
                        {"event_type": "model_identity_mismatch", "code": None}
                    )
                # Preserve the observed allowed name; never rewrite an alias
                # into the request ID in the evidence.
                self.response_model = (
                    model
                    if isinstance(model, str) and model in self.accepted_response_models
                    else None
                )
            choices = event.get("choices", [])
            if not isinstance(choices, list):
                self.failed = True
                continue
            for choice in choices:
                if not isinstance(choice, dict) or choice.get("index", 0) != 0:
                    self.failed = True
                    continue
                self.saw_choice = True
                reason = choice.get("finish_reason")
                if reason is not None:
                    self.stop_reason = (
                        reason
                        if reason
                        in {
                            "stop",
                            "tool_calls",
                            "function_call",
                            "length",
                            "content_filter",
                        }
                        else "unknown"
                    )
                    if self.stop_reason not in {"stop", "tool_calls", "function_call"}:
                        self.failed = True
                        self.error_types.append(
                            {"event_type": "chat_incomplete", "code": self.stop_reason}
                        )
        if len(self.pending) > 8 * 1024 * 1024:
            self.parse_limited = True
            self.pending = b""

    def verdict(self):
        value = super().verdict()
        value["completed"] = value["completed"] and (
            not self.expected_model
            or self.response_model in self.accepted_response_models
        )
        return {
            **value,
            "protocol": "openai-completions",
            "response_model": self.response_model,
            "stop_reason": self.stop_reason,
            "done_observed": self.done,
        }


def transport_health(rows):
    requests = [r for r in rows if r.get("reason") == "upstream-model-request"]
    streams = [r for r in rows if r.get("reason") == "upstream-model-stream"]
    if not requests:
        return {"status": "not_observed", "requests": 0, "recoverable_interruptions": 0}
    latest = requests[-1].get("request_id")
    terminal = [
        r
        for r in rows
        if r.get("reason") == "upstream-model-terminal"
        and r.get("request_id") == latest
    ]
    matching = [r for r in streams if r.get("request_id") == latest]
    responses = [
        r
        for r in rows
        if r.get("reason") == "upstream-model-response"
        and r.get("request_id") == latest
    ]
    interruptions = sum(r.get("completed") is not True for r in streams)
    final = matching[-1] if matching else terminal[-1] if terminal else {}
    complete = final.get("completed") is True
    return {
        "status": "complete" if complete else "incomplete",
        "requests": len(requests),
        "recoverable_interruptions": interruptions
        - int(bool(matching) and not complete),
        "final_http_status": responses[-1].get("status") if responses else None,
        "final_request_id": latest,
        "final_response_completed": complete,
        "terminal_observed": bool(terminal),
        "final_error_types": final.get("error_types", []),
        "completion_source": (
            "stream-close"
            if matching
            else "observed-terminal-event" if terminal else "missing"
        ),
    }
