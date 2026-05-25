import os
from pathlib import Path

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parent
ENV_PATH = BASE_DIR / ".env"

load_dotenv(ENV_PATH)


OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "").strip()
OPENROUTER_MODEL = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat").strip()

APP_NAME = os.getenv("APP_NAME", "Local Code Helper")
APP_URL = os.getenv("APP_URL", "http://localhost")


MODEL_OPTIONS = [
    {
        "company": "Qwen",
        "models": [
            {
                "id": "qwen/qwen3.7-max",
                "name": "Qwen3.7 Max",
                "description": "通用文本模型，适合对话、代码、长文本分析。",
                "context": "1,000,000",
                "input_price": "$2.50 /M",
                "output_price": "$7.50 /M",
                "released": "May 21, 2026",
                "chat": True,
            },
            {
                "id": "qwen/qwen3-asr-flash",
                "name": "Qwen3 ASR Flash",
                "description": "语音识别模型，不适合作为当前文本对话助手。",
                "context": "—",
                "input_price": "$0.000035",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
        ],
    },
    {
        "company": "xAI",
        "models": [
            {
                "id": "x-ai/grok-build-0.1",
                "name": "Grok Build 0.1",
                "description": "xAI 新模型，适合构建、推理与通用文本任务。",
                "context": "256,000",
                "input_price": "$1 /M",
                "output_price": "$2 /M",
                "released": "May 21, 2026",
                "chat": True,
            },
            {
                "id": "x-ai/grok-4.3",
                "name": "Grok 4.3",
                "description": "长上下文推理模型，适合复杂问答、研究和多步骤任务。",
                "context": "1,000,000",
                "input_price": "$1.25 /M",
                "output_price": "$2.50 /M",
                "released": "May 1, 2026",
                "chat": True,
            },
            {
                "id": "x-ai/grok-imagine-image-quality",
                "name": "Grok Imagine Image Quality",
                "description": "图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "from $0.05",
                "output_price": "—",
                "released": "May 18, 2026",
                "chat": False,
            },
            {
                "id": "x-ai/grok-imagine-video",
                "name": "Grok Imagine Video",
                "description": "视频生成模型，不适合作为当前文本对话助手。",
                "context": "—",
                "input_price": "from $0.05",
                "output_price": "—",
                "released": "May 18, 2026",
                "chat": False,
            },
            {
                "id": "x-ai/grok-voice-tts-1.0",
                "name": "Grok Voice TTS 1.0",
                "description": "语音合成模型，不适合作为当前文本对话助手。",
                "context": "15,000",
                "input_price": "$15 /M",
                "output_price": "—",
                "released": "May 15, 2026",
                "chat": False,
            },
        ],
    },
    {
        "company": "Mistral",
        "models": [
            {
                "id": "mistralai/mistral-medium-3.5",
                "name": "Mistral Medium 3.5",
                "description": "复杂推理、代码任务、多工具调用与视觉输入。",
                "context": "262,144",
                "input_price": "$1.50 /M",
                "output_price": "$7.50 /M",
                "released": "May 1, 2026",
                "chat": True,
            },
            {
                "id": "mistralai/voxtral-mini-transcribe",
                "name": "Voxtral Mini Transcribe",
                "description": "语音转写模型，不适合作为当前文本对话助手。",
                "context": "—",
                "input_price": "$0.003",
                "output_price": "—",
                "released": "May 16, 2026",
                "chat": False,
            },
        ],
    },
    {
        "company": "Recraft",
        "models": [
            {
                "id": "recraft/recraft-v4.1-pro-vector",
                "name": "Recraft V4.1 Pro Vector",
                "description": "高质量 SVG 矢量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.30 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4.1-vector",
                "name": "Recraft V4.1 Vector",
                "description": "SVG 矢量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.08 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4.1-utility-pro",
                "name": "Recraft V4.1 Utility Pro",
                "description": "图像生成/编辑模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.25 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4.1-utility",
                "name": "Recraft V4.1 Utility",
                "description": "图像生成/编辑模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.04 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4.1-pro",
                "name": "Recraft V4.1 Pro",
                "description": "高质量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.25 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4.1",
                "name": "Recraft V4.1",
                "description": "图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.04 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4-pro-vector",
                "name": "Recraft V4 Pro Vector",
                "description": "高质量 SVG 矢量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.30 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4-vector",
                "name": "Recraft V4 Vector",
                "description": "SVG 矢量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.08 /image",
                "output_price": "—",
                "released": "May 14, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4-pro",
                "name": "Recraft V4 Pro",
                "description": "高质量图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.25 /image",
                "output_price": "—",
                "released": "May 8, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v4",
                "name": "Recraft V4",
                "description": "图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.04 /image",
                "output_price": "—",
                "released": "May 8, 2026",
                "chat": False,
            },
            {
                "id": "recraft/recraft-v3",
                "name": "Recraft V3",
                "description": "图像生成模型，不适合作为当前文本对话助手。",
                "context": "65,536",
                "input_price": "$0.04 /image",
                "output_price": "—",
                "released": "May 8, 2026",
                "chat": False,
            },
        ],
    },
    {
        "company": "Perceptron",
        "models": [
            {
                "id": "perceptron/perceptron-mk1",
                "name": "Perceptron Mk1",
                "description": "视觉语言和视频理解模型，可用于多模态理解任务。",
                "context": "32,768",
                "input_price": "$0.15 /M",
                "output_price": "$1.50 /M",
                "released": "May 12, 2026",
                "chat": True,
            },
        ],
    },
    {
        "company": "inclusionAI",
        "models": [
            {
                "id": "inclusionai/ring-2.6-1t",
                "name": "Ring-2.6-1T",
                "description": "长程推理、代码 Agent、工具调用与复杂任务执行。",
                "context": "262,144",
                "input_price": "$0.075 /M",
                "output_price": "$0.625 /M",
                "released": "May 8, 2026",
                "chat": True,
            },
        ],
    },
    {
        "company": "Baidu Qianfan",
        "models": [
            {
                "id": "baidu/qianfan-cobuddy:free",
                "name": "CoBuddy (free)",
                "description": "代码生成模型，适合编程任务与 AI Agent 工作流。",
                "context": "131,072",
                "input_price": "$0 /M",
                "output_price": "$0 /M",
                "released": "May 6, 2026",
                "chat": True,
            },
        ],
    },
    {
        "company": "IBM",
        "models": [
            {
                "id": "ibm-granite/granite-4.1-8b",
                "name": "Granite 4.1 8B",
                "description": "企业任务、RAG、代码生成、分类与信息抽取。",
                "context": "131,072",
                "input_price": "$0.05 /M",
                "output_price": "$0.10 /M",
                "released": "May 1, 2026",
                "chat": True,
            },
        ],
    },
]

# ── 缓存：只包含 chat: True 的文本对话模型 ────────────────
_CHAT_MODEL_OPTIONS = None

def _get_chat_model_options():
    """延迟过滤并缓存，避免每次调用 get_all_model_ids 都遍历。"""
    global _CHAT_MODEL_OPTIONS
    if _CHAT_MODEL_OPTIONS is None:
        _CHAT_MODEL_OPTIONS = [
            {"company": g["company"], "models": [m for m in g["models"] if m.get("chat", False)]}
            for g in MODEL_OPTIONS
        ]
        _CHAT_MODEL_OPTIONS = [g for g in _CHAT_MODEL_OPTIONS if g["models"]]
    return _CHAT_MODEL_OPTIONS


def get_all_model_ids(chat_only: bool = False) -> set[str]:
    model_ids: set[str] = set()

    source = _get_chat_model_options() if chat_only else MODEL_OPTIONS
    for group in source:
        for model in group.get("models", []):
            model_id = model.get("id")
            if model_id:
                model_ids.add(model_id)

    return model_ids


def get_model_display_name(model_id: str | None) -> str:
    if not model_id:
        return OPENROUTER_MODEL

    for group in MODEL_OPTIONS:
        for model in group.get("models", []):
            if model.get("id") == model_id:
                return model.get("name") or model_id

    return model_id


def normalize_model_id(model_id: str | None) -> str:
    if not model_id:
        return OPENROUTER_MODEL

    model_id = model_id.strip()

    if not model_id:
        return OPENROUTER_MODEL

    allowed = get_all_model_ids(chat_only=True)

    if model_id in allowed:
        return model_id

    if model_id == OPENROUTER_MODEL:
        return model_id

    raise ValueError(f"不支持的模型：{model_id}")


def validate_config() -> None:
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "缺少 OPENROUTER_API_KEY。请在 .env 文件中设置：\n"
            "OPENROUTER_API_KEY=你的_openrouter_api_key"
        )