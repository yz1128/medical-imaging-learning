import unittest
import tempfile
from pathlib import Path
from study_store import Store
from ai_draft import save_config, read_config, format_draft, generate
from unittest.mock import patch
import json
import http.client
import os
import threading
from http.server import ThreadingHTTPServer


def start_test_server(db_path, data_dir, *, volume_dir=None, port=0):
    """Start the real handler against an explicitly injected temporary state."""
    import server
    state = server.create_state(data_dir=data_dir, db_path=db_path,
                                ai_config=Path(data_dir) / 'ai.json',
                                volume_dir=volume_dir or (Path(data_dir) / 'volumes'),
                                port=port)
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), server.Handler)
    httpd.state = state
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, thread


def stop_test_server(httpd, thread):
    httpd.shutdown()
    httpd.server_close()
    thread.join()

class StudyTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.path=Path(self.temp.name)/'test.db';self.store=Store(self.path)
    def tearDown(self): self.temp.cleanup()
    def note(self,kind='confused'):
        return self.store.create({'text':'测试术语','kind':kind,'page':'panorama.html','section':'case-segmentation','context':'上下文'})[0]
    def publication(self):
        return {'title':'测试词条','content':'定义\n例子与局限','sources':[{'title':'原始论文','url':'https://arxiv.org/abs/1505.04597'}]}
    def test_selection_is_durable_and_duplicates_reuse(self):
        note=self.note();again,duplicate=self.store.create(note)
        self.assertTrue(duplicate);self.assertEqual(note['id'],again['id'])
        self.assertEqual(Store(self.path).get(note['id'])['context'],'上下文')
        self.assertNotEqual(self.note('deep')['id'],note['id'])

    def test_direction_lesson_selection_is_saved_with_section(self):
        for page in ('direction-segmentation.html', 'direction-segmentation-topics.html',
                     'direction-segmentation-1-1.html'):
            note, duplicate = self.store.create({
                'kind': 'confused', 'text': '边界误差', 'page': page,
                'section': 'lesson-content', 'context': 'HD95 的评价口径',
            })
            self.assertFalse(duplicate)
            self.assertEqual(Store(self.path).get(note['id'])['section'], 'lesson-content')
        with self.assertRaises(ValueError):
            self.store.create({'kind': 'confused', 'text': '非法路径',
                               'page': 'direction-../secret.html'})
    def test_publication_is_transactional_and_idempotent(self):
        note=self.note();bad=self.publication();bad['sources']=[]
        with self.assertRaises(ValueError): self.store.update(note['id'],bad,True)
        self.assertEqual(self.store.get(note['id'])['status'],'pending');self.assertFalse(self.store.articles())
        published=self.store.update(note['id'],self.publication(),True)
        self.assertEqual(published['status'],'published');self.assertIsNotNone(published['article_id'])
        data=self.publication();data['content']='更新后的定义'
        self.store.update(note['id'],data,True)
        self.assertEqual(len(self.store.articles()),1);self.assertEqual(self.store.articles()[0]['content'],'更新后的定义')
        with self.assertRaises(ValueError):self.store.update(note['id'],{'content':'未同步的草稿'})
    def test_deep_publication_and_filtering(self):
        note=self.note('deep');self.store.update(note['id'],self.publication(),True)
        self.assertEqual(self.store.articles()[0]['kind'],'deep')
        self.assertEqual(len(self.store.list('局限','deep','published')),1)
        self.assertEqual(self.store.list("' OR 1=1 --"),[])
        self.assertEqual(self.store.list(kind='confused'),[])
    def test_validation_does_not_allow_unsafe_sources_or_unknown_page(self):
        for url in ['javascript:alert(1)','file:///C:/test','https://user:pass@example.com']:
            with self.assertRaises(ValueError):self.store.sources([{'url':url}])
        with self.assertRaises(ValueError):self.store.create({'kind':'deep','text':'内容','page':'../x.html'})
        with self.assertRaises(ValueError):self.store.create({'kind':'other','text':'内容','page':'index.html'})
        with self.assertRaises(KeyError):self.store.get(999)
    def test_blocker_migration_and_invalid_http_value(self):
        import server
        first=self.note()
        Store(self.path)
        Store(self.path)
        self.assertIsNone(self.store.get(first['id'])['blocker'])
        tagged,_=self.store.create({'kind':'confused','text':'公式测试','page':'glossary.html','blocker':'formula'})
        self.assertEqual(self.store.list(q='公式测试')[0]['blocker'],'formula')
        self.assertEqual(tagged['kind'],'confused')
        httpd,thread=start_test_server(self.path,Path(self.temp.name))
        try:
            conn=http.client.HTTPConnection('127.0.0.1',httpd.server_port)
            payload=json.dumps({'kind':'confused','text':'非法标签','page':'glossary.html','blocker':'invalid'})
            conn.request('POST','/api/notes',payload,{'Content-Type':'application/json','X-Study-Client':'study-notes-v1'})
            response=conn.getresponse()
            body=json.loads(response.read())
            conn.close()
            self.assertEqual(response.status,400)
            self.assertIn('concept',body['error'])
            self.assertIn('formula',body['error'])
            self.assertIn('code',body['error'])
        finally:
            stop_test_server(httpd,thread)
    def test_delete_cascades_notes_articles_and_events(self):
        pending=self.note()
        published,_=self.store.create({'text':'删除测试已收录','kind':'confused','page':'panorama.html','section':'case-segmentation'})
        self.store.update(published['id'],self.publication(),True)
        self.assertIsNotNone(self.store.get(published['id'])['article_id'])
        self.store.delete(pending['id'])
        self.store.delete(published['id'])
        for note_id in (pending['id'],published['id']):
            with self.assertRaises(KeyError): self.store.get(note_id)
        self.assertFalse(any(article['note_id']==published['id'] for article in self.store.articles()))
        with self.store.connect() as db:
            remaining=db.execute('SELECT COUNT(*) FROM events WHERE note_id IN (?,?)',(pending['id'],published['id'])).fetchone()[0]
        self.assertEqual(remaining,0)
        with self.assertRaises(KeyError): self.store.delete(published['id'])

    def test_delete_http_requires_client_header_and_reports_missing(self):
        import server
        note,_=self.store.create({'text':'删除接口测试','kind':'confused','page':'panorama.html','section':'case-segmentation'})
        httpd,thread=start_test_server(self.path,Path(self.temp.name))
        try:
            def delete(headers=None):
                conn=http.client.HTTPConnection('127.0.0.1',httpd.server_port)
                conn.request('DELETE','/api/notes/%d'%note['id'],headers=headers or {})
                response=conn.getresponse()
                status,body=response.status,json.loads(response.read())
                conn.close()
                return status,body
            self.assertEqual(delete()[0],403)
            self.assertEqual(self.store.get(note['id'])['id'],note['id'])
            status,body=delete({'X-Study-Client':'study-notes-v1'})
            self.assertEqual(status,200)
            self.assertEqual(body,{'deleted':note['id']})
            with self.assertRaises(KeyError): self.store.get(note['id'])
            self.assertEqual(delete({'X-Study-Client':'study-notes-v1'})[0],404)
        finally:
            stop_test_server(httpd,thread)

    def request_local(self, httpd, method, path, data=None):
        conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port)
        try:
            conn.request(method, "/api/" + path, json.dumps(data) if data is not None else None,
                         {"Content-Type": "application/json", "X-Study-Client": "study-notes-v1"})
            response = conn.getresponse()
            return response.status, json.loads(response.read())
        finally:
            conn.close()

    def test_note_lifecycle_and_ai_routes(self):
        httpd, thread = start_test_server(self.path, Path(self.temp.name))
        self.addCleanup(stop_test_server, httpd, thread)
        def request(*args):
            return self.request_local(httpd, *args)
        self.assertEqual(request("GET", "health")[1]["storage"], "SQLite")
        data = {"text": "样本", "kind": "confused", "page": "index.html", "context": "例子"}
        status, payload = request("POST", "notes", data)
        self.assertEqual(status, 201)
        note = payload["note"]
        url = "notes/" + str(note["id"])
        self.assertTrue(request("POST", "notes", data)[1]["duplicate"])
        self.assertEqual(request("GET", url)[1]["id"], note["id"])
        self.assertEqual(len(request("GET", "notes?kind=confused")[1]["notes"]), 1)
        self.assertEqual(request("PATCH", url, {"remark": "复习"})[0], 200)
        self.assertEqual(request("POST", "ai-draft", {"note_id": True})[0], 400)
        config = dict(name="test", model="m", base_url="https://example.org/v1", key="test-only")
        self.assertEqual(request("POST", "ai-config", config)[0], 200)
        public = request("GET", "ai-config")[1]
        self.assertTrue(public["has_key"])
        self.assertNotIn("key", public)
        self.assertEqual(request("POST", url + "/publish", self.publication())[0], 200)
        self.assertEqual(len(request("GET", "published")[1]["articles"]), 1)
        self.assertEqual(len(request("GET", "export")[1]["notes"]), 1)
        self.assertEqual(request("GET", "unknown")[0], 404)

    def test_progress_http_and_restore_use_the_same_catalog(self):
        import site_catalog
        httpd, thread = start_test_server(self.path, Path(self.temp.name))
        self.addCleanup(stop_test_server, httpd, thread)
        def post(key):
            return self.request_local(httpd, "POST", "progress/" + key, {"status": "completed"})
        with patch.object(site_catalog, "_load_json", return_value={
                "schema_version": 1, "courses": [{"id": "1.10"}]}):
            self.assertEqual(post("1.10")[0], 200)
            self.assertEqual(post("1.1")[0], 404)
            snapshot = self.request_local(httpd, "GET", "export")[1]
            self.assertEqual(snapshot["progress"][0]["course_id"], "1.10")
            Store.validate_snapshot(snapshot)
        with self.assertRaises(ValueError):
            Store.validate_snapshot(snapshot)

    def test_static_server_only_exposes_dist(self):
        httpd, thread = start_test_server(self.path, Path(self.temp.name))
        try:
            conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port)
            conn.request("GET", "/index.html")
            response = conn.getresponse()
            body = response.read()
            conn.close()
            self.assertEqual(response.status, 200)
            self.assertIn("医学影像学习地图".encode(), body)
            for path in (
                "/server.py",
                "/content/courses.json",
                "/docs/taxonomy/01-spatial.md",
                "/data/learning.sqlite3",
            ):
                conn = http.client.HTTPConnection("127.0.0.1", httpd.server_port)
                conn.request("GET", path)
                response = conn.getresponse()
                response.read()
                conn.close()
                self.assertEqual(response.status, 404, path)
        finally:
            stop_test_server(httpd, thread)

    def test_ai_config_is_local_and_public_view_hides_key(self):
        path=Path(self.temp.name)/'ai-config.local.json'
        view=save_config(path,{'name':'测试供应商','base_url':'https://example.com/v1','model':'test-model','key':'private-test-key'})
        self.assertTrue(view['has_key']);self.assertNotIn('key',view)
        self.assertEqual(read_config(path)['key'],'private-test-key')
        save_config(path,{'name':'测试供应商','base_url':'https://example.com/v1','model':'new-model','key':''})
        self.assertEqual(read_config(path)['key'],'private-test-key')
        with self.assertRaises(ValueError):
            save_config(path,{'name':'测试','base_url':'http://example.com/v1','model':'m','key':'k'})
    def test_ai_draft_requires_sources_and_never_publishes(self):
        note=self.note();config={'name':'测试供应商','base_url':'https://example.com/v1','model':'test-model','key':'private-test-key'}
        result={'title':'测试术语','definition':'测试定义','why':'用于测试','where':'panorama.html','analogy':'像目录',
                'numbers':[],'unverified':['待核'],'sources':[{'title':'原始论文','url':'https://arxiv.org/abs/1505.04597'}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def read(self,*args): return json.dumps({'choices':[{'message':{'content':json.dumps(result)}}]}).encode()
        class Opener:
            def open(self,request,timeout):
                return Response()
        with patch('ai_draft.build_opener',return_value=Opener()):
            draft=generate(config,note)
        self.assertEqual(set(draft),{'title','content','sources'})
        self.assertNotIn('AI 草稿',draft['content'])
        self.assertTrue(draft['content'].startswith('**一句话定义**'))
        result['where']='panorama.html#directions'
        anchored=format_draft(result,config)
        self.assertIn('panorama.html#directions',anchored['content'])
        self.assertEqual(self.store.get(note['id'])['status'],'pending')
        result['numbers']=[{'value':'50%','source_url':''}]
        with self.assertRaises(ValueError): format_draft(result,config)
        result['numbers']=[];result['sources']=[{'url':'https://example.com/article'}]
        with self.assertRaises(ValueError): format_draft(result,config)

class VolumeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import numpy as np
        import nibabel as nib
        cls.temp=tempfile.TemporaryDirectory()
        cls.data_dir=Path(cls.temp.name)/'data';cls.data_dir.mkdir()
        cls.volume_dir=Path(cls.temp.name)/'volumes';cls.volume_dir.mkdir()
        cls.db=Path(cls.temp.name)/'volume.sqlite3'
        affine=np.diag([1.0,1.0,2.0,1.0])
        shape=(8,8,4)
        ct=np.zeros(shape,dtype=np.int16);ct[2:6,2:6,1:3]=100
        mask=np.zeros(shape,dtype=np.uint8);mask[3:5,3:5,1:3]=1
        pred=np.zeros(shape,dtype=np.uint8);pred[3:5,3:6,1:3]=1
        nib.save(nib.Nifti1Image(ct,affine),str(cls.data_dir/'phantom.nii.gz'))
        nib.save(nib.Nifti1Image(mask,affine),str(cls.data_dir/'phantom_mask.nii.gz'))
        nib.save(nib.Nifti1Image(pred,affine),str(cls.data_dir/'phantom_pred.nii.gz'))
        case_dir=cls.volume_dir/'CASE1';case_dir.mkdir()
        case_affine=np.diag([0.8,0.8,2.5,1.0])
        case_ct=np.zeros(shape,dtype=np.int16);case_ct[1:7,1:7,:]=50
        case_mask=np.zeros(shape,dtype=np.uint8);case_mask[2:5,2:5,1:4]=1
        nib.save(nib.Nifti1Image(case_ct,case_affine),str(case_dir/'ct.nii.gz'))
        nib.save(nib.Nifti1Image(case_mask,case_affine),str(case_dir/'rt_GTV-1.nii.gz'))
        cls.httpd,cls.thread=start_test_server(cls.db,cls.data_dir,volume_dir=cls.volume_dir)

    @classmethod
    def tearDownClass(cls):
        stop_test_server(cls.httpd,cls.thread)
        import volume
        volume.load.cache_clear()
        cls.temp.cleanup()

    def get(self,path):
        conn=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port)
        conn.request('GET',path)
        response=conn.getresponse()
        status,headers,body=response.status,response.headers,response.read()
        conn.close()
        return status,headers,body

    def test_volume_meta_is_self_consistent(self):
        import nibabel as nib
        import numpy as np
        status,_,body=self.get('/api/volume/meta')
        self.assertEqual(status,200)
        data=json.loads(body)
        mask=np.asanyarray(nib.load(str(self.data_dir/'phantom_mask.nii.gz')).dataobj)!=0
        pred=np.asanyarray(nib.load(str(self.data_dir/'phantom_pred.nii.gz')).dataobj)!=0
        overlap=np.count_nonzero(mask & pred)
        self.assertEqual(data['lesion_voxels'],int(np.count_nonzero(mask)))
        self.assertAlmostEqual(data['lesion_volume_ml'],data['lesion_voxels']*np.prod(data['spacing'])/1000)
        self.assertAlmostEqual(data['dice'],2*overlap/(np.count_nonzero(mask)+np.count_nonzero(pred)))
        self.assertTrue(data['synthetic'])

    def test_volume_slice_is_png(self):
        status,headers,body=self.get('/api/volume/slice?axis=axial&index=2&ww=400&wl=40&overlay=mask')
        self.assertEqual(status,200)
        self.assertEqual(headers['Content-Type'],'image/png')
        self.assertTrue(body.startswith(b'\x89PNG\r\n\x1a\n'))

    def test_volume_cases_include_phantom_and_case(self):
        status,_,body=self.get('/api/volume/cases')
        self.assertEqual(status,200)
        cases=json.loads(body)['cases']
        self.assertEqual(cases[0],{'id':'phantom','label':'程序生成的体模','synthetic':True})
        self.assertIn({'id':'CASE1','label':'CASE1','synthetic':False},cases)
        self.assertEqual([case['id'] for case in cases[1:]],sorted(case['id'] for case in cases[1:]))

    def test_case_volume_meta_matches_roi_array(self):
        import nibabel as nib
        import numpy as np
        status,_,body=self.get('/api/volume/meta?case=CASE1')
        self.assertEqual(status,200)
        data=json.loads(body)
        self.assertEqual(data['case'],'CASE1')
        self.assertFalse(data['synthetic'])
        mask=nib.load(str(self.volume_dir/'CASE1'/'rt_GTV-1.nii.gz'))
        count=int(np.count_nonzero(np.asanyarray(mask.dataobj)))
        gtv=next(roi for roi in data['rois'] if roi['name']=='GTV-1')
        self.assertEqual(gtv['voxels'],count)
        self.assertAlmostEqual(gtv['volume_ml'],count*float(np.prod(mask.header.get_zooms()[:3]))/1000,places=5)
        self.assertAlmostEqual(gtv['naive_ml'],count/1000)

    def test_volume_rejects_paths_and_reports_missing_files(self):
        for case,expected in [('..%2F..%2Fetc',400),('../../../Windows',400),('nonexistent',404)]:
            status,_,_=self.get('/api/volume/meta?case='+case)
            self.assertEqual(status,expected)
        with tempfile.TemporaryDirectory() as temporary:
            case_dir=Path(temporary)/'MISSING'
            case_dir.mkdir()
            (case_dir/'meta.json').write_text('{}',encoding='utf-8')
            old_volume_dir=self.httpd.state.volume_dir
            self.httpd.state.volume_dir=Path(temporary)
            try:
                status,_,body=self.get('/api/volume/meta?case=MISSING')
            finally:
                self.httpd.state.volume_dir=old_volume_dir
            self.assertEqual(status,503)
            self.assertIn('数据文件缺失',json.loads(body)['error'])


class RealVolumeIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=os.environ.get('STUDY_VOLUME_DIR')
        if not raw:
            raise unittest.SkipTest('设置 STUDY_VOLUME_DIR 指向含 ct.nii.gz 与 rt_*.nii.gz 的病例目录后运行')
        root=Path(raw)
        cls.case_dir=root if (root/'ct.nii.gz').is_file() else root/'LUNG1-001'
        if not (cls.case_dir/'ct.nii.gz').is_file() or not list(cls.case_dir.glob('rt_*.nii.gz')):
            raise AssertionError('STUDY_VOLUME_DIR 已设置，但未找到 ct.nii.gz / rt_*.nii.gz')
        cls.temp=tempfile.TemporaryDirectory()
        data_dir=Path(cls.temp.name)/'data';data_dir.mkdir()
        cls.httpd,cls.thread=start_test_server(Path(cls.temp.name)/'real.sqlite3',data_dir,
                                               volume_dir=cls.case_dir.parent)

    @classmethod
    def tearDownClass(cls):
        stop_test_server(cls.httpd,cls.thread)
        import volume
        volume.load.cache_clear()
        cls.temp.cleanup()

    def test_real_volume_meta_matches_roi_array(self):
        import nibabel as nib
        import numpy as np
        conn=http.client.HTTPConnection('127.0.0.1',self.httpd.server_port)
        conn.request('GET','/api/volume/meta?case='+self.case_dir.name)
        response=conn.getresponse();status=response.status;body=response.read();conn.close()
        self.assertEqual(status,200)
        data=json.loads(body)
        self.assertEqual(data['case'],self.case_dir.name)
        self.assertFalse(data['synthetic'])
        mask=nib.load(str(next(self.case_dir.glob('rt_GTV-1.nii.gz'))))
        count=int(np.count_nonzero(np.asanyarray(mask.dataobj)))
        gtv=next(roi for roi in data['rois'] if roi['name']=='GTV-1')
        self.assertEqual(gtv['voxels'],count)
        voxel_volume=float(abs(np.linalg.det(mask.affine[:3,:3])))
        self.assertAlmostEqual(gtv['volume_ml'],count*voxel_volume/1000,places=5)
        self.assertAlmostEqual(gtv['naive_ml'],count/1000)

if __name__=='__main__':unittest.main()
