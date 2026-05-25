"""多对话管理 API。"""

import logging

from fastapi import APIRouter

from services.conversation_store import (
    create_conversation,
    list_conversations,
    get_conversation,
    delete_conversation,
    update_conversation_meta,
    load_conversation_by_id,
    save_conversation_by_id,
    clear_conversation_by_id,
)
from core.config import OPENROUTER_MODEL, get_model_display_name
from models.app_models import (
    CreateConversationRequest,
    ConversationIdRequest,
    UpdateConversationRequest,
)
from services.app_helpers import resolve_project_root


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/conversations/create")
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


@router.get("/conversations/list")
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


@router.post("/conversations/load")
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


@router.post("/conversations/update")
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


@router.post("/conversations/delete")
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


@router.post("/conversations/clear")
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
