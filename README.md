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

## 提示词模板

节点内置图片描述、多图对比、视频分析、语音转写、人物合影、局部修改、人物一致性和长文本整理模板。选择模板后，节点会把模板内容放在用户提示词前面；选择“不使用模板”时保持原提示词不变。

公共模板保存在 `prompt_templates.json`。以后增加模板时，只需按现有格式添加一项并重启 ComfyUI。个人模板可以写入同目录下的 `prompt_templates.local.json`；同名个人模板会覆盖公共模板，并且该文件默认不会上传到 GitHub。

## 预设模板示例

- 图片内容描述模板
- 参考图片修改指令模板
- 视频素材理解模板
- 长文本整理模板
- 固定格式输出模板
- 不同任务风格的系统提示词模板

## 安装说明

### 安装位置

将仓库放到 ComfyUI 安装目录下的 `custom_nodes` 文件夹中，最终目录结构应为：

```text
ComfyUI/
└── custom_nodes/
    └── ComfyUI-Prompt-Preset-Template-Node/
        ├── __init__.py
        ├── node.py
        └── requirements.txt
```

请确认 `__init__.py` 直接位于 `ComfyUI-Prompt-Preset-Template-Node` 目录中，不要在外面额外嵌套一层同名文件夹。

### 使用 Git 安装

在 ComfyUI 的 `custom_nodes` 目录中运行：

```powershell
git clone https://github.com/mmuuai/ComfyUI-Prompt-Preset-Template-Node.git
cd ComfyUI-Prompt-Preset-Template-Node
python -m pip install -r requirements.txt
```

### 下载压缩包安装

1. 点击 GitHub 页面右上角的 `Code`，选择 `Download ZIP`。
2. 解压后，将插件目录放入 ComfyUI 的 `custom_nodes` 文件夹。
3. 在插件目录中执行 `python -m pip install -r requirements.txt`。
4. 完全重启 ComfyUI。

重启完成后，在 ComfyUI 节点搜索中输入 `mmuuai万能节点` 即可添加。
