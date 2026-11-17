#!/usr/bin/env python3
"""
Validates downloaded PDF manuals in an equipment attachment directory.
Removes fake HTML/404 files masquerading as PDFs and prints a JSON summary
of verified files so any agent harness can safely link them in Obsidian.
"""

import json
import sys
from pathlib import Path


def is_valid_pdf(file_path: Path) -> bool:
    try:
        with open(file_path, "rb") as f:
            header = f.read(5)
        return header == b"%PDF-"
    except OSError:
        return False


def main() -> None:
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: verify_and_stage.py <attachment_dir>"}))
        sys.exit(1)

    target_dir = Path(sys.argv[1]).expanduser().resolve()
    if not target_dir.exists() or not target_dir.is_dir():
        print(json.dumps({"error": f"Directory not found: {target_dir}"}))
        sys.exit(1)

    verified_files = []
    removed_invalid_pdfs = []

    for item in sorted(target_dir.iterdir()):
        if not item.is_file():
            continue
        if item.suffix.lower() == ".pdf":
            if is_valid_pdf(item):
                verified_files.append({
                    "name": item.name,
                    "size_kb": round(item.stat().st_size / 1024, 1),
                    "type": "pdf"
                })
            else:
                item.unlink()
                removed_invalid_pdfs.append(item.name)
        else:
            verified_files.append({
                "name": item.name,
                "size_kb": round(item.stat().st_size / 1024, 1),
                "type": item.suffix.lstrip(".").lower() or "binary"
            })

    print(json.dumps({
        "directory": str(target_dir),
        "verified_files": verified_files,
        "removed_invalid_pdfs": removed_invalid_pdfs
    }, indent=2))


if __name__ == "__main__":
    main()
