#!/usr/bin/env bash
set -e

WORKDIR="/workspaces/sturdy-parakeet"
PYTHON_EXECUTABLE="$(command -v python3)"
CRONTAB_FILE="$(mktemp)"

cat > "$CRONTAB_FILE" <<'EOF'
# 每日收集新闻
10 0 * * * cd /workspaces/sturdy-parakeet && /usr/bin/env python3 news_collector.py collect >> /workspaces/sturdy-parakeet/logs/collect.log 2>&1
# 每周一 08:00 发送报告
0 8 * * 1 cd /workspaces/sturdy-parakeet && /usr/bin/env python3 news_collector.py report --send-email >> /workspaces/sturdy-parakeet/logs/report.log 2>&1
EOF

crontab "$CRONTAB_FILE"
rm -f "$CRONTAB_FILE"
echo "已安装 cron 任务。"
