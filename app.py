import json
import uuid
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from config import (
    validate_config,
    OPENROUTER_MODEL,
    MODEL_OPTIONS,
    get_model_display_name,
    normalize_model_id,
)
from prompts import (
    SYSTEM_PROMPT,
    CHAT_PROMPT_TEMPLATE,
    WRITE_FILE_PROMPT_TEMPLATE,
    MODIFY_SUGGESTIONS_PROMPT_TEMPLATE,
)
from project_reader import (
    build_project_tree,
    collect_file_context,
    collect_all_project_files,
    read_text_file,
    build_project_file_tree,
)
from ai_client import ask_code_assistant, ask_ai_with_messages
from writer import (
    write_file_with_backup,
    replace_block_safely,
    insert_after_block_safely,
    delete_block_safely,
    create_file_with_backup,
    create_folder,
)
from conversation_store import (
    create_conversation,
    list_conversations,
    get_conversation,
    delete_conversation,
    update_conversation_meta,
    load_conversation_by_id,
    save_conversation_by_id,
    clear_conversation_by_id,
    load_conversation,
    save_conversation,
    clear_conversation,
)
from suggestion_checker import check_suggestion


BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
TEMPLATES_DIR = BASE_DIR / "templates"


app = FastAPI(title="Local Code Helper")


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


app.mount(
    "/static",
    StaticFiles(directory=str(STATIC_DIR)),
    name="static",
)

templates = Jinja2Templates(directory=str(TEMPLATES_DIR))


# ============================================================
# Request Models
# ============================================================

class LoadProjectRequest(BaseModel):
    project_path: str | None = None
    project_paths: list[str] = []
    files: list[str] = []

class LegacyConversationRequest(BaseModel):
    project_path: str


class LegacyChatRequest(BaseModel):
    project_path: str
    files: list[str]
    message: str
    history: list[dict] = []


class LegacyModifySuggestionsRequest(BaseModel):
    project_path: str
    files: list[str]
    message: str
    history: list[dict] = []


class WritePreviewRequest(BaseModel):
    project_path: str
    target_file: str
    files: list[str]
    message: str


class WriteFileRequest(BaseModel):
    project_path: str
    target_file: str
    content: str

class CreateConversationRequest(BaseModel):
    project_path: str | None = None
    project_paths: list[str] = []
    files: list[str] = []
    title: str | None = None
    model: str | None = None

class ConversationIdRequest(BaseModel):
    conversation_id: str

class UpdateConversationRequest(BaseModel):
    conversation_id: str
    project_path: str | None = None
    project_paths: list[str] | None = None
    files: list[str] | None = None
    title: str | None = None
    model: str | None = None

class SaveHistoryRequest(BaseModel):
    conversation_id: str
    history: list[dict] = []


class ChatRequest(BaseModel):
    conversation_id: str
    message: str


class ModifySuggestionsRequest(BaseModel):
    conversation_id: str
    message: str


class ApplyModificationRequest(BaseModel):
    conversation_id: str | None = None
    project_path: str | None = None
    action: str
    file: str | None = None
    start_line: int | None = None
    end_line: int | None = None
    after_line: int | None = None
    expected_old_code: str | None = None
    anchor_code: str | None = None
    code: str | None = None


# ============================================================
# Helpers
# ============================================================

def resolve_project_root(project_path: str) -> Path:
    project_root = Path(project_path).expanduser().resolve()

    if not project_root.exists():
        raise ValueError(f"项目路径不存在：{project_root}")

    if not project_root.is_dir():
        raise ValueError(f"这不是一个文件夹：{project_root}")

    return project_root


def resolve_project_root_from_request(
    conversation_id: str | None = None,
    project_path: str | None = None,
) -> Path:
    if conversation_id:
        conversation = get_conversation(conversation_id)

        if conversation is None:
            raise ValueError("对话不存在")

        project_paths = conversation.get("project_paths") or []

        if not project_paths and conversation.get("project_path"):
            project_paths = [conversation.get("project_path")]

        project_paths = [
            path
            for path in project_paths
            if isinstance(path, str) and path.strip()
        ]

        if not project_paths:
            raise ValueError("当前对话没有关联项目路径，无法应用修改。")

        if len(project_paths) > 1:
            raise ValueError(
                "当前对话关联了多个项目路径，暂时无法自动判断要修改哪个项目。"
                "请先在项目设置中只保留目标项目路径，再应用修改。"
            )

        return resolve_project_root(project_paths[0])

    if project_path and project_path.strip():
        return resolve_project_root(project_path)

    raise ValueError("缺少有效的 conversation_id 或 project_path")


def ensure_inside_project(project_root: Path, relative_file: str) -> Path:
    target_path = (project_root / relative_file).resolve()

    try:
        target_path.relative_to(project_root)
    except ValueError:
        raise ValueError("不能访问项目目录之外的文件。")

    return target_path


def format_history(history: list[dict], max_items: int = 8) -> str:
    if not history:
        return "[暂无历史对话]"

    blocks: list[str] = []

    for item in history[-max_items:]:
        role = item.get("role", "unknown")
        content = item.get("content", "")

        if role == "user":
            role_name = "用户"
        elif role == "assistant":
            role_name = "助手"
        else:
            role_name = role

        blocks.append(f"{role_name}：\n{content}")

    return "\n\n".join(blocks)

def parse_suggestions_from_model_output(text: str) -> list[dict]:
    """
    尽量从模型输出中解析 JSON 修改建议数组。

    支持：
    1. 纯 JSON 数组
    2. 前面带简短说明，后面跟 JSON 数组
    3. Markdown 代码块中的 ```json [...] ```
    """
    raw = text.strip()

    # 情况 1：纯 JSON
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
    except Exception:
        pass

    # 情况 2：去掉常见 Markdown 代码块围栏
    cleaned = (
        raw
        .replace("```json", "```")
        .replace("```JSON", "```")
        .replace("```javascript", "```")
    )

    if "```" in cleaned:
        parts = cleaned.split("```")

        for part in parts:
            candidate = part.strip()

            if not candidate.startswith("["):
                continue

            try:
                data = json.loads(candidate)
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
            except Exception:
                continue

    # 情况 3：从第一个 [ 到最后一个 ] 截取
    start = raw.find("[")
    end = raw.rfind("]")

    if start != -1 and end != -1 and end > start:
        candidate = raw[start:end + 1]

        try:
            data = json.loads(candidate)
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except Exception:
            pass

    return []

def build_file_context(project_root: Path, files: list[str]) -> str:
    if files:
        return collect_file_context(project_root, files)

    return collect_all_project_files(project_root)

def build_conversation_project_context(conversation: dict) -> tuple[str, str, Path | None]:
    """
    根据对话中的 project_paths 构造项目结构和文件上下文。

    支持三种情况：
    1. 没有项目路径：作为普通 AI 对话使用。
    2. 只有一个项目路径：正常读取该项目。
    3. 有多个项目路径：依次读取并拼接项目结构与文件内容。
    """
    raw_paths = conversation.get("project_paths") or []

    if not raw_paths and conversation.get("project_path"):
        raw_paths = [conversation.get("project_path")]

    files = conversation.get("files", [])

    project_tree_blocks: list[str] = []
    file_context_blocks: list[str] = []
    first_project_root: Path | None = None

    for raw_path in raw_paths:
        if not raw_path:
            continue

        project_root = resolve_project_root(raw_path)

        if first_project_root is None:
            first_project_root = project_root

        project_tree_blocks.append(
            f"【项目：{project_root}】\n"
            f"{build_project_tree(project_root)}"
        )

        if files:
            file_context = collect_file_context(project_root, files)
        else:
            file_context = collect_all_project_files(project_root)

        file_context_blocks.append(
            f"【项目：{project_root} 的文件内容】\n"
            f"{file_context}"
        )

    if not project_tree_blocks:
        return (
            "[当前对话没有关联项目路径，可作为普通 AI 对话使用。]",
            "[当前对话没有关联项目文件内容。]",
            None,
        )

    return (
        "\n\n".join(project_tree_blocks),
        "\n\n".join(file_context_blocks),
        first_project_root,
    )

def build_recent_chat_messages(history: list[dict], max_messages: int = 20) -> list[dict]:
    """
    从历史记录中取最近若干条 user / assistant 消息，传给模型作为上下文。

    这里不传太多，是为了避免上下文太长。
    """
    messages: list[dict] = []

    for item in history:
        if not isinstance(item, dict):
            continue

        role = item.get("role")
        content = item.get("content")

        if role not in {"user", "assistant"}:
            continue

        if not isinstance(content, str):
            continue

        content = content.strip()

        if not content:
            continue

        messages.append({
            "role": role,
            "content": content,
        })

    return messages[-max_messages:]

def normalize_suggestion_fields(suggestion: dict) -> dict:
    """
    统一模型返回字段，降低模型偶尔漏字段导致的前后端不一致。
    """
    item = dict(suggestion)

    if item.get("expected_old_code") is None and item.get("original_code") is not None:
        item["expected_old_code"] = item.get("original_code")

    if item.get("anchor_code") is None and item.get("original_code") is not None:
        item["anchor_code"] = item.get("original_code")

    if item.get("code") is None and item.get("new_code") is not None:
        item["code"] = item.get("new_code")

    if item.get("new_code") is None and item.get("code") is not None:
        item["new_code"] = item.get("code")

    if item.get("description") is None:
        action = item.get("action") or "未知操作"
        file = item.get("file") or "未知文件"
        item["description"] = f"{action}: {file}"

    return item


def build_suggestion_payload(project_root: Path, answer: str) -> tuple[list[dict], list[dict]]:
    raw_suggestions = parse_suggestions_from_model_output(answer)
    suggestions = [normalize_suggestion_fields(item) for item in raw_suggestions]
    checks = []

    for suggestion in suggestions:
        check = check_suggestion(project_root, suggestion)
        suggestion["check"] = check
        checks.append(check)

    return suggestions, checks

def get_conversation_model(conversation: dict) -> str:
    return normalize_model_id(conversation.get("model") or OPENROUTER_MODEL)


def build_modify_summary(answer: str, suggestions: list[dict]) -> str:
    if not suggestions:
        return "模型没有生成可自动应用的 JSON 修改建议，原始回复已保存在右侧面板。"

    json_start = answer.find("[")
    json_end = answer.rfind("]")

    summary_text = ""

    try:
        if json_start > 0:
            summary_text = answer[:json_start].strip()
        elif json_end != -1 and json_end < len(answer) - 1:
            summary_text = answer[json_end + 1:].strip()
    except Exception:
        summary_text = ""

    if not summary_text:
        summary_text = f"已生成 {len(suggestions)} 条修改建议，请在右侧面板查看。"

    return summary_text

# ============================================================
# Startup / Page
# ============================================================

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


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "base_dir": str(BASE_DIR),
        "static_dir": str(STATIC_DIR),
        "templates_dir": str(TEMPLATES_DIR),
        "static_exists": STATIC_DIR.exists(),
        "templates_exists": TEMPLATES_DIR.exists(),
        "index_exists": (TEMPLATES_DIR / "index.html").exists(),
    }

@app.get("/api/models")
def api_models():
    return {
        "ok": True,
        "default_model": OPENROUTER_MODEL,
        "default_model_name": get_model_display_name(OPENROUTER_MODEL),
        "model_options": MODEL_OPTIONS,
    }

# ============================================================
# Project Info
# ============================================================

@app.post("/api/load-project")
def load_project(req: LoadProjectRequest):
    try:
        raw_paths = getattr(req, "project_paths", None) or []

        if not raw_paths and getattr(req, "project_path", None):
            raw_paths = [req.project_path]

        raw_paths = [
            path
            for path in raw_paths
            if isinstance(path, str) and path.strip()
        ]

        if not raw_paths:
            return {
                "ok": True,
                "tree": "当前对话未关联项目路径，可作为普通 AI 对话使用。",
                "file_context": "",
            }

        tree_blocks: list[str] = []
        context_blocks: list[str] = []

        for raw_path in raw_paths:
            project_root = resolve_project_root(raw_path)
            tree_blocks.append(
                f"【项目：{project_root}】\n"
                f"{build_project_tree(project_root)}"
            )
            context_blocks.append(
                f"【项目：{project_root} 的文件内容】\n"
                f"{build_file_context(project_root, req.files)}"
            )

        return {
            "ok": True,
            "tree": "\n\n".join(tree_blocks),
            "file_context": "\n\n".join(context_blocks),
        }
    except Exception as e:
        return {
            "ok": False,
            "error": str(e),
        }

@app.get("/api/load-project-info")
def load_project_info(project_path: str = ""):
    if not project_path:
        return {
            "ok": True,
            "project_path": "",
            "tree": "",
        }

    try:
        project_root = resolve_project_root(project_path)
        tree = build_project_tree(project_root)

        return {
            "ok": True,
            "project_path": str(project_root),
            "tree": tree,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }

@app.get("/api/project-file-tree")
def api_project_file_tree(project_path: str = ""):
    if not project_path:
        return {
            "ok": True,
            "project_path": "",
            "tree": [],
        }

    try:
        project_root = resolve_project_root(project_path)

        return {
            "ok": True,
            "project_path": str(project_root),
            "tree": build_project_file_tree(project_root),
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }

# ============================================================
# New Multi-conversation APIs
# ============================================================

@app.post("/api/conversations/create")
def api_create_conversation(req: CreateConversationRequest):
    try:
        raw_paths = req.project_paths or []

        if not raw_paths and req.project_path:
            raw_paths = [req.project_path]

        resolved_paths: list[str] = []

        for raw_path in raw_paths:
            if not raw_path:
                continue

            project_root = resolve_project_root(raw_path)
            resolved_paths.append(str(project_root))

        conversation = create_conversation(
            project_paths=resolved_paths,
            files=req.files,
            title=req.title,
            model=req.model,
        )

        return {
            "ok": True,
            "conversation": conversation,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.get("/api/conversations/list")
def api_list_conversations():
    try:
        return {
            "ok": True,
            "conversations": list_conversations(),
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/conversations/load")
def api_load_conversation(req: ConversationIdRequest):
    try:
        conversation = get_conversation(req.conversation_id)

        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        history = load_conversation_by_id(req.conversation_id)

        return {
            "ok": True,
                "conversation": {
                    "id": conversation["id"],
                    "title": conversation.get("title", ""),
                    "manual_title": bool(conversation.get("manual_title", False)),
                    "project_path": conversation.get("project_path", ""),
                    "project_paths": conversation.get("project_paths", []),
                    "files": conversation.get("files", []),
                    "model": conversation.get("model") or OPENROUTER_MODEL,
                    "model_name": get_model_display_name(conversation.get("model") or OPENROUTER_MODEL),
                    "history": history,
                    "created_at": conversation.get("created_at"),
                    "updated_at": conversation.get("updated_at"),
                },
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/conversations/update")
def api_update_conversation(req: UpdateConversationRequest):
    try:
        conversation = update_conversation_meta(
            conversation_id=req.conversation_id,
            project_path=req.project_path,
            project_paths=req.project_paths,
            files=req.files,
            title=req.title,
            model=req.model,
        )
        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        return {
            "ok": True,
            "conversation": conversation,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/conversations/delete")
def api_delete_conversation(req: ConversationIdRequest):
    try:
        deleted = delete_conversation(req.conversation_id)

        return {
            "ok": True,
            "deleted": deleted,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/conversations/save-history")
def api_save_history(req: SaveHistoryRequest):
    try:
        conversation = save_conversation_by_id(
            conversation_id=req.conversation_id,
            history=req.history,
        )

        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        return {
            "ok": True,
            "conversation": conversation,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/conversations/clear")
def api_clear_conversation(req: ConversationIdRequest):
    try:
        conversation = clear_conversation_by_id(req.conversation_id)

        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        return {
            "ok": True,
            "conversation": conversation,
        }
    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


# ============================================================
# New Chat APIs by conversation_id
# ============================================================

@app.post("/api/chat-by-conversation")
def chat_by_conversation(req: ChatRequest):
    try:
        conversation = get_conversation(req.conversation_id)

        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        project_tree, file_context, _ = build_conversation_project_context(conversation)
        history = load_conversation_by_id(req.conversation_id)

        context_prompt = CHAT_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(history),
            user_task=(
                "下面是当前对话的项目上下文。请先阅读这些上下文，"
                "然后结合后续用户消息回答。\n\n"
                "注意：如果用户说“继续”“刚才”“上面那个问题”等，"
                "需要结合历史聊天记录理解。\n\n"
                f"{req.message}"
            ),
        )

        messages = build_recent_chat_messages(history)

        messages.append({
            "role": "user",
            "content": context_prompt,
        })

        selected_model = get_conversation_model(conversation)

        answer = ask_ai_with_messages(
            system_prompt=SYSTEM_PROMPT,
            messages=messages,
            model=selected_model,
        )

        new_history = list(history)
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "user",
            "content": req.message,
        })
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": answer,
            "model": selected_model,
            "model_name": get_model_display_name(selected_model),
        })

        save_conversation_by_id(req.conversation_id, new_history)

        return {
            "ok": True,
            "answer": answer,
            "history": new_history,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/modify-suggestions-by-conversation")
def modify_suggestions_by_conversation(req: ModifySuggestionsRequest):
    try:
        conversation = get_conversation(req.conversation_id)

        if conversation is None:
            return {
                "ok": False,
                "error": "对话不存在",
            }

        project_tree, file_context, project_root = build_conversation_project_context(conversation)
        history = load_conversation_by_id(req.conversation_id)

        if project_root is None:
            return {
                "ok": False,
                "error": "当前对话没有关联项目路径，无法生成可自动应用的修改建议。请先在项目设置中添加项目路径。",
            }

        user_prompt = MODIFY_SUGGESTIONS_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(history),
            user_task=req.message,
        )

        print("\n========== MODIFY SUGGESTIONS PROMPT ==========")
        print(user_prompt)
        print("========== END MODIFY SUGGESTIONS PROMPT ==========\n")
        messages = build_recent_chat_messages(history)

        messages.append({
            "role": "user",
            "content": user_prompt,
        })

        selected_model = get_conversation_model(conversation)

        answer = ask_ai_with_messages(
            system_prompt=SYSTEM_PROMPT,
            messages=messages,
            model=selected_model,
        )

        print("\n========== MODIFY SUGGESTIONS RAW OUTPUT ==========")
        print(answer)
        print("========== END MODIFY SUGGESTIONS RAW OUTPUT ==========\n")

        suggestions, suggestion_checks = build_suggestion_payload(project_root, answer)
        suggestion_id = str(uuid.uuid4())

        summary_text = build_modify_summary(answer, suggestions)
        assistant_message = {
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": summary_text,
            "has_suggestions": True,
            "model": selected_model,
            "model_name": get_model_display_name(selected_model),
            "suggestion_id": suggestion_id,
            "metadata": {
                "suggestions": suggestions,
                "suggestion_checks": suggestion_checks,
                "raw_answer": answer,
            },
            "suggestion_checks": suggestion_checks,
            "suggestion_prompt": user_prompt,
            "suggestion_raw": answer,
        }

        new_history = list(history)
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "user",
            "content": req.message,
        })
        new_history.append(assistant_message)

        save_conversation_by_id(req.conversation_id, new_history)

        return {
            "ok": True,
            "answer": assistant_message["content"],
            "history": new_history,
            "suggestions": suggestions,
            "suggestion_checks": suggestion_checks,
            "raw_answer": answer,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }
    
# ============================================================
# Legacy APIs kept for current frontend compatibility
# ============================================================

@app.post("/api/chat")
def chat(req: LegacyChatRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        project_tree = build_project_tree(project_root)
        file_context = build_file_context(project_root, req.files)

        user_prompt = CHAT_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(req.history),
            user_task=req.message,
        )

        answer = ask_code_assistant(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        new_history = list(req.history)
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "user",
            "content": req.message,
        })
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": answer,
        })

        conversation_path = save_conversation(project_root, new_history)

        return {
            "ok": True,
            "answer": answer,
            "history": new_history,
            "conversation_path": str(conversation_path),
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/modify-suggestions")
def modify_suggestions(req: LegacyModifySuggestionsRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        project_tree = build_project_tree(project_root)
        file_context = build_file_context(project_root, req.files)

        user_prompt = MODIFY_SUGGESTIONS_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(req.history),
            user_task=req.message,
        )

        print("\n========== MODIFY SUGGESTIONS PROMPT ==========")
        print(user_prompt)
        print("========== END MODIFY SUGGESTIONS PROMPT ==========\n")

        answer = ask_code_assistant(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        print("\n========== MODIFY SUGGESTIONS RAW OUTPUT ==========")
        print(answer)
        print("========== END MODIFY SUGGESTIONS RAW OUTPUT ==========\n")

        suggestions, suggestion_checks = build_suggestion_payload(project_root, answer)
        suggestion_id = str(uuid.uuid4())

        # 从模型原始输出中提取简短文字回复
        summary_text = build_modify_summary(answer, suggestions)

        assistant_message = {
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": summary_text,
            "has_suggestions": True,
            "suggestion_id": suggestion_id,
            "metadata": {
                "suggestions": suggestions,
                "suggestion_checks": suggestion_checks,
                "raw_answer": answer,
            },
            "suggestion_checks": suggestion_checks,
            "suggestion_prompt": user_prompt,
            "suggestion_raw": answer,
        }

        new_history = list(req.history)
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "user",
            "content": req.message,
        })
        new_history.append(assistant_message)

        conversation_path = save_conversation(project_root, new_history)

        return {
            "ok": True,
            "answer": assistant_message["content"],
            "history": new_history,
            "suggestion_id": suggestion_id,
            "suggestions": suggestions,
            "suggestion_checks": suggestion_checks,
            "suggestion_raw": answer,
            "conversation_path": str(conversation_path),
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/load-conversation")
def load_project_conversation(req: LegacyConversationRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        history = load_conversation(project_root)

        return {
            "ok": True,
            "history": history,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/clear-conversation")
def clear_project_conversation(req: LegacyConversationRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        clear_conversation(project_root)

        return {
            "ok": True,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


# ============================================================
# Apply / Write APIs
# ============================================================

@app.post("/api/apply-modification")
def apply_modification(req: ApplyModificationRequest):
    try:
        project_root = resolve_project_root_from_request(
            conversation_id=req.conversation_id,
            project_path=req.project_path,
        )

        if not req.file or not req.file.strip():
            raise ValueError("缺少 file 字段，无法确定要修改的文件或文件夹。")

        file_value = req.file.strip()

        if file_value in {".", "/", "\\"}:
            raise ValueError("file 字段不能指向项目根目录。")

        target_path = ensure_inside_project(project_root, file_value)

        if req.action == "create_folder":
            create_folder(target_path)
            return {
                "ok": True,
                "message": f"已创建文件夹：{file_value}",
            }

        if req.action == "replace_lines":
            if req.expected_old_code is None or req.code is None:
                raise ValueError("replace_lines 需要 expected_old_code 和 code")

            backup = replace_block_safely(
                target_path,
                expected_old_code=req.expected_old_code,
                new_code=req.code,
            )

            return {
                "ok": True,
                "message": f"已安全替换：{file_value}",
                "backup_path": str(backup) if backup else None,
            }

        if req.action == "insert_after_line":
            if req.anchor_code is None or req.code is None:
                raise ValueError("insert_after_line 需要 anchor_code 和 code")

            backup = insert_after_block_safely(
                target_path,
                anchor_code=req.anchor_code,
                new_code=req.code,
            )

            return {
                "ok": True,
                "message": f"已安全插入：{file_value}",
                "backup_path": str(backup) if backup else None,
            }

        if req.action == "delete_lines":
            if req.expected_old_code is None:
                raise ValueError("delete_lines 需要 expected_old_code")

            backup = delete_block_safely(
                target_path,
                expected_old_code=req.expected_old_code,
            )

            return {
                "ok": True,
                "message": f"已安全删除：{file_value}",
                "backup_path": str(backup) if backup else None,
            }

        if req.action == "create_file":
            if req.code is None:
                raise ValueError("create_file 需要 code")

            backup = create_file_with_backup(target_path, req.code)

            return {
                "ok": True,
                "message": f"已创建/更新文件：{file_value}",
                "backup_path": str(backup) if backup else None,
            }

        raise ValueError(f"不支持的操作类型：{req.action}")

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/write-file-preview")
def write_file_preview(req: WritePreviewRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        project_tree = build_project_tree(project_root)

        target_path = ensure_inside_project(project_root, req.target_file)
        current_file_content = read_text_file(target_path)

        related_files = [
            file
            for file in req.files
            if file != req.target_file
        ]

        file_context = build_file_context(project_root, related_files)

        user_prompt = WRITE_FILE_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            target_file=req.target_file,
            current_file_content=current_file_content,
            file_context=file_context,
            user_task=req.message,
        )

        new_content = ask_code_assistant(
            system_prompt=SYSTEM_PROMPT,
            user_prompt=user_prompt,
        )

        return {
            "ok": True,
            "target_file": req.target_file,
            "content": new_content,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }


@app.post("/api/write-file")
def write_file(req: WriteFileRequest):
    try:
        project_root = resolve_project_root(req.project_path)
        target_path = ensure_inside_project(project_root, req.target_file)

        backup_path = write_file_with_backup(target_path, req.content)

        return {
            "ok": True,
            "target_file": req.target_file,
            "backup_path": str(backup_path) if backup_path else None,
        }

    except Exception as exc:
        return {
            "ok": False,
            "error": str(exc),
        }

if __name__ == "__main__":
    import uvicorn

    print("Local Code Helper is running.")
    print("Open: http://127.0.0.1:8000/")

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=8000,
        reload=False,
    )