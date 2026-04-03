#!/usr/bin/env python3
import re
import sys
from pathlib import Path

SRC_DIR = Path("srt")
OUT_DIR = Path("txt")


def srt_to_text(srt_content: str) -> str:
    """
    Convert SRT subtitle content to plain text by:
    - removing numbering
    - removing timestamps
    - collapsing multiple newlines
    """
    # Remove index lines (e.g., "12")
    no_index = re.sub(r'^\d+\s*$', '', srt_content, flags=re.MULTILINE)

    # Remove timestamps
    no_timestamps = re.sub(
        r'\d{2}:\d{2}:\d{2},\d{3} --> \d{2}:\d{2}:\d{2},\d{3}',
        '',
        no_index
    )

    # Remove leftover blank lines
    cleaned = re.sub(r'\n\s*\n', '\n', no_timestamps)

    return cleaned.strip()


def process_all_srts():
    if not SRC_DIR.exists():
        print(f"ERROR: Source directory '{SRC_DIR}' does not exist.", file=sys.stderr)
        sys.exit(1)

    OUT_DIR.mkdir(exist_ok=True)

    srt_files = sorted(SRC_DIR.glob("*.srt"))
    if not srt_files:
        print(f"No .srt files found in '{SRC_DIR}'.")
        return

    errors = []
    for srt_path in srt_files:
        try:
            text = srt_to_text(srt_path.read_text(encoding="utf-8", errors="ignore"))

            out_path = OUT_DIR / (srt_path.stem + ".txt")
            out_path.write_text(text, encoding="utf-8")

            print(f"Converted: {srt_path.name} → {out_path.name}")
        except Exception as e:
            print(f"ERROR converting {srt_path.name}: {e}", file=sys.stderr)
            errors.append(srt_path.name)

    if errors:
        print(
            f"\nFailed to convert {len(errors)} file(s): {', '.join(errors)}",
            file=sys.stderr,
        )
        sys.exit(1)


if __name__ == "__main__":
    process_all_srts()
    print("Done.")

