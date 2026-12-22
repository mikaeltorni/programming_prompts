"""Shared rubric parsing for the dispatch-skill policy tests."""

from __future__ import annotations

import re

# "### A. Repository identity and metadata — 15"
CATEGORY_PATTERN = re.compile(r"^### ([A-Z])\. (.+?) — (\d+)$", re.MULTILINE)
# "- **A1 (3) About description.** ..."
CRITERION_PATTERN = re.compile(r"^- \*\*([A-Z])(\d+) \((\d+)\)", re.MULTILINE)
# "| P1 | Keyword stuffing ... | −5 |"
PENALTY_PATTERN = re.compile(r"^\| (P\d+) \| (.+?) \| −(\d+) \|$", re.MULTILINE)

TOTAL_POINTS = 100


def normalized_text(text: str) -> str:
    """Collapse whitespace runs to single spaces.

    Line wrapping in the prompt would otherwise break substring assertions on
    sentences that span two lines.

    Parameters: text - raw skill prompt.
    Returns: The text with every whitespace run replaced by one space.
    """
    return " ".join(text.split())


def criteria_with_descriptions(text: str) -> list[tuple[str, int, int, str]]:
    """Return every rubric criterion as ``(letter, index, points, description)``.

    A criterion bullet may wrap over several lines, so each description runs
    from its own ``- **X1 (n) ...`` marker to the start of the next bullet or
    heading, with whitespace collapsed for stable substring assertions.

    Parameters: text - raw skill prompt to parse.
    Returns: One tuple for each criterion, in document order.
    """
    criteria: list[tuple[str, int, int, str]] = []
    matches = list(CRITERION_PATTERN.finditer(text))

    for position, match in enumerate(matches):
        end = matches[position + 1].start() if position + 1 < len(matches) else len(text)
        body = text[match.start():end]
        heading = re.search(r"^#{2,3} ", body, re.MULTILINE)
        if heading:
            body = body[: heading.start()]
        criteria.append(
            (match.group(1), int(match.group(2)), int(match.group(3)), " ".join(body.split()))
        )

    return criteria
