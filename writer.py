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
    """
    在完整文件中扫描 expected_text。
    返回 0-based 的字符区间 [start, end)。
    如果找不到或不唯一，抛出异常。
    """
    file_text = normalize_newlines(file_text)
    expected_text = normalize_newlines(expected_text)

    if not expected_text.strip():
        raise ValueError("expected_old_code / anchor_code 为空，拒绝自动修改")

    matches: list[int] = []
    start = 0

    while True:
        index = file_text.find(expected_text, start)
        if index == -1:
            break
        matches.append(index)
        start = index + 1

    if not matches:
        raise ValueError("完整扫描文件后，没有找到 expected_old_code / anchor_code，拒绝修改")

    if len(matches) > 1:
        raise ValueError(
            f"完整扫描文件后，找到 {len(matches)} 处匹配，无法唯一确定修改位置，拒绝修改"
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

    insert_text = ensure_trailing_newline(new_code)

    if end_index < len(file_text) and file_text[end_index] != "\n":
        insert_text = "\n" + insert_text

    new_file_text = (
        file_text[:end_index]
        + "\n"
        + insert_text
        + file_text[end_index:]
    )

    file_path.write_text(new_file_text, encoding="utf-8")
    return backup_path











def create_file_with_backup(file_path: Path, content: str) -> Path | None:
    file_path.parent.mkdir(parents=True, exist_ok=True)
    return write_file_with_backup(file_path, content)


def create_folder(folder_path: Path) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)