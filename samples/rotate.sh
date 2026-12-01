#!/bin/bash
# 日志按天切分并保留 30 天
LOG_DIR="/var/log/netops"
KEEP_DAYS=30

for file in "$LOG_DIR"/*.log; do
  [ -e "$file" ] || continue
  gzip -c "$file" > "$file.$(date +%Y%m%d).gz"
  : > "$file"
done

find "$LOG_DIR" -name '*.gz' -mtime +$KEEP_DAYS -delete
echo "rotate done: $(date '+%F %T')"
