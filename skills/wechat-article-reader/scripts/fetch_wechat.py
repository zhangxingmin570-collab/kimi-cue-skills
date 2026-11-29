#!/usr/bin/env python3
"""Fetch a WeChat Official Account article (mp.weixin.qq.com) as Markdown.

Usage: fetch_wechat.py <url> [-o out.md] [--retries N]
Exit codes: 0 ok, 2 blocked by captcha/verification, 3 deleted/unavailable, 1 other error.
"""
import argparse, datetime, html, re, sys, time, urllib.error, urllib.request
from urllib.parse import urlparse

UAS = [
    # iPhone WeChat (verified working 2026-11)
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.47(0x18002f2c) NetType/WIFI Language/zh_CN",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148 MicroMessenger/8.0.53(0x18003531) NetType/WIFI Language/zh_CN",
    # Mac / Windows WeChat desktop
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) MicroMessenger/6.8.0(0x16080000) MacWechat/3.8.9(0x13080910) XWEB/1227 Flue",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Safari/537.36 NetType/WIFI MicroMessenger/7.0.20.1781(0x6700143B) WindowsWechat(0x63090c11) XWEB/11275 Flue",
]
BLOCK_MARKS = ["环境异常", "wappoc_appmsgcaptcha", "完成验证后即可继续访问"]
GONE_MARKS = ["该内容已被发布者删除", "此内容因违规无法查看", "内容已被删除", "该公众号已迁移", "此内容被投诉且经审核涉嫌侵权"]


class WeChatRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parsed = urlparse(newurl)
        if parsed.scheme not in ("http", "https") or parsed.hostname != "mp.weixin.qq.com":
            raise urllib.error.HTTPError(newurl, code, "Cross-host redirect blocked", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def get(url, ua):
    req = urllib.request.Request(url, headers={
        "User-Agent": ua,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "zh-CN,zh;q=0.9",
        "Referer": "https://mp.weixin.qq.com/",
    })
    opener = urllib.request.build_opener(WeChatRedirectHandler())
    with opener.open(req, timeout=30) as r:
        return r.geturl(), r.read().decode("utf-8", "replace")


def pick(pattern, s, flags=0):
    m = re.search(pattern, s, flags)
    return html.unescape(m.group(1)).strip() if m else ""


def extract(s):
    meta = {
        "title": pick(r'property="og:title"\s+content="([^"]*)"', s) or pick(r"var msg_title = '([^']*)'", s),
        "account": pick(r'id="js_name"[^>]*>\s*([^<]+?)\s*<', s) or pick(r'var nickname\s*=\s*htmlDecode\("([^"]*)"\)', s),
        "author": pick(r'name="author"\s+content="([^"]*)"', s),
        "desc": pick(r'property="og:description"\s+content="([^"]*)"', s),
        "time": pick(r"createTime\s*=\s*'([^']+)'", s),
    }
    if not meta["time"]:
        ct = pick(r'var ct\s*=\s*"(\d+)"', s)
        if ct:
            meta["time"] = datetime.datetime.fromtimestamp(int(ct)).strftime("%Y-%m-%d %H:%M")
    i = s.find('id="js_content"')
    if i < 0:
        return meta, "", []
    body = s[s.rfind("<", 0, i):]
    for end in ['id="js_pc_qr_code"', 'class="rich_media_tool', 'id="js_tags"', "<script"]:
        j = body.find(end)
        if j > 0:
            body = body[:j]
            break
    imgs = list(dict.fromkeys(re.findall(r'data-src="(https?://mmbiz[^"]+)"', body)))
    body = re.sub(r"<(script|style)[\s\S]*?</\1>", "", body)
    body = re.sub(r'<img[^>]*data-src="([^"]+)"[^>]*>', r"\n[图片](\1)\n", body)
    body = re.sub(r"<br\s*/?>|</p>|</section>|</h\d>|</li>", "\n", body)
    text = html.unescape(re.sub(r"<[^>]+>", "", body))
    text = re.sub(r"^[^\n]*?>", "", text, count=1)  # leftover of the js_content tag
    text = "\n".join(l.strip() for l in text.splitlines())
    text = re.sub(r"\n{2,}", "\n\n", text).strip()
    return meta, text, imgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("-o", "--out")
    ap.add_argument("--retries", type=int, default=3, help="rounds over all UAs")
    a = ap.parse_args()
    url = a.url.strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or parsed.hostname != "mp.weixin.qq.com" or parsed.username is not None or parsed.password is not None:
        print("[错误] 仅支持 mp.weixin.qq.com 的公开文章链接", file=sys.stderr)
        sys.exit(1)
    last = ""
    for rnd in range(a.retries):
        for ua in UAS:
            try:
                final, s = get(url, ua)
            except Exception as e:  # network error -> next UA
                last = f"network: {e}"
                continue
            if any(m in s or m in final for m in BLOCK_MARKS):
                last = "blocked: captcha page"
                time.sleep(2 + rnd * 3)
                continue
            if 'id="js_content"' not in s and any(m in s for m in GONE_MARKS):
                print("[不可用] 文章已删除/违规/迁移", file=sys.stderr)
                sys.exit(3)
            meta, text, imgs = extract(s)
            if len(text) < 50:
                last = "empty content"
                time.sleep(2)
                continue
            md = [f"# {meta['title']}", "",
                  f"- 公众号：{meta['account'] or '未知'}",
                  f"- 作者：{meta['author'] or '未标注'}",
                  f"- 发布时间：{meta['time'] or '未知'}",
                  f"- 原文链接：{url}", f"- 抓取时间：{datetime.datetime.now():%Y-%m-%d %H:%M}",
                  f"- 图片数：{len(imgs)}", "", "---", "", text, ""]
            out = "\n".join(md)
            if a.out:
                open(a.out, "w", encoding="utf-8").write(out)
                print(f"OK saved {a.out} ({len(text)} chars, {len(imgs)} images)")
            else:
                print(out)
            return
    print(f"[阻塞] 未取得正文：{last}", file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
