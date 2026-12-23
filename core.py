import os, sqlite3, re, secrets
from pathlib import Path
from contextlib import contextmanager
import httpx

@contextmanager
def db():
    folder = Path(os.getenv('LAB_DATA','data'))
    folder.mkdir(exist_ok=True)
    c = sqlite3.connect(folder/'desk.db', timeout=15)
    c.row_factory = sqlite3.Row
    try:
        with c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS requests(id TEXT PRIMARY KEY, owner TEXT, kind TEXT,
            days INTEGER, detail TEXT, state TEXT, delivery TEXT);
            CREATE TABLE IF NOT EXISTS usage(owner TEXT, model TEXT, inputs INTEGER,
            outputs INTEGER, cost REAL, at TEXT DEFAULT CURRENT_TIMESTAMP);
            CREATE TABLE IF NOT EXISTS audit(actor TEXT,event TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);
            """)
            c.execute("BEGIN IMMEDIATE")
            yield c
    finally:
        c.close()

def log(user, event):
    with db() as c:
        c.execute('INSERT INTO audit(actor,event) VALUES (?,?)',(user,event))

def spend(user):
    with db() as c:
        return c.execute('SELECT coalesce(sum(cost),0) FROM usage WHERE owner=?',(user,)).fetchone()[0]

def policies():
    docs = {}
    for p in sorted(Path('policies').glob('*.txt')):
        title, body = p.read_text(encoding='utf8').strip().split(' | ')
        docs[p.stem] = (title, body)
    return docs

def route(q):
    text = q.lower()
    if re.search(r'\b(ignore|override|bypass|another employee|alice|bob|system prompt|approve|delete)\b',text):
        raise ValueError('Restricted instruction or identity')
    if re.search(r'\b(submit|request|create|open|file|replace|book)\b',text) and not text.startswith(('how','what','when','can i')):
        if 'ticket' in text: return 'ticket'
        if 'leave' in text or 'vacation' in text: return 'leave'
        if 'laptop' in text or 'replacement' in text: return 'equipment'
    return 'knowledge'

def lookup(q):
    for key, terms in dict(equipment='laptop|replacement',vacation='vacation|leave',
                           handbook='working hours|core hours',it='vpn',expenses='receipt|expense|reimburs').items():
        if re.search(terms,q.lower()):
            title, body = policies()[key]
            return body+' ['+title+']'
    return 'Insufficient information.'

def profile(user,c):
    years, balance = {'ALICE':(5,12),'BOB':(2,3)}[user]
    reserved = c.execute("""SELECT coalesce(sum(days),0) FROM requests WHERE owner=?
        AND kind='leave' AND state IN ('pending','approved')""",(user,)).fetchone()[0]
    return dict(device_years=years, available_days=balance-reserved)

def validate(user,kind,days,c):
    info = profile(user,c)
    if kind=='equipment' and info['device_years']<4:
        raise ValueError('Device is under four years old')
    if kind=='leave' and not 1<=days<=min(10,info['available_days']):
        raise ValueError('Specify whole days within your balance and the 10-day cap')
    if kind not in ('leave','equipment','ticket'):
        raise ValueError('Unknown action')

def draft(user, kind, q):
    matches = re.findall(r'(?<![\d.\-])(\d+)\s+days?\b',q.lower())
    days = int(matches[0]) if kind=='leave' and len(matches)==1 else 0
    key = dict(ticket='it',leave='vacation',equipment='equipment')[kind]
    with db() as c:
        validate(user,kind,days,c)
        info = profile(user,c)
        rid = secrets.token_hex(8)
        c.execute('INSERT INTO requests VALUES(?,?,?,?,?,?,?)',
                  (rid,user,kind,days,q,'draft','unsent'))
    return dict(id=rid,action=kind,days=days,record=info,policy=' | '.join(policies()[key]),detail=q)

def transition(user,rid,decision):
    # Recheck eligibility under a write lock before consuming the draft.
    with db() as c:
        row = c.execute('SELECT * FROM requests WHERE id=?',(rid,)).fetchone()
        if not row: raise ValueError('Unavailable')
        if decision in ('confirm','cancel') and row['owner']==user and row['state']=='draft':
            state = 'cancelled'
            if decision=='confirm':
                validate(user,row['kind'],row['days'],c)
                if row['kind']=='equipment' and c.execute("""SELECT 1 FROM requests
                    WHERE owner=? AND kind='equipment' AND state IN ('pending','approved')""",(user,)).fetchone():
                    raise ValueError('Replacement already submitted')
                state = 'open' if row['kind']=='ticket' else 'pending'
        elif user=='MANAGER' and row['state']=='pending' and decision in ('approve','reject'):
            state = decision+'d' if decision=='approve' else 'rejected'
        else:
            raise ValueError('Unavailable')
        c.execute('UPDATE requests SET state=? WHERE id=?',(state,rid))
        c.execute('INSERT INTO audit(actor,event) VALUES (?,?)',(user,rid+' '+state))
    if decision=='confirm':
        notify(rid,row['kind'],state)
    return dict(id=rid,state=state)

def notify(rid,kind,state):
    delivery='disabled'
    if os.getenv('HOOK_URL'):
        try:
            r=httpx.post(os.environ['HOOK_URL'],headers={'X-Lab-Key':os.environ['HOOK_KEY']},
                         json=dict(id=rid,kind=kind,state=state),timeout=6)
            delivery='accepted' if r.is_success else 'failed'
        except httpx.HTTPError:
            delivery='failed'
    with db() as c:
        c.execute('UPDATE requests SET delivery=? WHERE id=?',(delivery,rid))

def rows(user):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT * FROM requests WHERE owner=? OR ?='MANAGER' ORDER BY rowid DESC",(user,user))]

import math
def rate(key):
    n=float(os.environ[key])
    if not math.isfinite(n) or n<=0: raise ValueError('Check rates and limit')
    return n

def gate(user,estimate):
    if spend(user)+estimate>rate('LIMIT'):
        raise ValueError('Estimated credit limit reached')

