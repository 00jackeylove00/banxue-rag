import os, tempfile
from urllib.error import HTTPError, URLError
from unittest.mock import patch

def run_tests():
    from fastapi.testclient import TestClient
    from server import app
    with TestClient(app) as client:
        assert client.get('/').headers['content-type'].startswith('text/html')
        assert len(client.get('/api/library').json()['rows'])==36
        res=client.post('/api/ask',json={'q':'线程池的七个参数有哪些？'}).json()
        assert res['sources'][0]['id']=='J02-1'
        res=client.post('/api/ask',json={'q':'那它有哪些拒绝策略？','history':['J02-1']}).json()
        assert res['sources'][0]['id']=='J02-2' and '线程池' in res['query']
        assert client.post('/api/ask',json={'q':'期末考试日期？'}).json()['refused']
        assert client.post('/api/ask',json={'q':'   '}).status_code==422
        doc={'title':'测试讲义','body':'## 海星计划\n海星计划的作业是提交分组报告。'}
        resp=client.post('/api/documents',json=doc)
        assert len(resp.json()['rows'])==37
        key=resp.json()['rows'][-1]['doc']
        assert client.post('/api/documents',json=doc).status_code==409
        a=client.post('/api/ask',json={'q':'海星计划的作业是什么？','course':'我的资料'}).json()
        assert a['sources'][0]['doc']==key
        assert len(client.delete('/api/documents/'+key).json()['rows'])==36
        assert client.delete('/api/documents/J02').status_code==404
        def ask(question, history=None, course=''):
            response=client.post('/api/ask',json={'q':question,'history':history or [],'course':course})
            assert response.status_code==200, response.text
            return response.json()

        # These paraphrases and unsupported attributes are outside the two scored sets.
        for q in ('RRF 某一路没有召回该片段，对得分有多少贡献？',
                  'RRF 只命中一路，另一路怎么算？',
                  'RRF 第二路未命中，分数怎么算？',
                  'RRF 融合里某个文档没有出现在其中一路，这一路还会加分吗？'):
            a=ask(q)
            assert a['sources'] and a['sources'][0]['id']=='R01-3' and '贡献为零' in a['answer'], q
        assert ask('那它没有出现在另一路呢？',['R01-3'])['sources'][0]['id']=='R01-3'
        assert ask('RRF 融合的公式是什么？',course='Java')['refused']
        latency='RRF 融合的平均延迟是多少毫秒？'
        for q in (latency,'RRF 里某条资料只在第一路出现，第二路的延迟是多少毫秒？',
                  'RRF 融合的时间复杂度是多少？','RRF 检索的默认端口是多少？',
                  'RRF 里某条资料只在第一路出现，第二路贡献了多少营收？',
                  'RRF 融合的发明人是谁？','RRF 融合的部署成本是多少？'):
            a=ask(q)
            assert a['refused'] and not a['sources'], q

        # An absent metric can become answerable when real supporting material is added.
        sample={'title':'演示测量','body':'## RRF 融合的平均延迟\n课堂模拟测量中，RRF 融合的平均延迟为 12 毫秒。'}
        rows=client.post('/api/documents',json=sample).json()['rows']
        key=rows[-1]['doc']
        a=ask(latency)
        assert '12 毫秒' in a['answer'] and a['sources'][0]['doc']==key
        assert ask(latency,course='RAG 实训')['refused']
        assert client.delete('/api/documents/'+key).status_code==200
        assert ask(latency)['refused']

        # An unmeasured mean may occur next to a real maximum in the same chapter.
        from retrieval import missing_average
        for title,body,missing in [
                ('正文','平均延迟为 35 毫秒。',False),
                ('平均延迟','12.5 ms',False),
                ('正文','平均延迟有待测量。最大延迟为 35 毫秒。',True),
                ('正文','平均响应时间尚未测量。共测试 35 次。',True),
                ('平均延迟','最大延迟是 35 毫秒。',True)]:
            assert missing_average(latency,{'section':title,'body':body})==missing
        mixed={'title':'指标核对.md','body':'RRF 融合的平均延迟有待测量。最大延迟为 35 毫秒。'}
        mixed_id=client.post('/api/documents',json=mixed).raise_for_status().json()['rows'][-1]['doc']
        with patch.object(app.state.tutor,'cloud',True), patch('retrieval.call_qwen') as mock:
            for scope in ('','我的资料'):
                check=ask(latency,course=scope)
                assert check['refused'] and not check['sources']
            mock.assert_not_called()
        assert client.delete('/api/documents/'+mixed_id).status_code==200

        # No external call or API key is needed. Preserve ordinals in the cloud prompt.
        t=app.state.tutor
        with patch.object(t,'cloud',True), patch('retrieval.call_qwen') as generate:
            generate.return_value='没有命中的一路贡献为零。[1]'
            q='RRF 里某条资料只在第一路出现，第二路贡献多少？'
            result=ask(q)
            assert result['method']=='通义千问' and result['sources'][0]['id']=='R01-3'
            assert generate.call_args.args[0]==q.lower()
            generate.return_value='缺席的那一路不加分。[1]'
            assert ask('那它没有出现在另一路呢？',['R01-3'])['method']=='通义千问'
            assert 'RRF' in generate.call_args.args[0]
            generate.reset_mock()
            assert ask(latency)['refused']
            generate.assert_not_called()
            generate.return_value='引用不存在 [9]'
            invalid=ask('什么是浅拷贝？')
            assert invalid['method']=='原文摘录' and '引用' in invalid['notice']
            failures=[
                (TimeoutError('do-not-display'),'超时'),
                (URLError(TimeoutError('do-not-display')),'超时'),
                (URLError('do-not-display'),'无法连接'),
                (HTTPError('',403,'do-not-display',{},None),'鉴权'),
                (HTTPError('',429,'do-not-display',{},None),'额度'),
                (HTTPError('',502,'do-not-display',{},None),'HTTP 502'),
                (KeyError('do-not-display'),'解析')
            ]
            for exc,label in failures:
                generate.side_effect=exc
                a=ask('什么是浅拷贝？')
                assert a['method']=='原文摘录' and label in a['notice']
                assert 'do-not-display' not in a['notice'] and a['sources'][0]['id']=='P01-2'
        print(t.mode,'PASS: API, RRF variants, missing evidence, add/remove, course isolation, mock cloud and fallback.')

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as tmp:
        with patch.dict(os.environ,{'BANXUE_DATA':tmp,'BANXUE_QWEN':'0'}):
            run_tests()
