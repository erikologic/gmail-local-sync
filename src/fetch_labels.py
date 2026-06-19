"""Fetch Gmail labels and store locally."""

import json
import os
from tenacity import retry, stop_after_attempt, wait_exponential

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
TOKEN_PATH = 'data/token.json'
LABELS_PATH = 'data/labels.json'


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




creds = _get_creds()
gmail = build('gmail', 'v1', credentials=creds)


@retry(
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=1, max=60, exp_base=2),
)
def _call():
    return gmail.users().labels().list(userId='me').execute()


response = _call()
labels = response.get('labels', [])

os.makedirs(os.path.dirname(LABELS_PATH), exist_ok=True)
with open(LABELS_PATH, 'w') as f:
    json.dump(labels, f, indent=2)

print(f"Saved {len(labels)} labels to {LABELS_PATH}")
for lbl in labels:
    print(f"  {lbl['id']:40s} {lbl['name']}")
