"""Published dependency requirements must not allow known-vulnerable versions.

The lockfile only protects this repo's own CI; downstream ``pip install agentgauge`` resolves from
the requirement in ``pyproject.toml``, so the floor has to live there (#129 moved only the lock).
"""

from __future__ import annotations

import tomllib
from pathlib import Path

from packaging.requirements import Requirement
from packaging.version import Version

_ROOT = Path(__file__).resolve().parent.parent


def _mcp_requirement() -> Requirement:
    data = tomllib.loads((_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    reqs = [Requirement(d) for d in data["project"]["dependencies"]]
    (mcp,) = [r for r in reqs if r.name == "mcp"]
    return mcp


def test_mcp_floor_excludes_cve_2026_59951_and_keeps_major_cap():
    spec = _mcp_requirement().specifier
    # CVE-2026-59951 is fixed in 1.30.0: every older release must be excluded.
    assert not spec.contains(Version("1.29.0"))
    assert not spec.contains(Version("1.3.0"))
    assert spec.contains(Version("1.30.0"))
    # The <2 cap must survive: a new major is untested.
    assert not spec.contains(Version("2.0.0"))
