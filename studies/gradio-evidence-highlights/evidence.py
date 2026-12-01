"""Synthetic evidence spans; offsets are Python Unicode code-point indices."""
import os


def format_evidence(text, spans):
    """Validate completely before importing or calling the real component."""
    if not isinstance(text, str):
        raise ValueError("text must be a string")
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError as exc:
        raise ValueError("text must encode as UTF-8") from exc
    if size > 4096:
        raise ValueError("text exceeds 4096 UTF-8 bytes")
    if not isinstance(spans, list) or len(spans) > 100:
        raise ValueError("spans must be a list of at most 100 ranges")
    entities = []
    for span in spans:
        if not isinstance(span, dict) or set(span) != {"start", "end", "entity"}:
            raise ValueError("each span needs start, end and entity")
        start, end = span["start"], span["end"]
        if type(start) is not int or type(end) is not int:
            raise ValueError("offsets must be integers, never booleans")
        if not 0 <= start < end <= len(text):
            raise ValueError("range must be nonempty and within the text")
        if span["entity"] != "evidence":
            raise ValueError("only the evidence label is accepted")
        entities.append({"start": start, "end": end, "entity": "evidence"})
    entities.sort(key=lambda span: (span["start"], span["end"]))
    for previous, current in zip(entities, entities[1:]):
        if previous["end"] > current["start"]:
            raise ValueError("ranges overlap")
    if os.environ.get("GRADIO_ANALYTICS_ENABLED") != "False":
        raise RuntimeError("run through offline_run.py with analytics disabled")
    import gradio as gr

    component = gr.HighlightedText(combine_adjacent=True, adjacent_separator="",
                                   show_whitespaces=True)
    result = component.postprocess({"text": text, "entities": entities}).model_dump()
    if b"".join(item["token"].encode("utf-8") for item in result) != text.encode("utf-8"):
        raise RuntimeError("component lost text")
    return result
