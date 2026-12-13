# Phase 1 — Academic intelligence and reliable generation

**Status: in progress.** P1.0 automatic switching has passed offline tests and a live quota failure. P1.1 has one real case completed; see [first live baseline](phase1-baseline.md). An enhanced pipeline has now passed offline regression tests and one real same-lecture comparison; see [quality iteration 1](phase1-quality-iteration.md). Academic-quality acceptance remains open. This plan builds on the original [Phase 1 engineering contract](phase1.md) and the existing whiteboard. The product objective is to turn a lecture or course source into accurate, complete, relevant notes that a student can actually study from. We will not add major new UI features before validating that core value.

## Execution roadmap

| Milestone | Work | Completion evidence |
|---|---|---|
| P1.0 Reliability | Bounded retry and automatic model switching, per-model cooldown, correct provenance, checkpoint reuse, clear errors. | Offline tests and injected failures pass; no authentication/safety bypass or automatic paid-model escalation. |
| P1.1 Baseline | Run one short lecture, one full university lecture and one equation/diagram-heavy lecture before changing prompts. Independently create reference outlines and score the generated notes. | Baseline report with source quality, run duration, requests, tokens, models and actual quota/cost. |
| P1.2 Relevance and completeness | Identify filler, repetitions, non-teaching anecdotes and duplicate blocks. Retain meaningful intuition, assumptions, derivation steps and worked problems. Improve planning and relevance prompts and deterministic checks only where baseline failures justify them. | Compare against unchanged reference outlines; fewer irrelevant blocks without loss of teaching points. |
| P1.3 Mathematical fidelity | Review signs, units, variables, domains, hypotheses, proof steps, and equations against the source. Distinguish KaTeX syntax checks from correctness. Improve extraction and source checks; never silently invent missing content. | At least 95% sampled equation accuracy and concept recall. |
| P1.4 Diagrams and pedagogy | Improve reconstruction of circuits, graphs and visual explanations; preserve labels, direction, topology and axes. Organise blocks by prerequisite and conceptual order; offer concise/detailed depth only after baseline validation. | At least 90% sampled diagram accuracy; every reviewed successful lecture pedagogy at least 4/5. |
| P1.5 Full benchmark and sign-off | Execute the ten candidates in `benchmarks/lectures.json` incrementally. Rerun failures or cases affected by changes. Record independent review results against the exact output hash. Validate interrupted-run recovery, latency and cost. | Gate passes, documented below. **Remind Ruchirr to start Phase 2 (interactive academic blocks).** |

Suggested order: short vectors/neural lecture → calculus/linear algebra → full MIT circuits and geometry lectures → Hindi and chemistry/worked examples. Verify actual video access and duration at run time; replace an inaccessible candidate only explicitly, before scoring, with a documented equivalent. Preserve the full university lecture cases. Never treat a demo or synthetic fixture as a live result.

## How to execute

Use the local checkout with a Gemini key from a billing-disabled project. Avoid a large batch until quota consumption and cost are understood. Model switching uses only configured catalog candidates when the selected preferred model is itself in the catalog; free-tier availability depends on project eligibility. A billing-enabled project may incur charges. No API keys or raw user lecture data belong in Git.

```sh
# From the repo, using the installed virtual environment's Python.
python -m pytest -q
node --test tests/test_canvas_camera.cjs
python -m lecture_planner.benchmark
python -m lecture_planner.benchmark --execute --case vectors --workers 1
# Add other cases one at a time; results accumulate in runs/benchmark/benchmark-report.json.
python -m lecture_planner.benchmark --execute --case circuits-1 --workers 1
```

Before every major prompt change, preserve the prior run/report for A/B comparison. Use a fresh output folder for changed prompts so validated checkpoints cannot conceal regressions. Compare the same source against the same independently authored outlines. Do not count two executions of one case as two lectures. A failed run can resume with its validated checkpoints; only failed or invalid stages should be retried.

## Human review rubric and acceptance gate

Prepare human reference outlines **before reading AI notes**. Record required definitions, equations, derivation steps and examples; sample citations at the beginning, middle and end. For each successful run, review every substantive block for relevance and hallucinations, sample equations and diagrams against the source, and score clarity from 1 to 5. Save the outline locally and reference it in the review. Compare equations, not just mathematical formatting.

| Acceptance criterion | Target |
|---|---|
| Real lecture completion | >=9/10, including circuits-1, circuits-2 and linear-equations |
| Extracted evidence accounting | 100% covered or explicitly excluded; no unexplained blocking audit issues or pending diagrams |
| Required teaching point recall | >=95% |
| Equation accuracy | >=95% |
| Sampled source timestamps | >=95% within 15 seconds |
| Relevant note blocks | >=90% |
| Diagram topology/labels | >=90% |
| Pedagogy | >=4/5 per reviewed completed lecture |
| Serious hallucinations and silent content loss | zero |
| Operations | Verified resume, latency and token/request counts, reviewed quota/cost and no unapproved billing |

Use `benchmarks/human-review-template.json` as a template for `runs/benchmark/human-reviews.json`. Populate each case from independently evaluated evidence and its `result_hash` in the benchmark report. Scores are counts, not estimates. Equation/diagram samples may be zero only with an explicit not-applicable reason; all other measures require a non-zero sample. The combined cohort must include actual equations and diagrams.

```sh
python -m lecture_planner.phase1_gate
# After independent reviews are complete, publish the summary only:
python -m lecture_planner.phase1_gate --publish-status
git add benchmarks/phase1-status.json
git commit -m "Record Phase 1 academic acceptance results"
git push origin ChatGPT
```

A passing gate writes `status: passed` to the status file. A reminder can safely watch that marker. Do not set it manually on offline test success or on a partial benchmark. Phase 2 is not started automatically.

## Next phase after the gate

Phase 2: specialised interactive academic blocks (definitions, proofs, equations, graphs, circuits and worked problems). Begin with one interactive derivation and one manipulable graph, then expand only once the base note content is trustworthy.
