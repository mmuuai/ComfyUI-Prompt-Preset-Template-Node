import io
import time

import requests

from .security import join_api_url, sanitize, url_path_segment
from .text_api import read_json


def _request_id(value):
    if isinstance(value, dict):
        for key in ("request_id", "requestId", "task_id", "taskId", "id"):
            if isinstance(value.get(key), str) and value[key]:
                return value[key]
        for child in value.values():
            found = _request_id(child)
            if found:
                return found
    return None


def _video_url(value):
    if isinstance(value, dict):
        video = value.get("video")
        if isinstance(video, dict) and isinstance(video.get("url"), str):
            return video["url"]
        for child in value.values():
            found = _video_url(child)
            if found:
                return found
    return None


def execute_grok_image(client, base_url, payload, images):
    action = "edits" if images else "generations"
    return read_json(client.request(
        "POST", join_api_url(base_url, f"images/{action}"), json_body=payload,
    ))


def execute_grok_video(client, base_url, payload, interval, max_wait):
    submitted = read_json(client.request(
        "POST", join_api_url(base_url, "videos/generations"), json_body=payload,
    ))
    request_id = _request_id(submitted)
    if not request_id:
        raise RuntimeError("Grok 视频提交响应中没有 request_id")
    deadline = None if max_wait is None else time.monotonic() + max_wait
    last_error = None
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        try:
            result = read_json(client.request(
                "GET", join_api_url(base_url, f"videos/{url_path_segment(request_id)}"),
            ))
        except (RuntimeError, requests.RequestException) as exc:
            last_error = exc
            continue
        status = str(result.get("status", result.get("state", ""))).lower()
        if status in ("done", "completed", "complete", "succeeded", "success") or _video_url(result):
            return result, submitted
        if status in ("failed", "expired", "error", "cancelled", "canceled"):
            raise RuntimeError(f"Grok 视频任务结束，状态为：{status}")
    detail = f"；最后一次轮询错误：{sanitize(str(last_error))}" if last_error else ""
    raise RuntimeError(f"Grok 视频任务等待超时{detail}")


def response_to_video(payload, client):
    url = _video_url(payload)
    if not url:
        raise RuntimeError("Grok 视频响应中没有视频 URL")
    data = client.get_media(url)
    try:
        from comfy_api.latest import InputImpl
        return InputImpl.VideoFromFile(io.BytesIO(data))
    except Exception as exc:
        raise RuntimeError("API 返回的视频无法载入 ComfyUI") from exc
