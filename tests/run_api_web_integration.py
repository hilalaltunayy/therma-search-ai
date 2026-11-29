"""Exercise the real TS HTTP client against FastAPI + fake model on a loopback socket.

Requires requirements-test.txt and `cd web && npm ci`. No torch/model/data download.
"""
import base64
from io import BytesIO
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen
from PIL import Image

ROOT=Path(__file__).resolve().parents[1]


def main():
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp);weights=root/'best.pt';weights.write_bytes(b'SYNTHETIC ONLY NOT MODEL WEIGHTS')
        with socket.socket() as sock:
            sock.bind(('127.0.0.1',0));port=sock.getsockname()[1]
        env={**os.environ,'THERMA_TEST_CHECKPOINT':str(weights)}
        stream=BytesIO();Image.new('RGB',(100,60),100).save(stream,format='PNG')
        oriented=BytesIO();image=Image.new('RGB',(100,60),100);exif=image.getexif();exif[274]=6
        image.save(oriented,format='PNG',exif=exif)
        env.update(INFERENCE_TEST_URL=f'http://127.0.0.1:{port}',
                   INFERENCE_TEST_PNG=base64.b64encode(stream.getvalue()).decode(),
                   INFERENCE_TEST_EXIF=base64.b64encode(oriented.getvalue()).decode())
        with (root/'server.log').open('w+') as log:
            server=subprocess.Popen([sys.executable,'-m','uvicorn','serve_fake_inference:create_fake_app','--factory',
                   '--app-dir',str(ROOT/'tests'),'--host','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=log,stderr=log)
            try:
                ready=False
                for _ in range(100):
                    if server.poll() is not None: break
                    try:
                        with urlopen(env['INFERENCE_TEST_URL']+'/api/v1/health',timeout=1) as response: ready=response.status==200
                        if ready: break
                    except OSError: time.sleep(.1)
                if not ready:
                    log.seek(0);raise RuntimeError('Fake API startup failed: '+log.read())
                print('SYNTHETIC LIVE HTTP INTEGRATION; no real checkpoint/model inference.',flush=True)
                subprocess.run(['npm','exec','--','vitest','run','src/lib/api/live.integration.test.ts'],cwd=ROOT/'web',env=env,check=True)
            finally:
                server.terminate()
                try: server.wait(timeout=10)
                except subprocess.TimeoutExpired: server.kill();server.wait()


if __name__=='__main__': main()
