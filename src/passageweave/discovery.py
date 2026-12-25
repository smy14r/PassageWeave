from pathlib import Path


def discover_markdown(root: Path) -> list[Path]:
    if root.is_symlink():
        return []

    markdown_files: list[Path] = []
    for path in root.iterdir():
        if path.is_symlink():
            continue
        if path.is_file() and path.suffix.lower() == ".md":
            markdown_files.append(path)
        elif path.is_dir():
            markdown_files.extend(discover_markdown(path))

    return sorted(markdown_files)