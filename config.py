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


def validate_config() -> None:
    if not OPENROUTER_API_KEY:
        raise RuntimeError(
            "缺少 OPENROUTER_API_KEY。请在 .env 文件中设置：\n"
            "OPENROUTER_API_KEY=你的_openrouter_api_key"
        )