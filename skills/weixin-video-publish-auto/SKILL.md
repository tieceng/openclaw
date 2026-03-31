---
name: weixin-video-publish-auto
version: "1.0.0"
description: |
  微信视频号全自动发布技能 - 基于 Playwright 的自动化上传方案。
  解决浏览器 upload action 无法直接操作 Ant Design 上传组件的问题，
  通过 Python + Playwright 脚本实现文件自动上传和表单填写。
---

# 微信视频号全自动发布技能

## 核心解决方案

由于视频号助手使用 Ant Design 的上传组件，浏览器原生 `upload` action 无法直接操作（非标准 HTML input 元素）。

**解决方案**: 使用 Python + Playwright 脚本通过 CDP 连接到已运行的浏览器实例，直接操作文件输入元素。

## 使用流程

### 1. 前置条件

- 浏览器已通过 OpenClaw 启动 (`browser start`)
- 视频号助手已登录
- 视频文件已准备好

### 2. 文件上传脚本

```python
#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

VIDEO_PATH = "/path/to/video.mp4"

async def upload_video():
    async with async_playwright() as p:
        # 连接到已运行的 OpenClaw 浏览器
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        context = browser.contexts[0] if browser.contexts else await browser.new_context()
        page = context.pages[0] if context.pages else await context.new_page()
        
        # 点击上传按钮触发文件输入元素创建
        upload_btn = page.locator('button:has-text("上传")').first
        if await upload_btn.count() > 0:
            await upload_btn.click()
        
        # 等待文件输入元素出现
        await page.wait_for_timeout(1000)
        
        # 设置文件
        file_input = page.locator('input[type="file"]').first
        if await file_input.count() > 0:
            await file_input.set_input_files(VIDEO_PATH)
        
        await asyncio.sleep(5)
        await browser.close()

asyncio.run(upload_video())
```

### 3. 表单填写脚本（改进版 - 支持多种描述输入方式）

```python
#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

TITLE = "视频标题"
DESC = "视频描述内容 #话题 #标签"

async def fill_form():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        context = browser.contexts[0]
        page = context.pages[0]
        
        # 填写短标题
        title_input = page.locator('input[placeholder*="短标题"]').first
        if await title_input.count() > 0:
            await title_input.fill(TITLE)
        
        # 填写描述 - 多种方式尝试
        # 方式1: 查找 contenteditable 元素
        desc_editables = await page.locator('div[contenteditable="true"]').all()
        if desc_editables:
            for elem in desc_editables:
                try:
                    await elem.click()
                    await elem.fill(DESC)
                    break
                except:
                    continue
        else:
            # 方式2: 点击描述区域后使用 keyboard
            desc_area = page.locator('text=添加描述').first
            if await desc_area.count() > 0:
                await desc_area.click()
                await page.wait_for_timeout(500)
                await page.keyboard.type(DESC)
            else:
                # 方式3: 查找 textarea
                desc_textarea = page.locator('textarea').first
                if await desc_textarea.count() > 0:
                    await desc_textarea.fill(DESC)
        
        # 添加话题标签
        topic_btn = page.locator('text=#话题').first
        if await topic_btn.count() > 0:
            await topic_btn.click()
        
        await asyncio.sleep(1)
        await browser.close()

asyncio.run(fill_form())
```

### 4. 发布脚本

```python
#!/usr/bin/env python3
import asyncio
from playwright.async_api import async_playwright

async def publish():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:18800")
        context = browser.contexts[0]
        page = context.pages[0]
        
        # 点击发表按钮
        publish_btn = page.locator('button:has-text("发表")').first
        if await publish_btn.count() > 0:
            await publish_btn.click()
            print("Published!")
        
        await asyncio.sleep(3)
        await browser.close()

asyncio.run(publish())
```

## 完整自动化流程

```python
#!/usr/bin/env python3
"""
微信视频号全自动发布完整流程
"""
import asyncio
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
        await self.page.wait_for_timeout(5000)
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
            await self.page.wait_for_timeout(3000)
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


# 使用示例
async def main():
    publisher = WeixinVideoPublisher()
    success, message = await publisher.run(
        video_path="/path/to/video.mp4",
        title="视频标题",
        description="视频描述 #话题"
    )
    print(f"Result: {success}, {message}")

if __name__ == "__main__":
    asyncio.run(main())
```

## 关键要点

### 1. CDP 连接
- OpenClaw 浏览器默认在 `http://127.0.0.1:18800` (openclaw profile)
- 使用 `connect_over_cdp()` 连接到已运行的浏览器实例

### 2. 文件上传技巧
- Ant Design 上传组件需要**先点击按钮**触发文件输入元素创建
- 等待 1 秒后文件输入元素才会出现在 DOM 中
- 然后使用 `set_input_files()` 设置文件

### 3. 表单填写
- 短标题使用标准 input 元素，可直接 fill
- 描述区域使用 contenteditable，需要先 click 再使用 keyboard.type
- **多种方式尝试**: contenteditable → 点击+keyboard → textarea

### 4. 描述填写关键要点

视频号描述区域是一个复杂的富文本编辑器，可能需要以下方式之一：

1. **contenteditable div** (最常见)
   ```python
   desc_editables = await page.locator('div[contenteditable="true"]').all()
   for elem in desc_editables:
       await elem.click()
       await elem.fill(DESC)
   ```

2. **点击后 keyboard 输入**
   ```python
   await page.locator('text=添加描述').click()
   await page.keyboard.type(DESC)
   ```

3. **textarea** (备用)
   ```python
   await page.locator('textarea').fill(DESC)
   ```

### 5. 等待策略
- 上传视频后等待 5 秒确保上传完成
- 每次操作后适当等待，避免页面状态未更新
- 描述填写后等待 1 秒确保内容已保存

## 依赖安装

```bash
pip install playwright
python -m playwright install chromium
```

## 故障排除

### 问题: 找不到文件输入元素
**解决**: 确保先点击上传按钮，等待 1 秒后再查找 input[type="file"]

### 问题: 无法连接到浏览器
**解决**: 检查 CDP 端口是否正确，使用 `browser status` 查看实际端口

### 问题: 发布按钮点击无响应
**解决**: 确保所有必填字段已填写，特别是短标题（≥6字）

### 问题: 描述未正确填充
**解决**: 
- 尝试多种描述输入方式（见上方"描述填写关键要点"）
- 确保点击描述区域后再输入
- 使用 `keyboard.type` 代替 `fill` 有时更有效
- 添加适当的等待时间

## 参考

- 原始任务执行记录: 2026-03-13 16:30-17:05
- 成功发布视频: 志气决定事业成败
- 账号: 春晖相伴
