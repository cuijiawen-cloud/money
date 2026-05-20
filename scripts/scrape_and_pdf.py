#!/usr/bin/env python3
"""
Scrape 金渐成 (jinjiancheng.com) articles and render each as a PDF.
- Iterates list pages /articles/jinjiancheng?page=1..N
- Fetches each article page /articles/jinjiancheng/YYYY-MM-DD
- Renders title + body to PDF via reportlab with Arial Unicode (CJK-safe)
- Filenames are sorted by original publish date: NNN_YYYY-MM-DD_<title>.pdf
"""

import os, re, sys, json, time, html, urllib.request, urllib.error
from html.parser import HTMLParser

BASE = "https://jinjiancheng.com"
# Page 1 has no /p/N suffix; subsequent pages use /articles/jinjiancheng/p/N
LIST_URL_FIRST = BASE + "/articles/jinjiancheng"
LIST_URL_PAGE  = BASE + "/articles/jinjiancheng/p/{}"
ROOT = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(ROOT, "pdfs")
HTML_DIR = os.path.join(ROOT, "html")
META_DIR = os.path.join(ROOT, "meta")
LOG_PATH = os.path.join(ROOT, "run.log")
INDEX_JSON = os.path.join(META_DIR, "index.json")

os.makedirs(PDF_DIR, exist_ok=True)
os.makedirs(HTML_DIR, exist_ok=True)
os.makedirs(META_DIR, exist_ok=True)

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"

def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def fetch(url, retries=3, timeout=30):
    for i in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "zh-CN,zh;q=0.9"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                data = r.read()
                # try utf-8 first
                try:
                    return data.decode("utf-8")
                except UnicodeDecodeError:
                    return data.decode("utf-8", errors="ignore")
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError) as e:
            log(f"  fetch retry {i+1}/{retries} for {url}: {e}")
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"failed to fetch {url}")

# --- HTML parsing helpers (no external deps) ---

DATE_HREF_RE = re.compile(r'/articles/jinjiancheng/(\d{4}-\d{2}-\d{2})(?:[^"\']*)?')

def extract_article_links(list_html):
    """Return list of (date_str, href) found on a list page, preserving order."""
    seen = set()
    out = []
    for m in DATE_HREF_RE.finditer(list_html):
        d = m.group(1)
        href = "/articles/jinjiancheng/" + d
        if d not in seen:
            seen.add(d)
            out.append((d, BASE + href))
    return out

# Simple HTML -> plain text extractor for article body.
# jinjiancheng.com 文章页：标题在 <h1>，正文在 <article> 或主内容区域。
# 我们用宽松解析：保留 <h1>, <h2>, <p>, <li>, <br>, <strong>，并剔除 script/style/header/nav/footer。

class ArticleExtractor(HTMLParser):
    SKIP_TAGS = {"script", "style", "nav", "header", "footer", "aside", "noscript", "svg"}
    BLOCK_TAGS = {"p", "div", "section", "article", "li", "ul", "ol", "h1", "h2", "h3", "h4", "blockquote", "br"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.title = None
        self.in_h1 = False
        self.buf = []
        self.current = []
        # capture only inside <article> if present
        self.in_article = False
        self.has_article = False
        self.article_depth = 0

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if tag == "article":
            self.has_article = True
            self.in_article = True
            self.article_depth = 1
            return
        if self.in_article and tag == "article":
            self.article_depth += 1
        if tag == "h1" and self.title is None:
            self.in_h1 = True
        if tag == "br":
            self.flush()
        if tag in self.BLOCK_TAGS:
            self.flush()

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in self.SKIP_TAGS and self.skip_depth > 0:
            self.skip_depth -= 1
            return
        if tag == "article":
            self.article_depth -= 1
            if self.article_depth <= 0:
                self.in_article = False
        if tag == "h1":
            if self.in_h1 and self.current:
                self.title = "".join(self.current).strip()
                self.current = []
            self.in_h1 = False
        if tag in self.BLOCK_TAGS:
            self.flush()

    def handle_data(self, data):
        if self.skip_depth > 0:
            return
        if self.has_article and not self.in_article:
            # we already finished the article block; ignore tail
            return
        self.current.append(data)

    def flush(self):
        if self.current:
            text = "".join(self.current)
            # collapse whitespace within a chunk but keep newlines
            text = re.sub(r"[ \t]+", " ", text)
            self.buf.append(text)
            self.current = []

    def get_text(self):
        self.flush()
        raw = "\n".join(self.buf)
        # normalize: collapse blank lines, strip per-line
        lines = [ln.strip() for ln in raw.split("\n")]
        out = []
        blank = False
        for ln in lines:
            if not ln:
                if not blank:
                    out.append("")
                blank = True
            else:
                out.append(ln)
                blank = False
        text = "\n".join(out).strip()
        return text

def extract_article(html_text):
    # Title: prefer <h1> via regex (robust), fallback to og:title / <title>
    title = ""
    m = re.search(r'<h1[^>]*>(.*?)</h1>', html_text, re.S)
    if m:
        title = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    if not title:
        m = re.search(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']+)', html_text)
        if m:
            title = m.group(1).split('|')[0].strip()
    if not title:
        m = re.search(r'<title[^>]*>([^<]+)</title>', html_text)
        if m:
            title = m.group(1).split('|')[0].strip()

    p = ArticleExtractor()
    p.feed(html_text)
    body = p.get_text()
    # Remove the title from body if duplicated at the top
    if title and body.startswith(title):
        body = body[len(title):].lstrip("\n")
    # Drop common boilerplate
    body = re.sub(r"^(在小说阅读器读本章\s*去阅读\s*)", "", body)
    return title.strip(), body.strip()

# --- PDF rendering ---

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_LEFT

# Register a CJK-capable font.
CJK_FONT_PATH = "/Library/Fonts/Arial Unicode.ttf"
if not os.path.exists(CJK_FONT_PATH):
    # macOS sometimes ships under /System/Library/Fonts/Supplemental/
    alt = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
    if os.path.exists(alt):
        CJK_FONT_PATH = alt
pdfmetrics.registerFont(TTFont("CJK", CJK_FONT_PATH))

STYLES = getSampleStyleSheet()
TITLE_STYLE = ParagraphStyle(
    "TitleCJK", parent=STYLES["Title"], fontName="CJK", fontSize=18, leading=24, alignment=TA_LEFT, spaceAfter=12
)
META_STYLE = ParagraphStyle(
    "MetaCJK", parent=STYLES["Normal"], fontName="CJK", fontSize=10, leading=14, textColor="#666666", spaceAfter=18
)
BODY_STYLE = ParagraphStyle(
    "BodyCJK", parent=STYLES["Normal"], fontName="CJK", fontSize=11, leading=18, spaceAfter=8
)

def render_pdf(out_path, title, date_str, url, body):
    doc = SimpleDocTemplate(
        out_path, pagesize=A4,
        leftMargin=2*cm, rightMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm,
        title=title, author="金渐成"
    )
    story = []
    story.append(Paragraph(html.escape(title or date_str), TITLE_STYLE))
    story.append(Paragraph(f"金渐成 · {date_str} · 来源: {html.escape(url)}", META_STYLE))
    for para in body.split("\n"):
        if not para.strip():
            story.append(Spacer(1, 6))
            continue
        # reportlab Paragraph interprets a tiny subset of HTML; escape user text
        story.append(Paragraph(html.escape(para), BODY_STYLE))
    doc.build(story)

# --- main ---

SAFE_NAME_RE = re.compile(r'[\\/:*?"<>|\r\n\t]+')

def safe_name(s, maxlen=60):
    s = SAFE_NAME_RE.sub("_", s).strip().strip(".")
    if len(s) > maxlen:
        s = s[:maxlen]
    return s or "untitled"

def main():
    log("=== run start ===")
    # 1) collect all article links across all list pages
    all_links = []
    seen_dates = set()
    page = 1
    empty_streak = 0
    while page <= 30:  # hard cap, expected ~6 pages
        url = LIST_URL_FIRST if page == 1 else LIST_URL_PAGE.format(page)
        log(f"list page {page}: {url}")
        try:
            html_text = fetch(url)
        except Exception as e:
            log(f"  list fetch failed: {e}")
            break
        links = extract_article_links(html_text)
        new_links = [(d, u) for (d, u) in links if d not in seen_dates]
        log(f"  found {len(links)} links, {len(new_links)} new")
        if not new_links:
            empty_streak += 1
            if empty_streak >= 2:
                break
        else:
            empty_streak = 0
            for d, u in new_links:
                seen_dates.add(d)
                all_links.append((d, u))
        page += 1
        time.sleep(0.6)

    log(f"total unique articles discovered: {len(all_links)}")

    # 2) sort by date ascending (original chronological order)
    all_links.sort(key=lambda x: x[0])

    # 3) save index
    with open(INDEX_JSON, "w", encoding="utf-8") as f:
        json.dump([{"date": d, "url": u} for d, u in all_links], f, ensure_ascii=False, indent=2)

    width = max(3, len(str(len(all_links))))
    ok = 0
    skipped = 0
    failed = 0
    for idx, (date_str, url) in enumerate(all_links, start=1):
        n = str(idx).zfill(width)
        try:
            # fetch & cache html
            html_path = os.path.join(HTML_DIR, f"{date_str}.html")
            if os.path.exists(html_path) and os.path.getsize(html_path) > 1024:
                with open(html_path, "r", encoding="utf-8") as f:
                    page_html = f.read()
            else:
                page_html = fetch(url)
                with open(html_path, "w", encoding="utf-8") as f:
                    f.write(page_html)
                time.sleep(0.4)

            title, body = extract_article(page_html)
            if not body or len(body) < 30:
                log(f"  [{n}] {date_str} body too short ({len(body)} chars), title='{title}'")

            base_title = safe_name(title) if title else "untitled"
            out_path = os.path.join(PDF_DIR, f"{n}_{date_str}_{base_title}.pdf")
            if os.path.exists(out_path) and os.path.getsize(out_path) > 500:
                skipped += 1
                if idx % 25 == 0:
                    log(f"  [{n}] {date_str} skip (exists)")
                continue
            render_pdf(out_path, title or date_str, date_str, url, body)
            ok += 1
            if idx % 10 == 0 or idx == len(all_links):
                log(f"  [{n}/{len(all_links)}] {date_str} {title[:30]} -> OK (rendered={ok}, skipped={skipped}, failed={failed})")
        except Exception as e:
            failed += 1
            log(f"  [{n}] {date_str} FAILED: {e}")

    log(f"=== run done: total={len(all_links)} rendered={ok} skipped={skipped} failed={failed} ===")

if __name__ == "__main__":
    main()
