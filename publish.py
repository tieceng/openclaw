#!/usr/bin/env python3
"""
微信视频号全自动发布完整流程
"""
import asyncio
import time
from playwright.async_api import async_playwright

class WeixinVideoPublisher:
    def __init__(self, cdp_url="http://127.0.0.1:18800"):
        self.cdp_url = cdp_url
        self.browser = None
        self.page = None
    
    async def connect(self):
        """连接到浏览器"""
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.connect_over_cdp(self.cdp_url)
        context = self.browser.contexts[0] if self.browser.contexts else None
        self.page = context.pages[0] if context and context.pages else None
        return self.page is not None
    
    async def navigate_to_publish(self):
        """导航到发布页面"""
        await self.page.goto("https://channels.weixin.qq.com/platform/post/create")
        await self.page.wait_for_timeout(3000)
    
    async def upload_video(self, video_path):
        """上传视频"""
        # 点击上传按钮
        upload_btn = self.page.locator('button:has-text("上传")').first
        if await upload_btn.count() > 0:
            await upload_btn.click()
        
        await self.page.wait_for_timeout(1000)
        
        # 设置文件
        file_input = self.page.locator('input[type="file"]').first
        if await file_input.count() > 0:
            await file_input.set_input_files(video_path)
        
        # 等待上传完成
        await self.page.wait_for_timeout(15000)  # 延长上传等待时间
        return True
    
    async def fill_form(self, title, description):
        """填写表单 - 改进版支持多种描述输入方式"""
        # 填写标题
        title_input = self.page.locator('input[placeholder*="短标题"]').first
        if await title_input.count() > 0:
            await title_input.fill(title)
        
        # 填写描述 - 多种方式尝试
        desc_editables = await self.page.locator('div[contenteditable="true"]').all()
        if desc_editables:
            for elem in desc_editables:
                try:
                    await elem.click()
                    await elem.fill(description)
                    break
                except:
                    continue
        else:
            desc_area = self.page.locator('text=添加描述').first
            if await desc_area.count() > 0:
                await desc_area.click()
                await self.page.wait_for_timeout(500)
                await self.page.keyboard.type(description)
            else:
                desc_textarea = self.page.locator('textarea').first
                if await desc_textarea.count() > 0:
                    await desc_textarea.fill(description)
        
        await self.page.wait_for_timeout(1000)
        return True
    
    async def publish(self):
        """点击发布"""
        # 滚动到页面底部确保按钮可见
        await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await self.page.wait_for_timeout(500)
        
        publish_btn = self.page.locator('button:has-text("发表")').first
        if await publish_btn.count() > 0:
            await publish_btn.click()
            await self.page.wait_for_timeout(5000)
            return True
        return False
    
    async def close(self):
        """关闭浏览器连接"""
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
    
    async def run(self, video_path, title, description):
        """运行完整流程"""
        try:
            if not await self.connect():
                return False, "Failed to connect to browser"
            
            await self.navigate_to_publish()
            await self.upload_video(video_path)
            await self.fill_form(title, description)
            success = await self.publish()
            
            return success, "Published successfully" if success else "Failed to publish"
        except Exception as e:
            return False, str(e)
        finally:
            await self.close()


async def main():
    # 配置要发布的视频信息
    video_path = "/Users/tiechenglong/.openclaw/workspace/video-output/2026-03-24/20260324092800_播种与收获.mp4"
    title = "播种与收获"
    description = "不管做什么，都不要急于回报!因为播种和收获不在一个季节!但只要你播下种，持续下去用心耕耘就一定会有收获。让我们种下善良、努力、健康、美丽的种子不断生根发芽，努力灌溉成长!终会收获健康、美丽、幸福、价值的人生! #励志 #正能量 #人生感悟 #努力"
    
    max_retries = 10
    retry_interval = 60  # 秒
    
    for attempt in range(max_retries):
        print(f"尝试发布第 {attempt + 1}/{max_retries} 次")
        publisher = WeixinVideoPublisher()
        success, message = await publisher.run(
            video_path=video_path,
            title=title,
            description=description
        )
        print(f"结果: {success}, {message}")
        if success:
            print("发布成功！")
            exit(0)
        else:
            print(f"发布失败，等待 {retry_interval} 秒后重试...")
            time.sleep(retry_interval)
    
    print("所有重试都失败了")
    exit(1)

if __name__ == "__main__":
    asyncio.run(main())
