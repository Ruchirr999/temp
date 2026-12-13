# Architecture stabilization — implementation checkpoint

This update implements the first local-first migration from the architecture audit.
It is **not** an internet-facing production deployment. The existing web UI, saved
v2 notes, Gemini default/rate-limit behavior and prior validated stages remain
supported. No live inference, paid test, deployment, or Supabase migration was performed.

## Implemented and exercised offline

| Audit finding | Implementation |
|---|---|
| A01/A02 | All domain AI call sites use `lecture_planner.ai.create_client`. Lazy Gemini adapter; optional text-only Chat Completions-compatible adapter, trusted adapter registry, capability checks, canonical schema validation, separate provider credentials and quota reservation. |
| A03 | Imports now run dedicated authorship with the same academic author prompt, bounded repair, completeness and quality checks; pending stages remain retryable. |
| A04 | Cloud CAS uses the exact version observed before mutation. Restore takes the same notebook lock, remote conflict returns 409; cloud restore is explicit POST, not library GET. |
| A05/A10 | Undo/redo content revisions remain monotonic, duplicate stroke IDs and unknown targets rejected, bounded board command deduplication, single-connector deletion operation. |
| A06 | Immutable generated snapshots archived by hash. Compatible regenerated content/assets reconciled without overwriting user edits; ambiguous/source/structural changes marked review conflict; latest generation has read-only preview API. Undo history archived on next save before compatible generation refresh. |
| A07/A14/A15 | Stale selection and empty area rejected before inference, retrieval scoped before ranking, context bounded with explicit large-selection error; citation anchor/read model and revision metadata; edited personal copies no longer claim original evidence. |
| A08/A09 | SQLite job journal, shared local worker admission lock for generation/imports, persisted status and idempotency, restart reconciliation, cancellation of tracked subprocess, worker-triggered cloud publication with explicit retry endpoint and independent sync/quality fields. |
| A11/A12/A13 | Common anchor read model for video/imports (reported/unresolved locations distinguished); stable new import generation IDs independent of model and display names; legacy exact checkpoint compatibility; semantic stage/system hash and producer history. |
| A17 | Initial typed /v1 job, resume and board command surfaces with OpenAPI, error codes; existing /api endpoints unchanged for compatibility. AI, job store, provenance and reconciliation logic separated into modules. |

## Configure another provider

Default installation remains `pip install -r requirements.txt`. For an
alternate-provider-only runtime, `pip install -r requirements-core.txt`
plus the existing math renderer. Gemini support is optional via
`requirements-gemini.txt`. The alternate adapter uses a server-configured
Chat Completions-compatible endpoint (HTTPS or intentional local loopback),
not a browser-supplied URL. Output validated locally; it does not assume
native structured-output support or stream support.

Example for a **locally available, tested** text model (replace model and
endpoint with your own):

```dotenv
AI_COMPAT_URL=http://127.0.0.1:11434/v1
AI_COMPAT_MODELS=local-model
AI_COMPAT_MAX_REQUESTS_PER_DAY=20
AI_COMPAT_MAX_INPUT_CHARS=30000
AI_COMPAT_MAX_OUTPUT_TOKENS=4096
AI_MODEL=compatible/local-model
```

The configured model appears in the model dropdown. It accepts text-only
tasks, including imported text, tutoring and editing. Unsupported media
requests fail closed: select a compatible video/vision provider or supply
authorized text extracts; no silent visual omission. To explicitly opt in
to mixed provider routing while retaining Gemini native extraction:

```dotenv
AI_MODEL=auto
AI_TASK_MODELS={"author":"compatible/local-model","tutor":"compatible/local-model"}
```

The routing mapping is server-side consent to send those task inputs to
the configured provider; no automatic cross-provider failover. Existing
Gemini auto routing remains unchanged for unmapped tasks. The compatible
adapter's local daily request cap and input/output caps are not a guarantee
of monetary cost. Keep provider-side billing limits and use a local or free
endpoint for development. No real provider was contacted in tests.

## Test and migration

```sh
python -m pytest -q
node --test tests/test_canvas_camera.cjs
PYTHONPATH=. python tests/architecture_audit_probes.py
```

The last command now runs the positive architecture regression suite. The
pre-fix diagnostic is preserved at git commit d9f8ba2. Existing run folders
are not rewritten wholesale; new generation archives/job journals are created
as needed, and old validated checkpoints are adopted after checksum/schema
validation. Existing legacy imports with an exact matching original generation
fingerprint can be resumed and authored; new import identity is stable across
model changes. Keep backups of real run directories before upgrading.

## Remaining production architecture (explicit scope)

- Full canonical immutable source storage and authorized audio transcription/
  sampled frames/OCR for alternate multimodal providers; the anchor read model
  does not pretend that a video URL hash verifies video bytes or that page
  labels are human-verified.
- Real second-provider capability/quality benchmark and paid-cost telemetry;
  exact vendor quotas, streaming, context-token estimation, and normalized
  cross-provider failure taxonomy need contract tests against chosen providers.
- Full normalized notebook/chapter/source/board/asset repository, stable library
  UUID migration, operation log replacing full undo snapshots, two-device
  conflict resolution UI and transactional cloud outbox/worker leases. The
  local SQLite journal + process-lock recovery is not a distributed queue.
  An orphaned subprocess may still finish; cancellation cannot guarantee
  provider charges stop. Pending cloud uploads require retry/sign-in.
- Complete API surface migration, durable study threads/quiz state and search
  index, frontend module decomposition and public deployment security gates
  (auth/tenant isolation, private storage, per-tenant spend/abuse budgets,
  retention and negative tests). Current server remains local-only.
- Phase 1 human academic acceptance benchmark, alternate-model paid tests and
  actual private beta. Do not conflate passing synthetic regression tests with
  production launch readiness.

The audit's architecture remains the target design; this checkpoint is the
implemented local foundation and regression gates, not a big-bang replacement.
