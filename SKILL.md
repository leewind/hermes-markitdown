---
name: markitdown
description: Convert URLs to Obsidian-compatible Markdown files with YAML frontmatter. Provide a URL and save directory, and the skill will fetch the page, convert it to well-structured Markdown, and save it as an .md file ready for Obsidian.
category: productivity
trigger:
  - convert url to obsidian
  - save webpage as markdown
  - markitdown
  - obsidian clip
  - 转换网页为markdown
  - 保存网页到obsidian
  - 网页剪藏
---

# Obsidian Markitdown — URL to Obsidian Markdown Converter

Convert any URL into an Obsidian-compatible Markdown file with one command. Based on the approach of the [obsidian-markitdown](https://github.com/ethanolivertroy/obsidian-markitdown) Obsidian plugin, this skill uses Python 3.11+ with `requests`, `beautifulsoup4`, and `markdownify` to fetch and convert web pages.

## When to Use

- The user asks to "save this page to my Obsidian vault"
- The user wants to clip a web article as a Markdown note
- The user provides a URL and a directory and wants it converted
- Converting YouTube videos to transcript notes
- Batch saving multiple URLs to a vault directory

## Prerequisites

Python 3.11+ with the following packages:
- `requests`
- `beautifulsoup4`
- `markdownify`

The script is located at: `~/.hermes/skills/markitdown/scripts/convert.py`

Python 3.11 is at: `/Users/leewind/.local/bin/python3.11`

Quick dependency check:
```bash
/Users/leewind/.local/bin/python3.11 -c "import requests, bs4, markdownify; print('OK')"
```

If dependencies are missing, install:
```bash
/Users/leewind/.local/bin/python3.11 -m pip install --break-system-packages requests beautifulsoup4 markdownify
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

## What It Does

1. **Fetches** the URL with a browser-like User-Agent
2. **Extracts** the page title from `<title>`, `og:title`, or `<h1>`
3. **Cleans** the HTML (removes scripts, styles, nav, footer)
4. **Converts** HTML → Markdown using `markdownify` with ATX headings
5. **Adds YAML frontmatter** with title, source URL, date, tags, domain, and type
6. **Generates** a sanitized filename from the title
7. **Saves** the `.md` file to the output directory (handles duplicates with `-N` suffix)

## YouTube Support

YouTube URLs are detected automatically. The script attempts to:
1. Use `yt-dlp` (if installed) to fetch auto-generated subtitles
2. Fall back to `youtube-transcript-api` (if installed)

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
date: 2026-05-02
created: 2026-05-02T02:15:22+0000
converter: obsidian-markitdown
tags: [imported, reference]
domain: example.com
type: web-clip
---

# Page Title

> **Source:** [https://example.com/article](https://example.com/article)

Converted content here...
```

## Integration with LLM Wiki

When saving to the user's wiki (`/Users/leewind/wiki/`), follow these conventions:
- Save web clips to `wiki/entities/` or `wiki/raw/articles/` depending on content type
- Use tags from the wiki's established taxonomy
- After saving, suggest updating `wiki/index.md` and `wiki/log.md`

## Troubleshooting

| Issue | Fix |
|-------|-----|
| `ModuleNotFoundError` | Install deps: `pip install requests beautifulsoup4 markdownify` |
| Page returns empty output | Site may require JavaScript — use `--no-frontmatter` and check raw output |
| HTTP errors | Check URL is accessible; try with `curl -L` first |
| Chinese characters mangled | The script uses UTF-8 encoding; check the source page encoding |
| Output file already exists | Script auto-appends `-1`, `-2`, etc. to filename |
