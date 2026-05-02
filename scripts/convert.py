#!/usr/bin/env python3
"""
Convert a URL to an Obsidian-compatible Markdown file.

Inspired by the obsidian-markitdown Obsidian plugin:
  https://github.com/ethanolivertroy/obsidian-markitdown

Uses Python 3.11+ with requests, beautifulsoup4, markdownify.
Produces YAML frontmatter, sanitized filenames, and obsidian-friendly output.

Usage:
    python3.11 convert.py --url https://example.com --outdir /path/to/vault/notes/

    python3.11 convert.py --url https://example.com --outdir /path/to/vault/ \
        --tags "imported,reference" --add-frontmatter

Optional:
    --tags "tag1,tag2"     Comma-separated tags for frontmatter
    --no-frontmatter        Skip YAML frontmatter
    --title "Custom Title"  Override auto-detected page title
    --filename "name"       Override auto-generated filename
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

try:
    import requests
    from bs4 import BeautifulSoup
    from markdownify import markdownify as md_convert
except ImportError as e:
    print(json.dumps({"error": f"Missing dependency: {e}. Install with pip.", "type": "ImportError"}), file=sys.stderr)
    sys.exit(1)


# ---------- helpers ----------

def sanitize_filename(name: str) -> str:
    """Sanitize a string for use as a filename (no extension)."""
    # Remove or replace characters unsafe for filenames
    name = re.sub(r'[\\/:*?"<>|#\[\]\(\)]', '-', name)
    # Collapse whitespace and hyphens
    name = re.sub(r'\s+', '-', name)
    name = re.sub(r'-{2,}', '-', name)
    # Trim to reasonable length
    name = name.strip('-').strip()[:120]
    if not name:
        name = "untitled"
    return name


def fetch_url(url: str, timeout: int = 30) -> requests.Response:
    """Fetch a URL with a browser-like User-Agent."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
    }
    resp = requests.get(url, headers=headers, timeout=timeout, allow_redirects=True)
    resp.raise_for_status()
    return resp


def extract_title(soup: BeautifulSoup, url: str) -> str:
    """Extract the best possible title from a page."""
    # <title> tag
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
        if title:
            # Clean common patterns
            title = re.sub(r'\s*\|.*$', '', title)   # "Page | Site"
            title = re.sub(r'\s*[-–—]\s*.*$', '', title)  # "Page - Site"
            title = re.sub(r'\s+', ' ', title).strip()[:200]
            if title:
                return title

    # og:title
    og = soup.find('meta', property='og:title')
    if og and og.get('content'):
        return og['content'].strip()[:200]

    # h1
    h1 = soup.find('h1')
    if h1 and h1.get_text(strip=True):
        return h1.get_text(strip=True)[:200]

    # Fallback: domain + path
    parsed = urlparse(url)
    return f"{parsed.netloc}{parsed.path.rstrip('/')}"


def is_youtube_url(url: str) -> bool:
    """Check if a URL is a YouTube video."""
    parsed = urlparse(url)
    return parsed.netloc in ('www.youtube.com', 'youtube.com', 'youtu.be', 'm.youtube.com')


def fetch_youtube_transcript(url: str) -> str | None:
    """Try to get a YouTube transcript using youtube-transcript-api or yt-dlp."""
    # Try yt-dlp first
    import subprocess
    try:
        result = subprocess.run(
            ['yt-dlp', '--write-auto-sub', '--sub-lang', 'en', '--skip-download',
             '--print', 'requested_subtitles', url],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0 and result.stdout.strip():
            # yt-dlp reports available subs; let's get the transcript
            result2 = subprocess.run(
                ['yt-dlp', '--write-auto-sub', '--sub-lang', 'en', '--skip-download',
                 '--convert-subs', 'srt', '--output', '/tmp/yt_sub_%(id)s', url],
                capture_output=True, text=True, timeout=30
            )
            # Read the generated subtitle file
            import glob
            sub_files = glob.glob('/tmp/yt_sub_*.en.srt')
            if sub_files:
                with open(sub_files[0], 'r', encoding='utf-8') as f:
                    srt_text = f.read()
                os.remove(sub_files[0])
                # Simple SRT to text conversion
                lines = []
                for line in srt_text.split('\n'):
                    line = line.strip()
                    if line and not line.isdigit() and '-->' not in line:
                        lines.append(line)
                return '\n'.join(lines)
    except Exception:
        pass

    # Try youtube_transcript_api
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
        video_id = None
        parsed = urlparse(url)
        if parsed.netloc in ('www.youtube.com', 'youtube.com', 'm.youtube.com'):
            from urllib.parse import parse_qs
            qs = parse_qs(parsed.query)
            video_id = qs.get('v', [None])[0]
        elif parsed.netloc == 'youtu.be':
            video_id = parsed.path.lstrip('/')

        if video_id:
            transcript = YouTubeTranscriptApi.get_transcript(video_id)
            return '\n'.join(entry['text'] for entry in transcript)
    except Exception:
        pass

    return None


# ---------- main ----------

def main():
    parser = argparse.ArgumentParser(
        description="Convert a URL to an Obsidian-compatible Markdown file"
    )
    parser.add_argument('--url', required=True, help='URL to convert')
    parser.add_argument('--outdir', required=True, help='Output directory for the .md file')
    parser.add_argument('--tags', default='', help='Comma-separated tags for frontmatter')
    parser.add_argument('--no-frontmatter', action='store_true', help='Skip YAML frontmatter')
    parser.add_argument('--title', help='Override page title')
    parser.add_argument('--filename', help='Override output filename (without .md)')
    parser.add_argument('--extract-images', action='store_true', help='Save inline images to ./assets/')
    args = parser.parse_args()

    start_time = time.time()

    try:
        # Validate URL
        if not args.url.startswith(('http://', 'https://')):
            print(json.dumps({"error": "URL must start with http:// or https://", "type": "ValueError"}), file=sys.stderr)
            sys.exit(1)

        # Validate / create output directory
        outdir = Path(args.outdir).expanduser().resolve()
        outdir.mkdir(parents=True, exist_ok=True)

        # Fetch content
        resp = fetch_url(args.url)
        content_type = resp.headers.get('Content-Type', '').lower()

        # Handle YouTube specially
        yt_transcript = None
        if is_youtube_url(args.url):
            yt_transcript = fetch_youtube_transcript(args.url)

        # Determine title
        title = args.title
        if not title:
            if is_youtube_url(args.url) and yt_transcript:
                # Try to get video title from YouTube page
                soup = BeautifulSoup(resp.text, 'html.parser')
                title = extract_title(soup, args.url)
                # Clean YouTube-specific suffixes
                title = re.sub(r'\s*-\s*YouTube\s*$', '', title, flags=re.IGNORECASE).strip()
            elif 'text/html' in content_type:
                soup = BeautifulSoup(resp.text, 'html.parser')
                title = extract_title(soup, args.url)
            elif 'application/json' in content_type:
                title = urlparse(args.url).path.split('/')[-1] or 'api-response'
            else:
                title = urlparse(args.url).path.split('/')[-1] or 'index'

        # Determine filename
        if args.filename:
            filename = sanitize_filename(args.filename)
        else:
            filename = sanitize_filename(title)

        # Build markdown content
        markdown_body = ""

        if yt_transcript:
            # YouTube transcript content
            markdown_body = f"# {title}\n\n"
            markdown_body += f"**Source:** [{args.url}]({args.url})\n\n"
            markdown_body += "## Transcript\n\n"
            # Format transcript as paragraphs
            markdown_body += yt_transcript.strip() + "\n"
        elif 'text/html' in content_type:
            soup = BeautifulSoup(resp.text, 'html.parser')

            # Remove unwanted elements
            for tag in soup.find_all(['script', 'style', 'nav', 'footer', 'iframe', 'noscript']):
                tag.decompose()

            # Try to extract main content
            main = (
                soup.find('main') or
                soup.find('article') or
                soup.find('div', class_=re.compile(r'content|post|article|entry|body', re.I)) or
                soup.find('body')
            )

            if main:
                html_content = str(main)
            else:
                html_content = resp.text

            # Convert to markdown
            md_raw = md_convert(
                html_content,
                heading_style="ATX",
                bullets="-",
                strip=['img'] if not args.extract_images else None,
            ).lstrip('\n')

            # Add title as H1 if not already present
            if not md_raw.startswith('# '):
                markdown_body = f"# {title}\n\n{md_raw}"
            else:
                markdown_body = md_raw

            # Add source link after title
            source_line = f"> **Source:** [{args.url}]({args.url})\n"
            # Insert after the H1 line + blank line
            lines = markdown_body.split('\n')
            insert_at = 2  # After title + blank
            # Find actual content start after blank lines
            while insert_at < len(lines) and lines[insert_at].strip() == '':
                insert_at += 1
            if insert_at == 2 and len(lines) > 1 and lines[1].strip() == '':
                pass  # Normal: title, blank, content
            lines.insert(insert_at, source_line)
            markdown_body = '\n'.join(lines)
        else:
            # Plain text or other content type
            markdown_body = f"# {title}\n\n"
            markdown_body += f"> **Source:** [{args.url}]({args.url})\n\n"
            markdown_body += f"**Content-Type:** {content_type}\n\n"
            markdown_body += "```\n" + resp.text[:50000] + "\n```\n"

        # Build frontmatter
        if not args.no_frontmatter:
            now = datetime.now(timezone.utc)
            date_str = now.strftime('%Y-%m-%d')
            datetime_str = now.strftime('%Y-%m-%dT%H:%M:%S%z')

            fm_lines = ['---']
            fm_lines.append(f'title: "{title}"')
            fm_lines.append(f'source: {args.url}')
            fm_lines.append(f'date: {date_str}')
            fm_lines.append(f'created: {datetime_str}')
            fm_lines.append(f'converter: obsidian-markitdown')

            if args.tags:
                tag_list = [t.strip() for t in args.tags.split(',') if t.strip()]
                fm_lines.append(f'tags: [{", ".join(tag_list)}]')

            fmt_url = urlparse(args.url)
            if fmt_url.netloc:
                fm_lines.append(f'domain: {fmt_url.netloc}')

            if yt_transcript:
                fm_lines.append('type: youtube-transcript')
            else:
                fm_lines.append('type: web-clip')

            fm_lines.append('---')
            frontmatter = '\n'.join(fm_lines) + '\n\n'
            markdown_body = frontmatter + markdown_body

        # Write output
        output_path = outdir / f"{filename}.md"
        # Handle duplicate filenames
        counter = 1
        while output_path.exists():
            output_path = outdir / f"{filename}-{counter}.md"
            counter += 1

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_body)

        elapsed_ms = int((time.time() - start_time) * 1000)
        result = {
            "success": True,
            "output": str(output_path),
            "title": title,
            "url": args.url,
            "processing_time_ms": elapsed_ms,
        }
        print(json.dumps(result))

    except requests.RequestException as e:
        print(json.dumps({"error": f"HTTP error: {e}", "type": "RequestError"}), file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(json.dumps({"error": str(e), "type": type(e).__name__}), file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
