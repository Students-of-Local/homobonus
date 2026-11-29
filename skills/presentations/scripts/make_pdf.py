#!/usr/bin/env python3
"""Render an HTML business deck to a 16:9 PDF using Playwright or Chromium.

Usage:
  python3 skills/presentations/scripts/make_pdf.py deck.html deck.pdf
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path


def render_with_playwright(html_path: Path, pdf_path: Path, width: str, height: str) -> bool:
    try:
        from playwright.sync_api import sync_playwright  # type: ignore
    except ImportError:
        return False

    uri = html_path.resolve().as_uri()
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            try:
                page = browser.new_page(
                    viewport={"width": 1280, "height": 720},
                    java_script_enabled=False,
                )
                page.route(
                    "**/*",
                    lambda route: route.continue_()
                    if route.request.url.startswith("file://")
                    else route.abort(),
                )
                page.goto(uri, wait_until="networkidle", timeout=60000)
                page.pdf(
                    path=str(pdf_path),
                    width=width,
                    height=height,
                    print_background=True,
                    margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
                    prefer_css_page_size=True,
                )
            finally:
                browser.close()
    except Exception as exc:
        print(f"note: Playwright PDF render failed ({exc}); falling back to Chromium CLI", file=sys.stderr)
        return False
    return True


def render_with_chromium_cli(html_path: Path, pdf_path: Path) -> bool:
    candidates = ("chromium", "chromium-browser", "google-chrome", "google-chrome-stable")
    binary = None
    for name in candidates:
        found = shutil.which(name)
        if found:
            binary = found
            break
    if not binary:
        return False

    cmd = [
        binary,
        "--headless=new",
        "--disable-gpu",
        "--blink-settings=scriptEnabled=false",
        "--host-resolver-rules=MAP * ~NOTFOUND",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        html_path.resolve().as_uri(),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("Chromium PDF export timed out after 60s") from exc
    if proc.returncode != 0:
        raise RuntimeError(f"Chromium PDF export failed (exit {proc.returncode}): {proc.stderr.strip()}")
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export a 16:9 HTML slide deck to PDF.")
    parser.add_argument("html_file", type=Path, help="Input HTML deck path")
    parser.add_argument("pdf_file", type=Path, help="Output PDF path")
    parser.add_argument("--width", default="1280px", help="PDF page width (default: 1280px)")
    parser.add_argument("--height", default="720px", help="PDF page height (default: 720px)")
    args = parser.parse_args(argv)

    html_path: Path = args.html_file
    pdf_path: Path = args.pdf_file

    if not html_path.is_file():
        print(f"error: HTML file not found: {html_path}", file=sys.stderr)
        return 2

    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        if render_with_playwright(html_path, pdf_path, args.width, args.height):
            print(f"PDF written via Playwright: {pdf_path}")
            return 0
        if render_with_chromium_cli(html_path, pdf_path):
            print(f"PDF written via Chromium CLI: {pdf_path}")
            return 0
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    print(
        "error: neither Python Playwright nor a Chromium/Chrome binary was found.\n"
        "Install Playwright (`pip install playwright && playwright install chromium`) "
        "or print the HTML file directly from a browser using Background Graphics enabled.",
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
