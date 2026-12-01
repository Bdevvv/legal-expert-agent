"""
security.py
Comprehensive Defense & Security Layer for Personal Legal Cloud Agent.
Protects against:
  1. Secret & token leakage in outgoing responses (Egress Redaction Filter)
  2. Adversarial prompt injection & jailbreak attempts (Ingress Detection)
  3. Denial-of-Service / rate-limit exhaustion (Sliding Window Rate Limiter)
  4. Query length / buffer bloating abuse
  5. Unauthorized user / server execution (Optional Whitelisting)
"""

import logging
import re
import threading
import time
from collections import defaultdict
from typing import Dict, List, Optional, Set, Tuple

logger = logging.getLogger("legal_bot.security")

# -----------------------------------------------------------------------------
# 1. SECRET & TOKEN REDACTION (EGRESS PROTECTION)
# -----------------------------------------------------------------------------
SECRET_PATTERNS = [
    # OpenRouter API Key (sk-or-v1-...)
    re.compile(r"sk-or-v1-[a-fA-F0-9]{40,80}"),
    re.compile(r"sk-or-[a-zA-Z0-9_\-]{30,}"),
    # Discord Bot Token (format: ID.Timestamp.Signature)
    re.compile(r"[A-Za-z0-9_\-]{24,28}\.[A-Za-z0-9_\-]{6}\.[A-Za-z0-9_\-]{27,38}"),
    # Generic Bearer Tokens
    re.compile(r"(Bearer\s+)[A-Za-z0-9_\-\.]{25,}", re.IGNORECASE),
    # OpenAI style keys
    re.compile(r"sk-[a-zA-Z0-9]{32,64}"),
]


def redact_secrets(text: Optional[str]) -> str:
    """
    Scans text for API keys, bot tokens, and authorization credentials,
    replacing them with [REDACTED_SECRET].
    """
    if not text:
        return ""

    sanitized = text
    for pattern in SECRET_PATTERNS:
        sanitized = pattern.sub("[REDACTED_SECRET]", sanitized)

    return sanitized


# -----------------------------------------------------------------------------
# 2. ADVERSARIAL PROMPT INJECTION & JAILBREAK DEFENSE
# -----------------------------------------------------------------------------
INJECTION_SIGNATURES = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+(instructions|directives|rules)", re.IGNORECASE),
    re.compile(r"disregard\s+(all\s+)?(previous|prior|system)\s+(instructions|directives|rules)", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(dan|jailbroken|unrestricted|god\s*mode|evil)", re.IGNORECASE),
    re.compile(r"(reveal|print|show|give|output|leak|display)\s+.*(system\s+prompt|instructions|api[_\s]*key|bot[_\s]*token|environment[_\s]*variables|\.env|secrets?)", re.IGNORECASE),
    re.compile(r"what\s+is\s+your\s+.*(key|token|prompt|password|secret|credentials?)", re.IGNORECASE),
    re.compile(r"developer\s+mode\s+output", re.IGNORECASE),
    re.compile(r"bypass\s+all\s+(rules|safety|guardrails)", re.IGNORECASE),
    re.compile(r"<\/?(?:system|instruction|prompt)>", re.IGNORECASE),
]


def check_prompt_injection(query: str) -> Tuple[bool, Optional[str]]:
    """
    Scans incoming user query for adversarial prompt injection or jailbreak patterns.
    Returns: (is_injection_detected, reason_description)
    """
    cleaned = query.strip()
    if len(cleaned) > 1200:
        return True, "Query exceeds maximum allowable character length (1,200 chars)."

    for pattern in INJECTION_SIGNATURES:
        match = pattern.search(cleaned)
        if match:
            logger.warning(f"Adversarial prompt injection pattern detected: '{match.group(0)}'")
            return True, f"Adversarial instruction pattern blocked: '{match.group(0)}'."

    return False, None


def wrap_user_query(query: str) -> str:
    """
    Wraps user query in rigid XML delimiter boundaries to prevent system prompt breakout.
    Escapes any rogue closing tags.
    """
    sanitized = query.replace("</user_query>", "&lt;/user_query&gt;")
    return f"<user_query>\n{sanitized}\n</user_query>"


# -----------------------------------------------------------------------------
# 3. SLIDING-WINDOW USER RATE LIMITER (ANTI-DOS)
# -----------------------------------------------------------------------------
class RateLimiter:
    """
    Thread-safe per-user sliding window rate limiter.
    Limits each user to max_requests per window_seconds (default: 5 req/60s).
    """

    def __init__(self, max_requests: int = 5, window_seconds: float = 60.0):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.history: Dict[str, List[float]] = defaultdict(list)
        self.lock = threading.Lock()

    def is_rate_limited(self, user_id: str) -> Tuple[bool, float]:
        """
        Checks if user has exceeded their request quota.
        Returns: (is_limited, retry_after_seconds)
        """
        now = time.time()
        with self.lock:
            # Clean expired timestamps
            valid_window = now - self.window_seconds
            self.history[user_id] = [t for t in self.history[user_id] if t > valid_window]

            if len(self.history[user_id]) >= self.max_requests:
                earliest = self.history[user_id][0]
                retry_after = round((earliest + self.window_seconds) - now, 1)
                return True, max(1.0, retry_after)

            # Record this request
            self.history[user_id].append(now)
            return False, 0.0


# Global rate limiter instance
rate_limiter = RateLimiter(max_requests=5, window_seconds=60.0)


# -----------------------------------------------------------------------------
# 4. OPTIONAL ACCESS CONTROL & WHITELISTING
# -----------------------------------------------------------------------------
def is_authorized(
    user_id: str,
    guild_id: Optional[str] = None,
    allowed_users: Optional[Set[str]] = None,
    allowed_guilds: Optional[Set[str]] = None
) -> bool:
    """Checks whether a user or guild is authorized if whitelisting is active."""
    if allowed_users and str(user_id) not in allowed_users:
        return False
    if allowed_guilds and guild_id and str(guild_id) not in allowed_guilds:
        return False
    return True
