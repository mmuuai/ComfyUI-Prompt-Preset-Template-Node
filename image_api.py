import time

import requests

from .media import as_data_uri, multipart_images
from .security import join_api_url, sanitize, url_path_segment
from .text_api import read_json, read_sse


def _task_id(value):
    if isinstance(value, dict):
        for key in ("task_id", "taskId", "request_id", "requestId", "job_id", "jobId", "id"):
            if isinstance(value.get(key), str) and value[key]:
                return value[key]
        for child in value.values():
            found = _task_id(child)
            if found:
                return found
    if isinstance(value, list):
        for child in value:
            found = _task_id(child)
            if found:
                return found
    return None


def _status(value):
    if not isinstance(value, dict):
        return ""
    for key in ("status", "state", "task_status", "taskStatus"):
        direct = value.get(key)
        if direct is not None:
            return str(direct).lower()
    if value.get("done") is True or value.get("finished") is True:
        return "completed"
    for child in value.values():
        status = _status(child)
        if status:
            return status
    return ""


def _has_images(value):
    if isinstance(value, dict):
        if any(key in value for key in ("b64_json", "image_url")):
            return True
        if "url" in value and isinstance(value["url"], (str, list)):
            return True
        return any(_has_images(child) for child in value.values())
    return isinstance(value, list) and any(_has_images(child) for child in value)


def _failure_detail(value):
    if isinstance(value, dict):
        for key in ("message", "fail_reason", "failure_reason", "error_message"):
            detail = value.get(key)
            if isinstance(detail, str) and detail.strip():
                return sanitize(detail.strip())
        error = value.get("error")
        if isinstance(error, str) and error.strip():
            return sanitize(error.strip())
        for child in value.values():
            detail = _failure_detail(child)
            if detail:
                return detail
    elif isinstance(value, list):
        for child in value:
            detail = _failure_detail(child)
            if detail:
                return detail
    return ""


def _post_image(client, url, payload, protocol, images, mask, stream):
    if protocol == "图片编辑" and images is not None:
        files = multipart_images(images, mask)
        data = {key: str(value).lower() if isinstance(value, bool) else str(value) for key, value in payload.items()}
        response = client.request("POST", url, files=files, data=data, stream=stream)
    else:
        response = client.request("POST", url, json_body=payload, stream=stream)
    return read_sse(response) if stream else read_json(response)


def _poll(client, url, interval, max_wait):
    deadline = None if max_wait is None else time.monotonic() + max_wait
    last_error = None
    while deadline is None or time.monotonic() < deadline:
        time.sleep(interval)
        try:
            result = read_json(client.request("GET", url))
        except (RuntimeError, requests.RequestException) as exc:
            last_error = exc
            continue
        status = _status(result)
        if status in ("completed", "complete", "succeeded", "success", "done", "finished") or _has_images(result):
            return result
        if status in ("failed", "error", "cancelled", "canceled"):
            detail = _failure_detail(result)
            raise RuntimeError(f"异步图片任务失败：{detail}" if detail else "异步图片任务失败")
    detail = f"；最后一次轮询错误：{last_error}" if last_error else ""
    raise RuntimeError(f"异步图片任务等待超时{detail}")


def execute_image(client, base_url, api_type, protocol, mode, payload, images, mask, interval, max_wait):
    edit = protocol == "图片编辑"
    if api_type == "APIMart":
        if edit:
            payload["image_urls"] = [as_data_uri(item) for item in images]
            if mask is not None:
                payload["mask_url"] = as_data_uri(mask)
        submitted = _post_image(client, join_api_url(base_url, "images/generations"), payload, "图片生成", None, None, False)
        task_id = _task_id(submitted)
        if not task_id:
            raise RuntimeError("APIMart 提交响应中没有任务编号")
        return _poll(client, join_api_url(base_url, f"tasks/{url_path_segment(task_id)}"), interval, max_wait), submitted

    action = "edits" if edit else "generations"
    suffix = "/async" if mode == "异步" else ""
    streaming = payload.get("stream") is True
    result = _post_image(client, join_api_url(base_url, f"images/{action}{suffix}"), payload, protocol, images, mask, streaming)
    if mode == "同步":
        return result, None
    task_id = _task_id(result)
    if not task_id:
        raise RuntimeError("异步图片提交响应中没有任务编号")
    final = _poll(client, join_api_url(base_url, f"images/tasks/{url_path_segment(task_id)}"), interval, max_wait)
    return final, result
