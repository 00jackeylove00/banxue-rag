from evaluate import standard_rows, ROOT
import json,subprocess
def build():
    report=next((p for p in [ROOT/'reports/BGE-M3.json',ROOT/'reports/TF-IDF.json'] if p.exists()),None)
    seed=dict(rows=standard_rows(),report=json.loads(report.read_text(encoding='utf8')) if report else None)
    (ROOT/'ui/seed.json').write_text(json.dumps(seed,ensure_ascii=False),encoding='utf8')
    subprocess.run(['node','node_modules/vite/bin/vite.js','build'],cwd=ROOT,check=True)
    html=(ROOT/'dist/index.html').read_text(encoding='utf8')
    assert ' id="app"' in html and '<script>' in html and '<style>' in html
    assert 'src="/assets' not in html and 'href="/assets' not in html
if __name__=='__main__':
    build()
