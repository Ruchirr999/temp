# Quota-aware, task-specific Gemini routing

The initial rate-limit profiles were supplied by Ruchirr in screenshots on 13 December 2026. The numerators in those screenshots are **historical peak usage** over 28 days, not a live remaining-quota counter. The scheduler uses the denominators and tracks new app activity in a local ledger. It does not query or alter Google billing or bypass project limits.

| Model | Provider RPM | Provider input TPM | Provider RPD | Local RPM / TPM / RPD budget | Intended role |
|---|---:|---:|---:|---|---|
| Gemini 3.5 Flash-Lite | 15 | 250K | 500 | 14 / 225K / 450 | Routine primary |
| Gemini 3.1 Flash-Lite | 15 | 250K | 500 | 14 / 225K / 450 | Routine first fallback |
| Gemini 4 Hydrogen | 5 | 250K | 20 | 4 / 225K / 18 | Reserved for independent audits and targeted recovery |
| Gemini 3.8 Flash | 5 | 250K | 20 | 4 / 225K / 18 | Coverage review and diagrams; backup for audit |
| Gemini 3 Flash (legacy) | 5 | 250K | 20 | 4 / 225K / 18 | Manual selection only; avoid using its scarce quota by default |

The local caps leave one RPM slot and 10% TPM/daily headroom for estimation error and other traffic. Gemini 3.6 Flash and 2.5 Flash-Lite remain explicit manual selections because their limits were not supplied; they are never automatic candidates and have no configured ceiling in this profile.

## Task model chains

- Input readiness, initial lecture extraction, outline/plan, note authoring, relevance, regular Q&A, image notes, imports and edits: **3.5 Flash-Lite → 3.1 Flash-Lite**.
- Independent coverage additions and diagram scenes: **3.8 Flash → 3.5 Flash-Lite → 3.1 Flash-Lite**.
- Source audits, recovery re-audits and targeted recovery extraction: **4 Hydrogen → 3.8 Flash → 3.5 Flash-Lite → 3.1 Flash-Lite**.

The first eligible model is selected before API calls. A model is eligible if it is not in provider cooldown and the estimated request fits the RPM, TPM and daily limits. Premium models are not used as routine overflow. When every eligible model is temporarily full, the scheduler waits up to 65 seconds, then returns a resumable quota error. A daily limit does not cause lengthy blocked workers. All existing request and repair budgets remain enforced.

## Accounting

A SQLite ledger in `runs/.gemini-quota.sqlite3` reserves input tokens and a request atomically before submission across worker threads and server subprocesses. After a response the estimate is reconciled with actual reported prompt tokens; failed/unknown requests keep their conservative reservations. Video estimates reserve 120 input tokens/second plus text/schema overhead based on previous measured lecture usage. This is an estimate, not exact provider token counting.

RPM/TPM use a sliding 60-second window. RPD resets at midnight Pacific time (including daylight saving), consistent with [Google's rate-limit documentation](https://ai.google.dev/gemini-api/docs/rate-limits). The local daily counter is project-scoped. By default, rotating a key keeps the same app project counter; use the same non-secret project label for keys from one Google project, and a distinct label only if using a genuinely separate project. Cooldowns persist across resumes. On a spend/billing limit, authentication failure, invalid input or safety refusal, no automatic model switch is performed. Project spend limits put the shared ledger into a short project-wide cooldown.

The ledger cannot see external usage by other clients or changes to provider limits, and historical calls before enabling the ledger are not included; a 429 can still occur. Actual availability varies by project and model. Use a billing-disabled project to avoid unexpected charges.

## Configuration and UI

```dotenv
GEMINI_MODEL=auto
GEMINI_AUTO_SWITCH=1
# Optional distinct project identifier if using another Google project:
# GEMINI_QUOTA_PROJECT=study-project
# Optional shared SQLite path if running from multiple installations:
# GEMINI_QUOTA_DB=/path/to/.gemini-quota.sqlite3
```

Existing legacy Flash or Lite default preferences migrate to Auto on update. Explicit model selection by CLI or the UI overrides task routing, but the selected profiled model is still quota guarded. Set `GEMINI_AUTO_SWITCH=0` for fixed-model operation. The Settings panel shows tracked usage against safe local ceilings, with provider limits in tooltips and a refresh button. Generation progress shows actual routes and waits, per-stage manifests record actual producer models.

## Verification

Offline tests simulate atomic parallel reservations, rollover at Pacific midnight, persistent cooldowns, proactive Lite fallback, premium task routing, spend/billing safeguards, actual-token reconciliation, project label sharing and the local usage endpoint. A simulated UI verifies migration from the older default and correct local budget display. No real Gemini requests are needed for these tests.
