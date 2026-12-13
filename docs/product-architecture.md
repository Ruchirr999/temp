# ADR-02: Product backend, state and API architecture

**Status:** Proposed, accompanying [audit](architecture-audit.md) and [AI gateway](provider-architecture.md). Modular monolith first; maintain the web UI. Introduce boundaries while keeping local-first compatibility. Avoid microservices, desktop rewrite and distributed databases until evidence demands them.

## Target

```mermaid
flowchart TD
    UI["Web client / future desktop shell"] --> API["Typed API + auth"]
    API --> AS["Application services"]
    AS --> DB["Repository + event journal"]
    AS --> JOB["Durable job queue"]
    JOB --> W["Worker + shared pipeline"]
    W --> GW["Provider-neutral AI gateway"]
    W --> DB
    DB --> PUB["Publication / sync outbox"]
    PUB --> ASSET["Private artifact storage"]
```

Services: library/source intake, approved outlines, generation, board commands, tutoring/search, account/settings, publication and quota. Keep HTTP transport, filesystem/database, SDK and UI isolated from domain operations. Web modules: viewport/world transforms and input tool state machine; immutable application state/selection; board drawing/geometry; command queue+optimistic UI reconciliation; library and source import; model controls; tutor transport and rendering. Shared coordinate transform and explicit active tool, pointer capture and pan/zoom tests. Undo/redo is a service operation, not client-side ad hoc restoration. Don't change the look of UI while extracting boundaries.

## Canonical pipeline

```mermaid
flowchart TD
    I["Register source + immutable revision"] --> X["Extract evidence + modality coverage"]
    X --> O["Outline + approval"]
    O --> P["Plan + author"]
    P --> M["Merge / order / reconcile"]
    M --> V["Audit + relevance + math / diagram"]
    V --> D{"Quality gates satisfied?"}
    D -- No, bounded recovery --> P
    D -- No, budget exhausted --> R["Draft needs review"]
    D -- Yes --> H["Draft ready for human review"]
    R --> U["Atomic version publication"]
    H --> U
```

Input-specific adapters produce **one** evidence contract; planning/authoring/audit/relevance/rendering share stages for all source types. Approved outline optional for one lecture, explicit for imports. Preserve original source revisions/authorization, overlap and time mappings. Multi-source conflicts remain explicit; do not flatten source types to generic time spans. Audit against actual available modality; distinguish original vs extract audit. Recovery changes only targeted sections, recomputes dependent gates, preserves edits. A failure in one section must not lose other checkpoints. Render as typed elements, not model HTML. Source coverage fraction is not source completeness; benchmark against human-labeled concepts, formulas, derivation steps, examples and diagram relationships. Verify source support and pedagogical relevance and preserve review flags.

## Domain and persistence

Use stable UUIDs for workspace, notebook, chapter, board, source and block independent of labels and model. An existing run is a generation/version, not notebook identity. Start SQLite repository for local app; when ready for multi-user, Postgres (existing Supabase integration can evolve) and private object storage. Keep typed JSON for flexible content/geometry and relational keys for authority, indexing, consistency. Don't store all user state as one giant snapshot.

| Entity | Principal fields / constraints |
|---|---|
| Workspace, membership | user/tenant, role; owner or explicitly authorized membership; all children scoped |
| Notebook, chapter, board | stable IDs, parent, title, order; board head version; rename/move doesn't change identity |
| Source, source_revision | kind, owner, original locator, content hash, access/permission metadata, extraction status, versioned artifact refs. Immutable revision. |
| SourceSpan/Evidence | evidence ID, source revision, anchor kind: timed interval / page+bbox / paragraph offsets / image region; modality, method, uncertainty, claim; unknown location explicit, no fabricated coordinates |
| Outline revision | immutable approved unit memberships, exclusions and review; version; identity independent of label |
| Generation, stage, attempt | generation ID, approved source/outline revision, semantic stage key, dependencies, input hash, artifact hash, status, producer, cost/usage, timestamps; immutable successful result |
| Block, block_revision | stable identity with source lineage, generation baseline, immutable revision UUID/parent, monotonic sequence, author/provenance, content hash, source associations and confidence |
| Board object, command | type (block placement, personal card, stroke, connector), geometry/style, unique within board, head version, command UUID, actor, expected revision, result; tombstones and compaction |
| Job, lease, outbox | durable status, job idempotency key, generation link, attempt, lease owner/expiry, next retry, cancel; publication event and retry state |
| Thread, message, quiz/session | explicit scope, message provenance, active quiz state, recall/feedback, optional history retention |
| Artifact, quota reservation | owner, checksum/MIME/size, private object key, lifecycle; provider/project/tenant reservation and attempt IDs with actual usage |

## Preventing data loss and incorrect board logic

Store a generated **immutable baseline** plus user changes (content revisions, annotations, placements, hide/delete tombstones). New generation creates distinct baseline. Match by stable lineage/source evidence, not title; reconcile exact IDs and dependencies. Three-way comparison: previous generated baseline, user revision, new generated baseline. Adopt new untouched fields/blocks; keep user edits; competing modifications produce explicit conflict panel and require user choice; ambiguous matching never deletes user data. Keep source evidence immutable and citation verification tied to revision. Personal/copied notes must not imply independent source verification; edited copy associations become unverified until checked.

Every mutation reads snapshot plus expected version together. Compare-and-swap using that specific expected version, not version re-read just before writing. Local transactional journal and cloud state synchronizer share version contract. Stale client gets conflict with current head; never silently overwrite. Undo/redo appends inverse/new revision with unique ID; monotonic sequence even if restored content equals earlier state. AI preview is only a proposal with target revision ID+hash; apply rejects if target or referenced prerequisites changed. Geometry edits do not change content hash. Connector operations identify a single connector (or explicit bulk action); endpoints must exist and deletion/hide semantics defined. Stroke IDs unique; command UUID duplicate with same payload returns prior result, different payload conflicts. Unknown targets reject; clearly defined non-mutating no-op doesn't create history. Group move/erase atomic. Bound input coordinates/points/counts, snapshots and undo journal; compact only after safe export and retention policy. These invariants are server-side even when frontend optimistic.

Cloud sync uses expected base version + durable publication queue; never commits from a GET. Conflict resolution is explicit, local pending changes remain accessible. Store complete generated artifacts separately from edited state; don't restore cloud snapshot into generated baseline. Two-device interleavings, stale proposal ABA, local crash and resume-after-edit must be tested.

## Durable jobs and orthogonal statuses

```mermaid
stateDiagram-v2
    [*] --> queued
    queued --> running
    running --> waiting_quota
    waiting_quota --> queued
    running --> succeeded
    running --> failed
    running --> cancel_requested
    waiting_quota --> cancelled
    queued --> cancelled
    cancel_requested --> cancelled
    running --> queued: expired lease
    failed --> queued: explicit resume
    cancelled --> queued: explicit resume
```

Worker claims lease transactionally; heartbeat, expiry, bounded retry/backoff and per-tenant fair concurrency across import, generation and assistant operations. Idempotency keys deduplicate submissions; stage outputs commit once by generation/stage key and lease fencing so an old worker cannot overwrite a newer committed artifact. Provider invocation may be at-least-once with uncertain cost after a crash; never promise exactly-once charge. Cancellation stops new requests, checks before commit; retain verified checkpoints. Stop spend-cap jobs until approved, schedule quota reset; don't keep worker occupied waiting.

Independent fields:
- execution: queued/running/waiting_quota/cancel_requested/cancelled/succeeded/failed;
- quality: not_evaluated/partial/needs_review/draft_ready_for_human_review, with issue list;
- sync: local_only/pending/synced/conflict/failed.
Successful computation with review issues is not certified content; cloud outage is not generation failure. Pending quality/asset stages remain resumable even if a prior artifact was successfully published. GET status reads only. Worker publishes in transaction/outbox; sync worker retries independently. On restart jobs and stage histories still visible.

## API contracts

Use typed validation and an OpenAPI contract; choose framework during implementation, keep existing handlers as thin compatibility adapter until UI migrates. Consistent errors: code, message, request_id, retryable, retry_after, current_version when relevant. Reject unsupported/malformed model IDs at boundary. Authenticate and authorize each resource operation; mutating commands require idempotency key and expected version where relevant. No vendor-specific errors upstream.

| Existing surface | Proposed v1 |
|---|---|
| /api/runs (POST) and /api/import generation | POST /v1/jobs with task, workspace/chapter, approved source IDs, policy and idempotency key → 202 + job ID |
| /api/jobs/:id | GET /v1/jobs/{id}; GET /v1/jobs/{id}/events ordered replayable status events |
| resume via /api/runs | POST /v1/jobs/{id}/resume with allowed policy override; same generation/checkpoints; POST /v1/jobs/{id}/cancel |
| /api/import actions | POST /v1/sources; POST /v1/outlines; PATCH /v1/outlines/{id} expected revision; POST /v1/outlines/{id}/approve |
| /api/runs, /api/library, metadata PATCH | GET /v1/notebooks and chapters (pagination); PATCH /v1/chapters/{id} expected version |
| /api/board and manual block PATCH | POST /v1/boards/{id}/commands (command_id, expected_board_version, typed operation + IDs) |
| /api/edit | POST /v1/blocks/{id}/proposals; apply through board command with target revision ID/hash |
| /api/note-image | job with source revision + target board; validated proposal then explicit insert |
| /api/query | POST /v1/study/threads/{id}/messages with scope, intent ask/quiz/locate, selected IDs + revisions; ordered typed events |
| Gemini model config/quota | GET /v1/ai/models and /v1/ai/quota; tenant-authorized capabilities, limits, availability, policy; PATCH settings |
| diagram files | GET /v1/artifacts/{id} with owner validation or short-lived private link |

Example job submission: `{"task":"generate_chapter","chapter_id":"…","outline_revision":"…","policy":{"mode":"auto","allow_cross_provider":false},"idempotency_key":"…"}`. Response `{"job_id":"…","generation_id":"…","execution":"queued","quality":"not_evaluated","sync":"local_only"}`. Same key + same payload returns same job; different payload gives conflict. Invalid scope/input is 422; stale version 409; quota 429 with guidance; not found/unauthorized object must not disclose other workspace. SSE or NDJSON keep sequence and terminal error/final; client reconnect deduplicates. No silent text lookup for tutoring failure.

## Tutor and search

Scope enum selection, area, chapter, notebook, explicit sources; resolve and authorize before indexing/retrieving. Stale selection, empty area or removed block returns explicit empty/refresh; never expand scope silently. Search exact text/formulas and FTS metadata, then rank within scope and budget tokens by model profile. Embeddings are optional later, with versioned index and same privacy boundary. Attachments are source revisions, not raw logs. Citation references include exact block revision and source span, with imported page/paragraph support; invalid refs rejected/marked supplementary. Study thread tracks ongoing quizzes (one question, response, feedback, next), stores only allowed content, history retention and clear/delete. Source/user text untrusted, cannot override system instructions. User-edited and supplemental claims distinctly labeled. Evaluate recall, relevance, fidelity, citation correctness and quiz progression.

## Hosted beta prerequisites

Accounts alone do not make architecture ready. Enforce tenant ownership at API and repository/RLS and private artifact access, including worker and outbox paths. Restrict upload type/size, sandbox untrusted parsing, safe URL retrieval (preserve existing DNS pinning/no private address guard; review all redirects and any new fetch adapters), sanitize rendered Markdown/SVG, validate schemas. Server-side credential vault, no secrets in logs/client; least privilege, revocation and retention/deletion controls. Budget/queue/upload limits and abuse controls per tenant and project. Tests for cross-tenant IDs, signed asset expiry, stale tokens, unauthorized source access, prompt injection, concurrency, invalid input, quota and deletion. Based on [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/); not a claim of present public exploitation.

## Incremental rollout

- PR 1: Fix snapshot CAS, revision identity/undo, scoped query and stroke invariants with offline regressions. Narrow identity migrations preserving legacy revisions, backup existing files.
- PR 2: AI gateway + fixture adapter + Gemini compatibility; migrate all AI callers, preserve current model profiles and checkpoint semantics. No external API calls required.
- PR 3: Shared authoring pipeline and canonical source adapters with legacy source conversion, quality gates, benchmark frozen source fixtures, import/lecture parity.
- PR 4: Repository interface, local SQLite durable jobs/stages, worker lease/outbox and board journal. Shadow-read compare legacy data, backup/export; idempotent migration with checksummed artifact mapping. Rollback by restoring backup/legacy read-only mode; never dual-write unsafely.
- PR 5: Typed API and UI transport/module extraction, Postgres/asset store adapter, proper auth/team namespace, synchronization/conflict handling. Private staging; test two devices, worker crash, offline, quotas, isolation and migrations.
- PR 6: Private student beta and approved paid/alternate model benchmark. Measure stage completion rate, restart recovery, latency, hallucination/coverage/prose, source citations, cost per completed study-ready chapter, user task success and retention. Delay native packaging until browser workflow validated; a future shell must use the same API and domain model.

Each PR should be independently deployable or behind a disabled flag, with old data readable, unit + contract + integration regressions, explicit rollback and no unapproved API spend. The existing Phase 1 human acceptance benchmark remains a separate release gate; architecture documents are not evidence that it passed.
