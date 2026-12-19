"""scripts/provider_compat_posthoc.py: pure functions only, synthetic data, no private files."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from tests.test_provider_compat_study import write_synthetic_study_inputs

_ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "provider_compat_posthoc", _ROOT / "scripts" / "provider_compat_posthoc.py"
)
assert _spec and _spec.loader
posthoc = importlib.util.module_from_spec(_spec)
sys.modules["provider_compat_posthoc"] = posthoc
_spec.loader.exec_module(posthoc)

_WITH_LIMIT = [
    {
        "name": "t",
        "input_schema": {
            "type": "object",
            "properties": {"a": {"type": "array", "items": {"type": "string"}, "maxItems": 4}},
        },
    }
]
_WITHOUT = [{"name": "t", "inputSchema": {"type": "object", "properties": {}}}]


def test_fired_checks_sees_new_check_with_either_schema_key() -> None:
    assert posthoc.NEW_CHECK in posthoc.fired_checks(_WITH_LIMIT)
    assert posthoc.NEW_CHECK not in posthoc.fired_checks(_WITHOUT)


def test_before_predicates_ignore_the_new_check() -> None:
    fired = posthoc.fired_checks(_WITH_LIMIT)
    before = posthoc.predicates(fired, stage=0)
    after = posthoc.predicates(fired, stage=2)
    assert posthoc.NEW_CHECK not in before
    assert after[posthoc.NEW_CHECK] is True
    # INFO tier: the gate predicate cannot move; any_finding is true either way here because the
    # schema-size note already fires on `maxItems`.
    assert before["any_violation"] is after["any_violation"] is False
    assert before["any_finding"] is after["any_finding"] is True


def test_new_check_alone_moves_any_finding_only_when_nothing_else_fires() -> None:
    fired = {posthoc.NEW_CHECK}
    assert posthoc.predicates(fired, stage=0)["any_finding"] is False
    assert posthoc.predicates(fired, stage=2)["any_finding"] is True


def test_nameless_tool_fails_closed() -> None:
    with pytest.raises(ValueError):
        posthoc.fired_checks([{"input_schema": {}}])


def test_validation_confusion_for_new_predicate() -> None:
    labels = {"a": True, "b": False, "c": False}
    fired = {
        "a": posthoc.fired_checks(_WITH_LIMIT),
        "b": posthoc.fired_checks(_WITH_LIMIT),
        "c": posthoc.fired_checks(_WITHOUT),
    }
    m = posthoc.validation(labels, fired, stage=2)["predicates"][posthoc.NEW_CHECK]
    assert (m["tp"], m["fp"], m["fn"], m["tn"]) == (1, 1, 0, 1)
    assert posthoc.NEW_CHECK not in posthoc.validation(labels, fired, stage=0)["predicates"]


def test_prevalence_groups_and_denominators() -> None:
    rows = [("S", posthoc.fired_checks(_WITH_LIMIT)), ("S", posthoc.fired_checks(_WITHOUT))]
    table = posthoc.prevalence(rows, stage=2)
    assert table["ALL"]["n"] == 2 and table["S"]["n"] == 2
    assert table["ALL"][posthoc.NEW_CHECK]["k"] == 1


_UNSUPPORTED_ONLY = [
    {
        "name": "t",
        "inputSchema": {"type": "object", "properties": {"a": {"type": "string", "title": "x"}}},
    }
]
_NAMED_LIKE_KEYWORD = [
    {
        "name": "t",
        "inputSchema": {"type": "object", "properties": {"maxItems": {"type": "integer"}}},
    }
]


def test_unsupported_check_fires_on_keyword_not_on_property_name() -> None:
    assert posthoc.UNSUPPORTED_CHECK in posthoc.fired_checks(_UNSUPPORTED_ONLY)
    assert posthoc.UNSUPPORTED_CHECK not in posthoc.fired_checks(_NAMED_LIKE_KEYWORD)
    assert posthoc.SELECTED not in posthoc.fired_checks(_NAMED_LIKE_KEYWORD)


def test_selected_predicate_only_at_stage_two_and_not_in_any_finding() -> None:
    fired = posthoc.fired_checks(_WITH_LIMIT)
    assert posthoc.SELECTED in fired
    assert posthoc.SELECTED not in posthoc.predicates(fired, stage=1)
    only_selected = {posthoc.SELECTED}
    assert posthoc.predicates(only_selected, stage=2)["any_finding"] is False


def test_unsupported_check_alone_moves_any_finding_only_at_stage_two() -> None:
    fired = {posthoc.UNSUPPORTED_CHECK}
    assert posthoc.predicates(fired, stage=1)["any_finding"] is False
    assert posthoc.predicates(fired, stage=2)["any_finding"] is True


def test_bad_stage_rejected() -> None:
    with pytest.raises(ValueError):
        posthoc.predicates(set(), stage=3)


def test_prevalence_caveats_cover_both_headline_figures() -> None:
    before = {"ALL": {"any_violation": posthoc.study._ratio(34, 3138)}}
    after = {"ALL": {posthoc.UNSUPPORTED_CHECK: posthoc.study._ratio(2242, 3138)}}
    viol, adv = posthoc.prevalence_caveats(before, after)
    assert "34/3138 = 0.011" in viol and "non-random" in viol
    assert "2242/3138 = 0.714" in adv and "noisy advisory check" in adv
    assert "not the prevalence of defects" in adv


def test_main_emits_both_prevalence_caveats_in_markdown_and_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Drive the REAL main() (run -> JSON payload -> markdown) on synthetic data."""
    data, r1 = write_synthetic_study_inputs(tmp_path)
    argv = ["--data-dir", str(data), "--r1-dir", str(r1)]
    # run() requires its 'before' numbers to reproduce the committed original report and reads the
    # rule file from _ROOT; point _ROOT at a tmp tree holding a synthetic original + stub rule file.
    fake_root = tmp_path / "root"
    (fake_root / "reports").mkdir(parents=True)
    (fake_root / "agentgauge").mkdir()
    (fake_root / "agentgauge" / "provider_compat.py").write_text("# stub\n", encoding="utf-8")
    original_json = fake_root / "reports" / "provider_compat_validation.json"
    original_md = tmp_path / "original.md"
    assert (
        posthoc.study.main([*argv, "--out-md", str(original_md), "--out-json", str(original_json)])
        == 0
    )
    monkeypatch.setattr(posthoc, "_ROOT", fake_root)

    out_md, out_json = tmp_path / "out.md", tmp_path / "out.json"
    assert posthoc.main([*argv, "--out-md", str(out_md), "--out-json", str(out_json)]) == 0

    # synthetic frame: 3 lintable catalogs; the unsupported-attribute check fires on 1 of them -> 1/3
    viol = "any_violation 0/3 = 0.000 is measured on the non-random held half of Smithery"
    adv = "advisory tier's provider_compat_unsupported_attribute 1/3 = 0.333 is the firing rate of"
    payload = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(payload["prevalence_caveats"]) == 2
    assert viol in payload["prevalence_caveats"][0]
    assert adv in payload["prevalence_caveats"][1]
    assert "noisy advisory check" in payload["prevalence_caveats"][1]
    caveats = [
        ln
        for ln in out_md.read_text(encoding="utf-8").splitlines()
        if ln.startswith("- **Caveat.** ")
    ]
    assert len(caveats) == 2
    assert viol in caveats[0] and "not an estimate of ecosystem prevalence" in caveats[0]
    assert adv in caveats[1] and "noisy advisory check" in caveats[1]
