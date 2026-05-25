"""代码修改应用 API。"""

import logging

from fastapi import APIRouter

from services.writer import (
    replace_block_safely,
    insert_after_block_safely,
    delete_block_safely,
    create_file_with_backup,
    create_folder,
)
from models.app_models import ApplyModificationRequest
from services.app_helpers import resolve_project_root_from_request, ensure_inside_project


logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/apply-modification")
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
            return {"ok": True, "message": f"已创建文件夹：{file_value}"}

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
        return {"ok": False, "error": str(exc)}
