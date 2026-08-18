import base64
import time

from .contracts import GOOGLE_IMAGE_MODELS, GOOGLE_NO_SAMPLING_MODELS
from .security import join_api_url, url_path_segment
from .text_api import read_json, read_sse


API_REVISION = "2026-05-20"
GOOGLE_TEXT_MAX_OUTPUT_TOKENS = 65536


def build_google_payload(v, images, videos, mode):
    inputs = [{"type": "text", "text": v["提示词"]}]
    for data in images:
        item = {"type": "image", "mime_type": "image/png", "data": base64.b64encode(data).decode("ascii")}
        inputs.append(item)
    for data, mime_type in videos:
        item = {"type": "video", "mime_type": mime_type, "data": base64.b64encode(data).decode("ascii")}
        inputs.append(item)
    payload = {"model": v["模型"], "input": inputs}
    if v["系统提示词"].strip():
        payload["system_instruction"] = v["系统提示词"]
    model_name = v["模型"].lower()
    is_image_model = v["模型"] in GOOGLE_IMAGE_MODELS or (
        v.get("自定义模型", False) and ("image" in model_name or "banana" in model_name)
    )
    config = {}
    if not is_image_model:
        max_output_tokens = v["max_tokens"]
        if not v.get("自定义模型", False):
            max_output_tokens = min(max_output_tokens, GOOGLE_TEXT_MAX_OUTPUT_TOKENS)
        config["max_output_tokens"] = max_output_tokens
        if v["模型"] not in GOOGLE_NO_SAMPLING_MODELS:
            config["temperature"] = v["temperature"]
    if v["thinking_level"] != "auto":
        config["thinking_level"] = v["thinking_level"]
    if config:
        payload["generation_config"] = config
    if mode == "异步":
        payload["background"] = True
        payload["store"] = True
    if is_image_model:
        payload["response_format"] = _image_response_format(v)
    return payload


def _image_response_format(v):
    result = {"type": "image", "image_size": v["resolution"].upper()}
    if v["size"] != "auto":
        result["aspect_ratio"] = v["size"]
    return result


def _extract_id(value):
    if isinstance(value, dict):
        for key in ("id", "interaction_id", "interactionId", "request_id", "requestId", "job_id", "jobId"):
            if isinstance(value.get(key), str) and value[key]:
                return value[key]
        for child in value.values():
            found = _extract_id(child)
            if found:
                return found
    if isinstance(value, list):
        for child in value:
            found = _extract_id(child)
            if found:
                return found
    return None


def _extract_texts(value, output):
    if isinstance(value, dict):
        if value.get("type") == "text" and isinstance(value.get("text"), str):
            output.append(value["text"])
        elif isinstance(value.get("output_text"), str):
            output.append(value["output_text"])
        for key, child in value.items():
            if key not in ("text", "output_text"):
                _extract_texts(child, output)
    elif isinstance(value, list):
        for child in value:
            _extract_texts(child, output)


def extract_google_text(payload):
    texts = []
    if isinstance(payload, list):
        completed = [event.get("interaction") for event in payload if event.get("event_type") == "interaction.completed"]
        _extract_texts(completed[-1] if completed else payload, texts)
    else:
        _extract_texts(payload, texts)
    return "".join(texts)


def _poll(client, base_url, interaction_id, interval, max_wait):
    deadline = None if max_wait is None else time.monotonic() + max_wait
    headers = {"Api-Revision": API_REVISION}
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        try:
            result = read_json(client.request(
                "GET", join_api_url(base_url, f"interactions/{url_path_segment(interaction_id)}"), headers=headers,
            ))
        except RuntimeError:
            continue
        status = str(result.get("status", result.get("state", ""))).lower()
        if result.get("done") is True or result.get("finished") is True:
            status = "completed"
        if status in ("completed", "complete", "succeeded", "success", "done", "finished", "incomplete"):
            return result
        if status in ("failed", "cancelled", "canceled", "budget_exceeded", "requires_action"):
            raise RuntimeError(f"谷歌后台交互结束，状态为：{status}")
    raise RuntimeError("谷歌后台交互等待超时")


def execute_google(client, base_url, payload, mode, interval, max_wait):
    streaming = payload.get("stream") is True
    response = client.request(
        "POST", join_api_url(base_url, "interactions"), json_body=payload,
        headers={"Api-Revision": API_REVISION}, stream=streaming,
    )
    submitted = read_sse(response) if streaming else read_json(response)
    if mode == "同步":
        return submitted, None
    interaction_id = _extract_id(submitted)
    if not interaction_id:
        raise RuntimeError("谷歌后台提交响应中没有交互编号")
    return _poll(client, base_url, interaction_id, interval, max_wait), submitted
