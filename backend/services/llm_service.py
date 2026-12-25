"""MOCK: the real LLM module is not delivered yet. No AI is used here."""

IS_MOCK = True


def summarize(text: str) -> dict:
    """Return the start of the text as a stand-in for a real summary."""
    short = " ".join(text.split())[:200]
    return {"summary": f"[Demo result] {short}", "is_mock": IS_MOCK}
