import base64
import io

import numpy as np
import torch
from PIL import Image


MAX_IMAGES = 16


def tensor_images_to_png(images):
    if images is None:
        return []
    if len(images) > MAX_IMAGES:
        raise ValueError("输入图片最多 16 张")
    output = []
    for tensor in images:
        array = np.clip(tensor.detach().cpu().numpy() * 255.0, 0, 255).astype(np.uint8)
        image = Image.fromarray(array).convert("RGB")
        buffer = io.BytesIO()
        image.save(buffer, format="PNG")
        output.append(buffer.getvalue())
    return output


def collect_image_bytes(values):
    output = []
    for value in values:
        output.extend(tensor_images_to_png(value))
        if len(output) > MAX_IMAGES:
            raise ValueError("所有图片接口合计最多支持 16 张图片")
    return output


def video_to_inline(video):
    source = video.get_stream_source()
    if isinstance(source, str):
        with open(source, "rb") as handle:
            data = handle.read()
    else:
        source.seek(0)
        data = source.read()
        source.seek(0)
    container = video.get_container_format().split(",", 1)[0].lower()
    mime_types = {
        "mp4": "video/mp4", "mov": "video/mov", "quicktime": "video/mov", "mpeg": "video/mpeg",
        "mpegvideo": "video/mpeg", "avi": "video/avi", "webm": "video/webm", "flv": "video/x-flv",
        "wmv": "video/wmv", "3gp": "video/3gpp", "3gpp": "video/3gpp",
    }
    mime_type = mime_types.get(container)
    if not mime_type:
        raise ValueError(f"谷歌 Gemini 不支持当前视频容器格式：{container}")
    return data, mime_type


def mask_to_png(mask):
    if mask is None:
        return None
    tensor = mask[0] if getattr(mask, "ndim", 0) >= 3 else mask
    array = np.clip(tensor.detach().cpu().numpy() * 255.0, 0, 255).astype(np.uint8)
    rgba = np.full((*array.shape, 4), 255, dtype=np.uint8)
    rgba[..., 3] = 255 - array
    image = Image.fromarray(rgba, "RGBA")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def as_data_uri(data):
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def multipart_images(images, mask=None):
    files = []
    for index, data in enumerate(images):
        name = "image" if len(images) == 1 else f"image[{index}]"
        files.append((name, (f"image-{index}.png", io.BytesIO(data), "image/png")))
    if mask is not None:
        files.append(("mask", ("mask.png", io.BytesIO(mask), "image/png")))
    return files


def _decode_image(data):
    try:
        image = Image.open(io.BytesIO(data)).convert("RGB")
        image.load()
    except Exception as exc:
        raise RuntimeError("API 返回了无法解析的图片") from exc
    array = np.asarray(image, dtype=np.float32) / 255.0
    return torch.from_numpy(array).unsqueeze(0)


def _collect_refs(value, output):
    if isinstance(value, dict):
        if value.get("type") == "image" and isinstance(value.get("data"), str):
            output.append("base64:" + value["data"])
        for key, child in value.items():
            if key in ("url", "image_url"):
                if isinstance(child, str) and child.startswith(("https://", "data:image/")):
                    output.append(child)
                elif isinstance(child, list):
                    output.extend(item for item in child if isinstance(item, str) and item.startswith(("https://", "data:image/")))
            elif key in ("b64_json", "b64") and isinstance(child, str):
                output.append("base64:" + child)
            elif not (key == "data" and value.get("type") == "image"):
                _collect_refs(child, output)
    elif isinstance(value, list):
        for child in value:
            _collect_refs(child, output)


def has_image_result(payload):
    refs = []
    _collect_refs(payload, refs)
    return bool(refs)


def response_to_batch(payload, client):
    refs = []
    _collect_refs(payload, refs)
    if not refs:
        raise RuntimeError("图片响应中没有 URL 或 b64_json")
    if len(refs) > MAX_IMAGES:
        raise RuntimeError("API 返回图片数量超过 16 张限制")
    tensors = []
    for ref in refs:
        if ref.startswith("https://"):
            data = client.get_image(ref)
        else:
            encoded = ref.split(",", 1)[1] if ref.startswith("data:image/") else ref[7:]
            try:
                data = base64.b64decode(encoded, validate=True)
            except ValueError as exc:
                raise RuntimeError("API 返回了无效的 base64 图片") from exc
        tensors.append(_decode_image(data))
    shapes = {tuple(item.shape[1:]) for item in tensors}
    if len(shapes) != 1:
        raise RuntimeError("API 返回的多张图片尺寸不一致，无法组成 ComfyUI IMAGE batch")
    return torch.cat(tensors, dim=0)
