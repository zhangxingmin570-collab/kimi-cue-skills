---
name: brand-film-production-qc
description: 把已批准的企业宣传片、品牌片、招商片方案做成可发布成片，并用一键全检脚本做全面复检、逐条修复和版本交付。用于用户要求“按方案直接做样片”“生成定妆照、关键帧、视频、配音、配乐并剪成片”“全面检视成片还有哪些问题”“全量修复出下一版”“固化全检脚本与参数存档”“出审片反馈表”时。覆盖批量生成、整条配音切句、配乐对齐拼接、图形叠层、总装混音编码、一键全检（编码、响度、黑帧冻帧、文字识别、转写对字幕、人脸一致性、分轨语音背景比、片尾）、原分辨率核实、审片反馈表与参数存档。只要文案策划和分镜提示词时用 enterprise-brand-film-factory；15 秒信息流短视频、单纯剪辑或加字幕不用本技能。
---

# 宣传片成片制作与一键全检

把“方案”变成“能发的成片”，并让每一版都可复检、可复现、可增量修改。上游策划用 `enterprise-brand-film-factory`；生成工具调用前按需读 `tts-prompter`、`music-prompter`、`video-generation`。

## 工作流

### 1. 开工
读已批方案、项目指令和用户最新口径（自称、背书、禁用字样、联系人、片尾号召），写入 `notes/<版本>_plan.md`。通读 `references/pitfalls.md`，把适用条目转成本项目的提示词约束和 `project.json` 文本规则。

### 2. 批量生成
按 `references/pipeline.md` 的阶段与并行策略执行：定妆照 → 关键帧（人物镜头必带定妆照参考）→ 视频（一次并发全部镜头）；同时整条录旁白、生成足长配乐、写图形脚本。每次生成调用后立即落盘提示词：

```bash
python3 scripts/gen_log.py add 参数存档/gen_ledger.jsonl --kind video --shot S11 --model <模型> --out clips/S11.mp4 --refs key/K11_169.png --prompt-file /tmp/p.txt
```

视频到货后抽帧目检；选定版本用 `gen_log.py pick` 标记。

### 3. 声音
```bash
python3 scripts/vo_split.py audio/vo_full.wav lines.json --prefix vo1_ --outdir audio/   # 匹配率<0.8 的句子人工听辨
python3 scripts/music_splice.py analyze audio/music.mp3                                 # 节拍与段落
python3 scripts/music_splice.py search  audio/music.mp3 plan.json                       # 跳点候选
python3 scripts/music_splice.py render  audio/music.mp3 music.json --out edit/music_edit.wav
```

### 4. 剪辑
以 `render.py` 为时间线与混音的单一来源（镜头表、旁白偏移、字幕、推近、配乐、音效、编码参数），子命令 `segs / assemble / mix / mux`，只重渲改动分段。固定参数见 `references/pipeline.md`。混音脚本须能导出旁白、配乐、环境声、音效四路分轨供全检。

### 5. 一键全检
写 `参数存档_<版本>/project.json`（字段见 `templates/project.example.json`），然后：

```bash
python3 scripts/fullcheck.py 参数存档_v1.0/project.json --out qc/fullcheck_v1.0 [--baseline qc/fullcheck_v0.9/qc.json] [--vlm] [--reuse]
```

后台运行，期间写交接文档；成片不变只改规则时加 `--reuse` 重判（2分41秒片实测约 1.5 分钟）。首轮结果先对照 `references/qc-checklist.md` 的“配置要点”排除误报，再把问题报给用户。

### 6. 人工核实
全检报告末尾“必须人工看”的项（手部、口型、商标、实景文字、同质化、开场与片尾、听感）逐项核实；视觉模型意见只作线索：

```bash
python3 scripts/strip.py 成片.mp4 52.3 --n 6 --step 0.12 --crop 900,400,500,400 --scale 2 --out qc/s09_hand.jpg
```

确认的问题进入清单，排除的误报在报告中注明“已排除”。

### 7. 回应“还有哪些问题”
按 P1/P2/P3 列问题清单：时间码、镜头、现象、证据（数据或截图）、根因、修法、预估工时；附证据板。不夸大，不把机器误报当问题，也不把已提醒过的事项重复罗列。

### 8. 修复出新版
从上一版参数存档复制脚本，问题清单一轮修完；新增或改动镜头先过关键帧再出视频。重跑 `fullcheck.py --baseline` 确认“已解决、新出现、仍存在”，P1 清零才交付。

### 9. 交付
交付目录：成片、封面、SRT、镜头预览、审片反馈表、参数存档、交接说明（`templates/handoff-template.md`）。

```bash
python3 scripts/review_sheet.py 参数存档_v1.0/project.json --out delivery/…/<项目>_<版本>_审片反馈表_<日期>.xlsx
```

只有实际导出且通过全检的文件才写“已交付”；无法核验的写“未验证”。

## 规则

- 面向明星、IP 方、投资人的片子，开场庄重带入，不用调侃式钩子；片尾行动号召与联系方式停留 ≥5 秒，配乐完整收束。
- 需要可读的中文、品牌名、数字一律后期叠加，不交给视频模型写字。
- 客户确认已签约或已授权的背书照用，但交接文档保留“授权凭证待核”项；健康、金融类主张仍按“主张—证据—适用条件—表现形式”核验。
- 画面是否加显式 AI 标识按客户指示；去掉时保留文件隐式标识，并写明平台声明义务。
- 关键参数、选定版本和进度随时写入 `notes/`，防止上下文压缩后丢失。
- 用户问耗时时，用文件时间戳还原各阶段耗时，如实说明串行等待与返工占比，并给出压缩方案。

## 资源

| 文件 | 用途 |
|---|---|
| `scripts/fullcheck.py` | 一键全检，出 `qc_report.md` / `qc.json` / `preview.jpg`；返回码 0 无 P1、1 有 P1、2 配置错误 |
| `scripts/strip.py` | 原分辨率连续帧与裁切放大，核实疑点 |
| `scripts/vo_split.py` | 整条旁白按最长静音逐句切分 |
| `scripts/music_splice.py` | 配乐节拍分析、跳点搜索、采样级拼接 |
| `scripts/gen_log.py` | 生成提示词台账（落盘、标记采用、导出文档） |
| `scripts/review_sheet.py` | 逐镜截图审片反馈表（Excel） |
| `references/pipeline.md` | 目录命名、阶段时间预算、剪辑编码固定参数、参数存档 |
| `references/qc-checklist.md` | 全检模块、阈值、人工核实项、视觉模型误报处理、标识规则 |
| `references/pitfalls.md` | 32 条实测踩坑与用户口径反馈 |
| `templates/project.example.json` | 全检与反馈表配置模板 |
| `templates/vlm_prompt.txt` | 视觉模型分段审看提示词 |
| `templates/handoff-template.md` | 交接说明与修复验收模板 |
