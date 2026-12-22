"""Local single-user application, only exposed on loopback."""
import os, json, hashlib, threading
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from library_kb import ROOT, connect, collection, parse
from retrieval import Tutor, make_encoder

lock=threading.RLock()

class Question(BaseModel):
    q:str=Field(min_length=1,max_length=500)
    history:list[str]=Field(default_factory=list,max_length=2)
    course:str=Field(default='',max_length=40)

class Document(BaseModel):
    title:str=Field(min_length=1,max_length=100)
    body:str=Field(min_length=1,max_length=30000)

def rebuild(rows=None):
    app.state.tutor=Tutor(app.state.encoder,rows,app.state.cloud)

@asynccontextmanager
async def boot(app):
    app.state.encoder=make_encoder()
    app.state.cloud=os.getenv('BANXUE_QWEN')=='1' and bool(os.getenv('DASHSCOPE_API_KEY'))
    rebuild()
    yield

app=FastAPI(title='伴学智库',lifespan=boot)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=['localhost','127.0.0.1','testserver'])

@app.middleware('http')
async def local(req:Request,call_next):
    origin=req.headers.get('origin','')
    if origin and origin!='http://'+req.headers.get('host',''):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail':'仅允许同源访问'},status_code=403)
    return await call_next(req)

@app.get('/')
def home():
    return FileResponse(ROOT/'dist/index.html',media_type='text/html',headers={'Cache-Control':'no-store'})

@app.get('/api/library')
def library():
    t=app.state.tutor
    return dict(rows=t.rows,mode=t.mode,cloud=t.cloud)

@app.post('/api/ask')
def ask(item:Question):
    if not item.q.strip():
        raise HTTPException(422,'请先输入问题')
    return app.state.tutor.ask(item.q.strip(),item.course,item.history)

@app.post('/api/documents')
def add(doc:Document):
    body=doc.body.strip()
    title=doc.title.strip()
    key='U'+hashlib.sha256(body.encode()).hexdigest()[:14]
    parts=parse(key,title,body)
    if not title or not parts or len(parts)>80 or '\x00' in body:
        raise HTTPException(422,'请上传正文非空、最多 80 个片段的 UTF-8 文本。')
    with lock:
        rows=collection()
        if any(r['doc']==key for r in rows):
            raise HTTPException(409,'相同内容已在资料库中。')
        if len(rows)+len(parts)>450:
            raise HTTPException(413,'本地版最多保留 450 个片段，请先移除部分资料。')
        new=Tutor(app.state.encoder,rows+parts,app.state.cloud)
        with connect() as db:
            db.execute('INSERT INTO custom VALUES (?,?,?)',(key,title,body))
        app.state.tutor=new
    return library()

@app.delete('/api/documents/{key}')
def remove(key:str):
    with lock:
        rows=collection()
        if not any(r['doc']==key and key.startswith('U') for r in rows):
            raise HTTPException(404,'没有这个自定义讲义')
        new=Tutor(app.state.encoder,[r for r in rows if r['doc']!=key],app.state.cloud)
        with connect() as db:
            db.execute('DELETE FROM custom WHERE id=?',(key,))
        app.state.tutor=new
    return library()

@app.get('/api/report')
def report():
    path=ROOT/'reports'/(app.state.tutor.mode+'.json')
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None

if __name__=='__main__':
    import uvicorn
    uvicorn.run(app,host='127.0.0.1',port=int(os.getenv('BANXUE_PORT','8627')))
