"""
Threads Scraper Profiling Script
分析 CPU 和記憶體使用情況
"""
import cProfile
import pstats
import io
import time
import psutil
import os
from datetime import datetime
from memory_profiler import profile as mem_profile
import tracemalloc


class ScraperProfiler:
    def __init__(self):
        self.process = psutil.Process()
        self.start_time = None
        self.checkpoints = []

    def start(self):
        """開始 profiling"""
        self.start_time = time.time()
        tracemalloc.start()
        print("="*80)
        print("🔍 Threads Scraper Profiling Started")
        print("="*80)
        self.checkpoint("啟動")

    def checkpoint(self, name):
        """記錄檢查點"""
        current_time = time.time()
        elapsed = current_time - self.start_time if self.start_time else 0

        # 記憶體資訊
        mem_info = self.process.memory_info()
        mem_mb = mem_info.rss / 1024 / 1024

        # tracemalloc 資訊
        current, peak = tracemalloc.get_traced_memory()
        current_mb = current / 1024 / 1024
        peak_mb = peak / 1024 / 1024

        # CPU 資訊
        cpu_percent = self.process.cpu_percent(interval=0.1)

        checkpoint_data = {
            "name": name,
            "elapsed_seconds": round(elapsed, 2),
            "memory_rss_mb": round(mem_mb, 2),
            "memory_traced_mb": round(current_mb, 2),
            "memory_peak_mb": round(peak_mb, 2),
            "cpu_percent": round(cpu_percent, 1),
        }

        self.checkpoints.append(checkpoint_data)

        print(f"\n[{name}] @ {elapsed:.1f}s")
        print(f"  記憶體: {mem_mb:.1f} MB (RSS) | {current_mb:.1f} MB (Traced, Peak: {peak_mb:.1f} MB)")
        print(f"  CPU: {cpu_percent:.1f}%")

    def report(self):
        """生成報告"""
        print("\n" + "="*80)
        print("📊 Profiling Report Summary")
        print("="*80)

        if not self.checkpoints:
            print("無檢查點資料")
            return

        print(f"\n{'Checkpoint':<30} {'Time (s)':>10} {'Memory (MB)':>15} {'CPU (%)':>10}")
        print("-"*80)

        for cp in self.checkpoints:
            print(f"{cp['name']:<30} "
                  f"{cp['elapsed_seconds']:>10.2f} "
                  f"{cp['memory_rss_mb']:>15.1f} "
                  f"{cp['cpu_percent']:>10.1f}")

        # 記憶體增長分析
        if len(self.checkpoints) > 1:
            memory_growth = self.checkpoints[-1]['memory_rss_mb'] - self.checkpoints[0]['memory_rss_mb']
            peak_memory = max(cp['memory_peak_mb'] for cp in self.checkpoints)

            print("\n" + "-"*80)
            print(f"記憶體增長: {memory_growth:+.1f} MB")
            print(f"記憶體峰值: {peak_memory:.1f} MB")
            print(f"總執行時間: {self.checkpoints[-1]['elapsed_seconds']:.1f} 秒")

        print("="*80 + "\n")

        tracemalloc.stop()


def profile_threads_collector():
    """Profiling threads_collector 的主要函數"""
    print("準備 profiling threads_collector.py...")

    # 設定環境
    import sys
    sys.path.insert(0, os.path.dirname(__file__))

    # 創建 profiler
    profiler = ScraperProfiler()
    profiler.start()

    # CPU Profiling
    pr = cProfile.Profile()
    pr.enable()

    try:
        # 模擬執行（小規模測試）
        from threads_collector import scrape_with_playwright, resolve_cookies, parse_args

        # 使用測試參數
        class TestArgs:
            keyword = "AI"
            limit = 10  # 小規模測試
            replies = 5
            output = "output"
            interval = 0
            cookies = ""  # 使用 .env 中的 THREADS_COOKIES

        args = TestArgs()
        cookies = resolve_cookies(args)

        profiler.checkpoint("載入模組完成")

        # 執行爬蟲（小規模）
        print("\n開始執行爬蟲（小規模測試：10 篇貼文，每篇 5 則留言）...")
        posts = scrape_with_playwright(args.keyword, cookies, limit=args.limit, max_replies=args.replies)

        profiler.checkpoint("爬蟲執行完成")

        print(f"\n收集到 {len(posts)} 篇貼文")

    except Exception as e:
        print(f"執行失敗: {e}")
        import traceback
        traceback.print_exc()

    finally:
        # 停止 CPU profiling
        pr.disable()

        # 生成 CPU profiling 報告
        print("\n" + "="*80)
        print("🔥 CPU Profiling Report (Top 20 Functions)")
        print("="*80)

        s = io.StringIO()
        ps = pstats.Stats(pr, stream=s).sort_stats('cumulative')
        ps.print_stats(20)
        print(s.getvalue())

        # 生成記憶體報告
        profiler.report()

        # 儲存詳細報告
        report_dir = "profiling_reports"
        os.makedirs(report_dir, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        cpu_report_file = os.path.join(report_dir, f"cpu_profile_{timestamp}.txt")

        with open(cpu_report_file, 'w', encoding='utf-8') as f:
            ps = pstats.Stats(pr, stream=f)
            ps.sort_stats('cumulative')
            ps.print_stats()

        print(f"\n詳細 CPU 報告已儲存: {cpu_report_file}")
        print("="*80 + "\n")


if __name__ == "__main__":
    profile_threads_collector()
