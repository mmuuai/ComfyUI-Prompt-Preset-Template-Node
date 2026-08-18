CHOICE_VALUE_MAPS = {
    "thinking_level": {
        "自动（模型默认）": "auto", "最少": "minimal", "低": "low", "中": "medium",
        "高": "high", "极高": "xhigh", "最高": "max",
    },
    "size": {"自动": "auto"},
    "resolution": {"1K": "1k", "2K": "2k", "4K": "4k"},
    "quality": {
        "自动": "auto", "低": "low", "中": "medium", "高": "high",
        "标准": "standard", "高清": "hd",
    },
    "verbosity": {"自动（模型默认）": "auto", "简洁": "low", "标准": "medium", "详细": "high"},
    "reasoning_mode": {"标准": "standard", "专业": "pro"},
    "moderation": {"自动（上游默认）": "auto", "低": "low"},
}

GROUPED_FIELD_ALIASES = {
    "LLM｜温度": "温度",
    "LLM｜思考强度": "思考强度",
    "LLM｜最大令牌数": "最大令牌数",
    "LLM｜回答详细度（GPT）": "回答详细度（GPT）",
    "LLM｜推理模式（统一响应）": "推理模式（统一响应）",
    "图片｜分辨率": "图片分辨率",
    "图片｜尺寸": "图片尺寸",
    "图片｜质量": "图片质量",
    "图片｜审核强度": "图片审核强度",
    "视频｜时长（秒）": "视频时长（秒）",
    "视频｜分辨率": "视频分辨率",
    "执行｜超时时间（秒，0不限）": "超时时间（秒，0不限）",
    "执行｜关键限制": "关键限制",
}


def canonicalize_ui_values(values):
    result = dict(values)
    for grouped_name, canonical_name in GROUPED_FIELD_ALIASES.items():
        if grouped_name in result:
            result[canonical_name] = result[grouped_name]
    return result


def normalize_ui_values(values):
    values = canonicalize_ui_values(values)
    result = dict(values)
    result["temperature"] = values["温度"]
    result["thinking_level"] = CHOICE_VALUE_MAPS["thinking_level"][values["思考强度"]]
    result["max_tokens"] = values["最大令牌数"]
    result["verbosity"] = CHOICE_VALUE_MAPS["verbosity"][values["回答详细度（GPT）"]]
    result["reasoning_mode"] = CHOICE_VALUE_MAPS["reasoning_mode"][values["推理模式（统一响应）"]]
    result["size"] = CHOICE_VALUE_MAPS["size"].get(values["图片尺寸"], values["图片尺寸"])
    result["resolution"] = CHOICE_VALUE_MAPS["resolution"][values["图片分辨率"]]
    result["quality"] = CHOICE_VALUE_MAPS["quality"][values["图片质量"]]
    result["moderation"] = CHOICE_VALUE_MAPS["moderation"][values["图片审核强度"]]
    result["video_duration"] = values.get("视频时长（秒）", 5)
    result["video_resolution"] = values.get("视频分辨率", "480p")
    return result
