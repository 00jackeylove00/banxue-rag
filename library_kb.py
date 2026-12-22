"""Chapter-aware ingestion, local SQLite storage and optional BGE-M3/ONNX encoding."""
from pathlib import Path
from contextlib import closing, contextmanager
import hashlib, os, re, sqlite3
import numpy as np

ROOT = Path(__file__).resolve().parent
DATA = Path(os.getenv('BANXUE_DATA', ROOT / 'var'))
DATA.mkdir(parents=True, exist_ok=True)
DB = DATA / "courses.sqlite3"


@contextmanager
def connect():
    # The SQLite transaction context commits/rolls back but does not close the file.
    with closing(sqlite3.connect(DB, timeout=15)) as conn, conn:
        conn.execute("CREATE TABLE IF NOT EXISTS custom(id TEXT PRIMARY KEY, title TEXT, body TEXT)")
        conn.execute("CREATE TABLE IF NOT EXISTS vectors(id TEXT PRIMARY KEY, vec BLOB)")
        yield conn


def parse(key, title, body, group="我的资料"):
    """Preserve headings, split long paragraphs with overlap, assign reproducible IDs."""
    rows = []
    name, text = '正文', []
    def flush():
        doc = '\n'.join(text).strip()
        while doc:
            size = len(doc)
            if size > 520:
                stop = max(doc.rfind(x, 270, 520) for x in '。！？\n')
                size = stop + 1 if stop >= 270 else 520
            chunk = doc[:size].strip()
            rows.append(dict(id=f'{key}-{len(rows)+1}', doc=key, course=group,
                             title=title, section=name, body=chunk))
            doc = doc[max(1,size-48):].strip() if len(doc)>size else ''
        text.clear()
    for line in body.splitlines():
        m = re.match(r'^#{1,4}\s+(.+)', line.strip())
        if m:
            flush()
            name = m[1].strip()[:150]
        elif line.strip():
            text.append(line.strip())
    flush()
    return rows


def collection():
    rows = []
    for path in sorted((ROOT/'courses').glob('*.md')):
        raw = path.read_text(encoding='utf-8-sig')
        group, name = raw.splitlines()[0][2:].split(' · ', 1)
        rows.extend(parse(path.stem, name, raw[raw.index('## '):], group))
    with connect() as db:
        for key, name, text in db.execute('SELECT * FROM custom ORDER BY rowid'):
            rows.extend(parse(key,name,text))
    return rows


class Encoder:
    def __init__(self, folder):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        folder = Path(folder)
        self.tokenizer = Tokenizer.from_file(str(folder/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=768)
        self.tokenizer.enable_padding(pad_id=1,pad_token="<pad>")
        opt = ort.SessionOptions()
        opt.intra_op_num_threads = min(os.cpu_count() or 2, 4)
        opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_DISABLE_ALL
        self.model = ort.InferenceSession(str(folder/'model.onnx'), sess_options=opt,
                                         providers=['CPUExecutionProvider'])
        stat = (folder/'model.onnx').stat()
        self.tag = 'bge-m3-v1/' + str(stat.st_mtime_ns) + '/' + str(stat.st_size)
    def encode(self, texts):
        encoded = self.tokenizer.encode_batch(texts)
        feed = {k: np.asarray([getattr(e, attr) for e in encoded],dtype=np.int64)
                for k,attr in [('input_ids','ids'),('attention_mask','attention_mask')]}
        v = self.model.run(['sentence_embedding'], feed)[0].astype(np.float32)
        return v/np.maximum(np.linalg.norm(v,axis=1,keepdims=True),1e-9)

    def corpus(self, rows):
        texts = [r['section']+'。'+r['body'] for r in rows]
        keys = [hashlib.sha256((self.tag+t).encode()).hexdigest() for t in texts]
        with connect() as db:
            known = {k:np.frombuffer(v,np.float32) for k,v in db.execute("SELECT * FROM vectors")}
            pending = [i for i,k in enumerate(keys) if k not in known]
            for start in range(0,len(pending),4):
                indexes = pending[start:start+4]
                vectors = self.encode([texts[i] for i in indexes])
                for i,vec in zip(indexes,vectors):
                    known[keys[i]] = vec
                    db.execute("INSERT OR REPLACE INTO vectors VALUES (?,?)",(keys[i],vec.tobytes()))
                db.commit()
            old = set(known)-set(keys)
            db.executemany('DELETE FROM vectors WHERE id=?',[(k,) for k in old])
        return np.stack([known[k] for k in keys])


if __name__ == '__main__':
    rs = collection()
    print(len(rs),'chunks')
    model = Encoder(os.environ['BGE_MODEL_DIR'])
    matrix = model.corpus(rs)
    sim = matrix @ model.encode(['为什么改了拷贝原来的数据也变了'])[0]
    print(matrix.shape,rs[int(np.argmax(sim))]['section'],float(sim.max()))
