from pathlib import Path

from utils import normalize_newlines, find_unique_block, make_backup


def write_file_with_backup(file_path: Path, content: str) -> Path | None:
    """写入文件并在写入前创建备份。"""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    backup_path = make_backup(file_path)
    file_path.write_text(content, encoding="utf-8")
    return backup_path


def replace_block_safely(
    file_path: Path,
    expected_old_code: str,
    new_code: str,
) -> Path | None:
    """安全替换代码块 — 通过 expected_old_code 在文件中唯一定位后替换。"""
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    expected_old_code = normalize_newlines(expected_old_code)
    new_code = normalize_newlines(new_code)

    start_index, end_index = find_unique_block(file_text, expected_old_code)
    backup_path = make_backup(file_path)

    new_file_text = (
        file_text[:start_index]
        + new_code
        + file_text[end_index:]
    )
    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path


def delete_block_safely(
    file_path: Path,
    expected_old_code: str,
) -> Path | None:
    """安全删除代码块 — 通过 expected_old_code 在文件中唯一定位后删除。"""
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    expected_old_code = normalize_newlines(expected_old_code)

    start_index, end_index = find_unique_block(file_text, expected_old_code)
    backup_path = make_backup(file_path)

    new_file_text = file_text[:start_index] + file_text[end_index:]
    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path


def insert_after_block_safely(
    file_path: Path,
    anchor_code: str,
    new_code: str,
) -> Path | None:
    """安全插入代码 — 通过 anchor_code 在文件中唯一定位后在之后插入。"""
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    anchor_code = normalize_newlines(anchor_code)
    new_code = normalize_newlines(new_code)

    start_index, end_index = find_unique_block(file_text, anchor_code)
    backup_path = make_backup(file_path)

    insert_text = normalize_newlines(new_code).strip("\n")

    before = file_text[:end_index]
    after = file_text[end_index:]

    if before and not before.endswith("\n"):
        before += "\n"

    new_file_text = before + insert_text

    if insert_text and not insert_text.endswith("\n"):
        new_file_text += "\n"

    if after and not after.startswith("\n"):
        new_file_text += "\n"

    new_file_text += after

    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path


def create_file_with_backup(file_path: Path, content: str) -> Path | None:
    """创建或覆盖文件，写入前创建备份。"""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    return write_file_with_backup(file_path, content)


def create_folder(folder_path: Path) -> None:
    """创建文件夹（已存在则忽略）。"""
    folder_path.mkdir(parents=True, exist_ok=True)
