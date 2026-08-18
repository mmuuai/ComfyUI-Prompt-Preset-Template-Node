import json
import time

import requests

from .security import MAX_JSON_BYTES, join_api_url, sanitize, url_path_segment


def read_json(response):
    chunks, total = [], 0
    try:
        for chunk in response.iter_content(64 * 1024):
            total += len(chunk)
            if total > MAX_JSON_BYTES:
                raise RuntimeError("JSON 响应超过 128 MB 限制")
            chunks.append(chunk)
        content = b"".join(chunks)
        return json.loads(content)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("API 返回的不是有效 JSON") from exc
    finally:
        response.close()


def read_sse(response):
    events, total = [], 0
    try:
        for raw in response.iter_lines():
            total += len(raw)
            if total > MAX_JSON_BYTES:
                raise RuntimeError("SSE 响应超过 128 MB 限制")
            line = raw.decode("utf-8", errors="replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if not data or data == "[DONE]":
                continue
            try:
                events.append(json.loads(data))
            except json.JSONDecodeError:
                events.append({"data": sanitize(data)})
    finally:
        response.close()
    return events


def _content_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "".join(_content_text(item) for item in value)
    if isinstance(value, dict):
        if isinstance(value.get("text"), str):
            return value["text"]
        if isinstance(value.get("output_text"), str):
            return value["output_text"]
        return _content_text(value.get("content", []))
    return ""


def extract_text(payload):
    if isinstance(payload, list):
        deltas = []
        for event in payload:
            if event.get("type") == "response.output_text.delta":
                deltas.append(str(event.get("delta", "")))
            for choice in event.get("choices", []):
                deltas.append(_content_text(choice.get("delta", {}).get("content", "")))
        if any(deltas):
            return "".join(deltas)
        for event in reversed(payload):
            text = extract_text(event)
            if text:
                return text
        return ""
    if not isinstance(payload, dict):
        return ""
    if isinstance(payload.get("output_text"), str):
        return payload["output_text"]
    for choice in payload.get("choices", []):
        text = _content_text(choice.get("message", {}).get("content", ""))
        if text:
            return text
    if "response" in payload:
        text = extract_text(payload["response"])
        if text:
            return text
    if "data" in payload:
        text = extract_text(payload["data"])
        if text:
            return text
    return _content_text(payload.get("output", []))


def _response_id(value):
    if isinstance(value, dict):
        for key in ("id", "response_id", "responseId", "request_id", "requestId", "job_id", "jobId"):
            if isinstance(value.get(key), str) and value[key]:
                return value[key]
        for child in value.values():
            found = _response_id(child)
            if found:
                return found
    if isinstance(value, list):
        for child in value:
            found = _response_id(child)
            if found:
                return found
    return None


def _response_status(value):
    if not isinstance(value, dict):
        return ""
    for key in ("status", "state", "task_status", "taskStatus"):
        if value.get(key) is not None:
            return str(value[key]).lower()
    if value.get("done") is True or value.get("finished") is True:
        return "completed"
    for child in value.values():
        status = _response_status(child)
        if status:
            return status
    return ""


def _poll_response(client, base_url, response_id, interval, max_wait):
    deadline = None if max_wait is None else time.monotonic() + max_wait
    last_error = None
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        try:
            result = read_json(client.request("GET", join_api_url(base_url, f"responses/{url_path_segment(response_id)}")))
        except (RuntimeError, requests.RequestException) as exc:
            last_error = exc
            continue
        status = _response_status(result)
        if status in ("completed", "complete", "succeeded", "success", "done", "finished", "incomplete"):
            return result
        if status in ("failed", "cancelled", "canceled"):
            raise RuntimeError(f"Responses 后台任务结束，状态为：{status}")
    detail = f"；最后一次轮询错误：{sanitize(str(last_error))}" if last_error else ""
    raise RuntimeError(f"Responses 后台任务等待超时{detail}")


def execute_text(client, base_url, protocol, payload, mode="同步", interval=4.0, max_wait=600):
    endpoint = "chat/completions" if protocol == "聊天补全" else "responses"
    if protocol == "统一响应" and mode == "异步":
        payload = dict(payload)
        payload["background"] = True
    streaming = payload.get("stream") is True
    response = client.request("POST", join_api_url(base_url, endpoint), json_body=payload, stream=streaming)
    submitted = read_sse(response) if streaming else read_json(response)
    if protocol != "统一响应" or mode == "同步" or _response_status(submitted) in (
        "completed", "complete", "succeeded", "success", "done", "finished", "incomplete",
    ):
        return extract_text(submitted), submitted
    response_id = _response_id(submitted)
    if not response_id:
        raise RuntimeError("Responses 后台提交响应中没有响应编号")
    result = _poll_response(client, base_url, response_id, interval, max_wait)
    return extract_text(result), {"已提交": submitted, "结果": result}
