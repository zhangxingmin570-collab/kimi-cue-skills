#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""疑点核实：按时间码抽原分辨率连续帧，可裁切放大，拼成条带图。
视觉模型说“手部畸形 / 人物开口 / 有商标”时，必须先用它看原分辨率连续帧再下结论。

用法：
  python3 strip.py 成片.mp4 52.3 --n 6 --step 0.12 --crop 900,400,500,400 --scale 2 --out /tmp/s09_hand.jpg
  python3 strip.py 成片.mp4 52.3,64.1,88.8 --out /tmp/sheet.jpg            # 多个时间点各一帧（全画面）
参数：
  times   单个时间（配合 --n/--step 出连续帧）或逗号分隔多个时间
  --crop  x,y,w,h（原分辨率像素坐标）；--scale 放大倍数；--cols 每行张数
"""
import argparse, os, subprocess, tempfile
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("film"); ap.add_argument("times")
ap.add_argument("--n", type=int, default=6); ap.add_argument("--step", type=float, default=0.125)
ap.add_argument("--crop"); ap.add_argument("--scale", type=float, default=1.0)
ap.add_argument("--cols", type=int, default=3); ap.add_argument("--width", type=int, default=0, help="每格最大宽度，0=不缩")
ap.add_argument("--out", default="/tmp/strip.jpg")
a = ap.parse_args()
ts = [float(x) for x in a.times.split(",")]
if len(ts) == 1 and a.n > 1:
    ts = [round(ts[0] + i * a.step, 3) for i in range(a.n)]
fp = next((p for p in ["/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"]
           if os.path.exists(p)), None)
fnt = ImageFont.truetype(fp, 26) if fp else ImageFont.load_default()
tiles = []
with tempfile.TemporaryDirectory() as d:
    for i, t in enumerate(ts):
        p = f"{d}/{i}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", a.film, "-frames:v", "1", p], check=True)
        im = Image.open(p).convert("RGB")
        if a.crop:
            x, y, w, h = map(int, a.crop.split(","))
            im = im.crop((x, y, x + w, y + h))
        if a.scale != 1:
            im = im.resize((int(im.width * a.scale), int(im.height * a.scale)), Image.LANCZOS)
        if a.width and im.width > a.width:
            im = im.resize((a.width, int(im.height * a.width / im.width)), Image.LANCZOS)
        dr = ImageDraw.Draw(im)
        m, s = divmod(t, 60)
        lab = f"{int(m)}:{s:05.2f}"
        dr.rectangle((0, 0, 150, 38), fill=(0, 0, 0)); dr.text((8, 4), lab, fill=(255, 255, 255), font=fnt)
        tiles.append(im)
cols = min(a.cols, len(tiles)); rows = (len(tiles) + cols - 1) // cols
tw, th = max(t.width for t in tiles), max(t.height for t in tiles)
sheet = Image.new("RGB", (cols * tw + (cols - 1) * 6, rows * th + (rows - 1) * 6), "white")
for i, t in enumerate(tiles):
    sheet.paste(t, ((i % cols) * (tw + 6), (i // cols) * (th + 6)))
sheet.save(a.out, quality=90)
print(a.out, sheet.size)
