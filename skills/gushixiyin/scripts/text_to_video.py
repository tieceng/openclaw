#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
故事新意解读 - 文生视频生成器

功能流程：
1. 输入故事文案（童话/神话/历史故事/民间传说等，支持结构化物料）
2. 调用大模型（doubao-seed-2-0-pro-260215）生成承前启后的故事，并拆分为 4-5 个分镜
3. 为每个分镜调用 mproxy（Doubao-Seedance-2.0-260128）生成对应视频片段
   - 视频提示词中追加旁白文案（用引号包裹），由模型生成与画面同步的声音（generate_audio=true）
   - 后续分镜以上一个视频的尾帧作为参考首帧，实现连续视频效果
4. 使用 ffmpeg 将多个视频片段合成为一个完整视频

使用示例:
    python text_to_video.py "灰姑娘"
    python text_to_video.py "故事原意：灰姑娘——逆境中的坚持。故事比喻：等待机会的人。现代转折：你以为努力就够了，其实你还需要一双合适的鞋。当代启示：机会不是等来的，是穿对鞋走出来的。"
    python text_to_video.py --prompt "嫦娥奔月" --output my_video.mp4 --ratio 9:16
"""

import argparse
import base64
import json
import logging
import math
import os
import random
import re
import struct
import subprocess
import sys
import time
import wave
from datetime import datetime
from pathlib import Path

import requests
from volcenginesdkarkruntime import Ark

# ─────────────────────────────────────────────
# 日志配置
# ─────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# 大模型配置（参照 chengyuxiyin/scripts/text_to_images.py）
# ─────────────────────────────────────────────
ARK_CLIENT = Ark(
    base_url="https://ark.cn-beijing.volces.com/api/v3",
    api_key="c446b140-ad42-4ce3-90fe-c7f8210fc83c",
)
LLM_MODEL = "doubao-seed-2-0-pro-260215"

# ─────────────────────────────────────────────
# 视频生成配置（参照 seedance_video/scripts/seedance_video.py）
# ─────────────────────────────────────────────
MPROXY_URL = "http://10.185.34.96:10011/llm/generate"
MODEL_TYPE = "volcengine"
VIDEO_MODEL_ID = "Doubao-Seedance-2.0-260128"

# ─────────────────────────────────────────────
# 默认参数
# ─────────────────────────────────────────────
DEFAULT_RATIO = "9:16"
DEFAULT_DURATION = 5          # 每个分镜视频时长（秒），支持 5-10 秒
DEFAULT_POLL_INTERVAL = 10
DEFAULT_OUTPUT = "output.mp4"
BASE_OUTPUT_DIR = "/Users/tiechenglong/.openclaw/workspace/video_output"

# BGM 目录（随机挑选一首作为背景音乐）
BGM_DIR = Path("/Users/tiechenglong/.openclaw/workspace/audio/bgm")
BGM_VOLUME = 0.15   # BGM 音量（相对于配音音量的比例，15%）

# ─────────────────────────────────────────────
# TTS 配音配置（调用微博 CosyVoice）
# ─────────────────────────────────────────────
TTS_URL = "http://mproxy.search.weibo.com/llm/generate"
TTS_MODEL = "cosyvoice-v3-flash"
TTS_AVAILABLE_VOICES = [
    "longlaobo_v3",    # 特质：沧桑岁月爷
]

# 视频时长配置（t2v 模式用 duration 控制时长，单位秒）
DURATION_MIN = 4    # 最短视频时长（秒）
DURATION_MAX = 15   # 最长视频时长（秒）

# 反向指数退避参数（与 seedance_video 保持一致）
BACKOFF_INITIAL = 120   # 初始等待时间（秒），视频生成约需 2 分钟
BACKOFF_MIN = 10        # 最小等待时间（秒）
BACKOFF_FACTOR = 0.75   # 每次轮询后等待时间乘以该系数（逐渐缩短）

# 分镜类型标签（故事新意结构）
SHOT_TYPES = {
    "hook": "反转开场",
    "story": "故事还原",
    "reframe": "新解读爆点",
    "punchline": "金句收尾",
    "modern": "现代映射",
}


# ═══════════════════════════════════════════════
# 第一步：大模型生成分镜故事
# ═══════════════════════════════════════════════

def split_story_by_llm(text: str, include_modern: bool = True) -> list:
    """
    调用大模型（doubao-seed-2-0-pro-260215）将故事物料拆分为承前启后的分镜故事列表。

    每个分镜包含：
    - shot_type: 分镜类型（hook/story/reframe/punchline/modern）
    - display_text: 画面上显示的文案
    - video_prompt: 用于文生视频的英文提示词（描述动态画面）
    - narration: 旁白/配音文案

    Args:
        text: 故事结构化物料或普通故事文案
        include_modern: 是否包含第5个"现代映射"分镜

    Returns:
        list: 分镜列表，每个元素为 dict
    """
    logger.info(f"开始生成分镜故事，输入: {text[:80]}...")

    modern_shot_instruction = """
⑤ 【modern - 现代映射（强传播，推荐）】：
- 蹭热点嫁接：把故事和当下热门话题结合（如"内卷"→西西弗斯，"躺平"→睡美人，"PUA"→灰姑娘）
- display_text：在今天，这叫【现代热词】（≤15字）
- video_prompt：modern urban daily life scene, ordinary person in relatable situation, cinematic style, smooth camera movement, 9:16 vertical video
- narration：现代场景旁白（≤30字）
- ⚠️ 严禁出现：上下级关系、社交媒体/点赞/评论等词汇
""" if include_modern else ""

    prompt = f"""你是一个专业的短视频爆款文案策划师，擅长将童话/神话/历史故事/民间传说改造成"颠覆认知"类爆款视频内容。

核心理念：**让观众产生强烈认知冲突**，觉得"这个故事我从来没真正读懂过"。

【⚠️ 输入物料识别规则】：
如果输入包含结构化字段（"故事原意"、"故事比喻"、"现代转折"、"当代启示"），
请直接从这些字段提炼各分镜内容，保留原物料的核心观点和语气：
- 故事原意 → story（故事还原）分镜
- 故事比喻 → reframe（新解读爆点）分镜
- 现代转折 → modern（现代映射）分镜
- 当代启示 → punchline（金句收尾）分镜
- hook（反转开场）：从所有字段提炼最具冲击力的核心矛盾

如果输入是普通故事文案，则按正常流程创作所有分镜。

【重要】：各分镜之间必须形成承前启后的叙事连贯性，像一个完整的短视频故事。

【故事新意分镜模板（4-5个视频片段，抖音黄金法则）】：

① 【hook - 反转开场（0-3秒）】：
- display_text：核心故事名/主题词 + 颠覆性引导句（两行，用"\\n"分隔，≤15字/行）
- video_prompt：英文视频提示词，描述与故事对应的核心场景动态画面，强视觉冲击，戏剧性构图，插画动画风格，镜头推进或环绕
  * 示例："Cinderella standing alone in a grand ballroom, glass slipper glowing, dramatic cinematic shot, fairy tale illustration style, camera slowly zooming in, 9:16 vertical video"
  * ⚠️ 必须是动态场景，有镜头运动，不能是静态画面
- narration：旁白文案（≤25字，制造悬念，引导观众继续看）

② 【story - 故事还原（3-15秒）】：
- display_text：故事中被忽略的关键细节（≤20字，让人恍然大悟）
- video_prompt：英文视频提示词，描述故事的关键场景动态画面，经典童话/神话风格，叙事性构图，镜头缓慢移动
- narration：旁白文案（≤40字，讲述原故事+关键细节）

③ 【reframe - 新解读爆点（15-25秒）】：
- display_text：颠覆性新解读金句（≤20字，直接点破真相）
- video_prompt：英文视频提示词，描述真相揭示的象征性场景，对比幻想与现实，戏剧性光影，情感冲击力强
- narration：旁白文案（≤40字，给出颠覆性新解读）

④ 【punchline - 金句收尾（25-30秒）】：
- display_text：终极金句（≤20字，让人想截图，引导互动）
- video_prompt：英文视频提示词，描述单人聚光灯场景或象征性画面，情感共鸣，收尾感强
- narration：旁白文案（≤30字，终极金句+引导互动）
{modern_shot_instruction}
请按以下JSON格式输出：
{{
  "shots": [
    {{
      "shot_type": "hook",
      "display_text": "核心故事名/主题词\\n颠覆性引导句",
      "video_prompt": "英文视频生成提示词，描述动态场景，包含镜头运动，9:16 vertical video",
      "narration": "旁白文案"
    }},
    {{
      "shot_type": "story",
      "display_text": "故事关键细节（≤20字）",
      "video_prompt": "英文视频生成提示词",
      "narration": "旁白文案"
    }},
    {{
      "shot_type": "reframe",
      "display_text": "颠覆性新解读（≤20字）",
      "video_prompt": "英文视频生成提示词",
      "narration": "旁白文案"
    }},
    {{
      "shot_type": "punchline",
      "display_text": "终极金句（≤20字）",
      "video_prompt": "英文视频生成提示词",
      "narration": "旁白文案"
    }}{',\n    {{\n      "shot_type": "modern",\n      "display_text": "现代热点嫁接（≤15字）",\n      "video_prompt": "英文视频生成提示词",\n      "narration": "旁白文案"\n    }}' if include_modern else ''}
  ]
}}

输入故事文案：
{text}

请输出JSON格式的结果："""

    try:
        response = ARK_CLIENT.chat.completions.create(
            model=LLM_MODEL,
            messages=[{"role": "user", "content": prompt}],
            timeout=300,
        )
        result_text = response.choices[0].message.content.strip()
        logger.info(f"大模型返回分镜结构:\n{result_text[:500]}...")

        # 清理 markdown 代码块（与 chengyuxiyin 保持一致）
        if result_text.startswith("```"):
            lines = result_text.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            result_text = "\n".join(lines)

        try:
            data = json.loads(result_text)
        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}，尝试备用方案")
            raise

        shots = data.get("shots", [])
        cleaned = []
        for shot in shots:
            if isinstance(shot, dict) and "video_prompt" in shot:
                cleaned.append({
                    "shot_type": shot.get("shot_type", "unknown"),
                    "display_text": shot.get("display_text", "").strip(),
                    "video_prompt": shot.get("video_prompt", "").strip(),
                    "narration": shot.get("narration", "").strip(),
                })

        logger.info(f"分镜拆分完成，共 {len(cleaned)} 个分镜")
        for i, s in enumerate(cleaned, 1):
            label = SHOT_TYPES.get(s["shot_type"], s["shot_type"])
            logger.info(f"  分镜{i} [{label}]: {s['display_text']}")

        return cleaned

    except Exception as e:
        logger.error(f"分镜生成失败: {e}")
        import traceback
        traceback.print_exc()
        raise


# ═══════════════════════════════════════════════
# 第二步：调用 mproxy 生成视频（参照 seedance_video.py）
# ═══════════════════════════════════════════════
# TTS 配音生成（调用微博 CosyVoice）
# ═══════════════════════════════════════════════

def generate_narration_audio(
    text: str,
    output_path: str,
    voice: str = None,
    reference_audio_path: str = None,
) -> tuple[bool, float]:
    """
    调用微博 CosyVoice TTS 将旁白文案转换为语音，保存为音频文件。

    Args:
        text: 旁白文案
        output_path: 输出音频文件路径
        voice: 语音角色，默认从 TTS_AVAILABLE_VOICES 随机选择
        reference_audio_path: 参考音频文件路径（用于音色克隆），传入时使用
            role.reference_audio 参数（base64编码），优先级高于 voice

    Returns:
        tuple[bool, float]: (成功标志, 音频时长秒数)
    """
    if not text or not text.strip():
        logger.info("  旁白为空，跳过 TTS 生成")
        return False, 0.0

    if voice is None:
        voice = random.choice(TTS_AVAILABLE_VOICES)

    model_ext_dict = {
        "model": TTS_MODEL,
        "text": text,
        "voice": voice,
        "volume": 100,
    }

    # 若提供参考音频，读取并 base64 编码，通过 role.reference_audio 传入
    ref_audio_b64 = None
    if reference_audio_path:
        try:
            with open(reference_audio_path, "rb") as rf:
                ref_audio_b64 = base64.b64encode(rf.read()).decode("utf-8")
            logger.info(f"  使用参考音频克隆音色: {Path(reference_audio_path).name}")
        except Exception as e:
            logger.warning(f"  ⚠ 读取参考音频失败，将使用默认音色: {e}")
            ref_audio_b64 = None

    model_ext = json.dumps(model_ext_dict, ensure_ascii=False)

    payload_inner = {
        "type": "dashscope",
        "model_id": "cosyvoice",
        "use_ext_first": 1,
        "message": "你是谁",
        "model_ext": model_ext,
    }

    # role 与 type/audio_url 同级，传入参考音频时附加
    if ref_audio_b64:
        payload_inner["role"] = {"reference_audio": ref_audio_b64}

    payload = {
        "payload": payload_inner,
        "model": "aigc_weibo",
        "sid": "smart_app_zszj",
    }

    try:
        logger.info(f"  TTS 生成配音: {text[:50]}{'...' if len(text) > 50 else ''} (voice={voice})")
        response = requests.post(TTS_URL, headers={"Content-Type": "application/json"}, json=payload, timeout=60)

        if response.status_code != 200:
            logger.error(f"  TTS 请求失败: HTTP {response.status_code}")
            return False, 0.0
        result = response.json()
        if result.get("status") != 1000:
            logger.error(f"  TTS API 状态异常: {result.get('status')}, {result}")
            return False, 0.0

        data = json.loads(result.get("data", "{}"))
        response_data = data.get("response_data", {})
        # 输出完整 response_data，便于排查时长相关字段
        logger.info(f"  TTS response_data keys: {list(response_data.keys())}")
        logger.info(f"  TTS response_data (非audio字段): { {k: v for k, v in response_data.items() if k != 'audio'} }")

        audio_data_uri = response_data.get("audio", "")
        if not audio_data_uri:
            logger.error("  TTS 响应中未找到音频数据")
            return False, 0.0

        match = re.match(r'data:audio/[^;]+;base64,(.+)', audio_data_uri)
        if not match:
            logger.error("  TTS 音频数据格式不正确")
            return False, 0.0

        audio_bytes = base64.b64decode(match.group(1))

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, "wb") as f:
            f.write(audio_bytes)

        # 获取音频时长（WAV 格式）
        duration_sec = get_audio_duration(output_file, audio_bytes)
        logger.info(f"  ✓ TTS 配音生成成功: {output_file.name}（{duration_sec:.2f} 秒）")
        return True, duration_sec

    except Exception as e:
        logger.error(f"  TTS 生成失败: {e}")
        return False, 0.0


def get_audio_duration(audio_path: Path, audio_bytes: bytes = None) -> float:
    """
    获取音频文件时长（秒）。
    优先用 ffprobe 获取（最准确，支持所有格式），其次 wave 模块，最后 struct 解析 WAV header。

    Returns:
        float: 音频时长（秒），失败返回 0.0
    """
    # 方法1：ffprobe（最准确，支持所有格式）
    if audio_path and audio_path.exists():
        try:
            result = subprocess.run(
                [
                    "ffprobe", "-v", "error",
                    "-show_entries", "format=duration",
                    "-of", "default=noprint_wrappers=1:nokey=1",
                    str(audio_path),
                ],
                capture_output=True, text=True, timeout=10,
            )
            if result.returncode == 0 and result.stdout.strip():
                dur = float(result.stdout.strip())
                logger.info(f"  [ffprobe] 音频时长: {dur:.3f}s")
                return dur
        except Exception as e:
            logger.debug(f"  ffprobe 获取时长失败: {e}")

    # 方法2：wave 模块解析 WAV
    try:
        import io
        data = audio_bytes if audio_bytes else audio_path.read_bytes()
        with wave.open(io.BytesIO(data)) as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            dur = frames / float(rate)
            logger.info(f"  [wave] 音频时长: {dur:.3f}s")
            return dur
    except Exception:
        pass

    # 方法3：struct 解析 WAV RIFF header
    try:
        data = audio_bytes if audio_bytes else audio_path.read_bytes()
        if data[:4] == b'RIFF' and data[8:12] == b'WAVE':
            sample_rate = struct.unpack_from('<I', data, 24)[0]
            num_channels = struct.unpack_from('<H', data, 22)[0]
            bits_per_sample = struct.unpack_from('<H', data, 34)[0]
            data_size = len(data) - 44
            bytes_per_sample = bits_per_sample // 8
            if bytes_per_sample > 0 and num_channels > 0 and sample_rate > 0:
                total_samples = data_size // (num_channels * bytes_per_sample)
                dur = total_samples / sample_rate
                logger.info(f"  [struct] 音频时长: {dur:.3f}s")
                return dur
    except Exception:
        pass

    logger.warning(f"  ⚠ 无法获取音频时长（ffprobe/wave/struct 均失败），默认返回 5.0 秒")
    return 5.0


def calc_duration(audio_duration_sec: float) -> int:
    """
    根据 TTS 音频时长（秒）计算视频 duration 参数。

    规则：
    - 向上取整（math.ceil(audio_duration_sec)）
    - clamp 到 [DURATION_MIN, DURATION_MAX]（4-15 秒）

    Args:
        audio_duration_sec: TTS 音频时长（秒）

    Returns:
        int: 视频 duration 参数（秒）
    """
    ceiled = math.ceil(audio_duration_sec)
    clamped = max(DURATION_MIN, min(DURATION_MAX, ceiled))
    logger.info(f"  duration 计算: 配音时长 {audio_duration_sec:.2f}s → 向上取整 {ceiled}s → duration={clamped}s")
    return clamped


def build_video_payload(
    prompt: str,
    ratio: str,
    duration: int,
    watermark: bool = False,
    last_frame_image_url: str = None,
    generate_audio: bool = False,
) -> dict:
    """
    构建视频生成请求 payload。

    Args:
        prompt: 视频生成提示词
        ratio: 视频比例
        duration: 视频时长（秒，由 TTS 音频时长向下取整得出，范围 [4, 15]）
        watermark: 是否添加水印
        last_frame_image_url: 上一个视频的尾帧图片 URL，作为本次视频的参考首帧
        generate_audio: 是否生成与画面同步的声音（已有 TTS 配音，默认 False）
    """
    content = [{"type": "text", "text": prompt}]

    # 若提供了上一个视频的尾帧图片，将其作为参考首帧（image 类型内容）
    if last_frame_image_url:
        content = [
            {"type": "image_url", "image_url": {"url": last_frame_image_url}},
            {"type": "text", "text": prompt},
        ]

    model_ext = json.dumps(
        {
            "content": content,
            "ratio": ratio,
            "duration": duration,         # t2v 模式用 duration（秒）控制时长
            "watermark": watermark,
            "return_last_frame": True,    # 返回视频尾帧，用于下一个分镜的参考首帧
            "generate_audio": generate_audio,
        },
        ensure_ascii=False,
    )
    return {
        "payload": {
            "type": MODEL_TYPE,
            "model_id": VIDEO_MODEL_ID,
            "use_ext_first": 1,
            "message": prompt,
            "model_ext": model_ext,
        },
        "model": "aigc_weibo",
        "sid": "search_agent",
    }


def build_poll_payload(task_id: str) -> dict:
    """构建轮询任务状态的 payload（与 seedance_video.py 保持一致）。"""
    model_ext = json.dumps({"id": task_id}, ensure_ascii=False)
    api_ext = json.dumps({"request_method": "get_video"}, ensure_ascii=False)
    return {
        "payload": {
            "type": MODEL_TYPE,
            "model_id": VIDEO_MODEL_ID,
            "use_ext_first": 1,
            "message": task_id,
            "model_ext": model_ext,
            "api_ext": api_ext,
        },
        "model": "aigc_weibo",
        "sid": "search_agent",
    }


def create_video_task(
    prompt: str,
    ratio: str,
    duration: int,
    watermark: bool = False,
    last_frame_image_url: str = None,
    generate_audio: bool = False,
) -> str:
    """
    调用 mproxy 创建视频生成任务，返回任务 ID。

    Args:
        prompt: 视频生成提示词
        ratio: 视频比例
        duration: 视频时长（秒，由 TTS 音频时长向下取整得出，范围 [4, 15]）
        watermark: 是否添加水印
        last_frame_image_url: 上一个视频的尾帧图片 URL，作为本次视频的参考首帧
        generate_audio: 是否生成与画面同步的声音（已有 TTS 配音，默认 False）

    Returns:
        str: 任务 ID
    """
    logger.info(f"  正在创建视频生成任务...")
    logger.info(f"  提示词: {prompt[:80]}{'...' if len(prompt) > 80 else ''}")
    logger.info(f"  比例: {ratio}，duration: {duration}s，模型: {VIDEO_MODEL_ID}，generate_audio: {generate_audio}")
    if last_frame_image_url:
        logger.info(f"  参考首帧: {last_frame_image_url[:80]}{'...' if len(last_frame_image_url) > 80 else ''}")

    headers = {"Content-Type": "application/json"}
    payload = build_video_payload(
        prompt=prompt,
        ratio=ratio,
        duration=duration,
        watermark=watermark,
        last_frame_image_url=last_frame_image_url,
        generate_audio=generate_audio,
    )

    def _write_request_to_file(response_text: str = "", extra: dict = None):
        """将完整请求体和响应写入文件，不截断，便于排查问题"""
        req_file = Path(BASE_OUTPUT_DIR) / f"request_error_{datetime.now().strftime('%Y%m%d%H%M%S%f')}.json"
        req_data = {
            "failed_at": datetime.now().isoformat(),
            "request_payload": payload,
            "response_text": response_text,
        }
        if extra:
            req_data.update(extra)
        try:
            req_file.parent.mkdir(parents=True, exist_ok=True)
            with open(req_file, "w", encoding="utf-8") as f:
                json.dump(req_data, f, ensure_ascii=False, indent=2)
            logger.info(f"  完整请求体已写入: {req_file}")
        except Exception as write_err:
            logger.warning(f"  ⚠ 写入请求体文件时出错: {write_err}")

    response = requests.post(MPROXY_URL, headers=headers, json=payload, timeout=60)

    if response.status_code != 200:
        _write_request_to_file(response_text=response.text, extra={"http_status": response.status_code})
        raise Exception(f"HTTP 请求失败: {response.status_code}, 响应: {response.text[:200]}")

    try:
        result = response.json()
    except json.JSONDecodeError:
        _write_request_to_file(response_text=response.text, extra={"error": "响应不是有效的 JSON 格式"})
        raise Exception(f"响应不是有效的 JSON 格式: {response.text[:200]}")

    if result.get("status") != 1000:
        _write_request_to_file(response_text=response.text, extra={"api_status": result.get("status"), "result": result})
        raise Exception(f"API 返回错误状态: {result.get('status')}, 响应: {result}")

    data_str = result.get("data", "")
    try:
        data = json.loads(data_str)
    except json.JSONDecodeError:
        _write_request_to_file(response_text=response.text, extra={"error": "data 字段不是有效的 JSON 格式", "data_str": data_str})
        raise Exception(f"data 字段不是有效的 JSON 格式: {data_str[:200]}")

    # 获取任务 ID（兼容多种响应结构，与 seedance_video.py 保持一致）
    task_id = (
        data.get("task_id")
        or data.get("id")
        or data.get("response_data", {}).get("task_id")
        or data.get("response_data", {}).get("id")
    )
    if not task_id:
        _write_request_to_file(response_text=response.text, extra={"error": "响应中未找到任务 ID", "data": data})
        raise Exception(f"响应中未找到任务 ID，完整 data: {data}")

    logger.info(f"  ✓ 任务创建成功，任务 ID: {task_id}")
    return task_id


def poll_video_task(task_id: str) -> dict:
    """
    轮询视频任务状态，使用反向指数退避算法（与 seedance_video.py 保持一致）。

    Args:
        task_id: 任务 ID

    Returns:
        dict: 任务完成后的结果数据
    """
    logger.info(f"\n  正在等待视频生成完成（使用反向指数退避轮询，初始等待 {BACKOFF_INITIAL} 秒）...")

    headers = {"Content-Type": "application/json"}
    payload = build_poll_payload(task_id=task_id)

    wait_time = float(BACKOFF_INITIAL)
    attempt = 0

    logger.info(f"  等待 {wait_time:.0f} 秒后开始首次查询...")
    time.sleep(wait_time)

    while True:
        attempt += 1
        response = requests.post(MPROXY_URL, headers=headers, json=payload, timeout=60)

        if response.status_code != 200:
            wait_time = max(BACKOFF_MIN, wait_time * BACKOFF_FACTOR)
            logger.warning(f"  轮询请求失败: HTTP {response.status_code}，{wait_time:.0f} 秒后重试...")
            time.sleep(wait_time)
            continue

        try:
            result = response.json()
        except json.JSONDecodeError:
            wait_time = max(BACKOFF_MIN, wait_time * BACKOFF_FACTOR)
            logger.warning(f"  响应解析失败，{wait_time:.0f} 秒后重试...")
            time.sleep(wait_time)
            continue

        if result.get("status") != 1000:
            wait_time = max(BACKOFF_MIN, wait_time * BACKOFF_FACTOR)
            logger.warning(f"  API 状态异常: {result.get('status')}，{wait_time:.0f} 秒后重试...")
            time.sleep(wait_time)
            continue

        data_str = result.get("data", "")
        try:
            data = json.loads(data_str)
        except json.JSONDecodeError:
            wait_time = max(BACKOFF_MIN, wait_time * BACKOFF_FACTOR)
            logger.warning(f"  data 字段解析失败，{wait_time:.0f} 秒后重试...")
            time.sleep(wait_time)
            continue

        task_status = (
            data.get("status")
            or data.get("task_status")
            or data.get("response_data", {}).get("status")
            or data.get("response_data", {}).get("task_status")
        )

        if task_status == "succeeded":
            logger.info("  ✓ 视频生成成功！")
            return data
        elif task_status == "failed":
            error = (
                data.get("error")
                or data.get("response_data", {}).get("error")
                or data.get("response_data", {}).get("message")
                or "未知错误"
            )
            raise Exception(f"视频生成失败: {error}")
        else:
            wait_time = max(BACKOFF_MIN, wait_time * BACKOFF_FACTOR)
            logger.info(f"  第 {attempt} 次查询，当前状态: {task_status}，{wait_time:.0f} 秒后再次查询...")
            time.sleep(wait_time)


def extract_video_url(data: dict) -> str:
    """
    从响应数据中提取视频 URL，兼容多种响应结构（与 seedance_video.py 保持一致）。
    """
    response_data = data.get("response_data", {})
    content = data.get("content") or response_data.get("content")

    video_url = (
        data.get("video_url")
        or data.get("url")
        or response_data.get("video_url")
        or response_data.get("url")
    )

    if not video_url and isinstance(content, dict):
        video_url = content.get("video_url") or content.get("url")

    if not video_url and isinstance(content, list):
        for item in content:
            if isinstance(item, dict) and item.get("type") == "video":
                video_url = item.get("url") or item.get("video_url")
                break

    return video_url or ""


def extract_last_frame_url(data: dict) -> str:
    """
    从响应数据中提取视频尾帧图片 URL（return_last_frame=true 时返回）。
    尾帧可作为下一个分镜视频的参考首帧，实现连续视频生成。

    取值方式与 extract_video_url 一致：
    last_frame_url 与 video_url、content 同级，位于 response_data.content（dict）中。

    Returns:
        str: 尾帧图片 URL，未找到时返回空字符串
    """
    response_data = data.get("response_data", {})
    content = data.get("content") or response_data.get("content")

    last_frame_url = (
        data.get("last_frame_url")
        or response_data.get("last_frame_url")
    )

    # 与 video_url 取值方式一致：从 content dict 中取 last_frame_url
    if not last_frame_url and isinstance(content, dict):
        last_frame_url = content.get("last_frame_url") or content.get("last_frame")

    # 输出完整 URL，便于调试定位是否正确获取
    if last_frame_url:
        logger.info(f"  [last_frame_url] {last_frame_url}")
    else:
        logger.warning(f"  [last_frame_url] 未找到尾帧图片 URL，data keys: {list(data.keys())}, response_data keys: {list(response_data.keys())}")

    return last_frame_url or ""


def download_video_file(video_url: str, output_path: str) -> bool:
    """
    从 URL 下载视频并保存到本地（与 seedance_video.py 保持一致）。

    Args:
        video_url: 视频下载 URL
        output_path: 本地保存路径

    Returns:
        bool: 成功返回 True，失败返回 False
    """
    logger.info(f"\n  正在下载视频...")
    logger.info(f"  来源: {video_url[:80]}{'...' if len(video_url) > 80 else ''}")

    try:
        response = requests.get(video_url, stream=True, timeout=120)
        response.raise_for_status()

        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        total_size = 0
        with open(output_file, "wb") as f:
            for chunk in response.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
                    total_size += len(chunk)

        logger.info(f"  ✓ 视频下载成功！")
        logger.info(f"  文件: {output_file.absolute()}")
        logger.info(f"  大小: {total_size:,} 字节 ({total_size / 1024 / 1024:.2f} MB)")
        return True

    except requests.exceptions.RequestException as e:
        logger.error(f"  ✗ 视频下载失败: {e}")
        return False


def generate_single_video(
    prompt: str,
    output_path: str,
    ratio: str = DEFAULT_RATIO,
    duration: int = None,
    watermark: bool = False,
    last_frame_image_url: str = None,
    generate_audio: bool = False,
) -> tuple[bool, str]:
    """
    完整的单个视频生成流程：创建任务 → 轮询状态 → 下载视频。
    失败时将错误信息写入 {output_path}.error.json，便于排查问题。

    Args:
        prompt: 视频生成提示词
        output_path: 输出视频文件路径
        ratio: 视频比例
        duration: 视频时长（秒，由 TTS 音频时长向下取整得出，None 时使用默认值）
        watermark: 是否添加水印
        last_frame_image_url: 上一个视频的尾帧图片 URL，作为本次视频的参考首帧
        generate_audio: 是否生成与画面同步的声音（已有 TTS 配音，默认 False）

    Returns:
        tuple[bool, str]: (成功标志, 本次视频的尾帧图片 URL)
    """
    if duration is None:
        duration = DEFAULT_DURATION

    # 构建失败信息基础结构，供异常处理时写入文件
    error_info_base = {
        "output_path": output_path,
        "prompt": prompt,
        "ratio": ratio,
        "duration": duration,
        "watermark": watermark,
        "last_frame_image_url": last_frame_image_url,
        "generate_audio": generate_audio,
        "failed_at": datetime.now().isoformat(),
    }

    def _write_error(error_msg: str, extra: dict = None):
        """将失败参数和错误信息写入 .error.json 文件"""
        error_file = Path(output_path).with_suffix(".error.json")
        error_data = {**error_info_base, "error": error_msg}
        if extra:
            error_data.update(extra)
        try:
            error_file.parent.mkdir(parents=True, exist_ok=True)
            with open(error_file, "w", encoding="utf-8") as f:
                json.dump(error_data, f, ensure_ascii=False, indent=2)
            logger.info(f"  失败参数已写入: {error_file}")
        except Exception as write_err:
            logger.warning(f"  ⚠ 写入失败参数文件时出错: {write_err}")

    try:
        task_id = create_video_task(
            prompt=prompt,
            ratio=ratio,
            duration=duration,
            watermark=watermark,
            last_frame_image_url=last_frame_image_url,
            generate_audio=generate_audio,
        )
        data = poll_video_task(task_id=task_id)
        video_url = extract_video_url(data)

        if not video_url:
            logger.error(f"  ✗ 无法获取视频 URL")
            logger.error(f"  完整结果: {json.dumps(data, ensure_ascii=False)[:500]}")
            _write_error("无法获取视频 URL", {"response_data": data})
            return False, ""

        # 提取本次视频的尾帧图片 URL，供下一个分镜使用
        last_frame_url = extract_last_frame_url(data)
        if last_frame_url:
            logger.info(f"  ✓ 获取到视频尾帧图片: {last_frame_url[:80]}{'...' if len(last_frame_url) > 80 else ''}")
        else:
            logger.info(f"  ℹ 未获取到视频尾帧图片（下一个分镜将不使用参考首帧）")

        ok = download_video_file(video_url=video_url, output_path=output_path)
        if not ok:
            _write_error("视频下载失败", {"video_url": video_url})
        return ok, last_frame_url if ok else ""
    except requests.exceptions.Timeout:
        logger.error("  ✗ 请求超时，请稍后重试")
        _write_error("请求超时")
        return False, ""
    except requests.exceptions.RequestException as e:
        logger.error(f"  ✗ 网络请求错误: {e}")
        _write_error(f"网络请求错误: {e}")
        return False, ""
    except Exception as e:
        logger.error(f"  ✗ 发生错误: {e}")
        _write_error(f"发生错误: {e}")
        return False, ""


# ═══════════════════════════════════════════════
# 第三步：ffmpeg 合成视频（含 TTS 配音 + BGM）
# ═══════════════════════════════════════════════

def _run_ffmpeg(cmd: list, error_label: str, output_file: Path) -> bool:
    """
    执行 ffmpeg 命令，失败时将错误信息写入 .ffmpeg_error.json 文件。

    Returns:
        bool: 成功返回 True，失败返回 False
    """
    logger.info(f"  执行命令: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.error(f"  ffmpeg {error_label} 失败:\n{result.stderr[-1000:]}")
        ffmpeg_error_file = output_file.with_suffix(f".{error_label}_error.json")
        try:
            ffmpeg_error_data = {
                "output_path": str(output_file),
                "cmd": " ".join(cmd),
                "returncode": result.returncode,
                "stderr": result.stderr[-3000:],
                "stdout": result.stdout[-1000:],
                "failed_at": datetime.now().isoformat(),
            }
            with open(ffmpeg_error_file, "w", encoding="utf-8") as ef:
                json.dump(ffmpeg_error_data, ef, ensure_ascii=False, indent=2)
            logger.info(f"  ffmpeg 失败信息已写入: {ffmpeg_error_file}")
        except Exception as write_err:
            logger.warning(f"  ⚠ 写入 ffmpeg 失败信息时出错: {write_err}")
        return False
    return True


def mix_video_with_narration(
    video_path: str,
    audio_path: str,
    output_path: str,
    audio_duration: float,
) -> bool:
    """
    将单个视频片段与 TTS 配音混流：
    - 按配音时长截断视频（视频时长 ≥ 配音时长时截断，否则保留视频原时长）
    - 用配音替换视频原声（视频本身 generate_audio=False，无原声）

    Args:
        video_path: 原始视频文件路径
        audio_path: TTS 配音文件路径（WAV）
        output_path: 输出混流视频路径
        audio_duration: 配音时长（秒），用于截断视频

    Returns:
        bool: 成功返回 True，失败返回 False
    """
    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    # 按配音时长截断视频，并将配音作为音轨
    cmd = [
        "ffmpeg", "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-map", "0:v:0",          # 取视频流
        "-map", "1:a:0",          # 取配音音轨
        "-t", f"{audio_duration:.3f}",  # 按配音时长截断
        "-c:v", "libx264",
        "-b:v", "8M",
        "-c:a", "aac",
        "-b:a", "192k",
        "-shortest",              # 以最短流为准（配音）
        str(output_file),
    ]
    ok = _run_ffmpeg(cmd, "mix_narration", output_file)
    if ok:
        logger.info(f"  ✓ 视频+配音混流成功: {output_file.name}（截断至 {audio_duration:.2f}s）")
    return ok


def pick_random_bgm() -> str | None:
    """
    从 BGM_DIR 随机挑选一首 BGM 文件。

    Returns:
        str: BGM 文件路径，未找到时返回 None
    """
    if not BGM_DIR.exists():
        logger.warning(f"  ⚠ BGM 目录不存在: {BGM_DIR}")
        return None
    bgm_files = [f for f in BGM_DIR.iterdir() if f.suffix.lower() in (".mp3", ".wav", ".aac", ".m4a") and not f.name.startswith(".")]
    if not bgm_files:
        logger.warning(f"  ⚠ BGM 目录中未找到音频文件: {BGM_DIR}")
        return None
    chosen = random.choice(bgm_files)
    logger.info(f"  随机选择 BGM: {chosen.name}")
    return str(chosen)


def merge_clips_with_audio(
    video_clips: list,
    audio_paths: list,
    audio_durations: list,
    output_path: str,
    tmp_dir: Path,
) -> bool:
    """
    合成完整视频：
    1. 为每个有配音的视频片段混流 TTS 配音（按配音时长截断视频）
    2. concat 所有片段（含混流后的和无配音的原始片段）
    3. 混入随机 BGM（降低音量，循环填充整个视频时长）

    Args:
        video_clips: 视频文件路径列表（按顺序）
        audio_paths: 每个分镜对应的 TTS 配音路径（None 表示无配音）
        audio_durations: 每个分镜对应的配音时长（秒，0.0 表示无配音）
        output_path: 最终输出视频路径
        tmp_dir: 临时文件目录

    Returns:
        bool: 成功返回 True，失败返回 False
    """
    if not video_clips:
        logger.error("没有视频文件可合成")
        return False

    # 检查 ffmpeg 是否可用
    try:
        subprocess.run(["ffmpeg", "-version"], capture_output=True, check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        logger.error("ffmpeg 未安装或不可用，请先安装 ffmpeg: brew install ffmpeg")
        return False

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%H%M%S%f")

    logger.info(f"\n开始合成视频，共 {len(video_clips)} 个片段...")

    # ── 步骤1：为每个片段混入 TTS 配音 ──
    mixed_clips = []
    for idx, (clip_path, audio_path, audio_dur) in enumerate(
        zip(video_clips, audio_paths, audio_durations), 1
    ):
        if audio_path and audio_dur > 0 and Path(audio_path).exists():
            mixed_path = str(tmp_dir / f"mixed_{idx:03d}.mp4")
            logger.info(f"  片段 {idx}: 混入 TTS 配音（{audio_dur:.2f}s）...")
            ok = mix_video_with_narration(
                video_path=clip_path,
                audio_path=audio_path,
                output_path=mixed_path,
                audio_duration=audio_dur,
            )
            if ok:
                mixed_clips.append(mixed_path)
            else:
                logger.warning(f"  ⚠ 片段 {idx} 混流失败，使用原始视频")
                mixed_clips.append(clip_path)
        else:
            logger.info(f"  片段 {idx}: 无配音，使用原始视频")
            mixed_clips.append(clip_path)

    # ── 步骤2：concat 所有片段为无 BGM 的中间视频 ──
    concat_list_path = tmp_dir / f"concat_list_{ts}.txt"
    no_bgm_path = tmp_dir / f"no_bgm_{ts}.mp4"
    try:
        with open(concat_list_path, "w", encoding="utf-8") as f:
            for vf in mixed_clips:
                escaped = str(Path(vf).absolute()).replace("'", "'\\''")
                f.write(f"file '{escaped}'\n")

        logger.info(f"  concat 列表: {concat_list_path}")
        cmd_concat = [
            "ffmpeg", "-y",
            "-f", "concat",
            "-safe", "0",
            "-i", str(concat_list_path),
            "-c:v", "libx264",
            "-b:v", "8M",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(no_bgm_path),
        ]
        if not _run_ffmpeg(cmd_concat, "concat", no_bgm_path):
            return False
        logger.info(f"  ✓ 片段 concat 完成: {no_bgm_path.name}")

    finally:
        if concat_list_path.exists():
            concat_list_path.unlink()

    # ── 步骤3：混入随机 BGM ──
    bgm_path = pick_random_bgm()
    if bgm_path:
        logger.info(f"  混入 BGM: {Path(bgm_path).name}（音量 {BGM_VOLUME * 100:.0f}%）")
        # amix：配音(0:a)音量100% + BGM(1:a)音量BGM_VOLUME，BGM 循环填充整个视频时长
        cmd_bgm = [
            "ffmpeg", "-y",
            "-i", str(no_bgm_path),
            "-stream_loop", "-1",   # BGM 无限循环
            "-i", bgm_path,
            "-filter_complex",
            f"[0:a]volume=1.0[a_narr];[1:a]volume={BGM_VOLUME}[a_bgm];[a_narr][a_bgm]amix=inputs=2:duration=first:dropout_transition=2[aout]",
            "-map", "0:v:0",
            "-map", "[aout]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-movflags", "+faststart",
            str(output_file),
        ]
        if not _run_ffmpeg(cmd_bgm, "bgm_mix", output_file):
            logger.warning("  ⚠ BGM 混入失败，使用无 BGM 版本")
            import shutil
            shutil.copy2(str(no_bgm_path), str(output_file))
    else:
        logger.info("  未找到 BGM，跳过背景音乐混入")
        import shutil
        shutil.copy2(str(no_bgm_path), str(output_file))

    # 清理中间文件
    try:
        no_bgm_path.unlink()
    except Exception:
        pass

    if output_file.exists():
        file_size = output_file.stat().st_size
        logger.info(f"  ✓ 视频合成成功: {output_file}")
        logger.info(f"  文件大小: {file_size / 1024 / 1024:.2f} MB")
        return True
    else:
        logger.error(f"  ✗ 输出文件不存在: {output_file}")
        return False


# ═══════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════

def generate_story_video(
    text: str,
    output_path: str = None,
    ratio: str = DEFAULT_RATIO,
    include_modern: bool = True,
    watermark: bool = False,
    keep_clips: bool = True,
    reference_audio_path: str = None,
) -> str | None:
    """
    完整的故事文生视频生成流程：
    故事生成 → 分镜拆分 → TTS 配音生成 → 逐个生成视频片段 → 合成完整视频

    Args:
        text: 故事结构化物料或普通故事文案
        output_path: 输出视频文件路径（默认自动生成）
        ratio: 视频比例（9:16/16:9/1:1）
        include_modern: 是否包含第5个"现代映射"分镜
        watermark: 是否添加水印
        keep_clips: 是否保留分镜视频片段（默认 True，便于后期指定分镜重新生成）
        reference_audio_path: 参考音频文件路径（用于 TTS 音色克隆），None 时使用默认音色

    Returns:
        str: 成功返回输出视频路径，失败返回 None
    """
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    date_dir = datetime.now().strftime("%Y-%m-%d")

    # 自动生成输出路径
    if not output_path:
        topic = text.strip()[:6].replace("\n", "").replace(" ", "")
        output_path = os.path.join(
            BASE_OUTPUT_DIR, date_dir, f"{timestamp}_{topic}.mp4"
        )

    # 创建临时目录存放分镜视频和配音
    clips_dir = Path(output_path).parent / f"clips_{timestamp}"
    clips_dir.mkdir(parents=True, exist_ok=True)

    logger.info("=" * 60)
    logger.info("故事新意文生视频生成任务开始")
    logger.info(f"输入文案: {text[:80]}...")
    logger.info(f"视频比例: {ratio}")
    logger.info(f"输出路径: {output_path}")
    logger.info("=" * 60)

    # ── 第一步：生成分镜故事 ──
    logger.info("\n【第一步】调用大模型生成分镜故事...")
    try:
        shots = split_story_by_llm(text, include_modern=include_modern)
    except Exception as e:
        logger.error(f"分镜生成失败: {e}")
        return None

    if not shots:
        logger.error("未生成任何分镜")
        return None

    # 保存分镜信息
    shots_file = clips_dir / "shots.json"
    with open(shots_file, "w", encoding="utf-8") as f:
        json.dump(shots, f, ensure_ascii=False, indent=2)
    logger.info(f"分镜信息已保存: {shots_file}")

    # 保存旁白文案
    narration_file = clips_dir / "narration.txt"
    with open(narration_file, "w", encoding="utf-8") as f:
        f.write(f"原始文案:\n{text}\n\n")
        f.write(f"分镜结构 (共 {len(shots)} 个):\n")
        for i, shot in enumerate(shots, 1):
            label = SHOT_TYPES.get(shot["shot_type"], shot["shot_type"])
            f.write(f"\n分镜{i} [{label}]\n")
            f.write(f"  画面文案: {shot['display_text']}\n")
            f.write(f"  旁白: {shot['narration']}\n")
            f.write(f"  视频提示词: {shot['video_prompt']}\n")
    logger.info(f"旁白文案已保存: {narration_file}")

    # ── 第二步：为每个分镜生成 TTS 配音，计算 duration ──
    logger.info(f"\n【第二步】为 {len(shots)} 个分镜生成 TTS 配音（CosyVoice）...")
    shot_durations = []        # 每个分镜对应的视频 duration（秒）
    shot_audio_paths = []      # 每个分镜对应的配音文件路径（可能为空）
    shot_audio_durations = []  # 每个分镜对应的配音实际时长（秒）

    for i, shot in enumerate(shots, 1):
        label = SHOT_TYPES.get(shot["shot_type"], shot["shot_type"])
        narration_text = shot.get("narration", "").strip()
        audio_path = str(clips_dir / f"{i:03d}_{shot['shot_type']}_narration.wav")

        logger.info(f"\n  分镜 {i}/{len(shots)} [{label}] TTS 生成...")
        if narration_text:
            tts_ok, audio_dur = generate_narration_audio(
                text=narration_text,
                output_path=audio_path,
                reference_audio_path=reference_audio_path,
            )
            if tts_ok and audio_dur > 0:
                video_dur = calc_duration(audio_dur)
                shot_durations.append(video_dur)
                shot_audio_paths.append(audio_path)
                shot_audio_durations.append(audio_dur)
                logger.info(f"  ✓ 配音生成成功，时长 {audio_dur:.2f}s → video duration={video_dur}s")
            else:
                # TTS 失败，使用默认时长
                shot_durations.append(DEFAULT_DURATION)
                shot_audio_paths.append(None)
                shot_audio_durations.append(0.0)
                logger.warning(f"  ⚠ TTS 失败，使用默认 duration={DEFAULT_DURATION}s")
        else:
            # 无旁白，使用默认时长
            shot_durations.append(DEFAULT_DURATION)
            shot_audio_paths.append(None)
            shot_audio_durations.append(0.0)
            logger.info(f"  旁白为空，使用默认 duration={DEFAULT_DURATION}s")

    # ── 第三步：逐个生成视频片段 ──
    logger.info(f"\n【第三步】逐个生成 {len(shots)} 个视频片段（使用 {VIDEO_MODEL_ID}）...")
    video_clips = []
    failed_shots = []
    prev_last_frame_url = ""   # 上一个分镜视频的尾帧图片 URL，用于下一个分镜的参考首帧

    for i, shot in enumerate(shots, 1):
        label = SHOT_TYPES.get(shot["shot_type"], shot["shot_type"])
        duration = shot_durations[i - 1]
        logger.info(f"\n{'─' * 40}")
        logger.info(f"生成分镜 {i}/{len(shots)} [{label}]，duration={duration}s")
        logger.info(f"  画面文案: {shot['display_text']}")
        if prev_last_frame_url:
            logger.info(f"  使用上一分镜尾帧作为参考首帧")

        narration_text = shot.get("narration", "").strip()
        video_prompt = shot["video_prompt"]
        if narration_text:
            logger.info(f"  旁白文案: {narration_text}")
        logger.info(f"  最终提示词: {video_prompt[:100]}...")

        clip_path = str(clips_dir / f"{i:03d}_{shot['shot_type']}.mp4")
        params_path = clips_dir / f"{i:03d}_{shot['shot_type']}_params.json"

        # 保存本分镜的完整生成参数，便于后期指定分镜修改后重新生成
        shot_params = {
            "shot_index": i,
            "shot_type": shot["shot_type"],
            "shot_label": label,
            "display_text": shot["display_text"],
            "narration": narration_text,
            "audio_path": shot_audio_paths[i - 1],
            "audio_duration": shot_audio_durations[i - 1],
            "video_prompt_original": shot["video_prompt"],
            "video_prompt_final": video_prompt,
            "ratio": ratio,
            "duration": duration,
            "watermark": watermark,
            "generate_audio": False,
            "last_frame_image_url": prev_last_frame_url if i > 1 else None,
            "output_path": clip_path,
        }
        with open(params_path, "w", encoding="utf-8") as f:
            json.dump(shot_params, f, ensure_ascii=False, indent=2)
        logger.info(f"  分镜参数已保存: {params_path.name}")

        # 生成视频片段（第2个及以后的分镜使用上一个视频的尾帧作为参考首帧）
        video_ok, last_frame_url = generate_single_video(
            prompt=video_prompt,
            output_path=clip_path,
            ratio=ratio,
            duration=duration,
            watermark=watermark,
            last_frame_image_url=prev_last_frame_url if i > 1 else None,
            generate_audio=False,
        )

        if not video_ok:
            failed_shots.append(i)
            logger.error(f"  ✗ 分镜 {i} 视频生成失败，跳过")
            prev_last_frame_url = ""   # 生成失败则不传递尾帧
            continue

        # 保存本次视频的尾帧，供下一个分镜使用
        prev_last_frame_url = last_frame_url
        video_clips.append(clip_path)
        logger.info(f"  ✓ 分镜 {i} 视频生成成功: {clip_path}")

    if not video_clips:
        logger.error("所有分镜视频生成失败，无法合成")
        return None

    if failed_shots:
        logger.warning(f"以下分镜生成失败，将跳过: {failed_shots}")

    # ── 第四步：合成完整视频（含 TTS 配音 + BGM） ──
    logger.info(f"\n【第四步】合成完整视频（{len(video_clips)} 个片段，含 TTS 配音 + BGM）...")

    # 收集成功片段对应的配音路径和实际时长（与 video_clips 一一对应）
    clips_audio_paths = []
    clips_audio_durations = []
    for clip_path in video_clips:
        # 从 clip_path 文件名中提取分镜序号（如 001_hook.mp4 → 1）
        clip_name = Path(clip_path).stem   # e.g. "001_hook"
        try:
            shot_idx = int(clip_name.split("_")[0]) - 1   # 0-based index
            clips_audio_paths.append(shot_audio_paths[shot_idx])
            clips_audio_durations.append(shot_audio_durations[shot_idx])
        except (ValueError, IndexError):
            clips_audio_paths.append(None)
            clips_audio_durations.append(0.0)

    success = merge_clips_with_audio(
        video_clips=video_clips,
        audio_paths=clips_audio_paths,
        audio_durations=clips_audio_durations,
        output_path=output_path,
        tmp_dir=clips_dir,
    )

    if not success:
        logger.error("视频合成失败")
        return None

    # 清理临时视频片段（保留 shots.json 和 narration.txt）
    if not keep_clips:
        logger.info("\n清理临时视频片段...")
        for clip in video_clips:
            try:
                Path(clip).unlink()
                logger.info(f"  已删除: {clip}")
            except Exception as e:
                logger.warning(f"  删除失败: {clip}, {e}")

    logger.info("\n" + "=" * 60)
    logger.info("✓ 故事新意文生视频生成完成！")
    logger.info(f"  输出视频: {output_path}")
    logger.info(f"  分镜总数: {len(shots)}")
    logger.info(f"  成功片段: {len(video_clips)}")
    logger.info(f"  失败片段: {len(failed_shots)}")
    logger.info(f"  分镜信息: {shots_file}")
    logger.info(f"  旁白文案: {narration_file}")
    logger.info(f"  配音文件: {clips_dir}/*_narration.wav")
    logger.info("=" * 60)

    return output_path


# ═══════════════════════════════════════════════
# 命令行入口
# ═══════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description="故事新意文生视频生成器 - 故事生成→分镜拆分→视频生成→合成",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s "灰姑娘"
  %(prog)s "嫦娥奔月" --output my_video.mp4
  %(prog)s "故事原意：灰姑娘——逆境中的坚持。故事比喻：等待机会的人。现代转折：你以为努力就够了，其实你还需要一双合适的鞋。当代启示：机会不是等来的，是穿对鞋走出来的。"
  %(prog)s "小红帽" --ratio 16:9 --duration 10 --keep-clips
        """,
    )

    parser.add_argument(
        "text",
        nargs="?",
        help="故事结构化物料或普通故事文案",
    )

    parser.add_argument(
        "--prompt", "-p",
        dest="prompt",
        type=str,
        help="故事文案（与位置参数等效）",
    )

    parser.add_argument(
        "--output", "-o",
        type=str,
        default=None,
        help=f"输出视频文件路径（默认自动生成到 {BASE_OUTPUT_DIR}）",
    )

    parser.add_argument(
        "--ratio", "-r",
        type=str,
        default=DEFAULT_RATIO,
        choices=["16:9", "9:16", "1:1", "4:3", "3:4"],
        help=f"视频比例（默认: {DEFAULT_RATIO}）",
    )

    parser.add_argument(
        "--no-modern",
        action="store_true",
        dest="no_modern",
        help="不生成第5个'现代映射'分镜，只生成4个分镜",
    )

    parser.add_argument(
        "--watermark",
        action="store_true",
        default=False,
        help="添加水印（默认不加水印）",
    )

    parser.add_argument(
        "--delete-clips",
        action="store_true",
        dest="delete_clips",
        help="合成后删除分镜视频片段（默认保留，便于后期指定分镜重新生成）",
    )

    parser.add_argument(
        "--reference-audio",
        type=str,
        default=None,
        dest="reference_audio",
        help="参考音频文件路径（用于 TTS 音色克隆，传入后所有分镜配音将克隆该音色）",
    )

    parser.add_argument(
        "--interactive", "-i",
        action="store_true",
        help="交互模式，从标准输入读取文案",
    )

    args = parser.parse_args()
    text = args.text or args.prompt

    if args.interactive or not text:
        print("请输入故事文案（童话/神话/历史故事/民间传说等，输入完成后按 Ctrl+D 结束）：")
        try:
            lines = []
            while True:
                try:
                    line = input()
                    lines.append(line)
                except EOFError:
                    break
            text = "\n".join(lines)
        except KeyboardInterrupt:
            print("\n已取消")
            sys.exit(0)

    if not text or not text.strip():
        print("错误：请提供故事文案内容")
        parser.print_help()
        sys.exit(1)

    result = generate_story_video(
        text=text.strip(),
        output_path=args.output,
        ratio=args.ratio,
        include_modern=not args.no_modern,
        watermark=args.watermark,
        keep_clips=not args.delete_clips,
        reference_audio_path=args.reference_audio,
    )

    if result:
        print(f"\n✓ 视频生成成功: {result}")
        sys.exit(0)
    else:
        print("\n✗ 视频生成失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
