"""Test transport for the Vue components. Use a private database and FastAPI's ASGI client."""
import sys
import tempfile
import json
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ['BANXUE_QWEN']='0'
with tempfile.TemporaryDirectory() as tmp:
    os.environ['BANXUE_DATA']=tmp
    from fastapi.testclient import TestClient
    from server import app
    with TestClient(app) as client:
        for line in sys.stdin:
            packet=json.loads(line)
            resp=client.request(packet['method'],packet['path'],json=packet.get('body'))
            value=resp.json() if packet['path']!='/' else len(resp.content)
            print(json.dumps({'status':resp.status_code,'data':value},ensure_ascii=True),flush=True)
