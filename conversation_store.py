import json
import hashlib
import uuid
from pathlib import Path
from datetime import datetime
from config import OPENROUTER_MODEL, normalize_model_id

BASE_DIR = Path(__file__).resolve().parent
CONVERSATION_DIR = BASE_DIR / ".code_helper_data" / "conversations"
CONVERSATION_DIR.mkdir(parents=True, exist_ok=True)


MAX_HISTORY_ITEMS_TO_SAVE = 200


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _safe_history(history: list[dict]) -> list[dict]:
    safe_history: list[dict] = []

    for item in history[-MAX_HISTORY_ITEMS_TO_SAVE:]:
        if not isinstance(item, dict):
            continue

        role = item.get("role")
        content = item.get("content")

        if role not in {"user", "assistant"}:
            continue

        if not isinstance(content, str):
            continue

        safe_item = dict(item)
        safe_item["role"] = role
        safe_item["content"] = content

        safe_history.append(safe_item)

    return safe_history

def build_auto_title_from_history(history: list[dict]) -> str:
    """
    根据当前对话历史生成一个简短标题。
    不额外调用模型，避免每轮对话多消耗一次 API。
    """
    user_messages: list[str] = []

    for item in history:
        if not isinstance(item, dict):
            continue

        if item.get("role") != "user":
            continue

        content = item.get("content", "")

        if not isinstance(content, str):
            continue

        content = " ".join(content.strip().split())

        if content:
            user_messages.append(content)

    if not user_messages:
        return "新对话"

    # 优先使用第一条用户需求作为标题来源，再结合后续需求让标题稍微稳定。
    source = user_messages[0]

    # 去掉一些常见开头，让标题更像标题。
    prefixes = [
        "请你",
        "请帮我",
        "帮我",
        "我现在需要",
        "现在需要",
        "接下来",
        "进行以下修改：",
        "进行以下修改:",
        "请给出修改建议：",
        "请给出修改建议:",
    ]

    for prefix in prefixes:
        if source.startswith(prefix):
            source = source[len(prefix):].strip()

    # 常见代码任务标题保留关键词。
    source = source.replace("\n", " ").replace("\r", " ")
    source = " ".join(source.split())

    if not source:
        source = user_messages[0]

    max_len = 24

    if len(source) > max_len:
        source = source[:max_len].rstrip() + "…"

    return source or "新对话"

# ============================================================
# 新版：多对话存储
# ============================================================

def get_conversation_path(conversation_id: str) -> Path:
    safe_id = "".join(
        ch for ch in conversation_id
        if ch.isalnum() or ch in {"-", "_"}
    )

    if not safe_id:
        raise ValueError("conversation_id 无效")

    return CONVERSATION_DIR / f"{safe_id}.json"


def create_conversation(
    project_paths: list[str] | None = None,
    files: list[str] | None = None,
    title: str | None = None,
    project_path: str | None = None,
    model: str | None = None,
) -> dict:
    conversation_id = uuid.uuid4().hex[:12]
    if project_paths is None and project_path is not None:
        project_paths = [project_path]
    elif project_paths is None:
        project_paths = []
    project_paths_resolved = [
        str(Path(p).expanduser().resolve())
        for p in project_paths
        if p and str(p).strip()
    ]
    now = _now()

    manual_title = bool(title and title.strip())
    selected_model = normalize_model_id(model)

    conversation = {
        "id": conversation_id,
        "title": title.strip() if manual_title else "新对话",
        "manual_title": manual_title,
        "project_path": project_paths_resolved[0] if project_paths_resolved else "",
        "project_paths": project_paths_resolved,
        "files": files or [],
        "model": selected_model,
        "history": [],
        "created_at": now,
        "updated_at": now,
    }

    path = get_conversation_path(conversation_id)
    path.write_text(
        json.dumps(conversation, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return conversation


def list_conversations() -> list[dict]:
    conversations: list[dict] = []

    for path in sorted(
        CONVERSATION_DIR.glob("*.json"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    ):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue

        conversation_id = data.get("id") or path.stem
        project_path = data.get("project_path", "")
        history = data.get("history", [])

        if not isinstance(history, list):
            history = []

        conversations.append({
            "id": conversation_id,
            "title": data.get("title") or "新对话",
            "manual_title": bool(data.get("manual_title", False)),
            "project_path": project_path,
            "project_paths": data.get("project_paths", []),
            "files": data.get("files", []),
            "model": data.get("model") or OPENROUTER_MODEL,
            "history_length": len(history),
            "created_at": data.get("created_at", ""),
            "updated_at": data.get("updated_at", ""),
        })

    return conversations


def get_conversation(conversation_id: str) -> dict | None:
    path = get_conversation_path(conversation_id)

    if not path.exists():
        return None

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None

    if not isinstance(data, dict):
        return None

    return data


def delete_conversation(conversation_id: str) -> bool:
    path = get_conversation_path(conversation_id)

    if path.exists():
        path.unlink()
        return True

    return False

def update_conversation_meta(
    conversation_id: str,
    project_path: str | None = None,
    project_paths: list[str] | None = None,
    files: list[str] | None = None,
    title: str | None = None,
    model: str | None = None,
) -> dict | None:
    conversation = get_conversation(conversation_id)

    if conversation is None:
        return None

    if project_paths is not None:
        resolved = [
            str(Path(p).expanduser().resolve())
            for p in project_paths
            if p and str(p).strip()
        ]
        conversation["project_paths"] = resolved
        conversation["project_path"] = resolved[0] if resolved else ""
    elif project_path is not None:
        if project_path.strip():
            conversation["project_path"] = str(Path(project_path).expanduser().resolve())
            conversation["project_paths"] = [conversation["project_path"]]
        else:
            conversation["project_path"] = ""
            conversation["project_paths"] = []

    if files is not None:
        conversation["files"] = files

    if title is not None:
        title = title.strip()
        conversation["title"] = title or "未命名对话"
        conversation["manual_title"] = True
    if model is not None:
        conversation["model"] = normalize_model_id(model)

    conversation["updated_at"] = _now()

    path = get_conversation_path(conversation_id)
    path.write_text(
        json.dumps(conversation, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return conversation

def load_conversation_by_id(conversation_id: str) -> list[dict]:
    conversation = get_conversation(conversation_id)

    if conversation is None:
        return []

    history = conversation.get("history", [])

    if not isinstance(history, list):
        return []

    return _safe_history(history)


def save_conversation_by_id(conversation_id: str, history: list[dict]) -> dict | None:
    conversation = get_conversation(conversation_id)

    if conversation is None:
        return None

    safe_history = _safe_history(history)

    conversation["history"] = safe_history

    if not conversation.get("manual_title", False):
        conversation["title"] = build_auto_title_from_history(safe_history)

    conversation["updated_at"] = _now()

    path = get_conversation_path(conversation_id)
    path.write_text(
        json.dumps(conversation, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return conversation


def clear_conversation_by_id(conversation_id: str) -> dict | None:
    return save_conversation_by_id(conversation_id, [])


# ============================================================
# 旧版兼容：按项目路径保存单个历史
# ============================================================

def get_project_conversation_path(project_root: Path) -> Path:
    project_key = str(project_root.resolve())
    digest = hashlib.sha256(project_key.encode("utf-8")).hexdigest()[:16]

    return CONVERSATION_DIR / f"legacy_{digest}.json"


def load_conversation(project_root: Path) -> list[dict]:
    path = get_project_conversation_path(project_root)

    if not path.exists():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []

    history = data.get("history", [])

    if not isinstance(history, list):
        return []

    return _safe_history(history)


def save_conversation(project_root: Path, history: list[dict]) -> Path:
    path = get_project_conversation_path(project_root)

    payload = {
        "project_path": str(project_root.resolve()),
        "updated_at": _now(),
        "history": _safe_history(history),
    }

    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return path


def clear_conversation(project_root: Path) -> None:
    path = get_project_conversation_path(project_root)

    if path.exists():
        path.unlink()