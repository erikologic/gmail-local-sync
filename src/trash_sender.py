"""Trash a Gmail message by ID."""

import json
import os
import sys
from tenacity import retry, stop_after_attempt, wait_exponential

from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState

SCOPES = ['https://www.googleapis.com/auth/gmail.modify']
TOKEN_PATH = 'data/token_modify.json'


def _authenticate():
    flow = InstalledAppFlow.from_client_secrets_file('data/client_secret.json', scopes=SCOPES)
    creds = flow.run_local_server(host='localhost', port=8080, access_type='offline', prompt='consent')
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
    return _authenticate()


def _build_service():
    return build('gmail', 'v1', credentials=_get_creds())


@retry(stop=stop_after_attempt(5), wait=wait_exponential(multiplier=1, min=1, max=60, exp_base=2))
def trash_message(msg_id: str, service=None):
    svc = service or _build_service()
    svc.users().messages().trash(userId='me', id=msg_id).execute()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python src/trash_sender.py <message_id>')
        sys.exit(1)
    trash_message(sys.argv[1])
