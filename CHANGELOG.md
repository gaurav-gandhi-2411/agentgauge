# Changelog

All notable changes to **agentgauge-harness** (the PyPI distribution; the CLI and import name are
`agentgauge`). Format loosely follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

**How this file was made.** Until now this repo had no CHANGELOG; release notes lived only in each
GitHub Release body. The entries below were reconstructed on 2026-10-08 from the tags (release dates
are the tag dates, which match the PyPI upload dates), the GitHub Release bodies (`gh release view
vX.Y.Z`) and the commit ranges between tags (`git log vA..vB`). Where a Release body and the commits
disagree the commits are the record. Measured figures are quoted from the Release bodies and are not
re-measured here; their provenance is in `reports/` at each tag.

## [Unreleased]

## [0.6.1] - 2026-12-27

Patch release: one bug fix, no new features.

### Fixed

- A prompt that cannot fit the Ollama model's context window (for example, a large tool catalog on a model
  with a small maximum context) now ends with a one-line error and exit code 2. In 0.6.0 the check itself
  worked, but the error reached the user as a Python traceback with exit code 1.

## [0.6.0] - 2026-12-20

Changes since 0.5.3. Items that change behaviour for existing users
are marked **Behaviour change**.

### Added

- **Added (opt-in):** `agentgauge lint --provider-compat`, a zero-LLM rule family
  (`provider_compat_tool_name`, `_schema_depth`, `_ref`, `_schema_size`, `_tool_count`) that flags
  schema properties that Google's Gemini/Vertex docs describe as limited or unsupported
  (informational only; it does not predict rejection: in a private validation the ADVISORY tier
  caught 1 of 5 observed rejections, `reports/provider_compat_validation.md` line 71). ADVISORY/INFO only:
  off by default, never fails CI, no existing rule, count or score changes. The size note is a
  heuristic with no published threshold; see the README subsection for evidence and limits (#150;
  the study scripts that produce the cited reports are in #151).
- **Added (opt-in, own flag):** `agentgauge lint --provider-compat --provider-compat-attributes`
  adds `provider_compat_unsupported_attribute`: ONE INFO summary line per catalog (count of schema
  keywords outside Vertex's documented supported list, plus the top 3 by count). Off by default,
  including under `--provider-compat`, because it fires on most real catalogs at low precision;
  `--provider-compat-attributes` alone is a usage error. `lint_provider_compat()` gained
  `include_attributes=False` for the same reason.
- **`agentgauge lint --tasks FILE` (opt-in, ADVISORY, never changes the exit code).** Zero-LLM
  heuristics (`agentgauge/task_spec.py`) flag tasks that look underspecified: unstated required
  argument, unquoted free-text argument, wrapper-object argument, near-duplicate tool description.
  Validation is in `reports/task_specification_validation.md` (post-hoc, in-sample) and
  `reports/task_specification_prospective.json` (pre-registered).
  **The wrapper-object check (`task_spec_wrapper_object_arg`) is advisory with measured limits:**
  prospective precision 0.989 [0.950, 1.000] (prospective.json:14), recall 0.121 [0.020, 0.256]
  (prospective.json:15), flagged on 5 of 20 held-out servers (prospective.json:17-18); generalisation
  beyond those 5 servers is not established (#145).
- **GitHub Action (prototype).** Root `action.yml` is a composite action that gates a PR on committed
  replay files with no model, GPU or secrets: `agentgauge diff --replay-before/--replay-after`, a job
  summary, outputs (`verdict`, `delta`, `ci-low`, `ci-high`, `exit-code`) and a `fail-on` input
  (default `regression`; `insufficient_sensitivity` does not fail). Exit 2 (stale replay, blocked
  audit) always fails. Not on the Marketplace. Self-tested on ubuntu/macOS/Windows by
  `.github/workflows/action-selftest.yml` (#148).
- **Replay files can now be written and checked.** New `agentgauge.replay` module (public
  `load_replay` / `save_replay` / `tools_sha256`); `diff --save-before/--save-after` and
  `eval --save` write a v1 file (`"format": "agentgauge-replay"`) recording model, seed,
  trials per task, agentgauge version, tasks-file hash and a hash of the server's tool list.
  Legacy bare-list files (including the bundled demo replays) load unchanged. With replay files
  and server paths both given, `diff`/`eval` exit 2 if the live tool schemas (or the `--tasks`
  file) no longer match the recording; `--allow-stale-replay` downgrades that to a warning.
  **Behaviour change:** replay + server paths used to ignore the paths; they are now validated and
  introspected (no model needed) (#142).
- **pytest plugin (`agentgauge.pytest_plugin`, auto-loaded via the `pytest11` entry point).**
  Fixture `agentgauge_diff(replay_before=, replay_after=, [before_server=, after_server=, tasks=])`
  and helper `assert_no_regression(result)` map a replay-pair verdict to a test outcome:
  regression fails, improvement/no_change pass, insufficient_sensitivity/ceiling/floor skip with the
  reason (or fail with `--agentgauge-inconclusive=fail`), and a blocking audit finding, stale or
  unreadable replay, or unreachable server always fails. Registers the `agentgauge` marker and
  prints a terminal-summary line counting skipped verdicts. No model is ever called; `--agentgauge-live`
  is reserved and live runs are not implemented. New public `replay.staleness_problems`
  (the CLI's staleness comparison, extracted; CLI behaviour unchanged). Opt out with
  `-p no:agentgauge` (#149).
- **First-run experience (1006acb).** New `agentgauge demo` replays a bundled recording (24 tasks,
  `gemma2:9b`, seed 42; provenance in `agentgauge/demo/PROVENANCE.md`) with no GPU, keys or network;
  its honest verdict is `INSUFFICIENT_SENSITIVITY` (joint success 0.667 to 1.000, delta +0.333, 95% CI
  [+0.125, +0.500], n=24 per arm). `demo --extract DIR` copies the demo servers and tasks out for a live
  run. `diff --replay-before/--replay-after` no longer needs positional server paths. A missing or
  unreadable server path is a one-line `Error: server script not found` with exit 2 before any
  subprocess; an unreachable Ollama is a one-line error after a 3 s probe. **`diff`/`eval --mock` are
  now refused with exit 2:** the mock gives one canned reply, so it cannot produce a verdict at any
  task count (it remains a free dry-run of the schema audit). `init --out` creates the directory. The
  scaffolded GitHub workflow is lint-only by default; the live-diff job is opt-in through the
  repository variable `AGENTGAUGE_LIVE_DIFF=true` (its Ollama install steps are not verified on a
  runner). `scan`/`fix`/`ci`/`try` are labelled `(legacy)` and `attribute` is hidden from `--help`.
  Known gap: a tasks file naming a tool absent from the server is skipped by the audit rather than
  blocked (#123).
- **Constraint-coverage check.** `diff`/`eval` print how many tasks are selection-only / partial /
  full (zero argument constraints / a required parameter or stated value unchecked / neither) and
  label the verdict `(selection-only)` with a warning when more than half are selection-only
  (warn, never block). `agentgauge init` scaffolds a fully-constrained worked example. Class counts
  for every committed corpus: `evals/fixtures/constraint_coverage_corpora.json` (the 253-task
  argument-degradation corpus: 16 / 211 / 26). All 24 bundled demo tasks are constrained to full
  coverage (a `ticket_id` constraint on every task); the demo was re-recorded and the replay files
  came out byte-identical (`agentgauge/demo/PROVENANCE.md`) (#122).

### Changed

- **Per-trial seeds and `--seed` (4c3ba84, 26be3ab).** `run_tasks` passed no seed, so every repeat
  trial used the adapter default (42) and, on a seeded sampler such as Ollama, returned the same
  completion: 650 of 720 (tool set, task) groups in the audited variance corpus had exactly zero
  within-group variance. Each (task, trial) now gets a seed derived from `--seed`, task and trial
  index (new `--seed` on `diff` and `eval`, default 42). Same inputs give the same seed, so cassette
  replay stays byte-identical, and both arms share a seed per (task, trial). Hosted-API adapters
  accept and ignore the seed. **Consequences:** cassettes recorded against the old fixed seed no
  longer match `run_tasks` calls; historical research scripts that call `run_tasks` now draw different
  seeds than the runs behind their committed numbers (committed result files are unchanged). The
  calibration constants derived from the fixed-seed corpus (ICC 0.793, MDE, abstention, null
  false-alarm strata) were re-measured, see the re-measured calibration entry below (#119).
- **Packaging (5d59521).** sdist is now an allow-list (`agentgauge/`, `pyproject.toml`, `README.md`,
  `LICENSE`, `CHANGELOG.md`): the published 0.5.3 sdist carried 431 files including internal planning
  documents; the 0.6.0 sdist has 46 members (35 when the allow-list was first measured; the demo
  files, `py.typed` and later modules came after). `tests/` is deliberately not shipped (it imports `evals/`,
  `examples/` and `scripts/`). Added `agentgauge/py.typed` (the `Typing :: Typed` classifier was
  declared without it). The PyPI "Changelog" URL now points at this file. Two mypy errors in
  `fixer.py` fixed with no behaviour change and `scripts/verify.sh` no longer swallows mypy failures;
  coverage gate raised from 60% to 90% (92.6% when raised) (#120).
- **Re-measured calibration with per-trial seeds** (`scripts/recalibration_collect.py`,
  `scripts/recalibration_analyze.py`; raw rows, results and manifest in
  `evals/fixtures/recalibration_seedfix/`): same 44 tool sets and 5,535 trials as the original
  corpus, gemma2:9b. Zero-variance share 90.3% -> 82.9% (paired -7.4 points, CI -10.7 to -4.5);
  ICC(1) 0.793 -> 0.731 [0.653, 0.809]; MDE(100x1) 0.0848 -> 0.0878 (sensitivity 0.0768-0.1001),
  MDE(253x1) 0.0537 -> 0.0562. **The earlier diagnosis that the fixed seed explained the zero
  variance was mostly wrong**: the identical scores come mostly from a coarse outcome metric, not a
  deterministic model (597 zero-variance groups: 235 identical calls, 362 differing calls with the
  same score). Effective decoding temperature verified above zero
  (`decoding_temperature_check.json`). `--trials` help now quotes these figures and is guarded by a
  test against drift (#121).
- **Audit semantics.** `degenerate_metrics` now pools both arms (its docstring always said "across
  every trial in a corpus"), so a perfect "after" arm next to an imperfect "before" arm passes; a
  live run of the bundled demo pair had been refused for exactly this. If every trial in both arms
  scores 1.0 (0.0), `diff` reports a distinct `CEILING` (`FLOOR`) verdict with no delta and exits 0.
  `diff --replay-*` and `demo` now run the same trial-level audit as a live run. A pooled constant at
  a non-extreme value (a scorer returning one fixed number) still blocks. The `ceiling_floor` warning
  now names the arm and says "effect size may be truncated (no headroom above 1.0)" (#122).
- **Behaviour change:** `agentgauge diff` with a single trial per arm now returns `INSUFFICIENT_SENSITIVITY` (exit 0) instead of `NO_CHANGE` / `IMPROVEMENT` / `REGRESSION` / `CEILING` / `FLOOR` computed from a zero-width bootstrap CI; JSON `ci_lo`/`ci_hi` are `null` in that case (#138).
- A stdio server's stderr is captured to a temp file (`StderrCapture` in `agentgauge/client.py`) and
  forwarded after the handshake and again at cleanup, not shown live (#139).

### Fixed

- **Ollama silent prompt truncation (#140).** `OllamaProvider` never set `num_ctx` and never checked
  for truncation, so a prompt longer than the window was cut off with no error. Every call now sends
  `options.num_ctx = max(4096, estimated_prompt_tokens + 1024)` rounded up to a power of two, clamped
  to the model's context length read once per provider from `/api/show` (falls back to the previous
  behaviour with one warning if that fails). `OllamaTruncationError` is raised before the call when
  the prompt certainly cannot fit, and after the call when Ollama's `prompt_eval_count` shows a full
  window or the context-shift signature (count near `num_ctx//2`). **Behaviour change:** an Ollama
  run that used to complete on a cut-off tool listing now raises `OllamaTruncationError`. Evidence:
  `docs/evidence/ollama_numctx_live_check.json`, `docs/evidence/ollama_numctx_impact_audit.json`.
- **Behaviour change:** A stdio server script that crashes on start now gives a one-line `Error: server failed to start: ...` plus the last <=20 lines of its stderr and exit code 2, instead of a ~140-line async traceback ending in `McpError: Connection closed` (exit 1) (#139).
- `agentgauge lint` text output no longer swallows the `[check_id]` or any `[...]` text in tool names
  and details (they were parsed as Rich markup, and a stray closing tag raised `MarkupError`). The
  same escaping now applies to the audit, fix-preview and prioritized-fixes output. JSON output was
  unaffected (#143).
- User-supplied paths (`target`, `--out`, `--out-diff`) and file suffixes in Rich status lines are
  escaped too; a path containing `[/x]` used to crash with `MarkupError`.
- `render_html` now `html.escape`s dimension names and fix hints (they carry server-controlled
  tool names and descriptions).
- **UTF-8 pipe output** (975bdd7): the CLI writes UTF-8 to redirected stdout/stderr, fixing a Windows
  decode crash; a `windows-tests` CI job runs the suite without `PYTHONUTF8` (#118).
- Three recorded sha256 values (provenance records, not package code) matched the CRLF working-copy
  bytes rather than the committed LF bytes; they are re-recorded over LF bytes, with a tripwire test.
  No published number changed (#153).

### Security

- mcp floor raised to `>=1.30.0` (still `<2.0.0`) so installs cannot resolve a version affected by
  CVE-2026-59951; the lockfile already pinned 1.30.0 (#129), but the published requirement allowed
  older versions (#156).
- `uv.lock`: `mcp` 1.29.0 -> 1.30.0 (fixes CVE-2026-59951, CVE-2026-116684, CVE-2026-116685,
  CVE-2026-116686) and `certifi` 2026.5.20 -> 2026.10.18 (PYSEC-2026-4320); no other package moved
  (#129).
- Dependabot ignores semver-major `mcp` bumps: mcp 2.x is a breaking migration for this package
  (#135).
- `ci.yml` runs with a read-only `GITHUB_TOKEN` (`permissions: contents: read`), resolving the
  CodeQL `actions/missing-workflow-permissions` alerts (#134).
- `uv.lock`: `pyjwt` 2.13.0 -> 2.15.0, which cleared a red `pip-audit` check (#112). `pyjwt` is
  transitive; it is not a direct dependency.

### Removed

- **A near-duplicate tool-name task check was built and removed before release** (not carried
  forward as an advisory). The regenerated validation report no longer contains it. The existing
  `name_collision` lint rule is unaffected.
- `docs/paper/` and `docs/paper2/` are removed from `main`; each is replaced by a short README naming
  the last commit that contained it and stating that it is superseded (#152).

### Documentation

- **README rewrite and integrity corrections.** The README now leads with the demo, drops the
  "for the first time" claims and the superseded ADVISORY "larger drop" text, withdraws the
  pre-registered / frozen-protocol framing for experiments whose results predate the protocol
  (`1493791`, 2026-06-22), and replaces the pooled BLOCKING figure with `type_enum_contradiction`-only
  effects and tool-set-clustered CIs (`scripts/type_enum_clustered_ci.py`,
  `evals/fixtures/type_enum_contradiction_clustered.json`). Version narrative moved to
  `docs/history/`. Figures that depend on the fixed-seed variance study are replaced by a generated
  block (`scripts/render_readme_metrics.py`) (#124).
- **Superseded numbers.** 27 reports and paper sources that still quote the fixed-seed figures now
  start with a "Historical" banner (`scripts/add_historical_banners.py`); the paper drafts have
  READMEs itemising their known false or unsupported claims.
- The EXP-1 `google_workspace` result is corrected: the published 0%/0% was an Ollama context
  truncation artifact; the rerun with a sized `num_ctx` gives 65%/65% (`docs/evidence/gw_rerun_check.json`).
  The OUT-OF-REGIME label stands (#141).
- New `docs/task-authoring-guide.md` (constraint coverage, wrapper arguments, near-duplicates,
  leakage) (#147) and `docs/integrations-proposal.md` (a design proposal, no code) (#146).
- README badges and a bug-report template (#108); brand hero image (#107); corrections to the two
  papers and their submission notes (#98-#101, #103-#106); consistency-check scripts for the papers
  (#100, #102); a version-pin checklist in `RELEASING.md` (#105).

### Maintenance

- CI: a `check_superseded_values.py` step in the required `hygiene` job with a reviewed allowlist
  (#137); stale action pins fixed, daily Dependabot cadence for GitHub Actions (#109); a
  manifest-provenance gate (#88); a `windows-tests` job (#118).
- `uv.lock`: grouped minor/patch updates (#92, #113, #133 including typer 0.27.2 -> 0.29.3 and httpx
  0.28.1 -> 0.29.0, #154 pyyaml 6.0.4 -> 6.0.5 and ruff 0.17.6 -> 0.17.7).

## [0.5.3] - 2026-08-21

- **Security:** `cryptography` bumped to 50.0.0 (PYSEC-2026-3552). 0.5.2 was tagged just before this fix
  landed on `main` (#91).
- **Fixed an unbounded-spend gap:** the `openai_compatible` and `custom_endpoint` adapters defaulted
  `cost_ceiling_usd` to infinity, unlike the other three paid adapters (finite $5.0 default, enforced
  before and after each call). Fixed in code and in the two bundled example configs that set `.inf`
  explicitly (#95).
- **Corrected an overstated README claim** about multi-culprit attribution (#95). The product decision to
  keep `agentgauge attribute` gated `--experimental` is unaffected; it rests on cost.
- Added `RELEASING.md`. Full suite at release: 1049 passed, 93.52% coverage (from the release notes).

## [0.5.2] - 2026-07-30

- **Security:** nine `pip-audit` findings cleared (cryptography, mcp, pydantic-settings,
  python-multipart, starlette, all transitive via `mcp`); `mcp` 1.27.2 -> 1.29.0 (#68).
- **Every direct dependency now has an upper bound** (`>=X,<NEXT_MAJOR`), closing the gap that broke
  0.4.0 and 0.5.0 (#68).
- **A daily PyPI-install canary** (`pypi-canary.yml`) installs the published package in a clean
  environment, runs `--version` and the quickstart, and opens an issue on failure (#70, #71).
- `pip-audit` is a blocking CI check and a required status check (#70).

## [0.5.1] - 2026-07-30

- **Fixed a broken install:** `mcp>=1.3.0` with no ceiling resolved to `mcp` 2.0.0 on a fresh install, which
  renamed `McpError` and crashed `agentgauge` on import. `mcp` is now pinned `<2.0.0` (#67).
  0.4.0 and 0.5.0 are affected; install 0.5.1 or later. Both were later **yanked** on PyPI with the
  reason "ImportError with mcp>=2 (uncapped dependency); use 0.5.1 or later" (verified against the PyPI
  JSON API on 2026-10-11): the files are unmodified (PyPI files are immutable) but hidden from the web
  listing and from default `pip` resolution. Git history does not record who yanked them or when.
- This is the first release whose notes describe the 0.5.0 features: six model adapters (`ollama`,
  `anthropic`, `openai_compatible`, `bedrock`, `vertex`, `custom_endpoint`) behind one config-driven
  interface (`--provider-config`), 100% replay determinism on all six (20/20 replays each), and per-run
  cost and timing accounting in `diff`/`eval` output.

## [0.5.0] - 2026-07-30 (superseded by 0.5.1; do not install)

- **Added** the model-adapter abstraction (shipped) and failure attribution (`agentgauge attribute`,
  gated `--experimental`, off by default) (#66); a machine-readable metrics manifest (#65).
- **Broken on a fresh install**: see 0.5.1.

## [0.4.0] - 2026-07-25 (first tagged release; broken on a fresh install, see 0.5.1)

- A statistical regression harness for MCP tool-description changes (`agentgauge diff` / `eval`) and a
  deterministic defect linter (`agentgauge lint`), replacing v1's LLM-judged eight-axis quality score
  after a predictive-validity study found that score does not predict task success.
- Headline measurements from the release notes (provenance in `reports/capability_statement.md` and
  `reports/v2_product_readiness.md` at the tag): minimum detectable regression 5.37 percentage points at
  80% power on the 253-task corpus; lint false-alarm rate 4.22% over 521 tools; replay determinism 100%
  (50/50 runs).
