#!/usr/bin/env python3
"""
Convert a URL to an Obsidian-compatible Markdown file using Playwright + Chrome CDP.

Connects to an existing Chrome instance running in debug mode on port 9222.
Uses Playwright's connect_over_cdp() to drive the browser — handles JS-rendered
pages that requests+BeautifulSoup cannot.

Usage:
    python3.11 convert.py --url https://example.com --outdir /path/to/vault/notes/
    python3.11 convert.py --url https://example.com --outdir /path/to/vault/ \
        --tags "imported,reference"
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

try:
    from playwright.async_api import async_playwright
except ImportError:
    print(
        json.dumps(
            {
                "error": "playwright not installed. Run: pip install playwright && playwright install chromium",
                "type": "ImportError",
            }
        ),
        file=sys.stderr,
    )
    sys.exit(1)

try:
    from markdownify import markdownify as md_convert
except ImportError:
    print(
        json.dumps(
            {
                "error": "markdownify not installed. Run: pip install markdownify",
                "type": "ImportError",
            }
        ),
        file=sys.stderr,
    )
    sys.exit(1)


# ---------- config ----------

CDP_URL = "http://localhost:9222"
DEFAULT_TIMEOUT = 30_000  # ms
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/147.0.0.0 Safari/537.36"
)


# ---------- helpers ----------


def sanitize_filename(name: str) -> str:
    """Sanitize a string for use as a filename (no extension)."""
    name = re.sub(r'[\\/:*?"<>|#\[\]\(\)]', "-", name)
    name = re.sub(r"\s+", "-", name)
    name = re.sub(r"-{2,}", "-", name)
    name = name.strip("-").strip()[:120]
    return name if name else "untitled"


def is_youtube_url(url: str) -> bool:
    parsed = urlparse(url)
    return parsed.netloc in (
        "www.youtube.com",
        "youtube.com",
        "youtu.be",
        "m.youtube.com",
    )


async def fetch_youtube_transcript(url: str) -> str | None:
    """Try to get a YouTube transcript using subprocess calls."""
    import subprocess

    # Try yt-dlp
    try:
        result = subprocess.run(
            [
                "yt-dlp",
                "--write-auto-sub",
                "--sub-lang",
                "en",
                "--skip-download",
                "--print",
                "requested_subtitles",
                url,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        if result.returncode == 0 and result.stdout.strip():
            result2 = subprocess.run(
                [
                    "yt-dlp",
                    "--write-auto-sub",
                    "--sub-lang",
                    "en",
                    "--skip-download",
                    "--convert-subs",
                    "srt",
                    "--output",
                    "/tmp/yt_sub_%(id)s",
                    url,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )
            import glob

            sub_files = glob.glob("/tmp/yt_sub_*.en.srt")
            if sub_files:
                with open(sub_files[0], "r", encoding="utf-8") as f:
                    srt_text = f.read()
                os.remove(sub_files[0])
                lines = []
                for line in srt_text.split("\n"):
                    line = line.strip()
                    if line and not line.isdigit() and "-->" not in line:
                        lines.append(line)
                return "\n".join(lines)
    except Exception:
        pass

    # Try youtube_transcript_api
    try:
        from youtube_transcript_api import YouTubeTranscriptApi

        video_id = None
        parsed = urlparse(url)
        if parsed.netloc in ("www.youtube.com", "youtube.com", "m.youtube.com"):
            from urllib.parse import parse_qs

            qs = parse_qs(parsed.query)
            video_id = qs.get("v", [None])[0]
        elif parsed.netloc == "youtu.be":
            video_id = parsed.path.lstrip("/")

        if video_id:
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
            return "\n".join(entry["text"] for entry in transcript)
    except Exception:
        pass

    return None


async def extract_title_from_page(page) -> str:
    """Extract title using Playwright's page context (handles JS-rendered)."""
    # og:title
    try:
        og = await page.locator('meta[property="og:title"]').get_attribute(
            "content", timeout=2000
        )
        if og and og.strip():
            return og.strip()[:200]
    except Exception:
        pass

    # Page title via evaluate
    try:
        title = await page.evaluate("document.title")
        if title:
            title = title.strip()
            title = re.sub(r"\s*\|\s*.*$", "", title)
            title = re.sub(r"\s*[-–—]\s*.*$", "", title)
            title = re.sub(r"\s+", " ", title).strip()[:200]
            if title:
                return title
    except Exception:
        pass

    # h1
    try:
        h1 = await page.locator("h1").first.text_content(timeout=2000)
        if h1 and h1.strip():
            return h1.strip()[:200]
    except Exception:
        pass

    # Fallback
    parsed = urlparse(page.url)
    return f"{parsed.netloc}{parsed.path.rstrip('/')}"


async def extract_main_html(page) -> str:
    """Extract the most relevant content block's HTML from the page."""
    selectors = [
        "main",
        "article",
        '[role="main"]',
        ".post-content",
        ".article-content",
        ".entry-content",
        ".content-body",
        "#content",
        ".markdown-body",
        ".prose",
    ]

    for sel in selectors:
        try:
            el = page.locator(sel).first
            if await el.count() > 0:
                html = await el.inner_html()
                if html and len(html) > 200:
                    return html
        except Exception:
            continue

    # Fallback: body inner HTML
    try:
        return await page.locator("body").inner_html()
    except Exception:
        return await page.content()


# ---------- main ----------


async def convert_url(
    url: str,
    outdir: Path,
    tags: str = "",
    no_frontmatter: bool = False,
    title_override: str | None = None,
    filename_override: str | None = None,
    wait_seconds: int = 3,
) -> dict:
    """Convert a single URL using Playwright + Chrome CDP."""

    async with async_playwright() as p:
        # Connect to existing Chrome on debug port 9222
        try:
            browser = await p.chromium.connect_over_cdp(CDP_URL, timeout=10_000)
        except Exception as e:
            return {
                "success": False,
                "error": f"Cannot connect to Chrome on {CDP_URL}. "
                f"Is it running with --remote-debugging-port=9222? Error: {e}",
                "type": "CDPConnectionError",
            }

        # Use the first existing context, or create a new one
        contexts = browser.contexts
        if contexts:
            context = contexts[0]
        else:
            context = await browser.new_context(
                user_agent=USER_AGENT,
                viewport={"width": 1440, "height": 900},
            )

        page = await context.new_page()

        try:
            # Navigate
            await page.goto(url, wait_until="domcontentloaded", timeout=DEFAULT_TIMEOUT)

            # Wait a bit for dynamic content
            await asyncio.sleep(min(wait_seconds, 10))

            # Scroll to load lazy content
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.5)
            await page.evaluate("window.scrollTo(0, 0)")

            # Determine title
            title = title_override
            if not title:
                title = await extract_title_from_page(page)

            # YouTube handling
            yt_transcript = None
            if is_youtube_url(url):
                yt_transcript = await fetch_youtube_transcript(url)

            # Build markdown
            markdown_body = ""

            if yt_transcript:
                markdown_body = f"# {title}\n\n"
                markdown_body += f"**Source:** [{url}]({url})\n\n"
                markdown_body += "## Transcript\n\n"
                markdown_body += yt_transcript.strip() + "\n"
            else:
                # Extract HTML content
                html_content = await extract_main_html(page)

                # Convert to Markdown
                md_raw = md_convert(
                    html_content,
                    heading_style="ATX",
                    bullets="-",
                    strip=["img", "script", "style"],
                ).lstrip("\n")

                # Add title
                if not md_raw.startswith("# "):
                    markdown_body = f"# {title}\n\n{md_raw}"
                else:
                    markdown_body = md_raw

                # Insert source link after title
                source_line = f"> **Source:** [{url}]({url})\n"
                lines = markdown_body.split("\n")
                insert_at = 2
                while insert_at < len(lines) and lines[insert_at].strip() == "":
                    insert_at += 1
                lines.insert(insert_at, source_line)
                markdown_body = "\n".join(lines)

            # Build frontmatter
            if not no_frontmatter:
                now = datetime.now(timezone.utc)
                date_str = now.strftime("%Y-%m-%d")
                datetime_str = now.strftime("%Y-%m-%dT%H:%M:%S%z")

                fm = ["---"]
                fm.append(f'title: "{title}"')
                fm.append(f"source: {url}")
                fm.append(f"date: {date_str}")
                fm.append(f"created: {datetime_str}")
                fm.append("converter: markitdown-playwright")

                if tags:
                    tag_list = [t.strip() for t in tags.split(",") if t.strip()]
                    fm.append(f'tags: [{", ".join(tag_list)}]')

                parsed = urlparse(url)
                if parsed.netloc:
                    fm.append(f"domain: {parsed.netloc}")

                fm.append("type: youtube-transcript" if yt_transcript else "type: web-clip")
                fm.append("---")
                markdown_body = "\n".join(fm) + "\n\n" + markdown_body

            # Determine filename
            filename = (
                sanitize_filename(filename_override)
                if filename_override
                else sanitize_filename(title)
            )

            # Write output
            output_path = outdir / f"{filename}.md"
            counter = 1
            while output_path.exists():
                output_path = outdir / f"{filename}-{counter}.md"
                counter += 1

            output_path.write_text(markdown_body, encoding="utf-8")

            return {
                "success": True,
                "output": str(output_path),
                "title": title,
                "url": url,
            }

        except Exception as e:
            return {
                "success": False,
                "error": str(e),
                "type": type(e).__name__,
            }
        finally:
            await page.close()


def main():
    parser = argparse.ArgumentParser(
        description="Convert a URL to an Obsidian-compatible Markdown file via Playwright + Chrome CDP"
    )
    parser.add_argument("--url", required=True, help="URL to convert")
    parser.add_argument("--outdir", required=True, help="Output directory for the .md file")
    parser.add_argument("--tags", default="", help="Comma-separated tags for frontmatter")
    parser.add_argument("--no-frontmatter", action="store_true", help="Skip YAML frontmatter")
    parser.add_argument("--title", help="Override page title")
    parser.add_argument("--filename", help="Override output filename (without .md)")
    parser.add_argument(
        "--wait",
        type=int,
        default=3,
        help="Seconds to wait after page load for dynamic content (default: 3)",
    )
    args = parser.parse_args()

    start_time = time.time()

    # Validate URL
    if not args.url.startswith(("http://", "https://")):
        print(
            json.dumps({"error": "URL must start with http:// or https://", "type": "ValueError"}),
            file=sys.stderr,
        )
        sys.exit(1)

    # Validate / create output directory
    outdir = Path(args.outdir).expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    # Run async conversion
    result = asyncio.run(
        convert_url(
            url=args.url,
            outdir=outdir,
            tags=args.tags,
            no_frontmatter=args.no_frontmatter,
            title_override=args.title,
            filename_override=args.filename,
            wait_seconds=args.wait,
        )
    )

    elapsed_ms = int((time.time() - start_time) * 1000)
    result["processing_time_ms"] = elapsed_ms

    if result.get("success"):
        print(json.dumps(result))
    else:
        print(json.dumps(result), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
