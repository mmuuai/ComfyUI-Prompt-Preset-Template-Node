import json
import warnings
from pathlib import Path


NO_TEMPLATE = "不使用模板"
BUILTIN_TEMPLATE_PATH = Path(__file__).with_name("prompt_templates.json")
LOCAL_TEMPLATE_PATH = Path(__file__).with_name("prompt_templates.local.json")


def _read_template_file(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"无法读取提示词模板文件 {path.name}：{exc}") from exc
    if not isinstance(data, list):
        raise ValueError(f"提示词模板文件 {path.name} 的顶层必须是数组")

    templates = {}
    for index, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise ValueError(f"提示词模板文件 {path.name} 第 {index} 项必须是对象")
        name = item.get("名称")
        content = item.get("模板内容")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"提示词模板文件 {path.name} 第 {index} 项缺少名称")
        if name == NO_TEMPLATE:
            raise ValueError(f"提示词模板名称不能使用保留名称“{NO_TEMPLATE}”")
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"提示词模板“{name}”的模板内容不能为空")
        name = name.strip()
        if name in templates:
            raise ValueError(f"提示词模板文件 {path.name} 包含重复名称“{name}”")
        templates[name] = content.strip()
    return templates


def load_prompt_templates(builtin_path=BUILTIN_TEMPLATE_PATH, local_path=LOCAL_TEMPLATE_PATH):
    templates = {}
    try:
        templates.update(_read_template_file(Path(builtin_path)))
    except ValueError as exc:
        warnings.warn(str(exc), RuntimeWarning, stacklevel=2)

    local_path = Path(local_path)
    if local_path.is_file():
        try:
            templates.update(_read_template_file(local_path))
        except ValueError as exc:
            warnings.warn(str(exc), RuntimeWarning, stacklevel=2)
    return templates


def template_choices():
    return (NO_TEMPLATE, *load_prompt_templates().keys())


def compose_prompt(template_name, user_prompt):
    template_name = (template_name or NO_TEMPLATE).strip()
    user_prompt = (user_prompt or "").strip()
    if template_name == NO_TEMPLATE:
        if not user_prompt:
            raise ValueError("提示词不能为空；也可以选择一个提示词模板")
        return user_prompt

    template = load_prompt_templates().get(template_name)
    if template is None:
        raise ValueError(f"提示词模板“{template_name}”不存在，请重新选择")
    return f"{template}\n\n用户补充要求：\n{user_prompt}" if user_prompt else template
