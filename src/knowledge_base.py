"""Local knowledge-base storage helpers."""

import re
from pathlib import Path
from src.document_processor import parse_markdown_sections, read_text


# Collections whose documents must be human-reviewed before use. The case
# collector writes `status: draft` files here; only `status: approved` ones load.
REVIEWED_COLLECTIONS = {"secondary"}
# Files that load only when their FIRST line is `status: approved`, in any collection
# (we draft them with the AI and approve them ourselves).
REVIEWED_FILES = {"playbook.md"}
_APPROVED = re.compile(r"^status:\s*approved\s*$", re.MULTILINE)
_FIRST_LINE_STATUS = re.compile(r"\A\s*status:\s*(\w+)\s*$", re.MULTILINE | re.IGNORECASE)


_HTML_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def has_content(text: str) -> bool:
    """False if the document is blank or holds only HTML comments (instructions)."""
    return bool(_HTML_COMMENT.sub("", text).strip())


def is_approved(text: str) -> bool:
    """True if the document carries a `status: approved` line."""
    return bool(_APPROVED.search(text))


def first_line_status(text: str) -> str:
    """'draft' / 'approved' / ... from a first line `status: ...`; '' if there is none."""
    match = _FIRST_LINE_STATUS.match(text)
    return match.group(1).lower() if match else ""


def needs_review_skip(collection: str, name: str, text: str) -> bool:
    """True if the document must not be used yet.
    - secondary (case studies): needs a `status: approved` line (front matter);
    - a REVIEWED_FILES file (the playbook): its first line must be `status: approved`;
    - any other file whose first line is `status: ...`: that status must be approved."""
    if collection in REVIEWED_COLLECTIONS:
        return not is_approved(text)
    if name in REVIEWED_FILES:
        return first_line_status(text) != "approved"
    status = first_line_status(text)
    return bool(status) and status != "approved"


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
                if not has_content(text):
                    warnings.append(f"Skipped empty document: {rel_path}")
                    continue
                if needs_review_skip(collection, path.name, text):
                    warnings.append(f"Skipped unapproved document: {rel_path}")
                    continue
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