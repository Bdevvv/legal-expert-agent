#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pypdf>=3.0.0",
#     "pypdfium2>=4.0.0",
#     "pytesseract>=0.3.10",
# ]
# ///
"""
scripts/build_corpus.py
Builds the unified verbatim legal corpus:
1. Extracts text from downloads/ (pypdf for digital, pypdfium2+tesseract for scans).
2. Parses text into structured Chapters and Sections.
3. Annotates operative SROs from amendments_ledger.json directly into affected sections.
4. Emits clean, structured Markdown files to corpus_markdown/.
5. Indexes all sections into corpus.db (SQLite FTS5) for sub-5ms BM25 full-text search.
"""

import argparse
import json
import os
import re
import sqlite3
import sys
import time
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent.parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
CORPUS_MD_DIR = BASE_DIR / "corpus_markdown"
DB_FILE = BASE_DIR / "corpus.db"
REGISTRY_FILE = BASE_DIR / "registry.json"
LEDGER_FILE = BASE_DIR / "amendments_ledger.json"
TEXT_CACHE_DIR = BASE_DIR / ".text_cache"
TEXT_CACHE_DIR.mkdir(exist_ok=True)

try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import pypdfium2 as pdfium
    import pytesseract
except ImportError:
    pdfium = None
    pytesseract = None


def load_registry():
    if REGISTRY_FILE.exists():
        with open(REGISTRY_FILE, "r") as f:
            return json.load(f)
    return []


def load_ledger():
    if LEDGER_FILE.exists():
        with open(LEDGER_FILE, "r") as f:
            return json.load(f)
    return []


def extract_pdf_text(pdf_path, act_id=None, max_scan_pages=60):
    if act_id:
        cache_file = TEXT_CACHE_DIR / f"{act_id}.txt"
        if cache_file.exists():
            try:
                cached = cache_file.read_text(encoding="utf-8")
                if len(cached.strip()) >= 50:
                    return cached
            except Exception:
                pass

    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        return ""

    raw_text = ""
    # Try pypdf digital extraction first
    if pypdf:
        try:
            reader = pypdf.PdfReader(str(pdf_path))
            pages = reader.pages
            sample_text = "".join([pages[i].extract_text() or "" for i in range(min(3, len(pages)))])
            if len(sample_text.strip()) >= 100:
                full_pages = [p.extract_text() or "" for p in pages]
                raw_text = "\n\n".join(full_pages)
        except Exception:
            pass

    # Fallback to local OCR via pypdfium2 + tesseract
    if not raw_text and pdfium and pytesseract:
        try:
            doc = pdfium.PdfDocument(str(pdf_path))
            num_pages = min(len(doc), max_scan_pages)
            ocr_pages = []
            for i in range(num_pages):
                img = doc[i].render(scale=2).to_pil()
                t = pytesseract.image_to_string(img)
                ocr_pages.append(t)
            raw_text = "\n\n".join(ocr_pages)
        except Exception as e:
            print(f"  [OCR-ERR] {pdf_path.name}: {e}", file=sys.stderr)

    if act_id and raw_text and len(raw_text.strip()) >= 50:
        try:
            (TEXT_CACHE_DIR / f"{act_id}.txt").write_text(raw_text, encoding="utf-8")
        except Exception:
            pass

    return raw_text


def clean_legal_text(raw_text):
    lines = raw_text.splitlines()
    cleaned = []
    for line in lines:
        line_s = line.strip()
        if re.search(r"THE GAZETTE OF INDIA\s*:?\s*EXTRAORDINARY", line_s, re.I):
            continue
        if re.search(r"KERALA GAZETTE\s*:?\s*EXTRAORDINARY", line_s, re.I):
            continue
        if re.search(r"PUBLISHED BY AUTHORITY", line_s, re.I):
            continue
        cleaned.append(line)
    return "\n".join(cleaned)


def parse_sections(raw_text, act_metadata, ledger):
    text = clean_legal_text(raw_text)
    act_id = act_metadata.get("act_id", "")
    act_title = act_metadata.get("title", "")
    jurisdiction = act_metadata.get("jurisdiction", "Central")
    status = act_metadata.get("enforcement_status", "ACTIVE")
    category = act_metadata.get("category", "general")

    # Match relevant SROs from ledger
    act_sros = []
    clean_title = re.sub(r"[,\.\'\"]", "", act_title).lower()
    for entry in ledger:
        p_id = entry.get("parent_act_id", "")
        if p_id and p_id == act_id:
            act_sros.append(entry)
            continue
        p_name = re.sub(r"[,\.\'\"]", "", entry.get("parent_act_name", "")).lower()
        if p_name and (p_name in clean_title or clean_title in p_name):
            act_sros.append(entry)

    sections = []
    current_chapter = "General Provisions"

    # Multi-pattern regex covering state statutes and central gazettes:
    # 1. '20. Prohibition of employment...'
    # 2. '1. (1) This Act may be called...'
    # 3. 'Section 14. Overtime wages...'
    pattern = re.compile(
        r"(?:\n|^)\s*(?:(?:Section|SEC\.|S\.)\s+)?(\d+[A-Za-z]?)\.\s*(?:(?:\(([0-9a-z]+)\))|([A-Z][^\n]{2,100}))",
        re.MULTILINE
    )

    matches = list(pattern.finditer(text))
    if matches:
        for idx, m in enumerate(matches):
            sec_num = m.group(1).strip()
            
            # Determine title: if named title matched, use it; otherwise extract first line
            named_title = m.group(3)
            if named_title:
                sec_title = named_title.strip(".: \t\r\n—–-")
            else:
                sec_title = f"Provisions regarding Section {sec_num}"

            # Content goes until next section start
            start_pos = m.start()
            end_pos = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
            sec_content = text[start_pos:end_pos].strip()

            # Find matching SRO annotations
            sro_notes = []
            for sro in act_sros:
                affected = sro.get("sections_affected") or []
                for aff in affected:
                    sec_in_aff = re.findall(r"(?:Section|Sec\.|S\.)\s*(\d+[A-Za-z]?)", aff, re.I)
                    if not sec_in_aff and not re.search(r"\bRule\b", aff, re.I):
                        sec_in_aff = re.findall(r"\b\d+[A-Za-z]?\b", aff)
                    if sec_num in sec_in_aff:
                        sro_notes.append(
                            f"**Amended by {sro.get('notification_ref')}** (Effective: {sro.get('effective_date')}): {sro.get('summary')}"
                        )

            sro_annotation_str = "\n".join(sro_notes) if sro_notes else ""

            # Check for chapter title in preceding text
            chap_match = re.search(r"CHAPTER\s+[IVXLCDM0-9]+[^\n]*", sec_content[:200], re.I)
            if chap_match:
                current_chapter = chap_match.group(0).strip()

            sections.append({
                "act_id": act_id,
                "act_title": act_title,
                "category": category,
                "jurisdiction": jurisdiction,
                "enforcement_status": status,
                "chapter": current_chapter,
                "section_num": f"Section {sec_num}",
                "section_title": sec_title,
                "content": sec_content,
                "sro_annotation": sro_annotation_str,
            })
    else:
        # Fallback if no numbered sections found
        sections.append({
            "act_id": act_id,
            "act_title": act_title,
            "category": category,
            "jurisdiction": jurisdiction,
            "enforcement_status": status,
            "chapter": "General Provisions",
            "section_num": "Statute Overview",
            "section_title": act_title,
            "content": text[:15000],
            "sro_annotation": "",
        })

    return sections


def init_database(db_path):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    cur.execute("PRAGMA journal_mode = WAL;")
    cur.execute("DROP TABLE IF EXISTS sections_fts;")
    cur.execute("DROP TABLE IF EXISTS sections;")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS sections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        act_id TEXT,
        act_title TEXT,
        category TEXT,
        jurisdiction TEXT,
        enforcement_status TEXT,
        chapter TEXT,
        section_num TEXT,
        section_title TEXT,
        content TEXT,
        sro_annotation TEXT
    );
    """)
    cur.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS sections_fts USING fts5(
        act_title,
        section_num,
        section_title,
        content,
        sro_annotation,
        content='sections',
        content_rowid='id'
    );
    """)
    cur.execute("""
    CREATE TRIGGER IF NOT EXISTS sections_ai AFTER INSERT ON sections BEGIN
        INSERT INTO sections_fts(rowid, act_title, section_num, section_title, content, sro_annotation)
        VALUES (new.id, new.act_title, new.section_num, new.section_title, new.content, new.sro_annotation);
    END;
    """)
    conn.commit()
    return conn


def write_markdown_act(act_metadata, sections, out_dir):
    category = act_metadata.get("category", "general")
    cat_dir = out_dir / category
    cat_dir.mkdir(parents=True, exist_ok=True)

    filename = Path(act_metadata.get("filename", "statute.pdf")).stem + ".md"
    out_file = cat_dir / filename

    lines = []
    lines.append(f"# {act_metadata.get('title', 'Statute')}")
    lines.append(f"\n- **Act ID**: `{act_metadata.get('act_id')}`")
    lines.append(f"- **Jurisdiction**: {act_metadata.get('jurisdiction')}")
    lines.append(f"- **Enforcement Status**: `{act_metadata.get('enforcement_status')}`")
    lines.append(f"- **Category**: {category}")
    lines.append("\n---\n")

    current_chap = None
    for sec in sections:
        chap = sec.get("chapter")
        if chap and chap != current_chap:
            current_chap = chap
            lines.append(f"\n## {chap}\n")

        sec_num = sec.get("section_num", "")
        sec_title = sec.get("section_title", "")
        lines.append(f"\n### {sec_num}: {sec_title}\n")

        sro_ann = sec.get("sro_annotation")
        if sro_ann:
            lines.append(f"> [!IMPORTANT]\n> {sro_ann}\n")

        content = sec.get("content", "").strip()
        if content:
            lines.append(content + "\n")

    with open(out_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    return out_file


def process_corpus(limit=None, category=None):
    registry = load_registry()
    ledger = load_ledger()

    if DB_FILE.exists():
        DB_FILE.unlink()

    conn = init_database(DB_FILE)
    cur = conn.cursor()

    items = registry
    if category:
        items = [x for x in items if x.get("category") == category]
    if limit:
        items = items[:limit]

    print(f"\n[CORPUS BUILD] Processing {len(items)} statutory acts...")
    t0 = time.time()
    total_sections = 0
    total_md_files = 0

    for idx, act in enumerate(items, 1):
        rel_path = act.get("path")
        pdf_path = BASE_DIR / rel_path
        act_title = act.get("title")

        print(f"[{idx}/{len(items)}] {act_title} ({act.get('category')})...", end="", flush=True)

        if not pdf_path.exists():
            print(" [SKIPPED - File not found]")
            continue

        raw_text = extract_pdf_text(pdf_path, act_id=act.get("act_id"))
        if not raw_text.strip():
            print(" [EMPTY / UNREADABLE]")
            continue

        sections = parse_sections(raw_text, act, ledger)

        for s in sections:
            cur.execute("""
            INSERT INTO sections(act_id, act_title, category, jurisdiction, enforcement_status, chapter, section_num, section_title, content, sro_annotation)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                s["act_id"], s["act_title"], s["category"], s["jurisdiction"], s["enforcement_status"],
                s["chapter"], s["section_num"], s["section_title"], s["content"], s["sro_annotation"]
            ))

        write_markdown_act(act, sections, CORPUS_MD_DIR)

        total_sections += len(sections)
        total_md_files += 1
        print(f" [OK: {len(sections)} sections, {len(raw_text)} chars]")

    conn.commit()
    conn.close()

    elapsed = time.time() - t0
    print("\n" + "=" * 70)
    print("   LEGAL CORPUS BUILD COMPLETE")
    print(f"   Indexed Acts         : {total_md_files}")
    print(f"   Indexed Sections     : {total_sections}")
    print(f"   Markdown Directory   : {CORPUS_MD_DIR}")
    print(f"   SQLite FTS5 Database : {DB_FILE} ({DB_FILE.stat().st_size / 1024 / 1024:.2f} MB)")
    print(f"   Elapsed Time         : {elapsed:.2f}s")
    print("=" * 70)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build verbatim Markdown & SQLite FTS5 legal corpus")
    parser.add_argument("--limit", type=int, help="Limit number of acts to process")
    parser.add_argument("--category", type=str, help="Filter by category")
    args = parser.parse_args()

    process_corpus(limit=args.limit, category=args.category)
