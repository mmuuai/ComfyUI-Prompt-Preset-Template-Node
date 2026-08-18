import base64


API_TYPES = ("mmuu.uk", "APIMart", "Sub2API 自定义", "New API 自定义", "谷歌官网")
ADDRESS_MODES = ("自动补全版本路径", "保留填写路径")
IMAGE_AUTO_PROTOCOL = "图片生成/编辑（自动）"
CLAUDE_PROTOCOL = "Claude 消息"
GROK_PROTOCOL = "Grok 通用"
LEGACY_PROTOCOLS = ("聊天补全", "统一响应", IMAGE_AUTO_PROTOCOL, "谷歌交互")
PRE_GROK_PROTOCOLS = LEGACY_PROTOCOLS + (CLAUDE_PROTOCOL,)
PROTOCOLS = PRE_GROK_PROTOCOLS + (GROK_PROTOCOL,)
REQUEST_MODES = ("自动（同步优先）", "同步", "异步")
CUSTOM_MODEL_LABEL = "自定义模型（使用下方字段）"

LEGACY_MODEL_IDS = {
    "GPT-5.6": "gpt-5.6", "GPT-5.6 Sol": "gpt-5.6-sol", "GPT-5.6 Terra": "gpt-5.6-terra",
    "GPT-5.6 Luna": "gpt-5.6-luna", "GPT Image 2（普通渠道）": "gpt-image-2",
    "GPT Image 2（APIMart 官方渠道）": "gpt-image-2-official",
    "Gemini 3.7 Flash（最新稳定版）": "gemini-3.7-flash",
    "Gemini 3.6 Flash（稳定版）": "gemini-3.6-flash",
    "Gemini 3.5 Flash（稳定版）": "gemini-3.5-flash",
    "Gemini 3.5 Flash-Lite（轻量版）": "gemini-3.5-flash-lite",
    "Gemini 3.1 Pro（预览版）": "gemini-3.1-pro-preview",
    "Nano Banana Pro（专业图像）": "gemini-3-pro-image",
    "Nano Banana 2（图像）": "gemini-3.1-flash-image",
    "Nano Banana 2 Lite（轻量图像）": "gemini-3.1-flash-lite-image",
}
CLAUDE_MODEL_IDS = {
    "Claude Fable 5（最高能力）": "claude-fable-5",
    "Claude Opus 5（复杂任务）": "claude-opus-5",
    "Claude Sonnet 5（速度与能力平衡）": "claude-sonnet-5",
    "Claude Opus 4.8": "claude-opus-4-8",
    "Claude Opus 4.7": "claude-opus-4-7",
    "Claude Opus 4.6": "claude-opus-4-6",
    "Claude Opus 4.5": "claude-opus-4-5-20251101",
    "Claude Sonnet 4.6": "claude-sonnet-4-6",
    "Claude Sonnet 4.5": "claude-sonnet-4-5-20250929",
    "Claude Haiku 4.5（高速）": "claude-haiku-4-5-20251001",
}
GROK_MODEL_IDS = {
    "Grok 4.6（最新旗舰）": "grok-4.6",
    "Grok 4.5": "grok-4.5",
    "Grok 4.3": "grok-4.3",
    "Grok 4.20 0309（推理）": "grok-4.20-0309-reasoning",
    "Grok 4.20 0309（非推理）": "grok-4.20-0309-non-reasoning",
    "Grok 4.20 0309（多智能体）": "grok-4.20-multi-agent-0309",
    "Grok 3 Mini": "grok-3-mini",
    "Grok 3 Mini Fast": "grok-3-mini-fast",
    "Grok Build 0.1": "grok-build-0.1",
    "Grok Composer 2.5 Fast": "grok-composer-2.5-fast",
    "Grok Imagine Image": "grok-imagine-image",
    "Grok Imagine Image Quality": "grok-imagine-image-quality",
    "Grok Imagine Video 1.5": "grok-imagine-video-1.5",
    "Grok Imagine Video 1.5 Preview": "grok-imagine-video-1.5-preview",
    "Grok Imagine Video": "grok-imagine-video",
}
PRE_GROK_MODEL_IDS = {**LEGACY_MODEL_IDS, **CLAUDE_MODEL_IDS}
PLAIN_MODEL_IDS = {**PRE_GROK_MODEL_IDS, **GROK_MODEL_IDS}
LEGACY_MODELS = tuple(LEGACY_MODEL_IDS) + (CUSTOM_MODEL_LABEL,)
PRE_GROK_MODELS = tuple(PRE_GROK_MODEL_IDS) + (CUSTOM_MODEL_LABEL,)
OPENAI_MODELS = frozenset(value for value in PLAIN_MODEL_IDS.values() if value.startswith("gpt-"))
OPENAI_IMAGE_MODELS = frozenset(("gpt-image-2", "gpt-image-2-official"))
GOOGLE_MODELS = frozenset(value for value in PLAIN_MODEL_IDS.values() if value.startswith("gemini-"))
CLAUDE_MODELS = frozenset(CLAUDE_MODEL_IDS.values())
GROK_MODELS = frozenset(GROK_MODEL_IDS.values())
GROK_IMAGE_MODELS = frozenset(("grok-imagine-image", "grok-imagine-image-quality"))
GROK_VIDEO_MODELS = frozenset((
    "grok-imagine-video", "grok-imagine-video-1.5", "grok-imagine-video-1.5-preview",
))
GROK_TEXT_MODELS = GROK_MODELS - GROK_IMAGE_MODELS - GROK_VIDEO_MODELS
CLAUDE_EFFORT_MODELS = frozenset((
    "claude-fable-5", "claude-opus-5", "claude-sonnet-5", "claude-opus-4-8",
    "claude-opus-4-7", "claude-opus-4-6", "claude-opus-4-5-20251101", "claude-sonnet-4-6",
))
GOOGLE_IMAGE_MODELS = frozenset(("gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image"))
GOOGLE_NO_SAMPLING_MODELS = frozenset(("gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"))

IMAGE_MODELS = OPENAI_IMAGE_MODELS | GOOGLE_IMAGE_MODELS | GROK_IMAGE_MODELS
VIDEO_MODELS = GROK_VIDEO_MODELS


def _model_platform(value):
    if value.startswith("gpt-"):
        return "OpenAI"
    if value.startswith("gemini-"):
        return "Google"
    if value.startswith("claude-"):
        return "Anthropic"
    if value.startswith("grok-"):
        return "xAI"
    raise ValueError(f"无法识别模型平台：{value}")


def _categorized_model_ids(include_platform):
    grouped = {}
    categories = (("LLM", None), ("图片", IMAGE_MODELS), ("视频", VIDEO_MODELS))
    for model_type, accepted in categories:
        for label, value in PLAIN_MODEL_IDS.items():
            belongs = value not in IMAGE_MODELS | VIDEO_MODELS if accepted is None else value in accepted
            if belongs:
                prefix = f"{_model_platform(value)}｜{model_type}" if include_platform else model_type
                grouped[f"{prefix}｜{label}"] = value
    return grouped


LEGACY_CATEGORIZED_MODEL_IDS = _categorized_model_ids(include_platform=False)
CATEGORIZED_MODEL_IDS = _categorized_model_ids(include_platform=True)
MODEL_IDS = {**PLAIN_MODEL_IDS, **LEGACY_CATEGORIZED_MODEL_IDS, **CATEGORIZED_MODEL_IDS}
MODELS = tuple(CATEGORIZED_MODEL_IDS) + (CUSTOM_MODEL_LABEL,)
PRESET_BASE_URLS = {
    "mmuu.uk": "https://api.mmuu.uk/v1", "APIMart": "https://api.apimart.ai/v1",
    "谷歌官网": "https://generativelanguage.googleapis.com/v1beta",
}
def model_id(label, custom_model=""):
    if label == CUSTOM_MODEL_LABEL:
        value = custom_model.strip()
        if not value:
            raise ValueError("选择自定义模型时必须填写自定义模型 ID")
        return value
    return MODEL_IDS.get(label, label)


def resolve_image_protocol(protocol, image_count, has_mask):
    if protocol == IMAGE_AUTO_PROTOCOL:
        return "图片编辑" if image_count or has_mask else "图片生成"
    return protocol


def resolve_mode(api_type, protocol, requested):
    if protocol in ("聊天补全", CLAUDE_PROTOCOL, GROK_PROTOCOL):
        supported = {"同步"}
    elif protocol == "统一响应":
        supported = {"同步", "异步"}
    elif protocol == "谷歌交互":
        supported = {"同步", "异步"}
    elif api_type == "APIMart":
        supported = {"异步"}
    elif api_type in ("mmuu.uk", "Sub2API 自定义"):
        supported = {"同步", "异步"}
    else:
        supported = {"同步"}
    if requested == REQUEST_MODES[0]:
        return "同步" if "同步" in supported else "异步"
    if requested not in supported:
        raise ValueError(f"{api_type} 的{protocol}不支持强制{requested}模式")
    return requested


def validate_selection(v, image_count, has_mask, video_count):
    protocol, model, api_type = v["请求协议"], v["模型"], v["API 类型"]
    is_google = api_type == "谷歌官网"
    if is_google != (protocol == "谷歌交互"):
        raise ValueError("谷歌官网只能使用谷歌交互协议，其他接口类型不能使用该协议")
    is_claude = protocol == CLAUDE_PROTOCOL
    is_grok = protocol == GROK_PROTOCOL
    if is_claude and api_type not in ("mmuu.uk", "Sub2API 自定义"):
        raise ValueError("Claude 消息协议目前只适用于 mmuu.uk 或 Sub2API 自定义")
    if is_grok and api_type not in ("mmuu.uk", "Sub2API 自定义"):
        raise ValueError("Grok 通用协议目前只适用于 mmuu.uk 或 Sub2API 自定义")
    custom_model = v.get("自定义模型", False)
    if is_google and not custom_model and model not in GOOGLE_MODELS:
        raise ValueError("谷歌官网只能选择 Gemini 或 Nano Banana 模型")
    if not is_google and not custom_model and model not in OPENAI_MODELS | CLAUDE_MODELS | GROK_MODELS:
        raise ValueError("当前接口类型只能选择 GPT、GPT Image、Claude 或 Grok 模型")
    if is_claude and not custom_model and model not in CLAUDE_MODELS:
        raise ValueError("Claude 消息协议只能选择 Claude 模型")
    if not is_claude and model in CLAUDE_MODELS:
        raise ValueError("Claude 模型必须使用 Claude 消息协议")
    if is_grok and not custom_model and model not in GROK_MODELS:
        raise ValueError("Grok 通用协议只能选择 Grok 模型")
    if not is_grok and model in GROK_MODELS:
        raise ValueError("Grok 模型必须使用 Grok 通用协议")
    if video_count and not is_google:
        raise ValueError("视频输入目前只适用于谷歌官网；Grok 视频生成可使用提示词或输入图片")
    if is_google:
        if has_mask:
            raise ValueError("谷歌交互协议不支持遮罩")
        return
    if is_claude:
        if has_mask:
            raise ValueError("Claude 图片理解不支持遮罩")
        return
    if is_grok:
        if has_mask:
            raise ValueError("Grok 通用协议暂不使用遮罩输入")
        return

    is_image = protocol in ("图片生成", "图片编辑")
    if is_image and not custom_model and model not in OPENAI_IMAGE_MODELS:
        raise ValueError("图片协议只能使用 GPT Image 2")
    if not is_image and model in OPENAI_IMAGE_MODELS:
        raise ValueError("文本协议不能使用 GPT Image 2")
    if model == "gpt-image-2-official" and api_type != "APIMart":
        raise ValueError("GPT Image 2 官方渠道模型只适用于 APIMart")
    if protocol == "图片编辑" and image_count == 0:
        raise ValueError("图片编辑必须至少连接一张输入图片")
    if has_mask and protocol != "图片编辑":
        raise ValueError("遮罩只用于图片编辑")


def _image_data_uri(data):
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def _openai_reasoning_effort(value):
    return "none" if value == "minimal" else value


def build_chat_payload(v, images=None):
    messages = []
    if v["系统提示词"].strip():
        messages.append({"role": "system", "content": v["系统提示词"]})
    content = v["提示词"]
    if images:
        content = [{"type": "text", "text": v["提示词"]}]
        content.extend({"type": "image_url", "image_url": {"url": _image_data_uri(data)}} for data in images)
    messages.append({"role": "user", "content": content})
    payload = {
        "model": v["模型"], "messages": messages, "temperature": v["temperature"],
        "max_completion_tokens": v["max_tokens"],
    }
    if v["thinking_level"] != "auto":
        payload["reasoning_effort"] = _openai_reasoning_effort(v["thinking_level"])
    if v["verbosity"] != "auto":
        payload["verbosity"] = v["verbosity"]
    return payload


def build_responses_payload(v, images=None):
    input_value = v["提示词"]
    if images:
        content = [{"type": "input_text", "text": v["提示词"]}]
        content.extend({"type": "input_image", "image_url": _image_data_uri(data)} for data in images)
        input_value = [{"role": "user", "content": content}]
    payload = {
        "model": v["模型"], "input": input_value, "temperature": v["temperature"],
        "max_output_tokens": v["max_tokens"],
    }
    if v["系统提示词"].strip():
        payload["instructions"] = v["系统提示词"]
    reasoning = {}
    if v["thinking_level"] != "auto":
        reasoning["effort"] = _openai_reasoning_effort(v["thinking_level"])
    if v["reasoning_mode"] == "pro":
        reasoning["mode"] = "pro"
    if reasoning:
        payload["reasoning"] = reasoning
    if v["verbosity"] != "auto":
        payload["text"] = {"verbosity": v["verbosity"]}
    return payload


def build_claude_payload(v, images=None):
    content = v["提示词"]
    if images:
        content = []
        for data in images:
            content.append({
                "type": "image",
                "source": {
                    "type": "base64", "media_type": "image/png",
                    "data": base64.b64encode(data).decode("ascii"),
                },
            })
        content.append({"type": "text", "text": v["提示词"]})
    payload = {
        "model": v["模型"], "max_tokens": v["max_tokens"],
        "messages": [{"role": "user", "content": content}],
        "temperature": v["temperature"],
    }
    if v["系统提示词"].strip():
        payload["system"] = v["系统提示词"]
    if v["thinking_level"] != "auto" and v["模型"] in CLAUDE_EFFORT_MODELS:
        effort = "low" if v["thinking_level"] == "minimal" else v["thinking_level"]
        payload["output_config"] = {"effort": effort}
    return payload


def build_grok_text_payload(v, images=None):
    content = v["提示词"]
    if images:
        content = [{"type": "input_text", "text": v["提示词"]}]
        content.extend({"type": "input_image", "image_url": _image_data_uri(data)} for data in images)
    inputs = []
    if v["系统提示词"].strip():
        inputs.append({"role": "system", "content": v["系统提示词"]})
    inputs.append({"role": "user", "content": content})
    return {"model": v["模型"], "input": inputs, "max_output_tokens": v["max_tokens"]}


def build_grok_image_payload(v, images=None):
    payload = {"model": v["模型"], "prompt": v["提示词"], "n": 1}
    if v["size"] != "auto":
        payload["aspect_ratio"] = v["size"]
    if v["resolution"] in ("1k", "2k"):
        payload["resolution"] = v["resolution"]
    if images:
        refs = [{"type": "image_url", "url": _image_data_uri(data)} for data in images]
        if len(refs) == 1:
            payload["image"] = refs[0]
        else:
            payload["images"] = refs
    return payload


def build_grok_video_payload(v, images=None):
    payload = {
        "model": v["模型"], "prompt": v["提示词"],
        "duration": v["video_duration"], "resolution": v["video_resolution"],
    }
    if v["size"] != "auto":
        payload["aspect_ratio"] = v["size"]
    if images:
        refs = [{"type": "image_url", "url": _image_data_uri(data)} for data in images]
        if len(refs) == 1:
            payload["image"] = refs[0]
        else:
            payload["reference_images"] = refs
    return payload


def build_image_payload(v):
    prompt = v["提示词"]
    if v["API 类型"] in ("mmuu.uk", "Sub2API 自定义") and ":" in v["size"]:
        prompt += f"\n\n输出画布宽高比必须严格为 {v['size']}（aspect ratio {v['size']}），不要裁切为其他比例。"
    payload = {"model": v["模型"], "prompt": prompt, "n": 1, "size": v["size"]}
    if v["API 类型"] != "New API 自定义":
        payload["resolution"] = v["resolution"]
    if v["quality"] != "auto" and (v["API 类型"] != "APIMart" or v["模型"] == "gpt-image-2-official"):
        payload["quality"] = v["quality"]
    if v["moderation"] != "auto" and (v["API 类型"] != "APIMart" or v["模型"] == "gpt-image-2-official"):
        payload["moderation"] = v["moderation"]
    return payload
