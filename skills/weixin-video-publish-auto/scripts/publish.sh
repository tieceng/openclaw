#!/bin/bash
#
# 微信视频号发布包装脚本
# 用于 OpenClaw 定时任务调用
#

# 获取参数
VIDEO_PATH="$1"
TITLE="$2"
DESCRIPTION="$3"

# 检查参数
if [ -z "$VIDEO_PATH" ] || [ -z "$TITLE" ] || [ -z "$DESCRIPTION" ]; then
    echo "用法: $0 <视频路径> <标题> <描述>"
    exit 1
fi

# 检查视频文件
if [ ! -f "$VIDEO_PATH" ]; then
    echo "错误: 视频文件不存在: $VIDEO_PATH"
    exit 1
fi

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# 运行发布脚本
echo "开始发布到微信视频号..."
echo "视频: $VIDEO_PATH"
echo "标题: $TITLE"
echo ""

python3 "$SCRIPT_DIR/weixin_publish.py" "$VIDEO_PATH" "$TITLE" "$DESCRIPTION"

exit $?
