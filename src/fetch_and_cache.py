"""Fetch each message from dump and store raw JSON to data/cache/messages/<id>.json."""

import json
import os
from tenacity import retry, stop_after_attempt, wait_exponential

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState
from google.auth import exceptions as auth_exceptions

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
TOKEN_PATH = 'data/token.json'
DUMP_PATH = 'data/messages_dump.json'
CACHE_DIR = 'data/cache/messages'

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
def _call(gmail, msg_id: str):
    return gmail.users().messages().get(
        userId='me',
        id=msg_id
    ).execute()


creds = _get_creds()
gmail = build('gmail', 'v1', credentials=creds)

with open(DUMP_PATH) as f:
    data = json.load(f)

print(f"Loaded {len(data['messages'])} messages from dump")
print("Gmail client ready")

cached = 0
fetched = 0
refreshed = False

for entry in reversed(data['messages']):
    msg_id = entry['id']
    path = os.path.join(CACHE_DIR, f'{msg_id}.json')

    if os.path.exists(path):
        cached += 1
        continue

    try:
        response = _call(gmail, msg_id)
    except auth_exceptions.RefreshError:
        if refreshed:
            print(f"Token expired again, giving up on {msg_id}")
            continue
        print("Token expired, re-authenticating...")
        creds = _authenticate()
        gmail = build('gmail', 'v1', credentials=creds)
        refreshed = True
        response = _call(gmail, msg_id)

    with open(path, 'w') as f:
        json.dump(response, f)

    fetched += 1

print(f"Done: {fetched} fetched, {cached} already cached")
print(f"Total: {fetched + cached} messages")
