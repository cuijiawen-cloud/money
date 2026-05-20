# scripts

抓取 jinjiancheng.com 站点全部文章并打包为 PDF 的脚本。

## 使用

```bash
# 仅抓金渐成（单公众号）
python3 scrape_and_pdf.py

# 抓金渐成 + 天机奇谈 + 9 个主题合集，并打包为 11 个 zip
python3 scrape_all_and_zip.py
```

## 产物路径（默认）

- `pdfs/`、`pdfs_all/<account>/`  生成的 PDF
- `html/`、`html_all/<account>/`  HTML 缓存（便于增量重跑）
- `meta/`                          收集到的索引 JSON
- `zips/`                          11 个合集 zip

## 依赖

- Python 3.9+
- `reportlab`（macOS 系统 Python 自带，否则 `pip install reportlab`）
- 中文字体：默认读取 `/Library/Fonts/Arial Unicode.ttf`（macOS 自带）
