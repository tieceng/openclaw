#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

class WeixinVideoPublisher:
    def __init__(self, cdp_url="http://127.0.0.1:18800"):
        self.cdp_url = cdp_url
        self.browser = None
        self.page = None
    
    async def connect(self):
        self.playwright = await async_playwright().start()
        self.browser = await self.playwright.chromium.connect_over_cdp(self.cdp_url)
        context = self.browser.contexts[0] if self.browser.contexts else None
        self.page = context.pages[0] if context and context.pages else None
        return self.page is not None
    
    async def navigate_to_publish(self):
        await self.page.goto("https://channels.weixin.qq.com/platform/post/create")
        await self.page.wait_for_timeout(3000)
    
    async def upload_video(self, video_path):
        upload_btn = self.page.locator('button:has-text("上传")').first
        if await upload_btn.count() > 0:
            await upload_btn.click()
        await self.page.wait_for_timeout(1000)
        file_input = self.page.locator('input[type="file"]').first
        if await file_input.count() > 0:
            await file_input.set_input_files(video_path)
        await self.page.wait_for_timeout(30000) # 等待上传完成，30秒足够
        return True
    
    async def fill_form(self, title, description):
        title_input = self.page.locator('input[placeholder*="短标题"]').first
        if await title_input.count() > 0:
            await title_input.fill(title)
        await self.page.wait_for_timeout(1000)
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
        await self.page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await self.page.wait_for_timeout(500)
        publish_btn = self.page.locator('button:has-text("发表")').first
        if await publish_btn.count() > 0:
            await publish_btn.click()
            await self.page.wait_for_timeout(5000)
            return True
        return False
    
    async def close(self):
        if self.browser:
            await self.browser.close()
        if self.playwright:
            await self.playwright.stop()
    
    async def run(self, video_path, title, description):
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
    publisher = WeixinVideoPublisher()
    success, message = await publisher.run(
        video_path="/Users/tiechenglong/.openclaw/workspace/video-output/2026-03-24/20260324142711_高能量的人有多通透.mp4",
        title="高能量的人有多通透",
        description="当你能量越来越高的时候，你开始真正理解每一个人，没有好坏，没有对错，只是他处在不同的能量频率，呈现出了不同的状态，做了不同的选择。请允许自己做自己，也允许别人做别人，你会活得更洒脱。#励志 #正能量 #人生感悟 #努力"
    )
    print(f"Result: {success}, {message}")

if __name__ == "__main__":
    asyncio.run(main())
