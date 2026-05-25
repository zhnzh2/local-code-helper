"""项目相关 API（文件树、健康检查、模型列表）。"""

from fastapi import APIRouter

from services.project_reader import build_project_file_tree
from core.config import OPENROUTER_MODEL, MODEL_OPTIONS, get_model_display_name
from services.app_helpers import resolve_project_root


router = APIRouter()


@router.get("/project-file-tree")
def api_project_file_tree(project_path: str = ""):
    if not project_path:
        return {"ok": True, "project_path": "", "tree": []}

    try:
        project_root = resolve_project_root(project_path)
        return {
            "ok": True,
            "project_path": str(project_root),
            "tree": build_project_file_tree(project_root),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@router.get("/health")
def health():
    from pathlib import Path
    BASE_DIR = Path(__file__).resolve().parent.parent
    STATIC_DIR = BASE_DIR / "static"
    TEMPLATES_DIR = BASE_DIR / "templates"
    return {
        "ok": True,
        "base_dir": str(BASE_DIR),
        "static_dir": str(STATIC_DIR),
        "templates_dir": str(TEMPLATES_DIR),
        "static_exists": STATIC_DIR.exists(),
        "templates_exists": TEMPLATES_DIR.exists(),
        "index_exists": (TEMPLATES_DIR / "index.html").exists(),
    }


@router.get("/models")
def api_models():
    return {
        "ok": True,
        "default_model": OPENROUTER_MODEL,
        "default_model_name": get_model_display_name(OPENROUTER_MODEL),
        "model_options": MODEL_OPTIONS,
    }
