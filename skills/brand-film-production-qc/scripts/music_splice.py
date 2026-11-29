#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配乐剪辑：让一条 AI 配乐对齐成片节点（段落起点卡画面锚点），并无缝拼接。

子命令
  analyze  配乐.mp3                                   → 节拍网格、段落起点（响度台阶）、逐秒电平
  search   配乐.mp3 plan.json                         → 每个跳点按“同拍相位 + 和声/音色/响度相似度 + 锚点误差”给前 6 名候选
  render   配乐.mp3 music.json --out music_edit.wav  → numpy 采样级拼接（等功率交叉淡化），输出与成片等长的配乐

plan.json（search）：
  {"film_start": 5.48,                        # 配乐第 0 秒放在成片哪里（常设为让首拍落在第一个切点）
   "jumps": [{"exit_range": [28, 57.5], "beats": [16, -8], "anchor_film": 63.3, "anchor_src": 61.6}, ...]}
  每个跳点：从 exit_range 内某拍跳 beats 拍；anchor_*：跳之后要求源时间 anchor_src 落在成片 anchor_film。
music.json（render）：{"F0": 5.48, "MUSIC": [[src_in, src_out], ...], "XF": 0.10, "total": 161.5, "tail_fade": 2.5}

教训：
- 不要用 ffmpeg asplit+atrim 重复取同一源段（实测丢 6.57s），一律用 render 子命令。
- 结尾必须用原曲自然收尾段，并让片尾联系方式停留 ≥5s；尾部若有人声样尾音，截掉后再淡出。
- 跳点前后 1.2s 和声余弦距离越小越好；跳完后用 fullcheck 的“配乐接缝”项与耳听双重验收。
"""
import json, sys
import numpy as np
import librosa, soundfile as sf

def load(p, sr=22050):
    y, _ = librosa.load(p, sr=sr, mono=True); return y

def feats(y, sr=22050, hop=512):
    _, beats = librosa.beat.beat_track(y=y, sr=sr, hop_length=hop)
    bt = librosa.frames_to_time(beats, sr=sr, hop_length=hop)
    C = librosa.util.normalize(librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop), axis=0)
    M = librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)
    R = 20 * np.log10(librosa.feature.rms(y=y, hop_length=hop)[0] + 1e-6)
    return bt, C, M, R

cmd = sys.argv[1] if len(sys.argv) > 1 else ""
if cmd == "analyze":
    y = load(sys.argv[2]); sr = 22050; bt, C, M, R = feats(y)
    tempo = 60 / np.median(np.diff(bt)) if len(bt) > 2 else 0
    print(f"时长 {len(y) / sr:.2f}s｜约 {tempo:.1f} BPM｜首拍 {bt[0]:.3f}s｜拍数 {len(bt)}")
    sec = [round(float(np.mean(R[int(k * sr / 512):int((k + 1) * sr / 512)])), 1) for k in range(int(len(y) / sr))]
    sm = np.convolve(sec, np.ones(3) / 3, "same")
    steps = [k for k in range(2, len(sm) - 2) if sm[k + 1] - sm[k - 1] > 4]
    print("逐秒电平(dB):", sec)
    print("疑似段落起点(响度台阶，秒):", steps)
    print("拍点(前 40):", [round(float(b), 2) for b in bt[:40]])
elif cmd == "search":
    y = load(sys.argv[2]); sr = 22050; hop = 512; bt, C, M, R = feats(y)
    plan = json.load(open(sys.argv[3]))
    fr = lambda t: int(round(t * sr / hop))
    def cosd(X, a0, a1, b0, b1):
        u = X[:, fr(a0):fr(a1)].mean(1); v = X[:, fr(b0):fr(b1)].mean(1)
        return 1 - float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))
    def score(a, b, w=1.2):
        s = 0; Mp = M - M.min()
        for x0, x1 in ((0, w), (-w, 0)):
            s += cosd(C, a + x0, a + x1, b + x0, b + x1) + 0.5 * cosd(Mp, a + x0, a + x1, b + x0, b + x1)
        return s + 0.04 * abs(R[fr(a):fr(a + 0.8)].mean() - R[fr(b):fr(b + 0.8)].mean())
    cur_src, cur_film, segs = 0.0, plan["film_start"], []
    for k, j in enumerate(plan["jumps"]):
        cands = []
        for i, a in enumerate(bt):
            if not (j["exit_range"][0] <= a <= j["exit_range"][1]) or a <= cur_src + 1.0: continue
            for n in j["beats"]:
                if not (0 <= i + n < len(bt)): continue
                b = bt[i + n]
                if b < 1.4: continue
                film_a = cur_film + (a - cur_src)
                sc = score(a, b)
                err = None
                if "anchor_src" in j and b <= j["anchor_src"]:
                    err = film_a + (j["anchor_src"] - b) - j["anchor_film"]; sc += 0.25 * abs(err)
                elif "anchor_src" in j:
                    sc += 5
                cands.append((sc, a, b, n, film_a, err))
        cands.sort(key=lambda z: z[0])
        print(f"跳点{k + 1} 前6名 (得分, 出点, 入点, 拍数, 成片时间, 锚点误差):")
        for c in cands[:6]:
            print("   ", tuple(round(float(v), 3) if v is not None else None for v in c))
        if not cands: sys.exit(f"跳点{k + 1} 无候选，放宽 exit_range 或 beats")
        _, a, b, n, film_a, _ = cands[0]
        segs.append([round(cur_src, 3), round(float(a), 3)]); cur_film, cur_src = film_a, float(b)
    segs.append([round(cur_src, 3), round(len(y) / sr, 3)])
    print(json.dumps({"F0": plan["film_start"], "MUSIC": segs, "XF": 0.10}, ensure_ascii=False))
elif cmd == "render":
    src = sys.argv[2]; cfg = json.load(open(sys.argv[3]))
    out = sys.argv[sys.argv.index("--out") + 1] if "--out" in sys.argv else "music_edit.wav"
    y, sr = librosa.load(src, sr=48000, mono=False)
    y = np.atleast_2d(y)
    xf = int(cfg.get("XF", 0.10) * sr)
    pieces = [y[:, int(a * sr):int(b * sr)] for a, b in cfg["MUSIC"]]
    acc = pieces[0]
    for p in pieces[1:]:
        t = np.linspace(0, np.pi / 2, xf)
        fo, fi = np.cos(t), np.sin(t)          # 等功率
        acc = np.concatenate([acc[:, :-xf], acc[:, -xf:] * fo + p[:, :xf] * fi, p[:, xf:]], axis=1)
    lead = np.zeros((acc.shape[0], int(max(0, cfg["F0"]) * sr)), np.float32)
    acc = np.concatenate([lead, acc], axis=1) if cfg["F0"] >= 0 else acc[:, int(-cfg["F0"] * sr):]
    if cfg.get("total"):
        n = int(cfg["total"] * sr)
        acc = acc[:, :n] if acc.shape[1] >= n else np.pad(acc, ((0, 0), (0, n - acc.shape[1])))
        tf = int(cfg.get("tail_fade", 2.5) * sr)
        acc[:, -tf:] *= np.linspace(1, 0, tf) ** 2
    sf.write(out, acc.T, sr, subtype="PCM_24")
    # 成片时间轴上的接点
    t, spl = cfg["F0"], []
    for a, b in cfg["MUSIC"][:-1]:
        t += b - a; spl.append(round(t - cfg.get("XF", 0.10) / 2, 3))
    print(json.dumps({"out": out, "dur": round(acc.shape[1] / sr, 3), "splices_film": spl}, ensure_ascii=False))
else:
    print(__doc__)
