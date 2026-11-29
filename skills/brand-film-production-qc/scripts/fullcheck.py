#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宣传片成片一键全检。

用法：
  python3 fullcheck.py project.json [--out DIR] [--only a,b] [--skip a,b] [--vlm] [--baseline 上一版/qc.json]
检测模块：container loudness blackfreeze frames ocr asr faces stems mixend preview vlm
输出：DIR/qc_report.md、DIR/qc.json、DIR/preview.jpg（逐镜截图）、DIR/vlm/*.md（仅 --vlm）
返回码：0 = 无 P1；1 = 存在 P1；2 = 配置错误
配置字段见 references/qc-checklist.md 与 templates/project.example.json。
"""
import argparse, collections, difflib, glob, json, os, re, shutil, subprocess, sys, threading, time
import numpy as np

def _ocr_engine(threads):
    from rapidocr_onnxruntime import RapidOCR
    try:
        return RapidOCR(intra_op_num_threads=threads, inter_op_num_threads=1)
    except Exception:
        return RapidOCR()

def _ocr_img(eng, img):
    out, _ = eng(img)
    items = []
    for box, txt, sc in (out or []):
        b = np.array(box)
        items.append(dict(text=txt, score=round(float(sc), 3), x0=int(b[:, 0].min()), y0=int(b[:, 1].min()),
                          x1=int(b[:, 0].max()), y1=int(b[:, 1].max())))
    return items

if len(sys.argv) > 1 and sys.argv[1] == "--ocr-worker":
    # 内部用：python3 fullcheck.py --ocr-worker 成片 起点 时长 步长 宽 高 线程 输出.json
    film, a, d, step, w, h, th, outp = sys.argv[2], float(sys.argv[3]), float(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6]), int(sys.argv[7]), int(sys.argv[8]), sys.argv[9]
    eng = _ocr_engine(th); res = []
    pp = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{a:.3f}", "-t", f"{d:.3f}", "-i", film, "-an", "-vf", f"fps={1 / step:.6f}",
                           "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    k = 0
    while True:
        buf = pp.stdout.read(w * h * 3)
        if len(buf) < w * h * 3: break
        t = round(a + k * step, 3)
        if t < a + d - 1e-6:
            res.append(dict(t=t, items=_ocr_img(eng, np.frombuffer(buf, np.uint8).reshape(h, w, 3))))
        k += 1
    pp.wait(); json.dump(res, open(outp, "w"), ensure_ascii=False); sys.exit(0)

ALL = ["container", "loudness", "blackfreeze", "frames", "ocr", "asr", "faces", "stems", "mixend", "preview"]
ap = argparse.ArgumentParser()
ap.add_argument("config")
ap.add_argument("--out")
ap.add_argument("--only")
ap.add_argument("--skip")
ap.add_argument("--vlm", action="store_true", help="另行调用视觉模型逐段审看（结论仅作线索）")
ap.add_argument("--baseline", help="上一版 qc.json，用于修复验收对比")
ap.add_argument("--reuse", action="store_true", help="复用 OUT 中已有的 ocr.json 与转写结果，只重新判定（成片未变、只改规则时用）")
args = ap.parse_args()
try:
    CFG = json.load(open(args.config, encoding="utf-8"))
    FILM = CFG["film"]
    assert os.path.exists(FILM), f"成片不存在：{FILM}"
except Exception as e:
    print("配置错误：", e); sys.exit(2)
OUT = args.out or os.path.join(os.path.dirname(os.path.abspath(args.config)), f"qc_{CFG.get('version', 'v')}")
os.makedirs(OUT, exist_ok=True)
MODS = set(args.only.split(",")) if args.only else set(ALL)
if args.skip:
    MODS -= set(args.skip.split(","))
if args.vlm:
    MODS.add("vlm")
SPEC = CFG.get("spec", {})
RULES = CFG.get("text_rules", {})
ALLOW = CFG.get("allow", {})
SHOTS = CFG.get("shots", [])
T0 = time.time()

def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)

def run(cmd, **k):
    return subprocess.run(cmd, capture_output=True, text=True, **k)

def tc(t):
    if t is None:
        return "—"
    m, s = divmod(max(0.0, float(t)), 60)
    return f"{int(m)}:{s:04.1f}"

def shot_of(t):
    sid = "—"
    for s in SHOTS:
        if t >= s["start"] - 1e-6:
            sid = s["id"]
    return sid

def norm(s):
    return re.sub(r"[\W_]+", "", str(s)).lower()

def in_ranges(t, rs):
    return any(a - 1e-6 <= t <= b + 1e-6 for a, b in rs)

ISSUES, CHECKS, DATA = [], collections.OrderedDict(), {}

def issue(level, item, detail, t=None, fix="", shot=None):
    ISSUES.append(dict(level=level, item=item, t=None if t is None else round(float(t), 2),
                       shot=shot or (shot_of(t) if t is not None else "—"), detail=detail, fix=fix))

def check(name, status, summary):
    CHECKS[name] = dict(status=status, summary=summary)
    log(f"{name}: {status}｜{summary}")

# ---------------- 基础信息 ----------------
probe = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", FILM]).stdout)
V = next(s for s in probe["streams"] if s["codec_type"] == "video")
A = next((s for s in probe["streams"] if s["codec_type"] == "audio"), None)
W, H = int(V["width"]), int(V["height"])
num, den = map(int, V["r_frame_rate"].split("/"))
FPS = num / den
DUR = float(probe["format"]["duration"])
if SHOTS and "dur" in SHOTS[-1]:
    shot_end = SHOTS[-1]["start"] + SHOTS[-1]["dur"]
    if abs(shot_end - DUR) > 0.3:
        issue("P2", "时间线", f"配置镜头表总长 {shot_end:.2f}s 与成片 {DUR:.2f}s 不一致，镜头归属可能错位", fix="用剪辑脚本重新导出 project.json")

# ---------------- 后台任务：逐帧指标 / 响度 / 转写 ----------------
BG = {}
if "frames" in MODS:
    # 模糊度与合法电平按镜头取均值，不需要逐帧：默认 6fps 采样、按核数分段并行（光敏闪烁另用全帧率小图检测）
    FFPS = CFG.get("frames", {}).get("fps", 6); nch = max(1, min(4, (os.cpu_count() or 2) // 2)); BG["frames"] = []
    for c in range(nch):
        a = DUR * c / nch; meta = f"{OUT}/frame_meta_{c}.txt"
        BG["frames"].append((a, meta, subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-t", f"{DUR / nch:.3f}", "-i", FILM, "-an", "-vf",
                                     f"fps={FFPS},signalstats=stat=brng,blurdetect=block_width=32:block_height=32,"
                                     f"metadata=mode=print:file={meta}", "-f", "null", "-"])))
if "loudness" in MODS:
    BG["loud_f"] = open(f"{OUT}/ebur128.log", "w")
    BG["loudness"] = subprocess.Popen(["ffmpeg", "-hide_banner", "-nostats", "-i", FILM, "-vn", "-af", "ebur128=peak=true",
                                       "-f", "null", "-"], stderr=BG["loud_f"], stdout=subprocess.DEVNULL)
MONO = f"{OUT}/mix_mono16k.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", FILM, "-vn", "-ac", "1", "-ar", "16000", MONO])
if "asr" in MODS:
    if shutil.which("manus-speech-to-text"):
        if args.reuse and glob.glob(f"{OUT}/mix_mono16k_transcription_*.json"):
            BG["asr"] = None
        else:
            for f in glob.glob(f"{OUT}/mix_mono16k_transcription_*"):
                os.remove(f)
            BG["asr_f"] = open(f"{OUT}/asr.log", "w")
            BG["asr"] = subprocess.Popen(["manus-speech-to-text", MONO, "-g", "word"], cwd=OUT, stdout=BG["asr_f"], stderr=subprocess.STDOUT)
    else:
        check("asr", "未验证", "缺少 manus-speech-to-text，无法转写")

# ---------------- 1. 封装与编码 ----------------
if "container" in MODS:
    bad = []
    def want(cond, level, item, detail, fix=""):
        if not cond:
            bad.append(detail); issue(level, item, detail, fix=fix)
    if "width" in SPEC:
        want((W, H) == (SPEC["width"], SPEC["height"]), "P1", "规格", f"分辨率 {W}x{H}，要求 {SPEC['width']}x{SPEC['height']}")
    if "fps" in SPEC:
        want(abs(FPS - SPEC["fps"]) < 0.01, "P1", "规格", f"帧率 {FPS:.3f}，要求 {SPEC['fps']}")
    if "duration" in SPEC:
        lo, hi = SPEC["duration"]
        want(lo <= DUR <= hi, "P2", "规格", f"时长 {DUR:.2f}s 不在 {lo}–{hi}s")
    want(V.get("pix_fmt") == "yuv420p", "P2", "编码", f"像素格式 {V.get('pix_fmt')}（平台兼容建议 yuv420p）")
    tags = [V.get("color_space"), V.get("color_primaries"), V.get("color_transfer")]
    want(all(x == "bt709" for x in tags), "P2", "色彩", f"色彩标记 {tags}，未完整标注 BT.709，各播放器解码可能偏色",
         fix="总装前 setparams=colorspace=bt709…，编码加 -colorspace/-color_primaries/-color_trc bt709")
    want(V.get("color_range") in (None, "tv"), "P3", "色彩", f"色彩范围 {V.get('color_range')}（常规交付为 tv）")
    lv = V.get("level")
    if lv and "level_max" in SPEC:
        want(int(lv) <= int(SPEC["level_max"]), "P3", "编码", f"H.264 Level {int(lv) / 10:.1f} 高于 {int(SPEC['level_max']) / 10:.1f}，老旧设备可能不兼容")
    kf = run(["ffprobe", "-v", "error", "-select_streams", "v", "-skip_frame", "nokey", "-show_entries", "frame=pts_time",
              "-of", "csv=p=0", FILM]).stdout.split()
    kf = sorted(float(x) for x in kf if x.replace(".", "", 1).isdigit())
    gop = max(np.diff(kf + [DUR])) if kf else DUR
    want(gop <= SPEC.get("gop_max_s", 2.5) + 0.05, "P3", "编码", f"最长关键帧间隔 {gop:.2f}s，拖动定位慢", fix="编码加 -g 2×fps -keyint_min fps")
    with open(FILM, "rb") as fh:
        order, pos = [], 0
        size_total = os.path.getsize(FILM)
        while pos < size_total and len(order) < 12:
            fh.seek(pos); hd = fh.read(16)
            if len(hd) < 8: break
            sz = int.from_bytes(hd[:4], "big"); typ = hd[4:8].decode("latin1")
            if sz == 1: sz = int.from_bytes(hd[8:16], "big")
            if sz < 8: break
            order.append(typ); pos += sz
    faststart = "moov" in order and ("mdat" not in order or order.index("moov") < order.index("mdat"))
    want(faststart, "P3", "封装", "moov 不在文件头，网页播放需整片下载后才能起播", fix="-movflags +faststart")
    if A:
        want(int(A.get("sample_rate", 0)) == SPEC.get("audio_sr", 48000) and int(A.get("channels", 0)) == SPEC.get("audio_ch", 2),
             "P2", "音频规格", f"音频 {A.get('codec_name')} {A.get('sample_rate')}Hz {A.get('channels')}声道")
    else:
        issue("P1", "音频规格", "成片无音轨")
    ftags = {k.lower(): v for k, v in probe["format"].get("tags", {}).items()}
    lab = CFG.get("labels", {})
    if lab.get("metadata_required", True):
        want("aigc" in ftags, "P2", "标识", "文件元数据缺少 AIGC 隐式标识",
             fix='封装加 -metadata AIGC=\'{"Label":"1","ContentProducer":…,"ProduceID":…}\' -movflags +use_metadata_tags')
    DATA["container"] = dict(w=W, h=H, fps=round(FPS, 3), dur=round(DUR, 3), codec=V.get("codec_name"), profile=V.get("profile"),
                             level=lv, pix_fmt=V.get("pix_fmt"), color=tags, range=V.get("color_range"), gop_max=round(float(gop), 2),
                             faststart=faststart, atoms=order, audio=None if not A else f"{A.get('codec_name')} {A.get('sample_rate')} {A.get('channels')}ch",
                             aigc=ftags.get("aigc"))
    check("封装与编码", "通过" if not bad else "不通过",
          f"{W}x{H} {FPS:.2f}fps {DUR:.2f}s {V.get('codec_name')} {V.get('profile')}@{int(lv or 0) / 10:.1f} GOP≤{gop:.2f}s "
          f"{'moov前置' if faststart else 'moov在后'} {'有' if 'aigc' in ftags else '无'}AIGC元数据")
    if not lab.get("visible_required", True):
        issue("P3", "标识", "按客户指示画面不加显式“AI生成”标识：交付说明须提醒上传平台时勾选“含AI生成内容”声明，且不得清除文件隐式标识",
              fix="交接文档写明风险与平台声明义务（《人工智能生成合成内容标识办法》第十条）")

# ---------------- 2. 黑帧 / 冻帧 ----------------
if "blackfreeze" in MODS:
    p = run(["ffmpeg", "-hide_banner", "-nostats", "-i", FILM, "-an", "-vf",
             "blackdetect=d=0.2:pix_th=0.06,freezedetect=n=0.003:d=0.8", "-f", "null", "-"]).stderr
    blacks = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", p)]
    fs = [float(x) for x in re.findall(r"freeze_start: ([\d.]+)", p)]
    fd = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", p)]
    freezes = list(zip(fs, fd))
    nb = nf = 0
    for a, b in blacks:
        if not (in_ranges(a, ALLOW.get("black", [])) and in_ranges(b, ALLOW.get("black", []))):
            nb += 1; issue("P2", "黑帧", f"{tc(a)}–{tc(b)} 出现黑场 {b - a:.2f}s", t=a, fix="检查转场与片段出入点")
    for a, d in freezes:
        if not in_ranges(a, ALLOW.get("freeze", [])):
            nf += 1; issue("P2", "冻帧", f"{tc(a)} 起画面静止 {d:.2f}s", t=a, fix="静态镜头加 2–3% 推近，或换动态素材")
    DATA["blackfreeze"] = dict(black=blacks, freeze=freezes)
    check("黑帧冻帧", "通过" if nb + nf == 0 else "不通过", f"黑场 {len(blacks)} 段（豁免外 {nb}），冻帧 {len(freezes)} 段（豁免外 {nf}）")

# ---------------- 4. 人脸一致性 ----------------
def face_models():
    d = CFG.get("faces", {}).get("models_dir") or os.path.expanduser("~/.cache/brand-film-qc/models")
    os.makedirs(d, exist_ok=True)
    files = {"face_detection_yunet_2023mar.onnx": "face_detection_yunet", "face_recognition_sface_2021dec.onnx": "face_recognition_sface"}
    for fn, sub in files.items():
        p = os.path.join(d, fn)
        if os.path.exists(p) and os.path.getsize(p) > 100000: continue
        for base in ("https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/",
                     "https://github.com/opencv/opencv_zoo/raw/main/models/"):
            subprocess.run(["curl", "-sL", "--max-time", "120", "-o", p, f"{base}{sub}/{fn}"])
            if os.path.exists(p) and os.path.getsize(p) > 100000: break
    return [os.path.join(d, fn) for fn in files]

def run_faces():
        try:
            import cv2
            FC = CFG["faces"]
            dm, rm = face_models()
            det = cv2.FaceDetectorYN.create(dm, "", (320, 320), 0.75, 0.3, 5000)
            rec = cv2.FaceRecognizerSF.create(rm, "")
            def faces(img, minw):
                det.setInputSize((img.shape[1], img.shape[0])); _, f = det.detect(img)
                return [] if f is None else [(r, rec.feature(rec.alignCrop(img, r))) for r in f if r[2] >= minw]
            refs = {}
            for name, p in FC["refs"].items():
                fs = faces(cv2.imread(p), 40)
                if fs: refs[name] = max(fs, key=lambda z: z[0][2] * z[0][3])[1]
                else: issue("P3", "人脸一致性", f"参考图“{name}”未检出人脸：{p}")
            thr = FC.get("threshold", 0.363); minw = FC.get("min_face", 90)
            per = collections.defaultdict(lambda: collections.defaultdict(list))
            for t, img in iter_frames(FC.get("step", 0.5)):
                fs = faces(img, minw)
                if not fs: continue
                sid = shot_of(t)
                for name, r in refs.items():
                    per[sid][name].append(max(float(rec.match(f, r, cv2.FaceRecognizerSF_FR_COSINE)) for _, f in fs))
            rows, nbad = [], 0
            for name, shots in FC.get("expect", {}).items():
                if name not in refs: continue
                for sid in shots:
                    v = per.get(sid, {}).get(name, [])
                    if len(v) < 2:
                        rows.append(dict(name=name, shot=sid, n=len(v), med=None, max=None))
                        issue("P3", "人脸一致性", f"{sid} 未检出足够正脸（{len(v)} 帧），“{name}”一致性未验证，需目检", shot=sid)
                        continue
                    med, mx = float(np.median(v)), float(max(v))
                    rows.append(dict(name=name, shot=sid, n=len(v), med=round(med, 3), max=round(mx, 3)))
                    if med < thr:
                        nbad += 1
                        st = next((s["start"] for s in SHOTS if s["id"] == sid), None)
                        issue("P1" if mx < thr else "P2", "人脸一致性", f"{sid}“{name}”相似度 中位 {med:.2f}/最高 {mx:.2f}（阈值 {thr}），可能不像同一人",
                              t=st, shot=sid, fix="以定妆照为参考重出关键帧再生成视频，或截取相似度达标的区间")
            DATA["faces"] = rows
            check("人脸一致性", "通过" if nbad == 0 else "不通过", f"{len(rows)} 个镜头×角色，低于阈值 {nbad} 个（SFace 余弦，阈值 {thr}）")
        except Exception as e:
            check("人脸一致性", "未验证", f"{type(e).__name__}: {e}")

# ---------------- 3. 文字识别（OCR） ----------------
def iter_frames(step):
    pp = subprocess.Popen(["ffmpeg", "-v", "error", "-i", FILM, "-an", "-vf", f"fps={1 / step:.6f}", "-f", "rawvideo",
                           "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE)
    n, k = W * H * 3, 0
    while True:
        b = pp.stdout.read(n)
        if len(b) < n: break
        yield round(k * step, 3), np.frombuffer(b, np.uint8).reshape(H, W, 3)
        k += 1
    pp.wait()

def strip_allowed(text, allow):
    for a in sorted(allow, key=len, reverse=True):
        text = text.replace(norm(a), "")
    return text

FACE_T = None
if "faces" in MODS and CFG.get("faces", {}).get("refs"):
    FACE_T = threading.Thread(target=run_faces, daemon=True); FACE_T.start()   # 与 OCR 并行解码与推理

OCR = []
if "ocr" in MODS:
    try:
        import rapidocr_onnxruntime  # noqa: F401  缺库时走 ImportError 分支
        step = CFG.get("ocr", {}).get("step", 0.5)
        if args.reuse and os.path.exists(f"{OUT}/ocr.json"):
            OCR = json.load(open(f"{OUT}/ocr.json")); log(f"ocr 复用 {len(OCR)} 帧")
        else:
            # 按时间分段，多进程并行（每段起点对齐步长），默认 min(4, 核数//2) 个进程、每进程 2 线程
            nw = CFG.get("ocr", {}).get("workers") or max(1, min(4, (os.cpu_count() or 2) // 2))
            nst = int(np.ceil(DUR / step)); per = int(np.ceil(nst / nw)); jobs = []
            for c in range(nw):
                a = c * per * step; d = min(per * step, DUR - a)
                if d <= 0: continue
                op = f"{OUT}/_ocr_{c}.json"
                jobs.append((op, subprocess.Popen([sys.executable, os.path.abspath(__file__), "--ocr-worker", FILM, f"{a:.3f}", f"{d:.3f}", str(step),
                                                   str(W), str(H), "2", op], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)))
            for op, pp in jobs:
                pp.wait()
                if os.path.exists(op): OCR += json.load(open(op)); os.remove(op)
            OCR.sort(key=lambda f: f["t"]); log(f"ocr {len(OCR)} 帧（{len(jobs)} 进程）")
        json.dump(OCR, open(f"{OUT}/ocr.json", "w"), ensure_ascii=False)
        hits = 0
        # 禁用词
        for w in RULES.get("banned", []):
            ts = [f["t"] for f in OCR if any(norm(w) in norm(i["text"]) for i in f["items"])]
            if ts:
                hits += 1
                issue("P1", "禁用字样", f"画面出现“{w}”×{len(ts)}帧，首见 {tc(ts[0])}", t=ts[0], fix="删除对应叠层/重做图形")
        # 需避免的自称等（允许特定搭配）
        for rule in RULES.get("avoid", []):
            w, allow = rule["word"], rule.get("allow", [])
            ts = [f["t"] for f in OCR if any(norm(w) in strip_allowed(norm(i["text"]), allow) for i in f["items"])]
            if ts:
                hits += 1
                issue(rule.get("level", "P2"), "口径", f"画面出现“{w}”×{len(ts)}帧（{rule.get('why', '')}），首见 {tc(ts[0])}", t=ts[0],
                      fix=rule.get("fix", "改为统一口径"))
        # 必须露出
        for rule in RULES.get("required_screen", []):
            ts = [f["t"] for f in OCR if any(norm(rule["text"]) in norm(i["text"]) for i in f["items"])]
            need = rule.get("min_frames", 1)
            if len(ts) < need:
                hits += 1
                issue(rule.get("level", "P2"), "必备露出", f"画面“{rule['text']}”仅 {len(ts)} 帧（要求≥{need}）", fix="补图形锁版/字幕")
        # 常见错字
        for wrong, right in RULES.get("typo_map", {}).items():
            ts = [f["t"] for f in OCR if any(norm(wrong) in norm(i["text"]) for i in f["items"])]
            if ts:
                hits += 1; issue("P1", "错字", f"“{wrong}”应为“{right}”，首见 {tc(ts[0])}", t=ts[0])
        # 安全区与小字（按镜头聚合；ocr.ignore_text 为正则列表，命中的字标、界面示意文字不计）
        mg = SPEC.get("safe_margin", 0.05); minpx = SPEC.get("min_text_px", 22)
        ign = [re.compile(x) for x in CFG.get("ocr", {}).get("ignore_text", [])]
        seen_safe, seen_small = collections.OrderedDict(), collections.OrderedDict()
        for f in OCR:
            for i in f["items"]:
                tx = norm(i["text"])
                if i["score"] < 0.8 or len(tx) < 2 or any(x.search(i["text"]) or x.search(tx) for x in ign): continue
                sid = shot_of(f["t"])
                if i["x0"] < W * mg or i["x1"] > W * (1 - mg) or i["y0"] < H * mg or i["y1"] > H * (1 - mg):
                    d = seen_safe.setdefault(sid, dict(t=f["t"], ex={}))
                    d["ex"].setdefault(tx[:12], (i["text"][:16], i["x0"], i["x1"], i["y0"], i["y1"]))
                if i["y1"] - i["y0"] < minpx:
                    d = seen_small.setdefault(sid, dict(t=f["t"], ex={}, hmin=99))
                    d["ex"].setdefault(tx[:12], (i["text"][:16], i["y1"] - i["y0"])); d["hmin"] = min(d["hmin"], i["y1"] - i["y0"])
        for sid, d in seen_safe.items():
            ex = list(d["ex"].values()); e = ex[0]
            issue("P2", "安全区", f"{len(ex)} 处文字越出 {int(mg * 100)}% 安全区，如“{e[0]}”（x{e[1]}–{e[2]} y{e[3]}–{e[4]}）；实景文字随画面出画可忽略",
                  t=d["t"], shot=sid, fix="叠层内移或缩小")
        for sid, d in seen_small.items():
            ex = list(d["ex"].values())
            issue("P3", "小字", f"{len(ex)} 处字框高 <{minpx}px（最小 {d['hmin']}px），如" + "、".join(f"“{e[0]}”{e[1]}px" for e in ex[:3]) + "，手机端难读",
                  t=d["t"], shot=sid, fix="放大字号、删减，或确认属示意性小字")
        # 显式标识（仅当要求时）
        lab = CFG.get("labels", {})
        if lab.get("visible_required", False):
            kw = [norm(x) for x in lab.get("visible_text", ["AI生成", "人工智能生成"])]
            st = [f for f in OCR if f["t"] <= 5 and any(any(k in norm(i["text"]) for k in kw) for i in f["items"])]
            hmin = 0.05 * min(W, H)
            dur_ok = len(st) * CFG.get("ocr", {}).get("step", 0.5) >= 2.0
            hgt = max([i["y1"] - i["y0"] for f in st for i in f["items"] if any(k in norm(i["text"]) for k in kw)] or [0])
            if not (st and dur_ok and hgt >= hmin * 0.9):
                issue("P1", "标识", f"片头显式标识不足：命中 {len(st)} 帧、字框高 {hgt}px（要求起始画面≥2s、字高≥最短边5%≈{hmin:.0f}px）")
        # 行动号召停留
        cta = CFG.get("cta", {})
        step = CFG.get("ocr", {}).get("step", 0.5)
        for kwd in cta.get("keywords", []):
            pres = [any(norm(kwd) in norm(i["text"]) for i in f["items"]) for f in OCR]
            best = cur = 0; best_end = None
            for f, pz in zip(OCR, pres):
                cur = cur + 1 if pz else 0
                if cur > best: best, best_end = cur, f["t"]
            hold = best * step
            DATA.setdefault("cta", {})[kwd] = dict(hold_s=hold, until=best_end)
            if hold < cta.get("min_hold_s", 5.0):
                hits += 1
                issue("P1", "行动号召", f"“{kwd}”连续可见仅 {hold:.1f}s（要求≥{cta.get('min_hold_s', 5.0)}s）", t=best_end, fix="延长片尾卡并让配乐完整收尾")
        check("文字识别", "通过" if hits == 0 else "不通过", f"{len(OCR)} 帧（步长 {step}s）；禁用/口径/必备/号召问题 {hits} 项；安全区 {len(seen_safe)}、小字 {len(seen_small)}")
    except ImportError:
        check("文字识别", "未验证", "缺少 rapidocr_onnxruntime（sudo pip3 install rapidocr_onnxruntime）")
if FACE_T is not None:
    FACE_T.join()

# ---------------- 5. 分轨语音背景比 ----------------
def load_wav(p, sr=16000):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"], capture_output=True).stdout
    return np.frombuffer(raw, np.float32).copy()

def bandpass(x, lo, hi, sr=16000):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / sr); X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x))

AU = CFG.get("audio", {})
if "stems" in MODS:
    st = AU.get("stems", {})
    if st.get("vo") and st.get("bg") and AU.get("vo_lines"):
        SR = 16000; win = int(0.05 * SR)
        vo = load_wav(st["vo"]); bgs = [load_wav(p) for p in st["bg"]]
        n = max([len(vo)] + [len(b) for b in bgs]); vo = np.pad(vo, (0, n - len(vo)))
        bg = sum(np.pad(b, (0, n - len(b))) for b in bgs)
        vb, bb = bandpass(vo, 300, 3400), bandpass(bg, 300, 3400)
        fr = lambda x: x[:len(x) // win * win].reshape(-1, win)
        rows = []
        for L in AU["vo_lines"]:
            a, b = int(L["start"] * SR), int((L["start"] + L["dur"]) * SR)
            fv = fr(vo[a:b])
            if not len(fv): continue
            act = 20 * np.log10(np.sqrt((fv ** 2).mean(1)) + 1e-9) > -45
            if act.sum() == 0: continue
            s1 = 10 * np.log10((fr(vb[a:b])[act] ** 2).mean() / ((fr(bb[a:b])[act] ** 2).mean() + 1e-12))
            lvl = 10 * np.log10((fv[act] ** 2).mean() + 1e-12)
            rows.append(dict(id=L["id"], t=L["start"], snr_speech=round(float(s1), 1), vo_db=round(float(lvl), 1)))
            if s1 < 10:
                issue("P1" if s1 < 6 else "P2", "旁白清晰度", f"{L['id']} 语音频段语音背景比 {s1:.1f}dB（<10dB 偏低）", t=L["start"],
                      fix="该句下配乐闪避更深、音效降 4–6dB")
        lv = np.array([r["vo_db"] for r in rows])
        if len(lv) and lv.max() - lv.min() > 6:
            issue("P3", "旁白电平", f"旁白逐句电平极差 {lv.max() - lv.min():.1f}dB（>6dB 听感忽大忽小）", fix="逐句增益对齐后再压缩")
        # 配乐接缝：用未闪避的配乐（audio.music_raw，与成片同时间轴）在接点 ±0.3s 内的最大包络跳变，
        # 与接点前后 ±5s 的局部 95 分位比较；鼓点本身就有 ~10dB 起伏，只报“比周围明显更突兀”的接点
        sp = []
        mpath = AU.get("music_raw") or st.get("music")
        if mpath and os.path.exists(mpath) and AU.get("music_splices"):
            mu = load_wav(mpath)
            menv = 20 * np.log10(np.sqrt((fr(mu) ** 2).mean(1)) + 1e-9); dd = np.abs(np.diff(menv))
            for t in AU["music_splices"]:
                k = int(t * SR) // win
                if k < 6 or k + 6 > len(dd): continue
                jump = float(dd[k - 6:k + 6].max()); base = float(np.percentile(dd[max(0, k - 100):k + 100], 95))
                sp.append(dict(t=t, jump_db=round(jump, 1), local_p95_db=round(base, 1)))
                if jump > base + 4 and jump > 6:
                    issue("P2", "配乐接缝", f"{tc(t)} 配乐接点跳变 {jump:.1f}dB，高于周边常态 {base:.1f}dB，可能听出跳接", t=t,
                          fix="接点挪到同相位拍点并加 0.1s 等功率交叉淡化；务必耳听确认")
        DATA["stems"] = dict(snr=rows, splices=sp)
        low = [r for r in rows if r["snr_speech"] < 10]
        check("分轨语音背景比", "通过" if not low else "不通过",
              f"{len(rows)} 句，最低 {min([r['snr_speech'] for r in rows] or [0]):.1f}dB，<10dB {len(low)} 句；配乐接点 {len(sp)} 处")
    else:
        check("分轨语音背景比", "未验证", "未提供 audio.stems（vo/bg/music 分轨）与 audio.vo_lines；混音脚本应能导出分轨")

# ---------------- 6. 终混静音空洞与结尾 ----------------
if "mixend" in MODS:
    x = load_wav(MONO); SR = 16000; win = int(0.05 * SR)
    env = 20 * np.log10(np.sqrt((x[:len(x) // win * win].reshape(-1, win) ** 2).mean(1)) + 1e-9)
    holes, k = [], 0
    while k < len(env):
        if env[k] < -50:
            j = k
            while j < len(env) and env[j] < -50: j += 1
            a, b = k * 0.05, j * 0.05
            if b - a >= 0.3 and not (in_ranges(a, ALLOW.get("silence", [])) and in_ranges(b, ALLOW.get("silence", []))):
                holes.append((round(a, 2), round(b, 2)))
            k = j
        else:
            k += 1
    abrupt = False
    for a, b in holes:
        if b >= DUR - 0.3 and b - a > 1.0:
            ka = int(round(a / 0.05)); pre = float(env[max(0, ka - 6):ka].max()) if ka > 0 else -99.0
            if pre > -30:
                abrupt = True
                issue("P2", "片尾声音", f"{tc(a)} 起声音突然中断、画面仍在（静音 {b - a:.1f}s，中断前 {pre:.0f}dBFS）", t=a, fix="配乐延长到片尾并完整收束")
            else:
                issue("P3", "片尾留白", f"配乐在 {tc(a)} 已自然收束，之后 {b - a:.1f}s 无声", t=a, fix="可接受；想更饱满可延长尾音混响或铺底环境声到最后一帧")
        elif b < DUR - 0.3:
            issue("P3", "静音空洞", f"{tc(a)}–{tc(b)} 近静音 {b - a:.2f}s", t=a, fix="确认是否有意留白")
    last = 20 * np.log10(np.sqrt(np.mean(x[-int(0.2 * SR):] ** 2)) + 1e-9)
    if last > -35:
        issue("P2", "片尾声音", f"最后 0.2s 电平 {last:.1f}dBFS，结尾像被截断", t=DUR - 0.2, fix="配乐尾音完整淡出")
    DATA["mixend"] = dict(holes=holes, last_02s_db=round(float(last), 1))
    check("终混静音与结尾", "通过" if last <= -35 and not abrupt else "不通过",
          f"≥0.3s 近静音 {len(holes)} 段，最后0.2s {last:.1f}dBFS")

# ---------------- 7. 预览拼版 ----------------
if "preview" in MODS and SHOTS:
    from PIL import Image, ImageDraw, ImageFont
    tw, th, cols = 320, 180, 6
    rows_n = (len(SHOTS) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw, rows_n * (th + 26)), "white")
    fp = next((p for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]
               if os.path.exists(p)), None)
    fnt = ImageFont.truetype(fp, 18) if fp else ImageFont.load_default()
    for i, s in enumerate(SHOTS):
        t = s["start"] + s.get("dur", 2) * 0.62
        png = f"{OUT}/_pv.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", FILM, "-frames:v", "1", "-vf", f"scale={tw}:{th}", png])
        if os.path.exists(png):
            sheet.paste(Image.open(png), ((i % cols) * tw, (i // cols) * (th + 26) + 26))
        ImageDraw.Draw(sheet).text(((i % cols) * tw + 6, (i // cols) * (th + 26) + 2), f"{s['id']}  {tc(s['start'])}", fill=(40, 40, 40), font=fnt)
    sheet.save(f"{OUT}/preview.jpg", quality=88)
    if os.path.exists(f"{OUT}/_pv.png"): os.remove(f"{OUT}/_pv.png")
    check("逐镜预览", "已生成", "preview.jpg（每镜 62% 处）")

# ---------------- 8. 视觉模型审看（可选，仅作线索） ----------------
VLM_JOBS = []
if "vlm" in MODS:
    if shutil.which("manus-analyze-video"):
        os.makedirs(f"{OUT}/vlm", exist_ok=True)
        tpl = CFG.get("vlm", {}).get("prompt") or open(os.path.join(os.path.dirname(__file__), "..", "templates", "vlm_prompt.txt"), encoding="utf-8").read()
        segs = CFG.get("vlm", {}).get("segments")
        if not segs:
            segs, a = [], 0.0
            for s in SHOTS:
                if s["start"] - a >= 40: segs.append([a, s["start"]]); a = s["start"]
            segs.append([a, DUR])
        for i, (a, b) in enumerate(segs):
            mp = f"{OUT}/vlm/seg{i + 1}.mp4"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", FILM, "-vf", "scale=1280:-2",
                            "-c:v", "libx264", "-crf", "20", "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", mp])
            pr = tpl.replace("{context}", CFG.get("vlm", {}).get("context", CFG.get("project", ""))).replace("{t0}", tc(a)).replace("{t1}", tc(b))
            fo = open(f"{OUT}/vlm/seg{i + 1}.out.txt", "w")
            VLM_JOBS.append((i + 1, a, b, subprocess.Popen(["manus-analyze-video", mp, pr], cwd=f"{OUT}/vlm", stdout=fo, stderr=subprocess.STDOUT), fo))
    else:
        check("视觉模型审看", "未验证", "缺少 manus-analyze-video")

# ---------------- 回收后台任务 ----------------
if "frames" in BG:
    frames = []
    for a0, meta, pp in BG["frames"]:
        pp.wait(); cur = {}
        for line in open(meta):
            if line.startswith("frame:"):
                if cur: frames.append(cur)
                cur = {"t": a0 + float(re.search(r"pts_time:([\d.]+)", line).group(1))}
            else:
                k, _, v = line.strip().partition("=")
                try: cur[k.split(".")[-1]] = float(v)
                except ValueError: pass
        if cur: frames.append(cur)
        os.remove(meta)
    per = collections.defaultdict(list)
    for f in frames: per[shot_of(f["t"])].append(f)
    rows = []
    for s in SHOTS or [{"id": "—"}]:
        fs = per.get(s["id"], [])
        if not fs: continue
        g = lambda k: np.array([f.get(k, np.nan) for f in fs])
        rows.append(dict(shot=s["id"], blur=round(float(np.nanmean(g("blur"))), 2), yavg=round(float(np.nanmean(g("YAVG"))), 1),
                         brng_pct=round(float(np.nanmean(g("BRNG"))) * 100, 3)))
    med_blur = float(np.median([r["blur"] for r in rows])) if rows else 0
    for r in rows:
        if r["brng_pct"] > 1.0:
            issue("P3", "合法电平", f"{r['shot']} 超广播合法电平像素 {r['brng_pct']:.2f}%", shot=r["shot"], fix="成片前加限幅或调整叠层亮度")
        if med_blur and r["blur"] > med_blur * 1.8:
            issue("P3", "清晰度", f"{r['shot']} 模糊度 {r['blur']:.2f}（全片中位 {med_blur:.2f}）明显偏糊", shot=r["shot"], fix="换高分辨率源或减少放大")
    # 光敏闪烁（简化版 Harding：1 秒窗内 >3 次大面积亮度反转）
    w0, h0 = 64, 36
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", FILM, "-an", "-vf", f"scale={w0}:{h0}:flags=area,format=rgb24", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    arr = np.frombuffer(raw, np.uint8).reshape(-1, h0, w0, 3).astype(np.float32) / 255
    lin = np.where(arr <= 0.04045, arr / 12.92, ((arr + 0.055) / 1.055) ** 2.4)
    Y = (0.2126 * lin[..., 0] + 0.7152 * lin[..., 1] + 0.0722 * lin[..., 2]) * 200
    cells = Y.reshape(len(Y), 4, h0 // 4, 4, w0 // 4).mean(axis=(2, 4))
    ev = []
    for i in range(1, len(cells)):
        d = cells[i] - cells[i - 1]; hit = (np.abs(d) >= 20) & (np.minimum(cells[i], cells[i - 1]) < 160)
        if hit.sum() >= 4: ev.append((i / FPS, int(np.sign(d[hit].mean()))))
    fl = [ev[k][0] for k in range(1, len(ev)) if ev[k][1] != ev[k - 1][1] and ev[k][0] - ev[k - 1][0] <= 0.5]
    maxwin = max([sum(1 for u in fl if t <= u < t + 1) for t in fl] or [0])
    if maxwin > 3:
        issue("P1", "光敏闪烁", f"1秒内大面积闪烁 {maxwin} 次（>3 次不合格）", t=fl[0], fix="降低闪白/频闪幅度或频率")
    DATA["frames"] = dict(shots=rows, flash_transitions=len(ev), flash_max_per_s=maxwin)
    check("逐帧画质与闪烁", "通过" if maxwin <= 3 else "不通过", f"{len(frames)} 帧采样（{FFPS}fps）；模糊度中位 {med_blur:.2f}；大面积亮度跃变 {len(ev)} 次，1秒窗最大闪数 {maxwin}")

if "loudness" in BG:
    BG["loudness"].wait(); BG["loud_f"].close()
    s = open(f"{OUT}/ebur128.log").read()
    summ = s[s.rfind("Summary:"):] if "Summary:" in s else ""
    gI = re.search(r"I:\s+(-?[\d.]+) LUFS", summ); gL = re.search(r"LRA:\s+(-?[\d.]+) LU", summ); gP = re.search(r"Peak:\s+(-?[\d.]+|-inf) dBFS", summ)
    if gI:
        I, LRA, TP = float(gI.group(1)), float(gL.group(1)) if gL else None, float(gP.group(1)) if gP and gP.group(1) != "-inf" else None
        tgt, tol, tpm = SPEC.get("lufs", -16.0), SPEC.get("lufs_tol", 1.0), SPEC.get("true_peak_max", -1.0)
        bad = 0
        if abs(I - tgt) > tol:
            bad += 1; issue("P2", "响度", f"整体响度 {I} LUFS，目标 {tgt}±{tol}", fix="固定增益+过采样限幅归一，避免 loudnorm 动态模式")
        if TP is not None and TP > tpm:
            bad += 1; issue("P2", "响度", f"真峰值 {TP} dBFS 高于 {tpm}", fix="192k 过采样 alimiter")
        st = [(float(m.group(1)), float(m.group(3))) for m in
              re.finditer(r"t:\s*([\d.]+)\s+TARGET:\S+\s+LUFS\s+M:\s*(-?[\d.]+|-inf)\s+S:\s*(-?[\d.]+|-inf)", s) if m.group(3) != "-inf"]
        spikes, inside = [], None
        for t, v in st:
            if v > I + 6 and t > 3:
                if inside is None: inside = [t, t, v]
                inside[1], inside[2] = t, max(inside[2], v)
            elif inside: spikes.append(inside); inside = None
        if inside: spikes.append(inside)
        for a, b, v in spikes:
            issue("P3", "响度突出", f"{tc(a - 3)}–{tc(b)} 短期响度峰 {v:.1f} LUFS（高出整体 {v - I:.1f}LU）", t=max(0, a - 3), fix="压低该段冲击音效/配乐")
        DATA["loudness"] = dict(I=I, LRA=LRA, TP=TP, spikes=spikes)
        check("响度", "通过" if bad == 0 else "不通过", f"I {I} LUFS / LRA {LRA} LU / 真峰 {TP} dBFS；短期突出 {len(spikes)} 段")
    else:
        check("响度", "未验证", "ebur128 无汇总输出")

def parse_subs(p):
    cues = []
    txt = open(p, encoding="utf-8-sig").read()
    if p.lower().endswith(".ass"):
        for m in re.finditer(r"^Dialogue:\s*[^,]*,(\d+):(\d+):([\d.]+),(\d+):(\d+):([\d.]+),[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,[^,]*,(.*)$", txt, re.M):
            g = m.groups()
            cues.append(dict(start=int(g[0]) * 3600 + int(g[1]) * 60 + float(g[2]), end=int(g[3]) * 3600 + int(g[4]) * 60 + float(g[5]),
                             text=re.sub(r"\{[^}]*\}", "", g[6]).replace("\\N", "")))
    else:
        for blk in re.split(r"\n\s*\n", txt.strip()):
            ls = [l for l in blk.splitlines() if l.strip()]
            for i, l in enumerate(ls):
                m = re.match(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)", l)
                if m:
                    g = list(map(int, m.groups()))
                    cues.append(dict(start=g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, end=g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000,
                                     text="".join(ls[i + 1:])))
                    break
    return sorted(cues, key=lambda c: c["start"])

def partial_ratio(needle, hay):
    n = len(needle)
    if n == 0 or not hay: return 0.0
    best = 0.0
    for i in range(0, max(1, len(hay) - n + 1)):
        r = difflib.SequenceMatcher(None, needle, hay[i:i + n + 2], autojunk=False).ratio()
        if r > best: best = r
    return best

if "asr" in BG:
    rc = 0 if BG["asr"] is None else BG["asr"].wait()
    if BG.get("asr_f"): BG["asr_f"].close()
    js = sorted(glob.glob(f"{OUT}/mix_mono16k_transcription_*.json"))
    if rc == 0 and js:
        J = json.load(open(js[-1])); words = J.get("words", [])
        chars, times = [], []
        for w in words:
            t = norm(w["text"])
            for k, c in enumerate(t):
                chars.append(c); times.append((w["start"] + (w["end"] - w["start"]) * k / len(t), w["start"] + (w["end"] - w["start"]) * (k + 1) / len(t)))
        full = "".join(chars); hits = 0
        for w in RULES.get("banned", []):
            if norm(w) in full: hits += 1; issue("P1", "禁用字样", f"旁白读出“{w}”")
        for rule in RULES.get("avoid", []):
            if norm(rule["word"]) in strip_allowed(full, rule.get("allow", [])):
                hits += 1; issue(rule.get("level", "P2"), "口径", f"旁白读出“{rule['word']}”（{rule.get('why', '')}）", fix=rule.get("fix", ""))
        for rule in RULES.get("required_spoken", []):
            cands = [rule["text"]] + rule.get("aliases", [])
            r = max(partial_ratio(norm(c), full) for c in cands); need = rule.get("min_ratio", 0.8)
            DATA.setdefault("required_spoken", {})[rule["text"]] = round(r, 2)
            if r < 0.6:
                hits += 1; issue(rule.get("level", "P1"), "必备口播", f"旁白未读出“{rule['text']}”（最佳匹配 {r:.2f}）", fix="补录该句")
            elif r < need:
                issue("P3", "必备口播", f"“{rule['text']}”转写匹配 {r:.2f}（<{need}），多为 ASR 把品牌名、外文词写成同音字，需听辨确认",
                      fix="听辨：确认读错再补录；确认无误把转写写法加入 aliases")
        sub_rows = []
        if CFG.get("subtitles") and os.path.exists(CFG["subtitles"]):
            cues = parse_subs(CFG["subtitles"])
            ref, owner = "", []
            for ci, c in enumerate(cues):
                t = norm(c["text"]); ref += t; owner += [ci] * len(t)
            sm = difflib.SequenceMatcher(None, ref, full, autojunk=False)
            mp = {}
            for a, b, size in sm.get_matching_blocks():
                for k in range(size): mp[a + k] = b + k
            vo_env = None; vpath = AU.get("stems", {}).get("vo")
            if vpath and os.path.exists(vpath):
                xv = load_wav(vpath); hop = 160
                vo_env = 20 * np.log10(np.sqrt((xv[:len(xv) // hop * hop].reshape(-1, hop) ** 2).mean(1)) + 1e-9)
            def refine(t0):
                # ASR 常把句间停顿并入下一句首字：从 t0 起找 ≥0.12s 静音之后的第一个发声点（10ms 分辨率）
                a0 = int(t0 * 100); quiet = 0
                for k in range(a0, min(len(vo_env), a0 + 200)):
                    if vo_env[k] < -45: quiet += 1
                    else:
                        if quiet >= 12: return k / 100
                        quiet = 0
                return t0
            pos = 0; prev_sp1 = None
            for ci, c in enumerate(cues):
                n = len(norm(c["text"])); idx = [mp[q] for q in range(pos, pos + n) if q in mp]; pos += n
                ratio = len(idx) / max(1, n)
                sp0 = times[idx[0]][0] if idx else None; sp1 = times[idx[-1]][1] if idx else None
                glued = sp0 is not None and prev_sp1 is not None and abs(sp0 - prev_sp1) < 0.06
                if glued and vo_env is not None: sp0 = refine(sp0); glued = False
                prev_sp1 = sp1
                row = dict(i=ci + 1, start=c["start"], end=c["end"], text=c["text"], match=round(ratio, 2),
                           speech_start=None if sp0 is None else round(sp0, 2), speech_end=None if sp1 is None else round(sp1, 2))
                sub_rows.append(row)
                if ratio < 0.7:
                    hits += 1; issue("P2", "字幕", f"第{ci + 1}条“{c['text'][:18]}”与读音匹配 {ratio:.0%}（可能错字、漏读或 ASR 同音误识，需听辨）", t=c["start"])
                elif sp0 is not None:
                    if c["start"] > sp0 + 0.3 and glued:
                        issue("P3", "字幕时序", f"第{ci + 1}条疑似晚于语音 {c['start'] - sp0:.2f}s（转写起点与上句粘连，未提供旁白分轨无法细化）", t=c["start"],
                              fix="提供 audio.stems.vo 后复检，或耳听确认")
                    elif c["start"] > sp0 + 0.3:
                        hits += 1; issue("P2", "字幕时序", f"第{ci + 1}条晚于语音 {c['start'] - sp0:.2f}s", t=c["start"], fix="字幕起点提前到发声前 0.1–0.2s")
                    elif sp0 - c["start"] > 1.0:
                        issue("P3", "字幕时序", f"第{ci + 1}条早于语音 {sp0 - c['start']:.2f}s", t=c["start"])
                    if sp1 is not None and sp1 > c["end"] + 0.4:
                        issue("P3", "字幕时序", f"第{ci + 1}条在语音结束前 {sp1 - c['end']:.2f}s 消失", t=c["end"])
        DATA["asr"] = dict(text=J.get("full_text", ""), subtitles=sub_rows)
        open(f"{OUT}/asr_fulltext.txt", "w").write(J.get("full_text", ""))
        check("转写对字幕与口径", "通过" if hits == 0 else "不通过", f"转写 {len(full)} 字；字幕 {len(sub_rows)} 条；问题 {hits} 项（匹配率低的先听辨，ASR 常把同音词写错）")
    else:
        check("转写对字幕与口径", "未验证", f"转写失败（返回码 {rc}），见 asr.log")

for i, a, b, pp, fo in VLM_JOBS:
    pp.wait(); fo.close()
VLM_OUT = []
for i, a, b, pp, fo in VLM_JOBS:
    md = sorted(glob.glob(f"{OUT}/vlm/video_seg{i}_analysis_*.md"))
    VLM_OUT.append((i, a, b, md[-1] if md else f"{OUT}/vlm/seg{i}.out.txt"))
if VLM_JOBS:
    check("视觉模型审看", "仅线索", f"{len(VLM_JOBS)} 段意见见 vlm/；须用 strip.py 原分辨率核实后才能列入问题清单")

# ---------------- 报告 ----------------
order = {"P1": 0, "P2": 1, "P3": 2}
ISSUES.sort(key=lambda z: (order[z["level"]], z["t"] if z["t"] is not None else 1e9))
cnt = collections.Counter(z["level"] for z in ISSUES)
verdict = "不通过（存在 P1）" if cnt["P1"] else ("有条件通过（无 P1，存在 P2）" if cnt["P2"] else "通过")
base_diff = None
if args.baseline and os.path.exists(args.baseline):
    B = json.load(open(args.baseline))
    key = lambda z: f"{z['item']}|{z['shot']}|{z['level']}"
    old, new = {key(z) for z in B.get("issues", [])}, {key(z) for z in ISSUES}
    base_diff = dict(resolved=sorted(old - new), added=sorted(new - old), kept=sorted(old & new))
L = [f"# {CFG.get('project', '')} {CFG.get('version', '')}｜成片一键全检报告", "",
     f"成片：`{FILM}`｜{W}x{H} {FPS:.2f}fps {tc(DUR)}（{DUR:.2f}s）｜检测于 {time.strftime('%Y-%m-%d %H:%M')}｜耗时 {time.time() - T0:.0f}s", "",
     f"**结论：{verdict}**｜P1 {cnt['P1']} 项、P2 {cnt['P2']} 项、P3 {cnt['P3']} 项", "",
     "## 一、检测项", "", "| 检测项 | 状态 | 关键数据 |", "|---|---|---|"]
L += [f"| {k} | {v['status']} | {v['summary']} |" for k, v in CHECKS.items()]
L += ["", "## 二、问题清单（按优先级）", "", "| 编号 | 级别 | 时间码 | 镜头 | 类别 | 问题 | 建议 |", "|---|---|---|---|---|---|---|"]
L += [f"| {i + 1} | {z['level']} | {tc(z['t'])} | {z['shot']} | {z['item']} | {z['detail']} | {z['fix']} |" for i, z in enumerate(ISSUES)]
if not ISSUES: L.append("| — | — | — | — | — | 无 | — |")
if base_diff:
    L += ["", "## 三、与上一版对比", "", f"已解决 {len(base_diff['resolved'])} 项：{'；'.join(base_diff['resolved']) or '无'}", "",
          f"新出现 {len(base_diff['added'])} 项：{'；'.join(base_diff['added']) or '无'}", "", f"仍存在 {len(base_diff['kept'])} 项：{'；'.join(base_diff['kept']) or '无'}"]
L += ["", "## 四、机器检测覆盖不到、必须人工看的项", "",
      "以下项目没有可靠的自动判据，必须在大屏外放看完整片，并对疑点用 `strip.py` 抽原分辨率连续帧核实：手部与肢体畸形、无对白片中人物开口、第三方商标与品牌露出、产品形态与物理运动、画面内实景文字是否乱码、情绪与节奏、开场带入与片尾收束是否成立、配乐跳接的听感。"]
if VLM_OUT:
    L += ["", "## 五、视觉模型意见（线索，未经核实不得列为问题）", ""] + [f"第{i}段 {tc(a)}–{tc(b)}：`{p}`" for i, a, b, p in VLM_OUT]
open(f"{OUT}/qc_report.md", "w").write("\n".join(L) + "\n")
json.dump(dict(project=CFG.get("project"), version=CFG.get("version"), film=FILM, verdict=verdict, counts=dict(cnt), checks=CHECKS,
               issues=ISSUES, data=DATA, baseline=base_diff), open(f"{OUT}/qc.json", "w"), ensure_ascii=False, indent=1, default=float)
log(f"完成：{verdict}｜报告 {OUT}/qc_report.md")
sys.exit(1 if cnt["P1"] else 0)
