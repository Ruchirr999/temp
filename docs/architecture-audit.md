# Architecture audit — Lecture Whiteboard

**Baseline:** ChatGPT branch, commit `53a0a04` (2026-12-13). **Scope:** source ingestion, AI integration, generation and resume, persistence, board commands, tutoring, API and deployment boundaries. This is an audit and proposed design, not a claim that the defects have been fixed. No live API usage, real notebooks, or remote accounts were needed.

## Executive decision

Keep the current web client and Python backend. Extract a provider-neutral AI gateway and unify the two generation paths; repair state/version invariants before hosting a multi-user beta. Do not rewrite in Swift, introduce microservices, or buy higher-priced models to compensate for structural problems. The first alternate provider should prove the contract, not dictate it.

Related designs: [Provider architecture](provider-architecture.md) · [Product architecture](product-architecture.md).

## What is working and worth preserving

- Typed evidence, plan and revision contracts; explicit uncertainty and source attribution.
- Atomic checkpoint files, bounded parallel segments, per-run process locking, validation and corrupt-cache handling. Resume already preserves successful stages when switching Gemini models.
- Academic coverage checks, independent source audit, bounded recovery, relevance validation and math/diagram rendering. They help but do not prove truth or original-source completeness.
- Project-level quota reservations, request budgets, cooldown and routing policies, including the owner's preferred Lite models for routine requests.
- Notebook mutation lock, version-checked board commands, local account isolation, optional Supabase ownership policies; guarded public website fetch, bounded archive extraction and SVG validation.
- Offline demos and injectable factories in parts of the pipeline. These are valuable seams to extend.

## Finding register

P0 = correct before external beta (data loss, privacy or unrecoverable state); P1 = product reliability/quality or architectural prerequisite; P2 = scale/maintainability. **Reproduced** = an offline diagnostic observed the behavior. **Code** = direct structural observation. **Risk** = reachable design risk requiring dedicated regression/integration test; not a claim of an incident.

| ID / priority | Finding and evidence | Effect | Proposed solution / acceptance |
|---|---|---|---|
| A01 P1 · Code | `provider.Gemini.generate` mixes Google SDK parts/config, structured JSON, streaming, repair, routing, rate reservations, raw output and usage. `model_catalog` routes using schema names and raw path prefixes; `quota` uses Gemini limits/reset semantics. | Switching vendor requires modifying application logic. New provider may be handed unsupported media or billed unexpectedly. | Provider-neutral gateway with explicit tasks, optional adapters, capabilities, provider/project quota profiles and bounded policy. Second fake adapter works with no Gemini SDK/key installed. |
| A02 P1 · Code | Direct Gemini construction in `segmented.run_segmented`, `imports.execute`, `server.answer_query`, image/edit endpoints and `diagrams.main`; key checks, errors, config, CLI and UI assume Gemini. | Changing main lecture generator alone leaves other features broken. | Inject one gateway at composition root into every AI operation. Contract tests exercise all paths, including no configuration. |
| A03 P1 · Reproduced | `imports.chapter` calls PLAN and audit only; PLAN explicitly requires null body_markdown for later authoring; import never calls author stage. Finalize marks warnings but sets execution complete. | Imported documents generate bare bullets even though video path authors explanations; repeated import returns same completed run. | Shared extraction-to-publication stage graph, imported coverage against extracts vs original clearly distinguished. No draft accepted for study with missing required authored prose. |
| A04 P0 · Reproduced | `accounts.restore` can change cloud-version.json after handler reads notebook and before `persist` reads expected version; restore uses different lock. | Stale mutation can pass server CAS and overwrite a more recent cloud snapshot. | CAS using version captured with the exact snapshot read; local/cloud repository transaction, conflict response and reconciliation. Deterministic interleaving must reject stale write. |
| A05 P0 · Reproduced | `board.change` undo replaces previous plan/records including revision integer and history; `server._manual_patch` and AI apply check revision integer. | ABA: old edit proposal can be applied to a different revision with reused number. | Immutable revision IDs, monotonic head sequence; undo creates a new revision referencing historical content, not reset history. Stale proposals fail even after undo/redo. |
| A06 P0 · Reproduced | `server._read_result` reads entire notebook.json overlay instead of result.json. Resume writes fresh result.json; old overlay wins. | New diagrams, authoring and quality fixes invisible after user edits; replacing overlay would destroy user edits. | Immutable generation versions plus user overlay commands, three-way merge with explicit conflicts and stable block identity. Test edit + resume and regenerate twice. |
| A07 P0 · Reproduced | `answer_query` resolves selected IDs then builds all-note context if selection is empty. Empty/invalid area also loses selected scope. Matching can include nonselected blocks even with valid selection. | Unselected notes can be sent to model and appear in locate results. | Resolve scope explicitly, reject stale/empty selection, enforce allowed source/revision set before retrieval and citation mapping. No fallback to notebook. |
| A08 P1 · Reproduced | `JobManager._jobs` in-memory; new manager loses job ID. Daemon subprocess/thread; separate import worker/status machinery. | Refresh/restart cannot reliably recover running job and progress. | Durable jobs/attempts with heartbeat, lease, cancel, shared scheduler and checkpoint recovery. Kill/restart worker tests. |
| A09 P0 · Code/risk | GET job status in `server.py` performs cloud persist after completion only when cloud-version file missing. Cloud restoration also occurs in GET library flow. | No poll means publication may not happen; resumed generation may not publish; local success confused with sync failure. | Transactional publication/outbox separate from GET; expose execution, quality and sync independently. Simulate lost poll and offline cloud. |
| A10 P1 · Reproduced | `board.change('ink')` permits duplicate stroke IDs; layout unknown target silently succeeds. Erase and moving unknown stroke IDs lack consistent existence checks. | Duplicate/phantom ink; success without mutation; undo of no-op. | Unified typed commands with command ID, strict identities/geometry, explicit no-op/conflict rules; atomic selection/connector ops. |
| A11 P1 · Code | Evidence spans are lecture-time only; imported source citations carried by source config, `sources.Unit` extracts, and draft references. | Video/PDF/image/paragraph sources cannot share precise citation rules; unknown timing can be mistaken for verified. | Source revision, typed source span, modality, extraction method, status and uncertainty. Every cited claim resolves to exact revision and span. |
| A12 P1 · Code | Import run identifier hashes book/title/source units/model/PLAN; legacy metadata uses names. Normal resume only supports v2 lecture pipeline, not import-1. | A rename/model change can change identity; job retry is coupled to display labels. | Stable UUIDs for notebook/chapter/source; immutable approved outline + generation ID and explicit resume policy. Rename does not regenerate. |
| A13 P1 · Code | Stage fingerprint includes version, schema and supplied inputs, but provider-global system instruction or output-affecting adapter/policy versions aren't explicit. | Changed semantics can reuse stale checkpoint unintentionally. | Hash semantic inputs + versioned stage/template/source contract; distinguish operational producer switch from intentional recomputation. |
| A14 P1 · Code | Tutor retrieval ranks keywords, uses coarse 24-block cap and spread; citation links depend on earliest time of block; imported citation context is special case; session history is client-side. | Poor contextual/quiz quality, token overflow, imprecise refs, history lost. | Scope-checked token-aware retrieval and claim-to-evidence citations, persisted opt-in study threads, quiz state. Deterministic search before embeddings. |
| A15 P1 · Code/risk | Copy of source card keeps evidence IDs; write personal card changes body without re-evaluating attribution. Generated vs personal note data differ. | Edited content may look source-backed when evidence no longer supports it. | Separate provenance from citation verification, per-revision claim associations and explicit supplementary/user-authored coloring. |
| A16 P0 · Code/risk | Local bind/host guard and optional account auth are not a hosted API boundary. Shared provider credentials, no per-user spend/queue ceilings, giant JSON snapshots/history. | An internet-facing deployment would need stronger tenant, usage and upload controls. | Auth middleware, owner checks for every resource, per-tenant rate/cost budgets, private assets, retention, negative isolation tests. Keep local-only until passed. |
| A17 P1 · Code | `server.py` (~1,092 lines) mixes HTTP, account sync, AI calls, filesystem state and subprocess; `web/index.html` (~2,959 lines) contains UI, canvas, dialogs and networking. Endpoint validation/error shape inconsistent. | Small UI/backend changes regress other paths; multiple places change versions. | Modular monolith, service/repository boundary, typed /v1 HTTP contracts and frontend controller modules, compatibility handlers. |
| A18 P2 · Risk | Entire snapshots including undo history copied/written/synced; listing notebooks scans files and can restore cloud. No durable search index or normalized library. | Large boards, many chapters and many devices become slow/conflict-prone. | Event/revision persistence with compacted snapshots, paginated metadata index, content-addressed assets, metrics-driven scaling. |

## Reproduce

From the reviewed checkout with existing Python test dependencies and math renderer installed:

```sh
PYTHONPATH=. python tests/architecture_audit_probes.py
```

Observed 8/8 defects: undo revision reuse; duplicate stroke identity; unknown layout target accepted; edited overlay hides regenerated asset; stale selection sends unselected context; job identity lost on manager restart; import completes without authored prose; stale cloud write overwrites newer version. The diagnostic reports observations, not product test passes; it uses temporary data, fake inference and fake CAS REST. Convert each probe into a positive regression assertion as its fix lands. The cloud interleaving is controlled, not a live Supabase test. The restart probe tests manager reconstruction, not process-kill recovery.

## Release gates and sequence

1. **State safety:** A04–A07, A10. Fix narrow invariants and add tests before further feature development. Preserve existing notebooks; no destructive migration.
2. **Provider boundary:** A01–A02, A13. New gateway, Gemini adapter, offline second adapter, routing compatibility. Run current tests and fixture corpus with no vendor credentials.
3. **Source + pipeline correctness:** A03, A11–A12, A14–A15. Unify imported/lecture authoring, typed provenance, scope, quiz and recovery. Validate short/long lectures, PDFs/images and mixed sources with human-labeled evidence. Keep Phase 1 human benchmark gate separate.
4. **Durable services + API:** A08–A09, A16–A18. Local repository and worker first, migrate existing files with backup/export, add versioned HTTP contracts and cloud adapter. No public beta until auth/isolation, spending and failure tests pass.
5. **Small private web beta:** compare models on same frozen evidence/jobs, measure learning value and cost; test real alternate model only with owner's approval and configured budget. Native app later when real users demand desktop-specific behavior.

This audit is not a penetration test or full live service assessment. Security design follows a minimum checklist aligned with [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/); verify against implementation before public release.
