"""聊天与修改建议 API。"""

import uuid
import logging

from fastapi import APIRouter

from core.config import get_model_display_name
from core.prompts import SYSTEM_PROMPT, CHAT_PROMPT_TEMPLATE, MODIFY_SUGGESTIONS_PROMPT_TEMPLATE
from core.ai_client import ask_ai_with_messages
from services.conversation_store import (
    get_conversation,
    load_conversation_by_id,
    save_conversation_by_id,
)
from models.app_models import ChatRequest, ModifySuggestionsRequest
from services.app_helpers import (
    format_history,
    build_conversation_project_context,
    build_recent_chat_messages,
    build_suggestion_payload,
    build_modify_summary,
    get_conversation_model,
)


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/chat-by-conversation")
def chat_by_conversation(req: ChatRequest):
    try:
        conversation = get_conversation(req.conversation_id)

        if conversation is None:
            return {"ok": False, "error": "对话不存在"}

        project_tree, file_context, _ = build_conversation_project_context(
            conversation,
            include_all_files_when_unspecified=False,
        )
        history = load_conversation_by_id(req.conversation_id)

        context_prompt = CHAT_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(history),
            user_task=(
                "下面是当前对话的项目上下文。请先阅读这些上下文，"
                "然后结合后续用户消息回答。\n\n"
                "注意：如果用户说\u201c继续\u201d\u201c刚才\u201d\u201c上面那个问题\u201d等，"
                "需要结合历史聊天记录理解。\n\n"
                f"{req.message}"
            ),
        )

        messages = build_recent_chat_messages(history)
        messages.append({"role": "user", "content": context_prompt})

        selected_model = get_conversation_model(conversation)
        answer = ask_ai_with_messages(
            system_prompt=SYSTEM_PROMPT,
            messages=messages,
            model=selected_model,
        )

        new_history = list(history)
        new_history.append({"id": str(uuid.uuid4()), "role": "user", "content": req.message})
        new_history.append({
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": answer,
            "model": selected_model,
            "model_name": get_model_display_name(selected_model),
        })
        save_conversation_by_id(req.conversation_id, new_history)

        return {"ok": True, "answer": answer, "history": new_history}

    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@router.post("/modify-suggestions-by-conversation")
def modify_suggestions_by_conversation(req: ModifySuggestionsRequest):
    try:
        conversation = get_conversation(req.conversation_id)
        if conversation is None:
            return {"ok": False, "error": "对话不存在"}

        project_tree, file_context, project_root = build_conversation_project_context(
            conversation,
            include_all_files_when_unspecified=True,
        )
        history = load_conversation_by_id(req.conversation_id)

        if project_root is None:
            return {
                "ok": False,
                "error": "当前对话没有关联项目路径，无法生成可自动应用的修改建议。"
                         "请先在项目设置中添加项目路径。",
            }

        user_prompt = MODIFY_SUGGESTIONS_PROMPT_TEMPLATE.format(
            project_tree=project_tree,
            file_context=file_context,
            chat_history=format_history(history),
            user_task=req.message,
        )

        logger.debug("MODIFY SUGGESTIONS PROMPT:\n%s", user_prompt)

        messages = build_recent_chat_messages(history)
        messages.append({"role": "user", "content": user_prompt})

        selected_model = get_conversation_model(conversation)
        answer = ask_ai_with_messages(
            system_prompt=SYSTEM_PROMPT,
            messages=messages,
            model=selected_model,
        )

        logger.debug("MODIFY SUGGESTIONS RAW OUTPUT:\n%s", answer)

        suggestions, suggestion_checks = build_suggestion_payload(project_root, answer)
        suggestion_id = str(uuid.uuid4())
        summary_text = build_modify_summary(answer, suggestions)

        assistant_message = {
            "id": str(uuid.uuid4()),
            "role": "assistant",
            "content": summary_text,
            "has_suggestions": bool(suggestions),
            "model": selected_model,
            "model_name": get_model_display_name(selected_model),
            "suggestion_id": suggestion_id,
            "metadata": {
                "suggestions": suggestions,
                "suggestion_checks": suggestion_checks,
                "raw_answer": answer,
            },
        }

        new_history = list(history)
        new_history.append({"id": str(uuid.uuid4()), "role": "user", "content": req.message})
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
        return {"ok": False, "error": str(exc)}
