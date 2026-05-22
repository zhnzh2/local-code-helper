# Local Code Helper

一个本地代码助手项目，支持在网页界面中读取项目文件、进行上下文对话、生成修改建议，并在确认后应用代码修改。

## 功能

- 多对话管理
- 项目路径设置
- 多轮上下文聊天
- 代码修改建议生成
- 修改建议检查
- 手动确认后应用修改
- OpenRouter API 调用

## 安装依赖

```bash
pip install -r requirements.txt
```

## 配置环境变量

复制 .env.example 为 .env，然后填写自己的 OpenRouter API Key。

## 启动

```
python app.py
```

然后打开：
```
http://127.0.0.1:8000/
```