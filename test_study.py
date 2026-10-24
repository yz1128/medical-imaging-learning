import unittest
import tempfile
from pathlib import Path
from study_store import Store
from ai_draft import save_config, read_config, format_draft, generate
from unittest.mock import patch
import json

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
        self.assertIn('AI 草稿',draft['content'])
        self.assertEqual(self.store.get(note['id'])['status'],'pending')
        result['numbers']=[{'value':'50%','source_url':''}]
        with self.assertRaises(ValueError): format_draft(result,config)
        result['numbers']=[];result['sources']=[{'url':'https://example.com/article'}]
        with self.assertRaises(ValueError): format_draft(result,config)

if __name__=='__main__':unittest.main()
