import os
from pathlib import Path
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()


def generate_text(
    prompt: str,
    *,
    model: str = "gpt-4o-mini",
    provider: str = "openai",
    temperature: float = 0.7,
) -> str:
    """Send a prompt to OpenAI (default) or Anthropic and return the text response."""
    if provider == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("Missing OPENAI_API_KEY in environment or .env")
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("OpenAI returned an empty response")
        return content.strip()

    if provider == "anthropic":
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("Missing ANTHROPIC_API_KEY in environment or .env")
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise ImportError(
                "Install the 'anthropic' package to use provider='anthropic'"
            ) from exc
        client = Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model if model != "gpt-4o-mini" else "claude-3-5-haiku-latest",
            max_tokens=1024,
            temperature=temperature,
            messages=[{"role": "user", "content": prompt}],
        )
        parts = [
            block.text for block in response.content if getattr(block, "text", None)
        ]
        if not parts:
            raise ValueError("Anthropic returned an empty response")
        return "\n".join(parts).strip()

    raise ValueError(f"Unsupported provider: {provider}")


def save_output(text: str, output_path: str | Path) -> Path:
    """Save generated text to disk and return the saved path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path