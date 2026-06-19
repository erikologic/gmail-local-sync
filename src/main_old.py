"""Gmail Inbox Sync Spike — single-file implementation."""

import argparse
import json
import random
import sqlite3
import time
from typing import Any, Optional, TypeVar, Callable, Protocol

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ['https://mail.google.com/']
MAX_RETRIES = 10
BASE_DELAY = 1
MAX_DELAY = 60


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


def upsert_message(conn: sqlite3.Connection, msg_id: str, raw: str) -> None:
    conn.execute(
        "INSERT INTO messages (id, raw) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET raw = excluded.raw",
        (msg_id, raw)
    )


def delete_message(conn: sqlite3.Connection, msg_id: str) -> None:
    conn.execute("DELETE FROM messages WHERE id = ?", (msg_id,))


def save_sync_state(conn: sqlite3.Connection, email: str, history_id: str) -> None:
    conn.execute(
        "INSERT INTO sync_state (email, history_id) VALUES (?, ?) ON CONFLICT(email) DO UPDATE SET history_id = excluded.history_id",
        (email, history_id)
    )
    conn.commit()


def get_sync_state(conn: sqlite3.Connection, email: str) -> Optional[str]:
    cursor = conn.execute("SELECT history_id FROM sync_state WHERE email = ?", (email,))
    row = cursor.fetchone()
    return row[0] if row else None


R = TypeVar('R')

def _backoff_call(func: Callable[..., R]) -> R:
    for attempt in range(MAX_RETRIES):
        try:
            return func()
        except Exception as e:
            if '429' in str(e):
                delay = min(BASE_DELAY * (2 ** attempt), MAX_DELAY)
                delay *= (0.5 + random.random())
                time.sleep(delay)
                continue
            raise
    raise Exception("Max retries exceeded for 429")


def authenticate(email: str, token_path: str, db_path: str):
    flow = InstalledAppFlow.from_client_secrets_file(
        "client_secret.json", scopes=SCOPES
    )
    creds = flow.run_local_server(host='localhost', port=8080)

    with open(token_path, 'w') as f:
        f.write(creds.to_json())

    return creds



def main(email: str, token_path: str, db_path: str) -> None:
    creds = authenticate(email, token_path, db_path)
    gmail = build('gmail', 'v1', credentials=creds)
    conn = sqlite3.connect(db_path)
    create_tables(conn)
    last_history_id = get_sync_state(conn, email)

    page_token = None
    while True:
        response = _backoff_call(
            gmail.users().history().list(userId=email, historyId=last_history_id or '', pageToken=page_token).execute
        )
        gmail.users().messages().
        for entry in response['history']:
            for msg in entry['messages']:
                msg_id = msg['id']
                if 'labelAdded' in msg:
                    full = _backoff_call(gmail.users().messages().get(userId=email, id=msg_id).execute)
                    upsert_message(conn, msg_id, json.dumps(full))
                elif 'labelRemoved' in msg:
                    delete_message(conn, msg_id)

        page_token = response.get('nextPageToken')
        if not page_token:
            break

    save_sync_state(conn, email, response['historyId'])
    conn.commit()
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
