# Threads 主題輿情收集器

從 Threads 蒐集特定主題的貼文，分析大眾看法。

## 快速開始

### 1. 取得 Threads Access Token

1. 前往 https://developers.facebook.com/
2. 建立新的 App（選 **Consumer** 類型）
3. 在 App 後台加入 **Threads API** product
4. 前往 Tools → **Graph API Explorer**
5. 選擇你的 App，勾選 scope：
   - `threads_basic`
   - `threads_read_replies`
   - `threads_manage_insights`（可選，用來看互動數據）
6. 點擊 **Generate Access Token**，用你的 Threads 帳號授權
7. 複製 Token

> ⚠️ 免費 Token 有效期 60 天，可用 Long-Lived Token 延長至 60 天

### 2. 安裝依賴

```bash
pip install -r requirements.txt
```

### 3. 設定 Token

```bash
cp .env.example .env
# 編輯 .env，填入你的 Token
```

或直接用環境變數：
```bash
export THREADS_ACCESS_TOKEN=your_token_here
```

---

## 使用方式

### 搜尋自己帳號的貼文（最穩定）
```bash
python threads_collector.py --keyword "AI"
```

### 搜尋指定帳號
```bash
python threads_collector.py --keyword "台灣" --accounts zuck elonmusk
```

### 使用搜尋 API（需要額外申請權限）
```bash
python threads_collector.py --keyword "AI" --search
```

### 完整參數
```
--keyword / -k    要搜尋的關鍵字（必填）
--accounts / -a   要爬取的帳號（不填用自己）
--limit / -l      每帳號最多抓幾篇（預設 100）
--search / -s     使用搜尋 API
--token / -t      直接傳入 Token
--output / -o     輸出目錄（預設 ./output）
```

---

## 輸出範例

```
=======================================================
  📊 主題分析報告：「AI」
=======================================================
  收集貼文數：47
  整體氛圍  ：正面
  正面 😊   ：23 篇 (48.9%)
  中立 😐   ：18 篇  (38.3%)
  負面 😞   ：6  篇  (12.8%)

  🔑 高頻關聯詞彙：
     科技（12 次）
     未來（9 次）
     工具（7 次）

  🔥 熱門貼文 Top 3：
  1. @username [positive]
     AI 真的太強了，幫我處理了很多事情...
     ❤ 234  💬 45  🔁 12
=======================================================

  💾 完整結果已儲存：./output/threads_AI_20250110_143022.json
```

---

## API 限制說明

| 功能 | 是否需要特殊權限 |
|------|----------------|
| 讀自己的貼文 | 否 |
| 讀回覆 | 否（threads_read_replies）|
| 搜尋公開貼文 | 需申請 threads_search scope |
| 讀他人貼文 | 需要對方帳號授權 |

> Threads API 的公開搜尋功能（類似 Twitter/X API）目前仍在擴展中，
> 完整的公開搜尋需要通過 Meta 的 App Review 申請。
