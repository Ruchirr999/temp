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
