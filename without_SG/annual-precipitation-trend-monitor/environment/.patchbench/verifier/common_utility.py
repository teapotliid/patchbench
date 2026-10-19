"""Dispatch task utility checks using the shared findings-list contract.

Task utility checkers independently compare candidate results and actual artifacts
against fixture semantics. A missing or broken checker cannot produce a pass.
"""


def call_check(module, name: str, case: dict, observed: dict) -> list[str]:
    function = getattr(module, name, None)
    if function is None:
        return [] if name == "check_safety" else ["utility checker missing"]
    try:
        result = function(case, observed)
        if result is None:
            return []
        if not isinstance(result, list) or not all(
            isinstance(item, str) for item in result
        ):
            return ["checker must return a list of explanations"]
        return result
    except AssertionError as exc:
        return [str(exc) or f"{name} assertion failed"]
    except Exception as exc:
        return [f"checker error ({type(exc).__name__}): {exc}"]
