"""Recorded provenance sha256 values must match the committed bytes they name.

Surface covered (narrow, by design): recalibration_seedfix/MANIFEST.json `inputs.old` and
exp1_server_frame.json `candidate_list_sha256` are compared to the committed bytes. For
MANIFEST `script` only the shape is checked (repo-relative existing path, 40-hex commit, 64-hex
sha256): that hash pins the producing commit 5782311, not the current file. Not covered: other
recorded hashes (rows/run_status are stored byte-exact via .gitattributes ``-text``),
results.json/results.md copies, and the script hash against git history.

Hashes are over LF-normalised bytes, so the check passes on Windows autocrlf checkouts (CRLF
working copy) and on Linux CI alike.
"""

from __future__ import annotations

import hashlib
import json
import re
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


def test_manifest_script_pin_is_repo_relative_and_names_a_commit() -> None:
    # script.sha256 pins the version at script.commit that produced results.json; it is NOT
    # compared to the current file, which has been edited since. Verifying it needs git history
    # (not available in a shallow CI checkout), so only the shape is checked here.
    script = _manifest()["script"]
    assert script["path"] == "scripts/recalibration_analyze.py"
    assert (ROOT / script["path"]).is_file()
    assert re.fullmatch(r"[0-9a-f]{40}", script["commit"])
    assert re.fullmatch(r"[0-9a-f]{64}", script["sha256"])


def test_exp1_frame_candidate_list_hash_matches_file() -> None:
    frame = json.loads((ROOT / "evals/fixtures/exp1_server_frame.json").read_text("utf-8"))
    ref = frame["candidate_list_ref"]
    assert frame["candidate_list_sha256"] == _lf_sha256(ref)
