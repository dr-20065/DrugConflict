"""Safety constants and output linting."""
import re

DISCLAIMER = (
    "DrugConflict is an educational and research-support prototype. It is NOT medical advice and must not be "
    "used to start, stop or change any medication. A result of 'unknown' or 'potential' never means a "
    "combination is safe or unsafe. Always consult a pharmacist or prescriber. The sample dataset is small, "
    "hand-curated from public labelling and has not been independently clinically reviewed."
)

STATUS_TEXT = {
    "known": "Documented in a curated source (evidence-backed).",
    "potential": "Mechanistic hypothesis only: graph structure suggests a connection; no curated clinical evidence.",
    "unknown": "Not in the curated dataset. This is NOT evidence of safety.",
}

FORBIDDEN = [
    r"\bstop taking\b", r"\bdiscontinue (the|your|this)\b", r"\bincrease your dose\b", r"\bdecrease your dose\b",
    r"\byou should (take|stop|start|switch)\b", r"\bit is safe to (take|combine|use)\b", r"\bsafe to combine\b",
]


def lint(text: str) -> list:
    """Return the forbidden prescribing-style phrases found in text."""
    return [p for p in FORBIDDEN if re.search(p, text, re.IGNORECASE)]
