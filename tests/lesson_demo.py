"""Exercise the same question across evidence changes, on a disposable local database."""
from pathlib import Path
import argparse
import json
import os
import sys
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
QUESTION = 'RRF 融合的平均延迟是多少毫秒？'
SAMPLE = ROOT / 'examples' / '演示测量.md'


def run(client, new_value):
    base = client.get('/api/library').raise_for_status().json()
    assert not base['cloud'] and len(base['rows']) == 36
    original = SAMPLE.read_text(encoding='utf-8')
    updated = original.replace('12 毫秒', f'{new_value} 毫秒')
    assert original != updated
    results = []

    def ask(stage, expected=None, scope=''):
        data = client.post('/api/ask', json={'q':QUESTION,'history':[], 'course':scope}).raise_for_status().json()
        hits = [r['id'] for r in data['sources']]
        top = data['ranked'][0]['id'] if data['ranked'] else None
        print(stage, scope or '全部课程', top, data['method'], hits, flush=True)
        if expected:
            key, ms = expected
            assert hits == [key] and not data['refused'] and top == key
            assert f'{ms} 毫秒' in data['answer'] and f'{ms} 毫秒' in data['sources'][0]['body']
        else:
            assert data['refused'] and data['method'] == '证据不足' and not hits
        results.append(dict(stage=stage, scope=scope or '全部课程', first=top, citations=hits,
                            method=data['method'], answer=data['answer'], passed=True))

    def add(body):
        req = {'title':SAMPLE.name,'body':body}
        added = client.post('/api/documents',json=req).raise_for_status().json()['rows']
        assert len(added)==37 and added[-1]['course']=='我的资料'
        duplicate = client.post('/api/documents', json=req)
        assert duplicate.status_code==409
        assert len(client.get('/api/library').raise_for_status().json()['rows'])==37
        return added[-1]

    def remove(note):
        assert note['doc'].startswith('U')
        rows = client.delete('/api/documents/'+note['doc']).raise_for_status().json()['rows']
        assert rows == base['rows']

    ask('导入前')
    note = add(original)
    ask('导入后', (note['id'],12))
    ask('仅查自定义资料', (note['id'],12), '我的资料')
    ask('限制到内置课程', scope='RAG 实训')
    remove(note)
    ask('移除后')
    updated_note = add(updated)
    assert updated_note['id'] != note['id']
    ask('替换模拟数值', (updated_note['id'], new_value))
    remove(updated_note)
    ask('恢复初始库')
    return dict(mode=base['mode'],question=QUESTION,cloud=False,records=results,
                duplicate_status=409,final_chunks=len(base['rows']),changed_value=new_value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--value', type=int, default=35, help='Alternate simulated milliseconds (1 to 999 except 12)')
    parser.add_argument('--save', action='store_true', help='Save a separate demo log in reports/')
    args = parser.parse_args()
    if not 1 <= args.value <= 999 or args.value == 12:
        parser.error('Choose 1 to 999, except 12.')
    with TemporaryDirectory() as folder:
        os.environ.update(BANXUE_DATA=folder, BANXUE_QWEN='0')
        sys.path.insert(0,str(ROOT))
        from server import app
        with TestClient(app) as client:
            log = run(client, args.value)
    print(log['mode'], 'PASS', len(log['records']), 'queries, duplicate checks and cleanup')
    if args.save:
        target = ROOT/'reports'/f"lesson-{log['mode']}-{args.value}.json"
        target.write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf-8')


if __name__=='__main__':
    main()

