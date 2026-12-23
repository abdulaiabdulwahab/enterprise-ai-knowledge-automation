import secrets
from pathlib import Path

with Path('.env').open('x') as f:
    for key in ['ALICE', 'BOB', 'MANAGER', 'HOOK_KEY']:
        print(key, secrets.token_urlsafe(32), sep='=', file=f)
    print("""MODE=local
BASE_URL=
API_KEY=
CHAT=desk-chat
EMBED=desk-embed
INPUT_RATE=
OUTPUT_RATE=
EMBED_RATE=
LIMIT=1
HOOK_URL=
DOC_MODE=demo
DI_ENDPOINT=
BLOB_ACCOUNT=""", file=f)
