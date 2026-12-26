---
name: qwen-token-plan-speech
description: 通过千问 Token Plan 将文本合成为语音并下载到本地。在用户指定千问 Token Plan 或 Qwen Audio TTS 生成朗读、旁白、配音或语音播报时使用。
---

# 千问语音合成

运行前确认已设置 `QWEN_TOKEN_PLAN_API_KEY`。缺少时请用户在本地配置，勿在对话中索取或展示密钥。

使用[合成脚本](scripts/generate.py) 将待朗读文本发送给千问。需要 Python 3.9+，只用标准库。将 `SKILL_DIR` 设为本技能目录的绝对路径，在目标工作目录执行：

```bash
python3 "$SKILL_DIR/scripts/generate.py" \
  --text "欢迎收听今天的节目。" \
  --output ./intro.mp3
```

保留用户指定的朗读原文。多行文本可用 `--text-file ./script.txt` 读取 UTF-8 文件，替代 `--text`。

- 默认模型为 `qwen-audio-3.0-tts-plus`，音色为 `longanhuan_v3.6`。用 `--voice` 指定音色 ID，按[音色列表](https://platform.qianwenai.com/docs/developer-guides/speech/voice-list/qwen-audio-tts)核对与模型的兼容性。
- `--format` 支持 `mp3`、`wav`、`pcm`、`opus`。默认 MP3，采样率 22050 Hz，Opus 默认 24000 Hz。用 `--sample-rate` 指定采样率，`--rate` 调整语速（0.5–2.0，默认 1.0）。
- 省略 `--output` 时，在当前目录生成带时间戳的文件。脚本立即下载临时链接中的音频，成功后输出一行 JSON。将 `audio` 字段的本地路径交给用户。失败时说明错误，下载失败后先确认再重新合成，避免重复计费。

[Token Plan 语音合成文档](https://platform.qianwenai.com/docs/token-plan/best-practices/speech-synthesis)
