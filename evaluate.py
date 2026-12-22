"""Run the frozen local extractive evaluation, keeping the labels outside the corpus."""
from library_kb import ROOT, parse
from retrieval import Tutor, make_encoder
import json,statistics

def standard_rows():
    out=[]
    for f in sorted((ROOT/'courses').glob('*.md')):
        raw=f.read_text(encoding='utf-8-sig')
        group,title=raw.splitlines()[0][2:].split(' · ',1)
        out.extend(parse(f.stem,title,raw[raw.index('## '):],group))
    return out

def evaluate(bot, filename='cases.json'):
    results=[]
    tests=json.loads((ROOT/'tests'/filename).read_text(encoding='utf-8'))
    for t in tests:
        a=bot.ask(t['q'],history=[t['prev']] if t['prev'] else [])
        ids=[r['id'] for r in a['ranked'][:3]]
        ref=a['sources'][0]['id'] if a['sources'] else ''
        ok=ref==t['gold'] and (t['key'] in a['answer'] if ref else a['refused'])
        rank=ids.index(t['gold'])+1 if t['gold'] in ids else 0
        results.append(dict(**t,source=ref,rank=rank,ok=ok,ms=a['elapsed'],search=a['query'],
                         bm=t['gold'] in a['routes']['lexical'][:3],vec=t['gold'] in a['routes']['vector'][:3],
                         text=a['answer'],top=a['ranked'][:1]))
    yes=[r for r in results if r['gold']]
    no=[r for r in results if not r['gold']]
    def rate(data,fn):
        return round(sum(fn(r) for r in data)/len(data)*100,1)
    return dict(mode=bot.mode,total=len(tests),positive=len(yes),negative=len(no),
                passed=sum(r['ok'] for r in results),hit=rate(yes,lambda r:r['rank']>0),
                mrr=round(statistics.mean(1/r['rank'] if r['rank'] else 0 for r in yes),3),
                evidence=rate(yes,lambda r:r['ok']),rejection=rate(no,lambda r:r['ok']),
                bm=rate(yes,lambda r:r['bm']),vec=rate(yes,lambda r:r['vec']),
                median=round(statistics.median(r['ms'] for r in results),1),items=results)

if __name__=='__main__':
    bot=Tutor(make_encoder(), standard_rows())
    report=evaluate(bot)
    report['extra']=evaluate(bot,'extra.json')
    target=ROOT/'reports'/f'{bot.mode}.json'
    target.parent.mkdir(exist_ok=True)
    target.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    for name,data in [('development',report),('supplement',report['extra'])]:
        print(name,{k:v for k,v in data.items() if k not in ['items','extra']})
        for item in data['items']:
            if not item['ok']:
                print(item['q'],item['top'],item['source'])
