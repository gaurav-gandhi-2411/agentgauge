"""Live check of OllamaProvider's num_ctx clamp against an installed Ollama server.

Reproduces the evidence quoted for the num_ctx fix: a small prompt, a catalog prompt whose
upper token estimate exceeds the model's maximum context (num_ctx must be clamped, not
truncated), a catalog that certainly cannot fit (must raise up front, no /api/chat call), and
the number of /api/show probes per provider instance.

Needs a running Ollama with the model already pulled; never pulls, upgrades or stops anything.
Not run in CI or in tests (the LLM is always mocked there).

    uv run python scripts/ollama_numctx_live_check.py
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import json
import subprocess
import sys
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx

from agentgauge import providers as P

REPO = Path(__file__).resolve().parents[1]
DEFAULT_FIXTURE = "evals/fixtures/exp1_mirrors/taylorwilsdon-google_workspace_mcp.json"
DEFAULT_OUT = "docs/evidence/ollama_numctx_live_check.json"
SEED = 42  # the provider's default seed; no temperature is sent (see the "decoding" field)
SMALL_CHARS = 26_000  # fits the model once num_ctx is clamped to its maximum
LARGE_CHARS = 52_000  # certainly exceeds the model maximum even by the lower-bound estimate
SUFFIX = "\n\nReply with the single word OK."


def build_catalog(fixture: dict[str, Any], chars: int) -> str:
    """Deterministic catalog text: `- name: docstring` per tool, cycled, cut to `chars`."""
    tools = fixture["tools"]
    if not tools:
        raise ValueError("fixture has no tools")
    parts: list[str] = []
    n = 0
    while n < chars:
        for t in tools:
            line = f"- {t['name']}: {t.get('docstring', '')}\n"
            parts.append(line)
            n += len(line)
            if n >= chars:
                break
    return "".join(parts)[:chars]


class CallLog:
    """Records every request the provider sends, via a scoped wrapper of AsyncClient.send."""

    def __init__(self) -> None:
        self.paths: list[str] = []
        self.chat_options: list[dict[str, Any]] = []
        self.chat_responses: list[dict[str, Any]] = []

    def reset(self) -> None:
        self.paths.clear()
        self.chat_options.clear()
        self.chat_responses.clear()

    def count(self, suffix: str) -> int:
        return sum(p.endswith(suffix) for p in self.paths)


@contextlib.contextmanager
def record_calls(log: CallLog) -> Iterator[None]:
    """Wrap httpx.AsyncClient.send for the duration of the block, then restore it.

    The provider builds its own AsyncClient inside chat(), so there is no per-client hook to
    pass in; this is a scoped, always-restored wrapper (not a permanent monkeypatch).
    """
    orig = httpx.AsyncClient.send

    async def spy(self: httpx.AsyncClient, request: httpx.Request, **kw: Any) -> httpx.Response:
        path = request.url.path
        log.paths.append(path)
        if path == "/api/chat":
            log.chat_options.append(json.loads(request.content)["options"])
        resp = await orig(self, request, **kw)
        if path == "/api/chat":
            log.chat_responses.append(resp.json())
        return resp

    httpx.AsyncClient.send = spy  # type: ignore[method-assign]
    try:
        yield
    finally:
        httpx.AsyncClient.send = orig  # type: ignore[method-assign]


async def run_case(
    prov: P.OllamaProvider, log: CallLog, text: str
) -> tuple[dict[str, Any], list[str]]:
    """Run one chat; return its record and a list of expectation failures (filled by caller)."""
    msgs = [P.Message(role="user", content=text + SUFFIX)]
    requested = P.compute_num_ctx(msgs)
    rec: dict[str, Any] = {
        "prompt_chars": len(text + SUFFIX),
        "prompt_utf8_bytes": len((text + SUFFIX).encode("utf-8")),
        "lower_bound_tokens": P.lower_bound_prompt_tokens(msgs),
        "upper_estimate_tokens": P.estimate_prompt_tokens(msgs),
        "requested_num_ctx": requested,
    }
    log.reset()
    try:
        await prov.chat(msgs, seed=SEED)
        rec["ok"] = True
        rec["raised"] = None
        rec["error_message"] = None
    except P.OllamaTruncationError as exc:
        rec["ok"] = False
        rec["raised"] = "OllamaTruncationError"
        rec["error_message"] = str(exc)
    rec["chat_calls"] = log.count("/api/chat")
    rec["show_calls_in_case"] = log.count("/api/show")
    rec["num_ctx_sent"] = log.chat_options[0].get("num_ctx") if log.chat_options else None
    rec["options_sent"] = log.chat_options[0] if log.chat_options else None
    rec["prompt_eval_count"] = (
        log.chat_responses[0].get("prompt_eval_count") if log.chat_responses else None
    )
    return rec, []


def git_head() -> str:
    out = subprocess.run(  # noqa: S603 -- fixed argv, no shell
        ["git", "rev-parse", "HEAD"],  # noqa: S607
        cwd=REPO,
        capture_output=True,
        text=True,
        check=True,
    )
    return out.stdout.strip()


async def main_async(args: argparse.Namespace) -> int:
    base = args.base_url.rstrip("/")
    P.OllamaProvider.BASE_URL = base
    fixture_path = (
        (REPO / args.fixture) if not Path(args.fixture).is_absolute() else Path(args.fixture)
    )
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))
    failures: list[str] = []

    async with httpx.AsyncClient(timeout=30.0) as c:
        version = (await c.get(f"{base}/api/version")).json()["version"]
        show = (await c.post(f"{base}/api/show", json={"model": args.model})).json()
    ctx_items = {
        k: v for k, v in show.get("model_info", {}).items() if k.endswith(".context_length")
    }
    if len(ctx_items) != 1:
        print(f"FAIL: expected exactly one *.context_length key, got {ctx_items}", file=sys.stderr)
        return 1
    ctx_key, max_ctx = next(iter(ctx_items.items()))

    log = CallLog()
    prov = P.OllamaProvider(args.model)
    small_text = "Say hello."
    cat_small = build_catalog(fixture, SMALL_CHARS)
    cat_large = build_catalog(fixture, LARGE_CHARS)
    with record_calls(log):
        c1, _ = await run_case(prov, log, small_text)
        c2, _ = await run_case(prov, log, cat_small)
        c3, _ = await run_case(prov, log, cat_large)
        shows_a = c1["show_calls_in_case"] + c2["show_calls_in_case"] + c3["show_calls_in_case"]
        shows_instance_a = shows_a

        prov_b = P.OllamaProvider(args.model)
        shows_b = 0
        repeats: list[dict[str, Any]] = []
        for _ in range(3):
            r, _ = await run_case(prov_b, log, "Say hi.")
            shows_b += r["show_calls_in_case"]
            repeats.append(
                {
                    "ok": r["ok"],
                    "show_calls_in_case": r["show_calls_in_case"],
                    "num_ctx_sent": r["num_ctx_sent"],
                }
            )

    # Expectations (the claims the PR body makes).
    if not (c1["ok"] and c1["num_ctx_sent"] == 4096 and c1["prompt_eval_count"]):
        failures.append(f"case1: expected ok with num_ctx 4096, got {c1}")
    if not c2["ok"]:
        failures.append("case2: expected the 26k-char catalog to succeed")
    c2["clamped"] = c2["requested_num_ctx"] > max_ctx
    if not c2["clamped"]:
        failures.append(
            "case2: requested num_ctx did not exceed the model maximum (no clamp shown)"
        )
    if c2["num_ctx_sent"] != min(c2["requested_num_ctx"], max_ctx):
        failures.append("case2: num_ctx sent != min(requested, model max)")
    if c2["prompt_eval_count"] is None or c2["prompt_eval_count"] >= max_ctx:
        failures.append("case2: prompt_eval_count missing or filled the window")
    if c3["raised"] != "OllamaTruncationError" or c3["chat_calls"] != 0:
        failures.append("case3: expected OllamaTruncationError with zero /api/chat calls")
    if c3["lower_bound_tokens"] + P.OUTPUT_RESERVE_TOKENS <= max_ctx:
        failures.append("case3: lower bound + reserve does not exceed the model maximum")
    if shows_instance_a != 1 or shows_b != 1:
        failures.append(
            f"case4: expected 1 /api/show per instance, got {shows_instance_a}, {shows_b}"
        )

    # Unload so the model does not stay resident (the server itself is left running).
    async with httpx.AsyncClient(timeout=60.0) as c:
        unload = await c.post(f"{base}/api/generate", json={"model": args.model, "keep_alive": 0})

    result = {
        "generated_by": "scripts/ollama_numctx_live_check.py",
        "generated_at_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "git_head_sha": git_head(),
        "ollama_version": version,
        "model": args.model,
        "api_show_context_length": {"key": ctx_key, "value": max_ctx},
        "fixture": args.fixture,
        "decoding": {
            "seed": SEED,
            "note": "provider sends options.seed and options.num_ctx only; temperature is the "
            "Modelfile/server default (not forced to 0)",
        },
        "case1_small_prompt": c1,
        "case2_catalog_26000_chars": c2,
        "case3_catalog_52000_chars": c3,
        "case4_api_show_calls": {
            "instance_a_cases_1_to_3": shows_instance_a,
            "instance_b_three_chats": shows_b,
            "instance_b_chats": repeats,
        },
        "unload_status_code": unload.status_code,
        "expectations_failed": failures,
    }
    out = Path(args.out) if Path(args.out).is_absolute() else REPO / args.out
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for f in failures:
        print(f"FAIL: {f}", file=sys.stderr)
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    ap.add_argument("--model", default="gemma2:9b")
    ap.add_argument("--fixture", default=DEFAULT_FIXTURE)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--base-url", default="http://localhost:11434")
    return asyncio.run(main_async(ap.parse_args()))


if __name__ == "__main__":
    sys.exit(main())
