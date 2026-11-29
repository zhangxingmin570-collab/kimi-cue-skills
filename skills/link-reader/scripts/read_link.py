#!/usr/bin/env python3
"""Read the main text of (almost) any article URL, with a fallback chain.

Usage:
  read_link.py <url> [-o out.md] [--min-chars 200] [--methods a,b,c] [--verbose]
Exit codes: 0 ok | 2 all methods blocked/empty | 3 content deleted | 4 partial (truncated) | 1 error

Chain (default order, domain rules may reorder):
  wechat   -> mp.weixin.qq.com only, WeChat client UA rotation
  chrome   -> curl_cffi impersonating desktop Chrome (TLS fingerprint)
  mobile   -> curl_cffi impersonating iOS Safari
  spider   -> Baiduspider / Googlebot UA (many CN sites SSR for crawlers)
  jina     -> https://r.jina.ai/<url> reader service
After the script fails, the agent should try the browser tool (see SKILL.md).
"""
import argparse, datetime, html, ipaddress, json, os, re, subprocess, sys, time, warnings
warnings.filterwarnings("ignore")
from urllib.parse import urlparse

try:
    from curl_cffi import requests as creq
except ImportError:  # pragma: no cover
    creq = None
try:
    import trafilatura
except ImportError:  # pragma: no cover
    trafilatura = None

HERE = os.path.dirname(os.path.abspath(__file__))
WECHAT_SCRIPT = os.path.join(HERE, "fetch_wechat.py")

BLOCK_MARKS = [
    "环境异常", "完成验证后即可继续访问", "安全验证", "请完成验证", "滑动验证", "拖动下方滑块",
    "访问过于频繁", "请求过于频繁", "验证码", "captcha", "Just a moment", "Attention Required",
    "Access Denied", "请开启 JavaScript", "请启用JavaScript", "enable JavaScript and cookies",
    "登录后查看", "登录查看全文", "扫码登录", "请先登录", "安全中心", "_waf_",
]
GONE_MARKS = ["该内容已被发布者删除", "内容已被删除", "此内容因违规无法查看", "页面不存在", "文章不存在",
              "该文章已被删除", "你访问的页面不存在", "404 Not Found"]

SPIDER_UAS = [
    "Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)",
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
]

# Domain-specific method order. First match wins.
DOMAIN_RULES = [
    (r"(^|\.)mp\.weixin\.qq\.com$", ["wechat"]),
    (r"(^|\.)zhihu\.com$", ["jina"]),
    (r"(^|\.)xueqiu\.com$", ["jina", "chrome"]),
    (r"(^|\.)36kr\.com$", ["jina"]),
    (r"(^|\.)pharmcube\.com$", ["jina"]),
    (r"(^|\.)toutiao\.com$", ["mobile", "spider", "jina"]),
    (r"(^|\.)wallstreetcn\.com$", ["mobile", "spider", "jina"]),
    (r"(^|\.)xiaohongshu\.com$|xhslink\.com$", ["mobile", "jina"]),
]
DEFAULT_ORDER = ["chrome", "mobile", "spider", "jina"]
TRUNC_MARKS = ["点击查看全文", "展开全文", "阅读全文", "查看全文", "登录后查看全文", "继续阅读", "Read more", "Subscribe to read"]


def log(v, *a):
    if v:
        print("[read_link]", *a, file=sys.stderr)


def http_get(url, method, timeout=25, session=None):
    if creq is None:
        raise RuntimeError("curl_cffi missing: sudo pip3 install curl_cffi trafilatura")
    hdr = {"Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8"}
    if method == "chrome":
        r = (session or creq).get(url, impersonate="chrome", headers=hdr, timeout=timeout, allow_redirects=True)
    elif method == "mobile":
        r = (session or creq).get(url, impersonate="safari_ios", headers=hdr, timeout=timeout, allow_redirects=True)
    elif method.startswith("spider"):
        hdr["User-Agent"] = SPIDER_UAS[int(method[-1])]
        r = creq.get(url, headers=hdr, timeout=timeout, allow_redirects=True)
    else:
        raise ValueError(method)
    r.encoding = r.encoding or "utf-8"
    if r.encoding.lower() in ("iso-8859-1", "ascii"):
        r.encoding = r.apparent_encoding or "utf-8"
    return r.status_code, str(r.url), r.text


def extract_html(raw, url):
    meta = {"title": "", "author": "", "date": "", "sitename": ""}
    text = ""
    if trafilatura:
        text = trafilatura.extract(raw, url=url, include_comments=False, include_tables=True,
                                   favor_recall=True, output_format="markdown") or ""
        m = trafilatura.extract_metadata(raw, default_url=url)
        if m:
            meta.update({k: (getattr(m, k) or "") for k in meta})
    if not meta["title"]:
        t = re.search(r"<title[^>]*>([\s\S]*?)</title>", raw, re.I)
        meta["title"] = html.unescape(t.group(1)).strip() if t else ""
    if len(text) < 100:  # crude fallback
        b = re.sub(r"<(script|style|noscript)[\s\S]*?</\1>", "", raw, flags=re.I)
        b = re.sub(r"<br\s*/?>|</p>|</div>|</h\d>|</li>", "\n", b, flags=re.I)
        t2 = html.unescape(re.sub(r"<[^>]+>", "", b))
        t2 = re.sub(r"\n\s*\n+", "\n\n", "\n".join(l.strip() for l in t2.splitlines())).strip()
        if len(t2) > len(text):
            text = t2
    return meta, text


def verdict(text, raw_len, min_chars):
    head = text[:1500]
    if any(m in head for m in GONE_MARKS) and len(text) < 800:
        return "gone"
    if len(text) < min_chars:
        return "blocked" if any(m.lower() in head.lower() for m in BLOCK_MARKS) else "empty"
    # long text that is mostly a block page is still blocked
    hits = sum(1 for m in BLOCK_MARKS if m.lower() in head.lower())
    if hits >= 2 and len(text) < 1500:
        return "blocked"
    return "ok"


def m_wechat(url, min_chars, v):
    out = "/tmp/_wx_tmp.md"
    p = subprocess.run([sys.executable, WECHAT_SCRIPT, url, "-o", out], capture_output=True, text=True, timeout=180)
    log(v, "wechat rc", p.returncode, p.stderr.strip()[:200])
    if p.returncode == 3:
        return "gone", {}, ""
    if p.returncode != 0:
        return "blocked", {}, ""
    md = open(out, encoding="utf-8").read()
    head, _, body = md.partition("\n---\n")
    meta = {"title": head.splitlines()[0].lstrip("# ").strip()}
    for line in head.splitlines():
        for k, key in (("公众号：", "sitename"), ("作者：", "author"), ("发布时间：", "date")):
            if line.startswith("- " + k):
                meta[key] = line.split("：", 1)[1]
    return "ok", meta, body.strip()


def m_jina(url, min_chars, v):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if (parsed.scheme not in ("http", "https") or parsed.username is not None or
            parsed.password is not None or parsed.query or parsed.fragment or
            host in {"localhost", "localhost.localdomain"} or
            host.endswith((".localhost", ".local", ".internal", ".test"))):
        log(v, "jina skipped: URL has query/auth data or a non-public host")
        return "blocked", {}, ""
    try:
        if not ipaddress.ip_address(host).is_global:
            log(v, "jina skipped: non-public IP address")
            return "blocked", {}, ""
    except ValueError:
        pass
    if (re.search(r"(?i)(^|[/_-])(token|auth|session|secret|password|access[_-]?token|refresh[_-]?token|signature|sig|jwt|oauth|verify|code)([/_-]|$)", parsed.path) or
            any(len(part) >= 48 and re.fullmatch(r"[A-Za-z0-9_-]+", part) for part in parsed.path.split("/"))):
        log(v, "jina skipped: URL path contains a private-looking marker")
        return "blocked", {}, ""
    if creq is None:
        raise RuntimeError("curl_cffi missing")
    hdr = {"Accept": "text/plain", "X-Return-Format": "markdown"}
    if os.environ.get("JINA_API_KEY"):
        hdr["Authorization"] = "Bearer " + os.environ["JINA_API_KEY"]
    r = creq.get("https://r.jina.ai/" + url, headers=hdr, timeout=60)
    t = r.text
    meta = {"title": "", "author": "", "date": "", "sitename": "jina"}
    m = re.search(r"^Title:\s*(.*)$", t, re.M)
    if m:
        meta["title"] = m.group(1).strip()
    m = re.search(r"^Published Time:\s*(.*)$", t, re.M)
    if m:
        meta["date"] = m.group(1).strip()
    body = t.split("Markdown Content:", 1)[-1].strip()
    body = "\n".join(l for l in body.splitlines()
                     if not re.match(r"^\s*(_?分享到|\[!\[|!\[Image|\[\]\(|\[关注\]|\[推荐\])", l) and len(l) < 3000
                     and (not l.strip() or len(re.sub(r"\[([^\]]*)\]\([^)]*\)|[*_#>\s-]|__", "", l)) >= 6))
    body = re.sub(r"\n{3,}", "\n\n", body)
    if r.status_code >= 400 or "Warning: Target URL returned error" in t[:600]:
        st = verdict(body, len(t), min_chars)
        return ("gone" if st == "gone" else "blocked"), meta, body
    return verdict(body, len(t), min_chars), meta, body


def m_xueqiu(url, min_chars, v):
    """Xueqiu needs a guest cookie set by visiting the homepage first."""
    s = creq.Session()
    s.get("https://xueqiu.com/", impersonate="chrome", timeout=20)
    code, final, raw = http_get(url, "chrome", session=s)
    log(v, "xueqiu", code, len(raw))
    meta, text = extract_html(raw, final)
    return verdict(text, len(raw), min_chars), meta, text


def m_http(url, method, min_chars, v):
    code, final, raw = http_get(url, method)
    log(v, method, code, len(raw), final[:90])
    if code in (404, 410):
        return "gone", {}, ""
    meta, text = extract_html(raw, final)
    st = verdict(text, len(raw), min_chars)
    if code >= 400 and st == "ok" and len(text) < 1000:
        st = "blocked"
    return st, meta, text


def run_method(name, url, min_chars, v):
    if name == "wechat":
        return m_wechat(url, min_chars, v)
    if name == "jina":
        return m_jina(url, min_chars, v)
    if name == "xueqiu":
        return m_xueqiu(url, min_chars, v)
    if name == "spider":
        last = ("empty", {}, "")
        for i in range(len(SPIDER_UAS)):
            last = m_http(url, f"spider{i}", min_chars, v)
            if last[0] in ("ok", "gone"):
                return last
        return last
    return m_http(url, name, min_chars, v)


def order_for(url):
    host = urlparse(url).hostname or ""
    for pat, order in DOMAIN_RULES:
        if re.search(pat, host):
            rest = [m for m in DEFAULT_ORDER if m not in order] if order != ["wechat"] else []
            return order + rest
    return DEFAULT_ORDER


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("-o", "--out")
    ap.add_argument("--min-chars", type=int, default=200)
    ap.add_argument("--methods", help="comma list to override chain")
    ap.add_argument("--json", action="store_true", help="print a JSON summary line to stdout")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()
    url = a.url.strip()
    if not re.match(r"https?://", url):
        url = "https://" + url
    methods = a.methods.split(",") if a.methods else order_for(url)
    tried = []
    best = None  # best partial (truncated) result
    for name in methods:
        try:
            st, meta, text = run_method(name, url, a.min_chars, a.verbose)
        except Exception as e:
            st, meta, text = "error", {}, ""
            log(a.verbose, name, "error", repr(e)[:200])
        tried.append(f"{name}:{st}")
        if st == "gone":
            print(f"[不可用] 内容已删除或不存在（{name}）", file=sys.stderr)
            if a.json:
                print(json.dumps({"status": "gone", "tried": tried}, ensure_ascii=False))
            sys.exit(3)
        if st == "ok" and any(k in text[-400:] for k in TRUNC_MARKS) and name != methods[-1]:
            tried[-1] = f"{name}:truncated"
            if best is None or len(text) > len(best[3]):
                best = (name, meta, st, text)
            time.sleep(1)
            continue
        if st == "ok":
            md = "\n".join([
                f"# {meta.get('title') or '（无标题）'}", "",
                f"- 来源站点：{meta.get('sitename') or urlparse(url).hostname}",
                f"- 作者：{meta.get('author') or '未标注'}",
                f"- 发布时间：{meta.get('date') or '未知'}",
                f"- 原文链接：{url}",
                f"- 读取方式：{name}（尝试：{' → '.join(tried)}）",
                f"- 抓取时间：{datetime.datetime.now():%Y-%m-%d %H:%M}", "", "---", "", text.strip(), ""])
            if a.out:
                open(a.out, "w", encoding="utf-8").write(md)
                print(f"OK {name} saved {a.out} ({len(text)} chars) tried={' → '.join(tried)}")
            else:
                print(md)
            if a.json:
                print(json.dumps({"status": "ok", "method": name, "chars": len(text), "title": meta.get("title"),
                                  "tried": tried, "out": a.out}, ensure_ascii=False))
            return
        time.sleep(1)
    if best:
        name, meta, st, text = best
        md = "\n".join([f"# {meta.get('title') or '（无标题）'}", "", "- 状态：[部分] 疑似被截断，未取得全文",
                        f"- 原文链接：{url}", f"- 读取方式：{name}（尝试：{' → '.join(tried)}）", "", "---", "", text.strip(), ""])
        if a.out:
            open(a.out, "w", encoding="utf-8").write(md)
        print(f"PARTIAL {name} ({len(text)} chars) tried={' → '.join(tried)}")
        if a.json:
            print(json.dumps({"status": "partial", "method": name, "chars": len(text), "tried": tried, "out": a.out}, ensure_ascii=False))
        sys.exit(4)
    print(f"[阻塞] 脚本内全部方式未取得正文：{' → '.join(tried)}；下一步用浏览器工具", file=sys.stderr)
    if a.json:
        print(json.dumps({"status": "blocked", "tried": tried}, ensure_ascii=False))
    sys.exit(2)


if __name__ == "__main__":
    main()
