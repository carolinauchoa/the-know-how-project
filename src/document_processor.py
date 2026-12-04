"""Utilities for loading and normalizing source documents."""

from pathlib import Path
import re


def read_text(path: str | Path) -> str:
    """Read a UTF-8 text document from *path* and ensure it is non-empty."""
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Document not found: {file_path}")
    if not file_path.is_file():
        raise ValueError(f"Path is not a file: {file_path}")

    content = file_path.read_text(encoding="utf-8").strip()
    if not content:
        raise ValueError(f"Document is empty: {file_path}")
    return content


def parse_markdown_sections(markdown_text: str) -> dict[str, str]:
    """Split Markdown text into {heading: body} sections based on # to ### headers."""
    sections: dict[str, str] = {}
    current_heading = "Overview"
    buffer: list[str] = []

    for line in markdown_text.splitlines():
        header_match = re.match(r"^(#{1,3})\s+(.+)$", line.strip())
        if header_match:
            if buffer:
                body = "\n".join(buffer).strip()
                if body:
                    sections[current_heading] = body
                buffer = []
            current_heading = header_match.group(2).strip()
        else:
            buffer.append(line)

    if buffer:
        body = "\n".join(buffer).strip()
        if body:
            sections[current_heading] = body

    return sections


def chunk_text(text: str, chunk_size: int = 1_000) -> list[str]:
    """Split text into simple, fixed-size chunks."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]
