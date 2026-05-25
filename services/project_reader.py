from pathlib import Path


IGNORE_DIRS = {
    ".git",
    ".idea",
    ".vscode",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".venv",
    "venv",
    "env",
    "node_modules",
    "dist",
    "build",
    "target",
    ".next",
    ".nuxt",
    ".code_helper_backups",
    ".code_helper_data",
}

TEXT_SUFFIXES = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".html",
    ".css",
    ".scss",
    ".json",
    ".md",
    ".txt",
    ".yml",
    ".yaml",
    ".toml",
    ".ini",
    ".cfg",
    ".c",
    ".cpp",
    ".h",
    ".hpp",
    ".java",
    ".go",
    ".rs",
    ".php",
    ".rb",
    ".sh",
    ".bat",
    ".ps1",
    ".sql",
}


def build_project_tree(root: Path, max_depth: int = 3) -> str:
    root = root.resolve()
    lines: list[str] = [f"{root.name}/"]

    def walk(current: Path, prefix: str, depth: int) -> None:
        if depth > max_depth:
            return

        try:
            children = sorted(
                current.iterdir(),
                key=lambda p: (p.is_file(), p.name.lower())
            )
        except PermissionError:
            lines.append(f"{prefix}[Permission Denied]")
            return

        for child in children:
            if child.name in IGNORE_DIRS:
                continue

            if child.is_dir():
                lines.append(f"{prefix}{child.name}/")
                walk(child, prefix + "  ", depth + 1)
            else:
                lines.append(f"{prefix}{child.name}")

    walk(root, "  ", 1)
    return "\n".join(lines)


def is_text_file(path: Path) -> bool:
    return path.suffix.lower() in TEXT_SUFFIXES


def read_text_file(path: Path, max_chars: int = 20000) -> str:
    path = path.resolve()

    if not path.exists():
        return f"[文件不存在] {path}"

    if not path.is_file():
        return f"[不是文件] {path}"

    if not is_text_file(path):
        return f"[跳过非文本文件] {path}"

    try:
        content = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        try:
            content = path.read_text(encoding="gbk")
        except Exception as exc:
            return f"[读取失败] {path}\n原因：{exc}"
    except Exception as exc:
        return f"[读取失败] {path}\n原因：{exc}"

    if len(content) > max_chars:
        return content[:max_chars] + "\n\n[文件内容过长，已截断]"

    return content


def collect_file_context(project_root: Path, relative_files: list[str]) -> str:
    if not relative_files:
        return "[用户没有指定文件，当前只提供项目结构。]"

    blocks: list[str] = []

    for relative_file in relative_files:
        relative_file = relative_file.strip()
        if not relative_file:
            continue

        file_path = (project_root / relative_file).resolve()

        try:
            file_path.relative_to(project_root.resolve())
        except ValueError:
            content = f"[拒绝读取项目目录之外的文件] {relative_file}"
            blocks.append(
                f"\n--- FILE: {relative_file} ---\n"
                f"{content}\n"
                f"--- END FILE: {relative_file} ---\n"
            )
            continue

        content = read_text_file(file_path)

        blocks.append(
            f"\n--- FILE: {relative_file} ---\n"
            f"{content}\n"
            f"--- END FILE: {relative_file} ---\n"
        )

    return "\n".join(blocks)

def collect_all_project_files(
    project_root: Path,
    max_file_chars: int = 20000,
    max_total_chars: int = 120000,
) -> str:
    project_root = project_root.resolve()

    blocks: list[str] = []
    total_chars = 0

    for file_path in sorted(project_root.rglob("*")):
        try:
            if file_path.is_symlink():
                continue
        except OSError:
            continue
        if not file_path.is_file():
            continue

        if any(part in IGNORE_DIRS for part in file_path.parts):
            continue

        if file_path.name.startswith('.'):
            continue

        if not is_text_file(file_path):
            continue

        try:
            relative_path = file_path.relative_to(project_root)
        except ValueError:
            continue

        content = read_text_file(file_path, max_chars=max_file_chars)

        block = (
            f"\n--- FILE: {relative_path.as_posix()} ---\n"
            f"{content}\n"
            f"--- END FILE: {relative_path.as_posix()} ---\n"
        )

        if total_chars + len(block) > max_total_chars:
            blocks.append(
                "\n[项目文件内容过多，后续文件已省略。"
                "如果需要更精确修改，请缩小项目范围或指定重点文件。]\n"
            )
            break

        blocks.append(block)
        total_chars += len(block)

    if not blocks:
        return "[没有读取到任何可用的文本文件。]"

    return "\n".join(blocks)

def build_project_file_tree(root: Path, max_depth: int = 5) -> list[dict]:
    """
    返回适合前端渲染成可勾选树的项目文件结构。

    返回格式：
    [
        {
            "name": "static",
            "path": "static",
            "type": "dir",
            "children": [...]
        },
        {
            "name": "app.py",
            "path": "app.py",
            "type": "file"
        }
    ]
    """
    root = root.resolve()

    def walk(current: Path, depth: int) -> list[dict]:
        if depth > max_depth:
            return []

        try:
            children = sorted(
                current.iterdir(),
                key=lambda p: (p.is_file(), p.name.lower()),
            )
        except PermissionError:
            return []

        result: list[dict] = []

        for child in children:
            if child.name in IGNORE_DIRS:
                continue

            if child.name.startswith(".") and child.name not in {".env.example", ".gitignore"}:
                continue

            try:
                relative_path = child.relative_to(root).as_posix()
            except ValueError:
                continue

            if child.is_dir():
                node = {
                    "name": child.name,
                    "path": relative_path,
                    "type": "dir",
                    "children": walk(child, depth + 1),
                }

                result.append(node)
                continue

            if not child.is_file():
                continue

            if not is_text_file(child):
                continue

            result.append({
                "name": child.name,
                "path": relative_path,
                "type": "file",
            })

        return result

    return walk(root, 1)