import os,secrets,asyncio
from typing import TypedDict, Literal
from dotenv import load_dotenv
from fastapi import FastAPI, Header, Depends, HTTPException
from pydantic import BaseModel,Field,ConfigDict
import core,bridge
load_dotenv()
app=FastAPI()
live=os.environ['MODE']=='azure'
roles=('ALICE','BOB','MANAGER')
keys=[os.environ[k] for k in roles]
if len(set(keys))!=3 or min(map(len,keys))<24 or os.environ['MODE'] not in ('local','azure'):
    raise RuntimeError('Check .env')
def auth(x_key:str=Header(default='')):
    for role,key in zip(roles,keys):
        if secrets.compare_digest(key.encode(),x_key.encode()): return role
    raise HTTPException(401,'Invalid key')

class Question(BaseModel):
    model_config=ConfigDict(extra='forbid')
    text:str=Field(min_length=3,max_length=500)

class State(TypedDict):
    user:str
    q:str
    kind:str
    result:dict

async def knowledge(s):
    if live:
        from cloud import answer
        result=await asyncio.to_thread(answer,s['user'],s['q'])
    else: result=core.lookup(s['q'])
    return {'result':{'answer':result}}

async def action(s):
    tool={'ticket':'create_ticket','equipment':'replace_device','leave':'submit_leave_request'}[s['kind']]
    return {'result':await bridge.call(s['user'],tool,s['q'])}

if live:
    from langgraph.graph import StateGraph,START,END
    graph=StateGraph(State)
    graph.add_node('knowledge',knowledge)
    graph.add_node('action',action)
    graph.add_conditional_edges(START,lambda s:'knowledge' if s['kind']=='knowledge' else 'action',
                                {'knowledge':'knowledge','action':'action'})
    for node in ('knowledge','action'): graph.add_edge(node,END)
    flow=graph.compile()

lock=asyncio.Lock()
@app.post('/ask')
async def ask(body:Question,user=Depends(auth)):
    if user=='MANAGER': raise HTTPException(403,'Review only')
    try:
        kind=core.route(body.text)
        s=dict(user=user,q=body.text,kind=kind)
        core.log(user,kind)
        async with lock:
            out=await flow.ainvoke(s) if live else await (knowledge if kind=='knowledge' else action)(s)
        return out['result']
    except ValueError as e:
        core.log(user,'blocked')
        raise HTTPException(400,str(e) if type(e)==ValueError and len(str(e))<85 else 'Invalid request')
    except Exception:
        core.log(user,'provider or tool failure')
        raise HTTPException(503,'Check service, deployment, index and credentials')

@app.get('/records')
def records(user=Depends(auth)):
    return core.rows(user)

@app.post('/records/{rid}/{decision}')
def decide(rid:str,decision:Literal['confirm','cancel','approve','reject'],user=Depends(auth)):
    try: return core.transition(user,rid,decision)
    except ValueError as e:
        core.log(user,'denied transition')
        raise HTTPException(409,str(e))

@app.get('/metrics')
def metrics(user=Depends(auth)):
    if user!='MANAGER': raise HTTPException(403,'Manager only')
    with core.db() as c:
        def report(sql): return [dict(r) for r in c.execute(sql)]
        usage=report('SELECT owner,model,count(*) calls,sum(inputs) input_tokens,sum(outputs) output_tokens,sum(cost) usd FROM usage GROUP BY owner,model')
        workflow=report("SELECT delivery,state,count(*) total FROM requests GROUP BY delivery,state")
        audit=report('SELECT * FROM audit ORDER BY rowid DESC LIMIT 20')
    limit=float(os.environ['LIMIT'])
    credits=[]
    for owner in ('ALICE','BOB','INDEX'):
        used=core.spend(owner)
        credits.append(dict(owner=owner,remaining=limit-used,percent=100*used/limit))
    return dict(mode=os.environ['MODE'],calls=sum(x['calls'] for x in usage),
        tokens=sum(x['input_tokens']+x['output_tokens'] for x in usage),
        estimated_usd=sum(x['usd'] for x in usage),usage=usage,credits=credits,workflow=workflow,audit=audit)

class Notice(BaseModel):
    id:str=Field(pattern='^[a-f0-9]{16}$')

@app.post('/notice')
def notice(body:Notice,x_lab_key:str=Header(default='')):
    if not x_lab_key or not secrets.compare_digest(x_lab_key.encode(),os.environ['HOOK_KEY'].encode()):
        raise HTTPException(401,'Invalid workflow credential')
    with core.db() as c:
        if not c.execute("SELECT 1 FROM requests WHERE id=? AND state IN ('pending','open')",(body.id,)).fetchone():
            raise HTTPException(409,'No active request')
        c.execute("INSERT INTO audit(actor,event) VALUES ('n8n',?)",('Review request '+body.id,))
    return {'received':True}

from fastapi import UploadFile
import documents

@app.post('/documents', status_code=201)
def upload(file:UploadFile,user=Depends(auth)):
    if user=='MANAGER':
        raise HTTPException(403,'Review only')
    try:
        return documents.intake(file.file.read(4*1024*1024+1),user)
    except HTTPException:
        raise
    except Exception as exc:
        core.log(user,'document failure '+type(exc).__name__)
        raise HTTPException(503,'Check document format, Azure settings, permissions and service availability')
