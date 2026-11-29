#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成调用台账：每次调用图像 / 视频 / 配音 / 配乐生成工具后，立刻把提示词与参数逐字落盘。
原因：会话历史会被压缩，事后无法从历史或文件元数据中找回原始提示词（大红大紫 v2.1 前即如此）。

用法：
  python3 gen_log.py add  台账.jsonl --kind video --shot S11 --model seedance-2-5 --out clips/S11v4.mp4 \
        --refs key/K11v3p_169.png,chars/C1_actress_169.png --params '{"duration":6,"aspect":"16:9"}' --prompt-file /tmp/p.txt
  python3 gen_log.py add  台账.jsonl --kind speech --shot ALL --model Algieba --out audio/vo.wav --prompt "……"
  python3 gen_log.py pick 台账.jsonl --out clips/S11v4.mp4 --note "分身脸中位0.52，选用"     # 标记最终采用版
  python3 gen_log.py md   台账.jsonl > 生成提示词台账.md                                     # 导出交接文档附录
"""
import argparse, json, os, time

ap = argparse.ArgumentParser()
ap.add_argument("cmd", choices=["add", "pick", "md"]); ap.add_argument("ledger")
ap.add_argument("--kind"); ap.add_argument("--shot"); ap.add_argument("--model"); ap.add_argument("--out")
ap.add_argument("--refs", default=""); ap.add_argument("--params", default="{}")
ap.add_argument("--prompt"); ap.add_argument("--prompt-file"); ap.add_argument("--note", default="")
a = ap.parse_args()
if a.cmd == "add":
    prompt = a.prompt if a.prompt is not None else open(a.prompt_file, encoding="utf-8").read()
    rec = dict(ts=time.strftime("%Y-%m-%d %H:%M:%S"), kind=a.kind, shot=a.shot, model=a.model, out=a.out,
               refs=[r for r in a.refs.split(",") if r], params=json.loads(a.params), prompt=prompt, picked=False, note=a.note)
    with open(a.ledger, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("logged", a.shot, a.out)
elif a.cmd == "pick":
    rows = [json.loads(l) for l in open(a.ledger, encoding="utf-8") if l.strip()]
    for r in rows:
        if r["out"] == a.out:
            r["picked"] = True; r["note"] = a.note or r.get("note", "")
    with open(a.ledger, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    print("picked", a.out)
else:
    rows = [json.loads(l) for l in open(a.ledger, encoding="utf-8") if l.strip()]
    print("# 生成提示词台账\n\n共 %d 次调用，采用 %d 条。\n" % (len(rows), sum(r["picked"] for r in rows)))
    for r in sorted(rows, key=lambda z: (z["shot"] or "", z["ts"])):
        print(f"## {r['shot']}｜{r['kind']}｜{r['model']}｜{'采用' if r['picked'] else '未采用'}\n")
        print(f"时间 {r['ts']}｜输出 `{r['out']}`｜参考图 {', '.join(r['refs']) or '无'}｜参数 `{json.dumps(r['params'], ensure_ascii=False)}`\n")
        if r.get("note"): print(f"备注：{r['note']}\n")
        print("```text\n" + r["prompt"].strip() + "\n```\n")
