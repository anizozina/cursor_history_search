# cursor-history-search

Search and restore Cursor IDE chat history from all storage backends.

## Data Sources

| Source | Description | Restoring |
|---|---|---|
| **bubble** | `composerData` + `bubbleId` in globalStorage (Cursor UI's primary storage) | Full conversation with timestamps, thinking blocks, tool calls |
| **workspace** | `state.vscdb` per workspace (prompts, generations, metadata) | Metadata only unless linked to bubble/checkpoint |
| **transcript** | `.txt` / `.jsonl` files in `~/.cursor/projects/*/agent-transcripts/` | Full conversation |
| **checkpoint** | `agentKv:checkpoint:` blob trees in globalStorage (legacy) | Full conversation |

## Install

```bash
cd ~/.cursor/tools/cursor-history-search
./install.sh
```

## Usage

```bash
# Search all sources
cursor-search "Operation Event"

# Filter by project
cursor-search "prisma" --project dresscode-backend

# Search only bubble data (fastest for full-text)
cursor-search "authentication" --source bubble

# Auto-restore the 2nd result
cursor-search "keyword" --select 2

# Restore a transcript file directly
cursor-search --restore path/to/file.jsonl

# Case-sensitive, more context
cursor-search "MyClass" -I --context 5
```

## Development

```bash
# Run tests
pytest

# Run directly
python3 -m cursor_history_search "keyword"
```

## Project Structure

```
cursor_history_search/
├── cli.py           # Argument parsing, search orchestration, interactive selection
├── config.py        # Paths, terminal colors
├── models.py        # SearchHit, ConversationGroup
├── registry.py      # Lazy-loaded composer ID sets for restorability checks
├── db_helpers.py    # Shared DB scanning (workspace project map, name maps)
├── formatting.py    # Highlight, truncate, group, pager
├── restore.py       # Conversation restoration from all sources
└── sources/
    ├── workspace.py    # Search workspace state.vscdb
    ├── transcript.py   # Search .txt/.jsonl transcript files
    ├── checkpoint.py   # Search legacy checkpoint blob trees
    └── bubble.py       # Search bubble data (primary)
```
