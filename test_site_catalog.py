import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ai_draft import format_draft, reader_track, system_prompt
from site_catalog import is_page, page_names
from study_store import Store

ROOT = Path(__file__).resolve().parent


class SiteCatalogTests(unittest.TestCase):
    def test_catalog_covers_all_root_html(self):
        expected = {path.name for path in ROOT.glob('*.html') if path.is_file()}
        self.assertEqual(page_names(), expected)
        self.assertIn('viewer.html', page_names())
        self.assertIn('direction-courses.html', page_names())

    def test_accepts_public_pages_and_anchors(self):
        for name in ('viewer.html', 'direction-courses.html', 'direction-segmentation-1-1.html',
                     'direction-segmentation-topics.html', 'direction-segmentation-foundation.html',
                     'direction-segmentation-appendix.html'):
            self.assertTrue(is_page(name), name)
            self.assertTrue(is_page(name + '#section-1'), name)

    def test_rejects_traversal_unknown_and_non_strings(self):
        for value in ('direction-nonexistent.html', '../index.html', 'direction-../secret.html',
                      'sub/index.html', '', '   ', None, 42, 'https://example.com',
                      '.hidden.html', 'page.html#x', 'C:/index.html'):
            self.assertFalse(is_page(value), repr(value))


class StoreCatalogTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = Store(Path(self.temp.name) / 'catalog.sqlite3')

    def tearDown(self):
        self.temp.cleanup()

    def test_store_accepts_viewer_and_real_lessons(self):
        for page in ('viewer.html', 'direction-courses.html',
                     'direction-segmentation-1-1.html',
                     'direction-segmentation-foundation.html'):
            note, duplicate = self.store.create({
                'kind': 'confused', 'text': '页面' + page, 'page': page,
                'section': 'lesson-content', 'context': '测试',
            })
            self.assertFalse(duplicate)
            self.assertEqual(self.store.get(note['id'])['page'], page)

    def test_store_rejects_unknown_and_traversal(self):
        for page in ('direction-nonexistent.html', '../index.html',
                     'direction-../secret.html', 'sub/index.html'):
            with self.assertRaises(ValueError):
                self.store.create({'kind': 'confused', 'text': '非法', 'page': page})


class AiPageTests(unittest.TestCase):
    def payload(self, where):
        return {
            'title': '测试术语', 'definition': '测试定义', 'why': '用于测试',
            'where': where, 'analogy': '像目录', 'numbers': [], 'unverified': [],
            'sources': [{'title': '来源', 'url': 'https://example.com/article'}],
        }

    def test_format_draft_accepts_real_pages_and_anchors(self):
        config = {'name': '测试', 'base_url': 'https://example.com/v1', 'model': 'm', 'key': 'k'}
        for where in ('viewer.html', 'direction-courses.html',
                      'direction-segmentation-1-1.html#lesson-content',
                      'direction-segmentation-foundation.html#section-0'):
            draft = format_draft(self.payload(where), config)
            self.assertIn(where, draft['content'])

    def test_format_draft_rejects_unknown_and_traversal(self):
        config = {'name': '测试', 'base_url': 'https://example.com/v1', 'model': 'm', 'key': 'k'}
        for where in ('direction-nonexistent.html', '../index.html', 'https://example.com'):
            with self.assertRaises(ValueError):
                format_draft(self.payload(where), config)

    def test_reader_track_follows_page(self):
        self.assertEqual(reader_track('direction-segmentation-1-1.html'), 'course')
        self.assertEqual(reader_track('direction-courses.html'), 'course')
        self.assertEqual(reader_track('roadmap.html'), 'practice')
        self.assertEqual(reader_track('glossary.html'), 'general')
        self.assertIn('影像专业大二', system_prompt('direction-segmentation-1-1.html'))
        self.assertIn('编程基础', system_prompt('roadmap.html'))


class ImportSafetyTests(unittest.TestCase):
    def test_import_server_does_not_create_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / 'should-not-exist.sqlite3'
            env = os.environ.copy()
            env['STUDY_DB'] = str(db)
            env['STUDY_AI_CONFIG'] = str(Path(tmp) / 'ai.json')
            result = subprocess.run([sys.executable, '-B', '-c', 'import server'],
                                    cwd=str(ROOT), env=env, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(db.exists())


if __name__ == '__main__':
    unittest.main()
