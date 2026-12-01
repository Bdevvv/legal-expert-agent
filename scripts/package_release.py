#!/usr/bin/env python3
"""
package_release.py - Zero-Dependency Packager for Indian Legal Expert Agent
Creates a distributable archive `dist/indian-legal-agent-v1.0.0.tar.gz` and `SHA256SUMS.txt`.

In accordance with EGM & Ponytail architectural review:
- Excludes 501 MB raw PDFs (downloads/) and build cache (.text_cache/)
- Includes pre-indexed corpus.db (39MB) and corpus_markdown/ (20MB)
- Compresses down to ~18-20 MB for rapid distribution across machines
"""

import os
import sys
import tarfile
import hashlib
from pathlib import Path

VERSION = "1.0.0"
PACKAGE_NAME = f"indian-legal-agent-v{VERSION}"

INCLUDED_PATHS = [
    "corpus.db",
    "corpus_markdown",
    "templates",
    "rules",
    "plugin.json",
    "AGENTS.md",
    "skills",
    "legal_query.py",
    "drafting_engine.py",
    "statutory_watcher.py",
    "amendments_digest.py",
    "install.py",
    "install.sh",
    "install.ps1",
    "registry.json",
    "amendments_ledger.json",
    "AMENDMENTS_DIGEST.md",
    "LEGAL_OKF.md",
    "India's Four Labour Codes Guide.md",
    ".gitignore",
]

def sha256_file(filepath: Path) -> str:
    h = hashlib.sha256()
    with open(filepath, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def package():
    root_dir = Path(__file__).resolve().parent.parent
    dist_dir = root_dir / "dist"
    dist_dir.mkdir(parents=True, exist_ok=True)

    tar_filename = f"{PACKAGE_NAME}.tar.gz"
    tar_path = dist_dir / tar_filename

    print(f"Packaging {PACKAGE_NAME} into {tar_path}...")

    total_uncompressed_bytes = 0
    file_count = 0

    with tarfile.open(tar_path, "w:gz") as tar:
        for item in INCLUDED_PATHS:
            item_path = root_dir / item
            if not item_path.exists():
                print(f"Warning: {item} does not exist, skipping.")
                continue

            if item_path.is_file():
                arcname = f"{PACKAGE_NAME}/{item}"
                tar.add(item_path, arcname=arcname)
                size = item_path.stat().st_size
                total_uncompressed_bytes += size
                file_count += 1
            elif item_path.is_dir():
                for root, dirs, files in os.walk(item_path):
                    # Filter out cache dirs
                    dirs[:] = [d for d in dirs if d not in ("__pycache__", ".git", ".DS_Store")]
                    for file in files:
                        if file.endswith((".pyc", ".pyo", ".DS_Store", ".tmp")):
                            continue
                        full_file = Path(root) / file
                        rel_path = full_file.relative_to(root_dir)
                        arcname = f"{PACKAGE_NAME}/{rel_path}"
                        tar.add(full_file, arcname=arcname)
                        total_uncompressed_bytes += full_file.stat().st_size
                        file_count += 1

    compressed_size = tar_path.stat().st_size
    checksum = sha256_file(tar_path)

    # Write SHA256 checksum
    checksums_file = dist_dir / "SHA256SUMS.txt"
    with open(checksums_file, "w", encoding="utf-8") as f:
        f.write(f"{checksum}  {tar_filename}\n")

    print("\n" + "=" * 50)
    print("Release Package Created Successfully!")
    print("=" * 50)
    print(f"Package:            {tar_path.name}")
    print(f"Location:           {tar_path}")
    print(f"Files included:     {file_count}")
    print(f"Uncompressed size:  {total_uncompressed_bytes / (1024*1024):.2f} MB")
    print(f"Compressed size:    {compressed_size / (1024*1024):.2f} MB")
    print(f"SHA-256:            {checksum}")
    print("\nInstallation on any target machine:")
    print(f"  tar -xzf {tar_filename}")
    print(f"  cd {PACKAGE_NAME}")
    print(f"  python3 install.py")
    print("=" * 50 + "\n")

if __name__ == "__main__":
    package()
