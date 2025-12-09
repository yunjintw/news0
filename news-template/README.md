# 新聞聚合系統

自動抓取 27 個國際新聞來源，轉換為繁體中文，部署到 GitHub Pages。

## 功能

- 每 6 小時自動抓取新聞
- 簡體中文自動轉繁體（OpenCC）
- 非中文內容使用 GPT-4o-mini 翻譯
- 自動部署到 GitHub Pages
- 月份自動存檔

## 新聞來源（27 個）

### 國際媒體
- BBC 中文、紐約時報、德國之聲、法國國際廣播
- 路透社、金融時報、半島電視台
- 美國之音、自由亞洲電台、俄羅斯衛星通訊社

### 日韓媒體
- 共同社、朝日新聞、日經中文、朝鮮日報

### 台灣媒體
- 中央社（全文版 + 分類版）

### 香港媒體
- RTHK（港聞、國際、兩岸、財經）

### 新加坡媒體
- 聯合早報

## 設定步驟

### 1. 建立 GitHub Repository

在 GitHub 建立新的 repo，名稱建議為 `news`。

### 2. 上傳檔案

將此目錄的所有檔案上傳到新 repo。

### 3. 設定 OpenAI API Key

1. 進入 repo 的 Settings → Secrets and variables → Actions
2. 點擊 "New repository secret"
3. 名稱填入 `OPENAI_API_KEY`
4. 值填入你的 OpenAI API Key

### 4. 啟用 GitHub Pages

1. 進入 Settings → Pages
2. Source 選擇 "GitHub Actions"

### 5. 啟用 GitHub Actions

1. 進入 Actions 頁籤
2. 點擊 "I understand my workflows, go ahead and enable them"
3. 可以手動執行 "Fetch News" workflow 測試

## 本地開發

```bash
# 安裝 Python 依賴
pip install -r scripts/requirements.txt

# 安裝 Jekyll
gem install bundler jekyll
bundle install

# 抓取新聞
export OPENAI_API_KEY="your-api-key"
python scripts/fetch_news.py

# 本地預覽
bundle exec jekyll serve
# 開啟 http://localhost:4000/news/
```

## 目錄結構

```
news/
├── _config.yml          # Jekyll 設定
├── _data/
│   └── sources.yml      # 新聞來源設定
├── _layouts/            # 頁面模板
├── _posts/              # 新聞文章（自動產生）
├── assets/css/          # 樣式
├── scripts/
│   ├── fetch_news.py    # 抓取腳本
│   ├── archive_monthly.py  # 存檔腳本
│   └── requirements.txt
├── .github/workflows/
│   ├── fetch-news.yml   # 自動抓取
│   └── archive-monthly.yml  # 月份存檔
└── index.html           # 首頁
```

## 自訂設定

### 修改抓取頻率

編輯 `.github/workflows/fetch-news.yml`:

```yaml
schedule:
  - cron: '0 */4 * * *'  # 改為每 4 小時
```

### 新增/移除來源

編輯 `_data/sources.yml`，格式：

```yaml
- id: example
  name: 範例新聞
  rss: https://example.com/rss.xml
  lang: zh-CN  # zh-TW, zh-CN, en, ja, etc.
  category: international
```

## 費用估算

| 項目 | 費用 |
|------|------|
| GitHub Actions | 免費 |
| GitHub Pages | 免費 |
| OpenCC 簡轉繁 | 免費 |
| GPT-4o-mini 翻譯 | ~$5/月 |

## 授權

MIT License
