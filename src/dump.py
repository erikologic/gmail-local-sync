"""Quick OAuth + history.list dump for inspection."""

import json
import os
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google.auth.credentials import TokenState

SCOPES = ['https://www.googleapis.com/auth/gmail.readonly']
TOKEN_PATH = 'data/token.json'

creds = None
if os.path.exists(TOKEN_PATH):
    creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

if not creds or not creds.token_state == TokenState.FRESH:
    flow = InstalledAppFlow.from_client_secrets_file('data/client_secret.json', scopes=SCOPES)
    creds = flow.run_local_server(host='localhost', port=8080)
    with open(TOKEN_PATH, 'w') as f:
        f.write(creds.to_json())

gmail = build('gmail', 'v1', credentials=creds)

page_token = None
messages = []
i = 0
while True:
    i += 1

    response = gmail.users().messages().list(
        userId='me',
        pageToken=page_token,
        maxResults=500
    ).execute()

    print(f"Page {i}: {len(response.get('messages', []))} messages of {response.get('resultSizeEstimate', 'unknown')} total")
    messages.extend(response.get('messages', []))

    page_token = response.get('nextPageToken')
    if not page_token:
        break

with open('data/messages_dump.json', 'w') as f:
    json.dump({'messages': messages}, f, indent=2)

print(f"Dumped {len(messages)} messages")
print("Saved to data/messages_dump.json")
