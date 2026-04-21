#!/usr/bin/env python3
"""
新意解读文案转图片生成器

功能：
1. 输入"新意解读"类文案（原意 + 新解 + 启示结构）
2. 调用大模型根据文案语义进行拆分，便于生成图片
3. 根据拆分的内容生成 3D 渲染风格图片，图片上显示大模型生成的文案
4. 生成的图片按照顺序进行命名
5. 生成的目录为 /Users/tiechenglong/.openclaw/workspace/generated_images 按照时间命名文件夹

适用场景：
- 成语/典故新意解读
- 古诗词新意解读
- 历史故事新意解读
- 俗语/谚语新意解读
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
    调用大模型根据"新意解读"文案语义进行拆分，并为每个片段生成文生图 prompt

    结构策略：
    - 第一张图片（hook）：制造悬念或反差，吸引用户停留
    - 原意场景：用 3D 场景还原传统/字面意思
    - 新解场景：用 3D 场景呈现新颖的解读角度
    - 启示场景：用 3D 场景表达核心启示

    Args:
        text (str): 输入的新意解读文案

    Returns:
        tuple: (scenes, voice_text)
            - scenes: 拆分后的结果列表，每个元素是一个字典，包含：
                - scene_description: 文生图 prompt（3D 渲染风格场景描述）
                - display_text: 要显示在图片上的文案
                - is_hook: 是否是悬念开头（第一张为True）
            - voice_text: 完整的语音合成文案
    """
    try:
        logger.info(f"开始拆分文案: {text}")
        prompt = f"""你是一个专业的"新意解读"短视频文案拆分和文生图 prompt 生成助手。
擅长将"原意 + 新解 + 启示"结构的文案，拆分成适合短视频图文的多个场景。

⚠️ 【风格强制要求】：所有 scene_description 必须是 **3D 渲染风格**，严禁写实摄影效果。
- 必须使用：3D渲染场景、3D建模风格、3D CG渲染、高质量3D场景、3D动画渲染等
- 严禁使用：写实摄影风格、photorealistic photo、realistic photography、2D插画、2.5D等距 等描述

请完成以下任务：
1. 分析输入文案的"原意"、"新解"、"启示"三个核心层次
2. 生成一个制造悬念或反差感的开头文案（hook），用于第一张图片
3. 将**完整的原文案**按"原意 → 新解 → 启示"的逻辑层次拆分成多个独立片段
4. 为每个片段生成对应的 3D 渲染风格文生图 prompt

【第一张图片 - 悬念开头（hook）】：
这是一个**新增**的内容，不是原文案的一部分，用于吸引用户停留。
⚠️ 重要要求：
- **只放一句核心钩子语句**，不要超过15个字
- **必须制造悬念或反差**，让用户产生好奇心
- 文字要简短有力，一眼就能看完

必须使用以下策略之一：
  * 反转认知：如"你以为的XXX，其实是..."、"XXX的真相，颠覆你的认知"
  * 提问悬念：如"XXX真的是贬义词吗？"、"这个成语，你真的理解了吗？"
  * 反差对比：如"古人的'愚蠢'，竟是最高智慧"、"看似失败，实则高明"
  * 新奇视角：如"换个角度看XXX"、"XXX的另一面"
要求：
- **display_text 必须简短，不超过15个字**
- 快速点出"新意解读"的核心反转，让用户想继续看下去
- scene_description 要营造强烈的视觉冲击或悬念感

【中间图片 - 原文案完整拆分（按原意→新解→启示逻辑）】：
⚠️ 非常重要：
- **所有 scene_description 必须是 3D 渲染风格**，严禁写实摄影效果
- **必须使用完整的原文案进行拆分**，不要遗漏任何内容
- 按照"原意 → 新解 → 启示"的逻辑顺序拆分
- 原意部分：用 3D 场景还原传统/字面意思，画面要有历史感或故事感
- 新解部分：用 3D 场景呈现新颖的解读角度，画面要有反转感或惊喜感
- 启示部分：用 3D 场景表达核心启示，画面要有力量感或温暖感
- 原意->新解->启示 上下文顺滑过渡，不要过于生硬的转场，譬如新解：可以改成当下社会有了新的解释；启示：改为给了我们新的启示
- 每个片段的 display_text 控制在20-30字以内，便于阅读
- **最后一个片段结束即可，不要添加任何引导互动语句**

请按以下JSON格式输出：
{{
  "hook": {{
    "display_text": "悬念钩子语句（不超过15字）",
    "scene_description": "开头图片的3D渲染场景描述，要有悬念感或反差感"
  }},
  "segments": [
    {{"display_text": "原意/新解/启示片段（20-30字）", "scene_description": "对应的3D渲染场景描述"}},
    {{"display_text": "...", "scene_description": "..."}}
  ]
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

                # 处理 hook（悬念开头）
                hook = data['hook']
                if isinstance(hook, dict) and 'scene_description' in hook and 'display_text' in hook:
                    cleaned_scenes.append({
                        'scene_description': hook['scene_description'].strip(),
                        'display_text': hook['display_text'].strip(),
                        'is_hook': True,
                        'is_cta': False
                    })
                    logger.info("悬念开头:")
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

                if cleaned_scenes:
                    hook_count = sum(1 for s in cleaned_scenes if s.get('is_hook'))
                    segment_count = len(cleaned_scenes) - hook_count
                    logger.info(
                        f"拆分完成，共 {len(cleaned_scenes)} 个场景（{hook_count}个开头 + {segment_count}个原文案片段）")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        tag = '[开头]' if scene.get('is_hook') else ''
                        logger.info(f"场景 {i} {tag}:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")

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
                        })

                if cleaned_scenes:
                    logger.info(f"拆分完成（旧格式），共 {len(cleaned_scenes)} 个场景")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        logger.info(f"场景 {i}:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")

                    voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
                    return cleaned_scenes, voice_text

        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}，尝试使用备用方案")

        # 备用方案：如果 JSON 解析失败，按换行分割
        lines = [line.strip() for line in result_text.split('\n') if line.strip()]
        cleaned_scenes = []
        for line in lines:
            if line[0].isdigit() and len(line) > 1 and (line[1] == '.' or line[1] == '、' or line[1] == ')'):
                line = line[2:].strip()
            elif line[0].isdigit() and len(line) > 2 and line[1].isdigit() and (line[2] == '.' or line[2] == '、'):
                line = line[3:].strip()
            elif line.startswith('- ') or line.startswith('* '):
                line = line[2:].strip()

            if line:
                cleaned_scenes.append({
                    'scene_description': line,
                    'display_text': line[:20] if len(line) > 20 else line,
                    'is_hook': False,
                })

        logger.info(f"拆分完成（备用方案），共 {len(cleaned_scenes)} 个场景")
        voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
        return cleaned_scenes, voice_text

    except Exception as e:
        logger.error(f"拆分文案时发生错误: {e}")
        import traceback
        traceback.print_exc()
        display_text = text[:20] if len(text) > 20 else text
        return [{
            'scene_description': text,
            'display_text': display_text,
            'is_hook': False,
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
        style (str): 图片风格描述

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

        text_to_display = display_text if display_text else prompt_text
        logger.info(f"图片上显示的文案: {text_to_display}")

        # 强制使用 3D 渲染风格，禁止写实摄影效果
        default_style = "3D rendering style, 3D CG scene, high quality 3D modeling, no photorealistic photo, no realistic photography"
        if style:
            style_part = f"，图片风格：{style}，3D渲染风格，3D CG场景，高质量3D建模，禁止写实摄影"
        else:
            style_part = f"，图片风格：3D渲染风格，3D CG场景，高质量3D建模，严禁写实摄影效果"
        character_part = f"，画面中的人物形象：{character_description}，以3D渲染风格呈现" if character_description else ""
        full_prompt = f"""{prompt_text}{style_part}{character_part}，{default_style}，图片上显示"{text_to_display}" 字体风格：手写体，圆润，白色，略带阴影，居中显示，**文字要非常大，占据图片主要区域，字号至少80px以上，确保在手机小屏幕上也能清晰阅读**，文字行间距适当，每行不超过10个字自动换行 """

        logger.info(f"完整提示词: {full_prompt}")

        request_params = {
            "model": "doubao-seedream-5-0-260128",
            "prompt": full_prompt,
            "size": size,
            "sequential_image_generation": "disabled",
            "response_format": "url",
            "watermark": False
        }

        imagesResponse = client.images.generate(**request_params)
        result_url = imagesResponse.data[0].url
        logger.info(f"生成的图片 URL: {result_url}")

        return result_url

    except Exception as e:
        logger.error(f"生成图片时发生错误: {e}")
        raise


def download_image(url: str) -> bytes:
    """下载图片到内存"""
    try:
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        return response.content
    except Exception as e:
        logger.error(f"下载图片时发生错误: {e}")
        raise


def save_image(image_data: bytes, filepath: str) -> str:
    """保存图片到文件"""
    try:
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        img = Image.open(io.BytesIO(image_data))
        img.save(filepath, format='PNG', optimize=True)
        logger.info(f"图片已保存: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"保存图片时发生错误: {e}")
        raise


def create_output_directory() -> str:
    """创建输出目录，按照时间命名"""
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    output_dir = os.path.join(BASE_OUTPUT_DIR, f"xinyi_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"创建输出目录: {output_dir}")
    return output_dir


def generate_images_from_text(text: str, size: str = "1440x2560", character_description: str = None,
                              style: str = None) -> list:
    """
    根据新意解读文案生成图片的主函数

    Args:
        text (str): 输入的新意解读文案（原意 + 新解 + 启示结构）
        size (str): 图片尺寸，默认为 "1440x2560"
        character_description (str): 形象描述
        style (str): 图片风格描述

    Returns:
        list: 生成的图片文件路径列表
    """
    logger.info("=" * 60)
    logger.info("开始新意解读文案转图片任务")
    logger.info(f"输入文案: {text}")
    if character_description:
        logger.info(f"形象描述: {character_description}")
    if style:
        logger.info(f"图片风格: {style}")
    logger.info("=" * 60)

    output_dir = create_output_directory()
    scenes, voice_text = split_text_by_llm(text)

    if not scenes:
        logger.error("文案拆分失败，没有生成任何场景")
        return []

    # 保存拆分结果
    scenes_file = os.path.join(output_dir, "scenes.txt")
    with open(scenes_file, 'w', encoding='utf-8') as f:
        f.write(f"原始文案:\n{text}\n\n")
        f.write(f"拆分场景 (共 {len(scenes)} 个):\n")
        for i, scene in enumerate(scenes, 1):
            is_hook = scene.get('is_hook', False)
            tag = '[悬念开头] ' if is_hook else ''
            f.write(f"\n{i}. {tag}场景描述: {scene['scene_description']}\n")
            f.write(f"   显示文案: {scene['display_text']}\n")
    logger.info(f"场景描述已保存到: {scenes_file}")

    # 保存语音合成文案
    voice_file = os.path.join(output_dir, "voice_text.txt")
    with open(voice_file, 'w', encoding='utf-8') as f:
        f.write(voice_text)
    logger.info(f"语音合成文案已保存到: {voice_file}")

    generated_files = []

    for i, scene in enumerate(scenes, 1):
        try:
            scene_description = scene['scene_description']
            display_text = scene['display_text']
            is_hook = scene.get('is_hook', False)
            tag = '[悬念开头]' if is_hook else ''

            logger.info(f"\n{'=' * 40}")
            logger.info(f"生成第 {i}/{len(scenes)} 张图片 {tag}")
            logger.info(f"场景描述: {scene_description}")
            logger.info(f"显示文案: {display_text}")
            logger.info(f"{'=' * 40}")

            image_url = generate_image_from_prompt(scene_description, display_text=display_text, size=size,
                                                   character_description=character_description, style=style)

            if not image_url:
                logger.error(f"第 {i} 张图片生成失败")
                continue

            image_data = download_image(image_url)
            logger.info(f"图片下载完成，大小: {len(image_data) / 1024:.2f} KB")

            filename = f"{i:03d}.png"
            filepath = os.path.join(output_dir, filename)
            save_image(image_data, filepath)
            generated_files.append(filepath)

            logger.info(f"第 {i} 张图片生成成功: {filepath}")

        except Exception as e:
            logger.error(f"生成第 {i} 张图片时发生错误: {e}")
            import traceback
            traceback.print_exc()
            continue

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
    """主函数：解析命令行参数并执行图片生成"""
    parser = argparse.ArgumentParser(
        description='新意解读文案转图片生成器 - 将"原意+新解+启示"结构的文案生成多张 3D 风格图片',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python text_to_images.py "原意：墨守成规，不知变通 新解：楚人在船舷刻下记号。船夫心想：这人还有剑，不能动他。启示：有时候你的愚蠢，恰恰是最好的护身符。"
  python text_to_images.py --size 1024x1024 "原意：..." 
  python text_to_images.py -i
  python text_to_images.py --style "赛博朋克风格" "原意：..."
        """
    )

    parser.add_argument(
        'text',
        nargs='?',
        help='要转换为图片的新意解读文案内容'
    )

    parser.add_argument(
        '-t', '--text',
        dest='text_arg',
        help='文案内容的另一种输入方式'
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
        help='形象描述，用于指定图片中人物的外观特征'
    )

    parser.add_argument(
        '--style',
        dest='style',
        help='图片风格描述（在 3D 渲染基础上叠加，如：赛博朋克风格、极简风格等）'
    )

    args = parser.parse_args()
    text = args.text or args.text_arg

    if args.interactive or not text:
        print("请输入新意解读文案内容（输入完成后按 Ctrl+D 或 Ctrl+Z 结束）：")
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
