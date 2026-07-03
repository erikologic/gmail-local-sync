#!/usr/bin/env python3
"""Index messages from cached JSON files into SQLite."""

import glob
import json
import os
import sqlite3
import sys

ACCOUNT = sys.argv[1] if len(sys.argv) > 1 else os.environ.get('RSH_PROFILE', 'default')
DATA_DIR = f'data/{ACCOUNT}'
CACHE_DIR = f'{DATA_DIR}/cache/messages'
DB_PATH = f'{DATA_DIR}/gmail.db'
LABELS_PATH = f'{DATA_DIR}/labels.json'


def main():
    conn = sqlite3.connect(DB_PATH)
    populate_labels(conn)
    populate_msgs(conn)

def populate_labels(conn):
    conn.execute('DROP TABLE IF EXISTS labels')
    conn.execute('''
        CREATE TABLE labels (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            type TEXT NOT NULL,
            messageListVisibility TEXT,
            labelListVisibility TEXT
        )
    ''')
    conn.commit()

    with open(LABELS_PATH) as f:
        labels_data = json.load(f)

    for lbl in labels_data:
        conn.execute('''
            INSERT OR REPLACE INTO labels (id, name, type, messageListVisibility, labelListVisibility)
            VALUES (?, ?, ?, ?, ?)
        ''', (
            lbl['id'], 
            lbl['name'], 
            lbl.get('type'), 
            lbl.get('messageListVisibility'), 
            lbl.get('labelListVisibility')
        ))
        
    conn.commit()
    print(f"Indexed {len(labels_data)} labels into {DB_PATH}")



def populate_msgs(conn):
    conn.execute('DROP TABLE IF EXISTS messages')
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
    conn.execute('CREATE INDEX idx_date ON messages(internalDate)')
    conn.execute('CREATE INDEX idx_thread ON messages(threadId)')
    conn.execute('CREATE INDEX idx_history ON messages(historyId)')
    
    count = 0

    for count, msg_path in enumerate(glob.glob(os.path.join(CACHE_DIR, '*.json'))):
        msg, raw = load_message(msg_path)
        conn.execute('''
            INSERT OR REPLACE INTO messages (id, raw) VALUES (?, ?)
        ''', (
            msg['id'],
            raw
        ))

        if count % 10000 == 0:
            print(f"Indexed {count}...")

    conn.commit()
    print(f"Indexed {count} messages into {DB_PATH}")

def load_message(msg_path):
    with open(msg_path) as f:
        raw = f.read()
    try:
        msg = json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(f"Invalid JSON in {msg_path}") from e
    if 'id' not in msg:
        raise ValueError(f"Missing 'id' in {msg_path}")
    return msg, raw

if __name__ == '__main__':
    main()
