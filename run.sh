#!/bin/bash
# Keep the poller alive inside one job window (GitHub caps a job at 6h).
END=$(( $(date +%s) + 19800 ))   # 5h30m
while [ $(date +%s) -lt $END ]; do
  timeout 3600 python3 -u bot.py
  echo "bot exited, restarting in 10s..."
  sleep 10
done
