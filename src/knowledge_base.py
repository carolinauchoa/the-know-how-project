"""Local knowledge-base storage helpers."""

from pathlib import Path


class KnowledgeBase:
    """A small filesystem-backed knowledge base."""

    def __init__(self, root: str | Path = "knowledge_base") -> None:
        self.root = Path(root)

    def documents(self, collection: str = "primary") -> list[Path]:
        """Return text and Markdown documents in a collection."""
        collection_path = self.root / collection
        if not collection_path.exists():
            return []
        return sorted(
            path
            for path in collection_path.rglob("*")
            if path.is_file() and path.suffix.lower() in {".md", ".txt", ".json"}
        )

