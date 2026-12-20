# AgentGauge

[![CI](https://github.com/gaurav-gandhi-2411/agentgauge/actions/workflows/ci.yml/badge.svg)](https://github.com/gaurav-gandhi-2411/agentgauge/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/agentgauge-harness.svg)](https://pypi.org/project/agentgauge-harness/)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://pypi.org/project/agentgauge-harness/)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/LICENSE)

**AgentGauge tells you whether a change to your MCP server's tool descriptions changed how well an
agent uses it.** `agentgauge diff` runs the same task set against a "before" and an "after" server,
compares task success with a bootstrap confidence interval, and says so plainly when it does not
have enough data to call it (`INSUFFICIENT_SENSITIVITY`). `agentgauge lint` is a fast, zero-LLM
defect check for tool schemas and descriptions; it is a secondary utility, and most of its rules
have no validated effect on task success. Live runs need a local [Ollama](https://ollama.com) model
(default `gemma2:9b`); the tooling is calibrated on 7-9B open models only. The papers in this
repository are unreviewed research drafts (see below).

## 60-second demo

No model, GPU, API key or network is used: the demo replays 24 bundled, pre-recorded `gemma2:9b`
trials per arm.

```bash
pip install agentgauge-harness
agentgauge demo
```

```
agentgauge demo: replaying 24 recorded gemma2:9b trials per arm (no model, GPU,
keys or network used)

AUDIT WARN (ceiling_floor): [after] the 'after' arm's joint success rate 1.000
is at the ceiling (n=24, flagged at <= 0.05 or >= 0.95); effect size may be
truncated (no headroom above 1.0)

before (n=24 trials)
  selection accuracy:          0.667
  argument accuracy | correct: 1.000
  joint success rate:          0.667

after (n=24 trials)
  selection accuracy:          1.000
  argument accuracy | correct: 1.000
  joint success rate:          1.000

before cost: replay mode -- no live cost to report.
after cost: replay mode -- no live cost to report.

constraint coverage over 24 tasks: 0 selection-only, 0 partial, 24 full
INSUFFICIENT_SENSITIVITY: Delta point estimate is +0.333, but the 95% CI
[+0.125, +0.500] is wider than 2x the regression threshold (0.050) -- this run
does not have enough trials to reliably distinguish a real regression of this
size from sampling noise. Descriptions may or may not be the bottleneck for
this tool set; this result does not resolve that question. Increase trial count
or widen the threshold.

What happened: with identical tool names, only the descriptions changed --
joint success went 0.67 -> 1.00 (delta +0.33, 95% CI [+0.12, +0.50], 24 tasks).
Why this verdict: 24 tasks is too few for the CI to be narrower than 2x the
0.05 threshold, so the harness declines to call it either way; a real gate
needs ~100 tasks per arm.

Run it live on the same pair: `agentgauge demo --extract demo_files`, then
`agentgauge diff demo_files/before_server.py demo_files/after_server.py --tasks
demo_files/tasks.json` (needs Ollama + gemma2:9b). A live run is a fresh sample
and may differ from this recording.
```

The point estimate is large, but with 24 tasks the harness will not call it. The pair is a
constructed illustration (six near-synonym tools, vague vs. clear descriptions), not a benchmark; a
first pair with REST-style names showed no effect because the model read the answer off the names.
Recording details:
[`agentgauge/demo/PROVENANCE.md`](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/agentgauge/demo/PROVENANCE.md).
Note that `agentgauge lint` reports nothing on either server: static rules cannot see this difference.

## Install

```bash
pip install agentgauge-harness     # the PyPI name; the command is `agentgauge`
agentgauge --version
```

From source: `git clone https://github.com/gaurav-gandhi-2411/agentgauge && cd agentgauge && pip install uv && uv sync`.

## Quickstart

```bash
# 1. Replay the demo pair with no model (no dummy paths needed)
agentgauge demo --extract demo_files
agentgauge diff --replay-before demo_files/replay_before.json --replay-after demo_files/replay_after.json

# 2. Lint the demo servers (no LLM)
agentgauge lint demo_files/before_server.py

# 3. Run the same comparison live (needs `ollama pull gemma2:9b`)
agentgauge diff demo_files/before_server.py demo_files/after_server.py --tasks demo_files/tasks.json

# 4. Your own server: scaffold a tasks file and a CI workflow, then edit the tasks
agentgauge init
# Then compare your two server versions (replace both paths with your own scripts; the scaffolded
# tasks name a placeholder tool and must be edited first, so this line is not run as-is):
# agentgauge diff path/to/before_server.py path/to/after_server.py --tasks agentgauge_tasks.json
```

- **Write your own tasks.** Never quote the gold tool name or a required literal value in the task
  text; that makes selection trivial. The scaffold ships one worked example with a constraint on
  every argument. Plan on the order of 100 tasks per arm, one trial each: repeat trials on one task
  add little, more distinct tasks add power (variance and MDE table below). The demo's 24 tasks
  return `INSUFFICIENT_SENSITIVITY`.
- **Constrain the arguments, not just the tool.** A task without `constraints` only checks that the
  right tool was picked. `diff`/`eval` print how many tasks are selection-only (no argument
  constraint), partial (a required parameter, or a value the task states, is unchecked) or full, and
  label the verdict `(selection-only)` with a warning when more than half are selection-only. The
  warning never blocks and never changes an exit code. The check is a heuristic: see Limitations.
- **`--mock` cannot give a verdict.** The mock provider returns one canned reply, so `diff`/`eval`
  refuse it with exit code 2. It is for plumbing tests only.
- **Exit codes:** `0` ok (any `diff` verdict except `REGRESSION`, including `CEILING` and `FLOOR`),
  `1` regression verdict or a blocking lint finding, `2` usage error, failed pre-report audit, or
  the model backend is unreachable.
- **`CEILING` / `FLOOR`.** If every trial in both arms scores 1.0 (or every trial scores 0.0), `diff`
  reports no delta and says the task set has no headroom (or no signal). That is a finding, not an
  error: exit `0`. One perfect arm next to an imperfect one is an ordinary result and is reported
  with its delta.
- **Audit gate.** `diff`/`eval` first check task leakage, scoring consistency, ceiling/floor, and
  degenerate metrics (zero variance pooled across both arms; a scorer that returns one fixed
  non-extreme value blocks); a failing check blocks the result. `diff --replay-before/--replay-after`
  and `demo` run the same trial-level checks as a live run.
- **CI workflow from `init`** is lint-only by default. Set the repository variable
  `AGENTGAUGE_LIVE_DIFF=true` to opt in to a live `diff` job (it installs Ollama and pulls a model on
  the runner; slow on CPU-only runners).
- **Other providers:** `--provider-config <yaml>` selects a hosted adapter instead of Ollama (example
  configs are in the repo under `configs/`; see [model adapters](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/docs/history/model-adapters.md)).
- **Legacy:** `scan`, `fix`, `ci`, `try` are the v1 eight-axis score, which did not predict task
  success in this project's own study; unsupported surface.

**Record once, gate in CI with no model.** `--save-before`/`--save-after` (and `eval --save`) write
the live trials as a replay file that also records the model, seed, tasks-file hash and a hash of
the server's tool schemas. Pass the server paths alongside the replays in CI and `diff` exits 2 if a
tool description or schema changed since recording (re-record, or `--allow-stale-replay` to
override). `eval --replay` runs the same check against its target. The hash covers each tool's
name, description and `inputSchema` (not `outputSchema` or annotations). The tasks-file hash is
compared only when `--tasks` is also passed, and it is byte-exact, so reformatting the file counts as a
change. Older bare-list replay files still load, with a "no provenance" warning.

```bash
agentgauge diff before.py after.py --tasks agentgauge_tasks.json \
  --save-before before.json --save-after after.json          # live, once; commit both files
agentgauge diff before.py after.py --tasks agentgauge_tasks.json \
  --replay-before before.json --replay-after after.json      # CI: no model needed
```

**GitHub Action.** This repo's root `action.yml` is a composite action that gates a pull request on committed replay
files: no model, no GPU, no secrets, and `permissions: contents: read` is enough. Record once
locally with `--save-before/--save-after`, commit the two files, then:

```yaml
jobs:
  agentgauge:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v7
      - uses: gaurav-gandhi-2411/agentgauge@<ref>   # pin a commit SHA
        with:
          replay-before: replays/before.json
          replay-after: replays/after.json
          # Optional: with both servers set, a replay recorded against a different tool schema
          # fails the step instead of being trusted.
          before-server: servers/before.py
          after-server: servers/after.py
```

The step fails on a `regression` verdict by default. `insufficient_sensitivity`, `ceiling` and
`floor` pass (they mean "not enough evidence", not "worse"); set `fail-on:
regression,insufficient_sensitivity` to be stricter. An exit 2 from the CLI (stale replay, blocked
audit, usage error) always fails the step. The result is written to the job summary and to the
outputs `verdict`, `delta`, `ci-low`, `ci-high` and `exit-code` (GitHub exposes a composite action's outputs only when the step succeeds; on failure the same Markdown is kept at `$RUNNER_TEMP/agentgauge-action/summary.md`). By default the CLI is installed from
the action's own checkout, so action and CLI versions match; `agentgauge-version` installs a pinned
PyPI release instead. Other inputs: `tasks`, `allow-stale-replay`, `python-version`. A self-test
runs the action on ubuntu, macOS and Windows runners (`.github/workflows/action-selftest.yml`). It is
not published to the GitHub Marketplace; reference it by repository and ref as above.

## Measured numbers

Each figure names its sample, source file and whether it reproduces without a GPU ("clone" = a
checkout of this repository; scripts and fixtures are not in the wheel).

| Number | What it measures | n | 95% CI | Source | Reproduce without GPU |
|---|---|---|---|---|---|
| +0.333 joint-success change (0.667 to 1.000) | Bundled demo pair, recorded `gemma2:9b` | 24 tasks per arm, 1 trial | [+0.125, +0.500]; verdict `INSUFFICIENT_SENSITIVITY` | `agentgauge/demo/replay_*.json` | Yes: `agentgauge demo` |
| 4.22% (22 of 521 tools; 0 BLOCKING) | Tools flagged by BLOCKING + ADVISORY lint rules in the repo's "clean" corpus | 521 tools, 21 tool sets | Wilson [2.80%, 6.31%] (upper bound is above 5%) | `evals/fixtures/v2_1_severity_gate.json` | Yes, clone: `python scripts/v2_1_severity_gate_measurement.py` |
| 50 of 50 identical outputs | The diff engine returns byte-identical results for identical input (says nothing about model determinism) | 50 reruns of one input | n/a | `evals/fixtures/v2_false_alarm_determinism.json` | Yes, clone: `python scripts/v2_false_alarm_and_determinism.py` |
| 97.1% (169 of 174 clean tools flagged) | A single-prompt `llama3.1:8b` judge as a linter substitute; flags every defect (138 of 138) but almost every clean tool too | 174 clean tools; 138 defect cases | Wilson [93.5%, 98.8%] | `evals/fixtures/v2_1_llm_linter_baseline.json` | No (needs the 8B judge); the fixture can be re-tallied |
The earlier argument-degradation row (253 tasks, three models) is under Limitations: the metric it
used checks too few arguments for that null to mean what it appeared to.

**Causal effect of the `type_enum_contradiction` defect.** Injecting this defect (a type flipped or an
enum dropped) into an oracle-described server lowers joint task success. n=30 tasks per model
(2 defect types x 15 tasks), spread over only 6 tool sets, so the tool set is the independent unit:

| Model | Effect | Cluster-bootstrap 95% CI | t(5) cluster-robust 95% CI | Task-level CI (ignores clustering) |
|---|---|---|---|---|
| gemma2:9b | -37.8 pp | [-66.7, -8.3] | [-87.2, +11.7] | [-55.6, -21.1] |
| llama3.1:8b | -33.3 pp | [-55.9, -2.9] | [-77.4, +10.7] | [-53.3, -13.3] |
| qwen2.5:7b | -16.7 pp | [-34.4, -2.8] | [-40.9, +7.6] | [-33.3, 0.0] |

The direction is consistent across models, but with 6 clusters the t-based interval includes zero for
every model, so the size of the effect is not pinned down. These are synthetic injections into
hand-built mock servers. Source: `evals/fixtures/type_enum_contradiction_clustered.json`, produced
by `scripts/type_enum_clustered_ci.py` (clone; pure Python, seed 42, 10,000 resamples; `--check`
verifies the committed file). An earlier README quoted a pooled figure that mixed in a defect type
with no measurable effect; it is withdrawn.

### Optional: Gemini / Vertex function-calling compatibility (`--provider-compat`)

```bash
agentgauge lint path/to/your_server.py --provider-compat
```

Add `--provider-compat-attributes` (valid only together with `--provider-compat`) to also get the
single unsupported-attribute summary line; without it that check never runs.

An opt-in, zero-LLM, deterministic rule family (`provider_compat_*`). It is **off by default**,
its findings are ADVISORY/INFO only (they never fail CI and never enter any score), and it
does not change any existing rule's output.

**These rules are informational only. They do not predict whether a provider will reject a
catalog.** In our private validation the ADVISORY tier (`any_violation`) caught 1 of 5 observed
rejections (`reports/provider_compat_validation.md`, line 71), so a clean result does not mean a
catalog will be accepted and a finding does not mean it will be rejected.

| Finding | Tier | Basis (official docs, fetched 2026-10-29) |
|---|---|---|
| `provider_compat_tool_name` | ADVISORY | Vertex: names start with a letter or underscore, use only `a-z A-Z 0-9 _ . -`, max length 64 |
| `provider_compat_schema_depth` | ADVISORY | Vertex: "The maximum depth of nested schema is 32." (root counted as level 1 - our reading) |
| `provider_compat_ref` | ADVISORY | Vertex: "`ref` must refer to direct child of `defs`; no external references." The docs write `ref`/`defs` without `$` and also list `$ref`/`$defs` as supported attributes, so the finding says "may need rewriting", not "rejected" |
| `provider_compat_schema_size` | INFO | Gemini: "For any mode, the API may reject very large or deeply nested schemas." No threshold is published |
| `provider_compat_array_length` | INFO | Added post-hoc (2026-10-30). Gemini API structured-output page: "Common causes are large maxItems limits (especially on nested arrays)"; Vertex structured-output page lists "long array length limits". Both describe response schemas, not function declarations, and publish no number, so it fires on presence of any `maxItems` and claims nothing about rejection. Caveats: `maxItems` was picked from the documented contributors because the bisection had already implicated it (selection-biased precision), and it adds no coverage beyond `provider_compat_schema_size` (`any_finding` unchanged); see `reports/provider_compat_posthoc.md` |
| `provider_compat_unsupported_attribute` | INFO, needs `--provider-compat-attributes` | Added post-hoc (2026-10-30). **Off by default, even under `--provider-compat`** (it fires on most catalogs in a held, non-random registry sample and on 20 of the 24 labelled catalogs, with precision 5/20 (post-hoc, in-sample; `reports/provider_compat_posthoc.md`), so it is opt-in on its own flag, which requires `--provider-compat`). ONE summary line per catalog: the count of out-of-list keyword occurrences and the top 3 keywords with counts (ties alphabetical). Vertex function calling: "We support the following attributes: type, nullable, required, format, description, properties, items, enum, anyOf, $ref, and $defs. Remaining attributes are not supported." It claims nothing about rejection (unsupported attributes may be ignored) and encodes no threshold. The Gemini API page gives no such list, only "Only a subset of the OpenAPI schema is supported." |
| `provider_compat_tool_count` | INFO | Vertex: "ideally keeping the active set to a maximum of 10-20" (fires above 20) |

Sources: <https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/function-calling>
and <https://ai.google.dev/gemini-api/docs/function-calling>.

**Evidence behind the size note, and its limits.** In a private study (2026-10-29), Vertex
`gemini-3.8-flash` in function-calling mode ANY rejected 5 of 24 real MCP server catalogs with
HTTP 400; `gemini-3.1-pro-preview`, called on 5 of them, rejected 3
(`reports/provider_compat_validation.md`, line 54). Bisection
(`reports/provider_compat_ablation.md`) found no single keyword that explained all five
rejections (post hoc, `maxItems` alone flips one of them:
`reports/provider_compat_posthoc.md`, line 46), which is consistent with an aggregate
size/complexity limit. A second probe re-sent the same catalogs after the study's pre-registered
transform (stripping `minItems`, `maxItems`, `minLength`, `maxLength`, `minimum`, `maximum`,
`exclusiveMinimum`, `exclusiveMaximum`, `minProperties`, `maxProperties`, `pattern`, `format`,
`examples`, `$schema`, and inlining local `$ref`) and all 29 of 29 calls were accepted
(`reports/provider_compat_validation.md`, line 54). That is the transform as a whole: no single
step of it was shown causal (removing or inlining `$ref` alone was never run). With n=5
rejections this is a heuristic: the note reports measured counts (properties and validation-only
keywords) and states that, IF a request is rejected with HTTP 400 "invalid argument",
the study's transform (stripping them and inlining refs) was accepted in our
private study, not shown causal step by step. It does not say a catalog is at risk, claims no threshold, and a catalog without
the note can still be rejected. These findings are informational: in our validation the ADVISORY
tier (`any_violation`) caught 1 of 5 observed rejections
(`reports/provider_compat_validation.md`, line 71), so the absence of a finding does not mean a
catalog will be accepted. (Vertex lists `format` as a supported attribute; it is in
the stripped set only because that is what was tested.) It is specific to Gemini/Vertex and says
nothing about other providers.

---

### Variance, power and false-alarm figures (re-measured with per-trial seeds)

<!-- BEGIN recalibration-metrics (generated) -->

**Re-measured with per-trial seeds** (replaces the fixed-seed figures; those are retired).

- Source: `evals/fixtures/recalibration_seedfix/results.json`
- Tool sets in the new data: 44 (`call_constraints_server`, `call_constraints_server_fixed`, `call_constraints_server_oracle`, `call_constraints_v2_server`, `call_constraints_v2_server_fixed`, `call_constraints_v2_server_oracle`, `confusable_server`, `confusable_server_fixed`, `confusable_server_oracle`, `echo_server`, `exp1_blazickjp_arxiv_mcp_server_mirror`, `exp1_datalayer_jupyter_mcp_server_mirror`, `exp1_datalayer_jupyter_mcp_server_mirror_oracle`, `exp1_dataojitori_nocturne_memory_mirror`, `exp1_stickerdaniel_linkedin_mcp_server_mirror`, `grounded_server`, `grounded_server_fixed`, `grounded_server_oracle`, `mediocre_server`, `mediocre_server_fixed`, `p2a_arm_a`, `p2a_arm_guardb`, `p2a_arm_oracle`, `p2a_internal_proxy_mirror`, `q3_arm_a`, `q3_arm_o`, `q3_real_server`, `q6_arm_a`, `q6_arm_f_doc_guarded`, `q6_real_server`, `rw1_arm_a`, `rw1_arm_guardb`, `rw1_arm_oracle`, `rw1_github_mirror`, `rw2_arm_a`, `rw2_aws_iam_mirror`, `t18_fixer_server`, `t18_fixer_server_set2`, `t18_oracle_server`, `t18_oracle_server_set2`, `t18_q2b_server`, `t18_q2b_server_set2`, `t18_vague_server`, `t18_vague_server_set2`); trials used: 5535; dropped as partial/incomplete: none.
- 'Old, same subset' restricts the original fixed-seed corpus to those tool sets, so the paired comparison is like-for-like; 'old, all' is the original 44 tool sets.
- CIs are 95%, cluster bootstrap over tool sets (variance table) and Wilson (rates). With few tool sets the intervals are degenerate or optimistic; read n first.

| Quantity | Old, all tool sets | Old, same subset as new | New (per-trial seeds) | New - old (paired) |
|---|---|---|---|---|
| Zero-variance share of (tool set, task) groups, % | 90.3 [84.9, 94.1] | 90.3 [84.9, 94.1] | 82.9 [75.9, 88.2] | -7.4 [-10.7, -4.5] |
| ICC(1) | 0.793 [0.721, 0.866] | 0.793 [0.721, 0.866] | 0.731 [0.653, 0.809] | -0.063 [-0.117, -0.019] |
| Between-task share of variance, % | 56.1 [46.4, 65.9] | 56.1 [46.4, 65.9] | 50.8 [41.7, 60.7] | -5.2 [-9.8, -1.2] |
| Between-trial (within-task) share, % | 18.0 [11.5, 24.5] | 18.0 [11.5, 24.5] | 23.5 [16.4, 30.4] | 5.5 [1.6, 10.2] |
| Baseline success rate | 0.775 [0.705, 0.834] | 0.775 [0.705, 0.834] | 0.789 [0.718, 0.847] | 0.014 [0.002, 0.026] |
| sigma_task | 0.359 [0.313, 0.401] | 0.359 [0.313, 0.401] | 0.334 [0.286, 0.379] | -0.025 [-0.038, -0.012] |
| resid_sd (within-task trial noise) | 0.139 [0.107, 0.176] | 0.139 [0.107, 0.176] | 0.169 [0.139, 0.203] | 0.030 [0.011, 0.050] |

**Correction to an earlier diagnosis.** The original corpus drew every repeat trial with the same sampler seed, and an October 2026 audit concluded that this explained the high share of groups with zero variance. Re-measuring with per-trial seeds shows that diagnosis was mostly wrong. The zero-variance share moved from 90.3 [84.9, 94.1]% to 82.9 [75.9, 88.2]% (paired change -7.4 [-10.7, -4.5] points) and ICC(1) from 0.793 [0.721, 0.866] to 0.731 [0.653, 0.809]: about 83% of (tool set, gold tool) groups still score identically on every repeat when the seed varies.

That is not because the model repeats itself: of the 597 zero-variance groups, 235 issued the identical tool call on every trial and 362 issued different calls that scored the same (345 differ only in arguments, 17 in the selected tool). Source: `output_diversity.json`.

All 17 groups whose selected tool differs are all-fail (0 all-pass with a non-gold tool); a wrong tool always scores 0. The identical scores in the argument-only groups (299 all-pass, 46 all-fail) come from a lenient argument check: of 343 all-pass tasks whose arguments differ across trials, 134 have no registered constraint at all (any call scores 1.0), 115 are constrained but the arguments that differ are not, and only 94 vary in an argument the scorer checks. A score of 1.0 therefore means "right tool plus the checked identifiers", not "fully correct call". Source: `zero_variance_audit.json`.

Practical reading: repeat trials on the same task still add little independent information (ICC above), so spend effort on more distinct tasks, not more trials per task. The coarse outcome metric, not sampler determinism, is what limits the variance structure.

| Tasks per arm x trials | MDE, old constants | MDE, new constants (gold grouping) | MDE, new constants (true-task grouping) | New-constant sensitivity range |
|---|---|---|---|---|
| 100 x 1 | 0.0848 | 0.0878 | 0.0839 | 0.0768 to 0.1001 |
| 253 x 1 | 0.0537 | 0.0562 | 0.0539 | 0.0485 to 0.0639 |

Ship target (detect a 10-point regression, i.e. 0.10, at 80% power with 100 tasks x 1 trial), evaluated on the new gold-grouping constants: **met** (MDE 0.0878). The target is met at the point estimate but not across the sensitivity range (0.0768 to 0.1001): with resid_sd at its upper bootstrap quantile the MDE exceeds it. MDE is a Monte-Carlo simulation of a Gaussian task model, not a measurement on a corpus; it has no CI of its own.
MDE simulations per cell: 2000.

| Cluster stratum | False alarm, old (all) | False alarm, new | Abstention, old (all) | Abstention, new |
|---|---|---|---|---|
| **All strata** | 10/2200 = 0.45% [0.25, 0.83] | 7/2200 = 0.32% [0.15, 0.66] | 572/2200 = 26.00% [24.21, 27.87] | 616/2200 = 28.00% [26.16, 29.91] |
| <10 tasks | 7/700 = 1.00% [0.49, 2.05] | 7/700 = 1.00% [0.49, 2.05] | 262/700 = 37.43% [33.92, 41.07] | 183/700 = 26.14% [23.02, 29.52] |
| 10-29 tasks | 3/1300 = 0.23% [0.08, 0.68] | 0/1300 = 0.00% [0.00, 0.29] | 310/1300 = 23.85% [21.61, 26.24] | 431/1300 = 33.15% [30.65, 35.76] |
| >=30 tasks | 0/200 = 0.00% [0.00, 1.88] | 0/200 = 0.00% [0.00, 1.88] | 0/200 = 0.00% [0.00, 1.88] | 2/200 = 1.00% [0.27, 3.57] |

Null-comparison caveat: Repeats within a tool set share one trial pool, so the Wilson intervals treat correlated comparisons as independent and are optimistic.

Input hashes (sha256): rows `dd349057f781`; old `3df08294644d`; run_status `3450be6ec81c`

Rendered at commit: `64efda0`

<!-- END recalibration-metrics -->

## Limitations

- **Calibrated on local open models.** All measurements use `gemma2:9b`, `llama3.1:8b` and
  `qwen2.5:7b` through Ollama on one machine. Nothing here is validated on frontier or hosted models.
- **Judge-dependent scores.** Rubric-judged scores are not comparable across judge models (pinned:
  `llama3.1:8b`).
- **Stubbed mirrors, not real servers.** The corpus is hand-built mock MCP servers and mirrors of
  real ones; tasks and gold labels were largely authored by AI assistants, and 3 of the 10 newest
  fixtures contained a factual error when checked against vendor docs
  (`reports/v2_5_task2_fixture_validation.md`).
- **Small and pilot samples.** The causal-effect figures use 6 tool sets and 30 to 45 tasks per model;
  the regime study behind the papers used a 10-server pilot from one source.
- **You need many tasks (~100 per arm).** The table above gives the MDE at 100 and 253 tasks. With fewer, expect
  `INSUFFICIENT_SENSITIVITY`; the demo shows this at 24. Writing and validating tasks is the real
  cost, not compute.
- **The outcome metric is lenient about arguments.** A trial scores 1.0 when the right tool is
  chosen and the registered constraints pass; an argument with no constraint is never checked.
  In the 44-tool-set calibration corpus, of 343 all-pass tasks whose arguments differed across
  trials, 134 had no registered constraint (any call scored 1.0), 115 were constrained but the
  arguments that differed were not, and only 94 varied in a checked argument
  (`evals/fixtures/recalibration_seedfix/zero_variance_audit.json`). Run through `check_constraint_coverage`
  (`evals/fixtures/constraint_coverage_corpora.json`), the committed corpora classify as:

  | Corpus | Tasks | Selection-only | Partial | Full |
  |---|---|---|---|---|
  | Bundled demo | 24 | 0 | 0 | 24 (100%) |
  | Argument-degradation corpus | 253 | 16 | 211 | 26 (10.3%) |
  | Calibration corpus (44 tool sets; overlaps the row above) | 1136 | 230 | 389 | 517 (45.5%) |

  "Partial" means a required parameter, or a value stated in the task text, has no constraint
  (detection of stated values is a heuristic: quoted strings and tokens containing a digit). Coverage
  says which arguments are looked at, not how strict the check is.
- **Argument-degradation result (253 tasks, 1 trial per model).** Replacing empty descriptions with
  authored, constraint-revealing ones changed joint success by +0.022 (`gemma2:9b`, 95% CI
  [-0.004, +0.051]), +0.055 (`llama3.1:8b`, [+0.023, +0.089]) and +0.004 (`qwen2.5:7b`,
  [-0.021, +0.029]); source `evals/fixtures/v2_5_argument_degradation_summary.json`. Only 26 of
  those 253 tasks (10.3%) have full constraint coverage and 16 have none, so **this null does not
  establish that descriptions leave argument quality unaffected; the metric does not check most
  arguments.** The CIs also treat tasks as independent although they are nested in 52 tools.
- **Hosted APIs are not deterministic.** `--seed` applies to Ollama only; hosted adapters ignore it,
  and their replay determinism is measured on recorded responses, not live calls.
- **Research drafts are not peer-reviewed.** Their claims are being re-verified (below).

## Research drafts

Two earlier drafts were **not peer-reviewed, no arXiv version exists, and they are superseded.**
They were removed from `main` on 2026-12-18; each directory keeps a README that names the last
commit that contained it, so the old text can still be read there, not as established results.

- Draft 1, tool-description quality as a regime-bounded effect: superseded and removed from `main`
  on 2026-12-18; the [README](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/docs/paper/README.md) left in `docs/paper/` names the
  last commit that contained it.
- Draft 2, power analysis and measurement-artifact screening for tool-description evaluation:
  superseded and removed from `main` on 2026-12-18; see the
  [README](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/docs/paper2/README.md) left in `docs/paper2/`.

No PDF link is given here on purpose: the PDFs contain false or unsupported claims. Reports under
`reports/` that carry superseded numbers start with a "Historical" banner.

Earlier framing that these experiments ran under a pre-registered, frozen protocol was wrong for
most of them; see
[`docs/history/research-drafts.md`](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/docs/history/research-drafts.md).
History and the per-rule lint measurements (with corrections) are in
[`docs/history/`](https://github.com/gaurav-gandhi-2411/agentgauge/tree/main/docs/history).

## Gate your test suite (pytest plugin)

Installing the package also installs a pytest plugin (auto-loaded; opt out with
`-p no:agentgauge`). It turns a recorded before/after replay pair into a test outcome, with no
model, keys or network (record the pair once with `agentgauge diff --save-before/--save-after`):

```python
from agentgauge.pytest_plugin import assert_no_regression

def test_descriptions_did_not_regress(agentgauge_diff):
    result = agentgauge_diff(
        replay_before="tests/agentgauge/replay_before.json",
        replay_after="tests/agentgauge/replay_after.json",
        # Optional: fail if the replays no longer match the server's tool schemas.
        before_server="servers/before.py",
        after_server="servers/after.py",
    )
    assert_no_regression(result)  # result also has .verdict .delta .ci_lo .ci_hi .message
```

| Verdict / condition | Outcome |
|---|---|
| `regression` | **fail** |
| `improvement`, `no_change` | pass |
| `insufficient_sensitivity`, `ceiling`, `floor` | **skip** with the reason (**fail** with `--agentgauge-inconclusive=fail`) |
| blocking audit finding, stale replay, unreadable replay, unreachable server | **fail**, never skipped |

A skip is not a pass: the terminal summary counts skipped agentgauge verdicts. Mark tests with
`@pytest.mark.agentgauge` to select them (`-m agentgauge`). Live runs are not supported yet:
`--agentgauge-live` is reserved, and a live request without it is skipped without calling a model.
The staleness check only applies to v1 replays (which carry a tool-schema hash); legacy bare-list
replays load but cannot be proven fresh.

`agentgauge_diff` only measures: it never fails a test on a regression by itself. You must call
`assert_no_regression(result)` for a regression to fail the test (without that call the test
passes whatever the verdict). A call missing `replay_before=` or `replay_after=` fails with a
message naming the missing argument; only an explicit `live=True` takes the live skip path.

Freshness is only checked when you pass both `before_server=` and `after_server=`. If a v1 replay
is used without them, the test still passes on the verdict (no server is needed to compute it) but
`"replay freshness not checked: pass before_server/after_server"` is appended to `result.notes`
and the terminal summary counts such results. Pass `--agentgauge-require-fresh` (default off) to
make that unchecked case fail the test instead.

---

## Development

```bash
bash scripts/verify.sh   # ruff, mypy, pytest + coverage (LLM always mocked, no network)
uv run pytest            # tests only
```

See [`CHANGELOG.md`](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/CHANGELOG.md) and [`RELEASING.md`](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/RELEASING.md).

## License

Apache License 2.0 - see [LICENSE](https://github.com/gaurav-gandhi-2411/agentgauge/blob/main/LICENSE).
