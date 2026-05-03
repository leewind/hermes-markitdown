# Hermes Markitdown

Convert URLs to Obsidian-compatible Markdown files using Playwright + Chrome CDP.

A [Hermes Agent](https://hermes-agent.nousresearch.com/docs) skill for clipping web pages, articles, SPAs, and YouTube transcripts into well-structured Markdown files with YAML frontmatter — ready to use in [Obsidian](https://obsidian.md).

## Features

- **One-command conversion**: Pass a URL, get an `.md` file
- **JavaScript rendering**: Uses Playwright connected to Chrome debug mode (port 9222) — handles SPAs, lazy-loaded content, and dynamic pages
- **YAML frontmatter**: Auto-generates title, source, date, tags, domain, and type
- **Smart title extraction**: From `og:title`, `<title>`, or `<h1>` via Playwright DOM API
- **YouTube support**: Extracts auto-generated transcripts via yt-dlp or youtube-transcript-api
- **Obsidian-ready**: Sanitized filenames, ATX headings, duplicate handling
- **Browser-driven**: Full Chrome rendering power, clicks, scrolls, and JS evaluation

## Quick Start

### Prerequisites

1. **Chrome debug mode** (REQUIRED):

```bash
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \
    --remote-debugging-port=9222 \
    --user-data-dir=/tmp/chrome_debug
```

2. **Python packages**:

```bash
pip install playwright markdownify
playwright install chromium
```

Optional YouTube support:

```bash
pip install youtube-transcript-api
# or
brew install yt-dlp
```

### Usage

```bash
# Basic conversion
python3 scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/path/to/obsidian/vault/"

# With tags and custom title
python3 scripts/convert.py \
    --url "https://example.com/article" \
    --outdir "/path/to/vault/" \
    --tags "ai,reference,tutorial" \
    --title "My Custom Title"

# Longer wait for heavy SPAs
python3 scripts/convert.py \
    --url "https://example.com/spa" \
    --outdir "/path/to/vault/" \
    --wait 6

# No frontmatter
python3 scripts/convert.py \
    --url "https://example.com" \
    --outdir "/path/to/vault/" \
    --no-frontmatter

# Custom filename
python3 scripts/convert.py \
    --url "https://example.com" \
    --outdir "/path/to/vault/" \
    --filename "my-note"
```

### Output Format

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

## How It Works

1. Connects to Chrome on `http://localhost:9222` via Playwright CDP
2. Navigates to URL, waits for `domcontentloaded` + configurable extra seconds
3. Scrolls down/up to trigger lazy-loaded content
4. Extracts title from `og:title`, `<title>`, or `<h1>` via Playwright DOM API
5. Selects main content block using priority selectors (`main > article > body`)
6. Cleans HTML (strips `<script>`, `<style>`, `<img>`)
7. Converts HTML → Markdown via `markdownify` (ATX headings)
8. Adds YAML frontmatter and saves to output directory

## Hermes Agent Skill

This is a [Hermes Agent](https://hermes-agent.nousresearch.com/docs) skill. To install:

```bash
# Copy to your Hermes skills directory
cp -r markitdown ~/.hermes/skills/

# Or install from GitHub
git clone https://github.com/leewind/hermes-markitdown.git
cp -r hermes-markitdown/* ~/.hermes/skills/markitdown/
```

Then use it with Hermes: "save this page to markdown" or "convert https://example.com to obsidian".

## Skill Structure

```
markitdown/
├── SKILL.md           # Skill definition and usage docs
└── scripts/
    └── convert.py     # URL-to-Markdown conversion script (Playwright + CDP)
```

## Inspired By

Built on the approach of the [obsidian-markitdown](https://github.com/ethanolivertroy/obsidian-markitdown) Obsidian plugin.

## License

MIT
