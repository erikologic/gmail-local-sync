# Gmail Inbox Sync — Spike Summary

## Goal
Build a Gmail inbox sync spike to cache messages locally in SQLite for CLI querying and future spam/unsubscribe management.

## Setup & Sync

**Initial setup** (one-time):

```bash
./scripts/bootstrap
```

Fetches all messages, labels, and builds the SQLite index. Shows progress bar with ETA. Retries failed jobs up to 3 times. Logs to `data/cache/bootstrap.log`.

**Incremental sync** (ongoing):

```bash
./scripts/sync
```

Syncs changes: fetches new/modified, deletes removed, reindexes. Progress bar + ETA, 3 retries. Logs to `data/cache/sync.log`.

See [restish setup gist](https://gist.github.com/erikologic/e08ffc748584bdc639b9f4a998b4a012) for OAuth configuration.

### Label & Trash Operations

```bash
# Trash a message
restish gmail gmail-users-messages-trash me MSG_ID

# Add labels to message
restish gmail gmail-users-messages-modify me MSG_ID -d '{"addLabelIds": ["LABEL_ID"]}'

# Remove labels from message
restish gmail gmail-users-messages-modify me MSG_ID -d '{"removeLabelIds": ["LABEL_ID"]}'

# Bulk trash from query
sqlite3 data/gmail.db "SELECT id FROM messages WHERE sender='spam'" | \
  parallel --progress -j 5 'restish gmail gmail-users-messages-trash me {}'
```

## Architecture

**CLI-first with restish:**
- `restish` for all Gmail API calls (history, messages, labels, operations)
- `paginate` script for cursor-based pagination (`nextPageToken`)
- Parallel fetch with `-j 5` (respects rate limits: ~5 msg/s)

**Local cache:**
- JSON files: `data/cache/messages/<id>.json` (raw API payloads)
- SQLite: `data/gmail.db` (indexed metadata, generated columns)
- Labels: `data/labels.json` (id → name mapping)

**Python only for:**
- `src/index_messages.py` — schema creation, generated columns, indexing

## Sync Scripts

- `scripts/bootstrap` → Initial fetch: all messages, labels, SQLite index
- `scripts/sync` → Incremental: history changes, parallel fetch/delete, reindex

## Querying

Ad-hoc queries using SQLite + jq:

```bash
sqlite3 data/gmail.db "SELECT id, json_extract(raw, '$.from') FROM messages WHERE..." | jq -r ...
```

SQLite extracts from cache, `jq` handles further JSON parsing.

