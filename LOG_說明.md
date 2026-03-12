# Log 系統使用說明

## 📋 新增的功能

### 1. 自動記錄 Log

程式會自動記錄所有重要資訊到 `logs/` 目錄：

```
logs/
├── collector_20260213.log  # 今天的 log
├── collector_20260212.log  # 昨天的 log
└── ...
```

**記錄的內容包括**：
- ✅ 執行開始/結束時間
- ✅ 系統資源狀態（記憶體、CPU）
- ✅ 瀏覽器啟動/關閉
- ✅ 每個步驟的執行狀態
- ✅ 錯誤訊息和完整 traceback
- ✅ 收集到的貼文和留言數量

### 2. Log 等級

- `[INFO]`：一般資訊（正常執行流程）
- `[WARNING]`：警告訊息（不影響執行但需注意）
- `[ERROR]`：錯誤訊息（某個步驟失敗）

### 3. 系統資源監控

每次執行時會記錄：
```
系統資源狀態
  記憶體使用: 45% (512MB / 1024MB)
  可用記憶體: 512MB
  CPU 使用率: 23%
```

## 🔍 如何查看 Log

### 方法一：使用查看工具（推薦）

```bash
cd /home/ubuntu/threads-scraper
bash view_logs.sh
```

選單功能：
1. 查看最新 50 行
2. 查看全部 log
3. 只看錯誤訊息
4. 只看警告訊息
5. 搜尋關鍵字
6. 即時監看（適合看正在執行的收集）
7. 查看系統資源記錄

### 方法二：直接查看檔案

```bash
# 查看今天的 log（最新 50 行）
tail -n 50 logs/collector_$(date +%Y%m%d).log

# 即時監看（執行中）
tail -f logs/collector_$(date +%Y%m%d).log

# 只看錯誤
grep "\[ERROR\]" logs/collector_$(date +%Y%m%d).log

# 搜尋關鍵字
grep "記憶體" logs/collector_$(date +%Y%m%d).log
```

## 🐛 常見問題診斷

### 問題 1: 程式當機

**查看方式**：
```bash
grep -A 5 "\[ERROR\]" logs/collector_$(date +%Y%m%d).log
```

**常見原因**：
- 記憶體不足 → 看到 "MemoryError" 或記憶體使用 >90%
- 瀏覽器啟動失敗 → 看到 "瀏覽器啟動失敗"
- 網路超時 → 看到 "Timeout" 或 "Connection"

### 問題 2: 收集不到留言

**查看方式**：
```bash
grep "留言收集" logs/collector_$(date +%Y%m%d).log
```

**看什麼**：
- 成功/失敗的數量
- 具體是哪些貼文失敗
- 錯誤訊息

### 問題 3: 系統資源問題

**查看方式**：
```bash
grep "系統資源\|記憶體\|CPU" logs/collector_$(date +%Y%m%d).log
```

**警戒值**：
- 記憶體使用 >80%：需要優化或升級
- CPU 使用率 >90%：系統負載過高

## 📊 Log 範例

正常執行的 log：
```
2026-02-13 10:00:01 [INFO] ============================================================
2026-02-13 10:00:01 [INFO] 開始執行收集任務：AI
2026-02-13 10:00:01 [INFO] 參數：limit=50, replies=10, output=output
2026-02-13 10:00:01 [INFO] ============================================================
2026-02-13 10:00:02 [INFO] 系統資源狀態
2026-02-13 10:00:02 [INFO]   記憶體使用: 45% (461MB / 1024MB)
2026-02-13 10:00:02 [INFO]   可用記憶體: 563MB
2026-02-13 10:00:02 [INFO]   CPU 使用率: 12%
2026-02-13 10:00:03 [INFO] 啟動 Chromium 瀏覽器（headless 模式）
2026-02-13 10:00:05 [INFO] 瀏覽器啟動成功
2026-02-13 10:00:05 [INFO] 開啟搜尋頁面: https://www.threads.com/search?q=AI...
2026-02-13 10:00:08 [INFO] 搜尋頁面載入成功
2026-02-13 10:00:45 [INFO] 共取得 50 筆貼文
2026-02-13 10:00:45 [INFO] 開始抓取留言（每篇最多 10 則）
2026-02-13 10:01:20 [INFO] [1/50] @user123: 成功收集 8 則留言
2026-02-13 10:01:45 [INFO] [2/50] @user456: 成功收集 10 則留言
...
2026-02-13 10:15:30 [INFO] 留言收集完成：成功 48 篇，失敗 2 篇
2026-02-13 10:15:31 [INFO] 關閉瀏覽器
2026-02-13 10:15:31 [INFO] 收集完成，總共 50 筆貼文
2026-02-13 10:15:32 [INFO] 結果已儲存至：output/threads_AI_20260213_100001.json
2026-02-13 10:15:33 [INFO] 任務執行完成
```

發生錯誤的 log：
```
2026-02-13 10:00:05 [ERROR] 瀏覽器啟動失敗: Message: Browser closed.
Traceback (most recent call last):
  File "threads_collector.py", line 245, in scrape_with_playwright
    browser = p.chromium.launch(...)
...
```

## 🔧 Cron Job Log

Cron 的執行記錄在：
```bash
/home/ubuntu/scraper.log
```

查看方式：
```bash
# 最新 100 行
tail -n 100 /home/ubuntu/scraper.log

# 即時監看
tail -f /home/ubuntu/scraper.log
```

## 💡 小技巧

### 1. 清理舊 log（節省空間）

```bash
# 刪除 7 天前的 log
find logs/ -name "*.log" -mtime +7 -delete
```

### 2. 匯出今天的錯誤報告

```bash
grep "\[ERROR\]" logs/collector_$(date +%Y%m%d).log > error_report.txt
```

### 3. 統計今天收集了多少貼文

```bash
grep "收集完成：" logs/collector_$(date +%Y%m%d).log
```

### 4. 監控記憶體使用趨勢

```bash
grep "記憶體使用" logs/collector_$(date +%Y%m%d).log
```
