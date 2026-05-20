#!/usr/bin/env python3
"""
Phase 2: scrape both 金渐成 and 天机奇谈, plus all 9 topic collections,
then build per-collection ZIP packages with PDFs sorted by publish date.

Reuses scrape_and_pdf.py helpers (fetch, extract_article, render_pdf).
All PDFs are produced once into pdfs_all/<account>/YYYY-MM-DD_<title>.pdf
Then each zip pulls the matching subset.
"""
import os, sys, re, json, time, zipfile, urllib.error
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scrape_and_pdf import (
    fetch, extract_article, render_pdf, BASE, safe_name, log,
)

ROOT = os.path.dirname(os.path.abspath(__file__))
PDF_ROOT = os.path.join(ROOT, "pdfs_all")        # canonical PDFs (one per article)
HTML_ROOT = os.path.join(ROOT, "html_all")       # cached html
META_DIR = os.path.join(ROOT, "meta")
ZIP_DIR = os.path.join(ROOT, "zips")
os.makedirs(PDF_ROOT, exist_ok=True)
os.makedirs(HTML_ROOT, exist_ok=True)
os.makedirs(ZIP_DIR, exist_ok=True)

ACCOUNTS = {
    "jinjiancheng": "金渐成",
    "tianjiqitan":  "天机奇谈",
}

TOPICS = {
    "us-stocks":     "美股",
    "hk-stocks":     "港股",
    "a-shares":      "A股",
    "crypto-bitcoin":"加密货币",
    "gold":          "黄金",
    "real-estate":   "房地产",
    "debt-crisis":   "债务与暴雷",
    "workplace":     "职场与就业",
    "parenting":     "育儿",
}

DATE_HREF_RE = re.compile(r'/articles/(jinjiancheng|tianjiqitan)/(\d{4}-\d{2}-\d{2})')

def list_pages_for(url_base):
    """yield list page URLs: first is bare base; subsequent /p/N until 404 or empty."""
    yield url_base
    n = 2
    while n <= 50:
        yield f"{url_base}/p/{n}"
        n += 1

def collect_links(base_path, label):
    """Walk pagination pages and collect (account, date) tuples, ordered by appearance."""
    base_url = BASE + base_path
    seen = set()
    out = []
    empty_streak = 0
    for url in list_pages_for(base_path):
        url = BASE + (base_path if url == base_path else url.replace(BASE, ""))
        try:
            html = fetch(url)
        except Exception as e:
            log(f"  [{label}] stop at {url}: {e}")
            break
        new = []
        for m in DATE_HREF_RE.finditer(html):
            key = (m.group(1), m.group(2))
            if key not in seen:
                seen.add(key)
                new.append(key)
                out.append(key)
        log(f"  [{label}] {url}: {len(new)} new (total={len(out)})")
        if not new:
            empty_streak += 1
            if empty_streak >= 2:
                break
        else:
            empty_streak = 0
        time.sleep(0.4)
    return out

def article_url(account, date):
    return f"{BASE}/articles/{account}/{date}"

def article_pdf_path(account, date, title):
    folder = os.path.join(PDF_ROOT, account)
    os.makedirs(folder, exist_ok=True)
    base = safe_name(title) if title else "untitled"
    return os.path.join(folder, f"{date}_{base}.pdf")

def article_html_path(account, date):
    folder = os.path.join(HTML_ROOT, account)
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, f"{date}.html")

def ensure_pdf(account, date, force=False):
    """Fetch + render if missing. Returns (path, title) or (None, None) on failure."""
    html_path = article_html_path(account, date)
    if os.path.exists(html_path) and os.path.getsize(html_path) > 1024:
        with open(html_path, "r", encoding="utf-8") as f:
            page_html = f.read()
    else:
        try:
            page_html = fetch(article_url(account, date))
        except Exception as e:
            log(f"    fetch FAILED {account}/{date}: {e}")
            return None, None
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(page_html)
        time.sleep(0.3)

    title, body = extract_article(page_html)
    pdf_path = article_pdf_path(account, date, title or date)
    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 500 and not force:
        return pdf_path, title
    try:
        render_pdf(pdf_path, title or date, date, article_url(account, date), body)
    except Exception as e:
        log(f"    render FAILED {account}/{date}: {e}")
        return None, title
    return pdf_path, title

def reuse_old_pdfs():
    """Move any previously-rendered jinjiancheng PDFs into the new canonical layout."""
    old_dir = os.path.join(ROOT, "pdfs")
    if not os.path.isdir(old_dir):
        return
    new_dir = os.path.join(PDF_ROOT, "jinjiancheng")
    os.makedirs(new_dir, exist_ok=True)
    moved = 0
    for fn in os.listdir(old_dir):
        m = re.match(r'^\d+_(\d{4}-\d{2}-\d{2})_(.+)\.pdf$', fn)
        if not m:
            continue
        date, title = m.group(1), m.group(2)
        dst = os.path.join(new_dir, f"{date}_{title}.pdf")
        if os.path.exists(dst):
            continue
        src = os.path.join(old_dir, fn)
        try:
            os.link(src, dst)  # hard link, cheap
        except OSError:
            import shutil
            shutil.copy2(src, dst)
        moved += 1
    log(f"reused {moved} old PDFs into {new_dir}")

def build_zip(zip_name, items, description):
    """items: list of (account, date, title, pdf_path), already sorted by date ascending."""
    zip_path = os.path.join(ZIP_DIR, zip_name)
    if os.path.exists(zip_path):
        os.remove(zip_path)
    width = max(3, len(str(len(items))))
    manifest_lines = [f"# {description}", f"# 共 {len(items)} 篇", ""]
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for idx, (acc, date, title, pdf_path) in enumerate(items, start=1):
            if not pdf_path or not os.path.exists(pdf_path):
                manifest_lines.append(f"[MISSING] {date} {title}")
                continue
            n = str(idx).zfill(width)
            acc_label = ACCOUNTS.get(acc, acc)
            base_title = safe_name(title) if title else date
            arcname = f"{n}_{date}_[{acc_label}]_{base_title}.pdf"
            zf.write(pdf_path, arcname=arcname)
            manifest_lines.append(f"{arcname}")
        zf.writestr("INDEX.txt", "\n".join(manifest_lines).encode("utf-8"))
    size_mb = os.path.getsize(zip_path) / (1024 * 1024)
    log(f"  ZIP {zip_name}: {len(items)} files, {size_mb:.1f} MB")
    return zip_path

def main():
    log("=== phase 2 start ===")
    reuse_old_pdfs()

    # 1) discover articles in all collections (cached as JSON for resumability)
    collections = {}  # slug -> [(account, date), ...] in appearance order
    # accounts
    for acc in ACCOUNTS:
        log(f"discovering account: {acc}")
        collections[f"account:{acc}"] = collect_links(f"/articles/{acc}", acc)
    # topics
    for topic_slug in TOPICS:
        log(f"discovering topic: {topic_slug}")
        collections[f"topic:{topic_slug}"] = collect_links(f"/topics/{topic_slug}", topic_slug)

    # save discovery snapshot
    with open(os.path.join(META_DIR, "collections.json"), "w", encoding="utf-8") as f:
        json.dump({k: [{"account": a, "date": d} for a, d in v] for k, v in collections.items()},
                  f, ensure_ascii=False, indent=2)

    # 2) union of all unique articles to render
    universe = set()
    for items in collections.values():
        for acc, date in items:
            universe.add((acc, date))
    log(f"universe of unique articles: {len(universe)}")

    # 3) render each (skipping if PDF already exists)
    titles = {}  # (acc, date) -> title
    rendered = 0
    failed = 0
    total = len(universe)
    # sort by account then date for stable progress
    for i, (acc, date) in enumerate(sorted(universe), start=1):
        path, title = ensure_pdf(acc, date)
        if path:
            titles[(acc, date)] = title or ""
            if i % 25 == 0 or i == total:
                log(f"  rendered progress: {i}/{total}")
        else:
            failed += 1
    log(f"render done: total={total} failed={failed}")

    # 4) build each zip
    log("=== building zips ===")
    # accounts
    for acc, acc_label in ACCOUNTS.items():
        items_raw = collections[f"account:{acc}"]
        items_sorted = sorted(set(items_raw), key=lambda x: x[1])
        items_full = []
        for a, d in items_sorted:
            t = titles.get((a, d), "")
            p = article_pdf_path(a, d, t or d)
            items_full.append((a, d, t or d, p if os.path.exists(p) else None))
        date_min = items_sorted[0][1] if items_sorted else "?"
        date_max = items_sorted[-1][1] if items_sorted else "?"
        zname = f"01_公众号_{acc_label}_{len(items_full)}篇_{date_min}_至_{date_max}.zip"
        build_zip(zname, items_full, f"公众号合集: {acc_label} ({acc})")

    # topics — ordered with a numeric prefix for tidy listing
    for prefix_idx, (slug, label) in enumerate(TOPICS.items(), start=1):
        items_raw = collections[f"topic:{slug}"]
        items_sorted = sorted(set(items_raw), key=lambda x: x[1])
        items_full = []
        for a, d in items_sorted:
            t = titles.get((a, d), "")
            p = article_pdf_path(a, d, t or d)
            items_full.append((a, d, t or d, p if os.path.exists(p) else None))
        if not items_full:
            log(f"  topic {slug} empty, skipping")
            continue
        date_min = items_sorted[0][1]
        date_max = items_sorted[-1][1]
        zname = f"{prefix_idx+10:02d}_主题_{label}_{len(items_full)}篇_{date_min}_至_{date_max}.zip"
        build_zip(zname, items_full, f"主题合集: {label} ({slug})")

    # write a top-level summary
    summary_path = os.path.join(ZIP_DIR, "_README.txt")
    lines = [
        "金渐成站点全量抓取打包",
        f"生成时间: {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"数据源: https://jinjiancheng.com",
        f"独立文章总数: {len(universe)}",
        "",
        "包含的 zip:",
    ]
    for fn in sorted(os.listdir(ZIP_DIR)):
        if fn.endswith(".zip"):
            sz = os.path.getsize(os.path.join(ZIP_DIR, fn)) / (1024*1024)
            lines.append(f"  - {fn}  ({sz:.1f} MB)")
    lines.append("")
    lines.append("说明: 同一篇文章可能在多个主题包中出现 (主题之间有交集)。")
    lines.append("每个 zip 内的文件按原文发布日期升序编号。")
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    log("=== phase 2 done ===")

if __name__ == "__main__":
    main()
