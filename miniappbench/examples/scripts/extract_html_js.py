#!/usr/bin/env python3
"""
Extract pure HTML(+JS) pages from LLM long outputs, generating files that can be
directly rendered in browsers or eval-platform.

Design goals:
- Adapt to evaluation/visualization scenarios: models often embed <html>...</html>
  pages or ```html code blocks in long responses
- Automatically find the last HTML page from text and write it to index.html
- Output directory can be used directly with eval-platform's `runner.mjs html`

Usage examples:

  # Basic usage: extract from ai_output.txt, output to ./html_output/index.html
  python -m examples.scripts.extract_html_js -i ai_output.txt

  # Specify output directory
  python -m examples.scripts.extract_html_js -i ai_output.txt -o /path/to/output_dir

  # Specify output filename
  python -m examples.scripts.extract_html_js -i ai_output.txt -o /path/to/output_dir -n demo.html

Recommended follow-up in eval-platform:
  cd eval-platform && node runner.mjs html /path/to/output_dir
"""

import argparse
import re
import sys
from pathlib import Path


def extract_last_match(pattern: str, text: str) -> str | None:
    """
    Extract the last matching block from text using the given regex pattern.
    pattern: Regex with capture groups, e.g., (<html>...</html>)
    """
    matches = re.findall(pattern, text, re.DOTALL | re.IGNORECASE)
    if not matches:
        return None
    # When pattern has only one capture group, matches[i] is a string;
    # When multiple capture groups, matches[i] is a tuple. Handle both cases.
    last = matches[-1]
    if isinstance(last, tuple):
        return last[0]
    return last


def extract_last_html_block(text: str) -> str | None:
    """
    Priority strategy:
    1. Find the last <html ...> ... </html> block
    2. If no explicit <html> tag, look for ```html ``` code block
    3. If still not found, return None
    """
    # 1) Raw <html> block
    html_block = extract_last_match(r"(<html[^>]*>.*?</html>)", text)
    if html_block:
        return html_block.strip()

    # 2) ```html fenced code block
    fenced_html = extract_last_match(
        r"```html\s+([\s\S]*?)```",
        text,
    )
    if fenced_html:
        content = fenced_html.strip()
        # If fenced block doesn't contain <html> tag, wrap it
        if "<html" not in content.lower():
            content = f"<!DOCTYPE html>\n<html>\n<head>\n  <meta charset=\"UTF-8\" />\n  <title>LLM HTML Preview</title>\n</head>\n<body>\n{content}\n</body>\n</html>\n"
        return content

    return None


def main():
    parser = argparse.ArgumentParser(
        description="Extract the last HTML(+JS) page from LLM output, generating a pure HTML file",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic usage
  python -m examples.scripts.extract_html_js -i ai_output.txt

  # Specify output directory
  python -m examples.scripts.extract_html_js -i ai_output.txt -o ./output_dir

  # Specify output filename
  python -m examples.scripts.extract_html_js -i ai_output.txt -o ./html_output -n demo.html
        """,
    )
    parser.add_argument(
        "-i",
        "--input",
        type=Path,
        required=True,
        help="Input file path (contains LLM raw output in txt/jsonl format)",
    )
    parser.add_argument(
        "-o",
        "--output_dir",
        type=Path,
        default=None,
        help="Output directory (default: relative to project root)",
    )
    parser.add_argument(
        "-n",
        "--name",
        type=str,
        default="index.html",
        help="Output HTML filename (default: index.html)",
    )

    args = parser.parse_args()

    in_path: Path = args.input
    out_name: str = args.name

    # Resolve output directory - if not specified, use project root / web
    if args.output_dir is None:
        project_root = Path(__file__).resolve().parent.parent.parent
        out_dir = project_root / "web"
    else:
        out_dir = args.output_dir

    if not in_path.exists():
        print(f"Error: Input file does not exist: {in_path}", file=sys.stderr)
        sys.exit(1)

    try:
        text = in_path.read_text(encoding="utf-8")
    except Exception as e:
        print(f"Error: Failed to read input file: {e}", file=sys.stderr)
        sys.exit(1)

    html = extract_last_html_block(text)
    if not html:
        print("Warning: No <html> block or ```html code block found in text", file=sys.stderr)
        sys.exit(2)

    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / out_name

    try:
        out_file.write_text(html, encoding="utf-8")
    except Exception as e:
        print(f"Error: Failed to write output file: {e}", file=sys.stderr)
        sys.exit(1)

    print(f"✅ HTML file generated: {out_file}")
    print("   You can open it directly in a browser, or run in eval-platform:")
    print(f"   cd eval-platform && node runner.mjs html {out_dir}")


if __name__ == "__main__":
    main()
