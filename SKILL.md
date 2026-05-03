---
name: markitdown
description: Convert URLs to Obsidian-compatible Markdown files with YAML frontmatter. Uses Playwright connected to Chrome debug mode (port 9222) to render JavaScript-heavy pages — handles SPAs, dynamic content, and sites that requests+BeautifulSoup cannot process.
category: productivity
trigger:
  - convert url to obsidian
  - save webpage as markdown
  - markitdown
  - obsidian clip
  - 转换网页为markdown
  - 保存网页到obsidian
  - 网页剪藏
  - 用playwright爬取
---

# Markitdown — URL to Obsidian Markdown (Playwright + Chrome CDP)

Convert any URL into an Obsidian-compatible Markdown file. Uses Playwright connected to Chrome debug mode (port 9222) for full JavaScript rendering — handles SPAs, lazy-loaded content, and sites that don't work with plain HTTP requests.

Based on the approach of the [obsidian-markitdown](https://github.com/ethanolivertroy/obsidian-markitdown) Obsidian plugin.

## When to Use

- The user asks to "save this page to my Obsidian vault"
- The user wants to clip a web article as a Markdown note
- The user provides a URL and a directory and wants it converted
- Converting YouTube videos to transcript notes
- Batch saving multiple URLs to a vault directory
- Scraping JS-heavy sites (SPAs, React/Vue apps, dynamic content)

## Prerequisites

### 1. Chrome debug mode (REQUIRED)

The script connects to an existing Chrome instance on port 9222. Start it first:

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    --remote-debugging-port=9222 \
    --user-data-dir=/Users/leewind/logs/chrome_logs
```

Verify it's running:
```bash
curl -s http://localhost:9222/json/version | python3 -c "import sys,json; d=json.load(sys.stdin); print(d['Browser'])"
```

### 2. Python packages

Python 3.11 is at: `/Users/leewind/.local/bin/python3.11`

```bash
# Core dependencies
/Users/leewind/.local/bin/python3.11 -m pip install --break-system-packages playwright markdownify

# Install Chromium browser (required once for Playwright)
/Users/leewind/.local/bin/python3.11 -m playwright install chromium
```

Quick check:
```bash
/Users/leewind/.local/bin/python3.11 -c "from playwright.async_api import async_playwright; from markdownify import markdownify; print('OK')"
```

## Usage

### Basic: Convert a URL

```bash
/Users/leewind/.local/bin/python3.11 ~/.hermes/skills/markitdown/scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/Users/leewind/wiki/entities/"
```

### With tags and custom title

```bash
/Users/leewind/.local/bin/python3.11 ~/.hermes/skills/markitdown/scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/Users/leewind/wiki/entities/" \
    --tags "imported,reference,ai" \
    --title "My Custom Title"
```

### Longer wait for slow dynamic pages

```bash
/Users/leewind/.local/bin/python3.11 ~/.hermes/skills/markitdown/scripts/convert.py \
    --url "https://example.com/spa-page" \
    --outdir "/path/to/vault/" \
    --wait 6
```

### No frontmatter

```bash
/Users/leewind/.local/bin/python3.11 ~/.hermes/skills/markitdown/scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/path/to/vault/" \
    --no-frontmatter
```

### Custom filename

```bash
/Users/leewind/.local/bin/python3.11 ~/.hermes/skills/markitdown/scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/path/to/vault/" \
    --filename "my-note"
```

## How It Works

1. **Connects** to Chrome on `http://localhost:9222` via Playwright CDP
2. **Navigates** to the URL, waits for `domcontentloaded` + configurable extra seconds
3. **Scrolls** down/up to trigger lazy-loaded images and infinite-scroll content
4. **Extracts** title from `og:title`, `<title>`, or `<h1>` (all via Playwright's DOM API)
5. **Selects** main content block using priority selectors: `main > article > [role="main"] > .post-content > ... > body`
6. **Cleans** HTML: strips `<script>`, `<style>`, `<img>` tags
7. **Converts** HTML → Markdown via `markdownify` (ATX headings, dash bullets)
8. **Adds YAML frontmatter** with title, source URL, date, tags, domain, type
9. **Saves** the `.md` file with auto-deduplication (`-1`, `-2` suffix)

## YouTube Support

YouTube URLs are detected automatically. The script attempts:
1. `yt-dlp` (if installed) — fetches auto-generated subtitles
2. `youtube-transcript-api` (if installed) — Python API fallback

If neither is available, the video page is saved as a standard web clip.

Install YouTube support:
```bash
/Users/leewind/.local/bin/python3.11 -m pip install --break-system-packages youtube-transcript-api
# or
brew install yt-dlp
```

## Output Format

```markdown
---
title: "Page Title"
source: https://example.com/article
date: 2026-05-03
created: 2026-05-03T12:30:00+0000
converter: markitdown-playwright
tags: [imported, reference]
domain: example.com
type: web-clip
---

# Page Title

> **Source:** [https://example.com/article](https://example.com/article)

Converted content here...
```

## Integration with LLM Wiki

When saving to the user's wiki (`/Users/leewind/wiki/`):
- Save web clips to `wiki/entities/` or `wiki/raw/articles/` depending on content type
- Use tags from the wiki's established taxonomy
- After saving, suggest updating `wiki/index.md` and `wiki/log.md`

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `CDPConnectionError` | Chrome debug mode not running on 9222. Start it first. |
| `playwright not installed` | `pip install playwright && playwright install chromium` |
| `markdownify not installed` | `pip install markdownify` |
| Page returns empty/minimal | Increase `--wait` (default 3s). Try `--wait 8` for heavy SPA. |
| Connection refused on 9222 | Check Chrome is running: `curl -s http://localhost:9222/json/version` |
| Chinese characters mangled | UTF-8 handled by Playwright and markdownify; should be fine. |
| Output file already exists | Script auto-appends `-1`, `-2`, etc. |
| Multiple Chrome instances conflict | Use a dedicated `--user-data-dir` for the debug Chrome instance |
