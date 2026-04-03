#!/usr/bin/env python3
import os
import sys
from pathlib import Path
import time

from openai import OpenAI
from openai import (
    APIConnectionError,
    APIError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    RateLimitError,
)

# ---------- CONFIG ----------
TXT_DIR = Path("txt")
OUT_DIR = Path("summary")
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
MAX_RETRIES = int(os.environ.get("OPENAI_MAX_RETRIES", "5"))
# ----------------------------

def get_client():
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        print(
            "ERROR: OPENAI_API_KEY environment variable is not set.\n"
            "  export OPENAI_API_KEY='sk-...'",
            file=sys.stderr,
        )
        sys.exit(1)
    return OpenAI()

def summarize_text(client, text, filename_for_context):
    """
    Call OpenAI to summarize a transcript.
    Retries on transient errors (rate-limit, connection, timeout, server errors).
    Fails immediately on non-retryable errors (auth, bad request).
    """
    prompt = f"""
You are summarizing a transcript from an audio or video talk.

Filename (for context only): {filename_for_context}

Please produce a detailed, structured summary with:
- A 2–3 sentence high-level overview
- An introduction of the speaker, their background, credentials, and current affiliations (university, research group, company, etc)
- A bullet-point list of the main sections or topics, in order

Then, for every item in the list of main sections or topics, generate a summary containing key takeaways, actionable points, Include definitions, examples, and explanations as necessary.  Cap each section summary to 5 sentences.

Write clearly in plain English.
"""

    messages = [
        {"role": "system", "content": "You are an expert note-taker and summarizer."},
        {"role": "user", "content": prompt},
        {"role": "user", "content": text},
    ]

    last_exception = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            resp = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                temperature=0.2,
            )
            content = resp.choices[0].message.content
            if content is None:
                raise RuntimeError("Model returned an empty response (content is None).")
            return content.strip()
        except (AuthenticationError, BadRequestError):
            # Non-retryable — re-raise immediately
            raise
        except (RateLimitError, APIConnectionError, APITimeoutError, APIError) as e:
            last_exception = e
            wait = 5 * attempt
            print(f"  Transient error on attempt {attempt}/{MAX_RETRIES}: {e}")
            print(f"  Retrying in {wait}s...")
            time.sleep(wait)

    raise RuntimeError(
        f"Failed to summarize after {MAX_RETRIES} retries. Last error: {last_exception}"
    )

def main():
    if not TXT_DIR.exists():
        print(f"ERROR: Input directory '{TXT_DIR}' does not exist.", file=sys.stderr)
        sys.exit(1)

    OUT_DIR.mkdir(exist_ok=True)

    client = get_client()

    txt_files = sorted(TXT_DIR.glob("*.txt"))
    if not txt_files:
        print(f"No .txt files found in '{TXT_DIR}'.")
        return

    errors = []

    for txt_path in txt_files:
        out_path = OUT_DIR / (txt_path.stem + ".summary.md")

        # Skip if already summarized
        if out_path.exists():
            print(f"Skipping existing summary: {out_path.name}")
            continue

        print(f"Summarizing: {txt_path.name} → {out_path.name}")

        text = txt_path.read_text(encoding="utf-8", errors="ignore")

        # Quick sanity guard against empty or tiny files
        if len(text.strip()) < 50:
            print("  File too short or empty, writing placeholder.")
            out_path.write_text("Transcript too short or empty to summarize.", encoding="utf-8")
            continue

        try:
            summary = summarize_text(client, text, txt_path.name)
            out_path.write_text(summary, encoding="utf-8")
            print(f"  Saved: {out_path.name}")
        except (AuthenticationError, BadRequestError) as e:
            # Fatal errors — stop processing entirely
            print(f"FATAL: {e}", file=sys.stderr)
            sys.exit(1)
        except Exception as e:
            print(f"  ERROR summarizing {txt_path.name}: {e}", file=sys.stderr)
            errors.append(txt_path.name)

    if errors:
        print(
            f"\nFailed to summarize {len(errors)} file(s): {', '.join(errors)}",
            file=sys.stderr,
        )
        sys.exit(1)

    print("Done summarizing all transcripts.")

if __name__ == "__main__":
    main()
