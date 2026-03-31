#!/usr/bin/env python3
"""
文案转图片生成器

功能：
1. 输入文案
2. 调用大模型根据文案语义进行拆分，便于生成图片
3. 根据拆分的内容生成图片，图片上显示大模型生成的文案
4. 生成的图片按照顺序进行命名
5. 生成的目录为 /Users/tiechenglong/.openclaw/workspace/generated_images 按照时间命名文件夹

新增功能 - 连环画故事模式：
6. 支持 --story 参数启用连环画故事模式
7. 生成具有连续故事感的图片序列，通过统一的主体元素串联
8. 支持多种故事载体类型：山水、时间、人物、自然、旅程、季节
9. 所有图片保持视觉连续性和叙事连贯性，像一本连环画一样

使用示例：
  # 普通模式
  python text_to_images.py "春天来了，小猫在花园里玩耍"
  
  # 连环画故事模式
  python text_to_images.py --story "人生就像一场旅行，不在乎目的地"
  python text_to_images.py --story --carrier "山水" "岁月如歌，时光荏苒"
  python text_to_images.py --story --carrier "人物" --style "水墨画风格" "少年不识愁滋味"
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


def split_text_by_llm(text: str, story_mode: bool = False, story_carrier: str = None) -> tuple:
    """
    调用大模型根据文案语义进行拆分，并为每个片段生成文生图 prompt
    
    优化策略：
    - 普通模式：第一张图片生成吸引力开头，后续按原文案拆分
    - 连环画模式：生成具有连续故事感的图片序列，通过统一的主体元素（山水、时间、人物等）串联
    
    Args:
        text (str): 输入的文案
        story_mode (bool): 是否启用连环画故事模式
        story_carrier (str): 故事载体类型，如 "山水"、"时间"、"人物"、"季节"、"旅程" 等
    
    Returns:
        tuple: (scenes, voice_text, story_context)
            - scenes: 拆分后的结果列表，每个元素是一个字典，包含：
                - scene_description: 文生图 prompt（根据文案理解生成的图片场景描述）
                - display_text: 要显示在图片上的文案
                - is_hook: 是否是吸引力开头（第一张为True）
                - story_element: 连环画模式下的故事元素描述（用于保持连续性）
            - voice_text: 完整的语音合成文案（所有场景 display_text 的拼接）
            - story_context: 连环画模式下的故事上下文信息（普通模式为None）
    """
    try:
        logger.info(f"开始拆分文案: {text}")
        logger.info(f"连环画模式: {story_mode}, 故事载体: {story_carrier}")
        
        if story_mode:
            # 连环画故事模式的 prompt
            if story_carrier:
                carrier_instruction = f"""
⚠️ 用户指定的故事载体为「{story_carrier}」，请严格按照此载体类型设计主体元素。"""
            else:
                carrier_instruction = """
⚠️ 请根据文案内容**自动选择最合适的故事载体类型**，选择依据如下：
   - 如果文案涉及自然风景、山川河流、风景变化 → 选择「山水」载体
   - 如果文案涉及时间流逝、岁月变迁、成长衰老 → 选择「时间」载体
   - 如果文案涉及人物经历、情感故事、人生感悟 → 选择「人物」载体
   - 如果文案涉及植物生长、花开花落、自然循环 → 选择「自然」载体
   - 如果文案涉及旅行、行走、从一地到另一地 → 选择「旅程」载体
   - 如果文案涉及四季更替、春夏秋冬、季节变化 → 选择「季节」载体
   
请在 story_context 中明确说明你选择的载体类型及选择理由。"""
            
            prompt = f"""你是一个专业的连环画故事创作和文生图 prompt 生成助手，擅长制作具有连续故事感的图文内容。

请完成以下任务：
1. 分析输入文案的核心主题、情感和叙事脉络
2. 设计一个贯穿所有图片的**统一主体元素**（故事载体）
3. 将文案拆分成多个场景，每个场景都要体现故事的递进和连续性
4. 为每个场景生成具有连环画风格的文生图 prompt
{carrier_instruction}

【连环画故事设计原则】：
⚠️ 核心要求：所有图片必须具有**视觉连续性**和**叙事连贯性**，像一本连环画一样

1. **统一的主体元素**：
   - 选择一个贯穿始终的主体元素作为故事载体
   - 可选载体类型：
     * 山水变化：同一座山/河流在不同时刻、不同季节、不同天气下的变化（适合自然风景、哲理感悟类文案）
     * 时间流转：从清晨到黄昏、从春到冬、从年轻到年老（适合时光流逝、岁月感慨类文案）
     * 人物旅程：同一个人物在不同场景中的经历和成长（适合人生故事、情感经历类文案）
     * 自然意象：一棵树、一朵花、一片云的生命历程（适合生命感悟、自然哲理类文案）
     * 空间移动：从一个地方到另一个地方的旅途（适合旅行、探索、追寻类文案）
     * 季节轮回：春夏秋冬的循环变化（适合四季、轮回、周期类文案）
   - 主体元素在每张图片中都要出现，但状态/环境会随故事发展而变化

2. **叙事递进感**：
   - 第一张：故事的起点/引子，建立场景和氛围
   - 中间：故事的发展和转折，情感逐渐深入
   - 最后：故事的高潮或升华，情感达到顶点

3. **视觉风格统一**：
   - 所有图片保持相同的艺术风格和色调基调
   - 构图方式保持一致性（如都是远景、都是特写等）
   - 光影氛围随故事情绪变化但保持协调

4. **场景描述要求**：
   - 每个 scene_description 必须明确描述主体元素的当前状态
   - 必须说明与上一张图片的视觉关联
   - 必须体现故事的时间/空间/情感进展

请按以下JSON格式输出：
{{
  "story_context": {{
    "main_carrier": "主体载体描述（如：一位穿着青色长衫的旅人）",
    "carrier_type": "载体类型（山水/时间/人物/自然/旅程/季节）",
    "carrier_selection_reason": "选择此载体类型的理由（分析文案内容后的选择依据）",
    "visual_style": "统一的视觉风格描述",
    "color_tone": "整体色调基调",
    "narrative_arc": "叙事弧线简述"
  }},
  "scenes": [
    {{
      "display_text": "文案片段1",
      "scene_description": "场景1的详细描述，必须包含主体元素",
      "story_element": "主体元素在此场景的状态描述",
      "narrative_position": "起点/发展/转折/高潮/升华"
    }},
    {{
      "display_text": "文案片段2",
      "scene_description": "场景2的详细描述，说明与场景1的视觉关联",
      "story_element": "主体元素的变化状态",
      "narrative_position": "发展"
    }}
  ]
}}

输入文案：
{text}

请输出JSON格式的结果："""
        else:
            # 普通模式的 prompt（保持原有逻辑）
            prompt = f"""你是一个专业的文案拆分和文生图 prompt 生成助手，擅长制作吸引人的短视频图文内容。

请完成以下任务：
1. 分析输入文案的核心主题和情感
2. 生成一个有吸引力的开头文案（hook），用于第一张图片
3. 将**完整的原文案**按语义拆分成多个独立的片段，用于后续图片
4. 为每个片段（包括开头）生成对应的文生图 prompt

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

【后续图片 - 原文案完整拆分】：
⚠️ 非常重要：
- **必须使用完整的原文案进行拆分**，不要遗漏任何内容
- **不要局限于3-4张图片**，根据文案长度可以拆分成5-10张甚至更多
- 每个片段的 display_text 控制在20-30字以内，便于阅读
- 按照原文案的语义自然拆分，保持内容的连贯性和递进感
- 每张图片的内容要与拆分的文案片段一一对应
- 确保所有原文案内容都被覆盖，不要省略或合并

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
            # 移除第一行和最后一行的 ``` 标记
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            result_text = '\n'.join(lines)
        
        try:
            data = json.loads(result_text)
            
            # 连环画故事模式的解析
            if story_mode and isinstance(data, dict) and 'story_context' in data and 'scenes' in data:
                cleaned_scenes = []
                story_context = data.get('story_context', {})
                
                logger.info("="*40)
                logger.info("连环画故事模式解析结果:")
                logger.info(f"  主体载体: {story_context.get('main_carrier', '未指定')}")
                logger.info(f"  载体类型: {story_context.get('carrier_type', '未指定')}")
                if story_context.get('carrier_selection_reason'):
                    logger.info(f"  选择理由: {story_context.get('carrier_selection_reason')}")
                logger.info(f"  视觉风格: {story_context.get('visual_style', '未指定')}")
                logger.info(f"  色调基调: {story_context.get('color_tone', '未指定')}")
                logger.info(f"  叙事弧线: {story_context.get('narrative_arc', '未指定')}")
                logger.info("="*40)
                
                # 处理连环画场景
                for scene in data['scenes']:
                    if isinstance(scene, dict) and 'scene_description' in scene and 'display_text' in scene:
                        cleaned_scenes.append({
                            'scene_description': scene['scene_description'].strip(),
                            'display_text': scene['display_text'].strip(),
                            'is_hook': False,
                            'story_element': scene.get('story_element', '').strip(),
                            'narrative_position': scene.get('narrative_position', '').strip()
                        })
                
                if cleaned_scenes:
                    logger.info(f"连环画拆分完成，共 {len(cleaned_scenes)} 个场景")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        position = scene.get('narrative_position', '')
                        position_tag = f'[{position}]' if position else ''
                        logger.info(f"场景 {i} {position_tag}:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")
                        logger.info(f"  故事元素: {scene.get('story_element', '')}")
                    
                    # 生成语音合成文案
                    voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
                    
                    return cleaned_scenes, voice_text, story_context
            
            # 普通模式：验证新格式，包含 hook 和 segments
            elif isinstance(data, dict) and 'hook' in data and 'segments' in data:
                cleaned_scenes = []
                
                # 处理 hook（吸引力开头）
                hook = data['hook']
                if isinstance(hook, dict) and 'scene_description' in hook and 'display_text' in hook:
                    cleaned_scenes.append({
                        'scene_description': hook['scene_description'].strip(),
                        'display_text': hook['display_text'].strip(),
                        'is_hook': True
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
                            'is_hook': False
                        })
                
                if cleaned_scenes:
                    # 统计各类型数量
                    hook_count = sum(1 for s in cleaned_scenes if s.get('is_hook'))
                    segment_count = len(cleaned_scenes) - hook_count
                    logger.info(f"拆分完成，共 {len(cleaned_scenes)} 个场景（{hook_count}个开头 + {segment_count}个原文案片段）")
                    for i, scene in enumerate(cleaned_scenes, 1):
                        tag = '[开头]' if scene.get('is_hook') else ''
                        logger.info(f"场景 {i} {tag}:")
                        logger.info(f"  场景描述: {scene['scene_description']}")
                        logger.info(f"  显示文案: {scene['display_text']}")
                    
                    # 生成语音合成文案：拼接所有场景的 display_text（开头 + 原文案片段）
                    voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
                    
                    return cleaned_scenes, voice_text, None
            
            # 兼容旧格式：直接是列表
            elif isinstance(data, list):
                cleaned_scenes = []
                for scene in data:
                    if isinstance(scene, dict) and 'scene_description' in scene and 'display_text' in scene:
                        cleaned_scenes.append({
                            'scene_description': scene['scene_description'].strip(),
                            'display_text': scene['display_text'].strip(),
                            'is_hook': False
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
                        return cleaned_scenes, voice_text, None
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
                    'is_hook': False
                })
        
        logger.info(f"拆分完成（备用方案），共 {len(cleaned_scenes)} 个场景")
        for i, scene in enumerate(cleaned_scenes, 1):
            logger.info(f"场景 {i}:")
            logger.info(f"  场景描述: {scene['scene_description']}")
            logger.info(f"  显示文案: {scene['display_text']}")
        
        # 生成语音合成文案：拼接所有场景的 display_text
        voice_text = "\n".join([scene['display_text'] for scene in cleaned_scenes])
        return cleaned_scenes, voice_text, None
        
    except Exception as e:
        logger.error(f"拆分文案时发生错误: {e}")
        import traceback
        traceback.print_exc()
        # 如果拆分失败，返回原文案作为单个场景
        display_text = text[:20] if len(text) > 20 else text
        return [{
            'scene_description': text,
            'display_text': display_text,
            'is_hook': False
        }], display_text, None

def generate_image_from_prompt(prompt_text: str, display_text: str = None, size: str = "1440x2560",
                                character_description: str = None, style: str = None,
                                story_context: dict = None, story_element: str = None,
                                scene_index: int = None, total_scenes: int = None) -> str:
    """
    根据提示词生成图片，并在图片上显示文案
    
    Args:
        prompt_text (str): 场景描述提示词
        display_text (str): 要在图片上显示的文案（由大模型生成）
        size (str): 图片尺寸，默认为 "1440x2560" (9:16比例)
        character_description (str): 形象描述，如果提供则加入到 prompt 中
        style (str): 图片风格描述，如"漫画风格"、"现实风格"、"宫崎骏风格"等
        story_context (dict): 连环画模式的故事上下文信息
        story_element (str): 当前场景的故事元素描述
        scene_index (int): 当前场景索引（从1开始）
        total_scenes (int): 总场景数
    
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
        if story_context:
            logger.info(f"连环画模式 - 场景 {scene_index}/{total_scenes}")
        
        # 如果没有指定显示文案，使用场景描述
        text_to_display = display_text if display_text else prompt_text
        logger.info(f"图片上显示的文案: {text_to_display}")
        
        # 构建 prompt
        prompt_parts = [prompt_text]
        
        # 连环画模式：添加故事上下文信息以保持视觉连续性
        if story_context:
            main_carrier = story_context.get('main_carrier', '')
            visual_style = story_context.get('visual_style', '')
            color_tone = story_context.get('color_tone', '')
            
            # 添加连环画风格约束
            story_style_parts = []
            if main_carrier:
                story_style_parts.append(f"画面主体元素：{main_carrier}")
            if visual_style:
                story_style_parts.append(f"视觉风格：{visual_style}")
            if color_tone:
                story_style_parts.append(f"色调：{color_tone}")
            if story_element:
                story_style_parts.append(f"主体状态：{story_element}")
            
            # 添加连续性提示
            if scene_index and total_scenes:
                if scene_index == 1:
                    story_style_parts.append("这是连环画的开篇，建立场景和氛围")
                elif scene_index == total_scenes:
                    story_style_parts.append("这是连环画的结尾，情感达到高潮或升华")
                else:
                    story_style_parts.append(f"这是连环画的第{scene_index}幅，保持与前后画面的视觉连贯性")
            
            if story_style_parts:
                prompt_parts.append("，".join(story_style_parts))
        
        # 添加用户指定的风格
        if style:
            prompt_parts.append(f"图片风格：{style}")
        
        # 添加形象描述
        if character_description:
            prompt_parts.append(f"画面中的人物形象：{character_description}")
        
        # 添加文字显示要求
        prompt_parts.append(f'图片上方居中显示标题文字"{text_to_display}"，字体风格：简洁优雅的手写体，白色字体，略带阴影增加可读性，文字大小适中（字号约40-50px），像标题一样简洁展示在图片顶部区域，不要占据太多画面空间，让主体画面保持完整，文字单行或最多两行显示')
        
        full_prompt = "，".join(prompt_parts)
        
        logger.info(f"完整提示词: {full_prompt}")
        
        # 构建请求参数
        request_params = {
            "model": "doubao-seedream-4-5-251128",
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
                               style: str = None, story_mode: bool = False, story_carrier: str = None) -> list:
    """
    根据文案生成图片的主函数
    
    Args:
        text (str): 输入的文案
        size (str): 图片尺寸，默认为 "1440x2560"
        character_description (str): 形象描述，如果提供则加入到每张图片的 prompt 中
        style (str): 图片风格描述，如"漫画风格"、"现实风格"、"宫崎骏风格"等
        story_mode (bool): 是否启用连环画故事模式
        story_carrier (str): 故事载体类型，如 "山水"、"时间"、"人物"、"季节"、"旅程" 等
    
    Returns:
        list: 生成的图片文件路径列表
    """
    logger.info("="*60)
    logger.info("开始文案转图片任务")
    logger.info(f"输入文案: {text}")
    if character_description:
        logger.info(f"形象描述: {character_description}")
    if style:
        logger.info(f"图片风格: {style}")
    if story_mode:
        logger.info(f"连环画模式: 已启用")
        if story_carrier:
            logger.info(f"故事载体: {story_carrier}")
    logger.info("="*60)
    
    # 1. 创建输出目录
    output_dir = create_output_directory()
    
    # 2. 调用大模型拆分文案（返回场景列表、语音合成文案和故事上下文）
    scenes, voice_text, story_context = split_text_by_llm(text, story_mode=story_mode, story_carrier=story_carrier)
    
    if not scenes:
        logger.error("文案拆分失败，没有生成任何场景")
        return []
    
    # 3. 保存拆分结果到文件
    scenes_file = os.path.join(output_dir, "scenes.txt")
    with open(scenes_file, 'w', encoding='utf-8') as f:
        f.write(f"原始文案:\n{text}\n\n")
        
        # 如果是连环画模式，保存故事上下文
        if story_mode and story_context:
            f.write("="*40 + "\n")
            f.write("连环画故事上下文:\n")
            f.write(f"  主体载体: {story_context.get('main_carrier', '未指定')}\n")
            f.write(f"  载体类型: {story_context.get('carrier_type', '未指定')}\n")
            if story_context.get('carrier_selection_reason'):
                f.write(f"  选择理由: {story_context.get('carrier_selection_reason')}\n")
            f.write(f"  视觉风格: {story_context.get('visual_style', '未指定')}\n")
            f.write(f"  色调基调: {story_context.get('color_tone', '未指定')}\n")
            f.write(f"  叙事弧线: {story_context.get('narrative_arc', '未指定')}\n")
            f.write("="*40 + "\n\n")
        
        f.write(f"拆分场景 (共 {len(scenes)} 个):\n")
        for i, scene in enumerate(scenes, 1):
            is_hook = scene.get('is_hook', False)
            narrative_position = scene.get('narrative_position', '')
            story_element = scene.get('story_element', '')
            
            if story_mode:
                tag = f'[{narrative_position}] ' if narrative_position else ''
            else:
                tag = '[吸引力开头] ' if is_hook else ''
            
            f.write(f"\n{i}. {tag}场景描述: {scene['scene_description']}\n")
            f.write(f"   显示文案: {scene['display_text']}\n")
            if story_element:
                f.write(f"   故事元素: {story_element}\n")
    logger.info(f"场景描述已保存到: {scenes_file}")
    
    # 4. 保存语音合成文案到文件
    voice_file = os.path.join(output_dir, "voice_text.txt")
    with open(voice_file, 'w', encoding='utf-8') as f:
        f.write(voice_text)
    logger.info(f"语音合成文案已保存到: {voice_file}")
    
    # 5. 如果是连环画模式，保存故事上下文到 JSON 文件
    if story_mode and story_context:
        import json
        context_file = os.path.join(output_dir, "story_context.json")
        with open(context_file, 'w', encoding='utf-8') as f:
            json.dump(story_context, f, ensure_ascii=False, indent=2)
        logger.info(f"故事上下文已保存到: {context_file}")
    
    # 6. 根据拆分的内容生成图片
    generated_files = []
    total_scenes = len(scenes)
    
    for i, scene in enumerate(scenes, 1):
        try:
            scene_description = scene['scene_description']
            display_text = scene['display_text']
            is_hook = scene.get('is_hook', False)
            story_element = scene.get('story_element', '')
            narrative_position = scene.get('narrative_position', '')
            
            if story_mode:
                tag = f'[{narrative_position}]' if narrative_position else ''
            else:
                tag = '[吸引力开头]' if is_hook else ''
            
            logger.info(f"\n{'='*40}")
            logger.info(f"生成第 {i}/{total_scenes} 张图片 {tag}")
            logger.info(f"场景描述: {scene_description}")
            logger.info(f"显示文案: {display_text}")
            if story_element:
                logger.info(f"故事元素: {story_element}")
            logger.info(f"{'='*40}")
            
            # 生成图片，传入场景描述、显示文案、形象描述、风格和连环画上下文
            image_url = generate_image_from_prompt(
                scene_description,
                display_text=display_text,
                size=size,
                character_description=character_description,
                style=style,
                story_context=story_context if story_mode else None,
                story_element=story_element if story_mode else None,
                scene_index=i,
                total_scenes=total_scenes
            )
            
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
    
    # 7. 输出统计信息
    logger.info("\n" + "="*60)
    logger.info("任务执行完成")
    logger.info(f"  输出目录: {output_dir}")
    logger.info(f"  模式: {'连环画故事模式' if story_mode else '普通模式'}")
    logger.info(f"  场景总数: {total_scenes}")
    logger.info(f"  成功生成: {len(generated_files)} 张图片")
    logger.info(f"  失败数量: {total_scenes - len(generated_files)} 张")
    logger.info(f"  语音文案: {voice_file}")
    logger.info("="*60)
    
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
  # 普通模式
  python text_to_images.py "春天来了，小猫在花园里玩耍，蝴蝶在花丛中飞舞"
  python text_to_images.py --size 1024x1024 "一只可爱的小狗在海边奔跑"
  python text_to_images.py -t "美丽的日落，金色的阳光洒在湖面上"
  python text_to_images.py -c "一个穿着白色连衣裙的年轻女孩，长发飘飘" "春天来了，花开满园"
  python text_to_images.py --style "宫崎骏风格" "森林中的小精灵在跳舞"
  python text_to_images.py -c "可爱的卡通女孩" --style "漫画风格" "今天是美好的一天"

  # 连环画故事模式（新功能）
  python text_to_images.py --story "人生就像一场旅行，不在乎目的地，在乎的是沿途的风景"
  python text_to_images.py --story --carrier "山水" "岁月如歌，时光荏苒，转眼间已是白发苍苍"
  python text_to_images.py --story --carrier "人物" --style "水墨画风格" "少年不识愁滋味，爱上层楼"
  python text_to_images.py --story --carrier "时间" "春去秋来，花开花落，人生几何"

支持的风格示例:
  漫画风格、现实风格、宫崎骏风格、水彩画风格、油画风格、
  赛博朋克风格、复古风格、极简风格、3D渲染风格、像素风格、
  水墨画风格、国画风格、连环画风格等

连环画故事载体类型:
  山水 - 同一座山/河流在不同时刻、季节、天气下的变化
  时间 - 从清晨到黄昏、从春到冬、从年轻到年老的时间流转
  人物 - 同一个人物在不同场景中的经历和成长
  自然 - 一棵树、一朵花、一片云的生命历程
  旅程 - 从一个地方到另一个地方的旅途
  季节 - 春夏秋冬的轮回变化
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
    
    # 连环画故事模式参数
    parser.add_argument(
        '--story',
        action='store_true',
        dest='story_mode',
        help='启用连环画故事模式，生成具有连续故事感的图片序列'
    )
    
    parser.add_argument(
        '--carrier',
        dest='story_carrier',
        choices=['山水', '时间', '人物', '自然', '旅程', '季节'],
        help='连环画故事载体类型（仅在 --story 模式下有效）：山水、时间、人物、自然、旅程、季节'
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
    
    # 如果指定了载体但没有启用故事模式，给出提示
    if args.story_carrier and not args.story_mode:
        print("提示：--carrier 参数需要配合 --story 参数使用，已自动启用连环画故事模式")
        args.story_mode = True
    
    # 执行图片生成
    generated_files = generate_images_from_text(
        text.strip(),
        size=args.size,
        character_description=args.character_description,
        style=args.style,
        story_mode=args.story_mode,
        story_carrier=args.story_carrier
    )
    
    if generated_files:
        mode_name = "连环画故事模式" if args.story_mode else "普通模式"
        print(f"\n[{mode_name}] 成功生成 {len(generated_files)} 张图片:")
        for f in generated_files:
            print(f"  - {f}")
    else:
        print("\n图片生成失败")
        sys.exit(1)


if __name__ == "__main__":
    main()
