#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

VIDEO_PATH = "/Users/tiechenglong/.openclaw/workspace/video-output/2026-03-20/20260320103100_年轻人别丢良心理想.mp4"
TITLE = "年轻人别丢良心理想"
DESC = "你还很年轻，将来你会遇到很多人，经历很多事，得到很多，也会失去很多，但无论如何，有两样东西，你绝不能丢弃。一个叫良心，一个叫理想。#励志 #正能量 #人生感悟 #努力"

async def main():
    async with async_playwright() as p:
        # 连接到OpenClaw管理的浏览器实例
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        context = browser.contexts[0]
        # 找到视频号发布页面
        page = None
        for p in context.pages:
            if "channels.weixin.qq.com/platform/post/create" in p.url:
                page = p
                break
        if not page:
            page = await context.new_page()
            await page.goto("https://channels.weixin.qq.com/platform/post/create")
        
        # 点击上传按钮
        upload_btn = page.locator('button:has-text("上传")').first
        if await upload_btn.count() > 0:
            await upload_btn.click()
        
        # 等待文件输入元素出现
        await page.wait_for_timeout(3000)
        
        # 上传文件
        file_input = page.locator('input[type="file"]').first
        if await file_input.count() > 0:
            await file_input.set_input_files(VIDEO_PATH)
            print("视频上传中，请等待...")
            # 等待上传完成（22M视频等待30秒）
            await page.wait_for_timeout(30000)
        
        # 填写短标题
        title_input = page.locator('input[placeholder*="短标题"]').first
        if await title_input.count() > 0:
            await title_input.fill(TITLE)
            print("短标题填写完成")
        
        # 填写描述
        desc_area = page.locator('text=添加描述').first
        if await desc_area.count() > 0:
            await desc_area.click()
            await page.wait_for_timeout(1000)
            await page.keyboard.type(DESC)
            print("描述填写完成")
        
        # 勾选原创
        original_check = page.locator('input[type="checkbox"]').first
        if await original_check.count() > 0:
            await original_check.check()
            print("原创声明已勾选")
            # 处理原创声明确认弹窗，最多等待3秒
            try:
                confirm_btn = page.locator('button:has-text("确认")').first
                await confirm_btn.click(timeout=3000)
                print("原创协议已确认")
            except:
                print("无原创确认弹窗，跳过")
        
        # 点击发表
        await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        await page.wait_for_timeout(1000)
        publish_btn = page.locator('button:has-text("发表")').first
        if await publish_btn.count() > 0:
            # 如果有遮挡，使用force点击
            await publish_btn.click(force=True)
            print("已点击发表按钮，发布完成！")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
