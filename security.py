import ipaddress
import json
import re
import socket
import time
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

import requests


MAX_JSON_BYTES = 128 * 1024 * 1024
MAX_IMAGE_BYTES = 100 * 1024 * 1024
MAX_IMAGE_REDIRECTS = 3
_TOKEN = re.compile(r"(?i)(bearer\s+|api[_-]?key[\"']?\s*[:=]\s*[\"']?)([^\s\"']+)")
_SK = re.compile(r"\bsk-[A-Za-z0-9_-]{8,}\b")
_GOOGLE_KEY = re.compile(r"\bAQ\.[A-Za-z0-9_-]{8,}\b")
_DATA_URI = re.compile(r"data:image/[^;]+;base64,[A-Za-z0-9+/=]+")
_PROXY_FAKE_NETWORK = ipaddress.ip_network("198.18.0.0/15")
_TRUSTED_PROXY_HOSTS = frozenset((
    "api.mmuu.uk", "api.apimart.ai", "generativelanguage.googleapis.com", "getapib.org", "upload.apimart.ai",
))


def _is_forbidden_ip(value):
    ip = ipaddress.ip_address(value)
    return not ip.is_global


def _is_trusted_proxy_fake_ip(host, value):
    return host in _TRUSTED_PROXY_HOSTS and ipaddress.ip_address(value) in _PROXY_FAKE_NETWORK


def validate_public_https_url(url, resolve=True, allow_query=False):
    parts = urlsplit(url)
    if parts.scheme.lower() != "https" or not parts.hostname:
        raise ValueError("URL 必须使用公网 HTTPS")
    if parts.username or parts.password or parts.fragment or (parts.query and not allow_query):
        raise ValueError("URL 不允许包含账号、片段或未授权的查询参数")
    host = parts.hostname.rstrip(".").lower()
    if host == "localhost" or host.endswith((".localhost", ".local")):
        raise ValueError("URL 不允许指向本机或局域网")
    try:
        if _is_forbidden_ip(host):
            raise ValueError("URL 不允许指向内网、保留或非全局 IP")
    except ValueError as exc:
        if "does not appear" not in str(exc):
            raise
    if resolve:
        try:
            addresses = {item[4][0] for item in socket.getaddrinfo(host, parts.port or 443, type=socket.SOCK_STREAM)}
        except socket.gaierror as exc:
            raise ValueError("URL 域名解析失败") from exc
        if not addresses or any(
            _is_forbidden_ip(address) and not _is_trusted_proxy_fake_ip(host, address) for address in addresses
        ):
            raise ValueError("URL 域名解析到了非公网地址")
    return urlunsplit(("https", parts.netloc, parts.path or "/", parts.query if allow_query else "", ""))


def normalize_base_url(value, preset, version="v1", append_version=True):
    raw = (value or preset or "").strip().rstrip("/")
    if not raw:
        raise ValueError("自定义接口类型必须填写基础地址")
    parts = urlsplit(raw)
    path = parts.path.rstrip("/")
    suffix = "/" + version.strip("/")
    if append_version and not path.endswith(suffix):
        path += suffix
    normalized = urlunsplit((parts.scheme, parts.netloc, path, parts.query, parts.fragment))
    return validate_public_https_url(normalized, allow_query=True)


def join_api_url(base_url, endpoint):
    parts = urlsplit(base_url)
    path = f"{parts.path.rstrip('/')}/{endpoint.lstrip('/')}"
    return validate_public_https_url(
        urlunsplit((parts.scheme, parts.netloc, path, parts.query, "")), resolve=False, allow_query=True,
    )


def url_path_segment(value):
    return quote(str(value), safe="")


def sanitize(value):
    text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)
    text = _TOKEN.sub(lambda m: m.group(1) + "[REDACTED]", text)
    text = _SK.sub("[REDACTED]", text)
    text = _GOOGLE_KEY.sub("[REDACTED]", text)
    return _DATA_URI.sub("[IMAGE_DATA_REMOVED]", text)


def redact_response(value):
    if isinstance(value, dict):
        return {
            key: "[MEDIA_DATA_REMOVED]"
            if key in ("b64_json", "b64") or (key == "data" and value.get("type") in ("image", "video", "audio"))
            else redact_response(child)
            for key, child in value.items()
        }
    if isinstance(value, list):
        return [redact_response(child) for child in value]
    if isinstance(value, str):
        return sanitize(value)
    return value


class SafeHttpClient:
    def __init__(self, api_key, timeout, auth_mode="bearer"):
        self.timeout = timeout
        self.headers = {"x-goog-api-key": api_key} if auth_mode == "google" else {"Authorization": f"Bearer {api_key}"}
        self.session = requests.Session()

    def request(self, method, url, *, json_body=None, files=None, data=None, params=None, headers=None, stream=False, image=False, authenticated=True, allow_query=True, allow_redirect_response=False):
        validate_public_https_url(url, allow_query=allow_query)
        request_headers = dict(self.headers) if authenticated else {}
        request_headers.update(headers or {})
        try:
            response = self.session.request(
                method, url, headers=request_headers, json=json_body, files=files, data=data, params=params,
                timeout=self.timeout, allow_redirects=False, stream=True,
            )
        except requests.RequestException as exc:
            if method.upper() == "POST":
                raise RuntimeError("提交连接中断，结果未知；为避免重复扣费，本节点不会自动重发") from exc
            raise RuntimeError(f"GET 请求失败：{sanitize(str(exc))}") from exc
        if 300 <= response.status_code < 400:
            if allow_redirect_response:
                return response
            response.close()
            raise RuntimeError("服务端返回重定向；为保护密钥已拒绝跟随")
        if response.status_code >= 400:
            chunks, total = [], 0
            for chunk in response.iter_content(1024):
                remaining = 2000 - total
                if remaining <= 0:
                    break
                chunks.append(chunk[:remaining])
                total += len(chunk[:remaining])
            snippet = sanitize(b"".join(chunks).decode("utf-8", errors="replace"))
            response.close()
            raise RuntimeError(f"API 返回 HTTP {response.status_code}: {snippet}")
        limit = MAX_IMAGE_BYTES if image else MAX_JSON_BYTES
        if not stream:
            length = int(response.headers.get("content-length", "0") or 0)
            if length > limit:
                response.close()
                raise RuntimeError("响应体超过安全大小限制")
        return response

    def get_image(self, url):
        last_error = None
        for attempt in range(3):
            response = None
            try:
                current_url = url
                for redirect_count in range(MAX_IMAGE_REDIRECTS + 1):
                    response = self.request(
                        "GET", current_url, stream=True, image=True, authenticated=False, allow_query=True,
                        allow_redirect_response=True,
                        headers={"Accept": "image/*", "User-Agent": "mmuuai-universal-node/0.5"},
                    )
                    if not 300 <= response.status_code < 400:
                        break
                    if redirect_count == MAX_IMAGE_REDIRECTS:
                        raise RuntimeError("图片下载重定向次数超过 3 次")
                    location = response.headers.get("location")
                    if not location:
                        raise RuntimeError("图片下载重定向缺少 Location")
                    next_url = urljoin(current_url, location)
                    validate_public_https_url(next_url, allow_query=True)
                    response.close()
                    response = None
                    current_url = next_url
                chunks, total = [], 0
                for chunk in response.iter_content(64 * 1024):
                    total += len(chunk)
                    if total > MAX_IMAGE_BYTES:
                        raise RuntimeError("单张图片超过 100 MB 限制")
                    chunks.append(chunk)
                return b"".join(chunks)
            except (RuntimeError, requests.RequestException) as exc:
                if "超过 100 MB" in str(exc):
                    raise
                last_error = exc
            finally:
                if response is not None:
                    response.close()
            if attempt < 2:
                time.sleep(2 ** attempt)
        raise RuntimeError(f"图片下载连续失败：{sanitize(str(last_error))}") from last_error

    def get_media(self, url):
        last_error = None
        for attempt in range(3):
            response = None
            try:
                current_url = url
                for redirect_count in range(MAX_IMAGE_REDIRECTS + 1):
                    response = self.request(
                        "GET", current_url, stream=True, authenticated=False, allow_query=True,
                        allow_redirect_response=True,
                        headers={"Accept": "video/*,application/octet-stream", "User-Agent": "mmuuai-universal-node/0.7"},
                    )
                    if not 300 <= response.status_code < 400:
                        break
                    if redirect_count == MAX_IMAGE_REDIRECTS:
                        raise RuntimeError("媒体下载重定向次数超过 3 次")
                    location = response.headers.get("location")
                    if not location:
                        raise RuntimeError("媒体下载重定向缺少 Location")
                    next_url = urljoin(current_url, location)
                    validate_public_https_url(next_url, allow_query=True)
                    response.close()
                    response = None
                    current_url = next_url
                return b"".join(response.iter_content(1024 * 1024))
            except (RuntimeError, requests.RequestException) as exc:
                last_error = exc
            finally:
                if response is not None:
                    response.close()
            if attempt < 2:
                time.sleep(2 ** attempt)
        raise RuntimeError(f"媒体下载连续失败：{sanitize(str(last_error))}") from last_error
