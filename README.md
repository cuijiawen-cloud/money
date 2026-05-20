# money

公众号「金渐成」与「天机奇谈」（玑哥）的文章存档，按发布时间整理为 PDF。

**数据源**：[jinjiancheng.com](https://jinjiancheng.com)（第三方归档站）

> ⚠️ 本仓库内的 PDF 内容版权归原作者所有，仅作个人阅读归档用途。如原作者要求下架请提 issue。

## 目录结构

```
.
├── README.md                  本文件
├── scripts/                   抓取与打包脚本
│   ├── scrape_and_pdf.py
│   └── scrape_all_and_zip.py
├── meta/                      抓取得到的元数据
│   ├── collections.json       各合集的文章列表
│   └── index.json             金渐成原始索引
├── pdfs/                      全部独立 PDF（按公众号分目录）
│   ├── jinjiancheng/          413 篇  2022-11-05 ~ 2026-05-15
│   └── tianjiqitan/           317 篇  2020-02-17 ~ 2026-04-24
└── collections/               按合集打包的 zip
    ├── 01_公众号_天机奇谈_*.zip
    ├── 12_主题_港股_*.zip
    ├── 13_主题_A股_*.zip
    ├── 14_主题_加密货币_*.zip
    ├── 15_主题_黄金_*.zip
    ├── 16_主题_房地产_*.zip
    ├── 17_主题_债务与暴雷_*.zip
    ├── 18_主题_职场与就业_*.zip
    ├── 19_主题_育儿_*.zip
    └── _split/                被切分的大 zip（GitHub 单文件 100MB 上限）
        ├── 01_公众号_金渐成_*.zip.part-aa
        ├── 01_公众号_金渐成_*.zip.part-ab
        ├── 11_主题_美股_*.zip.part-aa
        └── 11_主题_美股_*.zip.part-ab
```

## 统计

- 独立文章数：**730 篇**
- 合集数：**11 个**（2 个公众号 + 9 个主题）
- 时间跨度：2020-02-17 ~ 2026-05-15
- 全部 PDF 总大小：~220 MB
- 全部 zip 合集总大小：~634 MB

### 按公众号

| 合集 | 篇数 | 时间跨度 |
|---|---|---|
| 金渐成 | 413 | 2022-11-05 ~ 2026-05-15 |
| 天机奇谈 | 317 | 2020-02-17 ~ 2026-04-24 |

### 按主题

| 主题 | 篇数 |
|---|---|
| 美股 | 388 |
| 房地产 | 288 |
| 债务与暴雷 | 230 |
| A股 | 101 |
| 黄金 | 100 |
| 职场与就业 | 82 |
| 加密货币 | 74 |
| 港股 | 66 |
| 育儿 | 6 |

> 主题之间有交集（同一篇文章可能既属于"美股"又属于"加密货币"），各主题篇数之和大于 730。

## 合并切分的 zip

仓库里 `collections/_split/` 下的 `*.zip.part-aa` / `*.zip.part-ab` 是因为 GitHub 单文件 100MB 限制而切分的分片。合并方法：

```bash
cd collections/_split
cat 01_公众号_金渐成_*.zip.part-* > ../01_公众号_金渐成_完整.zip
cat 11_主题_美股_*.zip.part-*    > ../11_主题_美股_完整.zip
```

## 文件命名

每个 PDF 命名格式：

```
NNN_YYYY-MM-DD_[公众号]_标题.pdf
```

- `NNN` 在合集内按时间升序的编号
- `YYYY-MM-DD` 原文发布日期
- 例：`123_2024-05-20_[金渐成]_今天看啥.pdf`

`pdfs/<account>/` 目录下没有编号前缀（每篇文章在源公众号内只有一个文件）：

```
YYYY-MM-DD_标题.pdf
```

## 重新抓取

```bash
python3 scripts/scrape_and_pdf.py        # 仅抓金渐成
python3 scripts/scrape_all_and_zip.py    # 抓全部并打包
```

依赖：Python 3，`reportlab`（系统自带也可），macOS 自带 `Arial Unicode.ttf` 字体。
