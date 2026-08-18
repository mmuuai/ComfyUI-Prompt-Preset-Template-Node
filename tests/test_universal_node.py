import base64
import importlib
import io
import json
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import requests
from PIL import Image


contracts = importlib.import_module("mmuuai万能节点.contracts")
anthropic_api = importlib.import_module("mmuuai万能节点.anthropic_api")
google_api = importlib.import_module("mmuuai万能节点.google_api")
grok_api = importlib.import_module("mmuuai万能节点.grok_api")
image_api = importlib.import_module("mmuuai万能节点.image_api")
media = importlib.import_module("mmuuai万能节点.media")
prompt_templates = importlib.import_module("mmuuai万能节点.prompt_templates")
security = importlib.import_module("mmuuai万能节点.security")
text_api = importlib.import_module("mmuuai万能节点.text_api")
ui_schema = importlib.import_module("mmuuai万能节点.ui_schema")
node_module = importlib.import_module("mmuuai万能节点.node")
plugin = importlib.import_module("mmuuai万能节点")


class FakeResponse:
    def __init__(self, payload=None, lines=None, status=200, content=None, headers=None):
        self.status_code = status
        self.headers = headers or {}
        self._content = content if content is not None else json.dumps(payload).encode() if payload is not None else b""
        self._lines = lines or []

    @property
    def text(self):
        return self._content.decode(errors="replace")

    def iter_lines(self):
        return iter(self._lines)

    def iter_content(self, _size):
        return iter((self._content,))

    def close(self):
        pass


class QueueClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    def get_image(self, _url):
        return png_bytes()


class FakeVideo:
    def __init__(self, data=b"video"):
        self.data = data

    def get_stream_source(self):
        return io.BytesIO(self.data)

    def get_container_format(self):
        return "mp4"


def png_bytes(color=(10, 20, 30)):
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), color).save(buffer, "PNG")
    return buffer.getvalue()


def values(**overrides):
    result = {
        "API 类型": "mmuu.uk", "请求协议": "聊天补全", "请求模式": "自动（同步优先）",
        "模型": "gpt-5.6", "提示词": "hello", "系统提示词": "", "temperature": 1.0,
        "thinking_level": "auto", "max_tokens": 4096, "size": "auto", "resolution": "1k",
        "quality": "auto", "verbosity": "auto", "reasoning_mode": "standard", "moderation": "auto",
    }
    result.update(overrides)
    return result


class ContractTests(unittest.TestCase):
    def test_one_text_field_maps_to_each_protocol_contract(self):
        data = values(
            temperature=0.3, thinking_level="high", max_tokens=1234,
            verbosity="high", reasoning_mode="pro",
        )
        chat = contracts.build_chat_payload(data)
        self.assertEqual(chat["temperature"], 0.3)
        self.assertEqual(chat["max_completion_tokens"], 1234)
        self.assertEqual(chat["reasoning_effort"], "high")
        self.assertEqual(chat["verbosity"], "high")
        self.assertNotIn("mode", chat)
        self.assertNotIn("max_tokens", chat)

        response = contracts.build_responses_payload(data)
        self.assertEqual(response["max_output_tokens"], 1234)
        self.assertEqual(response["reasoning"], {"effort": "high", "mode": "pro"})
        self.assertEqual(response["text"], {"verbosity": "high"})
        self.assertNotIn("max_completion_tokens", response)

    def test_gpt_multimodal_images_use_each_official_contract(self):
        image = png_bytes()
        chat = contracts.build_chat_payload(values(), [image])
        chat_content = chat["messages"][-1]["content"]
        self.assertEqual([part["type"] for part in chat_content], ["text", "image_url"])
        self.assertTrue(chat_content[1]["image_url"]["url"].startswith("data:image/png;base64,"))

        response = contracts.build_responses_payload(values(), [image, image])
        response_content = response["input"][0]["content"]
        self.assertEqual([part["type"] for part in response_content], ["input_text", "input_image", "input_image"])
        self.assertTrue(response_content[1]["image_url"].startswith("data:image/png;base64,"))

        contracts.validate_selection(values(), 1, False, 0)
        with self.assertRaisesRegex(ValueError, "遮罩只用于图片编辑"):
            contracts.validate_selection(values(), 1, True, 0)

    def test_image_fields_adapt_by_provider_and_count_is_fixed(self):
        regular = contracts.build_image_payload(values(
            **{"API 类型": "APIMart", "模型": "gpt-image-2", "size": "16:9", "resolution": "2k", "quality": "high"}
        ))
        self.assertEqual(regular, {
            "model": "gpt-image-2", "prompt": "hello", "n": 1, "size": "16:9", "resolution": "2k",
        })
        official = contracts.build_image_payload(values(
            **{
                "API 类型": "APIMart", "模型": "gpt-image-2-official",
                "quality": "high", "moderation": "low",
            }
        ))
        self.assertEqual(official["quality"], "high")
        self.assertEqual(official["moderation"], "low")
        regular_low = contracts.build_image_payload(values(
            **{"API 类型": "APIMart", "模型": "gpt-image-2", "moderation": "low"}
        ))
        self.assertNotIn("moderation", regular_low)
        new_api = contracts.build_image_payload(values(**{"API 类型": "New API 自定义", "quality": "low"}))
        self.assertNotIn("resolution", new_api)
        self.assertEqual(new_api["n"], 1)
        mmuu_auto = contracts.build_image_payload(values(**{"API 类型": "mmuu.uk", "quality": "auto"}))
        self.assertNotIn("quality", mmuu_auto)
        mmuu_ratio = contracts.build_image_payload(values(**{"API 类型": "mmuu.uk", "size": "16:9"}))
        self.assertIn("aspect ratio 16:9", mmuu_ratio["prompt"])
        self.assertEqual(contracts.build_image_payload(values(
            **{"API 类型": "APIMart", "模型": "gpt-image-2", "size": "16:9"}
        ))["prompt"], "hello")

    def test_mode_matrix(self):
        self.assertEqual(contracts.resolve_mode("APIMart", "图片生成", contracts.REQUEST_MODES[0]), "异步")
        self.assertEqual(contracts.resolve_mode("谷歌官网", "谷歌交互", "异步"), "异步")
        self.assertEqual(contracts.resolve_mode("New API 自定义", "统一响应", "异步"), "异步")
        with self.assertRaisesRegex(ValueError, "不支持强制异步"):
            contracts.resolve_mode("New API 自定义", "图片生成", "异步")

    def test_custom_model_is_not_blocked_by_known_model_lists(self):
        model = contracts.model_id(contracts.CUSTOM_MODEL_LABEL, "future-provider-model")
        data = values(**{"模型": model, "自定义模型": True})
        contracts.validate_selection(data, 0, False, 0)
        self.assertEqual(model, "future-provider-model")
        with self.assertRaisesRegex(ValueError, "必须填写"):
            contracts.model_id(contracts.CUSTOM_MODEL_LABEL, "")

    def test_image_input_auto_selects_edit_and_official_model_is_scoped(self):
        self.assertEqual(contracts.resolve_image_protocol(contracts.IMAGE_AUTO_PROTOCOL, 1, False), "图片编辑")
        self.assertEqual(contracts.resolve_image_protocol(contracts.IMAGE_AUTO_PROTOCOL, 0, False), "图片生成")
        official = values(**{"请求协议": "图片生成", "模型": "gpt-image-2-official"})
        with self.assertRaisesRegex(ValueError, "只适用于 APIMart"):
            contracts.validate_selection(official, 0, False, 0)

    def test_provider_specific_image_options_are_left_to_server(self):
        apimart = values(**{"API 类型": "APIMart", "请求协议": "图片生成", "模型": "gpt-image-2", "size": "1024x1024"})
        contracts.validate_selection(apimart, 0, False, 0)
        new_api = values(**{"API 类型": "New API 自定义", "请求协议": "图片生成", "模型": "gpt-image-2", "size": "16:9"})
        contracts.validate_selection(new_api, 0, False, 0)

    def test_google_model_options_are_left_to_server(self):
        data = values(**{"API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.1-flash-image"})
        contracts.validate_selection(data, 15, False, 0)
        lite = values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.1-flash-lite-image",
            "resolution": "4k",
        })
        contracts.validate_selection(lite, 0, False, 0)

    def test_google_thinking_options_are_left_to_server(self):
        for model, level in (("gemini-3.1-pro-preview", "minimal"), ("gemini-3-pro-image", "medium")):
            with self.subTest(model=model):
                data = values(**{
                    "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": model,
                    "thinking_level": level,
                })
                contracts.validate_selection(data, 0, False, 0)
                payload = google_api.build_google_payload(data, [], [], "同步")
                self.assertEqual(payload["generation_config"]["thinking_level"], level)

    def test_minimum_reasoning_maps_per_provider(self):
        data = values(thinking_level="minimal")
        self.assertEqual(contracts.build_chat_payload(data)["reasoning_effort"], "none")
        self.assertEqual(contracts.build_responses_payload(data)["reasoning"], {"effort": "none"})
        google = google_api.build_google_payload(values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.6-flash",
            "thinking_level": "minimal",
        }), [], [], "同步")
        self.assertEqual(google["generation_config"]["thinking_level"], "minimal")

    def test_provider_protocols_are_strictly_isolated(self):
        cases = (
            values(**{"API 类型": "谷歌官网", "请求协议": "聊天补全", "模型": "gemini-3.6-flash"}),
            values(**{"API 类型": "mmuu.uk", "请求协议": "谷歌交互"}),
            values(**{"API 类型": "APIMart", "请求协议": "谷歌交互"}),
            values(**{"API 类型": "New API 自定义", "请求协议": "谷歌交互"}),
        )
        for data in cases:
            with self.subTest(api_type=data["API 类型"]), self.assertRaisesRegex(ValueError, "谷歌官网只能使用谷歌交互"):
                contracts.validate_selection(data, 0, False, 0)

    def test_claude_models_and_protocol_are_isolated(self):
        self.assertEqual(contracts.MODEL_IDS["Claude Fable 5（最高能力）"], "claude-fable-5")
        self.assertEqual(len(contracts.CLAUDE_MODELS), 10)
        data = values(**{"请求协议": contracts.CLAUDE_PROTOCOL, "模型": "claude-sonnet-5"})
        contracts.validate_selection(data, 3, False, 0)
        with self.assertRaisesRegex(ValueError, "必须使用 Claude 消息协议"):
            contracts.validate_selection(values(**{"模型": "claude-sonnet-5"}), 0, False, 0)
        with self.assertRaisesRegex(ValueError, "只适用于 mmuu.uk 或 Sub2API"):
            contracts.validate_selection(values(**{
                "API 类型": "APIMart", "请求协议": contracts.CLAUDE_PROTOCOL,
                "模型": "claude-sonnet-5",
            }), 0, False, 0)

    def test_claude_payload_uses_native_messages_and_images(self):
        payload = contracts.build_claude_payload(values(**{
            "模型": "claude-opus-5", "系统提示词": "只回答事实", "thinking_level": "xhigh",
        }), [png_bytes(), png_bytes()])
        self.assertEqual(payload["system"], "只回答事实")
        self.assertEqual(payload["max_tokens"], 4096)
        self.assertEqual(payload["output_config"], {"effort": "xhigh"})
        content = payload["messages"][0]["content"]
        self.assertEqual([part["type"] for part in content], ["image", "image", "text"])
        self.assertEqual(content[0]["source"]["media_type"], "image/png")

        unsupported = contracts.build_claude_payload(values(**{
            "模型": "claude-haiku-4-5-20251001", "thinking_level": "high",
        }))
        self.assertNotIn("output_config", unsupported)

    def test_grok_models_protocol_and_payloads(self):
        self.assertEqual(contracts.MODEL_IDS["Grok 4.6（最新旗舰）"], "grok-4.6")
        self.assertEqual(contracts.MODEL_IDS["LLM｜Grok 4.6（最新旗舰）"], "grok-4.6")
        self.assertEqual(contracts.MODEL_IDS["xAI｜LLM｜Grok 4.6（最新旗舰）"], "grok-4.6")
        self.assertEqual(len(contracts.GROK_MODELS), 15)
        self.assertEqual(len(contracts.GROK_IMAGE_MODELS), 2)
        self.assertEqual(len(contracts.GROK_VIDEO_MODELS), 3)
        data = values(**{"请求协议": contracts.GROK_PROTOCOL, "模型": "grok-4.6"})
        contracts.validate_selection(data, 0, False, 0)
        with self.assertRaisesRegex(ValueError, "必须使用 Grok 通用协议"):
            contracts.validate_selection(values(**{"模型": "grok-4.6"}), 0, False, 0)

        text = contracts.build_grok_text_payload(data, [png_bytes()])
        self.assertEqual(text["model"], "grok-4.6")
        self.assertEqual(text["input"][-1]["content"][1]["type"], "input_image")

        image = contracts.build_grok_image_payload(values(**{
            "模型": "grok-imagine-image", "size": "16:9", "resolution": "2k",
        }), [png_bytes(), png_bytes()])
        self.assertEqual(image["aspect_ratio"], "16:9")
        self.assertEqual(image["resolution"], "2k")
        self.assertIn("images", image)
        self.assertNotIn("image", image)
        self.assertNotIn("size", image)

        video_values = values(**{"模型": "grok-imagine-video-1.5", "size": "9:16"})
        video_values.update({"video_duration": 5, "video_resolution": "480p"})
        video = contracts.build_grok_video_payload(video_values)
        self.assertEqual(video["duration"], 5)
        self.assertEqual(video["resolution"], "480p")
        self.assertEqual(video["aspect_ratio"], "9:16")


class GoogleTests(unittest.TestCase):
    def test_gemini_37_is_registered_with_official_model_id(self):
        self.assertEqual(contracts.MODEL_IDS["Gemini 3.7 Flash（最新稳定版）"], "gemini-3.7-flash")
        self.assertIn("gemini-3.7-flash", contracts.GOOGLE_MODELS)

    def test_builtin_text_model_uses_google_output_limit(self):
        for model in ("gemini-3.7-flash", "gemini-3.6-flash"):
            with self.subTest(model=model):
                payload = google_api.build_google_payload(values(**{
                    "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": model,
                    "max_tokens": 128000,
                }), [], [], "同步")
                self.assertEqual(payload["generation_config"]["max_output_tokens"], 65536)

    def test_custom_text_model_keeps_user_output_limit(self):
        payload = google_api.build_google_payload(values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "future-text-model",
            "自定义模型": True, "max_tokens": 128000,
        }), [], [], "同步")
        self.assertEqual(payload["generation_config"]["max_output_tokens"], 128000)

    def test_latest_models_omit_deprecated_temperature(self):
        for model in ("gemini-3.7-flash", "gemini-3.6-flash", "gemini-3.5-flash-lite"):
            with self.subTest(model=model):
                payload = google_api.build_google_payload(values(**{
                    "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": model,
                    "temperature": 0.4, "thinking_level": "high", "max_tokens": 2048,
                }), [], [], "同步")
                self.assertEqual(payload["generation_config"], {"max_output_tokens": 2048, "thinking_level": "high"})

    def test_supported_text_model_sends_temperature(self):
        payload = google_api.build_google_payload(values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.5-flash",
            "temperature": 0.4,
        }), [], [], "同步")
        self.assertEqual(payload["generation_config"]["temperature"], 0.4)

    def test_image_model_maps_shared_size_and_resolution(self):
        data = values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.1-flash-image",
            "size": "16:9", "resolution": "2k", "thinking_level": "high",
        })
        payload = google_api.build_google_payload(data, [png_bytes()], [(b"video", "video/mp4")], "同步")
        self.assertEqual(payload["response_format"], {"type": "image", "image_size": "2K", "aspect_ratio": "16:9"})
        self.assertEqual(payload["generation_config"], {"thinking_level": "high"})
        self.assertEqual([item["type"] for item in payload["input"]], ["text", "image", "video"])

    def test_background_mode_is_stored_for_polling(self):
        payload = google_api.build_google_payload(values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.6-flash",
        }), [], [], "异步")
        self.assertTrue(payload["background"])
        self.assertTrue(payload["store"])

    @patch.object(google_api.time, "sleep", return_value=None)
    def test_background_polling_and_response_parsing(self, _sleep):
        final = {"id": "it-1", "status": "completed", "steps": [{"content": [{"type": "text", "text": "完成"}]}]}
        client = QueueClient([FakeResponse({"id": "it-1", "status": "in_progress"}), FakeResponse(final)])
        result, submitted = google_api.execute_google(client, "https://generativelanguage.googleapis.com/v1beta", {"background": True}, "异步", 0, None)
        self.assertEqual(google_api.extract_google_text(result), "完成")
        self.assertEqual(submitted["id"], "it-1")

    def test_video_and_interaction_image_conversion(self):
        data, mime = media.video_to_inline(FakeVideo())
        self.assertEqual((data, mime), (b"video", "video/mp4"))
        encoded = base64.b64encode(png_bytes()).decode()
        batch = media.response_to_batch({"steps": [{"content": [{"type": "image", "data": encoded}]}]}, QueueClient([]))
        self.assertEqual(tuple(batch.shape), (1, 2, 2, 3))

    def test_six_videos_are_kept_in_request_order(self):
        videos = [(f"video-{index}".encode(), "video/mp4") for index in range(1, 7)]
        payload = google_api.build_google_payload(values(**{
            "API 类型": "谷歌官网", "请求协议": "谷歌交互", "模型": "gemini-3.6-flash",
        }), [], videos, "同步")
        encoded = [base64.b64decode(item["data"]) for item in payload["input"] if item["type"] == "video"]
        self.assertEqual(encoded, [item[0] for item in videos])

    def test_large_inline_video_is_not_blocked_locally(self):
        data, mime = media.video_to_inline(FakeVideo(b"x" * (18 * 1024 * 1024 + 1)))
        self.assertEqual((len(data), mime), (18 * 1024 * 1024 + 1, "video/mp4"))


class SecurityTests(unittest.TestCase):
    def test_private_and_redirect_style_urls_are_rejected(self):
        for url in ("http://example.com/v1", "https://127.0.0.1/v1", "https://10.0.0.1/v1", "https://example.com/v1?x=1"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                security.validate_public_https_url(url, resolve=False)

    @patch.object(socket, "getaddrinfo", return_value=[(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))])
    def test_base_url_versions(self, _resolver):
        self.assertEqual(security.normalize_base_url("https://example.com", None), "https://example.com/v1")
        self.assertEqual(security.normalize_base_url("https://example.com", None, "v1beta"), "https://example.com/v1beta")
        exact = security.normalize_base_url(
            "https://example.com/openai?api-version=2026-01-01", None, append_version=False,
        )
        self.assertEqual(exact, "https://example.com/openai?api-version=2026-01-01")
        self.assertEqual(
            security.join_api_url(exact, "responses"),
            "https://example.com/openai/responses?api-version=2026-01-01",
        )

    def test_secret_and_media_redaction(self):
        value = {
            "error": "Bearer unit-test-value " + "AQ." + "unit-test-google-key",
            "content": [{"type": "image", "data": "AAAA"}], "b64_json": "BBBB",
        }
        serialized = security.sanitize(security.redact_response(value))
        self.assertNotIn("unit-test-value", serialized)
        self.assertNotIn("unit-test-google-key", serialized)
        self.assertNotIn("AAAA", serialized)

    @patch.object(security, "validate_public_https_url", return_value="https://example.com/v1")
    def test_google_header_and_post_no_retry(self, _validator):
        client = security.SafeHttpClient("unit-test-value", (30, 600), "google")
        with patch.object(client.session, "request", side_effect=requests.Timeout()) as request:
            with self.assertRaisesRegex(RuntimeError, "不会自动重发"):
                client.request("POST", "https://example.com/v1/interactions", json_body={})
            self.assertEqual(request.call_count, 1)
            self.assertEqual(request.call_args.kwargs["headers"]["x-goog-api-key"], "unit-test-value")
            self.assertEqual(request.call_args.kwargs["timeout"], (30, 600))

    @patch.object(security, "validate_public_https_url", return_value="https://cdn.example/image.png")
    def test_image_download_does_not_send_api_key(self, _validator):
        client = security.SafeHttpClient("unit-test-value", 5)
        with patch.object(client.session, "request", return_value=FakeResponse(content=png_bytes())) as request:
            client.get_image("https://cdn.example/image.png")
        self.assertNotIn("Authorization", request.call_args.kwargs["headers"])

    @patch.object(security, "validate_public_https_url", side_effect=lambda url, **_kwargs: url)
    def test_image_download_allows_signed_query_and_safe_redirect(self, _validator):
        client = security.SafeHttpClient("unit-test-value", 5)
        redirect = FakeResponse(status=302, headers={"location": "https://cdn2.example/final.png?sig=two"})
        image = FakeResponse(content=png_bytes())
        with patch.object(client.session, "request", side_effect=[redirect, image]) as request:
            result = client.get_image("https://cdn.example/start.png?sig=one")
        self.assertEqual(result, png_bytes())
        self.assertEqual(request.call_count, 2)
        for call in request.call_args_list:
            self.assertNotIn("Authorization", call.kwargs["headers"])


class AdapterAndUiTests(unittest.TestCase):
    def test_claude_messages_json_and_sse(self):
        client = QueueClient([FakeResponse({"content": [{"type": "text", "text": "你好"}]})])
        text, _ = anthropic_api.execute_claude(client, "https://example.com/v1", {"model": "claude-sonnet-5"})
        self.assertEqual(text, "你好")
        method, url, kwargs = client.calls[0]
        self.assertEqual((method, url), ("POST", "https://example.com/v1/messages"))
        self.assertEqual(kwargs["headers"], {"anthropic-version": "2023-06-01"})

        lines = [
            b'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"A"}}',
            b'data: {"type":"content_block_delta","delta":{"type":"text_delta","text":"B"}}',
        ]
        text, _ = anthropic_api.execute_claude(
            QueueClient([FakeResponse(lines=lines)]), "https://example.com/v1", {"stream": True},
        )
        self.assertEqual(text, "AB")

    @patch.object(grok_api.time, "sleep", return_value=None)
    def test_grok_image_and_video_endpoints(self, _sleep):
        image_client = QueueClient([FakeResponse({"data": [{"url": "https://cdn.example/grok.png"}]})])
        result = grok_api.execute_grok_image(
            image_client, "https://example.com/v1", {"model": "grok-imagine-image"}, None,
        )
        self.assertIn("data", result)
        self.assertEqual(image_client.calls[0][1], "https://example.com/v1/images/generations")

        video_client = QueueClient([
            FakeResponse({"request_id": "video/one"}),
            FakeResponse({"status": "pending"}),
            FakeResponse({"status": "done", "video": {"url": "https://cdn.example/video.mp4"}}),
        ])
        result, submitted = grok_api.execute_grok_video(
            video_client, "https://example.com/v1", {"model": "grok-imagine-video-1.5"}, 0, 10,
        )
        self.assertEqual(submitted["request_id"], "video/one")
        self.assertEqual(result["status"], "done")
        self.assertEqual(video_client.calls[1][1], "https://example.com/v1/videos/video%2Fone")

    def test_json_sse_and_async_images(self):
        text, _ = text_api.execute_text(QueueClient([FakeResponse({"choices": [{"message": {"content": "hello"}}]})]), "https://example.com/v1", "聊天补全", {})
        self.assertEqual(text, "hello")
        lines = [b'data: {"type":"response.output_text.delta","delta":"A"}', b'data: {"type":"response.output_text.delta","delta":"B"}', b"data: [DONE]"]
        text, _ = text_api.execute_text(QueueClient([FakeResponse(lines=lines)]), "https://example.com/v1", "统一响应", {"stream": True})
        self.assertEqual(text, "AB")

    @patch.object(text_api.time, "sleep", return_value=None)
    def test_responses_background_mode_polls_without_reposting(self, _sleep):
        client = QueueClient([
            FakeResponse({"id": "resp-1", "status": "queued"}),
            FakeResponse({"id": "resp-1", "status": "completed", "output_text": "完成"}),
        ])
        text, result = text_api.execute_text(
            client, "https://example.com/v1", "统一响应", {"model": "future-model"}, "异步", 0, None,
        )
        self.assertEqual(text, "完成")
        self.assertEqual([call[0] for call in client.calls], ["POST", "GET"])
        self.assertTrue(client.calls[0][2]["json_body"]["background"])
        self.assertEqual(result["结果"]["status"], "completed")

    @patch.object(text_api.time, "sleep", return_value=None)
    def test_responses_accepts_nested_job_id_and_finished_alias(self, _sleep):
        client = QueueClient([
            FakeResponse({"data": {"job_id": "job/one", "state": "processing"}}),
            FakeResponse({"data": {"finished": True, "output_text": "完成"}}),
        ])
        text, _ = text_api.execute_text(
            client, "https://example.com/proxy?api-version=1", "统一响应", {}, "异步", 0, 5,
        )
        self.assertEqual(text, "完成")
        self.assertEqual(client.calls[1][1], "https://example.com/proxy/responses/job%2Fone?api-version=1")

    @patch.object(image_api.time, "sleep", return_value=None)
    def test_apimart_official_edit_uses_generation_json_contract(self, _sleep):
        client = QueueClient([
            FakeResponse({"data": [{"task_id": "task-b"}]}),
            FakeResponse({"data": {"status": "completed", "result": {"images": [{"url": ["https://cdn.example/b.png"]}]}}}),
        ])
        image_api.execute_image(client, "https://api.apimart.ai/v1", "APIMart", "图片编辑", "异步",
                                {"model": "gpt-image-2-official", "prompt": "x", "n": 1},
                                [png_bytes()], png_bytes(), 0, 5)
        method, url, kwargs = client.calls[0]
        self.assertEqual((method, url), ("POST", "https://api.apimart.ai/v1/images/generations"))
        self.assertIn("image_urls", kwargs["json_body"])
        self.assertIn("mask_url", kwargs["json_body"])

    @patch.object(image_api.time, "sleep", return_value=None)
    def test_async_image_accepts_request_id_and_done_alias(self, _sleep):
        client = QueueClient([
            FakeResponse({"request_id": "request/one", "state": "processing"}),
            FakeResponse({"done": True, "result": {"url": "https://cdn.example/result.png"}}),
        ])
        image_api.execute_image(
            client, "https://example.com/v1", "Sub2API 自定义", "图片生成", "异步",
            {"model": "future-image", "prompt": "x", "n": 1}, None, None, 0, None,
        )
        self.assertEqual(client.calls[1][1], "https://example.com/v1/images/tasks/request%2Fone")

    def test_async_image_failure_detail_is_preserved_and_sanitized(self):
        payload = {"data": {"status": "failed", "error": {"message": "审核失败 sk-secret12345"}}}
        self.assertEqual(image_api._failure_detail(payload), "审核失败 [REDACTED]")

    def test_compact_chinese_schema_without_switches(self):
        self.assertEqual(list(plugin.NODE_CLASS_MAPPINGS), [
            "MmuuAIUniversalNodeV054", "MmuuAIUniversalNodeV060", "MmuuAIUniversalNodeV061",
            "MmuuAIUniversalNodeV062",
        ])
        schema = plugin.NODE_CLASS_MAPPINGS["MmuuAIUniversalNodeV062"].INPUT_TYPES()
        required, optional = schema["required"], schema["optional"]
        self.assertEqual(len(required), 24)
        self.assertEqual(list(required), [
            "接口类型", "基础地址", "地址处理", "密钥", "请求协议", "请求模式", "模型", "自定义模型",
            "提示词模板", "系统提示词", "提示词", "LLM｜温度", "LLM｜思考强度", "LLM｜最大令牌数",
            "LLM｜回答详细度（GPT）", "LLM｜推理模式（统一响应）", "图片｜分辨率", "图片｜尺寸",
            "图片｜质量", "图片｜审核强度", "视频｜时长（秒）", "视频｜分辨率",
            "执行｜超时时间（秒，0不限）", "执行｜关键限制",
        ])
        self.assertEqual(required["基础地址"][1]["default"], "https://mmuu.ai")
        self.assertEqual(list(required["地址处理"][0]), ["自动补全版本路径", "保留填写路径"])
        self.assertIn("自定义模型", required)
        self.assertEqual(required["LLM｜最大令牌数"][1]["default"], 128000)
        self.assertEqual(required["LLM｜最大令牌数"][1]["max"], 128000)
        self.assertEqual(required["执行｜超时时间（秒，0不限）"][1]["default"], 600)
        self.assertEqual(list(required["执行｜关键限制"][0]), [node_module.KEY_LIMITS[0]])
        self.assertEqual(
            list(required["请求协议"][0]),
            ["聊天补全", "统一响应", "图片生成/编辑（自动）", "谷歌交互", "Claude 消息", "Grok 通用"],
        )
        model_choices = list(required["模型"][0])
        categories = [choice.split("｜", 2)[1] for choice in model_choices[:-1]]
        category_order = {"LLM": 0, "图片": 1, "视频": 2}
        self.assertEqual(categories, sorted(categories, key=category_order.get))
        self.assertIn("xAI｜LLM｜Grok 4.6（最新旗舰）", model_choices)
        self.assertIn("xAI｜图片｜Grok Imagine Image", model_choices)
        self.assertIn("xAI｜视频｜Grok Imagine Video 1.5", model_choices)
        self.assertIn("OpenAI｜LLM｜GPT-5.6", model_choices)
        self.assertIn("Google｜图片｜Nano Banana Pro（专业图像）", model_choices)
        self.assertIn("Anthropic｜LLM｜Claude Sonnet 5（速度与能力平衡）", model_choices)
        self.assertEqual(model_choices[-1], contracts.CUSTOM_MODEL_LABEL)
        self.assertEqual(required["模型"][1]["default"], "OpenAI｜LLM｜GPT-5.6 Luna")
        self.assertEqual(required["视频｜时长（秒）"][1]["default"], 5)
        self.assertEqual(required["视频｜时长（秒）"][1]["max"], 15)
        self.assertEqual(list(required["视频｜分辨率"][0]), ["480p", "720p", "1080p"])
        self.assertEqual(plugin.NODE_CLASS_MAPPINGS["MmuuAIUniversalNodeV062"].RETURN_TYPES[-1], "VIDEO")
        self.assertFalse(any(name.startswith("发送") for name in required))
        for name in (
            "LLM｜温度", "LLM｜思考强度", "LLM｜最大令牌数", "LLM｜回答详细度（GPT）",
            "LLM｜推理模式（统一响应）", "图片｜分辨率", "图片｜尺寸", "图片｜质量", "图片｜审核强度",
        ):
            self.assertIn(name, required)
        self.assertEqual([name for name in optional if name.startswith("图片")], [f"图片{i}" for i in range(1, 17)])
        self.assertEqual([name for name in optional if name.startswith("视频")], [f"视频{i}" for i in range(1, 7)])

    def test_legacy_schema_preserves_saved_widget_order(self):
        legacy = plugin.NODE_CLASS_MAPPINGS["MmuuAIUniversalNodeV054"]
        self.assertTrue(legacy.DEPRECATED)
        required = legacy.INPUT_TYPES()["required"]
        self.assertEqual(len(required), 21)
        self.assertEqual(list(required)[7:11], ["自定义模型", "提示词", "系统提示词", "温度"])
        self.assertNotIn("提示词模板", required)
        self.assertEqual(list(required["请求协议"][0]), list(contracts.LEGACY_PROTOCOLS))
        self.assertEqual(list(required["模型"][0]), list(contracts.LEGACY_MODELS))
        v060 = plugin.NODE_CLASS_MAPPINGS["MmuuAIUniversalNodeV060"]
        self.assertTrue(v060.DEPRECATED)
        v060_required = v060.INPUT_TYPES()["required"]
        self.assertEqual(len(v060_required), 22)
        self.assertEqual(list(v060_required["请求协议"][0]), list(contracts.PRE_GROK_PROTOCOLS))
        self.assertEqual(list(v060_required["模型"][0]), list(contracts.PRE_GROK_MODELS))
        self.assertNotIn("视频时长（秒）", v060_required)
        self.assertEqual(
            plugin.NODE_DISPLAY_NAME_MAPPINGS["MmuuAIUniversalNodeV060"],
            "mmuuai万能节点（旧版兼容 V060）",
        )
        v061 = plugin.NODE_CLASS_MAPPINGS["MmuuAIUniversalNodeV061"]
        self.assertTrue(v061.DEPRECATED)
        v061_required = v061.INPUT_TYPES()["required"]
        self.assertEqual(len(v061_required), 24)
        self.assertIn("温度", v061_required)
        self.assertNotIn("LLM｜温度", v061_required)
        self.assertEqual(
            plugin.NODE_DISPLAY_NAME_MAPPINGS["MmuuAIUniversalNodeV061"],
            "mmuuai万能节点（旧版兼容 V061）",
        )
        self.assertEqual(plugin.NODE_DISPLAY_NAME_MAPPINGS["MmuuAIUniversalNodeV062"], "mmuuai万能节点")

    def test_prompt_templates_are_loaded_and_combined(self):
        choices = prompt_templates.template_choices()
        self.assertEqual(choices[0], "不使用模板")
        self.assertIn("图片详细描述", choices)
        combined = prompt_templates.compose_prompt("图片详细描述", "重点关注左侧人物")
        self.assertIn("主体、环境、构图", combined)
        self.assertTrue(combined.endswith("用户补充要求：\n重点关注左侧人物"))
        self.assertEqual(prompt_templates.compose_prompt("不使用模板", "  原始提示词  "), "原始提示词")

    def test_prompt_template_can_run_without_user_supplement(self):
        result = prompt_templates.compose_prompt("长文本结构化整理", "")
        self.assertIn("保留全部关键事实", result)
        with self.assertRaisesRegex(ValueError, "提示词不能为空"):
            prompt_templates.compose_prompt("不使用模板", "")
        with self.assertRaisesRegex(ValueError, "不存在"):
            prompt_templates.compose_prompt("已经删除的模板", "补充")

    def test_local_templates_override_builtin_without_breaking_invalid_files(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            builtin = directory / "builtin.json"
            local = directory / "local.json"
            builtin.write_text('[{"名称":"示例","模板内容":"公共内容"}]', encoding="utf-8")
            local.write_text('[{"名称":"示例","模板内容":"个人内容"}]', encoding="utf-8")
            self.assertEqual(prompt_templates.load_prompt_templates(builtin, local), {"示例": "个人内容"})
            local.write_text("{错误", encoding="utf-8")
            with self.assertWarnsRegex(RuntimeWarning, "无法读取提示词模板文件"):
                self.assertEqual(prompt_templates.load_prompt_templates(builtin, local), {"示例": "公共内容"})

    def test_runtime_timeout_mapping(self):
        self.assertEqual(node_module._runtime_timeouts(600), ((30, 600), 600))
        self.assertEqual(node_module._runtime_timeouts(0), ((30, None), None))

    def test_dynamic_media_script_is_registered(self):
        self.assertEqual(plugin.WEB_DIRECTORY, "./web")
        for version in ("v054_2", "v060_1"):
            script = Path(plugin.__file__).parent / "web" / "js" / f"dynamic_media_{version}.js"
            source = script.read_text(encoding="utf-8")
            self.assertIn("MAX_IMAGES = 16", source)
            self.assertIn("MAX_VIDEOS = 6", source)
            self.assertIn('refreshInputSeries(node, "视频", "VIDEO", MAX_VIDEOS)', source)
            self.assertIn("lastConnected + 1", source)
            self.assertIn("DEFAULT_WIDTH_SCALE = 4 / 3", source)
            self.assertIn("currentWidth * DEFAULT_WIDTH_SCALE", source)
            self.assertIn("Math.max(currentWidth, computed[0])", source)
        current_source = (Path(plugin.__file__).parent / "web" / "js" / "dynamic_media_v060_1.js").read_text(encoding="utf-8")
        self.assertIn('"MmuuAIUniversalNodeV061"', current_source)
        self.assertIn('"MmuuAIUniversalNodeV062"', current_source)

    def test_ui_value_mapping(self):
        mapped = ui_schema.normalize_ui_values({
            "温度": 0.7, "思考强度": "高", "最大令牌数": 2048,
            "图片尺寸": "16:9", "图片分辨率": "2K", "图片质量": "高清",
            "回答详细度（GPT）": "详细", "推理模式（统一响应）": "专业",
            "图片审核强度": "低",
            "视频时长（秒）": 12, "视频分辨率": "720p",
        })
        self.assertEqual(mapped["thinking_level"], "high")
        self.assertEqual(mapped["resolution"], "2k")
        self.assertEqual(mapped["quality"], "hd")
        self.assertEqual(mapped["verbosity"], "high")
        self.assertEqual(mapped["reasoning_mode"], "pro")
        self.assertEqual(mapped["moderation"], "low")
        self.assertEqual(mapped["video_duration"], 12)
        self.assertEqual(mapped["video_resolution"], "720p")

        grouped = ui_schema.normalize_ui_values({
            "LLM｜温度": 0.3, "LLM｜思考强度": "低", "LLM｜最大令牌数": 1024,
            "LLM｜回答详细度（GPT）": "简洁", "LLM｜推理模式（统一响应）": "标准",
            "图片｜尺寸": "1:1", "图片｜分辨率": "1K", "图片｜质量": "高",
            "图片｜审核强度": "自动（上游默认）", "视频｜时长（秒）": 8,
            "视频｜分辨率": "1080p", "执行｜超时时间（秒，0不限）": 600,
            "执行｜关键限制": node_module.KEY_LIMITS[0],
        })
        self.assertEqual(grouped["temperature"], 0.3)
        self.assertEqual(grouped["video_duration"], 8)
        self.assertEqual(grouped["超时时间（秒，0不限）"], 600)

    def test_mask_is_rgba_with_transparent_edit_area(self):
        import torch
        mask = torch.tensor([[[0.0, 1.0]]])
        image = Image.open(io.BytesIO(media.mask_to_png(mask)))
        self.assertEqual(image.mode, "RGBA")
        self.assertEqual(list(image.getchannel("A").tobytes()), [255, 0])


if __name__ == "__main__":
    unittest.main()
