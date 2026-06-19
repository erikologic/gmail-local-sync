"""Fetch and cache messages from sync_changes.json (new, modified, deleted)."""

import json
import os
from tenacity import retry, stop_after_attempt, wait_exponential

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
TOKEN_PATH = 'data/token.json'
CACHE_DIR = 'data/cache/messages'
CHANGES_PATH = 'data/cache/sync_changes.json'

os.makedirs(CACHE_DIR, exist_ok=True)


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


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=60, exp_base=2),
)
def _call(gmail, msg_id):
    return gmail.users().messages().get(
        userId='me',
        id=msg_id,
    ).execute()


def main():
    creds = _get_creds()
    gmail = build('gmail', 'v1', credentials=creds)

    with open(CHANGES_PATH) as f:
        changes = json.load(f)

    new_ids = changes.get('new', [])
    modified_ids = changes.get('modified', [])
    deleted_ids = changes.get('deleted', [])

    # Fetch new and modified messages first
    fetch_ids = sorted(set(new_ids + modified_ids))
    fetched = 0
    skipped = 0

    for msg_id in fetch_ids:
        path = os.path.join(CACHE_DIR, f'{msg_id}.json')

        try:
            response = _call(gmail, msg_id)
        except Exception as e:
            print(f"Error fetching {msg_id}: {e}")
            continue

        with open(path, 'w') as f:
            json.dump(response, f)

        fetched += 1
        if fetched % 50 == 0:
            print(f"Fetched {fetched}...")

    # Delete cached files for removed messages
    deleted_count = 0
    for msg_id in deleted_ids:
        path = os.path.join(CACHE_DIR, f'{msg_id}.json')
        if os.path.exists(path):
            os.remove(path)
            deleted_count += 1

    print(f"\nDone: {fetched} fetched, {skipped} skipped, {deleted_count} deleted")


if __name__ == '__main__':
    main()
