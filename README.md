# Hermes Markitdown

Convert URLs to Obsidian-compatible Markdown files with one command.

A [Hermes Agent](https://hermes-agent.nousresearch.com/docs) skill for clipping web pages, articles, and YouTube transcripts into well-structured Markdown files with YAML frontmatter — ready to use in [Obsidian](https://obsidian.md).

## Features

- **One-command conversion**: Pass a URL, get an `.md` file
- **YAML frontmatter**: Auto-generates title, source, date, tags, domain, and type
- **Smart title extraction**: From `<title>`, `og:title`, or `<h1>`
- **YouTube support**: Extracts auto-generated transcripts via yt-dlp or youtube-transcript-api
- **Obsidian-ready**: Sanitized filenames, ATX headings, duplicate handling
- **Pure Python**: Only needs `requests`, `beautifulsoup4`, `markdownify`

## Quick Start

### Prerequisites

Python 3.11+ with:

```bash
pip install requests beautifulsoup4 markdownify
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

## Hermes Agent Skill

This is a [Hermes Agent](https://hermes-agent.nousresearch.com/docs) skill. To install:

```bash
# Copy to your Hermes skills directory
cp -r markitdown ~/.hermes/skills/

# Or install from GitHub
git clone https://github.com/leewind/hermes-markitdown.git
cp -r hermes-markitdown/markitdown ~/.hermes/skills/
```

Then use it with Hermes: "save this page to markdown" or "convert https://example.com to obsidian".

## Skill Structure

```
markitdown/
├── SKILL.md           # Skill definition and usage docs
└── scripts/
    └── convert.py     # URL-to-Markdown conversion script
```

## Inspired By

Built on the approach of the [obsidian-markitdown](https://github.com/ethanolivertroy/obsidian-markitdown) Obsidian plugin.

## License

MIT
