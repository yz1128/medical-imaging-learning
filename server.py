"""Run: python server.py. Serves study pages and a localhost-only learning API."""
from dataclasses import dataclass
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, unquote
import json
import re
import os
import sys
from study_store import Store
from ai_draft import read_config, save_config, config_view, generate
from volume import (PhantomMissing, VolumeMissing, sources as volume_sources,
                    select as select_volume, load as load_volume,
                    meta as volume_meta, parse_slice, render, voxel_spacing)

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
        body=json.dumps(payload,ensure_ascii=False).encode()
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
            url=urlsplit(self.path);path=url.path;params=parse_qs(url.query)
            def value(name): return params.get(name,[''])[0][:1000]
            store=self.state.store
            if not write:
                if path=='/api/health':
                    ok=store.health()
                    return self.json(200 if ok else 503,{'ok':ok,'storage':'SQLite','version':1})
                if path=='/api/volume/cases':
                    return self.json(200,{'cases':[source.listing() for source in volume_sources(self.state.data_dir,self.state.volume_dir)]})
                if path=='/api/volume/meta':
                    source=select_volume(value('case') or 'phantom',self.state.data_dir,self.state.volume_dir)
                    images,arrays,names=load_volume(source)
                    return self.json(200,volume_meta(source,images,arrays,names))
                if path=='/api/volume/slice':
                    source=select_volume(value('case') or 'phantom',self.state.data_dir,self.state.volume_dir)
                    images,arrays,names=load_volume(source)
                    return self.png(render(arrays,names,*parse_slice(params,arrays[0].shape,source,names),voxel_spacing(images[0])))
                if path=='/api/notes': return self.json(200,{'notes':store.list(value('q'),value('kind'),value('status'))})
                if re.fullmatch('/api/notes/[0-9]+',path): return self.json(200,store.get(int(path.rsplit('/',1)[1])))
                if path=='/api/published': return self.json(200,{'articles':store.articles()})
                if path=='/api/export': return self.json(200,store.snapshot())
                if path=='/api/progress': return self.json(200,{'progress':store.progress()})
                if path=='/api/ai-config': return self.json(200,config_view(read_config(self.state.ai_config)))
            else:
                if self.command=='DELETE':
                    match=re.fullmatch('/api/notes/([0-9]+)',path)
                    if not match: return self.json(404,{'error':'接口不存在'})
                    note_id=int(match[1]);store.delete(note_id);return self.json(200,{'deleted':note_id})
                data=self.body()
                if path=='/api/notes' and self.command=='POST':
                    note,duplicate=store.create(data);return self.json(200 if duplicate else 201,{'note':note,'duplicate':duplicate})
                progress_match=re.fullmatch(r'/api/progress/([1-5]\.[1-9])',path)
                if progress_match and self.command=='POST':
                    return self.json(200,store.set_progress(progress_match[1],data.get('status')))
                if path=='/api/ai-config' and self.command=='POST':
                    return self.json(200,save_config(self.state.ai_config,data))
                if path=='/api/ai-draft' and self.command=='POST':
                    note_id=data.get('note_id')
                    if not isinstance(note_id,int) or isinstance(note_id,bool): raise ValueError('记录编号无效')
                    note=store.get(note_id)
                    if note['kind']!='confused': raise ValueError('仅支持不懂记录起草词条')
                    return self.json(200,generate(read_config(self.state.ai_config),note))
                match=re.fullmatch('/api/notes/([0-9]+)(/publish)?',path)
                if match and ((match[2] and self.command=='POST') or (not match[2] and self.command=='PATCH')):
                    return self.json(200,store.update(int(match[1]),data,bool(match[2])))
            return self.json(404,{'error':'接口不存在'})
        except PermissionError as error: return self.json(403,{'error':str(error)})
        except (PhantomMissing,VolumeMissing) as error: return self.json(503,{'error':str(error)})
        except KeyError: return self.json(404,{'error':'记录不存在'})
        except (ValueError,TypeError,json.JSONDecodeError): return self.json(400,{'error':str(sys.exc_info()[1])})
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
