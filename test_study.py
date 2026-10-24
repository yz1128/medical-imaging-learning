import unittest
import tempfile
from pathlib import Path
from study_store import Store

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

if __name__=='__main__':unittest.main()
