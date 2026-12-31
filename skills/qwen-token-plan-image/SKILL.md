---
name: qwen-token-plan-image
description: >-
  通过千问 Token Plan 生成或编辑图片并下载到本地。在用户指定千问 Token Plan、Qwen Image 或万相进行文生图、图生图、参考图编辑时使用。支持 Qwen-Image 3.5 的多图合成、透明背景和连续编辑。
---

# 千问图像生成

使用随技能附带的 [生成脚本](scripts/generate.py) 调用 Token Plan。脚本会把输入图片发送给该服务。

接口文档：<https://platform.qianwenai.com/docs/token-plan/best-practices/image-generation>

## 密钥

运行前确认已设置 `QWEN_TOKEN_PLAN_API_KEY`。缺少时请用户在本地配置，勿在对话中索取或展示密钥。

## 运行

需要 Python 3.9+，只使用标准库。先将 `SKILL_DIR` 设为本技能目录的绝对路径，再从目标工作目录执行；相对素材和输出路径以当前目录为准。进度在 stderr，成功时 stdout 只有一行 JSON：`model`、`images`。

文生图：

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --prompt "一张白底极简植物线稿" \
  --size '1024*1024' \
  --output ./plant.png
```

按参考图编辑或重绘。重复传入 `--image`，按顺序用「图1」「图2」等指代：

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --prompt "把图1转换成简洁线稿，保留主体轮廓" \
  --image ./photo.jpg \
  --output ./photo-line.png
```

## Qwen-Image 3.5

个人版和团队版均可用。需要多图合成、透明背景或连续编辑时，传 `--model qwen-image-3.5`。该模型支持最多 10 张参考图，省略 `--size` 时自动选尺寸。它不支持 `--negative-prompt`，请在提示词中直接描述想要的画面。

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --model qwen-image-3.5 \
  --prompt "一片绿色银杏叶图标，叶片以外的区域完全透明" \
  --force-rgba --output ./leaf.png
```

连续编辑时，用 `--consistent-edit` 和 `--image` 传入上一轮的 RGB 图片，提示词只描述这次要改的部分。每轮都传最新结果，优先只传一张底图。此模式与 `--force-rgba` 互斥。[模型参数](https://platform.qianwenai.com/docs/api-reference/image-generation/qwen-image-editing)

## 参数

常规任务默认使用 `qwen-image-3.0-pro`。还可选 `wan2.7-image`、`wan2.7-image-pro`，团队版可选 `qwen-image-2.0-pro`、`qwen-image-2.0`。

- 除 3.5 外，文生图默认用 `1024*1024`。带输入图且用户没指定尺寸时省略 `--size`。
- 尺寸写成 `宽*高`，并给 `--size` 加引号，避免 shell 把 `*` 当成通配符。总像素在 `512*512` 到 `2048*2048` 之间，宽高比在 1:8 到 8:1 之间。
- 常用尺寸：`1024*1024`、`1024*1536`、`1536*1024`、`720*1280`、`1280*720`、`1080*1920`、`1920*1080`。
- 除 3.5 外，脚本最多接受 3 张输入图。
- 要多张结果时用 `--n`，取值 1 到 6，默认 1。多张时文件名会加上 `-1`、`-2`。
- 用户明确不要改写提示词时加 `--no-prompt-extend`。
- 用户要求水印时加 `--watermark`。支持反向提示词的模型可用 `--negative-prompt`，最多 500 字。

本地图片支持 JPG、JPEG、PNG、BMP、WEBP、GIF、TIFF，单张不超过 10MB。也接受 `http(s)` URL。透明 PNG 容易出问题，优先用不透明图。

## 结果

脚本会在链接有效期内把图片下载到 `--output`。没指定输出路径时，写到当前目录的 `qwen_image_时间戳.png`。

失败时把脚本打印的 `code` 和 `message` 告诉用户。用户没改提示词或图片时，不要原样重试。
