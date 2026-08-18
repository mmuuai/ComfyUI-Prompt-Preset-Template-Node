import json

from .contracts import (
    ADDRESS_MODES, API_TYPES, CUSTOM_MODEL_LABEL, MODELS, PRESET_BASE_URLS, PROTOCOLS, REQUEST_MODES,
    build_chat_payload, build_image_payload, build_responses_payload,
    model_id, resolve_image_protocol, resolve_mode, validate_selection,
)
from .google_api import build_google_payload, execute_google, extract_google_text
from .image_api import execute_image
from .media import collect_image_bytes, has_image_result, mask_to_png, response_to_batch, video_to_inline
from .security import SafeHttpClient, normalize_base_url, redact_response, sanitize
from .text_api import execute_text
from .ui_schema import normalize_ui_values


CONNECT_TIMEOUT_SECONDS = 30
DEFAULT_TIMEOUT_SECONDS = 600
MAX_OUTPUT_TOKENS = 128000
POLL_INTERVAL_SECONDS = 4.0
DEFAULT_BASE_URL = "https://mmuu.ai"
KEY_LIMITS = ("连接30秒 | 图片16张 | 视频6个 | 单图100MB | 响应128MB | POST不重试",)


def _choice(values, default=None):
    return (tuple(values), {"default": default or values[0]})


def _float(default, minimum, maximum, step=0.01):
    return ("FLOAT", {"default": default, "min": minimum, "max": maximum, "step": step})


def _integer(default, minimum, maximum):
    return ("INT", {"default": default, "min": minimum, "max": maximum, "step": 1})


def _runtime_timeouts(seconds):
    wait_seconds = None if int(seconds) == 0 else int(seconds)
    return (CONNECT_TIMEOUT_SECONDS, wait_seconds), wait_seconds


class MmuuAIUniversalNode:
    API_NODE = True
    OUTPUT_NODE = True
    CATEGORY = "mmuuai/接口"
    FUNCTION = "execute"
    RETURN_TYPES = ("STRING", "IMAGE", "STRING")
    RETURN_NAMES = ("文本", "图片", "原始响应")

    @classmethod
    def INPUT_TYPES(cls):
        inputs = {
            "接口类型": _choice(API_TYPES),
            "基础地址": ("STRING", {"default": DEFAULT_BASE_URL, "multiline": False, "placeholder": "自定义类型必须填写公网 HTTPS 地址"}),
            "地址处理": _choice(ADDRESS_MODES),
            "密钥": ("STRING", {"default": "", "multiline": False, "password": True}),
            "请求协议": _choice(PROTOCOLS), "请求模式": _choice(REQUEST_MODES), "模型": _choice(MODELS),
            "自定义模型": ("STRING", {"default": "", "multiline": False, "placeholder": "仅在模型选择自定义时使用"}),
            "提示词": ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False}),
            "系统提示词": ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False}),
            "温度": _float(1.0, 0.0, 2.0),
            "思考强度": _choice(("自动（模型默认）", "最少", "低", "中", "高", "极高", "最高")),
            "最大令牌数": _integer(MAX_OUTPUT_TOKENS, 1, MAX_OUTPUT_TOKENS),
            "图片分辨率": _choice(("1K", "2K", "4K")),
            "图片尺寸": _choice((
                "自动", "1024x1024", "1536x1024", "1024x1536", "1:1", "3:2", "2:3", "4:3", "3:4",
                "5:4", "4:5", "16:9", "9:16", "2:1", "1:2", "3:1", "1:3", "21:9", "9:21",
                "1:4", "1:8", "4:1", "8:1",
            )),
            "图片质量": _choice(("自动", "低", "中", "高", "标准", "高清")),
            "超时时间（秒，0不限）": _integer(DEFAULT_TIMEOUT_SECONDS, 0, 2147483647),
            "关键限制": _choice(KEY_LIMITS),
            "回答详细度（GPT）": _choice(("自动（模型默认）", "简洁", "标准", "详细")),
            "推理模式（统一响应）": _choice(("标准", "专业")),
            "图片审核强度": _choice(("自动（上游默认）", "低")),
        }
        optional = {"遮罩": ("MASK",)}
        optional.update({f"视频{i}": ("VIDEO",) for i in range(1, 7)})
        optional.update({f"图片{i}": ("IMAGE",) for i in range(1, 17)})
        return {"required": inputs, "optional": optional}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def execute(self, **ui_values):
        api_key = ui_values["密钥"].strip()
        if not api_key:
            raise ValueError("密钥不能为空")
        if not ui_values["提示词"].strip():
            raise ValueError("提示词不能为空")
        v = normalize_ui_values(ui_values)
        v["API 类型"] = ui_values["接口类型"]
        selected_model = v["模型"]
        v["自定义模型"] = selected_model == CUSTOM_MODEL_LABEL
        v["模型"] = model_id(selected_model, ui_values["自定义模型"])
        image_inputs = [ui_values[f"图片{i}"] for i in range(1, 17) if ui_values.get(f"图片{i}") is not None]
        image_bytes = collect_image_bytes(image_inputs)
        videos = [ui_values[f"视频{i}"] for i in range(1, 7) if ui_values.get(f"视频{i}") is not None]
        mask_tensor = ui_values.get("遮罩")
        v["请求协议"] = resolve_image_protocol(v["请求协议"], len(image_bytes), mask_tensor is not None)
        validate_selection(v, len(image_bytes), mask_tensor is not None, len(videos))
        mode = resolve_mode(v["API 类型"], v["请求协议"], v["请求模式"])
        is_google = v["API 类型"] == "谷歌官网"
        version = "v1beta" if is_google else "v1"
        base_input = ui_values["基础地址"].strip()
        if base_input.rstrip("/") == DEFAULT_BASE_URL:
            base_input = ""
        append_version = ui_values["地址处理"] == ADDRESS_MODES[0]
        base_url = normalize_base_url(base_input, PRESET_BASE_URLS.get(v["API 类型"]), version, append_version)
        request_timeout, max_wait = _runtime_timeouts(ui_values.get("超时时间（秒，0不限）", DEFAULT_TIMEOUT_SECONDS))
        client = SafeHttpClient(api_key, request_timeout, "google" if is_google else "bearer")
        try:
            if is_google:
                video_parts = [video_to_inline(video) for video in videos]
                payload = build_google_payload(v, image_bytes, video_parts, mode)
                result, submitted = execute_google(client, base_url, payload, mode, POLL_INTERVAL_SECONDS, max_wait)
                raw = {"已提交": submitted, "结果": result} if submitted is not None else result
                image = response_to_batch(result, client) if has_image_result(result) else None
                return (extract_google_text(result), image, self._raw(raw))
            if v["请求协议"] in ("聊天补全", "统一响应"):
                builder = build_chat_payload if v["请求协议"] == "聊天补全" else build_responses_payload
                text, result = execute_text(
                    client, base_url, v["请求协议"], builder(v, image_bytes), mode,
                    POLL_INTERVAL_SECONDS, max_wait,
                )
                return (text, None, self._raw(result))
            result, submitted = execute_image(
                client, base_url, v["API 类型"], v["请求协议"], mode, build_image_payload(v),
                image_bytes or None, mask_to_png(mask_tensor), POLL_INTERVAL_SECONDS, max_wait,
            )
            raw = {"已提交": submitted, "结果": result} if submitted is not None else result
            return ("", response_to_batch(result, client), self._raw(raw))
        except Exception as exc:
            raise RuntimeError(f"mmuuai万能节点执行失败：{sanitize(str(exc))}") from exc

    @staticmethod
    def _raw(value):
        return json.dumps(redact_response(value), ensure_ascii=False, separators=(",", ":"))
