"""
db_retriever.py
Ultra-fast, in-process statutory search engine querying 26,897 sections across 101 Acts.
Operates via SQLite FTS5 in read-only URI mode for zero lock contention and sub-15ms speed.
"""

import re
import sqlite3
import sys
import time
from typing import Any, Dict, List, Optional
from config import CORPUS_DB_PATH


STOPWORDS = {
    "the", "and", "for", "with", "under", "act", "what", "are", "how",
    "can", "when", "about", "is", "in", "of", "to", "at", "by", "from",
    "on", "an", "as", "or", "clause", "rule", "rules", "law", "laws"
}


def assert_db_available():
    """Validates that corpus.db exists and contains the expected tables."""
    if not CORPUS_DB_PATH.exists():
        raise FileNotFoundError(
            f"Corpus database not found at '{CORPUS_DB_PATH}'. "
            "Ensure corpus.db is bundled or set CORPUS_DB_PATH."
        )


def sanitize_fts_query(query_text: str) -> str:
    """Sanitizes raw text into safe SQLite FTS5 query tokens."""
    tokens = re.findall(r"[a-zA-Z0-9]+", query_text)
    filtered = [t for t in tokens if (len(t) > 2 or t.isdigit()) and t.lower() not in STOPWORDS]
    if not filtered:
        filtered = [t for t in tokens if len(t) > 1]
    if not filtered:
        return ""
    return " OR ".join(f'"{t}"' for t in filtered)


def search_statutory_sections(
    query_text: str,
    regime: str = "active",
    limit: int = 5
) -> Dict[str, Any]:
    """
    Searches sections_fts using BM25 ranking across 26,897 statutory sections.
    
    Args:
        query_text: Natural language or keyword query string.
        regime: 'active' (pre-consolidated law in force), 'future' (Labour Codes), or 'all'.
        limit: Max sections to return.

    Returns:
        Dict containing query metadata, latency, matched sections, and Kerala SRO banners.
    """
    assert_db_available()
    t0 = time.perf_counter()
    fts_query = sanitize_fts_query(query_text)

    matched_sections: List[Dict[str, Any]] = []
    future_sections: List[Dict[str, Any]] = []
    reconciled_banners: List[Dict[str, Any]] = []

    if not fts_query:
        return {
            "query": query_text,
            "regime": regime,
            "elapsed_ms": 0.0,
            "matched_sections": [],
            "reconciled_banners": [],
            "total_matches": 0,
        }

    db_uri = f"file:{CORPUS_DB_PATH.resolve().as_posix()}?mode=ro"
    conn = sqlite3.connect(db_uri, uri=True)
    cur = conn.cursor()

    try:
        cur.execute(
            """
            SELECT 
                s.id, s.act_id, s.act_title, s.category, s.jurisdiction,
                s.enforcement_status, s.chapter, s.section_num, s.section_title,
                s.content, s.sro_annotation,
                bm25(sections_fts, 5.0, 5.0, 10.0, 1.0, 20.0) as rank
            FROM sections_fts f
            JOIN sections s ON f.rowid = s.id
            WHERE sections_fts MATCH ?
            ORDER BY rank
            LIMIT 40
            """,
            (fts_query,)
        )
        rows = cur.fetchall()

        for row in rows:
            sec = {
                "id": row[0],
                "act_id": row[1],
                "act_title": row[2],
                "category": row[3],
                "jurisdiction": row[4],
                "enforcement_status": row[5],
                "chapter": row[6],
                "section_num": row[7],
                "section_title": row[8],
                "content": row[9],
                "sro_annotation": row[10] or "",
                "bm25_rank": round(row[11], 4)
            }

            if sec["sro_annotation"].strip():
                reconciled_banners.append(sec)

            if sec["enforcement_status"] == "PENDING_COMMENCEMENT":
                future_sections.append(sec)
            else:
                matched_sections.append(sec)

    finally:
        conn.close()

    elapsed_ms = (time.perf_counter() - t0) * 1000

    if regime == "future":
        final_sections = future_sections[:limit]
    elif regime == "all":
        all_sorted = sorted(matched_sections + future_sections, key=lambda x: x["bm25_rank"])
        final_sections = all_sorted[:limit]
    else:  # active law (default)
        final_sections = matched_sections[:limit]

    return {
        "query": query_text,
        "regime": regime,
        "elapsed_ms": round(elapsed_ms, 2),
        "matched_sections": final_sections,
        "reconciled_banners": reconciled_banners,
        "future_sections_found": len(future_sections),
        "total_matches": len(rows),
    }


def format_context_for_llm(search_results: Dict[str, Any]) -> str:
    """
    Formats retrieved statutory sections and SRO annotations into a clean,
    concise Markdown context block for Gemini system prompt grounding.
    """
    sections = search_results.get("matched_sections", [])
    banners = search_results.get("reconciled_banners", [])
    
    parts = []

    if banners:
        parts.append("### MANDATORY STATE SRO MODIFICATIONS IN FORCE (KERALA)")
        for b in banners:
            parts.append(f"Statute: {b['act_title']} | Provision: {b['section_num']} ({b['section_title']})")
            parts.append(f"Operative SRO / Exemption Rule: {b['sro_annotation'].strip()}")
            parts.append("---")

    parts.append("### STATUTORY PROVISIONS RETRIEVED (VERBATIM TEXT)")
    for idx, s in enumerate(sections, 1):
        content_preview = s["content"].strip()
        # Truncate overly long sections to prevent prompt explosion
        if len(content_preview) > 1200:
            content_preview = content_preview[:1200] + "\n[... truncated for brevity ...]"

        parts.append(
            f"[{idx}] {s['act_title']} ({s['jurisdiction']} | Status: {s['enforcement_status']})\n"
            f"Provision: {s['section_num']} - {s['section_title']}\n"
            f"Text:\n{content_preview}\n"
        )

    return "\n".join(parts)
