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

See [Restish setup](#restish-setup) for OAuth configuration.

### Label & Trash Operations

```bash
# Trash a message
restish gmail gmail-users-messages-trash me MSG_ID

# Add labels to message
echo '{"addLabelIds": ["LABEL_ID"]}' | restish gmail gmail-users-messages-modify me MSG_ID

# Remove labels from message
echo '{"removeLabelIds": ["LABEL_ID"]}' | restish gmail gmail-users-messages-modify me MSG_ID

# Bulk trash from query
sqlite3 data/gmail.db "SELECT id FROM messages WHERE sender='spam'" | \
  parallel --progress -j 5 'restish gmail gmail-users-messages-trash me {}'
```

## Restish setup

One-time setup to connect restish to the Gmail API via OAuth.

**Google Cloud prerequisites:**

1. Create an OAuth 2.0 Client ID (type: **Web application**) in Google Cloud Console
2. Add `http://localhost:8484` as an authorized redirect URI
3. Download the client secret JSON

**Configure restish:**

Download the Gmail OpenAPI spec to `~/.config/restish/gmail-openapi-patched.yaml`. The upstream spec declares two OAuth schemes (`Oauth2` + `Oauth2c`) that conflict in restish — remove all `Oauth2` entries from security blocks (keep `Oauth2c` only), and replace any `https://www.googleapis.com/auth/gmail.*` scope with `https://mail.google.com/`.

Copy the template and fill in your credentials:

```bash
cp config/restish.json.template ~/.config/restish/restish.json
# edit ~/.config/restish/restish.json — replace YOUR_CLIENT_ID, YOUR_CLIENT_SECRET, and YOUR_USERNAME
```

**First run** (opens browser for OAuth):

```bash
restish gmail gmail-users-labels-list me
```

Token is cached in `~/.config/restish/tokens.cbor` for future runs.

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

### E.g. mark all messages as read

```bash
 sqlite3 data/gmail.db "SELECT id FROM messages WHERE labelIds LIKE '%\"UNREAD\"%'" | parallel --progress -j 10 'echo "{\"removeLabelIds\":[\"UNREAD\"]}" | restish gmail gmail-users-messages-modify me {}'
```

### Label matching — use exact JSON quotes

`labelIds` is stored as a JSON array string. Always quote the label ID to avoid false positives (e.g. `Label_15` matching `Label_151`):

```bash
# WRONG — matches Label_15 AND Label_151, Label_150, etc.
sqlite3 data/gmail.db "SELECT id FROM messages WHERE labelIds LIKE '%Label_15%'"

# CORRECT — matches Label_15 only
sqlite3 data/gmail.db "SELECT id FROM messages WHERE labelIds LIKE '%\"Label_15\"%'"
```

### Extract From/To headers

Headers are nested in `$.payload.headers` as `[{name, value}]` objects — use a subquery:

```bash
sqlite3 data/gmail.db "
SELECT
  m.id,
  (SELECT json_extract(h.value, '$.value')
   FROM json_each(json_extract(m.raw, '$.payload.headers')) h
   WHERE json_extract(h.value, '$.name') = 'From' LIMIT 1) AS from_addr
FROM messages m
WHERE m.labelIds LIKE '%\"Label_15\"%'
"
```

