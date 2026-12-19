# Paper 2 (superseded, removed from main)

This directory held Draft 2, a methods paper on power analysis, measurement-artifact screening and
a falsification record for tool-description evaluation (`main.tex`, `main.pdf`, `SUBMISSION.md`,
`provenance.md`, `gaps.md`, `refs.bib`, `figures/`). It was not peer-reviewed and no arXiv version
exists.

**Superseded.** It was removed from `main` on 2026-12-18. A 2026-10 audit found claims in it that
are false or unsupported, and the text was never corrected in place. Examples: the pooled
`type_enum_contradiction` effect range and its confidence-interval claim, the
`required_references_missing_property` "clean null in all three models", the variance numbers
(re-measured with a distinct seed per trial), and the omitted strategy inversion. Do not cite it.

Last commit on `main` that contained it: `82c09e07925788ea7badd33575ef1a2da25e43ed`.
Read it there: https://github.com/gaurav-gandhi-2411/agentgauge/tree/82c09e07925788ea7badd33575ef1a2da25e43ed/docs/paper2

The audit's itemised list of false or unsupported claims, and the "Bibliography verification
protocol" that `scripts/check_bib_verified.py` refers to, are in that commit's
`docs/paper2/README.md`. Current, re-verified results live in the root [README](../../README.md),
`reports/` (e.g. `reports/v0_5_mde_discrepancy.md`), and `evals/fixtures/` (e.g.
`evals/fixtures/recalibration_seedfix/`, `evals/fixtures/type_enum_contradiction_clustered.json`).
