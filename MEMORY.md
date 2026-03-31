
# 长期记忆

## 短视频全自动发布流程
- 完整流程见 memory/2026-03-16.md
- **关键要求**：每次任务必须生成新图片，绝不使用旧图片
- 依赖：
  - text-to-image 脚本需要 `volcengine-python-sdk[ark]` 包
  - weixin-video-publish-auto 脚本需要 `playwright` 包

## 短视频自动生成流水线要求（严格执行）
1. 每次执行先清空generated_images目录，按文件名顺序取materials目录第一个txt文件作为文案
2. 配音使用edge-tts，参数：中文男声zh-CN-YunyangNeural，语速-10%，同步生成字幕
3. 配图使用text-to-image技能，自动拆分文案场景生成对应数量的9:16尺寸图片
4. 视频合成规则：
   - 总时长=配音时长+0.5秒，配音完整不截断
   - 音频配比：配音70%，BGM30%，BGM从audio/bgm目录随机选取
   - 图片切换用小于0.3秒的淡入淡出转场，首帧无黑帧
   - **强制要求**：必须使用所有生成的图片，每张图片分配独立展示时间，输入图片时强制指定`-framerate 25`参数，禁止自动丢帧导致部分图片不显示
5. 生成短标题（无标点、6-16字）和文案说明文件，归档所有中间文件到对应日期目录，原始txt文件从materials目录移除

## 视频号上传操作细节（严格执行）
1. 使用 weixin-video-publish-auto 技能的 weixin_publish.py 脚本
2. 连接到 OpenClaw 浏览器（profile="openclaw"，CDP URL: http://127.0.0.1:18800）
3. 导航到 https://channels.weixin.qq.com/platform/post/create
4. 点击上传按钮，等待 3 秒让文件输入元素出现
5. 使用 Playwright 的 set_input_files() 方法设置视频文件
6. 等待 30 秒让上传完成
7. 填写短标题（≥6 字）和描述（完整文案 + 话题标签）：
   - 描述填写优先逻辑：点击「添加描述」文本触发编辑后，直接使用键盘输入内容，不优先使用contenteditable或textarea填充
   - 如使用textarea填充，必须排除包含「商品链接」的不可见元素，避免匹配错误
8. 点击"发表"按钮，如点击失败自动重试最多3次，每次间隔1分钟
