#!/usr/bin/env python3
"""
微信视频号全自动发布 v2 优化版
"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        # 连接到浏览器
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        context = browser.contexts[0]
        page = context.pages[0]
        
        # 1. 等待上传完成
        print("等待视频上传完成...")
        await page.wait_for_timeout(40000)
        
        # 2. 填写短标题
        print("填写短标题...")
        title_input = page.locator('input[placeholder*="短标题"]').first
        if await title_input.count() > 0:
            await title_input.fill("治愈励志文案", force=True)
        
        await page.wait_for_timeout(2000)
        
        # 3. 填写视频描述
        print("填写视频描述...")
        desc = "再大的事，到了明天就是小事，再深的痛，过去了就把它忘记，就算全世界都抛弃了你 #励志 #正能量 #人生感悟 #努力"
        
        # 优先使用contenteditable
        desc_editable = page.locator('div[contenteditable="true"]').first
        if await desc_editable.count() > 0:
            await desc_editable.click(force=True)
            await page.wait_for_timeout(1000)
            await desc_editable.fill(desc, force=True)
        else:
            # 尝试点击添加描述后输入
            add_desc = page.locator('text=添加描述').first
            if await add_desc.count() > 0:
                await add_desc.click(force=True)
                await page.wait_for_timeout(1000)
                await page.keyboard.type(desc)
        
        await page.wait_for_timeout(3000)
        
        # 4. 点击发表
        print("点击发表...")
        publish_btn = page.locator('button:has-text("发表"), button:has-text("直接发表")').first
        if await publish_btn.count() > 0:
            # 滚动到按钮位置
            await publish_btn.scroll_into_view_if_needed()
            await page.wait_for_timeout(1000)
            await publish_btn.click(force=True)
            await page.wait_for_timeout(10000)
            print("发布成功！")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
