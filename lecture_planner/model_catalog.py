"""Model candidates and quota policy supplied by the project owner on 2026-12-13.

Limits reflect the screenshots, not a live entitlement check. A billing-disabled
Google AI Studio project is still required to prevent unexpected charges.
"""
import os

FREE_MODELS = (
    ("gemini-4-hydrogen", "Gemini 4 Hydrogen"),
    ("gemini-3.8-flash", "Gemini 3.8 Flash"),
    ("gemini-3.6-flash", "Gemini 3.6 Flash"),
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"),
    ("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite"),
    ("gemini-3-flash-preview", "Gemini 3 Flash Preview (legacy)"),
    ("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite (limited legacy access)"),
)
AUTO_MODEL = "auto"
DEFAULT_MODEL = "gemini-3.5-flash-lite"
LITE_MODELS = (DEFAULT_MODEL, "gemini-3.1-flash-lite")
HYDROGEN = "gemini-4-hydrogen"
FLASH = "gemini-3.8-flash"
LEGACY_FLASH = "gemini-3-flash-preview"
# RPM, input TPM, requests/day. The rate-limit panel supplied 500 RPD for both Lite models.
MODEL_LIMITS = {DEFAULT_MODEL:(15,250_000,500), "gemini-3.1-flash-lite":(15,250_000,500),
                HYDROGEN:(5,250_000,20), FLASH:(5,250_000,20), LEGACY_FLASH:(5,250_000,20)}

def auto_switch_enabled():
    return os.getenv("GEMINI_AUTO_SWITCH", "1").strip().lower() not in {"0", "false", "no", "off"}

def default_model():
    configured=os.getenv("GEMINI_MODEL",AUTO_MODEL).strip() or AUTO_MODEL
    # Upgrade the old default automatically; explicit alternative selections remain available.
    if auto_switch_enabled() and configured in (LEGACY_FLASH,*LITE_MODELS):
        return AUTO_MODEL
    if not auto_switch_enabled() and configured==AUTO_MODEL:return DEFAULT_MODEL
    return configured

def catalog():
    return [{"id": AUTO_MODEL, "label":"Auto · quota-aware routing"}] + [
        {"id":model,"label":label,"limits":dict(zip(("rpm","tpm","rpd"),MODEL_LIMITS[model])) if model in MODEL_LIMITS else None}
        for model,label in FREE_MODELS]

def _allowed(models,primary):
    configured=os.getenv("GEMINI_FALLBACK_MODELS")
    if configured is None:return tuple(dict.fromkeys(models))
    allowed={m.strip() for m in configured.split(",")}
    return tuple(dict.fromkeys(m for m in models if m==primary or m in allowed))

def route_candidates(requested,schema_name="",stage_name=""):
    """Choose a bounded, purpose-specific chain; never auto-select unprofiled models."""
    preferred=DEFAULT_MODEL if requested==AUTO_MODEL else requested
    if not auto_switch_enabled():
        return (preferred,)
    if requested==AUTO_MODEL:
        # The strongest model handles low-volume high-impact independent verification.
        # Coverage reviews and visuals use 3.8 first so Hydrogen is not consumed by every clip.
        if schema_name in {"Audit","RecoveryAudit"} or (schema_name=="LectureEvidence" and stage_name.startswith("fix")):
            order=(HYDROGEN,FLASH,*LITE_MODELS)
        elif schema_name in {"CoverageAdditions","DiagramScene"}:
            order=(FLASH,*LITE_MODELS)
        else:
            order=LITE_MODELS
        return _allowed(order,order[0])
    known={m for m,_ in FREE_MODELS}
    if requested not in known:return (requested,)
    # Explicit selection is honored first. Do not silently spend scarce premium
    # requests on routine fallbacks; even an explicit premium model falls back to Lite.
    return _allowed((preferred,*LITE_MODELS),preferred)

def fallback_candidates(preferred):
    return route_candidates(preferred)
