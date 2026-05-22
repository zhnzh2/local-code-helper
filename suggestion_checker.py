from pathlib import Path


def normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def get_line_range_text(file_text: str, start_line: int, end_line: int) -> str:
    lines = normalize_newlines(file_text).splitlines()
    if start_line < 1 or end_line < start_line or end_line > len(lines):
        raise ValueError(
            f"行号范围无效：{start_line}-{end_line}，文件共 {len(lines)} 行"
        )

    return "\n".join(lines[start_line - 1:end_line])


def find_all_occurrences(file_text: str, block_text: str) -> list[int]:
    file_text = normalize_newlines(file_text)
    block_text = normalize_newlines(block_text)

    if not block_text.strip():
        return []

    positions: list[int] = []
    start = 0

    while True:
        index = file_text.find(block_text, start)
        if index == -1:
            break
        positions.append(index)
        start = index + 1

    return positions


def check_replace_or_delete(
    file_path: Path,
    start_line: int | None,
    end_line: int | None,
    expected_old_code: str | None,
) -> dict:
    if expected_old_code is None:
        return {
            "ok": False,
            "reason": "缺少 expected_old_code",
            "line_match": False,
            "unique_match": False,
        }

    if not file_path.exists():
        return {
            "ok": False,
            "reason": f"文件不存在：{file_path}",
            "line_match": False,
            "unique_match": False,
        }

    file_text = file_path.read_text(encoding="utf-8")
    expected = normalize_newlines(expected_old_code).strip("\n")

    line_match = False
    line_text = ""

    if start_line is not None and end_line is not None:
        try:
            line_text = get_line_range_text(file_text, start_line, end_line).strip("\n")
            line_match = normalize_newlines(line_text) == expected
        except Exception:
            line_match = False

    positions = find_all_occurrences(file_text, expected_old_code)

    if line_match:
        return {
            "ok": True,
            "reason": "行号范围与 expected_old_code 匹配",
            "line_match": True,
            "unique_match": len(positions) == 1,
            "match_count": len(positions),
        }

    if len(positions) == 1:
        return {
            "ok": True,
            "reason": "行号不匹配，但全文扫描找到唯一 expected_old_code，可安全定位",
            "line_match": False,
            "unique_match": True,
            "match_count": 1,
        }

    if len(positions) == 0:
        return {
            "ok": False,
            "reason": "行号不匹配，全文也找不到 expected_old_code",
            "line_match": False,
            "unique_match": False,
            "match_count": 0,
        }

    return {
        "ok": False,
        "reason": f"行号不匹配，全文找到 {len(positions)} 处 expected_old_code，无法唯一定位",
        "line_match": False,
        "unique_match": False,
        "match_count": len(positions),
    }


def check_insert(
    file_path: Path,
    anchor_code: str | None,
) -> dict:
    if anchor_code is None:
        return {
            "ok": False,
            "reason": "缺少 anchor_code",
            "unique_match": False,
        }

    if not file_path.exists():
        return {
            "ok": False,
            "reason": f"文件不存在：{file_path}",
            "unique_match": False,
        }

    file_text = file_path.read_text(encoding="utf-8")
    positions = find_all_occurrences(file_text, anchor_code)

    if len(positions) == 1:
        return {
            "ok": True,
            "reason": "全文扫描找到唯一 anchor_code，可安全插入",
            "unique_match": True,
            "match_count": 1,
        }

    if len(positions) == 0:
        return {
            "ok": False,
            "reason": "全文找不到 anchor_code",
            "unique_match": False,
            "match_count": 0,
        }

    return {
        "ok": False,
        "reason": f"全文找到 {len(positions)} 处 anchor_code，无法唯一定位",
        "unique_match": False,
        "match_count": len(positions),
    }


def check_suggestion(project_root: Path, suggestion: dict) -> dict:
    action = suggestion.get("action")
    file = suggestion.get("file")

    if not file:
        return {
            "ok": False,
            "reason": "缺少 file 字段",
        }

    file_path = (project_root / file).resolve()

    try:
        file_path.relative_to(project_root.resolve())
    except ValueError:
        return {
            "ok": False,
            "reason": "文件路径不在项目目录内",
        }

    if action in {"replace_lines", "delete_lines"}:
        return check_replace_or_delete(
            file_path=file_path,
            start_line=suggestion.get("start_line"),
            end_line=suggestion.get("end_line"),
            expected_old_code=(
                suggestion.get("expected_old_code")
                if suggestion.get("expected_old_code") is not None
                else suggestion.get("original_code")
            ),
        )

    if action == "insert_after_line":
        return check_insert(
            file_path=file_path,
            anchor_code=(
                suggestion.get("anchor_code")
                if suggestion.get("anchor_code") is not None
                else suggestion.get("original_code")
            ),
        )

    if action in {"create_file", "create_folder"}:
        return {
            "ok": True,
            "reason": "新建文件/文件夹操作不需要原代码匹配",
        }

    return {
        "ok": False,
        "reason": f"未知 action：{action}",
    }