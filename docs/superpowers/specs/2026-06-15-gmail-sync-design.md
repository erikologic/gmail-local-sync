# Gmail Inbox Sync — Design Spec

## Overview
Single-file Gmail sync spike that caches messages locally in SQLite for CLI querying. Uses Gmail API `history.list` to track changes and `messages.get` to fetch message details.

## Architecture
- **File**: `src/main.py` (single file, refactor later)
- **Entry**: `sync()` — start with one function handles auth, sync, and CLI - refactor as we go
- **Storage**: per-account SQLite DB at `./data/<email>.db`
- **Token**: OAuth2 token at `./data/<email>.token.json` (gitignored)

## Database Schema

### `messages`
| Column | Type | Notes |
|--------|------|-------|
| `id` | TEXT PK | Gmail message ID |
| `raw` | JSON | Full `messages.get` response |

### `sync_state`
| Column | Type | Notes |
|--------|------|-------|
| `history_id` | TEXT | Last synced historyId |

## Sync Flow
## Known Issues (fix as we go)
- `history.list` expires after ~30 days → need fallback strategy
- history.list status - we code as we go
- Pagination edge cases may surface during implementation
- No initial full-sync mechanism (relies on historyId from scratch)

## Error Handling
- **429 Rate Limit**: exponential backoff with jitter (use google formula)
- **Auth Errors**: user must re-auth (OAuth2 flow)
- **Other Errors**: raise, abort sync, no partial state

## Tech Stack
- Python 3 + `sqlite3` (stdlib)
- `google-api-python-client` + `google-api-python-client-stubs`
- `google-auth-oauthlib` (headless OAuth2)
- `google-auth-httplib2` (adapter for Google API client)
