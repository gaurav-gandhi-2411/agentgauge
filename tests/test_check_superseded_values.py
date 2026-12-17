"""Tests for scripts/check_superseded_values.py allowlist behaviour. No network, no LLM."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_superseded_values", _ROOT / "scripts" / "check_superseded_values.py"
)
assert _spec and _spec.loader
csv = importlib.util.module_from_spec(_spec)
sys.modules["check_superseded_values"] = csv
_spec.loader.exec_module(csv)

ENTRY = {
    "file": "docs/x.md",
    "value": "13.3",
    "fragment": "a CI bound",
    "why": "different quantity",
}


def test_allowlisted_occurrence_passes() -> None:
    leaks = [("13.3", "docs\\x.md", 4, "upper -13.3 is a CI bound here")]
    remaining, stale = csv.apply_allowlist(leaks, [ENTRY])
    assert remaining == []
    assert stale == []


def test_same_value_in_other_context_still_fails() -> None:
    leaks = [("13.3", "docs/x.md", 9, "the effect is -13.3 to -40.0pp")]
    remaining, stale = csv.apply_allowlist(leaks, [ENTRY])
    assert remaining == leaks
    assert stale == [ENTRY]


def test_same_fragment_in_other_file_still_fails() -> None:
    leaks = [("13.3", "docs/y.md", 1, "a CI bound")]
    remaining, _ = csv.apply_allowlist(leaks, [ENTRY])
    assert remaining == leaks


def test_stale_allowlist_entry_is_reported() -> None:
    remaining, stale = csv.apply_allowlist([], [ENTRY])
    assert remaining == []
    assert stale == [ENTRY]


def test_entry_without_justification_does_not_suppress() -> None:
    bare = {**ENTRY, "why": " "}
    leaks = [("13.3", "docs/x.md", 1, "a CI bound")]
    remaining, stale = csv.apply_allowlist(leaks, [bare])
    assert remaining == leaks
    assert stale == [bare]


def test_real_repo_passes() -> None:
    assert csv.main() == 0
