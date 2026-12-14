---
name: qwen-token-plan-video
description: >-
  通过千问 Token Plan 的 HappyWan（happywan、happywan-prime）生成、编辑或延长视频并下载结果。
  在用户指定 HappyWan 或要求用千问 Token Plan 进行文生视频、图生视频、参考生视频、视频编辑或延长时使用。
---

# HappyWan 视频生成

使用随技能附带的 [生成脚本](scripts/generate.py) 调用 Token Plan。脚本会把选定的素材发送给该服务。

接口文档：<https://platform.qianwenai.com/docs/token-plan/best-practices/video-generation>

## 密钥

运行前确认已设置 `QWEN_TOKEN_PLAN_API_KEY`。缺少时请用户在本地配置，勿在对话中索取或展示密钥。

## 运行

需要 Python 3.9+，只使用标准库。先将 `SKILL_DIR` 设为本技能目录的绝对路径，再从目标工作目录执行；相对素材和输出路径以当前目录为准。进度在 stderr，成功时 stdout 只有一行 JSON：`task_id`、`status`、`video`、`last_frame`。

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --prompt "镜头缓缓推近，窗边的植物在微风中摆动" \
  --task auto \
  --media first_frame=./photo.png \
  --resolution 720P \
  --ratio adaptive \
  --duration 5 \
  --output ./photo.mp4
```

生成通常要几分钟。看到 `任务已提交：` 后不要再次提交。等待中断时，用同一个 task_id 接着查，task_id 可查 24 小时：

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --query TASK_ID \
  --output ./photo.mp4
```

## 选择任务

| 意图                       | `--task`    | `--media`                                               |
| -------------------------- | ----------- | ------------------------------------------------------- |
| 只有文字                   | `auto`      | 不传                                                    |
| 首帧、尾帧或首尾帧         | `auto`      | `first_frame`、`last_frame`，各一张                     |
| 参考图片、视频、音频来生成 | `reference` | `reference_image`、`reference_video`、`reference_audio` |
| 修改已有视频               | `edit`      | 至少一段 `reference_video`，可加参考图或音频            |
| 延长已有视频               | `extend`    | 只传 `reference_video`                                  |

`first_frame` / `last_frame` 与任何 `reference_*` 不能出现在同一次请求里。

参考素材按类型各自编号，按在 `--media` 里出现的顺序：第一个 `reference_image` 是「图1」，第一个 `reference_video` 是「视频1」，第一个 `reference_audio` 是「音频1」。提示词用这些称呼指代素材。

数量上限：参考图 50、参考视频 10 段、参考音频 10 段。参考视频和参考音频各自总时长不超过 45 秒。

## 参数

用户没指定时使用：`--model happywan`、`--resolution 720P`、`--ratio adaptive`、`--duration 5`、音频开启。

- 用户要模型自己决定时长时传 `--duration -1`。
- 用户要更快出片时传 `--model happywan-prime`。能力与 happywan 相同。
- 分辨率只使用 `480P`、`720P`、`1080P`。
- 宽高比只使用 `adaptive`、`21:9`、`16:9`、`4:3`、`1:1`、`3:4`、`9:16`。
- 时长只使用 `-1` 或 2 到 45 的整数。
- 编辑必须 `--ratio adaptive --duration -1`。
- 延长必须 `--ratio adaptive`。没指定延长秒数时用 `--duration -1`。
- 用户要求尾帧图片时加 `--last-frame`。要求水印时加 `--watermark`。不要出声音时加 `--no-audio`。
- 提示词最长 25000 个字符。

延长计费包含输入视频和输出视频。单向延长的成片只有延长出来的片段；双向延长的成片包含原视频和两端新增片段，`--duration` 表示完整成片时长。提示词写明向前、向后或双向。

## 本地素材

`--media` 接受本地路径、`http(s)` URL 和 `oss://` URL。

不超过 8 MiB 的图片和音频会内嵌到请求中。本地视频和超过 8 MiB 的图片或音频会先上传到临时存储，得到 48 小时有效的 `oss://` URL。上传所用模型名与 `--model` 一致。

图片：JPEG、PNG、BMP、WEBP、HEIC、HEIF、TIFF、GIF，单边 240–8000 像素，长短边比不超过 8:1，不超过 30MB。透明 PNG 容易出问题，优先用不透明图。

视频：MP4 或 MOV，2–45 秒，不超过 200MB。音频：WAV 或 MP3，2–45 秒，不超过 15MB。

## 结果

脚本会在链接有效期内下载结果，默认 MP4，可用 `--format mov` 请求 MOV。使用 `--output` 指定文件名时，让扩展名与格式一致。不指定时写到当前目录的 `happywan_时间戳.<格式>`。

失败时把脚本打印的 `code` 和 `message` 告诉用户。用户没改素材或参数时，不要原样重提。
