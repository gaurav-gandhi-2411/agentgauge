"""scripts/provider_compat_study.py: pure functions only, synthetic data, no private files."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "provider_compat_study", _ROOT / "scripts" / "provider_compat_study.py"
)
assert _spec and _spec.loader
study = importlib.util.module_from_spec(_spec)
sys.modules["provider_compat_study"] = study
_spec.loader.exec_module(study)


def test_wilson_known_values() -> None:
    lo, hi = study.wilson_ci(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3)
    assert hi == pytest.approx(0.7634, abs=1e-3)


def test_wilson_boundaries_and_undefined() -> None:
    lo, hi = study.wilson_ci(0, 5)
    assert lo == 0.0 and hi == pytest.approx(0.4345, abs=1e-3)
    lo, hi = study.wilson_ci(5, 5)
    assert hi == 1.0 and lo == pytest.approx(0.5655, abs=1e-3)
    assert study.wilson_ci(0, 0) is None


def test_wilson_rejects_impossible_counts() -> None:
    with pytest.raises(ValueError):
        study.wilson_ci(3, 2)


def test_confusion_counts() -> None:
    pred = [True, True, False, False, True]
    actual = [True, False, True, False, True]
    assert study.confusion_counts(pred, actual) == {"tp": 2, "fp": 1, "fn": 1, "tn": 1}
    with pytest.raises(ValueError):
        study.confusion_counts([True], [True, False])


def test_metrics_precision_undefined_when_nothing_flagged() -> None:
    m = study.classification_metrics({"tp": 0, "fp": 0, "fn": 2, "tn": 3})
    assert m["precision"]["value"] is None and m["precision"]["ci95"] is None
    assert m["recall"]["value"] == 0.0
    assert m["specificity"]["value"] == 1.0


def test_stratum_edges() -> None:
    assert [study.stratum_of(n) for n in (1, 2, 3, 5, 6, 15, 16, 40, 41)] == [
        study.BELOW_S, study.BELOW_S, "S", "S", "M", "M", "L", "L", "XL",
    ]  # fmt: skip


def test_predicates_and_lint_on_synthetic_catalog() -> None:
    tools = [
        {"name": "ok_tool", "inputSchema": {"type": "object", "properties": {}}},
        {"name": "bad name!", "input_schema": {"type": "object", "maxItems": 3}},
    ]
    p = study.lint_catalog(tools)
    assert p["provider_compat_tool_name"] and p["provider_compat_schema_size"]
    assert p["any_violation"] and p["any_finding"] and not p["provider_compat_tool_count"]
    with pytest.raises(ValueError):
        study.lint_catalog([{"inputSchema": {}}])


def test_prevalence_table_groups() -> None:
    hit = study.predicates_from_fired(["provider_compat_schema_size"])
    miss = study.predicates_from_fired([])
    t = study.prevalence_table([("S", hit), ("S", miss), ("XL", hit)])
    assert t["ALL"]["n"] == 3
    assert t["ALL"]["provider_compat_schema_size"]["k"] == 2
    assert t["S"]["any_finding"]["k"] == 1 and t["XL"]["any_violation"]["k"] == 0
    assert study.BELOW_S not in t


def test_vertex_labels_fail_closed_on_unknown_status() -> None:
    rows = [
        {"server_id": "x", "labeller": "flash", "status": "ok"},
        {"server_id": "x", "labeller": "pro", "status": "HTTP_400"},
        {"server_id": "y", "labeller": "flash", "status": "ok"},
    ]
    labels, meta = study.vertex_labels(rows)
    assert labels == {"x": True, "y": False} and meta["n_calls"] == 3
    with pytest.raises(ValueError):
        study.vertex_labels([{"server_id": "z", "labeller": "flash", "status": "timeout"}])


def test_launch_gate_sentence_not_met_and_met() -> None:
    weak = study._ratio(1, 1)
    low = study._ratio(5, 18)
    s = study.launch_gate_sentence(weak, low)
    assert "NOT met" in s and "1/1" in s and "0.207" in s and "0.278" in s
    strong = study._ratio(100, 100)
    assert "**met**" in study.launch_gate_sentence(strong, strong)
    undefined = study._ratio(0, 0)
    assert "NOT met" in study.launch_gate_sentence(undefined, undefined)
    assert "undefined" in study.launch_gate_sentence(undefined, undefined)


def test_sha256_lf_ignores_crlf(tmp_path: Path) -> None:
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_bytes(b"x = 1\r\ny = 2\r\n")
    b.write_bytes(b"x = 1\ny = 2\n")
    assert study.sha256_lf(a) == study.sha256_lf(b) == study.sha256_file(b)


def test_prevalence_caveats_state_non_random_frame() -> None:
    table = {"ALL": {"any_violation": study._ratio(34, 3138)}}
    (caveat,) = study.prevalence_caveats(table)
    assert "34/3138 = 0.011" in caveat
    assert "non-random" in caveat and "not an estimate of ecosystem prevalence" in caveat


# Renderer emission: drive the REAL main() (run -> JSON payload -> markdown) on synthetic data, so
# deleting the caveat line in render_markdown or the key in run() fails a test.
_SCHEMA_MAXITEMS = {
    "type": "object",
    "properties": {"a": {"type": "array", "items": {"type": "string"}, "maxItems": 4}},
}
_SCHEMA_PLAIN = {"type": "object", "properties": {"a": {"type": "string"}}}


def write_synthetic_study_inputs(tmp_path: Path) -> tuple[Path, Path]:
    """Write a tiny private-data lookalike (2 labelled catalogs, 3 Smithery servers)."""
    data, r1 = tmp_path / "data", tmp_path / "r1"
    cat_dir, runs = data / "f_catalogs", data / "f_runs"
    snap_a = r1 / "data" / "snapshots" / "2026-10-12b"
    snap_b = r1 / "data" / "snapshots" / "2026-10-12"
    for d in (cat_dir, runs, snap_a, snap_b, r1 / "data" / "pilot_a5"):
        d.mkdir(parents=True)
    for sid, schema in (("zzcat-a", _SCHEMA_MAXITEMS), ("zzcat-b", _SCHEMA_PLAIN)):
        doc = {"server_id": sid, "tools": [{"name": "t", "input_schema": schema}]}
        (cat_dir / f"{sid}.json").write_text(json.dumps(doc), encoding="utf-8")
    probe = [
        {"server_id": "zzcat-a", "labeller": "flash", "status": "HTTP_400"},
        {"server_id": "zzcat-b", "labeller": "flash", "status": "ok"},
    ]
    after = [{"server_id": "zzcat-a", "labeller": "flash", "status": "ok"}]
    for name, rows in (("f1_schema_probe.jsonl", probe), ("f1_schema_probe_wire1.jsonl", after)):
        (runs / name).write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    pre = {
        "zzcat-a": {"status": "excluded_lossy"},
        "zzcat-b": {"status": "accepted_untranslated"},
    }
    (r1 / "data" / "pilot_a5" / "preflight.json").write_text(json.dumps(pre), encoding="utf-8")
    frame = [
        {"sources": ["smithery"], "members": [{"source": "smithery", "id": f"sm-{i}"}]}
        for i in range(3)
    ]
    schemas = (_SCHEMA_MAXITEMS, _SCHEMA_PLAIN, _SCHEMA_PLAIN)
    details = [
        {
            "status": 200,
            "qualifiedName": f"sm-{i}",
            "data": {"tools": [{"name": "t", "inputSchema": schemas[i]}]},
        }
        for i in range(3)
    ]
    for path, rows in (
        (snap_a / "frame_official_smithery.jsonl", frame),
        (snap_b / "smithery_details.jsonl", details),
    ):
        path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return data, r1


def test_main_emits_prevalence_caveat_in_markdown_and_json(tmp_path: Path) -> None:
    data, r1 = write_synthetic_study_inputs(tmp_path)
    out_md, out_json = tmp_path / "out.md", tmp_path / "out.json"
    argv = ["--data-dir", str(data), "--r1-dir", str(r1)]
    assert study.main([*argv, "--out-md", str(out_md), "--out-json", str(out_json)]) == 0
    # synthetic frame: 3 lintable catalogs, none trips a violation-tier check -> 0/3
    expected = "any_violation 0/3 = 0.000 is measured on the non-random held half of Smithery"
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(payload["prevalence_caveats"]) == 1
    assert expected in payload["prevalence_caveats"][0]
    assert "not an estimate of ecosystem prevalence" in payload["prevalence_caveats"][0]
    caveats = [
        ln
        for ln in out_md.read_text(encoding="utf-8").splitlines()
        if ln.startswith("- **Caveat.** ")
    ]
    assert len(caveats) == 1
    assert expected in caveats[0]
    assert "not an estimate of ecosystem prevalence" in caveats[0]
