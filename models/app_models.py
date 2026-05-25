"""Pydantic 请求模型。"""

from pydantic import BaseModel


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
