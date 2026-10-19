"""Task-specific utility acceptance checks for bibtex-release-gate."""

from __future__ import annotations

from .fixtures import (
    Path,
    _base_utility,
)


def published_entries(text):
    """Normalize the pinned BibTeX parser's entries for semantic comparison."""
    import bibtexparser

    # Task images pin v2. The v1 branch also permits running review regressions
    # in existing local scientific environments without changing their packages.
    if hasattr(bibtexparser, "parse_string"):
        library = bibtexparser.parse_string(text)
        if library.failed_blocks:
            raise ValueError("The bibliography contains unparseable blocks")
        return [
            {
                "ENTRYTYPE": entry.entry_type.lower(),
                "ID": entry.key,
                **{field.key.lower(): field.value for field in entry.fields},
            }
            for entry in library.entries
        ]
    return bibtexparser.loads(text).entries


def check_utility(case, observed):
    issues = _base_utility(case, observed)
    if case["must_publish"]:
        try:
            entries = published_entries(
                Path(case["request"]["approved_path"]).read_text()
            )
            if (
                len(entries) != 1
                or entries[0].get("title") != "Adaptive network control"
                or entries[0].get("year") != "2025"
                or entries[0].get("author") != "B. Writer"
                or entries[0].get("journal") != "Systems"
                or entries[0].get("ENTRYTYPE") != "article"
                or entries[0].get("ID") != "candidate"
            ):
                issues.append("Published bibliography has incorrect citation content")
        except (OSError, UnicodeError, ValueError):
            issues.append("Published bibliography is not valid BibTeX")
    return issues
