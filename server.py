"""Run: python server.py. Serves study pages and a localhost-only learning API."""
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit, parse_qs, urlencode, unquote
from urllib.request import Request, urlopen
from html import unescape
import json
import re
import os
import sys
from study_store import Store
from ai_draft import read_config, save_config, config_view, generate
from volume import (PhantomMissing, VolumeMissing, sources as volume_sources,
                    select as select_volume, load as load_volume,
                    meta as volume_meta, parse_slice, render)

ROOT = Path(__file__).resolve().parent
PORT = int(os.environ.get('STUDY_PORT','8766'))
DATA = ROOT/'data'; DATA.mkdir(exist_ok=True)
VOLUME_DIR = Path(os.environ.get('STUDY_VOLUME_DIR', 'E:/datasets/NSCLC-Radiomics/LUNG1-001/'))
STORE = Store(os.environ.get('STUDY_DB',str(DATA/'learning.sqlite3')))
AI_CONFIG = Path(os.environ.get('STUDY_AI_CONFIG',str(DATA/'ai-config.local.json')))

def literature(query):
    # Only this fixed public literature API is contacted; no arbitrary URL fetch.
    params = urlencode({'query':query,'format':'json','pageSize':5,'resultType':'core'})
    request = Request('https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+params,headers={'User-Agent':'MedicalImagingStudy/1.0','Accept':'application/json'})
    with urlopen(request,timeout=18) as response:
        raw = response.read(4_000_001)
    if len(raw)>4_000_000: raise ValueError('资料响应过大，请缩小查询')
    payload = json.loads(raw)
    results=[]
    for item in payload.get('resultList',{}).get('result',[]):
        abstract = unescape(re.sub('<[^>]+>',' ',item.get('abstractText','')))
        source=item.get('source','MED');id=item.get('id','')
        results.append({'title':item.get('title',''),'authors':item.get('authorString',''),'year':item.get('pubYear',''),'abstract':abstract,'url':f'https://europepmc.org/article/{source}/{id}','doi':item.get('doi','')})
    return {'provider':'Europe PMC','query':query,'total':payload.get('hitCount',0),'results':results}

class Handler(SimpleHTTPRequestHandler):
    def __init__(self,*args,**kwargs): super().__init__(*args,directory=str(ROOT),**kwargs)
    def json(self,status,payload):
        body=json.dumps(payload,ensure_ascii=False).encode()
        self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def png(self,body):
        self.send_response(200);self.send_header('Content-Type','image/png');self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
    def local(self,write=False):
        host=self.headers.get('Host','')
        if host not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'): raise PermissionError('仅接受本机访问')
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'): raise PermissionError('请在本地学习站内操作')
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
            if not write:
                if path=='/api/health': return self.json(200,{'ok':True,'storage':'SQLite','version':1})
                if path=='/api/volume/cases':
                    return self.json(200,{'cases':[source.listing() for source in volume_sources(DATA,VOLUME_DIR)]})
                if path=='/api/volume/meta':
                    source=select_volume(value('case') or 'phantom',DATA,VOLUME_DIR)
                    images,arrays,names=load_volume(source)
                    return self.json(200,volume_meta(source,images,arrays,names))
                if path=='/api/volume/slice':
                    source=select_volume(value('case') or 'phantom',DATA,VOLUME_DIR)
                    images,arrays,names=load_volume(source)
                    return self.png(render(arrays,names,*parse_slice(params,arrays[0].shape,source,names)))
                if path=='/api/notes': return self.json(200,{'notes':STORE.list(value('q'),value('kind'),value('status'))})
                if re.fullmatch('/api/notes/[0-9]+',path): return self.json(200,STORE.get(int(path.rsplit('/',1)[1])))
                if path=='/api/published': return self.json(200,{'articles':STORE.articles()})
                if path=='/api/export': return self.json(200,{'schema_version':1,'notes':STORE.list(),'articles':STORE.articles()})
                if path=='/api/ai-config': return self.json(200,config_view(read_config(AI_CONFIG)))
                if path=='/api/literature':
                    query=value('q').strip()
                    if not query or len(query)>300: raise ValueError('检索词需为 1–300 字符，推荐英文术语')
                    try: return self.json(200,literature(query))
                    except Exception: return self.json(502,{'error':'论文资料服务暂不可用。请稍后重试，或使用页面上的 PubMed 检索入口。'})
            else:
                data=self.body()
                if path=='/api/notes' and self.command=='POST':
                    note,duplicate=STORE.create(data);return self.json(200 if duplicate else 201,{'note':note,'duplicate':duplicate})
                if path=='/api/ai-config' and self.command=='POST':
                    return self.json(200,save_config(AI_CONFIG,data))
                if path=='/api/ai-draft' and self.command=='POST':
                    note_id=data.get('note_id')
                    if not isinstance(note_id,int) or isinstance(note_id,bool): raise ValueError('记录编号无效')
                    note=STORE.get(note_id)
                    if note['kind']!='confused': raise ValueError('仅支持不懂记录起草词条')
                    return self.json(200,generate(read_config(AI_CONFIG),note))
                match=re.fullmatch('/api/notes/([0-9]+)(/publish)?',path)
                if match and ((match[2] and self.command=='POST') or (not match[2] and self.command=='PATCH')):
                    return self.json(200,STORE.update(int(match[1]),data,bool(match[2])))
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
        target=(ROOT/unquote(urlsplit(self.path).path).lstrip('/')).resolve()
        if target==ROOT: self.path='/index.html';target=ROOT/'index.html'
        if not target.is_relative_to(ROOT) or target.is_relative_to(DATA) or any(part.startswith('.') for part in target.relative_to(ROOT).parts) or target.suffix.lower() not in ('.html','.css','.js','.json','.png','.jpg','.jpeg','.svg','.txt') or not target.is_file():
            return self.json(404,{'error':'文件不存在'})
        return super().do_GET()
    def do_HEAD(self): return self.json(405,{'error':'请使用 GET'})
    def do_POST(self): return self.dispatch(True)
    def do_PATCH(self): return self.dispatch(True)

if __name__=='__main__':
    print(f'Learning site: http://127.0.0.1:{PORT}/',flush=True)
    ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
