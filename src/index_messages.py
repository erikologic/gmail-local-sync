"""Index messages from cached JSON files into SQLite."""

import json
import os
import sqlite3
import sys

ACCOUNT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('RSH_PROFILE', 'default')
DATA_DIR = f'data/{ACCOUNT}'
CACHE_DIR = f'{DATA_DIR}/cache/messages'
DB_PATH = f'{DATA_DIR}/gmail.db'
LABELS_PATH = f'{DATA_DIR}/labels.json'


def create_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute('DROP TABLE IF EXISTS messages')
    conn.execute('DROP TABLE IF EXISTS labels')
    conn.execute('''
        CREATE TABLE messages (
            id TEXT PRIMARY KEY,
            raw JSON,
            internalDate TEXT GENERATED ALWAYS AS (json_extract(raw, '$.internalDate')) STORED,
            threadId TEXT GENERATED ALWAYS AS (json_extract(raw, '$.threadId')) STORED,
            labelIds TEXT GENERATED ALWAYS AS (json_extract(raw, '$.labelIds')) STORED,
            historyId TEXT GENERATED ALWAYS AS (json_extract(raw, '$.historyId')) STORED
        )
    ''')
    conn.execute('''
        CREATE TABLE labels (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            messageListVisibility TEXT,
            labelListVisibility TEXT
        )
    ''')
    conn.execute('CREATE INDEX idx_date ON messages(internalDate)')
    conn.execute('CREATE INDEX idx_thread ON messages(threadId)')
    conn.execute('CREATE INDEX idx_history ON messages(historyId)')
    conn.commit()
    return conn


def main():
    conn = create_db()

    with open(LABELS_PATH) as f:
        labels_data = json.load(f)

    for lbl in labels_data:
        conn.execute('''
            INSERT OR REPLACE INTO labels (id, name, type, messageListVisibility, labelListVisibility)
            VALUES (?, ?, ?, ?, ?)
        ''', (lbl['id'], lbl['name'], lbl.get('type'), lbl.get('messageListVisibility'), lbl.get('labelListVisibility')))

    conn.commit()
    print(f"Indexed {len(labels_data)} labels into {DB_PATH}")

    count = 0
    for filename in os.listdir(CACHE_DIR):
        if not filename.endswith('.json'):
            continue
        msg_path = os.path.join(CACHE_DIR, filename)
        with open(msg_path) as f:
            raw = f.read()
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in {msg_path}") from e
        if 'id' not in msg:
            raise ValueError(f"Missing 'id' in {msg_path}")

        conn.execute('''
            INSERT OR REPLACE INTO messages (id, raw) VALUES (?, ?)
        ''', (msg['id'], raw))
        count += 1
        if count % 10000 == 0:
            print(f"Indexed {count}...")

    conn.commit()
    print(f"Indexed {count} messages into {DB_PATH}")


if __name__ == '__main__':
    main()
