# Gmail Inbox Sync — Spike Summary

## Goal
Build a Gmail inbox sync spike to cache messages locally in SQLite for CLI querying and future spam/unsubscribe management.

## Initial Setup

**One-time initial fetch** of all messages using restish CLI + pagination:

```bash
# Extract message IDs from paginate output
./scripts/paginate '.nextPageToken' '.messages[]' \
  restish gmail gmail-users-messages-list me | jq -r '.id' > /tmp/message_ids.txt

# Fetch all messages in parallel (5 concurrent jobs, skip cached)
cat /tmp/message_ids.txt | \
  parallel -j 5 'test -f data/cache/messages/{}.json || restish gmail gmail-users-messages-get me {} > data/cache/messages/{}.json'

# Fetch all labels
restish gmail gmail-users-labels-list me | jq '.labels' > data/labels.json

# Index into SQLite for querying
python src/index_messages.py
```

See [restish setup gist](https://gist.github.com/erikologic/e08ffc748584bdc639b9f4a998b4a012) for OAuth configuration.

### Label & Trash Operations

Replace Python scripts with direct restish CLI calls:

```bash
# Trash a message
restish gmail gmail-users-messages-trash me MSG_ID

# Add labels to message
restish gmail gmail-users-messages-modify me MSG_ID -d '{"addLabelIds": ["LABEL_ID"]}'

# Remove labels from message
restish gmail gmail-users-messages-modify me MSG_ID -d '{"removeLabelIds": ["LABEL_ID"]}'

# Bulk trash from query
sqlite3 data/gmail.db "SELECT id FROM messages WHERE sender='spam'" | \
  xargs -I {} restish gmail gmail-users-messages-trash me {}
```

## Constraints & Preferences
- Python + `sqlite3` + `google-api-python-client` (or `restish` CLI for operations)
- Local JSON cache: `data/cache/messages/<id>.json` (per-message raw payload)
- SQLite with JSON extension and generated columns for metadata indexing
- CLI tools (`sqlite3`, `jq`, `restish`) preferred over Python for querying/mutations
- Exponential backoff for API rate limits (base 1s, max 60s)
- OAuth scope: `gmail.modify` (read + label operations)

## Progress

### Done
- Created `src/fetch_and_cache.py` to fetch messages from dump and cache as JSON locally
- Fixed token expiry issue by adding `access_type='offline'` and `prompt='consent'` to OAuth flow
- Implemented retry logic with `tenacity` (5 attempts, exponential backoff) in fetch script
- Cached 40k+ messages to `data/cache/messages/`
- Created `src/fetch_labels.py` to fetch and store Gmail labels locally (`data/labels.json`)
- Created `src/index_messages.py` to index cache into SQLite (`data/gmail.db`) with labels table
- Implemented generated columns for `internalDate`, `threadId`, `labelIds`, and `historyId`
- Indexed 45,032 messages with indexes on date, thread, and history

### In Progress
- Querying indexed cache via CLI (`sqlite3`, `jq`) for spam analysis and label distribution

### Blocked
- (none)

## Key Decisions
- Local JSON cache (`data/cache/messages/<id>.json`) for raw message storage (on-disk, not in DB blob)
- SQLite with JSON extension and generated columns for metadata (avoids Python parsing overhead)
- CLI tools (`jq`, `sqlite3`) used for querying instead of custom Python scripts
- `messages.get` quota: 20 units per call (~5 msg/s, ~18k/hour)
- `hasAttachments` computed in Python (SQLite lacks nested array wildcard support)

## Sync Flow
Three-step incremental sync pipeline:
1. `src/sync_history.py` → calls `history.list`, validates new messages exist (filters race-condition ghosts), writes changes to `data/cache/sync_changes.json`
2. `src/sync_cache.py` → fetches new/modified messages, deletes cached files for deleted
3. `src/index_messages.py` → drops tables, rebuilds SQLite from cache directory (source of truth)

## Next Steps
- Build query layer for spam analysis and unsubscribe link extraction

## Querying Patterns
- Prefer `sqlite3 data/gmail.db "SELECT json_extract(raw, '$.path') FROM messages ..."` piped to `jq` over Python for ad-hoc queries
- SQLite extracts from the DB, `jq` handles further JSON parsing — best of both tools

## Critical Context
- Token expiry fix: `access_type='offline'` and `prompt='consent'` required to get refresh token
- SQLite 3.51 supports generated columns but not nested array wildcards in JSON paths
- `messages.get` quota: 20 units (limit ~5 msg/s)
- Top spammer identified: ShowFilmFirst (1,472 messages, no unsubscribe header)
- Amazon tracking emails categorized as `CATEGORY_UPDATES` (not promotions)

## Relevant Files
- `./scripts/paginate` - Generic pagination handler for `nextPageToken` style APIs
- `./src/index_messages.py` - Indexes cache into SQLite with generated columns and labels table
- `./src/sync_history.py` - Collects changes via history.list, validates new messages exist
- `./src/sync_cache.py` - Fetches/updates cached messages based on sync_changes.json
- `./data/cache/messages/` - Local JSON cache of message payloads
- `./data/gmail.db` - SQLite database with indexed messages and labels table
- `./data/labels.json` - Local label storage (id → name mapping)
- `./data/token.json` - OAuth2 token storage (updated with refresh_token)
- `./data/client_secret.json` - OAuth2 credentials (never commit)

## Setup Reference
- OAuth/restish config: [restish gist](https://gist.github.com/erikologic/e08ffc748584bdc639b9f4a998b4a012)
- Label operations via CLI: `restish gmail gmail-users-messages-modify me MSG_ID -d '{"addLabelIds": [...]}'`
- Pagination wrapper: `./scripts/paginate '.nextPageToken' '.messages[]' restish gmail ...`
