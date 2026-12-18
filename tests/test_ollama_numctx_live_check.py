from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "ollama_numctx_live_check.py"
_spec = importlib.util.spec_from_file_location("ollama_numctx_live_check", _SCRIPT)
assert _spec is not None and _spec.loader is not None
check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(check)

_FIXTURE = {
    "tools": [
        {"name": "a", "docstring": "first tool"},
        {"name": "b", "docstring": "second tool"},
    ]
}


def test_build_catalog_exact_length_and_deterministic() -> None:
    one = check.build_catalog(_FIXTURE, 500)
    assert len(one) == 500
    assert one == check.build_catalog(_FIXTURE, 500)
    assert one.startswith("- a: first tool\n- b: second tool\n- a:")


def test_build_catalog_rejects_empty_fixture() -> None:
    with pytest.raises(ValueError):
        check.build_catalog({"tools": []}, 10)
