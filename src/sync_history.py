"""Incremental sync: collect changes via history.list (no message fetching)."""

import json
import os
from tenacity import retry, stop_after_attempt, wait_exponential
import sqlite3

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
TOKEN_PATH = 'data/token.json'
DB_PATH = 'data/gmail.db'

conn = sqlite3.connect(DB_PATH)

def _authenticate():
    flow = InstalledAppFlow.from_client_secrets_file('data/client_secret.json', scopes=SCOPES)
    creds = flow.run_local_server(
        host='localhost',
        port=8080,
        access_type='offline',
        prompt='consent',
    )
    with open(TOKEN_PATH, 'w') as f:
        f.write(creds.to_json())
    return creds


def _get_creds():
    if os.path.exists(TOKEN_PATH):
        with open(TOKEN_PATH) as f:
            token_data = json.load(f)
        if token_data.get('refresh_token'):
            creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)
            if creds and creds.token_state == TokenState.FRESH:
                return creds
        else:
            print("Existing token has no refresh_token, re-authenticating...")
    return _authenticate()




def _get_latest_history_id(conn):
    row = conn.execute('SELECT historyId FROM messages ORDER BY CAST(historyId AS INTEGER) DESC LIMIT 1').fetchone()
    if row:
        return row[0]
    return None


creds = _get_creds()
gmail = build('gmail', 'v1', credentials=creds)


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=60, exp_base=2),
)
def _call(start_history_id, page_token=None):
    kwargs = {'startHistoryId': start_history_id}
    if page_token:
        kwargs['pageToken'] = page_token
    return gmail.users().history().list(
        userId='me',
        maxResults=500,
        **kwargs,
    ).execute()

start_history_id = _get_latest_history_id(conn)
if not start_history_id:
    raise ValueError("No messages in DB, nothing to sync")
    

print(f"Starting from historyId: {start_history_id}")

new_messages = set()
deleted_messages = set()
modified_messages = set()

page_token = None
while True:
    try:
        response = _call(start_history_id, page_token)
    except Exception as e:
        print(f"Error calling history.list: {e}")
        break

    if not response.get('history'):
        print("No more history records")
        break

    for r in response.get('history', []):
        for msg in r.get('messagesAdded', []):
            new_messages.add(msg['message']['id'])
        for msg in r.get('messagesDeleted', []):
            deleted_messages.add(msg['message']['id'])
        for msg in r.get('labelsAdded', []):
            modified_messages.add(msg['message']['id'])
        for msg in r.get('labelsRemoved', []):
            modified_messages.add(msg['message']['id'])

    page_token = response.get('nextPageToken')
    if not page_token:
        break

# Save changes to a single JSON file for downstream processing
os.makedirs('data/cache', exist_ok=True)

# Remove deleted messages
new_messages -= deleted_messages
modified_messages -= deleted_messages

changes = {
    'new': sorted(new_messages),
    'deleted': sorted(deleted_messages),
    'modified': sorted(modified_messages),
}

with open('data/cache/sync_changes.json', 'w') as f:
    json.dump(changes, f)

print(f"\nFound {len(new_messages)} new, {len(deleted_messages)} deleted, {len(modified_messages)} modified")
print("Saved to data/cache/sync_changes.json")

