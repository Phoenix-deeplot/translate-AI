# 知树翻译 (ZhiShu Reading)

保留英文原文的自适应英文阅读与学习引擎。通过词频分级、词根透明度识别、59,381 词离线词典与按需 AI 语境解析，在尽量不打断阅读心流的前提下降低理解成本，同时沉淀个人语言资产。

---

## 核心特性

- **无感沉浸阅读**：无花哨色块干扰，仅对超纲生词与重要短语提供极简行上 `<ruby>` 微注；轻度生词保留点状提示，鼠标悬停 350ms 浮现轻提示，配合 WPM 阅读速度自适应微调。
- **59,381 词离线词库**：内置 ECDICT 核心与学术词库（含音标、CEFR 标签与中文释义），不联网、不调大模型也能秒查绝大多数单词。
- **按需 AI 语义增强**：支持划词翻译/短语解析、段落按需译文、长难句主干拆解与专业概念解释，结果永久缓存。
- **双模式架构**：
  - **桌面完整版 (`APP_MODE=desktop`)**：支持无限 AI 解析、自定义云端 API Key、Ollama 以及直接加载本地 `.gguf` 模型文件，SQLite 永久保存个人书库与生词本。
  - **Web 试用版 (`APP_MODE=web_trial`)**：免注册即开即用，隐藏 Key 设置，单人 6 小时限 3 次 AI 解析并引导下载桌面版。
- **内容源闭环**：支持导入 TXT / Markdown / EPUB / 文本型 PDF / 网页 URL，并内置 arXiv 论文、Project Gutenberg 原版书库与 RSS 订阅中心。

---

## 本地开发运行

### 1. 启动后端（端口 8000）
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

### 2. 启动前端（端口 5173）
```powershell
cd frontend
npm install
npm run dev
```

打开浏览器访问 `http://localhost:5173`（已适配移动端 PWA 与桌面端）。

---

## 桌面端打包（Windows）

```powershell
powershell -ExecutionPolicy Bypass -File .\build_desktop.ps1
```
打包完成后生成 `backend\dist\知树翻译\知树翻译.exe`，双击即可启动原生桌面窗口，个人数据自动保存在 `%LOCALAPPDATA%\ZhishuReading\data`。

---

## 部署 Web 试用版到 Railway

1. 将代码推送到 GitHub（`.gitignore` 会自动忽略 `.venv`、`node_modules` 和打包产物），或在项目根目录使用 Railway CLI：
   ```bash
   railway login
   railway init
   railway up
   railway domain   # 生成公网 HTTPS 域名
   ```
2. 在 Railway 控制台 **Variables** 中配置环境变量：
   - `APP_MODE=web_trial`
   - `DEEPSEEK_API_KEY=你的Key`（或 `DASHSCOPE_API_KEY`）
   - `DESKTOP_DOWNLOAD_URL=桌面版压缩包下载地址`
3. 在 **Settings → Networking** 确认暴露端口为 `8000`。
