# Local Code Helper

基于 OpenRouter 的本地 AI 代码助手。加载项目代码、进行多轮上下文对话、生成结构化修改建议，经人工确认后安全应用到文件中。

## 功能概览

- **多对话管理** — 创建、切换、删除、重命名对话，每个对话独立保存历史与模型选择。
- **多项目路径** — 同时关联多个项目目录，在对话中查看和引用不同项目的代码。
- **模型切换** — 通过模型面板按公司浏览可用 AI 模型，对话记忆所选模型。面板自动排除语音、图像、视频等专用模型（仅展示 `chat: true`）。
- **普通聊天模式** — 不关联项目路径时作为通用 AI 助手使用，支持 Markdown 渲染和代码高亮。
- **修改建议模式** — AI 分析项目代码后输出结构化 JSON 修改建议，右侧面板逐条预览并支持一键应用。
- **安全应用修改** — 支持替换、插入、删除代码块及创建文件/文件夹，所有操作前自动备份原文件到 `.code_helper_backups`。
- **项目文件树** — 可视化展示项目结构，支持展开/折叠目录，勾选需要 AI 重点阅读的文件。
- **上下文对话** — 自动将项目结构和勾选文件的代码内容作为对话上下文发送给 AI。

## 技术栈

- 后端：Python + FastAPI + OpenRouter API
- 前端：原生 HTML / CSS / JS + Jinja2 模板
- 存储：JSON 文件持久化对话数据
- 安全：全文扫描唯一定位代码块 + 自动备份

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

复制 `.env.example` 为 `.env`，填入你的 OpenRouter API Key：

```bash
cp .env.example .env
```

编辑 `.env`：

```env
OPENROUTER_API_KEY=你的_api_key
OPENROUTER_MODEL=deepseek/deepseek-chat
APP_NAME=Local Code Helper
APP_URL=http://localhost
```

> 前往 [OpenRouter Keys](https://openrouter.ai/keys) 创建 API Key。

### 3. 启动

```bash
python app.py
```

浏览器访问 **http://127.0.0.1:8000/**。

## 使用指南

### 基本对话

1. 点击左侧 **＋** 新建对话。
2. 在底部输入框输入问题，按 **Ctrl + Enter** 或点击 **发送**。
3. AI 回复自动渲染 Markdown（标题、列表、链接、代码块等）。

> 未关联项目路径时，对话作为普通 AI 聊天运行。

### 项目设置

1. 点击顶部 **⚙ 项目设置**，在弹窗中添加一个或多个项目路径。
2. 点击 **重新加载项目**，下方出现可展开的项目文件树。
3. 展开文件夹，勾选需要 AI 重点分析的文件。
4. 关闭弹窗后，对话自动带上项目结构与勾选文件的代码。

### 模型切换

1. 点击顶部 **🤖 模型**，模型面板按公司分组列出可用模型。
2. 点击任意模型即可切换，当前对话会记忆该选择。
3. 切换对话时，自动恢复该对话之前使用的模型。

> 面板只展示适合文本对话的模型（已过滤语音、图像、视频等专用模型）。

### 修改建议模式

1. 点击底部 **不用修改建议** 按钮切换为 **生成修改建议**（按钮变绿）。
2. 输入修改需求并发送。
3. AI 分析项目代码后生成结构化修改建议，右侧面板自动打开。
4. 每条建议展示：
   - 目标文件与操作类型（替换 / 插入 / 删除 / 新建）
   - 原代码（红色背景）与新代码（绿色背景）对比
   - 位置检查结果：绿色 = 定位成功，红色 = 无法唯一定位
5. 确认无误后点击 **应用此修改**，系统自动备份原文件并写入新内容。

### 对话管理

- **重命名**：点击顶部 **✎ 重命名对话** 手动设置标题；未手动命名时自动根据首条用户消息生成标题。
- **清空**：点击顶部 **🗑 清空对话** 清除当前对话所有消息。
- **删除**：在左侧列表中点击对话右侧的 **删除** 按钮。

## 项目结构

```text
code-helper/
├── app.py                       # FastAPI 应用入口
├── requirements.txt
├── .env / .env.example
├── .gitignore
├── core/                        # 核心：AI 调用 + 配置 + 提示词
│   ├── config.py                # 环境变量、模型列表、校验
│   ├── prompts.py               # 系统提示词与对话模板
│   └── ai_client.py             # OpenRouter API 封装
├── services/                    # 业务服务层
│   ├── app_helpers.py           # 公共辅助函数（解析、构建上下文）
│   ├── writer.py                # 安全文件写入（替换/插入/删除/创建 + 备份）
│   ├── suggestion_checker.py    # 修改建议前置检查（唯一定位校验）
│   ├── project_reader.py        # 项目文件读取、结构生成（含符号链接保护）
│   └── conversation_store.py    # 多对话 JSON 持久化存储
├── models/                      # 数据模型
│   └── app_models.py            # Pydantic 请求模型
├── routers/                     # API 路由
│   ├── conversations.py         # 对话 CRUD（create/list/load/update/delete/clear）
│   ├── chat.py                  # 普通聊天 + 修改建议生成
│   ├── projects.py              # 文件树、健康检查、模型列表
│   └── modifications.py         # 代码修改应用
├── utils/                       # 工具函数
│   └── utils.py                 # 文本处理、代码定位、JSON 解析
├── static/                      # 前端静态资源
│   ├── app.js                   # 交互逻辑（含 fetch 超时保护）
│   └── style.css                # 样式
└── templates/                   # Jinja2 模板
    └── index.html               # 主页面
```

## API 端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET  | `/` | 主页面 |
| GET  | `/api/health` | 健康检查 |
| GET  | `/api/models` | 获取可用模型列表 |
| GET  | `/api/conversations/list` | 列出所有对话 |
| POST | `/api/conversations/create` | 创建新对话 |
| POST | `/api/conversations/load` | 加载指定对话 |
| POST | `/api/conversations/update` | 更新对话配置 |
| POST | `/api/conversations/delete` | 删除对话 |
| POST | `/api/conversations/clear` | 清空对话记录 |
| POST | `/api/chat-by-conversation` | 发送聊天消息 |
| POST | `/api/modify-suggestions-by-conversation` | 生成修改建议 |
| POST | `/api/apply-modification` | 应用修改建议 |
| GET  | `/api/project-file-tree` | 获取项目文件树 |

## 安全机制

- **自动备份**：所有代码修改前在目标文件所在目录的 `.code_helper_backups/` 下创建带时间戳的备份。
- **唯一定位**：修改建议应用前全文扫描 `expected_old_code` / `anchor_code`，确保可唯一定位后才允许修改。
- **路径限制**：拒绝读取或写入项目目录之外的文件。
- **并发安全**：仅支持单项目路径时应用修改，避免多项目时误操作。
- **符号链接保护**：遍历项目文件时跳过符号链接，防止无限循环。

## 支持的语言

项目读取器支持以下扩展名的文件作为文本文件读取：

`.py` `.js` `.jsx` `.ts` `.tsx` `.html` `.css` `.scss` `.json` `.md` `.yml` `.yaml` `.toml` `.c` `.cpp` `.h` `.hpp` `.java` `.go` `.rs` `.php` `.rb` `.sh` `.sql` `.bat` `.ps1`

## License

MIT
