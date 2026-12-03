"""Stable JSON publication helpers; no repository paths or financial rules."""
import json


def read_json(path, default):
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        pass
    return default


def write_json(path, data, *, compact=False):
    """Write only when the exact serialized data changed (including cents and text)."""
    serialized = (json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
                  if compact else json.dumps(data, ensure_ascii=False, indent=2))
    if path.is_file() and path.read_text(encoding="utf-8") == serialized:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(serialized, encoding="utf-8")
    return True


def preserve_generated_at_if_unchanged(path, payload):
    """Keep publication timestamps stable for identical structured content."""
    previous = read_json(path, None)
    if not isinstance(previous, dict) or not previous.get("generated_at"):
        return payload
    old_content = {key: value for key, value in previous.items() if key != "generated_at"}
    new_content = {key: value for key, value in payload.items() if key != "generated_at"}
    if old_content == new_content:
        return {**payload, "generated_at": previous["generated_at"]}
    return payload


def paired_publication_timestamp(old_index, old_summary, index_payload, summary_payload, candidate):
    """Keep a shared timestamp only when both previous payloads are unchanged.

    A missing, mismatched or changed companion requires a new shared version.
    Comparison preserves the existing generator's structured-content semantics.
    """
    if not isinstance(old_index, dict) or not isinstance(old_summary, dict):
        return candidate
    previous = old_index.get("generated_at")
    if not previous or previous != old_summary.get("generated_at"):
        return candidate

    def content(payload):
        return {key: value for key, value in payload.items() if key != "generated_at"}

    if content(old_index) == content(index_payload) and content(old_summary) == content(summary_payload):
        return previous
    return candidate
