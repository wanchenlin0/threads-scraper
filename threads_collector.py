"""
Threads AI 主題貼文收集器（Playwright 版）
使用方式：
  python threads_collector.py
  python threads_collector.py -k "人工智慧" -l 50
  python threads_collector.py -k "AI" --replies 10
"""

import os
import re
import json
import time
import random
import argparse
import unicodedata
import logging
import traceback
import psutil
from datetime import datetime

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# ── 日誌設定 ─────────────────────────────────────────────────────────────

def setup_logging(log_dir="logs"):
    """設定日誌系統"""
    os.makedirs(log_dir, exist_ok=True)

    # 日誌檔案名稱包含日期
    log_file = os.path.join(log_dir, f"collector_{datetime.now().strftime('%Y%m%d')}.log")

    # 設定格式
    formatter = logging.Formatter(
        '%(asctime)s [%(levelname)s] %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # 檔案處理器
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setFormatter(formatter)

    # 控制台處理器
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    # 設定 logger
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    logger.handlers.clear()
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger

def log_system_info():
    """記錄系統資源狀態"""
    try:
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=1)

        logging.info("=" * 60)
        logging.info("系統資源狀態")
        logging.info(f"  記憶體使用: {memory.percent}% ({memory.used // (1024**2)}MB / {memory.total // (1024**2)}MB)")
        logging.info(f"  可用記憶體: {memory.available // (1024**2)}MB")
        logging.info(f"  CPU 使用率: {cpu_percent}%")
        logging.info("=" * 60)
    except Exception as e:
        logging.warning(f"無法取得系統資訊: {e}")

# ── 解析貼文 ─────────────────────────────────────────────────────────────

def extract_posts_from_html(html):
    posts = []
    seen = set()

    for m in re.finditer(r'"thread_items"\s*:\s*\[', html):
        start = m.end() - 1
        depth, i = 0, start
        while i < len(html):
            if html[i] == '[':
                depth += 1
            elif html[i] == ']':
                depth -= 1
                if depth == 0:
                    break
            i += 1
        try:
            items = json.loads(html[start:i+1])
            for item in items:
                post = item.get("post", {})
                pk = str(post.get("pk", ""))
                if not pk or pk in seen:
                    continue
                seen.add(pk)
                caption = post.get("caption") or {}
                user    = post.get("user") or {}
                posts.append({
                    "id":            pk,
                    "text":          caption.get("text", ""),
                    "timestamp":     post.get("taken_at", ""),
                    "username":      user.get("username", ""),
                    "like_count":    post.get("like_count", 0),
                    "replies_count": post.get("text_post_app_info", {}).get("direct_reply_count", 0),
                    "repost_count":  post.get("text_post_app_info", {}).get("repost_count", 0),
                    "permalink":     f"https://www.threads.com/@{user.get('username','')}/post/{post.get('code','')}",
                    "replies":       [],
                })
        except Exception:
            pass

    return posts


# ── 解析留言 ─────────────────────────────────────────────────────────────

def extract_replies_from_html(html, post_id):
    """從貼文頁面的 HTML 解析留言（排除貼文本身）"""
    replies = []
    seen = set()

    for m in re.finditer(r'"thread_items"\s*:\s*\[', html):
        start = m.end() - 1
        depth, i = 0, start
        while i < len(html):
            if html[i] == '[':
                depth += 1
            elif html[i] == ']':
                depth -= 1
                if depth == 0:
                    break
            i += 1
        try:
            items = json.loads(html[start:i+1])
            for item in items:
                post = item.get("post", {})
                pk = str(post.get("pk", ""))
                if not pk or pk in seen or pk == post_id:
                    continue
                seen.add(pk)
                caption = post.get("caption") or {}
                user    = post.get("user") or {}
                text    = caption.get("text", "").strip()

                # 過濾低品質留言
                if not text or len(text) < 20:
                    continue

                # 過濾垃圾詞
                spam_words = ['抽獎', '加賴', 'line', '私訊', '代購', '免費領', '賺錢', '兼職']
                if any(word in text.lower() for word in spam_words):
                    continue

                # 過濾純表情符號留言（emoji 字符超過 50%）
                emoji_count = sum(1 for c in text if unicodedata.category(c) in ['So', 'Cs'])
                if len(text) > 0 and emoji_count / len(text) > 0.5:
                    continue

                replies.append({
                    "id":         pk,
                    "text":       text,
                    "timestamp":  post.get("taken_at", ""),
                    "username":   user.get("username", ""),
                    "like_count": post.get("like_count", 0),
                })
        except Exception:
            pass

    return replies


def scrape_post_replies(page, post, max_replies=20):
    """用已開啟的 Playwright page 物件抓取單篇貼文的留言"""
    intercepted = []

    def handle_response(response):
        if "graphql" in response.url and response.status == 200:
            try:
                body = response.text()
                if "thread_items" in body:
                    intercepted.append(body)
            except Exception:
                pass

    page.on("response", handle_response)

    try:
        page.goto(post["permalink"], wait_until="domcontentloaded", timeout=30000)

        # 等到網路請求完成（所有留言載入完成）
        try:
            page.wait_for_load_state("networkidle", timeout=10000)
        except Exception:
            logging.warning(f"頁面載入超時，但繼續處理")

        replies = []
        seen = set()

        max_scrolls = max(5, (max_replies + 19) // 20)
        for _ in range(max_scrolls):
            html = page.content()
            batch = extract_replies_from_html(html, post["id"])
            new = [r for r in batch if r["id"] not in seen]
            for r in new:
                seen.add(r["id"])
            replies.extend(new)

            if len(replies) >= max_replies:
                break

            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")

            # 智能等待：等到網路請求完成，最多等 3 秒
            try:
                page.wait_for_load_state("networkidle", timeout=3000)
            except Exception:
                page.wait_for_timeout(500)  # 最少等 0.5 秒

        for body in intercepted:
            batch = extract_replies_from_html(body, post["id"])
            new = [r for r in batch if r["id"] not in seen]
            for r in new:
                seen.add(r["id"])
            replies.extend(new)

        return replies[:max_replies]

    finally:
        page.remove_listener("response", handle_response)


# ── Playwright 爬蟲 ──────────────────────────────────────────────────────

def scrape_with_playwright(keyword, cookies_str, limit=50, max_replies=0):
    from playwright.sync_api import sync_playwright

    logging.info(f"開始收集關鍵字「{keyword}」的貼文（limit={limit}, max_replies={max_replies}）")

    posts = []
    seen  = set()
    intercepted = []

    from urllib.parse import unquote

    def handle_response(response):
        if "graphql" in response.url and response.status == 200:
            try:
                body = response.text()
                if "thread_items" in body:
                    intercepted.append(body)
            except Exception:
                pass

    with sync_playwright() as p:
        logging.info("啟動 Chromium 瀏覽器（headless 模式）")
        try:
            browser = p.chromium.launch(
                headless=True,
                args=[
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-gpu',
                    '--disable-software-rasterizer',
                    '--disable-extensions',
                ]
            )
            logging.info("瀏覽器啟動成功")
        except Exception as e:
            logging.error(f"瀏覽器啟動失敗: {e}")
            logging.error(traceback.format_exc())
            raise

        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/145.0.0.0 Safari/537.36"
            )
        )

        # 設定 cookies
        cookie_list = []
        for part in cookies_str.split(";"):
            part = part.strip()
            if "=" in part:
                k, v = part.split("=", 1)
                cookie_list.append({
                    "name": k.strip(),
                    "value": unquote(v.strip()),
                    "domain": ".threads.com",
                    "path": "/",
                    "sameSite": "Lax",
                })
        context.add_cookies(cookie_list)

        page = context.new_page()
        page.on("response", handle_response)

        search_url = f"https://www.threads.com/search?q={keyword}&serp_type=default"
        logging.info(f"開啟搜尋頁面: {search_url}")
        print(f"  開啟搜尋頁面...")
        try:
            page.goto(search_url, wait_until="domcontentloaded", timeout=30000)
            # 等到網路請求完成（搜尋結果載入完成）
            page.wait_for_load_state("networkidle", timeout=10000)
            logging.info("搜尋頁面載入成功")
        except Exception as e:
            logging.error(f"搜尋頁面載入失敗: {e}")
            raise

        # 滾動頁面以載入更多
        no_new_streak = 0
        for scroll in range(100):
            try:
                html = page.content()
            except Exception:
                break

            batch = extract_posts_from_html(html)
            new = [p for p in batch if p["id"] not in seen]
            for p in new:
                seen.add(p["id"])
            posts.extend(new)

            if new:
                print(f"  滾動 {scroll+1}：+{len(new)} 筆（累計 {len(posts)}）")
                no_new_streak = 0
            else:
                no_new_streak += 1

            if len(posts) >= limit:
                break
            if no_new_streak >= 8:
                break

            try:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            except Exception:
                break

            # 智能等待：等到網路請求完成，最多等 5 秒
            try:
                page.wait_for_load_state("networkidle", timeout=5000)
            except Exception:
                # 如果沒有新的網路請求，就不用等了
                page.wait_for_timeout(500)  # 最少等 0.5 秒

        # 解析攔截到的 GraphQL 回應
        for body in intercepted:
            batch = extract_posts_from_html(body)
            new = [p for p in batch if p["id"] not in seen]
            for p in new:
                seen.add(p["id"])
            posts.extend(new)

        logging.info(f"共取得 {len(posts)} 筆貼文")
        print(f"  共取得 {len(posts)} 筆")

        # 抓留言
        if max_replies > 0 and posts:
            logging.info(f"開始抓取留言（每篇最多 {max_replies} 則）")
            print(f"\n  開始抓取留言（每篇最多 {max_replies} 則）...")
            reply_page = context.new_page()
            success_count = 0
            fail_count = 0
            for idx, post in enumerate(posts[:limit], 1):
                print(f"  [{idx}/{min(len(posts), limit)}] 抓取 @{post['username']} 的留言...", end=" ", flush=True)
                try:
                    post["replies"] = scrape_post_replies(reply_page, post, max_replies)
                    print(f"{len(post['replies'])} 則")
                    logging.info(f"[{idx}/{min(len(posts), limit)}] @{post['username']}: 成功收集 {len(post['replies'])} 則留言")
                    success_count += 1
                except Exception as e:
                    print(f"失敗（{e}）")
                    logging.error(f"[{idx}/{min(len(posts), limit)}] @{post['username']}: 留言收集失敗 - {e}")
                    logging.error(traceback.format_exc())
                    post["replies"] = []
                    fail_count += 1
                if idx < min(len(posts), limit):
                    delay = random.uniform(3, 6)
                    print(f"  等待 {delay:.1f} 秒...")
                    time.sleep(delay)
            reply_page.close()
            logging.info(f"留言收集完成：成功 {success_count} 篇，失敗 {fail_count} 篇")

        logging.info("關閉瀏覽器")
        browser.close()

    logging.info(f"收集完成，總共 {len(posts[:limit])} 筆貼文")
    return posts[:limit]


# ── 顯示與儲存 ────────────────────────────────────────────────────────────

def print_posts(posts):
    for i, p in enumerate(posts, 1):
        ts = p.get("timestamp", "")
        if isinstance(ts, int):
            ts = datetime.fromtimestamp(ts).strftime("%Y-%m-%d")
        print(f"\n[{i}] @{p.get('username', '?')} | {str(ts)[:10]}")
        print(f"    {(p.get('text') or '').strip()}")
        print(
            f"    ❤ {p.get('like_count', 0)}  "
            f"💬 {p.get('replies_count', 0)}  "
            f"🔁 {p.get('repost_count', 0)}"
        )
        if p.get("permalink"):
            print(f"    🔗 {p['permalink']}")
        replies = p.get("replies") or []
        if replies:
            print(f"    ── 留言 ({len(replies)} 則) ──")
            for r in replies:
                snippet = (r.get("text") or "").strip().replace("\n", " ")[:80]
                print(f"       @{r.get('username', '?')}: {snippet}")


def print_summary(posts, keyword):
    total = len(posts)
    total_likes = sum(p.get("like_count", 0) or 0 for p in posts)
    top3 = sorted(posts, key=lambda p: p.get("like_count", 0) or 0, reverse=True)[:3]

    sep = "=" * 55
    print(f"\n{sep}")
    print(f"  主題收集報告：「{keyword}」")
    print(sep)
    print(f"  收集貼文數：{total}")
    print(f"  總按讚數  ：{total_likes}")

    if top3:
        print(f"\n  熱門貼文 Top {len(top3)}：")
        for i, p in enumerate(top3, 1):
            snippet = (p.get("text") or "").strip().replace("\n", " ")[:80]
            trail = "..." if len((p.get("text") or "")) > 80 else ""
            print(f"  {i}. @{p.get('username', '?')}")
            print(f"     {snippet}{trail}")
            print(
                f"     ❤ {p.get('like_count', 0)}  "
                f"💬 {p.get('replies_count', 0)}  "
                f"🔁 {p.get('repost_count', 0)}"
            )
    print(sep)


def save(posts, keyword, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(output_dir, f"threads_{keyword}_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(posts, f, ensure_ascii=False, indent=2)
    print(f"\n  完整結果已儲存：{path}")
    return path


# ── 主程式 ───────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(description="Threads 主題貼文收集器")
    parser.add_argument("--keyword",  "-k", default="AI",    help="搜尋關鍵字（預設：AI）")
    parser.add_argument("--limit",    "-l", type=int, default=50, help="每次最多抓幾篇（預設 50）")
    parser.add_argument("--cookies",  "-c", default="",      help="瀏覽器 Cookie 字串")
    parser.add_argument("--output",   "-o", default="output", help="輸出目錄（預設 ./output）")
    parser.add_argument("--interval", "-i", type=int, default=0,
                        help="自動重複間隔（分鐘），0 表示只執行一次")
    parser.add_argument("--replies",  "-r", type=int, default=0,
                        help="每篇貼文最多抓幾則留言（預設 0 = 不抓留言）")
    return parser.parse_args()


def resolve_cookies(args):
    c = args.cookies or os.getenv("THREADS_COOKIES", "")
    if not c:
        raise SystemExit(
            "請在 .env 加入：THREADS_COOKIES=你的cookie字串"
        )
    return c


AI_KEYWORDS = [
    "AI", "人工智慧", "ChatGPT", "Gemini", "機器學習",
    "大語言模型", "LLM", "生成式AI", "Claude", "Copilot",
]

TAIPEI_KEYWORDS = [
    "台北", "台北市", "信義區", "大安區", "中山區",
    "東區", "西門", "內湖", "士林", "北投",
]

TOPIC_KEYWORDS = {
    "AI":   AI_KEYWORDS,
    "台北市": TAIPEI_KEYWORDS,
}


def run_once(args, cookies):
    keyword = args.keyword

    logging.info("=" * 60)
    logging.info(f"開始執行收集任務：{keyword}")
    logging.info(f"參數：limit={args.limit}, replies={args.replies}, output={args.output}")
    logging.info("=" * 60)
    log_system_info()

    if keyword in TOPIC_KEYWORDS:
        keywords = TOPIC_KEYWORDS[keyword]
        logging.info(f"多關鍵字模式（{keyword}）：{', '.join(keywords)}")
        print(f"多關鍵字模式（{keyword}）：{', '.join(keywords)}")
    else:
        keywords = [keyword]
        logging.info(f"搜尋主題：{keyword}")
        print(f"搜尋主題：{keyword}")

    print("啟動瀏覽器...")

    all_posts = []
    seen_ids  = set()
    per_kw    = max(30, args.limit // len(keywords))

    for kw in keywords:
        logging.info(f"處理關鍵字：{kw}")
        print(f"\n── 搜尋「{kw}」──")
        try:
            batch = scrape_with_playwright(kw, cookies, limit=per_kw, max_replies=args.replies)
        except Exception as e:
            logging.error(f"關鍵字「{kw}」收集失敗: {e}")
            logging.error(traceback.format_exc())
            print(f"  失敗：{e}，跳過")
            continue
        new = [p for p in batch if p["id"] not in seen_ids]
        for p in new:
            seen_ids.add(p["id"])
        all_posts.extend(new)
        print(f"  新增 {len(new)} 筆（總計 {len(all_posts)}）")

        if len(all_posts) >= args.limit:
            break

    if not all_posts:
        logging.warning("沒有找到相關貼文")
        print("沒有找到相關貼文")
        return

    total_replies = sum(len(p.get("replies", [])) for p in all_posts)
    logging.info(f"收集完成：{len(all_posts)} 篇貼文，{total_replies} 則留言")

    print_posts(all_posts)
    print_summary(all_posts, keyword)
    output_file = save(all_posts, keyword, args.output)
    logging.info(f"結果已儲存至：{output_file}")
    log_system_info()
    logging.info("任務執行完成")
    logging.info("=" * 60)


def main():
    args = parse_args()
    setup_logging()  # 初始化日誌系統
    cookies = resolve_cookies(args)

    logging.info("Threads 收集器啟動")
    logging.info(f"Python PID: {os.getpid()}")

    if args.interval > 0:
        round_num = 1
        print(f"排程模式：每 {args.interval} 分鐘執行一次（Ctrl+C 停止）")
        while True:
            print(f"\n{'='*55}")
            print(f"  第 {round_num} 次執行｜{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
            print(f"{'='*55}")
            try:
                run_once(args, cookies)
            except Exception as e:
                print(f"執行失敗：{e}")
            round_num += 1
            print(f"\n下次執行時間：{datetime.now().strftime('%H:%M')} + {args.interval} 分鐘後")
            print("等待中...（Ctrl+C 可停止）")
            time.sleep(args.interval * 60)
    else:
        run_once(args, cookies)


if __name__ == "__main__":
    main()
