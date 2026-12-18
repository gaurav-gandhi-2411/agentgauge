"""Recorded provenance sha256 values must match the committed bytes they name.

Surface covered (narrow, by design): the three provenance records that were found stale on
2026-12-18 -- recalibration_seedfix/MANIFEST.json (``inputs.old``, ``script``) and
exp1_server_frame.json (``candidate_list_sha256``).  Not covered: other recorded hashes
(rows/run_status are stored byte-exact via .gitattributes ``-text``) and results.json/results.md
copies of the same values.

Hashes are over LF-normalised bytes, so the check passes on Windows autocrlf checkouts (CRLF
working copy) and on Linux CI alike.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEEDFIX = ROOT / "evals" / "fixtures" / "recalibration_seedfix"


def _lf_sha256(rel: str) -> str:
    """sha256 of a repo file's bytes with CRLF folded to LF."""
    data = (ROOT / rel).read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def _manifest() -> dict:
    return json.loads((SEEDFIX / "MANIFEST.json").read_text(encoding="utf-8"))


def test_manifest_old_corpus_hash_matches_file() -> None:
    old = _manifest()["inputs"]["old"]
    rel = old["path"].replace("\\", "/")  # recorded with Windows separators
    assert rel == "evals/fixtures/predictive_validity/results_raw.json"
    assert old["sha256"] == _lf_sha256(rel)


def test_manifest_script_hash_matches_file_and_path_is_repo_relative() -> None:
    script = _manifest()["script"]
    assert script["path"] == "scripts/recalibration_analyze.py"
    assert script["sha256"] == _lf_sha256(script["path"])


def test_exp1_frame_candidate_list_hash_matches_file() -> None:
    frame = json.loads((ROOT / "evals/fixtures/exp1_server_frame.json").read_text("utf-8"))
    ref = frame["candidate_list_ref"]
    assert frame["candidate_list_sha256"] == _lf_sha256(ref)
