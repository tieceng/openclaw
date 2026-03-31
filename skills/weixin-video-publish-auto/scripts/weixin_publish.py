#!/usr/bin/env python3
"""
微信视频号全自动发布脚本 - 最终版
用法: python weixin_publish.py <视频路径> <标题> <描述>
"""

import asyncio
import sys
from playwright.async_api import async_playwright

CDP_URL = "http://127.0.0.1:18800"


class WeixinVideoPublisher:
    """微信视频号自动发布器"""
    
    def __init__(self, cdp_url=CDP_URL):
        self.cdp_url = cdp_url
        self.browser = None
        self.page = None
        self.playwright = None
    
    async def connect(self):
        """连接到 OpenClaw 浏览器"""
        print(f"[1/5] 连接到浏览器: {self.cdp_url}")
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.connect_over_cdp(self.cdp_url)
        context = self.browser.contexts[0] if self.browser.contexts else None
        self.page = context.pages[0] if context and context.pages else None
        
        # 处理对话框（仅在对话框出现时处理）
        if self.page:
            async def handle_dialog(dialog):
                try:
                    await dialog.accept()
                except:
                    pass
            self.page.on("dialog", lambda dialog: asyncio.create_task(handle_dialog(dialog)))
            print("  ✓ 连接成功")
            return True
        else:
            print("  ✗ 连接失败，未找到页面")
            return False
    
    async def navigate_to_publish(self):
        """导航到发布页面"""
        print("[2/5] 导航到视频号发布页面")
        await self.page.goto("https://channels.weixin.qq.com/platform/post/create")
        await self.page.wait_for_timeout(3000)
        print("  ✓ 页面加载完成")
    
    async def upload_video(self, video_path):
        """上传视频文件"""
        print(f"[3/5] 上传视频: {video_path}")
        
        # 点击上传按钮触发文件输入元素
        upload_btn = self.page.locator('button:has-text("上传")').first
        if await upload_btn.count() > 0:
            await upload_btn.click()
            print("  ✓ 点击上传按钮")
        
        # 等待文件输入元素创建，最多重试 10 次
        file_input = None
        for attempt in range(10):
            await self.page.wait_for_timeout(2000)
            file_input = self.page.locator('input[type="file"]').first
            if await file_input.count() > 0:
                break
            print(f"  第 {attempt+1} 次尝试未找到文件输入元素，继续等待...")
        
        if not file_input or await file_input.count() == 0:
            print("  ✗ 未找到文件输入元素")
            return False
        
        # 设置文件
        await file_input.set_input_files(video_path)
        print("  ✓ 文件已选择")
        
        # 等待上传完成（等待 60 秒）
        print("  ⏳ 等待上传完成...")
        await self.page.wait_for_timeout(60000)
        print("  ✓ 上传完成")
        return True
    
    async def fill_form(self, title, description):
        """填写发布表单"""
        print("[4/5] 填写表单信息")
        
        # 填写短标题 - 使用更通用的选择器
        print("  ⏳ 填写短标题...")
        for attempt in range(5):
            try:
                # 尝试多种选择器
                title_input = (
                    self.page.locator('input[placeholder*="短标题"]').first
                    or self.page.locator('input[placeholder*="概括"]').first
                    or self.page.locator('input[type="text"]').nth(0)
                )
                if await title_input.count() > 0 and await title_input.is_visible():
                    await title_input.click()
                    await self.page.wait_for_timeout(500)
                    await title_input.fill(title)
                    print(f"  ✓ 标题: {title}")
                    break
            except Exception as e:
                print(f"  第 {attempt+1} 次尝试填写标题失败: {e}")
                await self.page.wait_for_timeout(1000)
        
        # 填写描述 - 多种方式尝试
        print("  ⏳ 填写描述...")
        
        # 尝试点击"添加描述"
        for attempt in range(3):
            try:
                desc_btn = self.page.locator('text=添加描述').first
                if await desc_btn.count() > 0 and await desc_btn.is_visible():
                    await desc_btn.click()
                    await self.page.wait_for_timeout(1000)
                    break
            except Exception as e:
                print(f"  点击添加描述失败: {e}")
                await self.page.wait_for_timeout(500)
        
        # 尝试填写描述
        desc_filled = False
        for attempt in range(5):
            try:
                # 尝试 contenteditable
                editables = await self.page.locator('div[contenteditable="true"]').all()
                for i, elem in enumerate(editables):
                    if await elem.is_visible():
                        await elem.click()
                        await self.page.wait_for_timeout(500)
                        await elem.type(description)
                        print(f"  ✓ 描述已填写 (contenteditable {i})")
                        desc_filled = True
                        break
                if desc_filled:
                    break
                
                # 尝试 textarea
                if not desc_filled:
                    desc_textarea = self.page.locator('textarea').first
                    if await desc_textarea.count() > 0 and await desc_textarea.is_visible():
                        await desc_textarea.click()
                        await self.page.wait_for_timeout(500)
                        await desc_textarea.type(description)
                        print("  ✓ 描述已填写 (textarea)")
                        desc_filled = True
                        break
            except Exception as e:
                print(f"  第 {attempt+1} 次尝试填写描述失败: {e}")
                await self.page.wait_for_timeout(1000)
        
        await self.page.wait_for_timeout(3000)
        return True
    
    async def publish(self):
        """点击发表按钮"""
        print("[5/5] 发布视频")
        
        # 滚动到页面底部确保按钮可见
        await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await self.page.wait_for_timeout(500)
        
        publish_btn = self.page.locator('button:has-text("发表")').first
        if await publish_btn.count() > 0:
            await publish_btn.click()
            print("  ✓ 点击发表按钮")
            await self.page.wait_for_timeout(3000)
            return True
        else:
            print("  ✗ 未找到发表按钮")
            return False
    
    async def close(self):
        """关闭浏览器连接"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
    
    async def run(self, video_path, title, description):
        """运行完整发布流程"""
        try:
            if not await self.connect():
                return False, "连接浏览器失败"
            
            await self.navigate_to_publish()
            
            if not await self.upload_video(video_path):
                return False, "视频上传失败"
            
            await self.fill_form(title, description)
            
            if await self.publish():
                return True, "发布成功"
            else:
                return False, "发布失败"
                
        except Exception as e:
            return False, f"异常: {str(e)}"
        finally:
            await self.close()


async def main():
    """主函数"""
    if len(sys.argv) < 4:
        print("用法: python weixin_publish.py <视频路径> <标题> <描述>")
        print("示例: python weixin_publish.py /path/to/video.mp4 '志气决定成败' '文案内容 #话题'")
        sys.exit(1)
    
    video_path = sys.argv[1]
    title = sys.argv[2]
    description = sys.argv[3]
    
    print("=" * 50)
    print("微信视频号自动发布")
    print("=" * 50)
    
    publisher = WeixinVideoPublisher()
    success, message = await publisher.run(video_path, title, description)
    
    print("=" * 50)
    if success:
        print(f"✅ {message}")
    else:
        print(f"❌ {message}")
    print("=" * 50)
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    asyncio.run(main())
