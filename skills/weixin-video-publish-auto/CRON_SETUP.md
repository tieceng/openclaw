# 微信视频号自动发布定时任务配置示例

## 方式一：使用 cron 定时任务

### 1. 添加每日自动发布任务

```bash
# 编辑 crontab
crontab -e

# 添加以下行（每天上午9点执行）
0 9 * * * cd /Users/tiechenglong/.openclaw/workspace && /Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts/publish.sh /path/to/video.mp4 "标题" "描述 #话题"
```

### 2. 使用 OpenClaw cron 工具添加任务

```javascript
// 添加每日自动发布任务
cron.add({
  name: "每日视频号发布",
  schedule: { kind: "cron", expr: "0 9 * * *", tz: "Asia/Shanghai" },
  payload: {
    kind: "systemEvent",
    text: "执行视频号自动发布: /Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts/publish.sh $(ls -1 video-output/$(date +%Y-%m-%d)/*.mp4 | head -1) '自动标题' '自动描述 #励志'"
  },
  sessionTarget: "main"
})
```

## 方式二：在流水线中集成

```bash
#!/bin/bash
# 短视频全自动发布流水线 - 集成视频号发布

# ... 前置流程、配音、配图、合成 ...

# 视频合成完成后自动发布
VIDEO_FILE="video-output/$(date +%Y-%m-%d)/$(timestamp)_主题.mp4"
TITLE="从文案提取的标题"
DESC="完整文案 #励志 #正能量"

# 调用发布脚本
/Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts/publish.sh \
    "$VIDEO_FILE" \
    "$TITLE" \
    "$DESC"

# 检查发布结果
if [ $? -eq 0 ]; then
    echo "✅ 发布成功"
else
    echo "❌ 发布失败，等待重试..."
    sleep 60
    # 重试逻辑...
fi

# ... 归档流程 ...
```

## 方式三：Python 直接调用

```python
import asyncio
import sys
sys.path.insert(0, '/Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts')

from weixin_publish import WeixinVideoPublisher

async def publish_video(video_path, title, description):
    publisher = WeixinVideoPublisher()
    success, message = await publisher.run(video_path, title, description)
    return success, message

# 使用
result = asyncio.run(publish_video(
    "/path/to/video.mp4",
    "视频标题",
    "视频描述 #话题"
))
print(result)
```

## 环境要求

1. **Python 依赖**:
   ```bash
   pip install playwright
   python -m playwright install chromium
   ```

2. **浏览器状态**:
   - OpenClaw 浏览器必须已启动
   - 视频号助手必须已登录
   - CDP 端口默认可用 (18800)

3. **视频要求**:
   - 格式: MP4
   - 大小: 不超过 2GB
   - 分辨率: 建议 720p 及以上

## 故障处理

### 发布失败自动重试

```bash
#!/bin/bash
# 带重试机制的发布脚本

VIDEO_PATH="$1"
TITLE="$2"
DESCRIPTION="$3"
MAX_RETRIES=10
RETRY_DELAY=60

for i in $(seq 1 $MAX_RETRIES); do
    echo "尝试 $i/$MAX_RETRIES..."
    
    /Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts/publish.sh \
        "$VIDEO_PATH" "$TITLE" "$DESCRIPTION"
    
    if [ $? -eq 0 ]; then
        echo "✅ 发布成功"
        exit 0
    fi
    
    echo "❌ 失败，${RETRY_DELAY}秒后重试..."
    sleep $RETRY_DELAY
done

echo "❌ 达到最大重试次数，发布失败"
exit 1
```

## 日志记录

```bash
# 添加日志记录
LOG_FILE="/Users/tiechenglong/.openclaw/workspace/logs/publish_$(date +%Y%m%d).log"

/Users/tiechenglong/.openclaw/workspace/skills/weixin-video-publish-auto/scripts/publish.sh \
    "$VIDEO_PATH" "$TITLE" "$DESCRIPTION" 2>&1 | tee -a "$LOG_FILE"
```
