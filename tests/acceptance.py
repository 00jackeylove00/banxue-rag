"""Run a private, loopback-only handover test. Never read a user's imported notes."""
import argparse
import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def exercise(url, cloud):
    with httpx.Client(base_url=url, timeout=45, trust_env=False) as http:
        def request(method, path, **params):
            response = http.request(method, path, **params)
            response.raise_for_status()
            return response

        home = request('GET', '/')
        assert '伴学智库' in home.text and 'text/html' in home.headers['content-type']
        library = request('GET', '/api/library').json()
        assert library['cloud'] == cloud and len(library['rows']) == 36
        log = dict(mode=library['mode'], cloud=cloud, total=len(library['rows']), records=[])
        def ask(question, expected, history=(), scope='', keyword=''):
            result = request('POST', '/api/ask', json=dict(q=question, history=history, course=scope)).json()
            sources = [s['id'] for s in result['sources']]
            ok = (expected in sources and not result['refused'] and keyword in result['answer']
                  and (not cloud or result['method']=='通义千问')) if expected else (
                      not sources and result['refused'] and result['method']=='证据不足')
            log['records'].append(dict(question=question, scope=scope, history=history, sources=sources,
                                      expected=expected, passed=ok, **{k:result[k] for k in (
                                          'method','answer','elapsed','query','notice')}))
            print('PASS' if ok else 'CHECK', question, result['method'], sources, flush=True)
            return sources[:1]

        prev = ask('线程池的核心参数有哪些？', 'J02-1', scope='Java')
        ask('那它有哪些拒绝策略？', 'J02-2', prev, 'Java')
        ask('本校期末考试日期是哪天？', '', scope='Java')
        if not cloud:
            ask('RRF 里某条资料只在第一路出现，第二路贡献多少？', 'R01-3', keyword='贡献为零')
            q='RRF 融合的平均延迟是多少毫秒？'
            ask(q, '')
            sample = dict(title='演示测量.md', body=(ROOT/'examples'/'演示测量.md').read_text(encoding='utf-8'))
            rows = request('POST', '/api/documents', json=sample).json()['rows']
            assert len(rows)==37
            doc=rows[-1]['doc']
            ask(q, rows[-1]['id'], scope='我的资料', keyword='12 毫秒')
            ask(q, '', scope='RAG 实训')
            assert len(request('DELETE', '/api/documents/'+doc).json()['rows'])==36
            ask(q, '')
            report=request('GET','/api/report').json()
            assert report['mode']==library['mode']
            log['scores']=[report['passed'], report['extra']['passed']]
        log['passed']=all(r['passed'] for r in log['records'])
        return log


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--qwen',action='store_true',help='Send two built-in Java questions and matching excerpts to DashScope. API charges may apply.')
    args=parser.parse_args()
    if args.qwen and not os.getenv('DASHSCOPE_API_KEY'):
        parser.error('DASHSCOPE_API_KEY is required for --qwen')
    with tempfile.TemporaryDirectory() as td, socket.socket() as sock:
        os.environ.update(BANXUE_DATA=td, BANXUE_QWEN='1' if args.qwen else '0')
        from server import app
        sock.bind(('127.0.0.1',0))
        url='http://127.0.0.1:'+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(app,log_level='error'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(1800):
                if server.started: break
                if not thread.is_alive(): raise RuntimeError('Server startup failed')
                time.sleep(.1)
            if not server.started: raise TimeoutError('Server startup timeout')
            log=exercise(url,args.qwen)
        finally:
            server.should_exit=True
            thread.join(10)
    suffix='qwen' if args.qwen else 'local'
    path=ROOT/'reports'/f"acceptance-{log['mode']}-{suffix}.json"
    path.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding='utf-8')
    if not log['passed']: raise SystemExit('Review '+path.name)


if __name__=='__main__':
    main()
