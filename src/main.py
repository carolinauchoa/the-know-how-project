"""Command-line entry point for The Know-How Project."""

from .content_pipeline import build_prompt


def main() -> None:
    """Run a minimal pipeline smoke test."""
    print(build_prompt("Project overview"))


if __name__ == "__main__":
    main()
