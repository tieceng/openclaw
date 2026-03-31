#!/bin/bash
MAX_RETRIES=10
RETRY_DELAY=60
RETRY_COUNT=0

while [ $RETRY_COUNT -lt $MAX_RETRIES ]
do
    echo "尝试发布: 第 $((RETRY_COUNT + 1)) 次"
    python3 publish.py
    if [ $? -eq 0 ]; then
        echo "发布成功！"
        exit 0
    fi
    RETRY_COUNT=$((RETRY_COUNT + 1))
    if [ $RETRY_COUNT -lt $MAX_RETRIES ]; then
        echo "发布失败，等待 $RETRY_DELAY 秒后重试..."
        sleep $RETRY_DELAY
    fi
done

echo "发布失败，已重试 $MAX_RETRIES 次"
exit 1
