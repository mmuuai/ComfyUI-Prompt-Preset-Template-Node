import base64


API_TYPES = ("mmuu.uk", "APIMart", "Sub2API 自定义", "New API 自定义", "谷歌官网")
ADDRESS_MODES = ("自动补全版本路径", "保留填写路径")
IMAGE_AUTO_PROTOCOL = "图片生成/编辑（自动）"
PROTOCOLS = ("聊天补全", "统一响应", IMAGE_AUTO_PROTOCOL, "谷歌交互")
REQUEST_MODES = ("自动（同步优先）", "同步", "异步")
CUSTOM_MODEL_LABEL = "自定义模型（使用下方字段）"

MODEL_IDS = {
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
MODELS = tuple(MODEL_IDS) + (CUSTOM_MODEL_LABEL,)
OPENAI_MODELS = frozenset(value for value in MODEL_IDS.values() if value.startswith("gpt-"))
OPENAI_IMAGE_MODELS = frozenset(("gpt-image-2", "gpt-image-2-official"))
GOOGLE_MODELS = frozenset(value for value in MODEL_IDS.values() if value.startswith("gemini-"))
GOOGLE_IMAGE_MODELS = frozenset(("gemini-3-pro-image", "gemini-3.1-flash-image", "gemini-3.1-flash-lite-image"))
GOOGLE_NO_SAMPLING_MODELS = frozenset(("gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"))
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
    if protocol == "聊天补全":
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
    custom_model = v.get("自定义模型", False)
    if is_google and not custom_model and model not in GOOGLE_MODELS:
        raise ValueError("谷歌官网只能选择 Gemini 或 Nano Banana 模型")
    if not is_google and not custom_model and model not in OPENAI_MODELS:
        raise ValueError("当前接口类型只能选择 GPT 或 GPT Image 模型")
    if video_count and not is_google:
        raise ValueError("视频输入目前只适用于谷歌官网")
    if is_google:
        if has_mask:
            raise ValueError("谷歌交互协议不支持遮罩")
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
