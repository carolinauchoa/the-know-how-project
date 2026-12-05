"""Read config/brand.json: the one place for colours, fonts, slide themes and the icon allowlist."""

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
BRAND_PATH = PROJECT_ROOT / "config" / "brand.json"


def load_brand_data(path: Path = BRAND_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def icon_allowlist(path: Path = BRAND_PATH) -> dict[str, str]:
    """{icon name: what it is used for}, the only icons the LLM may pick (empty if none configured)."""
    allowed = load_brand_data(path).get("icons", {}).get("allowed", {})
    return {name: info["use_for"] for name, info in allowed.items()}
