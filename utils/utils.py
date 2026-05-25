"""公共工具函数，供 writer、suggestion_checker、app 等模块复用。"""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


# ── 文本规范化 ──────────────────────────────────────────────


def normalize_newlines(text: str) -> str:
    """统一换行符为 \\n。"""
    return text.replace("\r\n", "\n").replace("\r", "\n")


# ── 代码块定位 ──────────────────────────────────────────────


def find_unique_block(file_text: str, expected_text: str) -> tuple[int, int]:
    """
    在 file_text 中唯一定位 expected_text。

    返回 (start_index, end_index)。
    如果找不到或找到多处，抛出 ValueError 并附带详细原因。
    """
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
        # 尝试忽略空白后匹配，给出更有用的错误信息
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


def find_all_occurrences(file_text: str, block_text: str) -> list[int]:
    """返回 block_text 在 file_text 中所有出现位置的起始索引列表。"""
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


# ── 修改建议解析 ────────────────────────────────────────────


def parse_suggestions_from_model_output(text: str) -> list[dict]:
    """
    尽量从模型输出中解析 JSON 修改建议数组。

    支持：
    1. 纯 JSON 数组
    2. 前面带简短说明，后面跟 JSON 数组
    3. Markdown 代码块中的 ```json [...] ```
    """
    raw = text.strip()

    # 情况 1：纯 JSON
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
    except Exception:
        pass

    # 情况 2：去掉常见 Markdown 代码块围栏
    cleaned = (
        raw
        .replace("```json", "```")
        .replace("```JSON", "```")
        .replace("```javascript", "```")
    )

    if "```" in cleaned:
        parts = cleaned.split("```")

        for part in parts:
            candidate = part.strip()

            if not candidate.startswith("["):
                continue

            try:
                data = json.loads(candidate)
                if isinstance(data, list):
                    return [item for item in data if isinstance(item, dict)]
            except Exception:
                continue

    # 情况 3：从第一个 [ 到最后一个 ] 截取
    start = raw.find("[")
    end = raw.rfind("]")

    if start != -1 and end != -1 and end > start:
        candidate = raw[start:end + 1]

        try:
            data = json.loads(candidate)
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict)]
        except Exception:
            pass

    return []


def normalize_suggestion_fields(suggestion: dict) -> dict:
    """统一模型返回字段，降低模型偶尔漏字段导致的前后端不一致。"""
    item = dict(suggestion)

    if item.get("expected_old_code") is None and item.get("original_code") is not None:
        item["expected_old_code"] = item.get("original_code")

    if item.get("anchor_code") is None and item.get("original_code") is not None:
        item["anchor_code"] = item.get("original_code")

    if item.get("code") is None and item.get("new_code") is not None:
        item["code"] = item.get("new_code")

    if item.get("new_code") is None and item.get("code") is not None:
        item["new_code"] = item.get("code")

    if item.get("description") is None:
        action = item.get("action") or "未知操作"
        file = item.get("file") or "未知文件"
        item["description"] = f"{action}: {file}"

    return item


# ── 文件备份 ────────────────────────────────────────────────


def make_backup(file_path: Path) -> Path | None:
    """在 .code_helper_backups 目录下创建带时间戳的备份。"""
    from datetime import datetime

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