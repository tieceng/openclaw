#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
微博 CosyVoice TTS 语音合成脚本

调用微博 LLM 代理服务生成语音，并保存为 MP3 文件。

使用示例:
    python weibo_tts.py --text "你好，世界" --output output.mp3
    python weibo_tts.py --text "你好" --voice longyuan_v3 --output output.mp3
"""

import argparse
import base64
import json
import re
import requests
import sys
from pathlib import Path


def generate_speech(
    text: str,
    voice: str = "longyuan_v3",
    model: str = "cosyvoice-v3-flash",
    volume: int = 100,
    output_path: str = "output.mp3"
) -> bool:
    """
    调用微博 CosyVoice API 生成语音并保存为 MP3 文件。

    Args:
        text: 要转换为语音的文本
        voice: 语音角色，默认 longyuan_v3
        model: 模型名称，默认 cosyvoice-v3-flash
        volume: 音量，默认 100
        output_path: 输出文件路径，默认 output.mp3

    Returns:
        bool: 成功返回 True，失败返回 False
    """
    url = "http://mproxy.search.weibo.com/llm/generate"
    
    headers = {
        "Content-Type": "application/json"
    }
    
    # 构建 model_ext JSON 字符串
    model_ext = json.dumps({
        "model": model,
        "text": text,
        "voice": voice,
        "volume": volume
    }, ensure_ascii=False)
    
    payload = {
        "payload": {
            "type": "dashscope",
            "model_id": "cosyvoice",
            "use_ext_first": 1,
            "message": "你是谁",
            "model_ext": model_ext
        },
        "model": "aigc_weibo",
        "sid": "smart_app_zszj"
    }
    
    try:
        print(f"正在生成语音...")
        print(f"  文本: {text[:50]}{'...' if len(text) > 50 else ''}")
        print(f"  语音: {voice}")
        print(f"  模型: {model}")
        print(f"  音量: {volume}")
        
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        
        if response.status_code == 200:
            # 解析 JSON 响应
            try:
                result = response.json()
            except json.JSONDecodeError:
                print("✗ 响应不是有效的 JSON 格式")
                return False
            
            # 检查状态码
            if result.get("status") != 1000:
                print(f"✗ API 返回错误状态: {result.get('status')}")
                print(f"  响应: {result}")
                return False
            
            # 解析嵌套的 data 字段（它是一个 JSON 字符串）
            data_str = result.get("data", "")
            try:
                data = json.loads(data_str)
            except json.JSONDecodeError:
                print("✗ data 字段不是有效的 JSON 格式")
                return False
            
            # 获取音频数据（base64 编码）
            audio_data_uri = data.get("response_data", {}).get("audio", "")
            
            if not audio_data_uri:
                print("✗ 响应中没有找到音频数据")
                return False
            
            # 解析 data URI，提取 base64 数据
            # 格式: data:audio/x-wav;base64,XXXXX
            match = re.match(r'data:audio/[^;]+;base64,(.+)', audio_data_uri)
            if not match:
                print("✗ 音频数据格式不正确")
                return False
            
            base64_data = match.group(1)
            
            # 解码 base64 数据
            try:
                audio_bytes = base64.b64decode(base64_data)
            except Exception as e:
                print(f"✗ Base64 解码失败: {e}")
                return False
            
            # 保存音频文件
            output_file = Path(output_path)
            output_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(output_file, 'wb') as f:
                f.write(audio_bytes)
            
            file_size = len(audio_bytes)
            print(f"✓ 语音生成成功!")
            print(f"  文件: {output_file.absolute()}")
            print(f"  大小: {file_size:,} 字节 ({file_size / 1024:.2f} KB)")
            return True
        else:
            print(f"✗ 请求失败: HTTP {response.status_code}")
            print(f"  响应: {response.text[:200]}")
            return False
            
    except requests.exceptions.Timeout:
        print("✗ 请求超时，请稍后重试")
        return False
    except requests.exceptions.RequestException as e:
        print(f"✗ 网络请求错误: {e}")
        return False
    except Exception as e:
        print(f"✗ 发生错误: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(
        description="微博 CosyVoice TTS 语音合成工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  %(prog)s --text "你好，世界"
  %(prog)s --text "这是一段测试文本" --output test.mp3
  %(prog)s --text "你好" --voice longyuan_v3 --model cosyvoice-v3-flash
        """
    )
    
    parser.add_argument(
        "--text", "-t",
        type=str,
        required=True,
        help="要转换为语音的文本内容"
    )
    
    parser.add_argument(
        "--output", "-o",
        type=str,
        default="output.mp3",
        help="输出 MP3 文件路径 (默认: output.mp3)"
    )
    
    parser.add_argument(
        "--voice", "-v",
        type=str,
        default="longyuan_v3",
        help="语音角色 (默认: longyuan_v3)"
    )
    
    parser.add_argument(
        "--model", "-m",
        type=str,
        default="cosyvoice-v3-flash",
        help="模型名称 (默认: cosyvoice-v3-flash)"
    )
    
    parser.add_argument(
        "--volume",
        type=int,
        default=100,
        help="音量 (默认: 100)"
    )
    
    args = parser.parse_args()
    
    success = generate_speech(
        text=args.text,
        voice=args.voice,
        model=args.model,
        volume=args.volume,
        output_path=args.output
    )
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()

# cd /Users/tiechenglong/.openclaw/workspace/scripts && python3 weibo_tts.py --text "人生就是体验，生活就是经历，没有永远的一帆风顺，没有一直会幸福的人，风雨总会有，所以，与其自暴自弃，还不如想办法应对负面情绪" --output test_output.mp3 --volume 100