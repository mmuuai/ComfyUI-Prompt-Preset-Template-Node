from .security import join_api_url
from .text_api import read_json, read_sse


API_VERSION = "2023-06-01"


def extract_claude_text(payload):
    if isinstance(payload, list):
        deltas = []
        for event in payload:
            if event.get("type") == "content_block_delta":
                delta = event.get("delta", {})
                if delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                    deltas.append(delta["text"])
        if deltas:
            return "".join(deltas)
        return ""
    if not isinstance(payload, dict):
        return ""
    return "".join(
        block["text"] for block in payload.get("content", [])
        if isinstance(block, dict) and block.get("type") == "text" and isinstance(block.get("text"), str)
    )


def execute_claude(client, base_url, payload):
    streaming = payload.get("stream") is True
    response = client.request(
        "POST", join_api_url(base_url, "messages"), json_body=payload,
        headers={"anthropic-version": API_VERSION}, stream=streaming,
    )
    result = read_sse(response) if streaming else read_json(response)
    return extract_claude_text(result), result
