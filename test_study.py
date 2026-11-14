import unittest
import tempfile
from pathlib import Path
from study_store import Store
from ai_draft import save_config, read_config, format_draft, generate
from unittest.mock import patch
import json
import http.client
import threading
from http.server import ThreadingHTTPServer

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
        with patch.object(server,'STORE',self.store):
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
            with patch.object(server,'PORT',httpd.server_port):
                thread=threading.Thread(target=httpd.serve_forever,daemon=True)
                thread.start()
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
                    httpd.shutdown()
                    httpd.server_close()
                    thread.join()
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
        with patch.object(server,'STORE',self.store):
            httpd=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
            with patch.object(server,'PORT',httpd.server_port):
                thread=threading.Thread(target=httpd.serve_forever,daemon=True)
                thread.start()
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
                    httpd.shutdown()
                    httpd.server_close()
                    thread.join()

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
        import server
        cls.httpd=ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        cls.port_patch=patch.object(server,'PORT',cls.httpd.server_port)
        cls.port_patch.start()
        cls.thread=threading.Thread(target=cls.httpd.serve_forever,daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join()
        cls.port_patch.stop()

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
        from server import DATA
        status,_,body=self.get('/api/volume/meta')
        self.assertEqual(status,200)
        data=json.loads(body)
        mask=np.asanyarray(nib.load(str(DATA/'phantom_mask.nii.gz')).dataobj)!=0
        pred=np.asanyarray(nib.load(str(DATA/'phantom_pred.nii.gz')).dataobj)!=0
        overlap=np.count_nonzero(mask & pred)
        self.assertEqual(data['lesion_voxels'],int(np.count_nonzero(mask)))
        self.assertAlmostEqual(data['lesion_volume_ml'],data['lesion_voxels']*np.prod(data['spacing'])/1000)
        self.assertAlmostEqual(data['dice'],2*overlap/(np.count_nonzero(mask)+np.count_nonzero(pred)))
        self.assertTrue(data['synthetic'])

    def test_volume_slice_is_png(self):
        status,headers,body=self.get('/api/volume/slice?axis=axial&index=30&ww=400&wl=40&overlay=mask')
        self.assertEqual(status,200)
        self.assertEqual(headers['Content-Type'],'image/png')
        self.assertTrue(body.startswith(b'\x89PNG\r\n\x1a\n'))

    def test_volume_cases_include_phantom_and_real_case(self):
        status,_,body=self.get('/api/volume/cases')
        self.assertEqual(status,200)
        cases=json.loads(body)['cases']
        self.assertEqual(cases[0],{'id':'phantom','label':'程序生成的体模','synthetic':True})
        self.assertIn({'id':'LUNG1-001','label':'LUNG1-001','synthetic':False},cases)
        self.assertEqual([case['id'] for case in cases[1:]],sorted(case['id'] for case in cases[1:]))

    def test_real_volume_meta_matches_roi_array(self):
        import nibabel as nib
        import numpy as np
        from server import VOLUME_DIR
        case_dir=VOLUME_DIR if (VOLUME_DIR/'ct.nii.gz').is_file() else VOLUME_DIR/'LUNG1-001'
        status,_,body=self.get('/api/volume/meta?case=LUNG1-001')
        self.assertEqual(status,200)
        data=json.loads(body)
        self.assertEqual(data['case'],'LUNG1-001')
        self.assertFalse(data['synthetic'])
        mask=nib.load(str(case_dir/'rt_GTV-1.nii.gz'))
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
            import server
            with patch.object(server,'VOLUME_DIR',Path(temporary)):
                status,_,body=self.get('/api/volume/meta?case=MISSING')
            self.assertEqual(status,503)
            self.assertIn('数据文件缺失',json.loads(body)['error'])

if __name__=='__main__':unittest.main()
