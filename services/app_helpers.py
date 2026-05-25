"""app.py 辅助函数。"""

import uuid
import logging
from pathlib import Path

from core.config import OPENROUTER_MODEL, get_model_display_name, normalize_model_id
from core.prompts import SYSTEM_PROMPT, CHAT_PROMPT_TEMPLATE
from services.project_reader import build_project_tree, collect_file_context, collect_all_project_files
from core.ai_client import ask_ai_with_messages
from services.conversation_store import get_conversation, load_conversation_by_id, save_conversation_by_id
from services.suggestion_checker import check_suggestion
from utils import parse_suggestions_from_model_output, normalize_suggestion_fields


logger = logging.getLogger(__name__)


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


def build_conversation_project_context(
    conversation: dict,
    include_all_files_when_unspecified: bool = False,
) -> tuple[str, str, Path | None]:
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
        elif include_all_files_when_unspecified:
            file_context = collect_all_project_files(project_root)
        else:
            file_context = (
                "[用户没有指定重点文件。本轮普通聊天只提供项目结构，"
                "不自动读取整个项目文件内容。若需要分析具体代码，请在项目设置中勾选重点阅读文件，"
                "或切换到修改建议模式。]"
            )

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
