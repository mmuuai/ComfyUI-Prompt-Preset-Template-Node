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
}


def normalize_ui_values(values):
    result = dict(values)
    result["temperature"] = values["温度"]
    result["thinking_level"] = CHOICE_VALUE_MAPS["thinking_level"][values["思考强度"]]
    result["max_tokens"] = values["最大令牌数"]
    result["size"] = CHOICE_VALUE_MAPS["size"].get(values["图片尺寸"], values["图片尺寸"])
    result["resolution"] = CHOICE_VALUE_MAPS["resolution"][values["图片分辨率"]]
    result["quality"] = CHOICE_VALUE_MAPS["quality"][values["图片质量"]]
    return result
