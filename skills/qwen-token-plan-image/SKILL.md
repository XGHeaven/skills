---
name: qwen-token-plan-image
description: >-
  通过千问 Token Plan 生成或编辑图片并下载到本地。支持 qwen-image-3.0-pro、qwen-image-2.0-pro、qwen-image-2.0、wan2.7-image、wan2.7-image-pro。
  在用户指定千问 Token Plan、Qwen Image，或要求用该服务进行文生图、图生图、编辑参考图时使用。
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

按参考图编辑或重绘。`--image` 可重复，顺序就是「图1」「图2」「图3」：

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --prompt "把图1转换成简洁线稿，保留主体轮廓" \
  --image ./photo.jpg \
  --output ./photo-line.png
```

## 参数

用户没指定模型时用 `qwen-image-3.0-pro`。脚本接受以下模型，实际可用性取决于套餐：`qwen-image-3.0-pro`、`qwen-image-2.0-pro`、`qwen-image-2.0`、`wan2.7-image`、`wan2.7-image-pro`。

- 文生图没指定尺寸时用 `1024*1024`。
- 带输入图且用户没指定尺寸时不要传 `--size`，让模型根据输入决定。
- 尺寸写成 `宽*高`，并给 `--size` 加引号，避免 shell 把 `*` 当成通配符。总像素在 `512*512` 到 `2048*2048` 之间，宽高比在 1:8 到 8:1 之间。
- 常用尺寸：`1024*1024`、`1024*1536`、`1536*1024`、`720*1280`、`1280*720`、`1080*1920`、`1920*1080`。
- 输入图最多 3 张。提示词用「图1」「图2」「图3」按 `--image` 的顺序指代。
- 要多张结果时用 `--n`，取值 1 到 6，默认 1。多张时文件名会加上 `-1`、`-2`。
- 用户明确不要改写提示词时加 `--no-prompt-extend`。
- 用户要求水印时加 `--watermark`。要排除某些内容时用 `--negative-prompt`，最多 500 字。

本地图片支持 JPG、JPEG、PNG、BMP、WEBP、GIF、TIFF，单张不超过 10MB。也接受 `http(s)` URL。透明 PNG 容易出问题，优先用不透明图。

## 结果

脚本会在链接有效期内把图片下载到 `--output`。没指定输出路径时，写到当前目录的 `qwen_image_时间戳.png`。

失败时把脚本打印的 `code` 和 `message` 告诉用户。用户没改提示词或图片时，不要原样重试。
