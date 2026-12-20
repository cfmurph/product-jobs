"""
Job level classifier.

Buckets a job into one of LEVELS. Strategy:
  1. Match the raw title against ordered regex patterns (most-specific first).
  2. If no title match, scan the first 400 chars of the description for level signals.
"""
import re
from typing import Optional

# Display / sort order, junior to senior; managers after ICs.
LEVELS = ["Engineer", "Senior", "Lead", "Staff", "Principal", "Eng Manager", "Director", "VP"]

# Each entry: (level_label, list_of_title_patterns). First match wins.
_TITLE_RULES: list[tuple[str, list[str]]] = [
    ("VP",          [r"\bvp\b", r"vice president", r"\bcto\b", r"chief"]),
    ("Director",    [r"director", r"head of"]),
    ("Eng Manager", [r"\bmanager\b", r"\bmgr\b"]),
    ("Principal",   [r"principal", r"distinguished", r"architect"]),
    ("Staff",       [r"\bstaff\b"]),
    ("Lead",        [r"\blead\b", r"tech lead"]),
    ("Senior",      [r"\bsenior\b", r"\bsr\.?\b"]),
]

_DESC_SIGNALS: list[tuple[str, list[str]]] = [
    ("Eng Manager", [r"direct reports", r"manage a team", r"people manager"]),
    ("Staff",       [r"\b(8|10)\+\s*years"]),
    ("Senior",      [r"\b(5|6|7)\+\s*years"]),
]


def _match_patterns(text: str, patterns: list[str]) -> bool:
    lowered = text.lower()
    return any(re.search(p, lowered) for p in patterns)


def classify_level(title: str, description: Optional[str] = None) -> str:
    """Return the best-fit level label for a job."""
    for level, patterns in _TITLE_RULES:
        if _match_patterns(title or "", patterns):
            return level

    if description:
        snippet = description[:400]
        for level, patterns in _DESC_SIGNALS:
            if _match_patterns(snippet, patterns):
                return level

    return "Engineer"
