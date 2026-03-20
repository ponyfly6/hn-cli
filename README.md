# hn-cli

[![Python](https://img.shields.io/badge/python-%3E%3D3.10-blue.svg)](https://pypi.org/project/hn-cli/)

A terminal-first CLI for Hacker News: browse top/new/best/ask/show/jobs, search stories, read item details, inspect comment trees, and open links from the terminal.

[English](#english) | [中文](#中文)

## English

### Features

- Read official HN lists: `top`, `new`, `best`, `ask`, `show`, `jobs`
- Search stories with Algolia-backed relevance or newest-first ordering
- Read item details and comment trees
- Inspect user profiles
- Open story links or discussion pages in a browser
- Cached short-index navigation: `hn open 3`, `hn item 3`, `hn comments 3`
- Structured output envelope for scripting and agent workflows

> `hn-cli` is intentionally read-only. Hacker News does not expose a public write API for voting, posting, or replying.

### Installation

```bash
# Recommended: uv tool
uv tool install hn-cli

# Or: pipx
pipx install hn-cli
```

Install from source:

```bash
git clone git@github.com:ponyfly6/hn-cli.git
cd hn-cli
uv sync
```

### Usage

```bash
# Lists
hn top
hn new --max 30
hn best --json
hn ask --yaml
hn show
hn jobs

# Story / comments
hn item 47450478
hn comments 47450478
hn comments 3                # cached index from last list/search

# Search
hn search "python"
hn search "terminal ui" --page 1 --max 20
hn latest "agents"

# User
hn user pg

# Open in browser
hn open 3
hn open 3 --comments
hn open 47450478 --comments
```

### Data Sources

- Official HN Firebase API: lists, items, users
- Algolia HN Search API: search and comment tree expansion

The CLI prefers the official API for canonical list ordering, and uses Algolia as a search/comment enhancement layer.

### Structured Output

`--json` and `--yaml` wrap payloads in a shared envelope:

```yaml
ok: true
schema_version: "1"
data: ...
```

Errors use:

```yaml
ok: false
schema_version: "1"
error:
  code: not_found
  message: Item 123 not found
```

Full contract: [SCHEMA.md](./SCHEMA.md)

### Development

```bash
uv sync
uv run pytest
uv run ruff check .
```

## 中文

### 功能

- 浏览官方榜单：`top`、`new`、`best`、`ask`、`show`、`jobs`
- 搜索故事帖，支持相关性排序和按时间倒序
- 查看帖子详情和评论树
- 查看用户资料
- 在浏览器中打开原文或评论页
- 支持上次结果缓存，可用短索引：`hn open 3`、`hn item 3`、`hn comments 3`
- 支持 `--json` / `--yaml` 结构化输出，方便脚本和 agent 使用

### 示例

```bash
hn top
hn search "python"
hn latest "ai agents"
hn item 47450478
hn comments 47450478
hn user pg
hn open 3 --comments
```

### 说明

- 这是一个只读 CLI，不支持发帖、投票、回复
- 榜单和详情优先走官方 API
- 搜索和评论树优先走 Algolia
