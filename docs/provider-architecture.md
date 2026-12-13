# ADR-01: Provider-independent AI architecture

**Status:** Proposed. Maintain Gemini functionality and the current quota policy while removing vendor-specific assumptions from application services. A provider is an implementation of a contract, not a string substituted into Gemini's SDK. This design supports any *integrated and capable* AI backend; it does not promise every model can read video, images, structured schemas or stream.

## Boundary

```mermaid
flowchart TD
    App["Pipeline / tutor / image / edit / diagram"] --> GW["AI gateway: task + schema"]
    GW --> R["Registry + policy router"]
    R --> Q["Quota / cost ledger"]
    R --> G["Gemini adapter"]
    R --> O["Other cloud adapter"]
    R --> L["Local / test adapter"]
    G --> V["Common validation + provenance"]
    O --> V
    L --> V
    V --> App
```

Proposed package layout:
- `ai/contracts.py`: provider-neutral typed request, media, task, capability, result, error and event contracts.
- `ai/gateway.py`: route, reserve, invoke, validate, retry, settle and emit typed events; no SDK imports here.
- `ai/registry.py`, `ai/policy.py`, `ai/ledger.py`: independently versioned profile/configuration, routing and per-project/tenant accounting.
- `ai/adapters/gemini.py`, `ai/adapters/mock.py`, later other adapters: convert internal request to vendor wire format and normalize response. Optional SDK dependencies loaded lazily. No application prompts inside adapter.
- `sources/` or `ingestion/`: source acquisition and media transformation. `pipeline/`: domain prompts, validation, evidence, quality and checkpoint rules.
- Composition root injects one configured gateway into services. No direct construction from HTTP handlers or domain stages.

## Contract sketch (illustrative, not yet executable)

```python
from typing import Protocol, Iterator, Literal
from dataclasses import dataclass

@dataclass(frozen=True)
class ModelRef:
    provider: str
    model: str
    revision: str | None  # actual revision if exposed, not invented

@dataclass(frozen=True)
class GenerationRequest:
    request_id: str
    task: str                    # explicit TaskKind, not Pydantic class name
    system: str
    messages: tuple              # role + typed text/media parts
    output_schema: dict | None   # versioned canonical schema
    required_capabilities: frozenset[str]
    max_output_tokens: int
    deadline_seconds: float
    source_revision_ids: tuple[str, ...]
    policy_id: str
    tenant_id: str

class ProviderAdapter(Protocol):
    def models(self) -> list[ModelProfile]: ...
    def estimate(self, request: GenerationRequest, model: ModelRef) -> UsageEstimate: ...
    def invoke(self, request: GenerationRequest, model: ModelRef,
               credential_ref: str, cancellation: CancellationToken
               ) -> GenerationResult: ...
    def stream(self, request: GenerationRequest, model: ModelRef,
               credential_ref: str, cancellation: CancellationToken
               ) -> Iterator[GenerationEvent]: ...
```

Additional internal types:

| Type | Required semantics |
|---|---|
| ModelProfile | Namespaced model ID, provider project/account, modalities, native URL support by URL kind, clip timebase, schema mode, context/output limits, streaming, capability verification date, limit profile and cost profile (unknown explicitly). |
| MediaPart | Private asset reference and checksum, MIME type, source revision, clip begin/end, timebase, duration/page and intended modality. Resolve only in authorized adapter; don't send local filesystem paths to vendor. |
| GenerationResult | Canonical validated payload, actual provider/model+revision, normalized usage (input/output/cache/reasoning where known; unknown is null), finish reason, latency, attempts, evidence/source manifest, cost estimate vs reported usage, raw artifact reference (restricted). |
| GenerationEvent | sequence, request ID, type: queued/routed/delta/usage/final/error/cancelled; final contains validated result only. Partial streamed JSON is not committed. |
| ProviderFailure | category, retry_after, retriable, quota scope, safe public message, private redacted incident ID; no SDK exceptions escape into application. |
| RoutingPolicy | task tier, eligible providers, preferred model, fallback permission, max attempts/time/spend, data handling restrictions, policy version. |

Tasks: source_probe, extract_text, extract_visual, extract_media, coverage, outline, plan, author, independent_audit, recover, relevance, diagram_scene, tutor, quiz, edit_proposal, image_note. Application owns these meanings and prompts. An adapter may translate structured-output settings or use schema-guided text/tool output when supported; gateway validates canonical response and bounded repair. Don't weaken schema validation to make a provider pass.

## Capability and data handling

Provider profiles are explicitly configured and validated by contract probes, not inferred from model marketing labels. Unknown capability is unavailable for automatic routing. Provider onboarding checks credentials, allowed endpoints, known modality/format, context/output, schema subset, streaming, normalized errors, usage and limits. The current Gemini adapter supports the existing application routes; verify individual model capabilities live only under approved budget. Alternate cloud/local models remain candidates until tested. Keep optional SDK extras; base package and mock tests run without Google SDK.

The gateway chooses only models with **all** required input/output capabilities. It must not silently replace video with text or drop page screenshots. Provider-native URL access is a specific optional capability. Respect source permissions and terms; require user-supplied authorized upload or an authorized source integration when native access is unavailable. No attempt to circumvent source access restrictions.

```mermaid
flowchart TD
    S["Approved source revision"] --> C{"Native compatible?"}
    C -- Yes --> N["Native media adapter"]
    C -- No --> P["Permitted preprocessing"]
    P --> T["Transcript + OCR + frames"]
    T --> M{"Required modalities available?"}
    M -- Yes --> E["Evidence extraction"]
    M -- No --> W["Needs source / review"]
    N --> E
    E --> A["Source span validation"]
```

Audio/video may be transcribed and frame sampled using authorized media; text extraction alone cannot attest to visual content. Store method, uncertainty, sampling gaps and source time mapping. PDF/image extraction preserves page/region anchors, unreadable regions and extracted equations. A video-native Gemini route remains viable; a text-only adapter can author from prior evidence while a compatible vision/media adapter extracts. If no compatible provider or authorized representation exists, return actionable CAPABILITY_UNAVAILABLE, not a guessed result. Never invent timestamps. Retain source checksums/revision IDs and clip offset mapping; apply absolute conversion once.

## Routing decisions

1. Resolve tenant/project allowed credentials, manual vs auto preference and requested task.
2. Filter capabilities, provider permissions/data handling, context fit and model entitlement. Reject impossible requests before charging. Reserve quota and configured budget atomically across workers using provider/project/model/tenant keys. Different keys for same project must not bypass project limits.
3. Rank eligible candidates by task, measured quality, available quota, time and cost. Preserve desired current profiles initially:

| Task class | Existing owner's requested Gemini order (subject to validated capability/limits) |
|---|---|
| Routine extraction/author/plan/tutor | 3.5 Flash Lite → 3.1 Flash Lite |
| Coverage/complex visual scene | 3.8 Flash → applicable Lite |
| Independent audit / focused difficult recovery | Hydrogen → 3.8 Flash → applicable Lite |
| Explicit model | selected first; approved compatible fallback only |

Owner-provided screenshot profiles currently stored in model_catalog: Lite models each 15 RPM, 250k input TPM, 500 RPD; Hydrogen, 3.8 Flash and legacy 3 Flash each 5 RPM, 250k input TPM, 20 RPD. These are historical project inputs, **not** live entitlement or a universal vendor limit. Unknown profiles never auto-spend. Keep provider-specific time window/reset and token accounting in configuration/adapter. Allow manual model selection with visible fallback policy; show actual model and reason. Cross-vendor fallback opt-in to avoid unexpected transfers and charges. No automatic upgrade from free to paid.

4. Invoke under deadline/cancellation and settle known or estimated usage. Ledger records reservation even if outcome/charge unknown; don't assume timeout means free. Include per-job/per-tenant/project dollars/tokens/attempt caps, prices/version and unknown-cost rejection if enforcing paid budget. Separate cost estimate from reconciled usage. No unbounded retry.
5. Validate transport and canonical JSON schema, then application domain rules. A bounded schema repair counts as another attempt with its own budget; if not valid, stop or choose compatible fallback as permitted. Audit and authoring use independent task semantics; neither a schema pass nor stronger model establishes factual accuracy.

| Error | Behavior |
|---|---|
| Rate per interval / daily quota | Honor reset/retry-after; schedule waiting_quota or choose approved compatible model. |
| Spend/billing/tenant cap | Stop; explicit user/admin action. No model switching to evade cap. |
| Invalid credentials / permission | Stop for affected account; configuration action; don't cycle model IDs. |
| Unsupported capability / model unavailable | Filter candidate and explain; allowed alternative only. |
| Transient / timeout | Bounded jittered retries, deadline, account for uncertain usage. |
| Refusal/safety | Surface safely; do not route around refusal. |
| Invalid schema / domain | Validate and bounded repair; checkpoint remains incomplete if invalid. |
| Cancelled | Stop new requests; caller may still be charged for in-flight inference. |

Keys remain server-side in per-tenant/project credential manager, never client, prompts, checkpoints or logs. No raw provider payload in user-facing errors; diagnostic raw artifacts opt-in/private/retained with limits. User chooses which provider can receive content; audit actual route.

## Job resume and caching

Keep stable generation ID and semantic stage key. Fingerprint includes canonical input, dependency result hashes, source revision, schema version, prompt/system-template version, semantic stage implementation and output-affecting configuration. Record adapter/contract and actual producer configuration/version per attempt and result. Operational routing preferences are separate from semantic stage inputs. Resume can switch provider for **unfinished** stages; validated compatible prior artifacts stay pinned. Intentional re-evaluation creates a new generation version or invalidates explicitly selected stage and downstream dependencies; never relabel old artifacts as new provider output. Maintain model history and actual producer(s), not only requested model. Rejected/corrupt artifacts never count as completed.

## Migration / acceptance gates

1. Introduce typed contracts and Gemini adapter wrapper preserving current `generate` call semantics. Extract quota/router/policy from vendor class. Keep compatibility facade and environment mappings temporarily.
2. Replace constructors/key checks and model discovery across all lecture, import, assistant, edit, image, diagram, CLI and UI paths. Lazy SDK; dynamic /config reports healthy profiles, capabilities and supported task modes, secrets never returned. Legacy Gemini model strings map to namespaced IDs.
3. Add mock alternate adapter with a different media capability and error shape. Run every task without Google key/SDK. Golden fixture compares canonical output, not exact prose. Verify context missing capability, malformed/truncated JSON, refusal, rate limit, timeout and cancel; forced provider switch during resume keeps successful checkpoint. Test concurrent budget reservations and cost unknown.
4. Integrate one real second adapter after the contract is stable (chosen based on source modality/quality/cost, not vendor preference). Validate only within authorized budget; compare frozen-source tasks fairly. Add additional providers by adapter + profile, no domain code changes.
5. Remove Gemini-specific facade from business logic once equivalence passes and old checkpoint compatibility is tested. Keep Gemini-only behavior in its adapter/config, not application.
