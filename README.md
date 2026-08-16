# 提示词预设模板节点

这是一个面向 ComfyUI 工作流的提示词配置与复用节点，用于将常用提示词、系统指令和任务参数整理为可重复使用的工作流预设。

用户可以把已经验证有效的提示词结构保存在工作流中，根据不同任务建立独立模板，例如内容描述、画面分析、风格要求、修改指令和结构化文本处理。再次使用时，只需载入对应工作流并替换少量内容，无需重复整理整套参数。

## 主要用途

- 保存和复用常用提示词
- 分离任务提示词与系统提示词
- 为不同工作流建立固定的参数组合
- 接收图片和视频作为提示词上下文
- 统一整理文本、图片及任务结果
- 减少重复配置，提高工作流复用效率
- 适合制作个人工作流模板和团队内部预设

## 使用方式

1. 在节点中填写任务提示词和系统提示词。
2. 根据工作流需要配置相关参数。
3. 接入需要参与处理的图片或视频。
4. 将配置完成的节点随 ComfyUI 工作流一起保存。
5. 后续载入工作流，即可继续使用原有提示词和参数组合。

## 预设模板示例

- 图片内容描述模板
- 参考图片修改指令模板
- 视频素材理解模板
- 长文本整理模板
- 固定格式输出模板
- 不同任务风格的系统提示词模板

## 使用说明

本节点的“预设模板”通过 ComfyUI 工作流保存和复用。节点当前不提供独立的在线模板市场、模板下载或账号同步功能。

部分任务需要用户自行配置其有权使用的兼容服务及访问凭证。不同服务支持的输入类型、参数和返回结果可能存在差异，请以对应服务的实际能力为准。

## 安全提醒

`密钥`字段声明了 ComfyUI 常用的 `password=True` 元数据，但本机验证的 ComfyUI 前端 1.45.20 会忽略该元数据并显示普通文本框。插件的前端脚本只负责逐个显示图片输入口，不读取或处理密钥。

无论前端是否遮罩，ComfyUI 都会把控件值保存进工作流 JSON。导出、上传或分享工作流前必须清空密钥。插件不会把密钥写入日志、错误、测试夹具或原始响应；图片和视频的 Base64 数据也会从原始响应输出中移除。

自定义基础地址只接受公网 HTTPS。插件拒绝 localhost、内网、链路本地、保留地址和解析到受限 IP 的域名。携带密钥的 API 请求不跟随重定向；自定义基础地址允许保留上游要求的查询参数。不携带密钥的图片 CDN 下载允许签名查询参数，并最多安全跟随 3 次经重新校验的公网 HTTPS 重定向。

基础地址界面默认显示 `https://mmuu.ai`，仅作为品牌展示，不参与请求。保持该默认值时，mmuu.uk、APIMart 和谷歌官网分别使用各自的预设 API 端点；用户改成其他地址后才按自定义 Base URL 请求。自定义接口类型必须填写自己的公网 HTTPS 地址。“自动补全版本路径”会补 `/v1` 或 Google 的 `/v1beta`；“保留填写路径”不会改写用户填写的路径和查询参数，各协议适配器只在其后追加对应路由。

## 模型

OpenAI 兼容模型：

- GPT-5.6
- GPT-5.6 Sol
- GPT-5.6 Terra
- GPT-5.6 Luna
- GPT Image 2 普通渠道，真实模型 ID：`gpt-image-2`
- GPT Image 2 APIMart 官方渠道，真实模型 ID：`gpt-image-2-official`，只允许搭配 APIMart

谷歌官网模型：

- Gemini 3.6 Flash，真实模型 ID：`gemini-3.6-flash`
- Gemini 3.5 Flash，真实模型 ID：`gemini-3.5-flash`
- Gemini 3.5 Flash-Lite，真实模型 ID：`gemini-3.5-flash-lite`
- Gemini 3.1 Pro 预览版，真实模型 ID：`gemini-3.1-pro-preview`
- Nano Banana Pro，真实模型 ID：`gemini-3-pro-image`
- Nano Banana 2，真实模型 ID：`gemini-3.1-flash-image`
- Nano Banana 2 Lite，真实模型 ID：`gemini-3.1-flash-lite-image`

模型下拉使用易读商品名，发送请求时自动转换为真实模型 ID。也可以选择“自定义模型（使用下方字段）”并填写任意模型 ID；节点不按已知模型名单拦截。Google 自定义模型 ID 包含 `image` 或 `banana` 时按图片模型构造输出参数，否则按文本模型处理。

## 协议与模式

界面协议已中文化：`聊天补全`、`统一响应`、`图片生成/编辑（自动）`、`谷歌交互`。

| 接口类型 | 文本 | 图片同步 | 图片异步 |
|---|---|---|---|
| mmuu.uk | 支持 | 支持 | 支持 |
| Sub2API 自定义 | 支持 | 支持 | 支持 |
| New API 自定义 | 支持 | 支持 | 不支持 |
| APIMart | 支持 | 文档无同步合同 | 支持 |
| 谷歌官网 | Interactions API | 支持 | 后台交互并轮询 |

“自动（同步优先）”在存在同步合同时使用同步。Responses 强制异步时真实发送 `background=true`，再通过 `GET /v1/responses/{id}` 轮询；Chat Completions 没有统一后台任务合同，仍只支持同步。节点始终等待最终结果后再向 ComfyUI 输出。

在“聊天补全”或“统一响应”中连接图片时，节点会按各自的官方多模态合同发送图片理解请求：Chat Completions 使用 `image_url` 内容块，Responses 使用 `input_image` 内容块。连接图片不会把文本协议改成图片编辑；只有选择“图片生成/编辑（自动）”时才会根据是否有图片切换生成或编辑。

选择“图片生成/编辑（自动）”时，如果连接了任意图片或遮罩，节点会在发送前自动解析为图片编辑：mmuu/Sub2API 改用 `/v1/images/edits` multipart；APIMart 仍使用 `/v1/images/generations` JSON，并加入 `image_urls`。没有输入图片时自动保持文生图，不会误走编辑端点。

Google 使用官方推荐的 `POST /v1beta/interactions`。异步模式发送 `background=true`，再通过 `GET /v1beta/interactions/{id}` 轮询。POST 超时或连接中断不会自动重发。

## 图片与视频输入

- 初始只显示 `图片1`；连接后自动出现 `图片2`，依次增加，最多 16 个 IMAGE 接口。
- 新增节点的默认宽度约为 ComfyUI 自动计算宽度的 4/3，动态增加图片接口时会保留用户手动设置的宽度。
- 后端始终声明全部 16 个标准接口。若平台不加载前端脚本，会回退为同时显示 16 个接口，不影响工作流执行。
- 每个接口可以接单张图片或 IMAGE batch，所有接口合计最多 16 张。
- 提供 `视频1`、`视频2` 两个 VIDEO 接口，目前只用于谷歌官网。
- 视频保留 ComfyUI 输入容器，支持 Google 文档列出的 MP4、MOV、MPEG、AVI、WebM、FLV、WMV 和 3GPP。
- 节点不再对 Google 内联媒体总量、Google 图像模型参考图数量或模型/媒体组合做额外预检；请求超出平台实际能力时直接显示服务端错误。
- `遮罩`用于 Sub2API/New API multipart 编辑；APIMart 通过 `mask_url` 发送。Google 交互协议没有遮罩字段，因此仍会在本地拒绝，避免静默丢弃输入。

## 请求参数

节点不再显示“发送……”开关。文本模型只保留温度、思考强度、最大令牌数；图片模型只保留图片分辨率、图片尺寸、图片质量。图片生成数量固定为 1，不显示数量字段。

同一套字段由适配器转换为真实协议参数：最大令牌数在 Chat Completions 中发送为 `max_completion_tokens`，在 Responses 和 Google 中发送为 `max_output_tokens`；思考强度分别发送为 OpenAI `reasoning_effort` 或 Google `thinking_level`。

图片适配器按平台映射字段：APIMart 发送 `n=1`、`size`、`resolution`；官方渠道可额外发送明确选择的 `quality`；New API 发送 `size` 但不发送 `resolution`；Google 把分辨率和尺寸映射为 `image_size` 与 `aspect_ratio`。节点不再按本地模型白名单拒绝尺寸、分辨率、比例或遮罩组合，服务端拥有最终决定权。图片质量选择“自动”时不注入 `quality=auto`，由服务端使用自身默认设置。

mmuu.uk 当前实际使用 Sub2API 的 OpenAI OAuth/Codex 图像通道。该通道可能忽略单独的 `size` 比例参数，因此节点仅对 mmuu.uk/Sub2API 的比例尺寸自动向原提示词补充严格画布比例要求，同时仍发送原始 `size`；APIMart、New API 和 Google 不使用这项兼容处理。1K 返回像素不承诺等同于 OpenAI 官方固定像素。

Gemini 3.6 Flash 与 Gemini 3.5 Flash-Lite 已弃用采样温度，适配器会自动省略温度，同时继续发送最大输出令牌数和用户选择的思考强度。节点不再按模型拦截思考强度，服务端模型能力校验始终具有最终权威。

节点当前不发送 OpenAI 图片 `moderation`、Google `safety_settings` 或额外 Moderations 请求，因此各平台使用自己的默认安全审核。OpenAI 图片接口未指定 `moderation` 时默认为 `auto`。Responses 后台模式会在上游暂存任务状态以支持轮询。

## 输出

固定输出是 `文本 STRING`、`图片 IMAGE`、`原始响应 STRING`。没有图片时返回 `None`，没有文本时返回空字符串，不生成占位图。

## 安装

将整个目录放到 ComfyUI 的 `custom_nodes` 下，安装依赖并重启：

```powershell
python -m pip install -r requirements.txt
```

插件只使用 `requests`、Pillow、Torch 和 ComfyUI 运行依赖，不执行命令、不安装运行时组件、不注册 Web 路由。节点设置了 `API_NODE = True`；随附的短前端脚本只控制动态图片端口。

0.5.0 删除全部发送开关和非核心参数，统一文本/图片字段，并改为逐个显示图片接口。由于控件顺序发生破坏性变化，升级后必须删除旧节点实例并重新添加，不能继续使用 0.4.0 的节点实例。

0.5.1 将图片生成与图片编辑合并为自动任务类型，增加约三分之一的节点默认宽度，并把基础地址默认展示文字改为 `https://mmuu.ai`。内部节点标识已更新，升级后需要重新添加节点。

0.5.2 删除 18 MB 内联媒体预检，以及按模型维护的图片数量、尺寸、分辨率、比例、思考强度、视频和遮罩组合白名单。协议无法表达的输入仍会报错，网络和资源安全边界保持不变。

0.5.3 增加自定义模型、Responses 真实后台轮询、签名 CDN 图片 URL 与安全重定向；JSON/SSE 上限提高到 128 MB，单图下载上限提高到 100 MB。节点字段发生变化，升级后需要重新添加节点。

0.5.4 增加基础地址路径处理模式和查询参数兼容；Chat Completions 与 Responses 支持最多 16 张图片理解；异步任务兼容常见的 `request_id`、`job_id`、`state`、`done`、`finished` 等返回别名。节点字段发生变化，升级后需要重新添加节点。

## 真实接口验证

2026-08-16 使用用户授权的真实密钥完成最低成本验证，密钥未写入插件或测试文件：

- mmuu.uk：`gpt-5.6` 的 Chat Completions 与 Responses 均成功返回文本。
- mmuu.uk：`gpt-image-2` 的 1:1、16:9、9:16 文生图均成功；0.5.0 最终链路复测中，自动提示词比例补强后的 16:9 返回 `1672×941`。multipart 图片编辑成功返回图片并保持构图。
- APIMart：`gpt-image-2` 与 `gpt-image-2-official` 的文生图和使用 Base64 `image_urls` 的图生图任务均进入 `completed`。
- APIMart 任务结果落在 `getapib.org`。本机网络把该域名解析到代理保留地址且 TLS 握手持续中断，所以本机未能下载并核对返回像素；节点只对安全 GET 做三次有限退避重试，绝不重发生成 POST。RunningHub 的结果 CDN 下载仍需在平台环境验证。
- Google：`gemini-3.6-flash`、`gemini-3.5-flash`、`gemini-3.5-flash-lite` 均通过 Interactions API 成功返回文本。
- Google：向 `gemini-3.6-flash` 同时发送一张红色圆形图片和一段蓝底黄色方块 MP4，模型准确识别出两种媒体内容，证明图片、视频和模型路由已真实贯通。
- Google：`gemini-3.1-pro-preview` 以及三个 Nano Banana 模型的文生图、图生图编辑请求均准确到达对应模型，但当前 Google 项目的这些模型免费层限额为 0，服务端返回 HTTP 429。因此只能确认认证、端点和模型路由正确，不能宣称其文本、生成图片或编辑图片已经返回成功；没有对 POST 自动重试。

2026-08-16 对 0.5.4 再次完成每个内置模型至少两次的真实能力验证：

- mmuu.uk：`gpt-5.6`、`gpt-5.6-sol`、`gpt-5.6-terra`、`gpt-5.6-luna` 分别通过 Chat Completions 和 Responses 各执行一次图片理解，8 次均准确识别红色圆形和蓝色正方形。
- mmuu.uk：`gpt-image-2` 的图片生成与图片编辑均成功返回并解码为 `1254×1254`。
- APIMart：`gpt-image-2` 普通渠道与 `gpt-image-2-official` 官方渠道分别完成图片生成和图片编辑，4 次任务均返回图片引用；本机仍因 `getapib.org` TLS/连接中断无法下载像素。
- Google：`gemini-3.6-flash`、`gemini-3.5-flash`、`gemini-3.5-flash-lite` 分别再次完成图片理解和图片+视频理解；修正测试视频素材后，三者都准确识别静态图中的红色圆形、蓝色正方形，以及视频中的蓝色背景和黄色正方形。
- Google：`gemini-3.1-pro-preview` 和 `gemini-3-pro-image` 的两次能力请求均明确返回免费层配额为 0 的 HTTP 429。`gemini-3.1-flash-image` 与 `gemini-3.1-flash-lite-image` 使用默认思考参数后不再出现参数合同错误，随后返回配额为 0 或连接中断；连接中断的 POST 保持结果未知且没有重发。
- 真实测试没有使用自定义模型选项，因为用户未提供对应模型 ID；所有密钥均通过隐藏输入传入，没有写入脚本、插件、README 或安装包。

## 合同依据

- [Google Gemini 模型列表](https://ai.google.dev/gemini-api/docs/models)
- [Google Interactions API](https://ai.google.dev/api/interactions-api)
- [Google Nano Banana 图片生成](https://ai.google.dev/gemini-api/docs/image-generation)
- [Google 视频理解](https://ai.google.dev/gemini-api/docs/video-understanding)
- [Google 后台执行](https://ai.google.dev/gemini-api/docs/background-execution)
- [Sub2API](https://github.com/Wei-Shaw/sub2api)
- [New API](https://github.com/QuantumNous/new-api)
- [APIMart GPT Image 2](https://docs.apimart.ai/cn/api-reference/images/gpt-image-2/generation)
- [APIMart GPT Image 2 官方渠道](https://docs.apimart.ai/cn/api-reference/images/gpt-image-2/official)
- [RunningHub 官方 ComfyUI 插件示例](https://github.com/HM-RunningHub/ComfyUI_RH_OpenAPI)

这些文档是实现依据，不代表 RunningHub 已保证接受第三方中转节点或任意 HTTPS 端点。
