import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
load_dotenv()


def get(name: str, default: str = "") -> str:
    return (os.getenv(name, default) or "").strip()


OLLAMA_KEY = get("OLLAMA_CLOID") or get("OLLAMA_API_KEY") or get("OLLAMA_KEY")
OLLAMA_HOST = get("OLLAMA_HOST", "https://ollama.com")
OLLAMA_MODEL = get("OLLAMA_MODEL", "gpt-oss:120b")
AI_CHAT_HOST = get("AI_CHAT_HOST", "127.0.0.1")
AI_CHAT_PORT = get("AI_CHAT_PORT", "5000")

NUMVERIFY_API = get("NUMVERIFY_API")
NINJAS_MAIL_API = get("NINJAS_MAIL_API")
VIRUS_TOTAL = get("VIRUS_TOTAL")
ABUSEPDB_API = get("ABUSEPDB_API")
IPGEOLOCATION_API = get("ipgeolocation.io")
IPINFO_LITE = get("IPINFO_LITE")
EXIFTOOLS_API = get("EXIFTOOLS_API")

DADATA_API = get("DADATA_API")
DADATA_SECRET = get("DADAT_SECRET")
OFFDATA = get("OFFDATA")
NINJAS_BIN_API = get("NINJAS_BIN_API")
VK_API = get("VK_API")

LOCALDB_DIR = get("LOCALDB_DIR")

_IMPORTANT = {
    "OLLAMA_CLOID": OLLAMA_KEY,
    "VK_API": VK_API,
    "DADATA_API": DADATA_API,
    "OFFDATA": OFFDATA,
    "VIRUS_TOTAL": VIRUS_TOTAL,
}


def missing_keys() -> list:
    return [name for name, value in _IMPORTANT.items() if not value]
