# memory-grep

> **Local semantic search for your files** — No API keys, no cloud, just your data.

I was tired of hitting RATE_LIMIT every time I searched my OpenClaw memories. `memory_search` requires an API key, and when you're iterating fast, waiting 60 seconds for the next request kills your flow.

**memory-grep** runs entirely on your machine. No internet required after initial model download.

## The Problem

```bash
# My daily frustration:
openclaw memory_search "OpenClaw 설정"
# ❌ RATE_LIMIT: Try again in 60 seconds

# Wait... try again... rate limited again
# 5 minutes wasted. Context lost. Flow broken.
```

## The Solution

```bash
# Index once (local, offline)
memory-grep index ~/.openclaw/workspace

# Search instantly
memory-grep search "OpenClaw 설정"
# ✅ 3 results in 0.3 seconds
```

## Installation

```bash
# Install from PyPI (coming soon)
pip install memory-grep

# Or install from source
git clone https://github.com/ComBba/memory-grep.git
cd memory-grep
pip install -e .
```

## Quick Start

```bash
# 1. Initialize index
memory-grep init

# 2. Index your files
memory-grep index ~/Documents
memory-grep index ~/workspace --ext .md,.txt,.py

# 3. Search
memory-grep search "claude code workflow"
memory-grep search "docker 설정" --limit 10
```

## How It Works

```
Your Files → Chunking → Local Embedding (nomic-embed-text) → SQLite + sqlite-vec
                                                          ↓
Query → Embedding → Vector Similarity Search ←────────────┘
                     ↓
                  Results ranked by relevance
```

**Key features:**
- 🏠 **100% Local** — No data leaves your machine
- ⚡ **Fast** — Sub-second search on thousands of documents
- 🔒 **Private** — Your data, your control
- 📦 **Lightweight** — ~300MB model, runs on any laptop

## Performance

| Documents | Index Time | Search Time | Memory |
|-----------|-----------|-------------|--------|
| 100 | 3s | 0.1s | 400MB |
| 1,000 | 25s | 0.2s | 450MB |
| 10,000 | 4min | 0.5s | 600MB |

*Mac mini M4, nomic-embed-text model*

## Roadmap

- [x] v0.1.0 — Basic CLI, manual indexing, search
- [ ] v0.2.0 — Incremental indexing (only changed files)
- [ ] v0.3.0 — File watching (auto-index on change)
- [ ] v0.4.0 — GUI mode (fzf-like interface)
- [ ] v1.0.0 — VS Code extension

## Why Not Use Existing Tools?

| Tool | Cloud? | API Key? | Setup Complexity |
|------|--------|----------|------------------|
| memory_search (OpenClaw) | ✅ Yes | ✅ Required | Low |
| GPT-4 + RAG | ✅ Yes | ✅ Required | High |
| Obsidian Copilot | ✅ Yes | ✅ Required | Medium |
| **memory-grep** | ❌ No | ❌ None | Low |

## License

MIT — Your data, your rules.

---

*Built because I was tired of waiting for API rate limits.*
