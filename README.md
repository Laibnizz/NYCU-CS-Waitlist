# [NYCU CS Waitlist Tracker](https://laibnizz.github.io/NYCU-CS-Waitlist/)

陽明交通大學資訊工程學系碩士班甄試備取追蹤網站。

本專案透過自動化爬蟲蒐集歷年招生公告，並比對原始錄取榜單，提供備取進度、歷年趨勢比較及個人順位查詢。

本站為非官方整理，所有錄取及報到資訊請以校方公告為準。

## 1. 追蹤所組

- 資訊科學與工程研究所甲組
- 網路工程研究所
- 多媒體工程研究所
- 數據科學與工程研究所

目前收錄 113、114、115、116 學年度資料，未來將持續更新並視資料可取得情況擴充其他年度。

## 2. 如何使用

### 目前備取進度

選擇欲查詢的學年度，即可查看：

- 目前最新備取階段
- 各所組已知最高備取順位

### 歷年備取趨勢

點選欲比較的所組，即可查看各學年度的備取遞補曲線。

- X 軸：備取階段
- Y 軸：累計已知最高備取順位
- 不同顏色代表不同學年度
- 點擊圖例可顯示或隱藏指定學年度

可藉此比較今年與歷年的備取速度及順位推進情況。

### 個人順位查詢

1. 選擇欲查詢的學年度。
2. 點選歷年備取趨勢中的目標所組。
3. 輸入個人備取名次。
4. 查看目前順位差距及歷年遞補紀錄。

查詢結果包含：

- 距離目前已知最高備取順位的差距
- 歷年已知最高備取順位
- 歷年首次確認推進至指定順位的日期及階段

歷年資料僅供參考，不代表今年一定會有相同的錄取結果。

## 3. 資料來源

所有資料皆來自國立陽明交通大學公開招生資訊。

- [陽明交通大學資訊工程學系－備取公告](https://www.cs.nycu.edu.tw/announcements/candidate)
- [陽明交通大學資訊工程學系－研究所招生公告](https://www.cs.nycu.edu.tw/announcements/graduate)
- 各學年度碩士班甄試入學原始錄取榜單

程式透過考生編號比對原始榜單與各階段備取公告，取得對應的備取順位。

網站僅顯示整理後的備取順位及統計結果，不公開完整考生編號。

### 資料檔案

| 檔案 | 用途 |
|---|---|
| `docs/data/waitlist.json` | 網站顯示及個人順位查詢 |
| `docs/data/waitlist.csv` | 歷年資料統計與分析 |

兩份檔案皆由爬蟲產生並同步更新。

## 4. 自動更新

本網站使用 [cron-job.org](https://cron-job.org/) 定時觸發 GitHub Actions，掃描最新學年度的備取公告，更新統計資料，並透過 GitHub Pages 自動部署。

所有時間均為台灣時間（UTC+8）。

| 更新方式 | 預定更新時間 |
|---|---|
| 星期三 | 09:30–10:30，每 10 分鐘 |
| 星期五 | 14:30–15:30，每 10 分鐘 |
| 歷史公告完整掃描 | 本機手動執行 |
| 手動更新 | GitHub Actions 手動觸發 |

歷史公告由本機完整蒐集後儲存至 `docs/data/`，自動更新僅處理最新學年度，既有歷史資料將持續保留。

### 更新流程

1. cron-job.org 定時呼叫 GitHub API。
2. GitHub Actions 執行爬蟲。
3. 更新並提交 `waitlist.json` 與 `waitlist.csv`。
4. GitHub Pages 自動部署最新資料。

實際更新時間可能受到排程服務、GitHub Actions 及校方網站狀態影響。

網頁上方會顯示最後掃描時間。

## 5. 專案架構

```text
NYCU-CS-Waitlist/
├── .github/
│   └── workflows/
│       └── update.yml
├── docs/
│   ├── data/
│   │   ├── waitlist.csv
|   |   └── waitlist.json
│   ├── index.html
│   ├── script.js
│   └── style.css
├── rankings/
|   ├── 113.pdf
|   ├── 114.pdf
|   ├── 115.pdf
|   └── 116.pdf
├── scraper/
│   └── update.py
├── .gitignore
├── requirements.txt
├── sources.json
└── README.md
```

## 6. 本機執行

### 環境需求

- Python 3.11 或以上版本
- Git

### 安裝套件

以下指令適用於 Windows PowerShell，並於專案根目錄執行。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 更新資料

完整掃描所有歷史公告：

```powershell
.\.venv\Scripts\python.exe scraper/update.py --full
```

更新近期公告：

```powershell
.\.venv\Scripts\python.exe scraper/update.py
```

### 啟動本機網站

```powershell
.\.venv\Scripts\python.exe -m http.server 8000 --directory docs
```

開啟瀏覽器並前往：

http://localhost:8000

## 7. 後續維護

### 新增學年度

爬蟲會自動辨識官網公告中的學年度及備取階段，不需要手動修改年度範圍。

若需要新增原始榜單，可將對應年度的 PDF 放入：

```text
rankings/
```

例如：

```text
rankings/117.pdf
```

也可以在 `sources.json` 設定官方榜單公告及 PDF 下載網址。

完成後重新執行完整掃描，即可更新歷史資料。


### 修改網站

| 檔案 | 功能 |
|---|---|
| docs/index.html | 網頁結構 |
| docs/style.css | 網頁外觀及響應式設計 |
| docs/script.js | 資料顯示、圖表及查詢功能 |
| docs/data/waitlist.json | 網站資料來源 |
| docs/data/waitlist.csv | 統計分析資料 |
| scraper/update.py | 公告爬取及資料解析 |
| sources.json | 歷年榜單來源 |
| .github/workflows/update.yml | 自動爬取、資料提交及網站部署 |
| requirements.txt | Python 套件相依性 |
| .gitignore | Git 檔案排除設定 |

### 排程維護

本專案使用 cron-job.org 作為外部排程服務，透過 GitHub REST API 的 `workflow_dispatch` 事件觸發自動更新。

排程時區為 `Asia/Taipei`。

| 排程 | Cron expression |
|---|---|
| 星期三上午 9 點 | `30,40,50 9 * * 3` |
| 星期三上午 10 點 | `0,10,20,30 10 * * 3` |
| 星期五下午 2 點 | `30,40,50 14 * * 5` |
| 星期五下午 3 點 | `0,10,20,30 15 * * 5` |

若需調整更新頻率，直接修改 cron-job.org 的排程設定即可，不需要修改爬蟲程式。

外部排程使用限定本 Repository 的 Fine-grained Personal Access Token，並授予 Actions 讀寫權限。Token 到期後須重新設定。