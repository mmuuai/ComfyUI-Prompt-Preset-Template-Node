import json

from .contracts import (
    ADDRESS_MODES, API_TYPES, CLAUDE_PROTOCOL, CUSTOM_MODEL_LABEL, GROK_IMAGE_MODELS, GROK_PROTOCOL,
    GROK_TEXT_MODELS, GROK_VIDEO_MODELS, LEGACY_MODELS, LEGACY_PROTOCOLS, MODELS, PRE_GROK_MODELS,
    PRE_GROK_PROTOCOLS, PRESET_BASE_URLS, PROTOCOLS, REQUEST_MODES,
    build_chat_payload, build_claude_payload, build_grok_image_payload, build_grok_text_payload,
    build_grok_video_payload, build_image_payload, build_responses_payload,
    model_id, resolve_image_protocol, resolve_mode, validate_selection,
)
from .anthropic_api import execute_claude
from .google_api import build_google_payload, execute_google, extract_google_text
from .grok_api import execute_grok_image, execute_grok_video, response_to_video
from .image_api import execute_image
from .media import collect_image_bytes, has_image_result, mask_to_png, response_to_batch, video_to_inline
from .prompt_templates import NO_TEMPLATE, compose_prompt, template_choices
from .security import SafeHttpClient, normalize_base_url, redact_response, sanitize
from .text_api import execute_text
from .ui_schema import canonicalize_ui_values, normalize_ui_values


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


def _required_inputs(with_templates, schema="current"):
    protocols = {"legacy": LEGACY_PROTOCOLS, "pre_grok": PRE_GROK_PROTOCOLS}.get(schema, PROTOCOLS)
    models = {"legacy": LEGACY_MODELS, "pre_grok": PRE_GROK_MODELS}.get(schema, MODELS)
    inputs = {
        "接口类型": _choice(API_TYPES),
        "基础地址": ("STRING", {"default": DEFAULT_BASE_URL, "multiline": False, "placeholder": "自定义类型必须填写公网 HTTPS 地址"}),
        "地址处理": _choice(ADDRESS_MODES),
        "密钥": ("STRING", {"default": "", "multiline": False, "password": True}),
        "请求协议": _choice(protocols), "请求模式": _choice(REQUEST_MODES),
        "模型": _choice(models, "OpenAI｜LLM｜GPT-5.6 Luna" if schema == "grouped" else models[0]),
        "自定义模型": ("STRING", {"default": "", "multiline": False, "placeholder": "仅在模型选择自定义时使用"}),
    }
    if with_templates:
        inputs["提示词模板"] = _choice(template_choices(), NO_TEMPLATE)
        inputs["系统提示词"] = ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False})
        inputs["提示词"] = ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False})
    else:
        inputs["提示词"] = ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False})
        inputs["系统提示词"] = ("STRING", {"default": "", "multiline": True, "dynamicPrompts": False})
    llm_inputs = {
        "温度": _float(1.0, 0.0, 2.0),
        "思考强度": _choice(("自动（模型默认）", "最少", "低", "中", "高", "极高", "最高")),
        "最大令牌数": _integer(MAX_OUTPUT_TOKENS, 1, MAX_OUTPUT_TOKENS),
    }
    llm_details = {
        "回答详细度（GPT）": _choice(("自动（模型默认）", "简洁", "标准", "详细")),
        "推理模式（统一响应）": _choice(("标准", "专业")),
    }
    image_inputs = {
        "图片分辨率": _choice(("1K", "2K", "4K")),
        "图片尺寸": _choice((
            "自动", "1024x1024", "1536x1024", "1024x1536", "1:1", "3:2", "2:3", "4:3", "3:4",
            "5:4", "4:5", "16:9", "9:16", "2:1", "1:2", "3:1", "1:3", "21:9", "9:21",
            "1:4", "1:8", "4:1", "8:1",
        )),
        "图片质量": _choice(("自动", "低", "中", "高", "标准", "高清")),
        "图片审核强度": _choice(("自动（上游默认）", "低")),
    }
    if schema == "grouped":
        inputs.update({f"LLM｜{key}": value for key, value in llm_inputs.items()})
        inputs.update({f"LLM｜{key}": value for key, value in llm_details.items()})
        inputs.update({
            "图片｜分辨率": image_inputs["图片分辨率"],
            "图片｜尺寸": image_inputs["图片尺寸"],
            "图片｜质量": image_inputs["图片质量"],
            "图片｜审核强度": image_inputs["图片审核强度"],
            "视频｜时长（秒）": _integer(5, 1, 15),
            "视频｜分辨率": _choice(("480p", "720p", "1080p")),
            "执行｜超时时间（秒，0不限）": _integer(DEFAULT_TIMEOUT_SECONDS, 0, 2147483647),
            "执行｜关键限制": _choice(KEY_LIMITS),
        })
        return inputs

    inputs.update(llm_inputs)
    if schema == "current":
        inputs.update({key: value for key, value in image_inputs.items() if key != "图片审核强度"})
        inputs.update(llm_details)
        inputs["图片审核强度"] = image_inputs["图片审核强度"]
        inputs["视频时长（秒）"] = _integer(5, 1, 15)
        inputs["视频分辨率"] = _choice(("480p", "720p", "1080p"))
    else:
        inputs.update({key: value for key, value in image_inputs.items() if key != "图片审核强度"})
        inputs.update(llm_details)
        inputs["图片审核强度"] = image_inputs["图片审核强度"]
    inputs["超时时间（秒，0不限）"] = _integer(DEFAULT_TIMEOUT_SECONDS, 0, 2147483647)
    inputs["关键限制"] = _choice(KEY_LIMITS)
    return inputs


class MmuuAIUniversalNode:
    API_NODE = True
    OUTPUT_NODE = True
    CATEGORY = "mmuuai/接口"
    FUNCTION = "execute"
    RETURN_TYPES = ("STRING", "IMAGE", "STRING", "VIDEO")
    RETURN_NAMES = ("文本", "图片", "原始响应", "视频")

    @classmethod
    def INPUT_TYPES(cls):
        inputs = _required_inputs(with_templates=True, schema="grouped")
        optional = {"遮罩": ("MASK",)}
        optional.update({f"视频{i}": ("VIDEO",) for i in range(1, 7)})
        optional.update({f"图片{i}": ("IMAGE",) for i in range(1, 17)})
        return {"required": inputs, "optional": optional}

    @classmethod
    def IS_CHANGED(cls, **kwargs):
        return float("nan")

    def execute(self, **ui_values):
        ui_values = canonicalize_ui_values(ui_values)
        api_key = ui_values["密钥"].strip()
        if not api_key:
            raise ValueError("密钥不能为空")
        v = normalize_ui_values(ui_values)
        v["提示词"] = compose_prompt(ui_values.get("提示词模板", NO_TEMPLATE), ui_values["提示词"])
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
                return (extract_google_text(result), image, self._raw(raw), None)
            if v["请求协议"] in ("聊天补全", "统一响应"):
                builder = build_chat_payload if v["请求协议"] == "聊天补全" else build_responses_payload
                text, result = execute_text(
                    client, base_url, v["请求协议"], builder(v, image_bytes), mode,
                    POLL_INTERVAL_SECONDS, max_wait,
                )
                return (text, None, self._raw(result), None)
            if v["请求协议"] == CLAUDE_PROTOCOL:
                text, result = execute_claude(client, base_url, build_claude_payload(v, image_bytes))
                return (text, None, self._raw(result), None)
            if v["请求协议"] == GROK_PROTOCOL:
                if v["模型"] in GROK_TEXT_MODELS or v.get("自定义模型", False):
                    text, result = execute_text(
                        client, base_url, "统一响应", build_grok_text_payload(v, image_bytes), "同步",
                        POLL_INTERVAL_SECONDS, max_wait,
                    )
                    return (text, None, self._raw(result), None)
                if v["模型"] in GROK_IMAGE_MODELS:
                    result = execute_grok_image(client, base_url, build_grok_image_payload(v, image_bytes), image_bytes)
                    return ("", response_to_batch(result, client), self._raw(result), None)
                if v["模型"] in GROK_VIDEO_MODELS:
                    result, submitted = execute_grok_video(
                        client, base_url, build_grok_video_payload(v, image_bytes),
                        POLL_INTERVAL_SECONDS, max_wait,
                    )
                    raw = {"已提交": submitted, "结果": result}
                    return ("", None, self._raw(raw), response_to_video(result, client))
                raise ValueError("无法判断自定义 Grok 模型属于文本、图片还是视频")
            result, submitted = execute_image(
                client, base_url, v["API 类型"], v["请求协议"], mode, build_image_payload(v),
                image_bytes or None, mask_to_png(mask_tensor), POLL_INTERVAL_SECONDS, max_wait,
            )
            raw = {"已提交": submitted, "结果": result} if submitted is not None else result
            return ("", response_to_batch(result, client), self._raw(raw), None)
        except Exception as exc:
            raise RuntimeError(f"mmuuai万能节点执行失败：{sanitize(str(exc))}") from exc

    @staticmethod
    def _raw(value):
        return json.dumps(redact_response(value), ensure_ascii=False, separators=(",", ":"))


class MmuuAIUniversalNodeLegacy(MmuuAIUniversalNode):
    DEPRECATED = True

    @classmethod
    def INPUT_TYPES(cls):
        optional = {"遮罩": ("MASK",)}
        optional.update({f"视频{i}": ("VIDEO",) for i in range(1, 7)})
        optional.update({f"图片{i}": ("IMAGE",) for i in range(1, 17)})
        return {"required": _required_inputs(with_templates=False, schema="legacy"), "optional": optional}

    RETURN_TYPES = ("STRING", "IMAGE", "STRING")
    RETURN_NAMES = ("文本", "图片", "原始响应")

    def execute(self, **ui_values):
        return super().execute(**ui_values)[:3]


class MmuuAIUniversalNodeV060Legacy(MmuuAIUniversalNode):
    DEPRECATED = True
    RETURN_TYPES = ("STRING", "IMAGE", "STRING")
    RETURN_NAMES = ("文本", "图片", "原始响应")

    @classmethod
    def INPUT_TYPES(cls):
        optional = {"遮罩": ("MASK",)}
        optional.update({f"视频{i}": ("VIDEO",) for i in range(1, 7)})
        optional.update({f"图片{i}": ("IMAGE",) for i in range(1, 17)})
        return {"required": _required_inputs(with_templates=True, schema="pre_grok"), "optional": optional}

    def execute(self, **ui_values):
        return super().execute(**ui_values)[:3]


class MmuuAIUniversalNodeV061Legacy(MmuuAIUniversalNode):
    DEPRECATED = True

    @classmethod
    def INPUT_TYPES(cls):
        optional = {"遮罩": ("MASK",)}
        optional.update({f"视频{i}": ("VIDEO",) for i in range(1, 7)})
        optional.update({f"图片{i}": ("IMAGE",) for i in range(1, 17)})
        return {"required": _required_inputs(with_templates=True, schema="current"), "optional": optional}
