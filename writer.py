from pathlib import Path
from datetime import datetime


def make_backup(file_path: Path) -> Path | None:
    if not file_path.exists():
        return None

    backup_dir = file_path.parent / ".code_helper_backups"
    backup_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_name = f"{file_path.name}.{timestamp}.bak"
    backup_path = backup_dir / backup_name

    backup_path.write_text(
        file_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    return backup_path


def write_file_with_backup(file_path: Path, content: str) -> Path | None:
    file_path.parent.mkdir(parents=True, exist_ok=True)

    backup_path = make_backup(file_path)

    file_path.write_text(content, encoding="utf-8")

    return backup_path


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def ensure_trailing_newline(text: str) -> str:
    if text and not text.endswith("\n"):
        return text + "\n"
    return text

def find_unique_block_by_text(file_text: str, expected_text: str) -> tuple[int, int]:
    file_text = normalize_newlines(file_text)
    expected_text = normalize_newlines(expected_text)

    if not expected_text.strip():
        raise ValueError("用于定位的代码块为空，无法安全修改。")

    matches: list[int] = []
    start = 0

    while True:
        index = file_text.find(expected_text, start)

        if index == -1:
            break

        matches.append(index)
        start = index + 1

    if len(matches) == 0:
        compact_file = "".join(file_text.split())
        compact_expected = "".join(expected_text.split())

        if compact_expected and compact_expected in compact_file:
            raise ValueError(
                "找不到完全一致的 expected_old_code / anchor_code，但忽略空白后能找到相似内容。"
                "这通常是缩进、空行或换行差异导致的。请重新生成修改建议，或手动调整原代码块。"
            )

        raise ValueError(
            "找不到 expected_old_code / anchor_code，无法安全修改。"
            "可能原因：文件已经被改过，或模型引用了不存在的旧代码。"
        )

    if len(matches) > 1:
        raise ValueError(
            f"expected_old_code / anchor_code 在文件中出现 {len(matches)} 次，"
            "无法唯一定位，已拒绝修改。请让模型提供更长、更唯一的定位代码块。"
        )

    start_index = matches[0]
    end_index = start_index + len(expected_text)
    return start_index, end_index

def replace_block_safely(file_path: Path, expected_old_code: str, new_code: str) -> Path | None:
    """
    安全替换代码块：
    不相信模型行号，只通过 expected_old_code 在完整文件中唯一定位。
    """
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    expected_old_code = normalize_newlines(expected_old_code)
    new_code = normalize_newlines(new_code)

    start_index, end_index = find_unique_block_by_text(file_text, expected_old_code)

    backup_path = make_backup(file_path)

    new_file_text = (
        file_text[:start_index]
        + new_code
        + file_text[end_index:]
    )

    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path


def delete_block_safely(file_path: Path, expected_old_code: str) -> Path | None:
    """
    安全删除代码块：
    不相信模型行号，只通过 expected_old_code 在完整文件中唯一定位。
    """
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    expected_old_code = normalize_newlines(expected_old_code)

    start_index, end_index = find_unique_block_by_text(file_text, expected_old_code)

    backup_path = make_backup(file_path)

    new_file_text = file_text[:start_index] + file_text[end_index:]

    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path


def insert_after_block_safely(file_path: Path, anchor_code: str, new_code: str) -> Path | None:
    """
    安全插入代码：
    不相信模型行号，只通过 anchor_code 在完整文件中唯一定位。
    """
    file_text = normalize_newlines(file_path.read_text(encoding="utf-8"))
    anchor_code = normalize_newlines(anchor_code)
    new_code = normalize_newlines(new_code)

    start_index, end_index = find_unique_block_by_text(file_text, anchor_code)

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
    file_path.parent.mkdir(parents=True, exist_ok=True)
    return write_file_with_backup(file_path, content)


def create_folder(folder_path: Path) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)