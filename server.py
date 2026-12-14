"""Run: python server.py. Serves study pages and a localhost-only learning API."""
from dataclasses import dataclass
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote
import json
import os
from study_store import Store
import study_api
from volume import PhantomMissing, VolumeMissing

ROOT = Path(__file__).resolve().parent
SITE_ROOT = ROOT / 'dist'
DEFAULT_PORT = int(os.environ.get('STUDY_PORT','8766'))
DEFAULT_VOLUME_DIR = Path(os.environ.get('STUDY_VOLUME_DIR', 'E:/datasets/NSCLC-Radiomics/LUNG1-001/'))


@dataclass
class ServiceState:
    data_dir: Path
    volume_dir: Path
    store: Store
    ai_config: Path
    port: int


def create_state(*, data_dir=None, db_path=None, ai_config=None, volume_dir=None, port=None):
    """Build the mutable service state at an explicit entry point.

    Importing this module must not create or migrate the production database;
    tests pass temporary paths here instead of patching module globals.
    """
    data_dir = Path(data_dir if data_dir is not None else os.environ.get('STUDY_DATA', str(ROOT/'data'))).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    db_path = Path(db_path if db_path is not None else os.environ.get('STUDY_DB', str(data_dir/'learning.sqlite3'))).resolve()
    ai_config = Path(ai_config if ai_config is not None else os.environ.get('STUDY_AI_CONFIG', str(data_dir/'ai-config.local.json'))).resolve()
    volume_dir = Path(volume_dir if volume_dir is not None else os.environ.get('STUDY_VOLUME_DIR', str(DEFAULT_VOLUME_DIR))).resolve()
    port = int(port if port is not None else os.environ.get('STUDY_PORT', DEFAULT_PORT))
    return ServiceState(data_dir, volume_dir, Store(str(db_path)), ai_config, port)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(SITE_ROOT),**kwargs)
    @property
    def state(self):
        return self.server.state
    def send_response(self, code, message=None):
        self._has_cache_control = False
        return super().send_response(code, message)
    def send_header(self, keyword, value):
        if keyword.lower() == 'cache-control': self._has_cache_control = True
        return super().send_header(keyword, value)
    def end_headers(self):
        if not getattr(self, '_has_cache_control', False): self.send_header('Cache-Control', 'no-cache')
        return super().end_headers()
    def json(self,status,payload):
        body=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def png(self,body):
        self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def local(self,write=False):
        port=self.server.server_port
        host=self.headers.get('Host','')
        if host not in (f'127.0.0.1:{port}',f'localhost:{port}'): raise PermissionError('仅接受本机访问')
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{port}',f'http://localhost:{port}'): raise PermissionError('请在本地学习站内操作')
        if write and self.headers.get('X-Study-Client')!='study-notes-v1': raise PermissionError('缺少学习站请求标识')
    def body(self):
        if self.headers.get_content_type()!='application/json': raise ValueError('仅接受 JSON 请求')
        size=int(self.headers.get('Content-Length','0'))
        if not 0<size<=100000: raise ValueError('请求大小无效')
        data=json.loads(self.rfile.read(size))
        if not isinstance(data,dict): raise ValueError('请求必须是对象')
        return data
    def dispatch(self,write=False):
        try:
            self.local(write)
            url = urlsplit(self.path)
            data = self.body() if self.command in ("POST", "PATCH") else None
            status, result = study_api.dispatch(
                self.state, self.command, url.path, parse_qs(url.query), data
            )
            if isinstance(result, bytes):
                return self.png(result)
            return self.json(status, result)
        except PermissionError as error: return self.json(403,{'error':str(error)})
        except (PhantomMissing,VolumeMissing) as error: return self.json(503,{'error':str(error)})
        except KeyError: return self.json(404,{'error':'记录不存在'})
        except (ValueError, TypeError) as error: return self.json(400, {'error': str(error)})
        except Exception:
            import traceback;traceback.print_exc()
            return self.json(500,{'error':'保存失败，请重试；数据未确认写入'})
    def do_GET(self):
        if urlsplit(self.path).path.startswith('/api/'): return self.dispatch()
        try: self.local()
        except PermissionError: return self.json(403,{'error':'仅接受本机访问'})
        target=(SITE_ROOT/unquote(urlsplit(self.path).path).lstrip('/')).resolve()
        if target==SITE_ROOT: self.path='/index.html';target=SITE_ROOT/'index.html'
        if not target.is_relative_to(SITE_ROOT) or any(part.startswith('.') for part in target.relative_to(SITE_ROOT).parts) or target.suffix.lower() not in ('.html','.css','.js','.json','.png','.jpg','.jpeg','.svg','.txt') or not target.is_file():
            return self.json(404,{'error':'文件不存在'})
        return super().do_GET()
    def do_HEAD(self): return self.json(405,{'error':'请使用 GET'})
    def do_POST(self): return self.dispatch(True)
    def do_PATCH(self): return self.dispatch(True)
    def do_DELETE(self): return self.dispatch(True)


def main():
    state=create_state()
    httpd=ThreadingHTTPServer(('127.0.0.1',state.port),Handler)
    httpd.state=state
    print(f'Learning site: http://127.0.0.1:{httpd.server_port}/',flush=True)
    httpd.serve_forever()


if __name__=='__main__':
    main()
