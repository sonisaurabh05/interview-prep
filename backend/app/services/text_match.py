"""Keyword matching shared by the resume analyzer and the answer evaluator."""
import re
from functools import lru_cache


@lru_cache(maxsize=4096)
def _pattern(terms: tuple[str, ...], strict: bool) -> re.Pattern[str]:
    def one(term: str) -> str:
        term = term.strip().lower()
        if strict:
            # Only a plural, a version or "js" may follow ("APIs", "HTML5", "ReactJS"), so that
            # "expressed" is not Express. A term written as "scalab*" accepts any ending.
            end = "" if term.endswith("*") else r"(?:e?s|js|\d+)?(?![a-z0-9])"
            return re.escape(term.rstrip("*")) + end
        # Longer terms may take a suffix ("index" matches "indexes"). Short ones must match
        # exactly, so that "ice" does not match "iceberg".
        return re.escape(term) + (r"(?![a-z0-9])" if len(term) <= 3 else "")

    # Longest first, so "REST API" is one match and not also a second one for "API".
    ordered = sorted(terms, key=len, reverse=True)
    return re.compile(rf"(?<![a-z0-9])(?:{'|'.join(one(t) for t in ordered)})")


def count_any(text_lower: str, terms: list[str] | tuple[str, ...], *, strict: bool = False) -> int:
    """How many separate places in the text match one of the terms."""
    return len(_pattern(tuple(terms), strict).findall(text_lower))
