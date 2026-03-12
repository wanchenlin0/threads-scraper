#!/bin/bash
# Log 查看工具

LOG_DIR="logs"
TODAY=$(date +%Y%m%d)
TODAY_LOG="${LOG_DIR}/collector_${TODAY}.log"

echo "=========================================="
echo "Threads 收集器 - Log 查看工具"
echo "=========================================="
echo ""

# 檢查今天的 log 是否存在
if [ -f "$TODAY_LOG" ]; then
    echo "📄 今天的 log: $TODAY_LOG"
    echo ""

    # 選單
    echo "請選擇操作："
    echo "  1) 查看最新 50 行"
    echo "  2) 查看全部 log"
    echo "  3) 只看錯誤訊息 (ERROR)"
    echo "  4) 只看警告訊息 (WARNING)"
    echo "  5) 搜尋關鍵字"
    echo "  6) 即時監看 (tail -f)"
    echo "  7) 查看系統資源記錄"
    echo ""
    read -p "選擇 (1-7): " choice

    case $choice in
        1)
            tail -n 50 "$TODAY_LOG"
            ;;
        2)
            less "$TODAY_LOG"
            ;;
        3)
            grep "\[ERROR\]" "$TODAY_LOG" | less
            ;;
        4)
            grep "\[WARNING\]" "$TODAY_LOG" | less
            ;;
        5)
            read -p "請輸入關鍵字: " keyword
            grep -i "$keyword" "$TODAY_LOG" | less
            ;;
        6)
            tail -f "$TODAY_LOG"
            ;;
        7)
            grep "系統資源\|記憶體\|CPU" "$TODAY_LOG" | less
            ;;
        *)
            echo "無效選擇"
            ;;
    esac
else
    echo "❌ 找不到今天的 log 檔案"
    echo ""
    echo "可用的 log 檔案："
    ls -lh "$LOG_DIR"/*.log 2>/dev/null || echo "沒有任何 log 檔案"
fi
