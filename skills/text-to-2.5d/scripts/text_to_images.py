#!/usr/bin/env python3
"""
文案转图片生成器

功能：
1. 输入文案
2. 调用大模型根据文案语义进行拆分，便于生成图片
3. 根据拆分的内容生成图片，图片上显示大模型生成的文案
4. 生成的图片按照顺序进行命名
5. 生成的目录为 /Users/tiechenglong/.openclaw/workspace/generated_images 按照时间命名文件夹
"""

import os
import sys
import requests
import io
import argparse
from datetime import datetime
from PIL import Image
from volcenginesdkarkruntime import Ark

# 兼容不同版本的 PIL
try:
    from PIL import Resampling

    RESAMPLING_LANCZOS = Resampling.LANCZOS
except ImportError:
    RESAMPLING_LANCZOS = Image.LANCZOS

# 初始化日志
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 基础输出目录
BASE_OUTPUT_DIR = "/Users/tiechenglong/.openclaw/workspace/generated_images"

# Initialize Ark client
client = Ark(
    base_url="https://ark.cn-beijing.volces.com/api/v3",
    api_key="c446b140-ad42-4ce3-90fe-c7f8210fc83c",
)


def split_text_by_llm(text: str) -> tuple:
    """
    调用大模型根据文案语义进行拆分，并为每个片段生成文生图 prompt

    优化策略：
    - 第一张图片：生成一个有吸引力的开头文案（新增内容，不是原文案的一部分）
    - 中间图片：按照原文案进行语义拆分
    - 最后一张图片：生成一个引导互动的结尾文案（新增内容，不是原文案的一部分）

    Args:
        text (str): 输入的文案

    Returns:
        tuple: (scenes, voice_text)
            - scenes: 拆分后的结果列表，每个元素是一个字典，包含：
                - scene_description: 文生图 prompt（根据文案理解生成的图片场景描述）
                - display_text: 要显示在图片上的文案
                - is_hook: 是否是吸引力开头（第一张为True）
                - is_cta: 是否是引导互动结尾（最后一张为True）
            - voice_text: 完整的语音合成文案（所有场景 display_text 的拼接：开头 + 原文案片段 + 引导互动结尾）
    """
    try:
        logger.info(f"开始拆分文案: {text}")
        prompt = f"""你是一个专业的文案拆分和文生图 prompt 生成助手，擅长制作吸引人的短视频图文内容。

⚠️ 【风格强制要求】：所有 scene_description 必须是 **3D 渲染风格**，严禁写实摄影效果。
- 必须使用：3D渲染场景、3D建模风格、3D CG渲染、高质量3D场景、3D动画渲染等
- 严禁使用：写实摄影风格、photorealistic photo、realistic photography、2D插画、2.5D等距 等描述

请完成以下任务：
1. 分析输入文案的核心主题和情感
2. 生成一个有吸引力的开头文案（hook），用于第一张图片
3. 将**完整的原文案**按语义拆分成多个独立的片段，用于中间图片
4. 为每个片段（包括开头和结尾）生成对应的文生图 prompt（必须是 3D 渲染风格）
5. 生成一个引导互动的结尾文案（cta），用于最后一张图片

【第一张图片 - 吸引力开头（hook）】：
这是一个**新增**的内容，不是原文案的一部分，用于吸引用户停留。
⚠️ 重要要求：
- **只放一句核心钩子语句**，不要超过15个字
- **必须表达强烈情绪**，让用户产生共鸣或好奇
- 文字要简短有力，一眼就能看完

必须使用以下策略之一：
  * 冲突场景：展示一个矛盾或困境，如"明明很努力，却总是..."、"每天都在坚持，可是..."
  * 提问开头：用问句引发共鸣，如"你有没有这样的时刻？"、"为什么越努力越焦虑？"
  * 反差感：先抑后扬或先扬后抑，如"曾经我以为..."、"别人眼中的我 vs 真实的我"
  * 强情绪表达：直接表达情绪，如"我真的累了"、"终于想通了"、"原来如此"
要求：
- **display_text 必须简短，不超过15个字**
- 快速点出正能量主题，让用户想继续看下去
- scene_description 要营造强烈的视觉冲击或情感共鸣，画面要有张力

【中间图片 - 原文案完整拆分】：
⚠️ 非常重要：
- **所有 scene_description 必须是 3D 渲染风格**（3D CG渲染场景、3D建模风格），严禁写实摄影效果
- **必须使用完整的原文案进行拆分**，不要遗漏任何内容
- **不要局限于3-4张图片**，根据文案长度可以拆分成5-10张甚至更多
- 每个片段的 display_text 控制在20-30字以内，便于阅读
- 按照原文案的语义自然拆分，保持内容的连贯性和递进感
- 每张图片的内容要与拆分的文案片段一一对应
- 确保所有原文案内容都被覆盖，不要省略或合并
- **不要在最后一个片段加引导互动语句**，引导互动会单独作为最后一张图片

【最后一张图片 - 引导互动结尾（cta）】：
这是一个**新增**的内容，不是原文案的一部分，用于引导用户关注和互动。
⚠️ 重要要求：
- **必须包含"关注"二字**，引导用户关注账号
- **只放一句引导语句**，不要超过20个字
- 文字要简短有力，直接引导用户行动
- scene_description 要营造温馨、积极的氛围，鼓励用户关注和互动

引导关注语句示例（必须选择一个包含"关注"的语句）：
  * 关注+点赞类：
    - "点赞关注不迷路💕"
    - "关注我，每天分享正能量✨"
    - "喜欢就关注我吧💪"
    - "关注+点赞，下次更新不错过～"
    - "一键关注，持续为你更新❤️"
  * 关注+收藏类：
    - "关注收藏不迷路～"
    - "关注我，更多精彩等着你💕"
    - "点个关注，下次想看随时找得到～"
  * 关注+互动类：
    - "关注我，评论区聊聊吧～"
    - "关注我，一起成长💪"
    - "关注我，带你解锁更多内容～"
    - "关注我，有问必答！"

请按以下JSON格式输出：
{{
  "hook": {{
    "display_text": "核心钩子语句（不超过15字）",
    "scene_description": "开头图片的场景描述，要有强烈视觉冲击"
  }},
  "segments": [
    {{"display_text": "原文案拆分片段1（20-30字）", "scene_description": "片段1的场景描述"}},
    {{"display_text": "原文案拆分片段2（20-30字）", "scene_description": "片段2的场景描述"}},
    {{"display_text": "原文案拆分片段3（20-30字）", "scene_description": "片段3的场景描述"}},
    {{"display_text": "...根据文案长度继续拆分...", "scene_description": "..."}}
  ],
  "cta": {{
    "display_text": "引导互动语句（不超过20字）",
    "scene_description": "结尾图片的场景描述，温馨积极的氛围"
  }}
}}

输入文案：
{text}

请输出JSON格式的结果："""

        # 调用大模型进行文案拆分
        response = client.chat.completions.create(
            model="doubao-seed-2-0-pro-260215",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        # 提取响应内容
        result_text = response.choices[0].message.content.strip()
        logger.info(f"大模型返回的拆分结果:\n{result_text}")

        # 尝试解析 JSON
        import json

        # 清理可能的 markdown 代码块标记
        if result_text.startswith("```"):
            lines = result_text.split('\n')
            # 移除第一行和最后一行的 ``` 标记
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            result_text = '\n'.join(lines)

        try:
            data = json.loads(result_text)

            # 验证新格式：包含 hook、segments 和 cta
            if isinstance(data, dict) and 'hook' in data and 'segments' in data:
                cleaned_scenes = []

                # 处理 hook（吸引力开头）
                hook = data['hook']
                if isinstance(hook, dict) and 'scene_description' in hook and 'display_text' in hook:
                    cleaned_scenes.append({
                        'scene_description': hook['scene_description'].strip(),
                        'display_text': hook['display_text'].strip(),
                        'is_hook': True,
                        'is_cta': False
                    })
                    logger.info("吸引力开头:")
                    logger.info(f"  场景描述: {hook['scene_description']}")
                    logger.info(f"  显示文案: {hook['display_text']}")

                # 处理 segments（原文案拆分）
                for segment in data['segments']:
                    if isinstance(segment, dict) and 'scene_description' in segment and 'display_text' in segment:
                        cleaned_scenes.append({
                            'scene_description': segment['scene_description'].strip(),
                            'display_text': segment['display_text'].strip(),
                            'is_hook': False,
                            'is_cta': False
                        })

                # 处理 cta（引导互动结尾）
                if 'cta' in data:
                    cta = data['cta']
                    if isinstance(cta, dict) and 'scene_description' in cta and 'display_text' in cta:
                        cleaned_scenes.append({
                            'scene_description': cta['scene_description'].strip(),
                            'display_text': cta['display_text'].strip(),
                            'is_hook': False,
                            'is_cta': True
                        })
                        logger.info("引导互动结尾:")
                        logger.info(f"  场景描述: {cta['scene_description']}")
                        logger.info(f"  显示文案: {cta['display_text']}")

                if cleaned_scenes:
                    # 统计各类型数量
                    hook_count = sum(1 for s in cleaned_scenes if s.get('is_hook'))
                    cta_count = sum(1 for s in cleaned_scenes if s.get('is_cta'))
                    segment_count = len(cleaned_scenes) - hook_count - cta_count
                    logger.info(
                        f"拆分完成，共 {len(cleaned_scenes)} 个场景（{hook_count}个开头 + {segment_count}个原文案片段 + {cta_count}个引导互动结尾）")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        tag = '[开头]' if scene.get('is_hook') else ('[引导互动]' if scene.get('is_cta') else '')
                        logger.info(f"场景 {i} {tag}:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")

                    # 生成语音合成文案：拼接所有场景的 display_text（开头 + 原文案片段 + 引导互动结尾）
                    voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])

                    return cleaned_scenes, voice_text

            # 兼容旧格式：直接是列表
            elif isinstance(data, list):
                cleaned_scenes = []
                for scene in data:
                    if isinstance(scene, dict) and 'scene_description' in scene and 'display_text' in scene:
                        cleaned_scenes.append({
                            'scene_description': scene['scene_description'].strip(),
                            'display_text': scene['display_text'].strip(),
                            'is_hook': False,
                            'is_cta': False
                        })

                if cleaned_scenes:
                    if cleaned_scenes:
                        logger.info(f"拆分完成（旧格式），共 {len(cleaned_scenes)} 个场景")
                        for i, scene in enumerate(cleaned_scenes, 1):
                            logger.info(f"场景 {i}:")
                            logger.info(f"  场景描述: {scene['scene_description']}")
                            logger.info(f"  显示文案: {scene['display_text']}")

                        # 生成语音合成文案：拼接所有场景的 display_text
                        voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
                        return cleaned_scenes, voice_text
        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}，尝试使用备用方案")

        # 备用方案：如果 JSON 解析失败，按换行分割
        lines = [line.strip() for line in result_text.split('\n') if line.strip()]
        cleaned_scenes = []
        for line in lines:
            # 移除常见的序号前缀
            if line[0].isdigit() and len(line) > 1 and (line[1] == '.' or line[1] == '、' or line[1] == ')'):
                line = line[2:].strip()
            elif line[0].isdigit() and len(line) > 2 and line[1].isdigit() and (line[2] == '.' or line[2] == '、'):
                line = line[3:].strip()
            elif line.startswith('- ') or line.startswith('* '):
                line = line[2:].strip()

            if line:
                # 使用同一文本作为场景描述和显示文案
                cleaned_scenes.append({
                    'scene_description': line,
                    'display_text': line[:20] if len(line) > 20 else line,
                    'is_hook': False,
                    'is_cta': False
                })

        logger.info(f"拆分完成（备用方案），共 {len(cleaned_scenes)} 个场景")
        for i, scene in enumerate(cleaned_scenes, 1):
            logger.info(f"场景 {i}:")
            logger.info(f"  场景描述: {scene['scene_description']}")
            logger.info(f"  显示文案: {scene['display_text']}")

        # 生成语音合成文案：拼接所有场景的 display_text
        voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
        return cleaned_scenes, voice_text

    except Exception as e:
        logger.error(f"拆分文案时发生错误: {e}")
        import traceback
        traceback.print_exc()
        # 如果拆分失败，返回原文案作为单个场景
        display_text = text[:20] if len(text) > 20 else text
        return [{
            'scene_description': text,
            'display_text': display_text,
            'is_hook': False,
            'is_cta': False
        }], display_text


def generate_image_from_prompt(prompt_text: str, display_text: str = None, size: str = "1440x2560",
                               character_description: str = None, style: str = None) -> str:
    """
    根据提示词生成图片，并在图片上显示文案

    Args:
        prompt_text (str): 场景描述提示词
        display_text (str): 要在图片上显示的文案（由大模型生成）
        size (str): 图片尺寸，默认为 "1440x2560" (9:16比例)
        character_description (str): 形象描述，如果提供则加入到 prompt 中
        style (str): 图片风格描述，如"漫画风格"、"现实风格"、"宫崎骏风格"等

    Returns:
        str: 生成的图片 URL
    """
    try:
        logger.info(f"开始生成图片，尺寸: {size}")
        logger.info(f"场景描述: {prompt_text}")
        if character_description:
            logger.info(f"形象描述: {character_description}")
        if style:
            logger.info(f"图片风格: {style}")

        # 如果没有指定显示文案，使用场景描述
        text_to_display = display_text if display_text else prompt_text
        logger.info(f"图片上显示的文案: {text_to_display}")

        # 构建 prompt，直接指定图片上显示的文案
        # 要求：文字要大，确保手机端可读
        # 如果有形象描述，加入到 prompt 中
        # 如果有风格描述，加入到 prompt 中
        # 默认强制使用 3D 渲染风格，禁止写实摄影效果
        default_style = "3D rendering style, 3D CG scene, high quality 3D modeling, no photorealistic photo, no realistic photography"
        if style:
            style_part = f"，图片风格：{style}，3D渲染风格，3D CG场景，高质量3D建模，禁止写实摄影"
        else:
            style_part = f"，图片风格：3D渲染风格，3D CG场景，高质量3D建模，严禁写实摄影效果"
        character_part = f"，画面中的人物形象：{character_description}，以3D渲染风格呈现" if character_description else ""
        full_prompt = f"""{prompt_text}{style_part}{character_part}，{default_style}，图片上显示"{text_to_display}" 字体风格：手写体，圆润，白色，略带阴影，居中显示，**文字要非常大，占据图片主要区域，字号至少80px以上，确保在手机小屏幕上也能清晰阅读**，文字行间距适当，每行不超过10个字自动换行 """

        logger.info(f"完整提示词: {full_prompt}")

        # 构建请求参数
        request_params = {
            "model": "doubao-seedream-5-0-260128",
            "prompt": full_prompt,
            "size": size,
            "sequential_image_generation": "disabled",
            "response_format": "url",
            "watermark": False
        }

        # 发送请求生成图片
        imagesResponse = client.images.generate(**request_params)

        # 获取生成的图片 URL
        result_url = imagesResponse.data[0].url
        logger.info(f"生成的图片 URL: {result_url}")

        return result_url

    except Exception as e:
        logger.error(f"生成图片时发生错误: {e}")
        raise


def download_image(url: str) -> bytes:
    """
    下载图片到内存

    Args:
        url (str): 图片 URL

    Returns:
        bytes: 图片数据
    """
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.content
    except Exception as e:
        logger.error(f"下载图片时发生错误: {e}")
        raise


def save_image(image_data: bytes, filepath: str) -> str:
    """
    保存图片到文件

    Args:
        image_data (bytes): 图片数据
        filepath (str): 保存路径

    Returns:
        str: 保存的文件路径
    """
    try:
        # 确保目录存在
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        # 打开图片
        img = Image.open(io.BytesIO(image_data))

        # 保存为 PNG 格式
        img.save(filepath, format='PNG', optimize=True)

        logger.info(f"图片已保存: {filepath}")
        return filepath

    except Exception as e:
        logger.error(f"保存图片时发生错误: {e}")
        raise


def create_output_directory() -> str:
    """
    创建输出目录，按照时间命名

    Returns:
        str: 输出目录路径
    """
    # 获取当前时间，格式为 年月日时分秒
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")

    # 创建目录路径
    output_dir = os.path.join(BASE_OUTPUT_DIR, timestamp)

    # 创建目录
    os.makedirs(output_dir, exist_ok=True)

    logger.info(f"创建输出目录: {output_dir}")
    return output_dir


def generate_images_from_text(text: str, size: str = "1440x2560", character_description: str = None,
                              style: str = None) -> list:
    """
    根据文案生成图片的主函数

    Args:
        text (str): 输入的文案
        size (str): 图片尺寸，默认为 "1440x2560"
        character_description (str): 形象描述，如果提供则加入到每张图片的 prompt 中
        style (str): 图片风格描述，如"漫画风格"、"现实风格"、"宫崎骏风格"等

    Returns:
        list: 生成的图片文件路径列表
    """
    logger.info("=" * 60)
    logger.info("开始文案转图片任务")
    logger.info(f"输入文案: {text}")
    if character_description:
        logger.info(f"形象描述: {character_description}")
    if style:
        logger.info(f"图片风格: {style}")
    logger.info("=" * 60)

    # 1. 创建输出目录
    output_dir = create_output_directory()

    # 2. 调用大模型拆分文案（返回场景列表和语音合成文案）
    scenes, voice_text = split_text_by_llm(text)

    if not scenes:
        logger.error("文案拆分失败，没有生成任何场景")
        return []

    # 3. 保存拆分结果到文件
    scenes_file = os.path.join(output_dir, "scenes.txt")
    with open(scenes_file, 'w', encoding='utf-8') as f:
        f.write(f"原始文案:\n{text}\n\n")
        f.write(f"拆分场景 (共 {len(scenes)} 个):\n")
        for i, scene in enumerate(scenes, 1):
            is_hook = scene.get('is_hook', False)
            is_cta = scene.get('is_cta', False)
            tag = '[吸引力开头] ' if is_hook else ('[引导互动] ' if is_cta else '')
            f.write(f"\n{i}. {tag}场景描述: {scene['scene_description']}\n")
            f.write(f"   显示文案: {scene['display_text']}\n")
    logger.info(f"场景描述已保存到: {scenes_file}")

    # 4. 保存语音合成文案到文件
    voice_file = os.path.join(output_dir, "voice_text.txt")
    with open(voice_file, 'w', encoding='utf-8') as f:
        f.write(voice_text)
    logger.info(f"语音合成文案已保存到: {voice_file}")

    # 5. 根据拆分的内容生成图片
    generated_files = []

    for i, scene in enumerate(scenes, 1):
        try:
            scene_description = scene['scene_description']
            display_text = scene['display_text']
            is_hook = scene.get('is_hook', False)
            is_cta = scene.get('is_cta', False)
            tag = '[吸引力开头]' if is_hook else ('[引导互动]' if is_cta else '')

            logger.info(f"\n{'=' * 40}")
            logger.info(f"生成第 {i}/{len(scenes)} 张图片 {tag}")
            logger.info(f"场景描述: {scene_description}")
            logger.info(f"显示文案: {display_text}")
            logger.info(f"{'=' * 40}")

            # 生成图片，传入场景描述、显示文案、形象描述和风格
            image_url = generate_image_from_prompt(scene_description, display_text=display_text, size=size,
                                                   character_description=character_description, style=style)

            if not image_url:
                logger.error(f"第 {i} 张图片生成失败")
                continue

            # 下载图片
            image_data = download_image(image_url)
            logger.info(f"图片下载完成，大小: {len(image_data) / 1024:.2f} KB")

            # 按顺序命名保存图片
            filename = f"{i:03d}.png"
            filepath = os.path.join(output_dir, filename)

            # 保存图片
            save_image(image_data, filepath)
            generated_files.append(filepath)

            logger.info(f"第 {i} 张图片生成成功: {filepath}")

        except Exception as e:
            logger.error(f"生成第 {i} 张图片时发生错误: {e}")
            import traceback
            traceback.print_exc()
            continue

    # 6. 输出统计信息
    logger.info("\n" + "=" * 60)
    logger.info("任务执行完成")
    logger.info(f"  输出目录: {output_dir}")
    logger.info(f"  场景总数: {len(scenes)}")
    logger.info(f"  成功生成: {len(generated_files)} 张图片")
    logger.info(f"  失败数量: {len(scenes) - len(generated_files)} 张")
    logger.info(f"  语音文案: {voice_file}")
    logger.info("=" * 60)

    return generated_files


def main():
    """
    主函数：解析命令行参数并执行图片生成
    """
    parser = argparse.ArgumentParser(
        description='文案转图片生成器 - 根据输入文案自动拆分并生成多张图片',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python text_to_images.py "春天来了，小猫在花园里玩耍，蝴蝶在花丛中飞舞"
  python text_to_images.py --size 1024x1024 "一只可爱的小狗在海边奔跑"
  python text_to_images.py -t "美丽的日落，金色的阳光洒在湖面上"
  python text_to_images.py -c "一个穿着白色连衣裙的年轻女孩，长发飘飘" "春天来了，花开满园"
  python text_to_images.py --style "宫崎骏风格" "森林中的小精灵在跳舞"
  python text_to_images.py -c "可爱的卡通女孩" --style "漫画风格" "今天是美好的一天"

支持的风格示例:
  漫画风格、现实风格、宫崎骏风格、水彩画风格、油画风格、
  赛博朋克风格、复古风格、极简风格、3D渲染风格、像素风格等
        """
    )

    parser.add_argument(
        'text',
        nargs='?',
        help='要转换为图片的文案内容'
    )

    parser.add_argument(
        '-t', '--text',
        dest='text_arg',
        help='要转换为图片的文案内容（可选方式）'
    )

    parser.add_argument(
        '-s', '--size',
        default='1440x2560',
        help='图片尺寸，默认为 1440x2560 (9:16比例)'
    )

    parser.add_argument(
        '-i', '--interactive',
        action='store_true',
        help='交互模式，从标准输入读取文案'
    )

    parser.add_argument(
        '-c', '--character',
        dest='character_description',
        help='形象描述，用于指定图片中人物的外观特征（如：一个穿着白色连衣裙的年轻女孩）'
    )

    parser.add_argument(
        '--style',
        dest='style',
        help='图片风格描述（如：漫画风格、现实风格、宫崎骏风格、水彩画风格等）'
    )

    args = parser.parse_args()

    # 获取文案内容
    text = args.text or args.text_arg

    if args.interactive or not text:
        print("请输入文案内容（输入完成后按 Ctrl+D 或 Ctrl+Z 结束）：")
        try:
            lines = []
            while True:
                try:
                    line = input()
                    lines.append(line)
                except EOFError:
                    break
            text = '\n'.join(lines)
        except KeyboardInterrupt:
            print("\n已取消")
            sys.exit(0)

    if not text or not text.strip():
        print("错误：请提供文案内容")
        parser.print_help()
        sys.exit(1)

    # 执行图片生成
    # 执行图片生成
    generated_files = generate_images_from_text(text.strip(), size=args.size,
                                                character_description=args.character_description, style=args.style)
    if generated_files:
        print(f"\n成功生成 {len(generated_files)} 张图片:")
        for f in generated_files:
            print(f"  - {f}")
    else:
        print("\n图片生成失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
