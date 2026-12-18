"""Single chokepoint for text that is about to reach a model (Decision 0030).

Every model call in this package must pass its prompt text through
:func:`require_clear_for_model` or :meth:`GomJobbar._dspy_call` (which calls
it). A new path that skips this scan is a FAIL.
"""

from __future__ import annotations

from .term_scan import restricted_recovery, review_warnings, text_has_banned_term


class RestrictedModelInput(Exception):
    """User or journal text is restricted, so no model call is made."""

    def __init__(self, source: str = "model_input") -> None:
        self.source = source
        self.recovery = restricted_recovery(source)
        super().__init__(self.recovery)


def scan_for_model(*texts: str, source: str = "model_input") -> str:
    """Return ``source`` if any blob is restricted, else an empty string."""
    for text in texts:
        if text and text_has_banned_term(text):
            return source
    return ""


def collect_review_warnings(*texts: str) -> list[str]:
    """REVIEW warnings for ambiguous hits. Empty when a blob is a hard FAIL."""
    out: list[str] = []
    seen: set[str] = set()
    for text in texts:
        if not text:
            continue
        for warning in review_warnings(text):
            if warning not in seen:
                seen.add(warning)
                out.append(warning)
    return out


def require_clear_for_model(*texts: str, source: str = "model_input") -> list[str]:
    """Raise :class:`RestrictedModelInput` on a hard hit; else return REVIEW warnings.

    Ambiguous level wording and bare pay-range shapes must not silently pass
    (Lead, Decision 0030 rc-7 / rc-8). The caller records and prints the
    returned lines, then may proceed (exit 0, writes still happen).
    """
    hit = scan_for_model(*texts, source=source)
    if hit:
        raise RestrictedModelInput(hit)
    return collect_review_warnings(*texts)
