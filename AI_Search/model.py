DEFAULT_HOST = "https://ollama.com"

DEFAULT_MODEL = "gpt-oss:120b"

KNOWN_MODELS = (
    "gpt-oss:120b",
    "gpt-oss:20b",
    "gemma4:31b",
    "glm-5.2:cloud",
    "kimi-k3:cloud",
)


def resolve_model(name: str = "") -> str:
    name = (name or "").strip()
    return name or DEFAULT_MODEL
