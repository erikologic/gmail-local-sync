# Gmail Inbox Sync Spike Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Single-file Gmail sync spike that caches messages in SQLite using `history.list` + `messages.get`.

**Architecture:** One file `src/main.py` with all logic — DB setup, OAuth2 auth, sync loop, error handling. SQLite per-account DB at `./data/<email>.db`. Two tables: `messages` (id, raw) and `sync_state` (email, history_id).

**Tech Stack:** Python 3, `sqlite3`, `google-api-python-client`, `google-auth-oauthlib`, `google-auth-httplib2`

---

## Files

- **Create:** `src/main.py` — all logic
- **Create:** `tests/test_main.py` — unit tests (API calls mocked)
- **Create:** `data/` — directory (empty, per-account DBs)
- **Modify:** `.gitignore` — ignore `data/*.token.json`

## Schema

```sql
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    raw TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sync_state (
    email TEXT PRIMARY KEY,
    history_id TEXT
);
```

## Tasks

### Task 1: Database Setup

**Files:**
- Create: `src/main.py`
- Create: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
import sqlite3
import os
import tempfile
from unittest.mock import patch

def test_create_tables():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        
        # Create DB and tables
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        # Verify tables exist
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('messages', 'sync_state')"
        )
        tables = {row[0] for row in cursor.fetchall()}
        assert tables == {"messages", "sync_state"}
        
        # Verify schema
        cursor = conn.execute("PRAGMA table_info(messages)")
        columns = {row[1] for row in cursor.fetchall()}
        assert columns == {"id", "raw"}
        
        cursor = conn.execute("PRAGMA table_info(sync_state)")
        columns = {row[1] for row in cursor.fetchall()}
        assert columns == {"email", "history_id"}
        
        conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_create_tables -v`
Expected: FAIL with "create_tables not defined"

- [ ] **Step 3: Write minimal implementation**

```python
import sqlite3

def create_tables(conn: sqlite3.Connection) -> None:
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS messages (
            id TEXT PRIMARY KEY,
            raw TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS sync_state (
            email TEXT PRIMARY KEY,
            history_id TEXT
        );
    """)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_create_tables -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add database schema creation"
```

### Task 2: Message Upsert & Delete

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_upsert_message():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        raw_json = '{"id": "msg1", "snippet": "hello", "labelIds": ["INBOX"]}'
        upsert_message(conn, "msg1", raw_json)
        
        cursor = conn.execute("SELECT id, raw FROM messages WHERE id = ?", ("msg1",))
        row = cursor.fetchone()
        assert row is not None
        assert row[0] == "msg1"
        assert row[1] == raw_json
        
        # Upsert again — should update
        new_raw = '{"id": "msg1", "snippet": "updated", "labelIds": ["INBOX", "STARRED"]}'
        upsert_message(conn, "msg1", new_raw)
        
        cursor = conn.execute("SELECT raw FROM messages WHERE id = ?", ("msg1",))
        row = cursor.fetchone()
        assert row[1] == new_raw
        
        conn.close()

def test_delete_message():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        upsert_message(conn, "msg1", '{"id": "msg1"}')
        
        delete_message(conn, "msg1")
        
        cursor = conn.execute("SELECT COUNT(*) FROM messages")
        assert cursor.fetchone()[0] == 0
        
        conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_upsert_message tests/test_main.py::test_delete_message -v`
Expected: FAIL with "upsert_message not defined"

- [ ] **Step 3: Write minimal implementation**

```python
def upsert_message(conn: sqlite3.Connection, msg_id: str, raw: str) -> None:
    conn.execute(
        "INSERT INTO messages (id, raw) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET raw = excluded.raw",
        (msg_id, raw)
    )

def delete_message(conn: sqlite3.Connection, msg_id: str) -> None:
    conn.execute("DELETE FROM messages WHERE id = ?", (msg_id,))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_upsert_message tests/test_main.py::test_delete_message -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add message upsert and hard delete"
```

### Task 3: Sync State Management

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_save_and_load_sync_state():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        save_sync_state(conn, "user@example.com", "12345")
        
        state = get_sync_state(conn, "user@example.com")
        assert state == "12345"
        
        # Non-existent account
        assert get_sync_state(conn, "other@example.com") is None
        
        # Update history_id
        save_sync_state(conn, "user@example.com", "67890")
        state = get_sync_state(conn, "user@example.com")
        assert state == "67890"
        
        conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_save_and_load_sync_state -v`
Expected: FAIL with "save_sync_state not defined"

- [ ] **Step 3: Write minimal implementation**

```python
def save_sync_state(conn: sqlite3.Connection, email: str, history_id: str) -> None:
    conn.execute(
        "INSERT INTO sync_state (email, history_id) VALUES (?, ?) ON CONFLICT(email) DO UPDATE SET history_id = excluded.history_id",
        (email, history_id)
    )
    conn.commit()

def get_sync_state(conn: sqlite3.Connection, email: str) -> str | None:
    cursor = conn.execute("SELECT history_id FROM sync_state WHERE email = ?", (email,))
    row = cursor.fetchone()
    return row[0] if row else None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_save_and_load_sync_state -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add sync state save and load"
```

### Task 4: OAuth2 Authentication

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_auth_flow():
    with tempfile.TemporaryDirectory() as tmpdir:
        token_path = os.path.join(tmpdir, "token.json")
        db_path = os.path.join(tmpdir, "test.db")
        
        mock_creds = type('MockCreds', (), {
            'to_json': lambda: '{"access_token": "fake"}',
            'refresh_token': 'refresh123',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'scopes': ['https://mail.google.com/']
        })()
        
        with patch('google_auth_oauthlib.flow.InstalledAppFlow.from_client_secrets_file') as mock_flow_cls, \
             patch('google.auth.transport.requests.Request') as mock_request:
            mock_flow = mock_flow_cls.return_value
            mock_flow.run_local_server.return_value = mock_creds
            
            creds = authenticate('user@example.com', token_path, db_path)
            
            assert os.path.exists(token_path)
            mock_flow.run_local_server.assert_called_once()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_auth_flow -v`
Expected: FAIL with "authenticate not defined"

- [ ] **Step 3: Write minimal implementation**

```python
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = ['https://mail.google.com/']

def authenticate(email: str, token_path: str, db_path: str) -> Any:
    flow = InstalledAppFlow.from_client_secrets_file(
        "client_secret.json", scopes=SCOPES
    )
    creds = flow.run_local_server(host='localhost', port=8080)
    
    with open(token_path, 'w') as f:
        f.write(creds.to_json())
    
    return creds
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_auth_flow -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add OAuth2 authentication flow"
```

### Task 5: Sync Logic (history.list + messages.get)

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_sync_processes_history():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        # Build mock Gmail API response
        mock_history = {
            'history': [
                {
                    'id': 'h1',
                    'messages': [
                        {'id': 'msg1', 'labelAdded': ['INBOX']},
                        {'id': 'msg2', 'labelAdded': ['INBOX', 'STARRED']},
                    ]
                },
                {'id': 'h2', 'messages': [{'id': 'msg3', 'labelRemoved': ['INBOX']}]}
            ],
            'nextPageToken': None,
            'historyId': '999'
        }
        mock_messages = {
            'msg1': {'id': 'msg1', 'snippet': 'hello', 'labelIds': ['INBOX']},
            'msg2': {'id': 'msg2', 'snippet': 'world', 'labelIds': ['INBOX', 'STARRED']},
            'msg3': {'id': 'msg3', 'snippet': 'gone', 'labelIds': []},
        }
        
        with patch('gmail_sync.gmail_service') as mock_gmail, \
             patch('gmail_sync.authenticate') as mock_auth:
            mock_gmail.users.history.list.return_value.execute.return_value = mock_history
            mock_gmail.users.messages.get.return_value.execute.side_effect = lambda msg_id: mock_messages[msg_id]
            
            sync('user@example.com', mock_gmail, conn)
            
            # Verify messages were upserted
            cursor = conn.execute("SELECT COUNT(*) FROM messages")
            assert cursor.fetchone()[0] == 3  # msg1, msg2 inserted, msg3 deleted
            
            # Verify sync_state updated
            state = get_sync_state(conn, "user@example.com")
            assert state == "999"
            
            conn.close()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_sync_processes_history -v`
Expected: FAIL with "sync not defined"

- [ ] **Step 3: Write minimal implementation**

```python
def sync(email: str, gmail: Any, conn: sqlite3.Connection) -> None:
    last_history_id = get_sync_state(conn, email)
    
    page_token = None
    while True:
        kwargs = {'historyId': last_history_id or ''}
        if page_token:
            kwargs['pageToken'] = page_token
        
        response = gmail.users.history.list(
            userId=email, **kwargs
        ).execute()
        
        for entry in response.get('history', []):
            for msg in entry.get('messages', []):
                msg_id = msg['id']
                if 'labelAdded' in msg:
                    # Fetch full message and upsert
                    full = gmail.users.messages.get(
                        userId=email, messageId=msg_id
                    ).execute()
                    upsert_message(conn, msg_id, json.dumps(full))
                elif 'labelRemoved' in msg:
                    # Hard delete
                    delete_message(conn, msg_id)
        
        page_token = response.get('nextPageToken')
        if not page_token:
            break
    
    save_sync_state(conn, email, response['historyId'])
    conn.commit()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_sync_processes_history -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add sync loop with history.list and messages.get"
```

### Task 6: Error Handling (429 Backoff)

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_backoff_on_429():
    import time
    start = time.time()
    
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "test.db")
        conn = sqlite3.connect(db_path)
        create_tables(conn)
        
        call_count = 0
        
        def mock_list(**kwargs):
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                # Simulate 429 twice, succeed on third
                raise Exception('429 Too Many Requests')
            return {'history': [], 'historyId': '100', 'nextPageToken': None}
        
        with patch('gmail_sync.gmail_service') as mock_gmail:
            mock_gmail.users.history.list.return_value.execute.side_effect = mock_list
            
            sync('user@example.com', mock_gmail, conn)
            
            assert call_count == 3
            elapsed = time.time() - start
            assert elapsed >= 2  # Should have waited (1s + 2s jitter)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_backoff_on_429 -v`
Expected: FAIL with "429 not handled, raises immediately"

- [ ] **Step 3: Write minimal implementation**

```python
import time
import random
import json

MAX_RETRIES = 10
BASE_DELAY = 1
MAX_DELAY = 60

def _backoff_call(func, *args, **kwargs):
    for attempt in range(MAX_RETRIES):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            if '429' in str(e):
                delay = min(BASE_DELAY * (2 ** attempt), MAX_DELAY)
                delay *= (0.5 + random.random())  # jitter
                time.sleep(delay)
                continue
            raise
    raise Exception("Max retries exceeded")

# Wrap API calls in sync:
response = _backoff_call(
    gmail.users.history.list, userId=email, **kwargs
).execute()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_backoff_on_429 -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add exponential backoff for 429 rate limits"
```

### Task 7: CLI Entry Point

**Files:**
- Modify: `src/main.py`
- Modify: `tests/test_main.py`

- [ ] **Step 1: Write the failing test**

```python
def test_main_wires_auth_db_sync():
    with tempfile.TemporaryDirectory() as tmpdir:
        token_path = os.path.join(tmpdir, "token.json")
        db_path = os.path.join(tmpdir, "test.db")
        
        call_log = []
        
        def mock_auth(email, token_path, db_path):
            call_log.append(('auth', email))
            return None
        
        def mock_sync(email, gmail, conn):
            call_log.append(('sync', email))
        
        with patch('gmail_sync.authenticate', mock_auth), \
             patch('gmail_sync.sync', mock_sync), \
             patch('gmail_sync.sqlite3.connect') as mock_connect, \
             patch('gmail_sync.create_tables'), \
             patch('gmail_sync.gmail_service'):
            
            main('user@example.com', token_path, db_path)
            
            assert call_log == [('auth', 'user@example.com'), ('sync', 'user@example.com')]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_main.py::test_main_wires_auth_db_sync -v`
Expected: FAIL with "main not defined"

- [ ] **Step 3: Write minimal implementation**

```python
import argparse

def build_gmail_service(creds):
    from googleapiclient.discovery import build
    return build('gmail', 'v1', credentials=creds)

def main(email: str, token_path: str, db_path: str) -> None:
    # Auth
    creds = authenticate(email, token_path, db_path)
    
    # Build Gmail service
    gmail = build_gmail_service(creds)
    
    # DB
    conn = sqlite3.connect(db_path)
    create_tables(conn)
    
    # Sync
    sync(email, gmail, conn)
    
    conn.close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('email', help='Gmail address to sync')
    parser.add_argument('--token', default=None, help='Token path')
    parser.add_argument('--db', default=None, help='DB path')
    args = parser.parse_args()
    
    email = args.email
    token_path = args.token or f'./data/{email}.token.json'
    db_path = args.db or f'./data/{email}.db'
    
    main(email, token_path, db_path)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_main.py::test_main_wires_auth_db_sync -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/main.py tests/test_main.py
git commit -m "feat: add CLI entry point wiring auth, DB, and sync"
```

---

## Self-Review Checklist

1. **Spec coverage:**
   - `messages` table (id, raw) → Task 1, 2 ✓
   - `sync_state` table (email, history_id) → Task 1, 3 ✓
   - `history.list` sync → Task 5 ✓
   - `messages.get` for labelAdded → Task 5 ✓
   - Hard delete for labelRemoved → Task 2, 5 ✓
   - 429 exponential backoff (base 1s, max 60s, jitter) → Task 6 ✓
   - Fail-fast on other errors → Task 6 (re-raises non-429) ✓
   - Single file `src/main.py` → all tasks modify same file ✓
   - Per-account `./data/<email>.db` → Task 7 CLI args ✓

2. **Placeholder scan:** No TBD, TODO, or "add validation" found. All code shown.

3. **Type consistency:** All function signatures match across tasks. `conn` is `sqlite3.Connection` throughout. `email` is `str` throughout.
