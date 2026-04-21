#!/usr/bin/env python3
"""
文案转连环画生成器

功能：
1. 输入文案
2. 调用大模型理解文案语义，智能拆分为多个连环画场景
3. 为每个场景生成具有上下文联系的图片（禁止出现现实真人，可使用卡通/动漫风格角色）
4. 生成的图片按照顺序进行命名，体现连环画的叙事感
5. 生成的目录为 /Users/tiechenglong/.openclaw/workspace/generated_images/comic_[时间戳]/
"""

import os
import sys
import json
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

# 默认连环画风格
# 默认连环画风格
DEFAULT_COMIC_STYLE = "日式漫画风格，手绘插画，卡通角色，细腻线条，丰富色彩，禁止出现现实真人"

# 支持的连环画风格
COMIC_STYLES = {
    "日漫": "日式漫画风格，手绘插画，卡通角色，细腻线条，丰富色彩，禁止出现现实真人",
    "美漫": "美式漫画风格，粗犷线条，强烈对比色，超级英雄卡通风格，禁止出现现实真人",
    "水墨": "中国水墨画风格，写意笔触，淡雅色调，传统国画意境，禁止出现现实真人",
    "童话": "童话绘本风格，温馨可爱，柔和色彩，儿童插画风格，禁止出现现实真人",
    "像素": "像素艺术风格，复古游戏画面，8bit色彩，像素角色，禁止出现现实真人",
    "油画": "油画风格，厚重笔触，丰富色彩层次，艺术感强，禁止出现现实真人",
    "水彩": "水彩画风格，透明感，柔和晕染，清新淡雅，禁止出现现实真人",
    "宫崎骏": "宫崎骏动画风格，温暖色调，自然场景，奇幻元素，禁止出现现实真人",
    "赛博朋克": "赛博朋克风格，霓虹灯光，未来都市，科技感，禁止出现现实真人",
    "国风": "中国风插画，古典元素，传统纹样，东方美学，禁止出现现实真人",
}

def analyze_comic_context(text: str, style: str = None) -> dict:
    """
    调用大模型分析文案，生成连环画的整体上下文设定

    Args:
        text (str): 输入的文案
        style (str): 指定的风格

    Returns:
        dict: 连环画上下文设定，包含：
            - theme: 核心主题
            - visual_style: 视觉风格描述
            - color_palette: 色调基调
            - main_elements: 贯穿始终的主要视觉元素（非真人）
            - narrative_arc: 叙事弧线
            - scenes: 场景列表
    """
    try:
        logger.info(f"开始分析文案，生成连环画上下文: {text[:50]}...")

        style_instruction = f"整体视觉风格必须是：{style}" if style else "请根据文案内容选择最合适的视觉风格（如日漫、水墨、童话等）"

        prompt = f"""你是一位专业的连环画创作导演，擅长将文案转化为具有叙事感的连环画脚本。

请分析以下文案，创作一套完整的连环画方案：

【核心要求】
1. **禁止出现现实真人**：所有场景中不得出现真实人物（涉及肖像权），必须使用以下方式：
   - 卡通/动漫风格的人物角色（二次元风格、Q版角色等）
   - 拟人化的动物角色（会说话的狐狸、兔子、熊等）
   - 拟人化的自然元素（会说话的树、云朵、星星等）
   - 抽象的象征性形象（光球、影子、剪影等）
   - 纯风景/物品场景（无任何人物）
2. **上下文联系**：每张图片要有视觉上的连贯性，通过统一的视觉元素串联
3. **核心含义**：每张图片要体现对应文案片段的核心语义
4. **叙事递进**：图片序列要有起承转合的叙事感

【视觉风格要求】
{style_instruction}

【场景拆分要求】
- 根据文案语义自然拆分，通常3-8个场景
- 每个场景要有独特的视觉焦点
- 场景之间要有视觉上的过渡感
- 第一个场景：建立整体氛围和视觉基调
- 中间场景：展现文案核心内容的递进
- 最后场景：情感升华或总结收尾

请按以下JSON格式输出：
{{
  "theme": "文案的核心主题（一句话）",
  "visual_style": "整体视觉风格描述（详细，包含色调、笔触、氛围等）",
  "color_palette": "色调基调（如：暖橙色调、冷蓝色调、多彩明亮等）",
  "main_elements": "贯穿所有场景的主要视觉元素（非真人，如：一只小狐狸、一棵古树、一盏灯笼等）",
  "narrative_arc": "叙事弧线描述（如：从迷茫到觉醒、从孤独到温暖等）",
  "scenes": [
    {{
      "panel_number": 1,
      "display_text": "该场景对应的文案文字（20字以内）",
      "scene_description": "详细的图片生成prompt（英文或中文均可，要非常具体，包含：场景、元素、光线、色彩、构图等）",
      "visual_focus": "该场景的视觉焦点",
      "emotion": "该场景传达的情感",
      "continuity_elements": "与其他场景保持连贯的视觉元素"
    }}
  ]
}}

输入文案：
{text}

请输出JSON格式的连环画方案："""

        response = client.chat.completions.create(
            model="doubao-seed-2-0-pro-260215",
            messages=[
                {"role": "user", "content": prompt}
            ]
        )

        result_text = response.choices[0].message.content.strip()
        logger.info(f"大模型返回的连环画方案:\n{result_text}")

        # 清理 markdown 代码块标记
        if result_text.startswith("```"):
            lines = result_text.split('\n')
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            result_text = '\n'.join(lines)

        data = json.loads(result_text)

        # 验证必要字段
        required_fields = ['theme', 'visual_style', 'color_palette', 'main_elements', 'scenes']
        for field in required_fields:
            if field not in data:
                raise ValueError(f"缺少必要字段: {field}")

        if not data['scenes'] or not isinstance(data['scenes'], list):
            raise ValueError("scenes 字段为空或格式错误")

        logger.info(f"连环画方案解析成功:")
        logger.info(f"  主题: {data['theme']}")
        logger.info(f"  视觉风格: {data['visual_style']}")
        logger.info(f"  色调基调: {data['color_palette']}")
        logger.info(f"  主要元素: {data['main_elements']}")
        logger.info(f"  叙事弧线: {data.get('narrative_arc', '未指定')}")
        logger.info(f"  场景数量: {len(data['scenes'])}")

        return data

    except json.JSONDecodeError as e:
        logger.error(f"JSON 解析失败: {e}")
        # 返回基础结构
        return _fallback_comic_context(text)
    except Exception as e:
        logger.error(f"分析文案时发生错误: {e}")
        import traceback
        traceback.print_exc()
        return _fallback_comic_context(text)


def _fallback_comic_context(text: str) -> dict:
    """
    备用方案：当大模型分析失败时，生成基础连环画上下文

    Args:
        text (str): 输入的文案

    Returns:
        dict: 基础连环画上下文
    """
    logger.warning("使用备用方案生成连环画上下文")

    # 简单按句号/逗号拆分
    import re
    sentences = re.split(r'[。！？，,!?]', text)
    sentences = [s.strip() for s in sentences if s.strip()]

    if not sentences:
        sentences = [text]

    scenes = []
    for i, sentence in enumerate(sentences[:6], 1):  # 最多6个场景
        scenes.append({
            "panel_number": i,
            "display_text": sentence[:20],
            "scene_description": f"卡通插画风格，无真人，{sentence}，温暖色调，精美细节",
            "visual_focus": sentence[:10],
            "emotion": "平静",
            "continuity_elements": "统一的卡通风格"
        })

    return {
        "theme": text[:30],
        "visual_style": DEFAULT_COMIC_STYLE,
        "color_palette": "温暖明亮",
        "main_elements": "卡通角色",
        "narrative_arc": "顺序叙事",
        "scenes": scenes
    }


def build_comic_prompt(scene: dict, comic_context: dict, style: str = None) -> str:
    """
    根据场景信息和连环画上下文构建图片生成 prompt

    Args:
        scene (dict): 场景信息
        comic_context (dict): 连环画整体上下文
        style (str): 用户指定的风格

    Returns:
        str: 完整的图片生成 prompt
    """
    # 基础风格设定
    if style and style in COMIC_STYLES:
        base_style = COMIC_STYLES[style]
    elif style:
        base_style = f"{style}，无真人，卡通插画风格"
    else:
        base_style = comic_context.get('visual_style', DEFAULT_COMIC_STYLE)

    # 确保无现实真人限制（可以出现卡通/动漫风格人物角色）
    no_real_person = "禁止出现现实真人和写实人物照片，所有人物必须是卡通、动漫、Q版或插画风格，不得出现真实人脸"

    # 色调基调
    color_palette = comic_context.get('color_palette', '温暖明亮')

    # 主要视觉元素（贯穿所有场景的连贯性元素）
    main_elements = comic_context.get('main_elements', '')

    # 场景描述
    scene_desc = scene.get('scene_description', '')

    # 视觉焦点
    visual_focus = scene.get('visual_focus', '')

    # 连贯性元素
    continuity = scene.get('continuity_elements', '')

    # 显示文案
    display_text = scene.get('display_text', '')

    # 构建完整 prompt
    prompt_parts = [
        f"连环画风格插图，{base_style}",
        f"{no_real_person}",
        f"色调：{color_palette}",
        f"场景：{scene_desc}",
    ]

    if main_elements:
        prompt_parts.append(f"包含元素：{main_elements}")

    if visual_focus:
        prompt_parts.append(f"视觉焦点：{visual_focus}")

    if continuity:
        prompt_parts.append(f"连贯元素：{continuity}")

    # 添加文字显示要求
    if display_text:
        prompt_parts.append(
            f'图片上显示文字："{display_text}"，字体风格：手写体，圆润，白色，略带阴影，居中显示，文字要大，占据图片下方区域，字号至少60px，每行不超过12个字自动换行'
        )

    # 添加连环画通用要求
    prompt_parts.extend([
        "高质量插画",
        "精美细节",
        "构图完整",
        "色彩丰富",
        "连环画分镜感"
    ])

    full_prompt = "，".join(prompt_parts)
    logger.info(f"构建的 prompt: {full_prompt[:200]}...")

    return full_prompt


def generate_comic_image(scene: dict, comic_context: dict, size: str = "1024x1024",
                          style: str = None) -> str:
    """
    根据场景信息生成连环画图片

    Args:
        scene (dict): 场景信息
        comic_context (dict): 连环画整体上下文
        size (str): 图片尺寸
        style (str): 图片风格

    Returns:
        str: 生成的图片 URL
    """
    try:
        panel_number = scene.get('panel_number', 1)
        display_text = scene.get('display_text', '')
        emotion = scene.get('emotion', '')

        logger.info(f"生成第 {panel_number} 格连环画")
        logger.info(f"显示文案: {display_text}")
        logger.info(f"情感基调: {emotion}")

        # 构建完整 prompt
        full_prompt = build_comic_prompt(scene, comic_context, style)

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
        images_response = client.images.generate(**request_params)

        # 获取生成的图片 URL
        result_url = images_response.data[0].url
        logger.info(f"生成的图片 URL: {result_url}")

        return result_url

    except Exception as e:
        logger.error(f"生成连环画图片时发生错误: {e}")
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
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        img = Image.open(io.BytesIO(image_data))
        img.save(filepath, format='PNG', optimize=True)
        logger.info(f"图片已保存: {filepath}")
        return filepath
    except Exception as e:
        logger.error(f"保存图片时发生错误: {e}")
        raise


def create_output_directory() -> str:
    """
    创建输出目录，按照时间命名（连环画专用前缀）

    Returns:
        str: 输出目录路径
    """
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    output_dir = os.path.join(BASE_OUTPUT_DIR, f"comic_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"创建输出目录: {output_dir}")
    return output_dir


def generate_comic_from_text(text: str, size: str = "1024x1024", style: str = None,
                              panels: int = None) -> list:
    """
    根据文案生成连环画的主函数

    Args:
        text (str): 输入的文案
        size (str): 图片尺寸，默认为 "1024x1024"（正方形，适合连环画格式）
        style (str): 连环画风格（如：日漫、水墨、童话等）
        panels (int): 指定生成的格数，None 表示由大模型自动决定

    Returns:
        list: 生成的图片文件路径列表
    """
    logger.info("=" * 60)
    logger.info("开始文案转连环画任务")
    logger.info(f"输入文案: {text}")
    if style:
        logger.info(f"连环画风格: {style}")
    if panels:
        logger.info(f"指定格数: {panels}")
    logger.info("=" * 60)

    # 1. 创建输出目录
    output_dir = create_output_directory()

    # 2. 调用大模型分析文案，生成连环画上下文
    logger.info("正在分析文案，生成连环画方案...")
    comic_context = analyze_comic_context(text, style)

    if not comic_context or not comic_context.get('scenes'):
        logger.error("连环画方案生成失败")
        return []

    scenes = comic_context['scenes']

    # 如果指定了格数，截取或扩展场景
    if panels and panels > 0:
        if len(scenes) > panels:
            scenes = scenes[:panels]
            logger.info(f"根据指定格数截取场景至 {panels} 个")
        elif len(scenes) < panels:
            logger.info(f"场景数量 {len(scenes)} 少于指定格数 {panels}，将使用实际场景数量")

    # 3. 保存连环画方案到文件
    context_file = os.path.join(output_dir, "comic_context.json")
    with open(context_file, 'w', encoding='utf-8') as f:
        json.dump(comic_context, f, ensure_ascii=False, indent=2)
    logger.info(f"连环画方案已保存到: {context_file}")

    # 4. 保存场景描述到文本文件
    scenes_file = os.path.join(output_dir, "scenes.txt")
    with open(scenes_file, 'w', encoding='utf-8') as f:
        f.write(f"原始文案:\n{text}\n\n")
        f.write(f"连环画主题: {comic_context.get('theme', '')}\n")
        f.write(f"视觉风格: {comic_context.get('visual_style', '')}\n")
        f.write(f"色调基调: {comic_context.get('color_palette', '')}\n")
        f.write(f"主要元素: {comic_context.get('main_elements', '')}\n")
        f.write(f"叙事弧线: {comic_context.get('narrative_arc', '')}\n\n")
        f.write(f"场景列表 (共 {len(scenes)} 格):\n")
        for i, scene in enumerate(scenes, 1):
            f.write(f"\n第 {i} 格:\n")
            f.write(f"  显示文案: {scene.get('display_text', '')}\n")
            f.write(f"  场景描述: {scene.get('scene_description', '')}\n")
            f.write(f"  视觉焦点: {scene.get('visual_focus', '')}\n")
            f.write(f"  情感基调: {scene.get('emotion', '')}\n")
    logger.info(f"场景描述已保存到: {scenes_file}")

    # 5. 生成每格连环画图片
    generated_files = []

    for i, scene in enumerate(scenes, 1):
        try:
            panel_number = scene.get('panel_number', i)
            display_text = scene.get('display_text', '')
            emotion = scene.get('emotion', '')

            logger.info(f"\n{'=' * 40}")
            logger.info(f"生成第 {i}/{len(scenes)} 格连环画")
            logger.info(f"显示文案: {display_text}")
            logger.info(f"情感基调: {emotion}")
            logger.info(f"{'=' * 40}")

            # 生成图片
            image_url = generate_comic_image(
                scene=scene,
                comic_context=comic_context,
                size=size,
                style=style
            )

            if not image_url:
                logger.error(f"第 {i} 格图片生成失败")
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

            logger.info(f"第 {i} 格连环画生成成功: {filepath}")

        except Exception as e:
            logger.error(f"生成第 {i} 格连环画时发生错误: {e}")
            import traceback
            traceback.print_exc()
            continue

    # 6. 输出统计信息
    logger.info("\n" + "=" * 60)
    logger.info("连环画生成任务完成")
    logger.info(f"  输出目录: {output_dir}")
    logger.info(f"  连环画主题: {comic_context.get('theme', '')}")
    logger.info(f"  总格数: {len(scenes)}")
    logger.info(f"  成功生成: {len(generated_files)} 格")
    logger.info(f"  失败数量: {len(scenes) - len(generated_files)} 格")
    logger.info(f"  方案文件: {context_file}")
    logger.info("=" * 60)

    return generated_files


def main():
    """
    主函数：解析命令行参数并执行连环画生成
    """
    parser = argparse.ArgumentParser(
        description='文案转连环画生成器 - 根据输入文案自动生成具有叙事感的连环画图片序列',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=f"""
支持的连环画风格:
  {chr(10).join([f'  {k}: {v[:30]}...' for k, v in COMIC_STYLES.items()])}

示例:
  # 基础用法（自动选择风格）
  python3 scripts/text_to_comic.py "春天来了，小动物们从冬眠中醒来，开始了新的生活"

  # 指定日漫风格
  python3 scripts/text_to_comic.py --style 日漫 "少年踏上了寻找传说宝藏的旅程"

  # 指定水墨风格和尺寸
  python3 scripts/text_to_comic.py --style 水墨 --size 1024x1024 "山间云雾缭绕，一叶扁舟悠然而过"

  # 指定格数
  python3 scripts/text_to_comic.py --panels 4 "人生就像四季，各有其美"

  # 童话风格
  python3 scripts/text_to_comic.py --style 童话 "小兔子迷路了，在森林里遇到了各种朋友"

  # 交互模式
  python3 scripts/text_to_comic.py -i

注意：所有生成的图片均不包含现实真人（涉及肖像权），人物角色使用卡通/动漫/插画风格。
        """
    )

    parser.add_argument(
        'text',
        nargs='?',
        help='要转换为连环画的文案内容'
    )

    parser.add_argument(
        '-t', '--text',
        dest='text_arg',
        help='要转换为连环画的文案内容（可选方式）'
    )

    parser.add_argument(
        '-s', '--size',
        default='1024x1024',
        help='图片尺寸，默认为 1024x1024（正方形，适合连环画格式）。可选：1440x2560（9:16竖版）、1920x1080（16:9横版）'
    )

    parser.add_argument(
        '-i', '--interactive',
        action='store_true',
        help='交互模式，从标准输入读取文案'
    )

    parser.add_argument(
        '--style',
        dest='style',
        choices=list(COMIC_STYLES.keys()),
        help=f'连环画风格，可选：{", ".join(COMIC_STYLES.keys())}。不指定则由大模型自动选择'
    )

    parser.add_argument(
        '--panels',
        dest='panels',
        type=int,
        default=None,
        help='指定生成的连环画格数（1-10），不指定则由大模型根据文案自动决定'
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

    # 验证格数参数
    if args.panels is not None and (args.panels < 1 or args.panels > 10):
        print("错误：格数必须在 1-10 之间")
        sys.exit(1)

    # 执行连环画生成
    generated_files = generate_comic_from_text(
        text=text.strip(),
        size=args.size,
        style=args.style,
        panels=args.panels
    )

    if generated_files:
        print(f"\n✅ 成功生成 {len(generated_files)} 格连环画:")
        for f in generated_files:
            print(f"  - {f}")
        print(f"\n📁 输出目录: {os.path.dirname(generated_files[0])}")
    else:
        print("\n❌ 连环画生成失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
