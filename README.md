# Gmail Inbox Sync — Spike Summary

## Goal
Build a Gmail inbox sync spike to cache messages locally in SQLite for CLI querying and future spam/unsubscribe management.

## Setup & Sync

**Initial setup** (one-time):

```bash
./scripts/bootstrap
```

Fetches all messages, labels, and builds the SQLite index.

**Incremental sync** (ongoing):

```bash
./scripts/sync
```

Syncs changes: fetches new/modified, deletes removed, reindexes.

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

## Sync Scripts

- `scripts/bootstrap` → Initial fetch: all messages, labels, SQLite index
- `scripts/sync` → Incremental: history changes, parallel fetch/delete, reindex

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
- `./scripts/bootstrap` - Initial sync: fetch all messages, labels, index to SQLite
- `./scripts/sync` - Incremental sync: history changes, fetch/delete, reindex
- `./scripts/paginate` - Generic pagination for `nextPageToken` APIs
- `./src/index_messages.py` - Indexes cache into SQLite with generated columns
- `./data/cache/messages/` - Local JSON cache of message payloads
- `./data/gmail.db` - SQLite database with indexed messages and labels
- `./data/labels.json` - Local label storage (id → name mapping)
- `./data/token.json` - OAuth2 token storage (updated with refresh_token)
- `./data/client_secret.json` - OAuth2 credentials (never commit)

## Setup Reference
- OAuth/restish config: [restish gist](https://gist.github.com/erikologic/e08ffc748584bdc639b9f4a998b4a012)
- Label operations via CLI: `restish gmail gmail-users-messages-modify me MSG_ID -d '{"addLabelIds": [...]}'`
- Pagination wrapper: `./scripts/paginate '.nextPageToken' '.messages[]' restish gmail ...`
