# Gmail Poweruser

⚡ Gmail with superpowers 📬

## Why

Thousands of emails piling up across two Gmail inboxes, buried in noise — I couldn't tell what mattered anymore.  
I couldn't find a tool to manage them at scale.  
So I decided to build this to:

- Use complex queries e.g. group count messages by sender that are sitting in my inbox without any custom label
- Run bulk operations e.g. label "Thing" all the emails from a specific sender, then mark them as read and archive them
- Attach an LLM in the process (including frontier, open or local models) to help me in the process (triage, query, summarization, bulk operations, answering, etc)

## What

- Interacts with Gmail API via [restish](https://rest.sh/)
- Stores emails in a local SQLite database for fast querying and bulk operations
- Use standard CLI tools to perform complex queries and bulk actions

## How

Start Claude Code or another harness from this project and they should be able to guide you, or follow this README.

Takes 2 mins to set it up, plus 5 mins to bootstrap it first time.

## Other solution considered

- Claude integrations — not enough control, no complex queries, no local LLM suppoort
- OpenClaw etc - if [Meta AI Safety Director couldn't put the right guardrails in place](https://www.reddit.com/r/LocalLLM/comments/1rec555/meta_ai_safety_director_accidentally_allowed/) how could I??? xD
- Superhuman - _33 EUR a month? didn't even checked if is per account... BTW they claim 4 hours per week saved, might be worth it but where is the fun though? also no local LLM support, so if you want to keep your emails private you need to trust them_

## Setup

### GCP

1. Create an OAuth 2.0 Client ID (type: **Web application**) in Google Cloud Console
2. Add `http://localhost:8484/` as an authorized redirect URI
3. Download the client secret JSON

### Restish

Restish is a neat tool to generate a CLI from any OpenAPI spec, supporting Oauth2 and API authentication.

2 problems to solve here:

- Google don't publish OpenAPI specs --> APIs-guru maintain an OpenAPI translation from Google Discovery Documents https://github.com/APIs-guru/openapi-directory/blob/main/APIs/googleapis.com/gmail/v1/openapi.yaml
- APIs-guru specs include two OAuth schemes (`Oauth2` + `Oauth2c`) but we want to use `Oauth2c` only

What we need to do:

- Download the Gmail OpenAPI spec to `~/.config/restish/gmail-openapi-patched.yaml`
- Remove all `Oauth2` entries from security blocks - keep `Oauth2c` only
- Replace any `https://www.googleapis.com/auth/gmail.*` scope with `https://mail.google.com/`
- Copy the template and edit:

```bash
cp config/restish.json.template ~/.config/restish/restish.json
vi ~/.config/restish/restish.json
#   - replace /path/to/home with your actual home directory path 
#   - fill in YOUR_CLIENT_ID and YOUR_CLIENT_SECRET from the JSON fetched while setting up the OAuth 2.0 Client in GCP
```

Test it working:

```bash
restish gmail gmail-users-labels-list me 
```

A browser should start and ask you to log in with your Google account.  
Once completed, you should see a JSON list of your Gmail labels.

Tokens are cached per profile in `~/.config/restish/tokens.cbor` for future runs.


## Sync

### Bootstrap

Fetches all messages, labels, and builds the SQLite DB.  
This is a one-time operation per account.  

```bash
./scripts/bootstrap
```

### Incremental sync

Syncs changes: fetches new/modified, deletes removed, refetch labels, rebuilds the SQLite DB.  
Note: the label and message tables are dropped and rebuilt each time, disk based cache is preserved.

```bash
./scripts/sync
```

### Notes

- Data is stored under `data/$PROFILE/` 
- In case of any issues, should be fairly easy to drop the whole `data/$PROFILE/` folder and re-run `./scripts/bootstrap` to start fresh - unless you have been keeping other data in the SQLite DB or cache folder.

## Multi-account support

This project supports multiple Gmail accounts. To set up another account:

- Log in GCP from the other account and download the new OAuth client keys
- Edit the template at  ~/.config/restish/restish.json
  
  - Duplicate the profile block for each account you want to manage
  - Rename the profile key to an alias (e.g. "work")
  - Update the `client_id` and `client_secret` for each profile

Test it working:

```bash
RSH_PROFILE=work restish gmail gmail-users-labels-list me
RSH_PROFILE=work ./scripts/bootstrap
RSH_PROFILE=work ./scripts/sync

# Or set once per terminal session
export RSH_PROFILE=work
restish gmail gmail-users-labels-list me
./scripts/bootstrap 
./scripts/sync

# Or pass per-command 
restish -p work gmail gmail-users-labels-list me
./scripts/bootstrap work
./scripts/sync work
```

_Note: omitting `RSH_PROFILE` will use the `default` profile._

## Examples

### Ad-hoc queries using SQLite + jq:

```bash
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "SELECT id, json_extract(raw, '$.from') FROM messages WHERE..." | jq -r ...
```

### E.g. mark all messages as read using sqlite + parallel + restish:

```bash
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "SELECT id FROM messages WHERE labelIds LIKE '%\"UNREAD\"%'" | \
  parallel --progress -j 10 'echo "{\"removeLabelIds\":[\"UNREAD\"]}" | restish gmail gmail-users-messages-modify me {}'
```

### Label matching — use exact JSON quotes

`labelIds` is stored as a JSON array string. Always quote the label ID to avoid false positives (e.g. `Label_15` matching `Label_151`):

```bash
# WRONG — matches Label_15 AND Label_151, Label_150, etc.
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "SELECT id FROM messages WHERE labelIds LIKE '%Label_15%'"

# CORRECT — matches Label_15 only
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "SELECT id FROM messages WHERE labelIds LIKE '%\"Label_15\"%'"
```

### Extract From/To headers

Headers are nested in `$.payload.headers` as `[{name, value}]` objects — use a subquery:

```bash
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "
SELECT
  m.id,
  (SELECT json_extract(h.value, '$.value')
   FROM json_each(json_extract(m.raw, '$.payload.headers')) h
   WHERE json_extract(h.value, '$.name') = 'From' LIMIT 1) AS from_addr
FROM messages m
WHERE m.labelIds LIKE '%\"Label_15\"%'
"
```

### Trash Operations

```bash
# Trash a message
restish gmail gmail-users-messages-trash me MSG_ID

# Bulk trash from query
sqlite3 "data/${RSH_PROFILE:-default}/gmail.db" "SELECT id FROM messages WHERE sender='spam'" | \
  parallel --progress -j 5 'restish gmail gmail-users-messages-trash me {}'
```

### Label Operations

```bash
# Add labels to message
echo '{"addLabelIds": ["LABEL_ID"]}' | restish gmail gmail-users-messages-modify me MSG_ID

# Remove labels from message
echo '{"removeLabelIds": ["LABEL_ID"]}' | restish gmail gmail-users-messages-modify me MSG_ID
```

## LLMs

### Interfacing with GMail

I had a great time asking an LLM to support me, either with Claude Code or Opencode + local LLM (qwen3.6-35b-a3b-ud-mlx 17GB).  
They should have enough context to offer a useful interfacing layer between you and the Gmail data and operations.  
As usual, be careful cause the agents might delete first and ask questions later...

A useful prompt to start with is added in [AGENTS.md](AGENTS.md) / [CLAUDE.md](CLAUDE.md)

### Categorising at scale

I've also used models like DeepSeek or Qwen to help me categorising emails.  
For this use case, sending them through a harness overhead might be mostly wasting tokens, so I just hooked them up with these alias I have in my shell:

```bash
locallm() {
    local p="$2"
    [ -f "$p" ] && p=$(cat "$p")
    
    curl -s http://127.0.0.1:1234/v1/chat/completions \
        -H "Content-Type: application/json" \
        -d "{\"model\":\"local\",\"temperature\":0.2,\"messages\":[
            {\"role\":\"system\",\"content\":$(echo "${p:-You are a helpful assistant.}" | jq -R -s .)},
            {\"role\":\"user\",\"content\":$(jq -R -s .)}
        ]}" | jq -r '.choices[0].message.content'
}

openllm() {
    local p="$1" m="${OPENROUTER_MODEL:-deepseek/deepseek-v4-flash}"
    [ -f "$p" ] && p=$(cat "$p")

    curl -s https://openrouter.ai/api/v1/chat/completions \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer $OPENROUTER_KEY" \
        -d "{\"model\":\"$m\",\"reasoning\":{\"enabled\":true},\"messages\":[
            {\"role\":\"system\",\"content\":$(echo "${p:-You are a helpful assistant.}" | jq -R -s .)},
            {\"role\":\"user\",\"content\":$(jq -R -s .)}
        ]}" | jq -r '.choices[0].message.content'
}
```

So that something like this would work:

```bash
parallel /
  --resume-failed /
  -j 20 /
  --delay 3 /
  --retries 3 /
  --progress /
  --joblog data/a_job/parallel.log/
  'openllm "data/a_job/prompt.txt" < {} > "data/a_job/processed/{/}"'  /
  ::: data/a_job/batch/*.csv
```

One of these jobs was in the order of the several thousands and costed way less than 1 USD to run.