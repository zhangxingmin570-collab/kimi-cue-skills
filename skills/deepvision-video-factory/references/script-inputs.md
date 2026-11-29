# 脚本输入与合成样例

以下仅说明输入格式；示例文字和数字不是 DeepVision 业务事实。每次替换成任务已确认的数据与来源。

## 静态最终叠层

`overlay.json`：

```json
[
  {"text":"中文标题测试", "x":64, "y":80, "size":40},
  {"text":"合成示例：12 → 18\n非业务数据", "x":64, "y":170, "size":30}
]
```

```bash
python3 scripts/overlay_text.py --input clean-frame.png --output preview.png --spec overlay.json --font /path/to/available-cjk-font.ttf
```

需要 Pillow；不能自动判断每个汉字是否有字形，务必看图验收。不在叠层后再送生成模型“生成带字视频”。

## 最终字幕或静音画面文字

`timeline.json`：

```json
[
  {"start":0.2, "end":3.7, "text":"中文标题测试"},
  {"start":4.0, "end":7.7, "text":"合成示例：12 → 18\n非业务数据"}
]
```

```bash
python3 scripts/add_subtitles.py --timeline timeline.json --duration 8 --width 1280 --height 720 --font-family "Available CJK Font" --ass-output captions.ass --ass-only
```

要渲染，去掉 `--ass-only` 并补 `--video clean.mp4 --output final.mp4`；无音频任务补 `--silent`，替换已定稿音轨用 `--audio final-mix.wav`。字体在自定义目录时补 `--fonts-dir /path/to/fonts`；调用方确认字体内部家族名正确且提供中文字形。底版与时间轴尺寸/时长必须一致；替换音轨差异超过 0.1 秒会停止。字幕按 ASS 厘秒精度生成；单轨不允许重叠，长文本用换行和减小字体；文字不接受 ASS 控制标签、花括号或反斜线。

## 已明确时间窗口的音频片段

```bash
bash scripts/align_segments.sh --inputs part-a.wav part-b.wav --target-seconds 4 --output narration.wav --plan-only
```

检查速度比例是否适合声音后去掉 `--plan-only`。WAV 计划可只用 Python 标准库，非 WAV 探测和实际渲染需要已存在的 FFmpeg/ffprobe。输出是 48 kHz 双声道 PCM WAV；生成后听检并重新获取最终字幕时间轴。固定窗口对齐不能代替逐句时间戳；需要自然配音时优先调整画面时长，避免大幅改变语速。

所有脚本拒绝覆盖已有输出；用新的输出名重试。FFmpeg 可用参数 `--ffmpeg` / `--ffprobe` 或环境变量 `FFMPEG` / `FFPROBE` 指定现有二进制；不包含安装步骤。
