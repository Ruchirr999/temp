"""Gemini Developer API free-tier multimodal text models (reviewed 2026-12-12).
Project eligibility, quotas and availability vary; listing is not a billing guarantee.
https://aistudio.google.com/docs/pricing
https://aistudio.google.com/docs/models
"""
FREE_MODELS = (
    ("gemini-4-hydrogen", "Gemini 4 Hydrogen"),
    ("gemini-3.8-flash", "Gemini 3.8 Flash"),
    ("gemini-3.6-flash", "Gemini 3.6 Flash"),
    ("gemini-3.5-flash-lite", "Gemini 3.5 Flash-Lite"),
    ("gemini-3.1-flash-lite", "Gemini 3.1 Flash-Lite"),
    ("gemini-3-flash-preview", "Gemini 3 Flash Preview (legacy)"),
    ("gemini-2.5-flash-lite", "Gemini 2.5 Flash-Lite (limited legacy access)"),
)
DEFAULT_MODEL = "gemini-3.5-flash-lite"

def catalog():
    return [{"id": model, "label": label} for model, label in FREE_MODELS]


def auto_switch_enabled():
    import os
    return os.getenv("GEMINI_AUTO_SWITCH", "1").strip().lower() not in {"0", "false", "no", "off"}


def fallback_candidates(preferred):
    """Use only the existing free-tier candidate catalog. Availability is project-specific."""
    import os
    known = {model for model, _ in FREE_MODELS}
    if not auto_switch_enabled() or preferred not in known:
        return (preferred,)
    default_order = (DEFAULT_MODEL, "gemini-3.1-flash-lite", "gemini-2.5-flash-lite",
                     "gemini-3.6-flash", "gemini-3.8-flash", "gemini-3-flash-preview",
                     "gemini-4-hydrogen")
    configured = os.getenv("GEMINI_FALLBACK_MODELS")
    order = [m.strip() for m in configured.split(",")] if configured is not None else default_order
    return tuple(dict.fromkeys([preferred, *(m for m in order if m in known)]))
