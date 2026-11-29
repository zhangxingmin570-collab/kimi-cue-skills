#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""审片反馈表（Excel）：逐镜截图 + 下拉选项，让客户一次性收齐意见，避免多轮追问。

用法：python3 review_sheet.py project.json --out 审片反馈表.xlsx
读取 project.json：project、version、film、shots[{id,start,dur,desc,vo,focus}]，以及可选 review：
  "review": {"subtitle": "…", "focus": [["0:00–0:06", "看什么"], …], "dims": [["维度", "当前做法"], …],
             "reminder": "发布提醒……", "next_version": "v2.2"}
"""
import argparse, json, os, subprocess, tempfile
from openpyxl import Workbook
from openpyxl.drawing.image import Image as XImage
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

ap = argparse.ArgumentParser(); ap.add_argument("config"); ap.add_argument("--out", required=True)
ap.add_argument("--brand", default="5B3FD1", help="主色（十六进制，不带#）")
a = ap.parse_args()
CFG = json.load(open(a.config, encoding="utf-8")); RV = CFG.get("review", {})
FILM, SH = CFG["film"], CFG["shots"]
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", FILM], capture_output=True, text=True).stdout)
def tc(x):
    m, s = divmod(x, 60); return f"{int(m)}:{s:04.1f}"
PRI, INPUT, GREY, F = a.brand, "FFFDE7", "666666", "PingFang SC"
thin = Side(style="thin", color="D1D1D1"); hb = Side(style="medium", color=PRI)
def block(ws, r0, r1, c0, c1):
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            ws.cell(r, c).border = Border(left=thin if c == c0 else None, right=thin if c == c1 else None, top=thin, bottom=hb if r == r0 else thin)
def header(ws, r, cols, c0=2):
    for i, h in enumerate(cols):
        c = ws.cell(r, c0 + i, h); c.font = Font(name=F, size=10, bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", start_color=PRI); c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[r].height = 30
def title(ws, text, sub):
    ws.sheet_view.showGridLines = False; ws.column_dimensions["A"].width = 3
    ws["B2"] = text; ws["B2"].font = Font(name=F, size=18, bold=True, color=PRI); ws.row_dimensions[2].height = 35
    ws["B3"] = sub; ws["B3"].font = Font(name=F, size=10, italic=True, color=GREY)
nv = RV.get("next_version", "下一版")
wb = Workbook(); ws = wb.active; ws.title = "审片说明"
title(ws, f"{CFG.get('project', '')} {CFG.get('version', '')}｜审片反馈表", RV.get("subtitle", f"成片：{os.path.basename(FILM)}｜{tc(dur)}"))
ws.column_dimensions["B"].width = 24; ws.column_dimensions["C"].width = 84
r = 5; ws.cell(r, 2, "怎么用").font = Font(name=F, size=13, bold=True, color=PRI); r += 1
for x, y in [("第一步", "边看片边在「逐镜审片」里填：是否通过、修改类型、你的意见、优先级（黄色格子可编辑，前三项有下拉）。"),
             ("第二步", "看完整片后，在「整体意见」里对节奏、口径、配乐等全局维度打个判断。"),
             ("第三步", f"把这张表发回，我会一次性汇总、排期，一轮改完出 {nv}，不再分批追问。"),
             ("优先级", "P1 必须改（不改不能发）｜P2 建议改｜P3 可选，时间允许再改。")]:
    ws.cell(r, 2, x).font = Font(name=F, size=11, bold=True); c = ws.cell(r, 3, y); c.font = Font(name=F, size=11)
    c.alignment = Alignment(wrap_text=True, vertical="center"); ws.row_dimensions[r].height = 34 if len(y) > 48 else 22; r += 1
if RV.get("focus"):
    r += 1; ws.cell(r, 2, f"建议重点看的 {len(RV['focus'])} 处").font = Font(name=F, size=13, bold=True, color=PRI); r += 1
    header(ws, r, ["时间码", "看什么"]); r0 = r; r += 1
    for x, y in RV["focus"]:
        ws.cell(r, 2, x).font = Font(name=F, size=11); ws.cell(r, 2).alignment = Alignment(horizontal="center", vertical="center")
        c = ws.cell(r, 3, y); c.font = Font(name=F, size=11); c.alignment = Alignment(wrap_text=True, vertical="center", indent=1)
        ws.row_dimensions[r].height = 22; r += 1
    block(ws, r0, r - 1, 2, 3)
r += 1; ws.cell(r, 2, "目录").font = Font(name=F, size=13, bold=True, color=PRI); r += 1
for nm in ["逐镜审片", "整体意见"]:
    c = ws.cell(r, 2, nm); c.hyperlink = f"#'{nm}'!A1"; c.font = Font(name=F, size=11, color=PRI, underline="single"); r += 1
if RV.get("reminder"):
    r += 1; c = ws.cell(r, 2, RV["reminder"]); c.font = Font(name=F, size=10, italic=True, color=GREY)
    ws.merge_cells(start_row=r, start_column=2, end_row=r, end_column=3); c.alignment = Alignment(wrap_text=True, vertical="center"); ws.row_dimensions[r].height = 32
ws = wb.create_sheet("逐镜审片")
title(ws, f"逐镜审片（{len(SH)} 镜）", "截图取自各镜头 62% 处；入点为该镜在成片中的起始时间；黄色列由你填写")
cols = ["序号", "镜号", "入点", "时长(秒)", "画面截图", "画面内容", "旁白", "建议重点看", "是否通过", "修改类型", "你的意见", "优先级"]
for i, w in enumerate([6, 8, 9, 9, 31, 34, 34, 26, 11, 13, 40, 10]): ws.column_dimensions[get_column_letter(2 + i)].width = w
header(ws, 5, cols); r = 6
tmp = tempfile.mkdtemp()
for i, s in enumerate(SH):
    st = s["start"]; en = SH[i + 1]["start"] if i + 1 < len(SH) else dur
    png = f"{tmp}/{i}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{st + (en - st) * 0.62:.2f}", "-i", FILM, "-frames:v", "1", "-vf", "scale=213:120", png])
    vals = [i + 1, s["id"], tc(st), round(en - st, 1), None, s.get("desc", ""), s.get("vo", ""), s.get("focus", ""), None, None, None, None]
    for j, v in enumerate(vals):
        c = ws.cell(r, 2 + j, v); c.font = Font(name=F, size=10); ctr = j in (0, 1, 2, 3, 8, 9, 11)
        c.alignment = Alignment(horizontal="center" if ctr else "left", vertical="center", wrap_text=True, indent=0 if ctr else 1)
        if j == 3: c.number_format = "0.0"; c.alignment = Alignment(horizontal="right", vertical="center")
        if j >= 8: c.fill = PatternFill("solid", start_color=INPUT)
    if os.path.exists(png):
        img = XImage(png); img.anchor = f"F{r}"; ws.add_image(img)
    ws.row_dimensions[r].height = 94; r += 1
last = r - 1; block(ws, 5, last, 2, 13)
for f1, col in (('"通过,需修改,待讨论"', "J"), ('"画面,旁白,字幕,图形,音乐音效,节奏,文案口径,其他"', "K"), ('"P1 必须改,P2 建议改,P3 可选"', "M")):
    dv = DataValidation(type="list", formula1=f1, allow_blank=True); ws.add_data_validation(dv); dv.add(f"{col}6:{col}{last}")
ws.freeze_panes = "D6"; r += 1
ws.cell(r, 2, "统计").font = Font(name=F, size=11, bold=True, color=PRI)
for j, (lab, f) in enumerate([("通过", f'=COUNTIF(J6:J{last},"通过")'), ("需修改", f'=COUNTIF(J6:J{last},"需修改")'),
                               ("待讨论", f'=COUNTIF(J6:J{last},"待讨论")'), ("P1", f'=COUNTIF(M6:M{last},"P1*")')]):
    ws.cell(r, 3 + j * 2, lab).font = Font(name=F, size=10, color=GREY)
    c = ws.cell(r, 4 + j * 2, f); c.number_format = "0"; c.font = Font(name=F, size=11, bold=True)
ws = wb.create_sheet("整体意见")
title(ws, "整体意见", "对全片的全局维度打判断；有具体修改方向请写在“你的意见”")
for i, w in enumerate([16, 58, 12, 46, 12]): ws.column_dimensions[get_column_letter(2 + i)].width = w
header(ws, 5, ["维度", "当前做法", "你的判断", "你的意见", "优先级"]); r = 6
dims = RV.get("dims") or [["时长与用途", ""], ["开场带入", ""], ["叙事主线", ""], ["品牌口径", ""], ["旁白", ""], ["配乐与音效", ""],
                          ["人物形象", ""], ["字幕与图形", ""], ["片尾行动号召", ""], ["封面", ""]]
for x, y in dims:
    for j, v in enumerate([x, y, None, None, None]):
        c = ws.cell(r, 2 + j, v); c.font = Font(name=F, size=10, bold=(j == 0)); ctr = j in (0, 2, 4)
        c.alignment = Alignment(horizontal="center" if ctr else "left", vertical="center", wrap_text=True, indent=0 if ctr else 1)
        if j >= 2: c.fill = PatternFill("solid", start_color=INPUT)
    ws.row_dimensions[r].height = 40; r += 1
block(ws, 5, r - 1, 2, 6)
for f1, col in (('"满意,需调整,待讨论"', "D"), ('"P1 必须改,P2 建议改,P3 可选"', "F")):
    dv = DataValidation(type="list", formula1=f1, allow_blank=True); ws.add_data_validation(dv); dv.add(f"{col}6:{col}{r - 1}")
r += 1; ws.cell(r, 2, "其他想法").font = Font(name=F, size=11, bold=True, color=PRI); r += 1
ws.merge_cells(start_row=r, start_column=2, end_row=r + 3, end_column=6)
ws.cell(r, 2).fill = PatternFill("solid", start_color=INPUT); ws.cell(r, 2).alignment = Alignment(wrap_text=True, vertical="top")
for s in wb.worksheets:
    s.page_setup.orientation = "landscape"; s.page_setup.fitToWidth = 1; s.sheet_properties.pageSetUpPr.fitToPage = True; s.page_setup.fitToHeight = 0
wb.save(a.out); print("saved", a.out, len(SH), "shots")
