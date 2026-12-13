# Study-workspace fixes and scaling groundwork

## Local workspace

- Home opens a fresh study session without creating a saved notebook until the user chooses Blank whiteboard, Note, or Text box. Manual boards have a separate, empty evidence/plan contract and do not weaken generated-plan validation.
- Preserve folded sidebar branches during unrelated notebook/chapter mutations and generation. A new chapter expands only its parent notebook.
- Server-controlled undo/redo availability; deleting a selection removes notes, strokes, and incident connectors in one undoable command. Individual connectors can be removed from their connected note's menu.
- Export PDF builds a linear, A4-friendly print document from visible notes, source anchors, checked diagram assets, math and code fences. It excludes ink, canvas positions, arrows, and interaction controls. Choose **Save as PDF** in the browser print dialog. Printing itself depends on the browser; use a regular desktop browser if the embedded browser cannot open print.
- Tutor retrieval filters exact selection first, then ranks focused questions by concepts and spreads compact overview/quiz context across chapters. The UI discloses partial context. Code is rendered as escaped fenced blocks (not executed). This does not certify tutor factual accuracy.
- For new generations, authoring explicitly requests source-supported code fences. Older saved generation fingerprints are preserved. Unnecessary diagram specifications with no substantive visual relationship are marked omitted; text and source evidence remain.

## Authorized recording sources

Install FFmpeg including ffprobe on the server for the recording workflow. The local app accepts MP4, MOV and WebM up to 512 MiB each and 1 GiB of reserved original recording uploads per workspace; prepared clips use additional local storage. User starts/stops screen or tab capture explicitly via the browser-supported permission dialog; audio availability varies and appears in the capture status. No recording occurs without user action. Upload starts only when Prepare outline is chosen. Use only recordings you have permission to capture, upload, and send to the configured provider.

Chunked local upload offsets are checked and retry-safe. Completed recordings can be selected again in the saved-recordings list. Explicitly deleting a recording in that list permanently removes its local original and prepared clips (not generated notes), and deletion is blocked while an import or generation holds the workspace worker lock. Uploaded media is stored privately under the workspace run root. Server probes actual duration (including a packet-based fallback for browser WebM), clips into four-minute sections, and transcodes clips to bounded MP4 payloads with audio if available. Imported notes follow the existing source-review/outline/authoring workflow; clip-level time ranges are not exact frame citations. Small documents and text retain the prior 12 MB combined limit. No private-site login scraping, DRM bypass or automatic screen capture.

A public NPTEL lecture page can resolve a single embedded or linked YouTube video through the existing bounded public-HTTPS fetch. Pages with zero or multiple distinct lecture links require a specific YouTube lecture URL or an authorized recording; there is no automatic entire-course ingestion. Current provider capabilities still determine whether a media input can be processed.

## Local queue and speed

The application accepts up to eight active/queued jobs per workspace. A single admission slot coordinates lecture generation and imports. Users can submit and cancel queued requests without launching overlapping subprocesses. Queue order is FIFO in a running workspace manager. Journal entries survive restart; an interrupted job with a generated manifest can resume its validated stages, and an interrupted unstarted submission can be retried explicitly from the library. Cross-process distributed scheduling is not implemented.

Two parallel segment workers are the default for new UI preferences, adjustable in Settings; the existing global per-project quota ledger remains the hard admission check at model-call level. Independent bounded recovery windows are also parallelized; a failed repair without a successful change no longer triggers an unnecessary full re-audit. Supplementary diagram omission avoids corresponding inference calls. Completed quality checkpoints are still reused, and no quality check was disabled simply to reduce latency. Actual throughput and cost must be measured on real permitted recordings.

## From local queue to concurrent users

Production should remain a modular application with separate media preparation workers and AI inference workers, not one process per desktop user. The durable state design in architecture-implementation.md still applies.

1. Authenticate and authorize each workspace and object; enforce quotas and request limits at the API.
2. Upload authorized media directly into private object storage with bounded signed upload sessions, content hashes, ownership and retention controls.
3. Commit job submissions and immutable source manifests to a relational database plus transactional outbox. Assign worker leases with heartbeats, cancellation and idempotent stage completion.
4. Dispatch CPU/transcoding work and inference work to independent worker pools. Allocate fair per-tenant concurrency and per-provider-account rate/budget reservations; never bypass provider limits.
5. Use immutable, content-addressed checkpoints, deduplicate equivalent requests within authorized scope, and stream progress. Give short interactive tutoring tasks a separate fair queue so long media jobs do not starve them.
6. Load-test synthetic jobs before real-capacity tests. Measure p50/p95 queue delay, time to first usable notes, full completion time, requests/tokens and cost per lecture, retry rate, and qualitative source coverage. Scale worker pools only when upstream quota and measured cost permit it.

Illustrative arithmetic using the current pipeline: a one-hour lecture with six-minute overlapping windows has about 11 segments, approximately five model stages per segment (55 calls), plus probe/relevance, diagrams and repairs. A burst of 1,000 lectures therefore implies roughly 55,000–60,000 baseline calls; ten-minute clearance requires roughly 5,500–6,000 requests per minute, before extra calls. These are planning estimates, not guaranteed performance. The previously supplied free-tier limits cannot meet this capacity. Purchase capacity only after benchmarking quality, real latency and cost; a larger worker count alone cannot solve API limits.

## Verification

- Offline regression tests exercise blank board creation, note/ink/connector delete and undo/redo, queued demo execution and cancellation, restart retry, tutor context, omission of unneeded diagrams, NPTEL single-video resolution, private upload limits and ownership, and actual local FFmpeg preparation of synthetic MP4 and streaming-style WebM files (mock inference).
- Browser smoke tests exercise home, blank board, code note, undo/redo, selected-note deletion/restoration, and collapsed notebook preservation.
- No live provider calls, private recording captures, production deployment, or external database migrations were performed. Test the real browser print dialog, permission-based screen capture and authorized live media inference in the user's target browser/provider before production release.
