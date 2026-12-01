"""
Configuration Manager for Personal Legal Cloud Agent.
Loads environment variables and resolves filesystem paths resiliently.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PARENT_DIR = BASE_DIR.parent

# Attempt to load .env file from BASE_DIR or current directory
try:
    from dotenv import load_dotenv
    if (BASE_DIR / ".env").exists():
        load_dotenv(dotenv_path=BASE_DIR / ".env")
    else:
        load_dotenv()
except ImportError:
    pass

# Database & Template Paths
_env_db = os.environ.get("CORPUS_DB_PATH")
if _env_db and Path(_env_db).exists():
    CORPUS_DB_PATH = Path(_env_db).resolve()
elif (BASE_DIR / "corpus.db").exists():
    CORPUS_DB_PATH = (BASE_DIR / "corpus.db").resolve()
elif (PARENT_DIR / "corpus.db").exists():
    CORPUS_DB_PATH = (PARENT_DIR / "corpus.db").resolve()
else:
    CORPUS_DB_PATH = BASE_DIR / "corpus.db"

MEMORY_DB_PATH = Path(os.environ.get("MEMORY_DB_PATH", str(BASE_DIR / "legal_memory.db"))).resolve()

TEMPLATES_DIR = (BASE_DIR / "templates" / "drafts").resolve()
if not TEMPLATES_DIR.exists() and (PARENT_DIR / "templates" / "drafts").exists():
    TEMPLATES_DIR = (PARENT_DIR / "templates" / "drafts").resolve()

# Authentication & API Keys
DISCORD_BOT_TOKEN = os.environ.get("DISCORD_BOT_TOKEN", "").strip()
DISCORD_GUILD_ID = os.environ.get("DISCORD_GUILD_ID", "").strip()

# Speech-to-Text (STT) Voice Note Engine & LLM Fallback (Groq)
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_CHAT_MODEL = os.environ.get("GROQ_CHAT_MODEL", "openai/gpt-oss-120b").strip()

# Model Tier: "free" (default, $0.00/mo) or "turbo" (micro-cost frontier models)
MODEL_TIER = os.environ.get("MODEL_TIER", "free").strip().lower()

# OpenRouter Configuration & Models Pool
OPENROUTER_API_KEY = os.environ.get("OPENROUTER_API_KEY", "").strip()
OPENROUTER_BASE_URL = os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/")

# Curated pool of active, high-context free models on OpenRouter (Tuned for Legal Reasoning)
OPENROUTER_FREE_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",             # 550B Flagship Legal Reasoning (1M Context)
    "google/gemma-4-31b-it:free",                         # 31B Dense Rigid Schema Follower (262k Context)
    "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free", # 30B MoE Specialized Legal Deductive Reasoning (256k Context)
    "nvidia/nemotron-3.5-lightning:free",                 # High-Throughput Fallback (1M Context)
    "google/gemma-4-26b-a4b-it:free",                     # MoE Secondary Fallback (262k Context)
    "openrouter/free"                                     # Global Auto-Router Safety Net (200k Context)
]

# Turbo frontier models (sub-2s responses at $0.0006/query)
OPENROUTER_TURBO_MODELS = [
    "google/gemini-2.5-flash",
    "deepseek/deepseek-chat"
]

# Firebase Configuration
FIREBASE_CREDENTIALS_PATH = os.environ.get("FIREBASE_CREDENTIALS_PATH", "").strip()
FIREBASE_PROJECT_ID = os.environ.get("FIREBASE_PROJECT_ID", "").strip()

# Cloud Server Configuration
PORT = int(os.environ.get("PORT", "8080"))
HOST = os.environ.get("HOST", "0.0.0.0")

# Logging & Environment
ENV = os.environ.get("ENV", "production")
DEBUG = os.environ.get("DEBUG", "false").lower() in ("true", "1", "yes")

# Security, Anti-Abuse & Rate-Limiting Controls
MAX_QUERY_LENGTH = int(os.environ.get("MAX_QUERY_LENGTH", "1000"))
RATE_LIMIT_PER_MINUTE = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "5"))
ALLOWED_USER_IDS = set(filter(None, [x.strip() for x in os.environ.get("ALLOWED_USER_IDS", "").split(",")]))
ALLOWED_GUILD_IDS = set(filter(None, [x.strip() for x in os.environ.get("ALLOWED_GUILD_IDS", "").split(",")]))
AUTO_RESPOND_CHANNELS = set(filter(None, [x.strip().lower() for x in os.environ.get("AUTO_RESPOND_CHANNELS", "legal").split(",")]))
