"""Local knowledge-base storage helpers."""

from pathlib import Path
from src.document_processor import parse_markdown_sections, read_text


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

    def load_collection(self, collection: str = "primary") -> dict:
        """Load and parse documents for a single collection ('primary' or 'secondary')."""
        collection_path = self.root / collection
        if not collection_path.exists():
            raise FileNotFoundError(f"Collection folder not found: {collection_path}")

        paths = self.documents(collection)
        if not paths:
            raise FileNotFoundError(f"No documents found in collection: {collection_path}")

        items = []
        warnings = []

        for path in paths:
            rel_path = str(path.relative_to(collection_path))
            try:
                text = read_text(path)
                sections = parse_markdown_sections(text) if path.suffix.lower() == ".md" else {"Content": text}
                items.append(
                    {
                        "path": rel_path,
                        "text": text,
                        "sections": sections,
                    }
                )
            except ValueError as err:
                warnings.append(str(err))

        combined_text = "\n\n".join(
            f"=== {item['path']} ===\n{item['text']}" for item in items
        )
        return {
            "collection": collection,
            "combined_text": combined_text,
            "items": items,
            "warnings": warnings,
        }