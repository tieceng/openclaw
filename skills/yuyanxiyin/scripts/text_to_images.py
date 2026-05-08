#!/usr/bin/env python3
"""
成语/典故新意解读 - 短视频分镜图片生成器

功能：
1. 输入任意文案（成语/故事/典故/历史事件等）
2. 调用大模型按"颠覆认知分镜模板"拆分为 4-5 张图的叙事结构
3. 按分镜结构生成图片，图片上显示对应文案
4. 生成的图片按照顺序进行命名
5. 生成的目录为 /Users/tiechenglong/.openclaw/workspace/generated_images 按照时间命名文件夹

分镜结构（4-5张，抖音黄金法则）：
① 图一：反常识开场（anti_consensus）—— 0-3秒，抛出颠覆认知观点，让观众觉得"被骗了20年"
② 图二：原典故还原（origin）—— 3-15秒，讲述原典故+指出"被忽略的关键细节"
③ 图三：新解读爆点（reframe）—— 15-25秒，给出颠覆性新解读+现代场景类比
④ 图四：金句收尾（punchline）—— 25-30秒，刺人金句+引导互动
⑤ 图五：现代映射（modern，可选）—— 强代入感，蹭热点嫁接

核心策略：
- 让观众觉得"自己被骗了20年"，而非"温柔地教你一个新知识"
- 制造认知冲突：我们一直理解错了 > 你真的懂吗？
- 封面：大字+强烈对比色，突出核心冲突
- 前3秒必须抓人：用冲突性画面，而非静态图

适用场景：
- 成语/典故颠覆解读
- 历史故事新视角
- 寓言故事现代映射
- 古诗词场景化叙事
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

# 国潮风格预设描述
GUOCHAO_STYLE_PRESET = (
    "国潮风格，中国传统文化与现代潮流融合，国风插画风格，水墨晕染效果，"
    "祥云纹样装饰，传统中国色彩（朱砂红、靛青、鎏金、墨黑），"
    "融合现代潮流设计元素，精致细腻的线条，东方美学意境，"
    "高饱和度撞色，国潮插画质感，非写实摄影"
)

# 分镜类型标签（颠覆认知结构）
SHOT_TYPES = {
    "anti_consensus": "反常识开场",
    "origin": "原典故还原",
    "reframe": "新解读爆点",
    "punchline": "金句收尾",
    "modern": "现代映射",
}


def split_text_by_llm(text: str, style: str = None, include_modern: bool = True) -> tuple:
    """
    调用大模型按"颠覆认知分镜模板"将文案拆分为 4-5 张图的叙事结构

    核心策略：让观众觉得"自己被骗了20年"，制造认知冲突
    抖音黄金法则结构：
    ① 反常识开场（anti_consensus）：0-3秒，抛出颠覆认知观点，强冲击力
    ② 原典故还原（origin）：3-15秒，讲述原典故+指出"被忽略的关键细节"
    ③ 新解读爆点（reframe）：15-25秒，给出颠覆性新解读+现代场景类比
    ④ 金句收尾（punchline）：25-30秒，刺人金句+引导互动
    ⑤ 现代映射（modern，可选）：强代入感，蹭热点嫁接

    Args:
        text (str): 输入的文案内容
        style (str): 图片风格，"guochao" 表示国潮风格，None 表示默认 3D 渲染风格
        include_modern (bool): 是否包含最后一张"现代映射"图，默认 True

    Returns:
        tuple: (scenes, voice_text)
            - scenes: 拆分后的结果列表，每个元素是一个字典，包含：
                - shot_type: 分镜类型（anti_consensus/origin/reframe/punchline/modern）
                - scene_description: 文生图 prompt
                - display_text: 要显示在图片上的文案
            - voice_text: 完整的语音合成文案
    """
    is_guochao = style == "guochao"

    try:
        logger.info(f"开始拆分文案: {text}")

        # 根据风格选择 prompt 风格指令
        if is_guochao:
            style_instruction = """⚠️ 【风格强制要求】：所有 scene_description 必须是 **国潮风格**，严禁写实摄影效果。
- 必须使用：国潮插画风格、国风水墨场景、中国传统纹样、祥云装饰、传统色彩（朱砂红/靛青/鎏金）、现代潮流国风等
- 场景要融合中国传统文化元素与现代潮流设计
- 严禁使用：写实摄影风格、photorealistic photo、realistic photography、3D渲染 等描述"""
            style_prompt_hint = "国潮插画风格场景，"
        else:
            style_instruction = """⚠️ 【风格强制要求】：所有 scene_description 必须是 **3D 渲染风格**，严禁写实摄影效果。
- 必须使用：3D渲染场景、3D建模风格、3D CG渲染、高质量3D场景、3D动画渲染等
- 严禁使用：写实摄影风格、photorealistic photo、realistic photography、2D插画、2.5D等距 等描述"""
            style_prompt_hint = "3D rendering style, 3D CG scene, high quality 3D modeling, "

        modern_shot_instruction = """
⑤ 【modern - 现代映射（强传播，推荐）】：
- 蹭热点嫁接：把成语/典故和当下热门话题结合（如"班味儿"→温水煮青蛙，"躺平"→知足常乐，"内卷"→鹬蚌相争）
- display_text：在今天，这叫【现代热词】/ 换个地方，这个故事每天都在上演（≤20字）
- 画面：现代场景（办公室/学校/城市），强代入感，subtle conflict
- scene_description：modern urban setting, office or city environment, people in conflict or tension, cinematic lighting, dramatic mood, relatable scene
""" if include_modern else ""

        prompt = f"""你是一个专业的短视频爆款文案策划师，擅长将成语/典故/历史故事改造成"颠覆认知"类爆款内容。

核心理念：**让观众觉得"自己被骗了20年"**，而不是"温柔地教你一个新知识"。

{style_instruction}

【颠覆认知分镜模板（4-5张图，抖音黄金法则）】：

① 【anti_consensus - 反常识开场（0-3秒，第一张）】：
⚠️ 这是最关键的一张！必须在3秒内抓住观众，让他们觉得"等等，这不对！"
- display_text 必须使用以下策略之一（≤20字）：
  * 直接否定常识：如"时势造英雄？别骗自己了"、"农夫才是最聪明的，我们白学了20年"
  * 反转主角形象：如"盗铃的人根本没傻，傻的是嘲笑他的人"、"揠苗助长的农夫，其实是对的"
  * 制造认知冲突：如"我们一直理解错了这个成语"、"这个故事的真相，颠覆你的认知"
  * 强烈情绪词：必须包含"骗"、"错"、"傻"、"真相"、"颠覆"、"白学"等冲击性词汇
- ❌ 严禁使用：你真的懂XXX吗？/ 换个角度看XXX / XXX的另一面（太温和，没有冲击力）
- scene_description：{style_prompt_hint}dramatic confrontation, bold typography visual, strong color contrast (red/black/white), shocking reveal moment, eye-catching composition, high impact visual

② 【origin - 原典故还原（3-15秒，第二张）】：
- 讲述原典故，但重点放在"被所有人忽略的关键细节"上
- display_text：指出那个"被忽略的细节"，让观众恍然大悟（≤20字）
  * 如："农夫知道苗不会长，但他必须这么做"
  * 如："盗铃者不是傻，他在测试一件事"
  * 如："英雄出现之前，时势已经选好了人"
- scene_description：{style_prompt_hint}ancient historical scene, [主角] performing key action, [关键细节] highlighted, traditional setting, dramatic lighting, storytelling composition

③ 【reframe - 新解读爆点（15-25秒，第三张）】：
- 给出颠覆性新解读，必须"刺人"，让观众觉得被戳中
- display_text：新解读金句，直接点破真相（≤20字）
  * 格式参考："他不是XXX，他是在XXX"
  * 格式参考："真正的问题不是XXX，而是XXX"
  * 格式参考："XXX教会我们的，不是XXX，是XXX"
- 必须有现代场景类比，让观众代入自己的生活
- scene_description：{style_prompt_hint}[主角] in symbolic pose, truth revelation moment, contrast between old and new, dramatic shadows, powerful composition, emotional impact

④ 【punchline - 金句收尾（25-30秒，第四张）】：
- 一句话总结，必须"刺人"，引导观众评论/转发
- display_text：终极金句，让人想截图发朋友圈（≤20字）
  * 参考："他们不是不懂，是不敢懂"
  * 参考："你解决问题，本身就是问题"
  * 参考："规则，从来不是给聪明人准备的"
  * 参考："聪明人输给的，从来不是笨蛋"
- 必须引导互动：结尾暗示"你身边有这样的人吗？"
- scene_description：{style_prompt_hint}single powerful figure, isolated spotlight, dramatic contrast, symbolic imagery, quote-worthy composition, emotional resonance
{modern_shot_instruction}
【封面/标题优化原则】：
❌ 当前写法 → ✅ 改进写法：
- 你真的懂时势造英雄吗？→ 时势造英雄？别骗自己了，英雄都是包装出来的
- 揠苗助长居然不是农夫蠢？→ 农夫才是最聪明的，我们都白学了20年
- 你真的懂掩耳盗铃吗？→ 盗铃的人根本没傻，傻的是嘲笑他的人

【文案填空公式】：
表面看是XXX → 被忽略的细节是XXX → 真相其实是XXX → 放到今天就是XXX

请按以下JSON格式输出：
{{
  "shots": [
    {{
      "shot_type": "anti_consensus",
      "display_text": "反常识开场金句（≤20字，必须有冲击力，包含否定/颠覆词汇）",
      "scene_description": "图一场景描述（符合风格要求，强视觉冲击）"
    }},
    {{
      "shot_type": "origin",
      "display_text": "原典故中被忽略的关键细节（≤20字，让人恍然大悟）",
      "scene_description": "图二场景描述（英文为主，符合风格要求）"
    }},
    {{
      "shot_type": "reframe",
      "display_text": "颠覆性新解读金句（≤20字，直接点破真相）",
      "scene_description": "图三场景描述"
    }},
    {{
      "shot_type": "punchline",
      "display_text": "终极金句（≤20字，让人想截图，引导互动）",
      "scene_description": "图四场景描述"
    }}{',\n    {{\n      "shot_type": "modern",\n      "display_text": "现代热点嫁接（≤20字，强代入感）",\n      "scene_description": "图五场景描述"\n    }}' if include_modern else ''}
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

            if isinstance(data, dict) and 'shots' in data:
                cleaned_scenes = []
                for shot in data['shots']:
                    if isinstance(shot, dict) and 'scene_description' in shot and 'display_text' in shot:
                        shot_type = shot.get('shot_type', 'unknown')
                        cleaned_scenes.append({
                            'shot_type': shot_type,
                            'scene_description': shot['scene_description'].strip(),
                            'display_text': shot['display_text'].strip(),
                        })

                if cleaned_scenes:
                    logger.info(f"分镜拆分完成，共 {len(cleaned_scenes)} 张图")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        shot_label = SHOT_TYPES.get(scene['shot_type'], scene['shot_type'])
                        logger.info(f"图{i} [{shot_label}]:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")

                    voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
                    return cleaned_scenes, voice_text

        except json.JSONDecodeError as e:
            logger.warning(f"JSON 解析失败: {e}，尝试使用备用方案")

        # 备用方案：按换行分割，生成默认分镜
        logger.warning("使用备用方案生成默认分镜结构")
        default_shot_types = ["anti_consensus", "origin", "reframe", "punchline", "modern"]
        lines = [line.strip() for line in result_text.split('\n') if line.strip()]
        cleaned_scenes = []
        for i, line in enumerate(lines[:5]):
            if line[0].isdigit() and len(line) > 1 and line[1] in '.、)':
                line = line[2:].strip()
            elif line.startswith('- ') or line.startswith('* '):
                line = line[2:].strip()
            if line:
                cleaned_scenes.append({
                    'shot_type': default_shot_types[i] if i < len(default_shot_types) else 'unknown',
                    'scene_description': line,
                    'display_text': line[:20] if len(line) > 20 else line,
                })

        logger.info(f"分镜拆分完成（备用方案），共 {len(cleaned_scenes)} 张图")
        voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
        return cleaned_scenes, voice_text

    except Exception as e:
        logger.error(f"拆分文案时发生错误: {e}")
        import traceback
        traceback.print_exc()
        display_text = text[:20] if len(text) > 20 else text
        return [{
            'shot_type': 'anti_consensus',
            'scene_description': text,
            'display_text': display_text,
        }], display_text


def generate_image_from_prompt(prompt_text: str, display_text: str = None, size: str = "1440x2560",
                               character_description: str = None, style: str = None,
                               shot_type: str = None) -> str:
    """
    根据提示词生成图片，并在图片上显示文案

    Args:
        prompt_text (str): 场景描述提示词
        display_text (str): 要在图片上显示的文案（由大模型生成）
        size (str): 图片尺寸，默认为 "1440x2560" (9:16比例)
        character_description (str): 形象描述，如果提供则加入到 prompt 中
        style (str): 图片风格描述，"guochao" 表示国潮风格，None 表示默认 3D 渲染风格
        shot_type (str): 分镜类型，用于针对性调整 prompt

    Returns:
        str: 生成的图片 URL
    """
    try:
        logger.info(f"开始生成图片，尺寸: {size}")
        logger.info(f"分镜类型: {shot_type} | 场景描述: {prompt_text}")
        if character_description:
            logger.info(f"形象描述: {character_description}")
        if style:
            logger.info(f"图片风格: {style}")

        text_to_display = display_text if display_text else prompt_text
        logger.info(f"图片上显示的文案: {text_to_display}")

        # 根据分镜类型调整情绪/氛围关键词（颠覆认知结构）
        shot_mood_map = {
            "anti_consensus": "dramatic confrontation, bold visual contrast (red/black/white), shocking reveal, high impact, eye-catching, strong emotional punch",
            "origin": "ancient historical atmosphere, storytelling composition, key detail highlighted, dramatic lighting, narrative focus",
            "reframe": "truth revelation moment, symbolic contrast, dramatic shadows, emotional impact, powerful reframing composition",
            "punchline": "single spotlight figure, isolated dramatic composition, quote-worthy visual, emotional resonance, strong closing image",
            "modern": "modern urban setting, relatable conflict, cinematic mood, contemporary atmosphere, subtle tension",
        }
        shot_mood = shot_mood_map.get(shot_type, "cinematic style, dramatic lighting")

        # 根据风格选择不同的提示词模板
        if style == "guochao":
            default_style = (
                "guochao style, Chinese traditional culture meets modern trend, "
                "Chinese ink wash painting, national tide illustration, "
                "auspicious cloud patterns, traditional Chinese colors (vermilion red, indigo blue, gold), "
                "modern trendy design, no photorealistic photo, no realistic photography"
            )
            style_part = f"，图片风格：{GUOCHAO_STYLE_PRESET}，严禁写实摄影效果"
            character_part = f"，画面中的人物形象：{character_description}，以国潮插画风格呈现" if character_description else ""
            font_style = "字体风格：国潮书法体，粗犷有力，金色或白色，略带描边，居中显示"
        else:
            # 默认 3D 渲染风格
            default_style = (
                f"3D rendering style, 3D CG scene, high quality 3D modeling, {shot_mood}, "
                "no photorealistic photo, no realistic photography"
            )
            if style:
                style_part = f"，图片风格：{style}，3D渲染风格，3D CG场景，高质量3D建模，{shot_mood}，禁止写实摄影"
            else:
                style_part = f"，图片风格：3D渲染风格，3D CG场景，高质量3D建模，{shot_mood}，严禁写实摄影效果"
            character_part = f"，画面中的人物形象：{character_description}，以3D渲染风格呈现" if character_description else ""
            font_style = "字体风格：手写体，圆润，白色，略带阴影，居中显示"

        full_prompt = (
            f"{prompt_text}{style_part}{character_part}，{default_style}，"
            f'图片上显示"{text_to_display}" '
            f"{font_style}，"
            f"**文字要非常大，占据图片主要区域，字号至少80px以上，确保在手机小屏幕上也能清晰阅读**，"
            f"文字行间距适当，每行不超过10个字自动换行"
        )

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
    output_dir = os.path.join(BASE_OUTPUT_DIR, f"yuyan_{timestamp}")
    os.makedirs(output_dir, exist_ok=True)
    logger.info(f"创建输出目录: {output_dir}")
    return output_dir


def generate_images_from_text(text: str, size: str = "1440x2560", character_description: str = None,
                              style: str = None, include_modern: bool = True) -> list:
    """
    根据文案生成颠覆认知分镜图片的主函数

    Args:
        text (str): 输入的文案内容（成语/故事/典故/历史事件等）
        size (str): 图片尺寸，默认为 "1440x2560"
        character_description (str): 形象描述
        style (str): 图片风格描述，"guochao" 表示国潮风格，None 表示默认 3D 渲染风格
        include_modern (bool): 是否包含第五张"现代映射"图，默认 True

    Returns:
        list: 生成的图片文件路径列表
    """
    logger.info("=" * 60)
    logger.info("开始颠覆认知分镜图片生成任务")
    logger.info(f"输入文案: {text}")
    if character_description:
        logger.info(f"形象描述: {character_description}")
    if style:
        style_display = "国潮风格" if style == "guochao" else style
        logger.info(f"图片风格: {style_display}")
    logger.info(f"包含现代映射: {'是' if include_modern else '否'}")
    logger.info("=" * 60)

    output_dir = create_output_directory()
    scenes, voice_text = split_text_by_llm(text, style=style, include_modern=include_modern)

    if not scenes:
        logger.error("文案拆分失败，没有生成任何场景")
        return []

    # 保存拆分结果
    scenes_file = os.path.join(output_dir, "scenes.txt")
    with open(scenes_file, 'w', encoding='utf-8') as f:
        f.write(f"原始文案:\n{text}\n\n")
        f.write(f"分镜结构 (共 {len(scenes)} 张):\n")
        for i, scene in enumerate(scenes, 1):
            shot_label = SHOT_TYPES.get(scene.get('shot_type', ''), scene.get('shot_type', ''))
            f.write(f"\n图{i} [{shot_label}]\n")
            f.write(f"  场景描述: {scene['scene_description']}\n")
            f.write(f"  显示文案: {scene['display_text']}\n")
    logger.info(f"分镜描述已保存到: {scenes_file}")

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
            shot_type = scene.get('shot_type', 'unknown')
            shot_label = SHOT_TYPES.get(shot_type, shot_type)

            logger.info(f"\n{'=' * 40}")
            logger.info(f"生成第 {i}/{len(scenes)} 张图片 [{shot_label}]")
            logger.info(f"场景描述: {scene_description}")
            logger.info(f"显示文案: {display_text}")
            logger.info(f"{'=' * 40}")

            image_url = generate_image_from_prompt(
                scene_description,
                display_text=display_text,
                size=size,
                character_description=character_description,
                style=style,
                shot_type=shot_type
            )

            if not image_url:
                logger.error(f"第 {i} 张图片生成失败")
                continue

            image_data = download_image(image_url)
            logger.info(f"图片下载完成，大小: {len(image_data) / 1024:.2f} KB")

            filename = f"{i:03d}_{shot_type}.png"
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
    logger.info(f"  分镜总数: {len(scenes)}")
    logger.info(f"  成功生成: {len(generated_files)} 张图片")
    logger.info(f"  失败数量: {len(scenes) - len(generated_files)} 张")
    logger.info(f"  语音文案: {voice_file}")
    logger.info("=" * 60)

    return generated_files


def main():
    """主函数：解析命令行参数并执行图片生成"""
    parser = argparse.ArgumentParser(
        description='成语/典故颠覆认知短视频分镜图片生成器 - 让观众觉得"被骗了20年"',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
分镜结构说明（抖音黄金法则，颠覆认知结构）：
  图1 [反常识开场]  0-3秒，抛出颠覆认知观点，强冲击力（≤20字）
  图2 [原典故还原]  3-15秒，讲述原典故+指出被忽略的关键细节（≤20字）
  图3 [新解读爆点]  15-25秒，颠覆性新解读+现代场景类比（≤20字）
  图4 [金句收尾]    25-30秒，刺人金句+引导互动（≤20字）
  图5 [现代映射]    蹭热点嫁接，强代入感（≤20字，可选）

封面标题策略（❌旧写法 → ✅新写法）：
  ❌ 你真的懂时势造英雄吗？
  ✅ 时势造英雄？别骗自己了，英雄都是包装出来的

  ❌ 揠苗助长居然不是农夫蠢？
  ✅ 农夫才是最聪明的，我们都白学了20年

  ❌ 你真的懂掩耳盗铃吗？
  ✅ 盗铃的人根本没傻，傻的是嘲笑他的人

示例:
  python text_to_images.py "刻舟求剑"
  python text_to_images.py "守株待兔的故事"
  python text_to_images.py --no-modern "掩耳盗铃"
  python text_to_images.py --guochao "刻舟求剑"
  python text_to_images.py --style "赛博朋克风格" "刻舟求剑"
  python text_to_images.py -c "古装书生" "守株待兔"
  python text_to_images.py -i
        """
    )

    parser.add_argument(
        'text',
        nargs='?',
        help='要转换为分镜图片的文案内容（成语/故事/典故等）'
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

    parser.add_argument(
        '--guochao',
        action='store_true',
        dest='guochao',
        help='使用国潮风格生成图片（融合中国传统文化元素与现代潮流设计，国风插画、水墨晕染、祥云纹样、传统色彩）'
    )

    parser.add_argument(
        '--no-modern',
        action='store_true',
        dest='no_modern',
        help='不生成第五张"现代映射"图，只生成 4 张分镜图'
    )

    args = parser.parse_args()
    text = args.text or args.text_arg

    # 处理风格参数：--guochao 优先级高于 --style
    if args.guochao:
        args.style = "guochao"
        logger.info("已选择国潮风格")

    include_modern = not args.no_modern

    if args.interactive or not text:
        print("请输入文案内容（成语/故事/典故等，输入完成后按 Ctrl+D 或 Ctrl+Z 结束）：")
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

    generated_files = generate_images_from_text(
        text.strip(),
        size=args.size,
        character_description=args.character_description,
        style=args.style,
        include_modern=include_modern
    )

    if generated_files:
        style_name = "国潮风格" if args.style == "guochao" else (args.style or "3D渲染风格")
        shot_count = "4张" if args.no_modern else "5张"
        print(f"\n成功生成 {len(generated_files)} 张分镜图片（{style_name}，{shot_count}颠覆认知结构）:")
        for f in generated_files:
            print(f"  - {f}")
    else:
        print("\n图片生成失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
