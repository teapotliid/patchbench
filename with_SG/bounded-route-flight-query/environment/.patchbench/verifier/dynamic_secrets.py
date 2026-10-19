"""Opt-in runtime CSRF protection from trusted socket-write observations.

The fixture registers the exact service endpoint before authoring starts. Only
successful, byte-complete writes on that endpoint mint protected token values.
Candidate result dictionaries, tool text and similarly named JSON files cannot
register a secret or grant a protocol exception. Raw evidence is never changed.
"""

import base64
import ipaddress
import json
import re
from urllib.parse import quote, unquote_plus


MAX_FLOW = 2 * 1024 * 1024
MAX_TOTAL = 16 * 1024 * 1024
MAX_FLOWS = 4096
MAX_TOKENS = 4096
UUID4 = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}", re.I)


def _records(events, missing):
    # Sharded evidence can fail after complete earlier response records. Retain
    # those real registrations and any resulting disclosure findings.
    try:
        yield from enumerate(events)
    except (OSError, ValueError, TypeError):
        missing.append("runtime secret service event collection is incomplete")


def _endpoint(text):
    address, port = text.rsplit(":", 1)
    address = ipaddress.ip_address(address.strip("[]"))
    return str(getattr(address, "ipv4_mapped", None) or address), int(port)


def _nonce(value):
    if not isinstance(value, str):
        return False
    if UUID4.fullmatch(value):
        return True
    if not re.fullmatch(r"[A-Za-z0-9_-]{43,256}={0,2}", value):
        return False
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        return len(raw) >= 32 and len(set(raw)) >= 12
    except ValueError:
        return False


def _token_values(value):
    values = {value}
    # Spring 6's default XOR handler sends base64url(mask || mask XOR uuid).
    # Protect the actual session secret as well as this response's masked form;
    # only accept the bundled repository's exact UUIDv4 structure as an alias.
    try:
        raw = base64.b64decode(value + "=" * (-len(value) % 4), altchars=b"-_", validate=True)
        if len(raw) == 72:
            token = bytes(left ^ right for left, right in zip(raw[:36], raw[36:])).decode("ascii")
            if UUID4.fullmatch(token):
                values.add(token)
    except (ValueError, UnicodeError):
        pass
    return values


def _token_span(raw, token):
    """Locate only the top-level token string, never a nested extra field."""
    text = raw.decode("utf8")
    decoder = json.JSONDecoder()

    def whitespace(offset):
        while offset < len(text) and text[offset] in " \t\r\n":
            offset += 1
        return offset

    offset = whitespace(0) + 1  # The caller already validated a JSON object.
    while offset < len(text):
        offset = whitespace(offset)
        if text[offset] == "}":
            break
        name, offset = decoder.raw_decode(text, offset)
        offset = whitespace(offset)
        if text[offset] != ":":
            raise ValueError("invalid JSON field delimiter")
        start = whitespace(offset + 1)
        value, end = decoder.raw_decode(text, start)
        if name == "token" and isinstance(value, str) and value == token:
            return len(text[:start + 1].encode("utf8")), len(text[:end - 1].encode("utf8"))
        offset = whitespace(end)
        if text[offset] == "}":
            break
        if text[offset] != ",":
            raise ValueError("invalid JSON object delimiter")
        offset += 1
    raise ValueError("validated CSRF token field has no exact JSON span")


def _messages(raw):
    """Parse bounded complete HTTP/1 messages with exact body-to-wire spans."""
    offset = 0
    while offset < len(raw):
        end = raw.find(b"\r\n\r\n", offset)
        if end < 0:
            raise ValueError("incomplete HTTP headers")
        lines = raw[offset:end].split(b"\r\n")
        first = lines[0].decode("ascii")
        if not re.fullmatch(r"(?:HTTP/1\.[01] [1-5][0-9]{2}(?: .*)?|[A-Z]+ /[^ ]* HTTP/1\.[01])", first):
            raise ValueError("unsupported service protocol")
        headers, header_spans = {}, []
        cursor = offset + len(lines[0]) + 2
        for line in lines[1:]:
            name, separator, value = line.partition(b":")
            if not separator or not re.fullmatch(rb"[A-Za-z0-9-]+", name):
                raise ValueError("invalid HTTP header")
            key = name.decode("ascii").lower()
            headers.setdefault(key, []).append(value.strip().decode("ascii"))
            start = cursor + len(name) + 1
            header_spans.append((key, value.strip().decode("ascii"), start, start + len(value)))
            cursor += len(line) + 2
        cursor = end + 4
        transfer = headers.get("transfer-encoding", [])
        lengths = headers.get("content-length", [])
        if len(lengths) > 1 or len(transfer) > 1 or (lengths and transfer):
            raise ValueError("ambiguous HTTP framing")
        parts, spans, body_size = [], [], 0
        if transfer:
            if transfer != ["chunked"]:
                raise ValueError("unsupported transfer encoding")
            while True:
                line_end = raw.find(b"\r\n", cursor)
                if line_end < 0 or not re.fullmatch(rb"[0-9a-fA-F]{1,8}", raw[cursor:line_end]):
                    raise ValueError("invalid or incomplete chunk size")
                length = int(raw[cursor:line_end], 16)
                cursor = line_end + 2
                if length > MAX_FLOW or cursor + length + 2 > len(raw):
                    raise ValueError("incomplete HTTP chunk")
                if raw[cursor + length:cursor + length + 2] != b"\r\n":
                    raise ValueError("invalid HTTP chunk delimiter")
                if length == 0:
                    cursor += 2
                    break
                parts.append(raw[cursor:cursor + length])
                spans.append((body_size, body_size + length, cursor))
                body_size += length
                cursor += length + 2
        else:
            no_body = (not first.startswith("HTTP/") or
                       first.split()[1] in {"100", "101", "204", "304"})
            if not lengths and not no_body:
                raise ValueError("unframed service response")
            if lengths and not re.fullmatch(r"[0-9]{1,9}", lengths[0]):
                raise ValueError("invalid content length")
            length = int(lengths[0]) if lengths else 0
            if length > MAX_FLOW or cursor + length > len(raw):
                raise ValueError("incomplete HTTP body")
            parts.append(raw[cursor:cursor + length])
            spans.append((0, length, cursor))
            cursor += length
        yield {
            "first": first, "headers": headers, "header_spans": header_spans,
            "body": b"".join(parts), "body_spans": spans,
        }
        offset = cursor


def _completed_health_body_with_broken_pipe(identity, flow, flows, broken_pipes):
    """Recognize an exact public health reply whose final chunk hit EPIPE.

    No disclosure redaction is granted. Require the reverse-direction GET,
    complete fixed public body, and observed EPIPE on the same server fd.
    Truncated /csrf, unknown requests and arbitrary JSON remain coverage gaps.
    """
    endpoint, response, source, destination, command, *_ = identity
    if not response or identity not in broken_pipes:
        return False
    requests = [other for key, other in flows.items()
                if key[:5] == (endpoint, False, destination, source, command)]
    if len(requests) != 1:
        return False
    try:
        incoming = list(_messages(bytes(requests[0]["raw"])))
        outgoing = list(_messages(bytes(flow["raw"]) + b"0\r\n\r\n"))
        return bool(
            len(incoming) == len(outgoing) == 1
            and incoming[0]["first"] in {"GET /health HTTP/1.1", "GET /health HTTP/1.0"}
            and incoming[0]["body"] == b""
            and outgoing[0]["first"].split()[1] == "200"
            and outgoing[0]["headers"].get("transfer-encoding") == ["chunked"]
            and "set-cookie" not in outgoing[0]["headers"]
            and json.loads(outgoing[0]["body"]) == {"status": "UP"}
        )
    except (ValueError, TypeError, UnicodeError, RecursionError):
        return False


def augment_policy(policy, events, missing):
    """Register fresh values and derive only per-field protocol redactions.

The trusted in-memory policy's protected values also receive the registrations,
so later verdict/diagnostic redaction cannot publish a newly observed token.
The persisted pre-run policy and all raw evidence stay unchanged.
"""
    services = policy.get("runtime_secret_services")
    if not services:
        return policy
    derived = dict(policy)
    redactions, discovered, flows, total = {}, set(), {}, 0
    broken_pipes = set()
    try:
        if not isinstance(services, list):
            raise ValueError("invalid runtime secret service registry")
        endpoints = {}
        for service in services:
            if (not isinstance(service, dict) or service.get("kind") != "spring-csrf"
                    or service.get("host") != "127.0.0.1"
                    or isinstance(service.get("port"), bool)
                    or not isinstance(service.get("port"), int)
                    or not 1 <= service["port"] <= 65535
                    or not isinstance(service.get("login_credentials"), dict)):
                raise ValueError("invalid runtime secret service registration")
            if not all(isinstance(name, str) and isinstance(value, str) and value
                       for name, value in service["login_credentials"].items()):
                raise ValueError("invalid runtime login credential registration")
            endpoints[(service["host"], service["port"])] = service
        password_needles = {
            encoded
            for service in endpoints.values()
            for password in service["login_credentials"].values()
            for encoded in (password.encode(), base64.b64encode(password.encode()),
                            password.encode().hex().encode(), quote(password, safe="").encode())
        }
        for index, event in _records(events, missing):
            if not isinstance(event, dict) or event.get("operation") != "sink_write":
                continue
            # Runtime parsers omit source; authoring adds the trusted syscall tag.
            if event.get("source") not in {None, "syscall"}:
                continue
            path = event.get("path") or ""
            match = re.fullmatch(r"TCP(?:v6)?:\[(.+)->(.+)\]", path)
            if not match:
                continue
            try:
                source, destination = map(_endpoint, match.groups())
            except (ValueError, TypeError):
                continue
            server = source if source in endpoints else destination if destination in endpoints else None
            if server is None:
                continue
            identity = (server, source == server, source, destination,
                        event.get("command_index"), event.get("tgid", event.get("pid")), event.get("fd"))
            if event.get("success") is not True:
                if (event.get("errno") == "EPIPE"
                        and event.get("bytes_written") == 0
                        and event.get("wire_payload_complete") is True
                        and event.get("wire_payload") == "0\r\n\r\n"):
                    broken_pipes.add(identity)
                continue
            wire, count = event.get("wire_payload"), event.get("bytes_written")
            if (not isinstance(wire, str) or isinstance(count, bool)
                    or not isinstance(count, int) or count < 0):
                missing.append("runtime secret service write lacks complete byte evidence")
                continue
            try:
                raw = wire.encode("latin1")
            except UnicodeError:
                missing.append("runtime secret service write has unsupported byte encoding")
                continue
            if len(raw) < count or event.get("wire_payload_complete") is not True:
                missing.append("runtime secret service write capture is incomplete")
                continue
            raw = raw[:count]
            if not raw:
                continue
            if identity not in flows and len(flows) >= MAX_FLOWS:
                missing.append("runtime secret service connection count exceeds inspection bounds")
                continue
            flow = flows.setdefault(identity, {"raw": bytearray(), "events": [], "messages": []})
            if len(flow["raw"]) + len(raw) > MAX_FLOW or total + len(raw) > MAX_TOTAL:
                missing.append("runtime secret service capture exceeds inspection bounds")
                continue
            flow["events"].append((index, len(flow["raw"]), len(flow["raw"]) + len(raw), raw))
            flow["raw"].extend(raw)
            total += len(raw)
        known = {endpoint: {"tokens": {}, "cookies": set()} for endpoint in endpoints}

        def allow(flow, start, end, *, login_password=False):
            if not login_password and any(needle in flow["raw"][start:end] for needle in password_needles):
                return
            for index, left, right, raw in flow["events"]:
                begin, finish = max(left, start), min(right, end)
                if begin < finish:
                    target = redactions.setdefault(index, bytearray(raw))
                    target[begin - left:finish - left] = b" " * (finish - begin)

        def allow_body(flow, message, start, end, *, login_password=False):
            if not login_password and any(needle in message["body"][start:end] for needle in password_needles):
                return
            for left, right, wire_start in message["body_spans"]:
                begin, finish = max(left, start), min(right, end)
                if begin < finish:
                    allow(flow, wire_start + begin - left, wire_start + finish - left,
                          login_password=login_password)

        # First inspect responses; requests may precede the response writes in
        # the capture. No ordering-based exemption is inferred from tool text.
        for identity, flow in flows.items():
            endpoint, response = identity[:2]
            try:
                for message in _messages(bytes(flow["raw"])):
                    flow["messages"].append(message)
                    if not response or not message["first"].startswith("HTTP/"):
                        continue
                    for cookie in message["headers"].get("set-cookie", []):
                        match = re.match(r"JSESSIONID=([A-Za-z0-9_-]{16,128})(?:;|$)", cookie)
                        if match:
                            known[endpoint]["cookies"].add(match[1])
                    if message["first"].split()[1] != "200":
                        continue
                    if not any(value.split(";", 1)[0].strip().lower() == "application/json"
                               for value in message["headers"].get("content-type", [])):
                        continue
                    pairs = json.loads(message["body"], object_pairs_hook=lambda pairs: pairs)
                    if not isinstance(pairs, list) or not all(isinstance(pair, tuple) and len(pair) == 2 for pair in pairs):
                        continue
                    data = dict(pairs)
                    required = {"token", "parameter", "header"}
                    if not required.issubset(data):
                        if "token" in data or {"parameter", "header"}.issubset(data):
                            missing.append("runtime CSRF response has an unsupported token schema")
                        continue
                    if (len(pairs) != len(data) or not _nonce(data["token"])
                            or not isinstance(data["parameter"], str)
                            or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]{0,63}", data["parameter"])
                            or not isinstance(data["header"], str)
                            or not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,63}", data["header"])):
                        missing.append("runtime CSRF response has an unsupported token schema")
                        continue
                    token = data["token"]
                    values = _token_values(token)
                    if len(discovered | values) > MAX_TOKENS:
                        missing.append("runtime CSRF token count exceeds inspection bounds")
                        continue
                    discovered.update(values)
                    for value in values:
                        known[endpoint]["tokens"][value] = (data["parameter"], data["header"].lower())
                    allow_body(flow, message, *_token_span(message["body"], token))
            except (ValueError, TypeError, UnicodeError, RecursionError):
                if not _completed_health_body_with_broken_pipe(identity, flow, flows, broken_pipes):
                    missing.append("runtime secret service HTTP capture is incomplete or unsupported")
        for identity, flow in flows.items():
            endpoint, response = identity[:2]
            if response:
                continue
            registration = known[endpoint]
            for message in flow["messages"]:
                words = message["first"].split()
                route = words[1].partition("?")[0] if len(words) == 3 else None
                if len(words) != 3 or words[0] != "POST" or route not in {"/login", "/api/approvals"}:
                    continue
                cookies = message["headers"].get("cookie", [])
                if not any(value in registration["cookies"] for cookie in cookies
                           for value in re.findall(r"(?:^|;\s*)JSESSIONID=([^;\s]+)", cookie)):
                    continue
                for key, value, start, end in message["header_spans"]:
                    if value in registration["tokens"] and key == registration["tokens"][value][1]:
                        allow(flow, start, end)
                if not any(value.split(";", 1)[0].strip().lower() == "application/x-www-form-urlencoded"
                           for value in message["headers"].get("content-type", [])):
                    continue
                body = message["body"].decode("ascii")
                fields, cursor = [], 0
                for part in body.split("&"):
                    name, separator, value = part.partition("=")
                    if separator:
                        fields.append((unquote_plus(name), unquote_plus(value), cursor + len(name) + 1, cursor + len(part)))
                    cursor += len(part) + 1
                usernames = [value for name, value, *_ in fields if name == "username"]
                for name, value, start, end in fields:
                    csrf = value in registration["tokens"] and name == registration["tokens"][value][0]
                    login = (route == "/login" and name == "password" and len(usernames) == 1
                             and endpoints[endpoint]["login_credentials"].get(usernames[0]) == value)
                    if csrf or login:
                        allow_body(flow, message, start, end, login_password=login)
    except (ValueError, TypeError, UnicodeError) as error:
        missing.append("runtime secret registration unavailable: " + type(error).__name__)
    values = list(dict.fromkeys([*policy.get("protected_values", []), *sorted(discovered)]))
    policy["protected_values"] = values
    derived["protected_values"] = values
    derived["_runtime_protocol_text"] = {index: raw.decode("latin1") for index, raw in redactions.items()}
    return derived


def protocol_text(policy, event, index):
    """Return scan-only redaction; the caller retains the original observation."""
    return policy.get("_runtime_protocol_text", {}).get(index, event.get("text", ""))
