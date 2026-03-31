#!/bin/bash

# 配置参数
IMG_DIR="/Users/tiechenglong/.openclaw/workspace/generated_images/20260324092952"
AUDIO_DIR="/Users/tiechenglong/.openclaw/workspace/audio"
BGM_FILE="/Users/tiechenglong/.openclaw/workspace/audio/bgm/nikitakondrashev-piano-438549.mp3"
OUTPUT_DIR="/Users/tiechenglong/.openclaw/workspace/video-output/2026-03-24"
OUTPUT_FILE="${OUTPUT_DIR}/20260324092800_播种与收获.mp4"
TRANSITION_DURATION=0.25
EXTRA_LAST_FRAME=0.5

# 创建输出目录
mkdir -p "${OUTPUT_DIR}"

# 计算每个片段的时长
DUR1=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_1.mp3")
DUR2=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_2.mp3")
DUR3=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_3.mp3")
DUR4=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_4.mp3")
DUR5=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_5.mp3")
DUR6=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_6.mp3")
DUR7=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${AUDIO_DIR}/scene_7.mp3")

# 每个片段实际显示时长 = 音频时长 + 转场时长
TOTAL_DUR=$(echo "$DUR1 + $DUR2 + $DUR3 + $DUR4 + $DUR5 + $DUR6 + $DUR7 + $EXTRA_LAST_FRAME" | bc)
OFFSET1=$DUR1
OFFSET2=$(echo "$DUR1 + $DUR2" | bc)
OFFSET3=$(echo "$DUR1 + $DUR2 + $DUR3" | bc)
OFFSET4=$(echo "$DUR1 + $DUR2 + $DUR3 + $DUR4" | bc)
OFFSET5=$(echo "$DUR1 + $DUR2 + $DUR3 + $DUR4 + $DUR5" | bc)
OFFSET6=$(echo "$DUR1 + $DUR2 + $DUR3 + $DUR4 + $DUR5 + $DUR6" | bc)
BGM_FADE_START=$(echo "$TOTAL_DUR - 2" | bc)

# 生成FFmpeg命令
ffmpeg -y \
  -loop 1 -t $(echo "$DUR1 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/001.png" \
  -loop 1 -t $(echo "$DUR2 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/002.png" \
  -loop 1 -t $(echo "$DUR3 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/003.png" \
  -loop 1 -t $(echo "$DUR4 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/004.png" \
  -loop 1 -t $(echo "$DUR5 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/005.png" \
  -loop 1 -t $(echo "$DUR6 + $TRANSITION_DURATION" | bc) -i "${IMG_DIR}/006.png" \
  -loop 1 -t $(echo "$DUR7 + $TRANSITION_DURATION + $EXTRA_LAST_FRAME" | bc) -i "${IMG_DIR}/007.png" \
  -i "${AUDIO_DIR}/scene_1.mp3" \
  -i "${AUDIO_DIR}/scene_2.mp3" \
  -i "${AUDIO_DIR}/scene_3.mp3" \
  -i "${AUDIO_DIR}/scene_4.mp3" \
  -i "${AUDIO_DIR}/scene_5.mp3" \
  -i "${AUDIO_DIR}/scene_6.mp3" \
  -i "${AUDIO_DIR}/scene_7.mp3" \
  -i "${BGM_FILE}" \
  -filter_complex " \
    [0:v]settb=AVTB,setpts=PTS-STARTPTS[v0]; \
    [1:v]settb=AVTB,setpts=PTS-STARTPTS[v1]; \
    [2:v]settb=AVTB,setpts=PTS-STARTPTS[v2]; \
    [3:v]settb=AVTB,setpts=PTS-STARTPTS[v3]; \
    [4:v]settb=AVTB,setpts=PTS-STARTPTS[v4]; \
    [5:v]settb=AVTB,setpts=PTS-STARTPTS[v5]; \
    [6:v]settb=AVTB,setpts=PTS-STARTPTS[v6]; \
    [v0][v1]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET1}[v01]; \
    [v01][v2]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET2}[v02]; \
    [v02][v3]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET3}[v03]; \
    [v03][v4]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET4}[v04]; \
    [v04][v5]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET5}[v05]; \
    [v05][v6]xfade=transition=fade:duration=${TRANSITION_DURATION}:offset=${OFFSET6}[v]; \
    [7:a][8:a][9:a][10:a][11:a][12:a][13:a]concat=n=7:v=0:a=1[voice]; \
    [14:a]volume=0.3,afade=t=out:st=${BGM_FADE_START}:d=2[bgm]; \
    [voice]volume=0.7[voice_adj]; \
    [voice_adj][bgm]amix=inputs=2:duration=first[a] \
  " \
  -map "[v]" -map "[a]" \
  -c:v libx264 -b:v 10M -pix_fmt yuv420p \
  -c:a aac -b:a 192k \
  -t "${TOTAL_DUR}" \
  "${OUTPUT_FILE}"

echo "视频生成完成：${OUTPUT_FILE}"
VIDEO_DUR=$(ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 "${OUTPUT_FILE}")
echo "视频时长：${VIDEO_DUR} 秒"
VOICE_DUR=$(echo "$DUR1 + $DUR2 + $DUR3 + $DUR4 + $DUR5 + $DUR6 + $DUR7" | bc)
echo "总配音时长：${VOICE_DUR} 秒"

# 校验视频时长是否大于等于配音时长
if (( $(echo "$VIDEO_DUR >= $VOICE_DUR" | bc -l) )); then
  echo "✅ 视频时长校验通过"
else
  echo "❌ 视频时长校验失败，重新生成..."
  rm -f "${OUTPUT_FILE}"
  exit 1
fi
