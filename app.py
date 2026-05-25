import logging
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from core.config import (
    validate_config,
    OPENROUTER_MODEL,
    MODEL_OPTIONS,
    get_model_display_name,
)
from routers.chat import router as chat_router
from routers.conversations import router as conversations_router
from routers.modifications import router as modifications_router
from routers.projects import router as projects_router


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"

app = FastAPI(title="Local Code Helper")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logger = logging.getLogger(__name__)


# ── 全局异常处理 ────────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={
            "ok": False,
            "error": str(exc),
            "type": exc.__class__.__name__,
        },
    )


# ── 静态文件 & 模板 ─────────────────────────────────────────

app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static",
)

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

# ── API 路由 ────────────────────────────────────────────────

app.include_router(conversations_router, prefix="/api")
app.include_router(chat_router, prefix="/api")
app.include_router(projects_router, prefix="/api")
app.include_router(modifications_router, prefix="/api")


# ── 页面 ────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "default_project_path": str(BASE_DIR),
            "model_name": OPENROUTER_MODEL,
            "model_display_name": get_model_display_name(OPENROUTER_MODEL),
            "model_options": MODEL_OPTIONS,
        },
    )


# ── 生命周期 ────────────────────────────────────────────────

@app.on_event("startup")
def startup_check():
    validate_config()
    logger.info("Local Code Helper startup complete.")


@app.on_event("shutdown")
def shutdown_notice():
    logger.info("Local Code Helper has been shut down.")


# ── 入口 ────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    logger.info("Local Code Helper is running.")
    logger.info("Open: http://127.0.0.1:8000/")

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=False,
    )