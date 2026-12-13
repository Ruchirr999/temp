# Phase 1 — first live baseline (13 December 2026)

## Run facts

- Source: [Vectors, what even are they?](https://www.youtube.com/watch?v=fNk_zzaMoSs), 3Blue1Brown; 592 seconds.
- Preferred model: Gemini 3 Flash Preview. Actual producer: Gemini 3.5 Flash-Lite. Preferred model received 429; automatic switching completed media assessment and later stages on the alternate. A subsequent 503 was recovered by the bounded retry.
- Successful completion with status `needs_review`, not an acceptance pass.
- 9 completed stages, 11 provider requests (9 responses), 161,374 prompt tokens and 4,386 output tokens; manifest wall time 117.826 seconds. Actual billing was not independently verified.
- 6 evidence items, all structurally accounted for; 4 blocks, 7 content elements, 0 diagrams, two evidence items missing timestamps, 10 review warnings and no blocking audit issues.
- An initial client initialisation failure from an unavailable SOCKS transport dependency made no provider calls. Added the missing pinned dependency and resumed the same run.

## Preliminary academic review

Reference outline prepared before opening the generated notes using the author's [official text adaptation](https://www.3blue1brown.com/lessons/vectors/). This is an independent source-text comparison, **not** a complete video or human acceptance review.

| Area | Observation |
|---|---|
| Core concepts | Three perspectives, 2D/3D representations and geometric addition appear. Magnitude/direction and scaling appear at a high level. |
| Specifics and worked examples | Missing numerical feature example, componentwise addition formula, example sum and componentwise scalar multiplication. Signed coordinate meaning not well explained. |
| Authoring | All seven elements have null body Markdown; only short key points are available for reading. |
| Equations | Zero dedicated LaTeX formulas; the single equation-typed element lacks LaTeX. |
| Visuals | Zero diagrams despite a visual lecture. |
| Repetition | Two blocks share the title “Vector Addition and Scalar Multiplication,” and geometric addition repeats across windows. |
| Source timing | Two missing timestamp anchors and unresolved clip-relative timestamp warnings; actual video alignment not yet verified. |

Under the eleven-item preliminary outline, three requirements are fully covered, six partially covered and two missing (full coverage is deliberately applied to each composite requirement). This is **not** the gate's formal concept-recall score. The author-text baseline cannot validate exact video timing or visual fidelity, and no independent human reviewer has signed off.

## Next engineering actions

1. Repair sparse extraction: require finer-grained, source-tied evidence for every worked example and formula, rather than six broad observations.
2. Validate authored prose, required equation LaTeX and visual specifications as acceptance conditions, with bounded targeted repair and visibly unresolved warnings when repair fails.
3. Reconcile overlapping segment blocks by content while preserving unique evidence and timestamps. Never delete distinct academic material just to reduce count.
4. Treat omitted important examples, equations and visuals as actionable audit recovery targets, rather than stopping after a warning.
5. Repeat this same baseline on a fresh output folder after those changes, using the same reference outline, then run the remaining cohort only after review of quality and quota usage.

The full acceptance gate remains **in progress**: one of ten real lectures completed; zero independently human-reviewed. Phase 2 should wait.

Local benchmark artifacts (not committed): `runs/phase1-benchmark/vectors/result.json`, `manifest.json`, `blocks.md`, and `reference-outline.md` under the development workspace.
