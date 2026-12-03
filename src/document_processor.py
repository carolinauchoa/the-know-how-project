"""Utilities for loading and normalizing source documents."""

from pathlib import Path


def read_text(path: str | Path) -> str:
    """Read a UTF-8 text document from *path*."""
    return Path(path).read_text(encoding="utf-8")


def chunk_text(text: str, chunk_size: int = 1_000) -> list[str]:
    """Split text into simple, fixed-size chunks."""
    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")
    return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

