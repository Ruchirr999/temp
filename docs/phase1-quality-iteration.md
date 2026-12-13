# Phase 1 — academic generation iteration 1

Tested on 13 December 2026 using the same 592-second [Vectors lecture](https://www.youtube.com/watch?v=fNk_zzaMoSs) as the first baseline.

## Implementation

- Preserve detailed initial evidence, then independently inspect each original clip for missing observations; append unique additions without overwriting the initial extraction. Provider repetitions, colliding IDs and unresolved topic/timestamp references are handled explicitly.
- Separate source-grounded block structure from a checkpointed authoring pass. The author returns prose by block/element identity only. Invalid/missing entries receive one targeted repair; unresolved entries remain pending and visible.
- Ensure source equations, examples, derivations and visual observations have matching dedicated content elements. Copy known formula notation from the extracted source. A missing diagram spec is constructed from supported visual evidence only and marked for visual review.
- Group equivalent titles in neighboring source clips without removing unique elements, evidence or dependencies. Exact duplicate elements may share source references.
- Use typed audit categories and recover substantive omissions even when an AI labels them warnings. Combine repeated recovery requests for the same time window.
- Require authored prose and dedicated source equations/visual elements in the structural quality report. Pending author/diagram stages are resumable even when a readable draft was exported.
- Improve diagram instructions to avoid misleading degenerate geometry and explicitly label illustrative layouts. Record whether specified diagram elements have associated scene primitives. Renderer-version fingerprints invalidate only the diagram stage.

## Same-lecture comparison

| Metric | Original | Iteration 1 |
|---|---:|---:|
| Extracted observations | 6 | 16 |
| Note blocks | 4 | 4 |
| Authored elements | 0/7 | 10/10 |
| Dedicated formulas | 0 | 1 |
| Generated diagrams | 0 | 1 |
| Missing timestamp anchors | 2 | 2 |
| Provider requests, including retries | 11 | 20 |
| Total provider tokens | 165,760 | 313,682 |
| Cumulative wall time | 117.826 s | 215.018 s |
| Final status | needs_review | needs_review |

The first improved attempt failed at a coverage pass because Gemini repeated existing topic IDs. The second attempt recovered using the completed checkpoints and a source-preserving merge. A third resume regenerated **only the diagram** after its renderer instructions changed; the other thirteen stages were cache hits. The run used Gemini 3.5 Flash-Lite after automatic failover. The final diagram uses distinct head-to-tail arrows and a resultant, marks its geometry as illustrative, and maps both source specification elements. 23 extracted math expressions passed rendering syntax checks; mathematical fidelity still needs human review.

## Remaining quality gaps

Compared against the same prewritten outline based on the [official lesson adaptation](https://www.3blue1brown.com/lessons/vectors/), four of the eleven composite requirements are fully covered, six partially covered, and one missing. This is an **AI-assisted preliminary source-text review**, not the formal human acceptance metric.

- Improved: componentwise worked addition, scalar multiplication examples, actual explanatory prose and a vector construction.
- Still missing: the 3D coordinate-system explanation (a regression versus the baseline), the ordered-feature house example, some coordinate-direction details and the final evaluated addition result (only the intermediate arithmetic is shown).
- Timing: two source observations still have unresolved anchors.
- The automated audit reported no remaining issues despite the documented omissions. Its output cannot substitute for independent source evaluation.
- Higher input-token cost is the tradeoff of an additional independent clip review; a shorter-window or stronger-verifier experiment is the next controlled comparison, not an unmeasured default change.

The full Phase 1 gate is still in progress, one real benchmark case completed and zero human-signed reviews. Do not start Phase 2 yet. Next compare a shorter clip length, improve coverage of numerical examples and 3D visuals, and check the original video timestamps before scoring the full cohort.

Local output files (not committed): development workspace `runs/phase1-benchmark-quality-v1/vectors/blocks.md`, `result.json`, `academic-quality.json`, `manifest.json`, `math-validation.json`, and the generated SVG under `diagrams/`.
