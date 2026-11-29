#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""整条旁白逐句切分。

做法：配音一次整条录（同一音色、同一风格，句间留 1.5–2s 长停顿，音色最稳），再切成逐句文件。
1) 词级转写（manus-speech-to-text -g word）→ 与脚本逐字对齐，得到每句大致起止；
2) 在相邻两句之间的区间里找“最长静音段”，在其中点下刀（不要用“发声起点细化”，会切掉句首轻辅音）；
3) 每句首尾保留 50ms / 120ms 余量，10–20ms 淡入淡出防咔嗒。

用法：
  python3 vo_split.py 整条旁白.wav lines.json --prefix vo5_ --outdir audio/
lines.json：[{"id": "S01", "text": "演员的时间，有边界……"}, ...]（顺序须与录音一致）
输出：<outdir>/<prefix><id>.wav 与 <outdir>/<prefix>cuts.json（id/text/start/end/dur/match）
match < 0.8 的句子需人工听辨（读错、漏读或转写同音误识）。
"""
import argparse, difflib, glob, json, os, re, subprocess, sys
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument("wav"); ap.add_argument("lines")
ap.add_argument("--prefix", default="vo_"); ap.add_argument("--outdir")
ap.add_argument("--pad0", type=float, default=0.05); ap.add_argument("--pad1", type=float, default=0.12)
ap.add_argument("--silence_db", type=float, default=-48)
a = ap.parse_args()
OUT = a.outdir or os.path.dirname(os.path.abspath(a.wav)); os.makedirs(OUT, exist_ok=True)
LINES = json.load(open(a.lines, encoding="utf-8"))
norm = lambda s: re.sub(r"[\W_]+", "", s).lower()
base = os.path.splitext(os.path.basename(a.wav))[0]
js = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(a.wav)), base + "_transcription_*.json")))
if not js:
    subprocess.run(["manus-speech-to-text", a.wav, "-g", "word"], cwd=os.path.dirname(os.path.abspath(a.wav)), check=True)
    js = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(a.wav)), base + "_transcription_*.json")))
J = json.load(open(js[-1]))
chars, times = [], []
for w in J["words"]:
    t = norm(w["text"])
    for k, c in enumerate(t):
        chars.append(c); times.append((w["start"] + (w["end"] - w["start"]) * k / len(t), w["start"] + (w["end"] - w["start"]) * (k + 1) / len(t)))
ref = "".join(norm(l["text"]) for l in LINES)
sm = difflib.SequenceMatcher(None, ref, "".join(chars), autojunk=False)
mp = {}
for x, y, n in sm.get_matching_blocks():
    for k in range(n): mp[x + k] = y + k
spans, p = [], 0
for l in LINES:
    n = len(norm(l["text"])); idx = [mp[q] for q in range(p, p + n) if q in mp]; p += n
    spans.append((times[idx[0]][0] if idx else None, times[idx[-1]][1] if idx else None, len(idx) / max(1, n)))
SR = 48000
x = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", a.wav, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                                 capture_output=True, check=True).stdout, np.float32)
hop = SR // 100
env = 20 * np.log10(np.sqrt((x[:len(x) // hop * hop].reshape(-1, hop) ** 2).mean(1)) + 1e-9)
TOT = len(x) / SR
def longest_silence(t0, t1):
    i0, i1 = max(0, int(t0 * 100)), min(len(env), int(t1 * 100))
    best, cur, bs = (None, 0), 0, None
    for i in range(i0, i1):
        if env[i] < a.silence_db:
            if cur == 0: bs = i
            cur += 1
            if cur > best[1]: best = (bs, cur)
        else:
            cur = 0
    if best[0] is None: return None
    return best[0] / 100, (best[0] + best[1]) / 100
for i, s in enumerate(spans):
    if s[0] is None: sys.exit(f"第{i + 1}句“{LINES[i]['text'][:12]}”在转写中找不到，先听辨录音是否漏读")
cuts = []
bounds = [0.0]
for i in range(len(spans) - 1):
    sil = longest_silence(spans[i][1] - 0.15, spans[i + 1][0] + 0.15)
    bounds.append((sil[0] + sil[1]) / 2 if sil else (spans[i][1] + spans[i + 1][0]) / 2)
bounds.append(TOT)
for i, l in enumerate(LINES):
    lo, hi = bounds[i], bounds[i + 1]
    seg = env[int(lo * 100):int(hi * 100)]
    act = np.where(seg > a.silence_db + 6)[0]
    st = lo + (act[0] / 100 if len(act) else 0); en = lo + ((act[-1] + 1) / 100 if len(act) else (hi - lo))
    s0 = max(lo, st - a.pad0); e0 = min(hi, en + a.pad1)
    f = os.path.join(OUT, f"{a.prefix}{l['id']}.wav")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{s0:.3f}", "-t", f"{e0 - s0:.3f}", "-i", a.wav, "-af",
                    "afade=t=in:d=0.01,areverse,afade=t=in:d=0.02,areverse", "-ar", "48000", "-ac", "1", f], check=True)
    cuts.append(dict(id=l["id"], text=l["text"], start=round(s0, 3), end=round(e0, 3), dur=round(e0 - s0, 3), match=round(spans[i][2], 2), file=f))
    flag = "  ← 需听辨" if spans[i][2] < 0.8 else ""
    print(f"{l['id']:6s} {s0:7.2f}–{e0:7.2f} {e0 - s0:5.2f}s 匹配{spans[i][2]:.0%} {l['text'][:20]}{flag}")
json.dump(cuts, open(os.path.join(OUT, f"{a.prefix}cuts.json"), "w"), ensure_ascii=False, indent=1)
print("转写全文：", J.get("full_text", "")[:400])
