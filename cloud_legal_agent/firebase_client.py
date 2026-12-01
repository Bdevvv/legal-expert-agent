"""
firebase_client.py
Manages persistent user sessions, conversation memory, draft bookmarks, and compliance audit logs
using Google Cloud Firestore (via firebase-admin) with a resilient local fallback.
"""

import json
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import BASE_DIR, FIREBASE_CREDENTIALS_PATH, FIREBASE_PROJECT_ID

logger = logging.getLogger("legal_bot.firebase")

_firestore_client = None
_firestore_disabled = False
_local_fallback_cache: Dict[str, Any] = {
    "sessions": {},
    "drafts": {},
    "audit_logs": {}
}


def get_firestore_client():
    """
    Initializes and returns the Firestore client instance.
    Gracefully falls back to None if credentials are missing, logging a diagnostic notice once.
    """
    global _firestore_client, _firestore_disabled
    if _firestore_disabled:
        return None
    if _firestore_client is not None:
        return _firestore_client

    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if not firebase_admin._apps:
            if FIREBASE_CREDENTIALS_PATH and Path(FIREBASE_CREDENTIALS_PATH).exists():
                cred = credentials.Certificate(FIREBASE_CREDENTIALS_PATH)
                firebase_admin.initialize_app(cred, {"projectId": FIREBASE_PROJECT_ID})
                logger.info(f"Initialized Firebase with certificate: {FIREBASE_CREDENTIALS_PATH}")
            else:
                # Use Application Default Credentials (ADC) on Google Cloud Run
                try:
                    cred = credentials.ApplicationDefault()
                    firebase_admin.initialize_app(cred, {"projectId": FIREBASE_PROJECT_ID})
                    logger.info(f"Initialized Firebase with ADC (Project: {FIREBASE_PROJECT_ID})")
                except Exception as adc_err:
                    _firestore_disabled = True
                    logger.warning(
                        f"Firestore ADC unavailable ({adc_err}). Operating in resilient in-memory session mode. "
                        "To enable persistent Firestore, provide valid service account JSON."
                    )
                    return None

        _firestore_client = firestore.client()
        return _firestore_client

    except Exception as e:
        _firestore_disabled = True
        logger.warning(
            f"Firestore unavailable ({e}). Operating in resilient in-memory session mode. "
            "To enable persistent Firestore, provide valid service account JSON."
        )
        return None


def save_chat_turn(
    user_id: str,
    channel_id: str,
    role: str,
    content: str,
    metadata: Optional[Dict[str, Any]] = None
) -> bool:
    """Saves a single conversation turn for multi-turn conversational context."""
    db = get_firestore_client()
    turn_data = {
        "user_id": str(user_id),
        "channel_id": str(channel_id),
        "role": role,
        "content": content,
        "metadata": metadata or {},
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "unix_epoch": time.time()
    }

    if db:
        try:
            db.collection("users").document(str(user_id)).collection("messages").add(turn_data)
            return True
        except Exception as e:
            logger.error(f"Failed to persist chat turn to Firestore: {e}")

    # Fallback to in-memory cache
    user_key = str(user_id)
    if user_key not in _local_fallback_cache["sessions"]:
        _local_fallback_cache["sessions"][user_key] = []
    _local_fallback_cache["sessions"][user_key].append(turn_data)
    if len(_local_fallback_cache["sessions"][user_key]) > 20:
        _local_fallback_cache["sessions"][user_key].pop(0)
    return True


def get_recent_history(user_id: str, limit: int = 6) -> List[Dict[str, str]]:
    """Retrieves the recent conversation history for a user as [{'role': ..., 'content': ...}]."""
    db = get_firestore_client()
    user_key = str(user_id)

    if db:
        try:
            docs = (
                db.collection("users")
                .document(user_key)
                .collection("messages")
                .order_by("timestamp")
                .limit_to_last(limit)
                .stream()
            )
            history = []
            for d in docs:
                data = d.to_dict()
                history.append({
                    "role": data.get("role", "user"),
                    "content": data.get("content", "")
                })
            return history
        except Exception as e:
            logger.error(f"Failed to fetch user history from Firestore: {e}")

    # Local cache fallback
    local_turns = _local_fallback_cache["sessions"].get(user_key, [])[-limit:]
    return [{"role": t["role"], "content": t["content"]} for t in local_turns]


def save_draft_record(
    user_id: str,
    template_name: str,
    variables: Dict[str, Any],
    file_name: str
) -> str:
    """Saves metadata for a generated statutory legal draft."""
    db = get_firestore_client()
    draft_id = f"DRF_{int(time.time())}_{user_id[-4:]}"
    draft_data = {
        "draft_id": draft_id,
        "user_id": str(user_id),
        "template_name": template_name,
        "variables": variables,
        "file_name": file_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }

    if db:
        try:
            db.collection("drafts").document(draft_id).set(draft_data)
            return draft_id
        except Exception as e:
            logger.error(f"Failed to record draft in Firestore: {e}")

    _local_fallback_cache["drafts"][draft_id] = draft_data
    return draft_id


def save_audit_log(
    memo_ref: str,
    query: str,
    conclusion_status: str,
    summary: str,
    user_id: str
) -> bool:
    """Records an audit log entry for formal compliance memoranda."""
    db = get_firestore_client()
    entry = {
        "memo_ref": memo_ref,
        "query": query,
        "conclusion_status": conclusion_status,
        "summary": summary,
        "user_id": str(user_id),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }

    if db:
        try:
            db.collection("audit_logs").document(memo_ref.replace("/", "_")).set(entry)
            return True
        except Exception as e:
            logger.error(f"Failed to log audit entry to Firestore: {e}")

    _local_fallback_cache["audit_logs"][memo_ref] = entry
    return True
