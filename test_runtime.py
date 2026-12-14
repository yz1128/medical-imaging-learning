"""Runtime checks for the local study API using isolated data."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Barrier
import unittest
from unittest.mock import patch

import nibabel as nib
import numpy as np
from PIL import Image

import server
import site_catalog
import study_api
import volume


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        env = patch.dict(os.environ, STUDY_DATA=temp.name,
                         STUDY_DB=str(self.root / 'test.sqlite3'),
                         STUDY_AI_CONFIG=str(self.root / 'test.json'),
                         STUDY_VOLUME_DIR=str(self.root / 'cases'))
        env.start()
        self.addCleanup(env.stop)
        self.state = server.create_state()
        self.store = self.state.store

    def test_server_import_defers_imaging_libraries(self):
        code = ('import sys, server; '
                'print(sorted({"numpy", "nibabel", "PIL.Image"}.intersection(sys.modules)))')
        loaded = subprocess.check_output([sys.executable, '-B', '-c', code],
                                         cwd=Path(server.__file__).parent, text=True)
        self.assertEqual(loaded.strip(), '[]')

    def test_update_returns_committed_history_on_one_connection(self):
        note, _ = self.store.create(dict(kind='deep', text='A', page='index.html'))
        other, _ = self.store.create(dict(kind='deep', text='B', page='index.html'))
        self.store.update(other['id'], {'remark': 'B'})
        with patch.object(self.store, 'connect', wraps=self.store.connect) as connect:
            result = self.store.update(note['id'], {'remark': 'A'})
            self.assertEqual(connect.call_count, 1)
        self.assertEqual(result, self.store.get(note['id']))
        self.assertEqual([e['action'] for e in result['history']], ['created', 'researching'])
        with self.store.connect() as db:
            plan = db.execute('EXPLAIN QUERY PLAN SELECT action,created_at FROM events '
                              'WHERE note_id=? ORDER BY id', (note['id'],)).fetchone()
            self.assertIn('SEARCH events', plan['detail'])

    def test_failed_publication_rolls_back_note_article_and_history(self):
        note, _ = self.store.create(dict(kind='confused', text='A', page='index.html'))
        before = self.store.get(note['id'])
        with self.store.connect() as db:
            db.execute("CREATE TRIGGER reject_event BEFORE INSERT ON events "
                       "BEGIN SELECT RAISE(ABORT, 'event rejected'); END")
        with self.assertRaisesRegex(sqlite3.IntegrityError, 'event rejected'):
            self.store.update(note['id'], dict(title='A', content='B',
                              sources=[{'url': 'https://example.org/'}]), publish=True)
        self.assertEqual(self.store.get(note['id']), before)
        self.assertEqual(self.store.articles(), [])

    def test_progress_checks_catalog_once_per_request(self):
        with patch.object(site_catalog, '_load_json', wraps=site_catalog._load_json) as read:
            status, result = study_api.dispatch(self.state, 'POST', '/api/progress/1.1',
                                                {}, {'status': 'completed'})
            self.assertEqual((status, result['status']), (200, 'completed'))
            self.assertEqual(read.call_count, 1)
        with self.assertRaisesRegex(ValueError, '课程编号无效'):
            self.store.set_progress('missing', 'completed')
        self.assertEqual(study_api.dispatch(self.state, 'POST', '/api/progress/missing',
                                            {}, {'status': 'completed'}), study_api.NOT_FOUND)

    def test_concurrent_requests_share_one_volume_until_eviction(self):
        self.addCleanup(volume.load.cache_clear)
        mask = np.zeros((8, 8, 4), dtype=np.uint8)
        mask[1, 2, 3] = 2
        for name, data in [('phantom', mask), ('phantom_mask', mask), ('phantom_pred', mask * 2)]:
            nib.save(nib.Nifti1Image(data, np.eye(4)), self.root / (name + '.nii.gz'))
        barrier = Barrier(4)

        def request():
            return study_api.volume_response(self.state, '/api/volume/meta', {})

        def simultaneous_request(_):
            barrier.wait(timeout=10)
            return request()

        with patch.object(nib, 'load', wraps=nib.load) as read, \
                patch.object(study_api, 'meta', wraps=volume.meta) as calculate:
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(simultaneous_request, range(4)))
            self.assertEqual(read.call_count, 3)
            self.assertEqual(calculate.call_count, 1)
        self.assertTrue(all(item == results[0] for item in results))
        status, body = results[0]
        self.assertEqual((status, body['lesion_voxels'], body['dice']), (200, 1, 1.0))
        body['shape'][0] = -1
        self.assertEqual(request()[1]['shape'], [8, 8, 4])
        volume.load.cache_clear()
        nib.save(nib.Nifti1Image(mask * 0, np.eye(4)), self.root / 'phantom_mask.nii.gz')
        self.assertEqual(request()[1]['lesion_voxels'], 0)

    def test_render_preserves_window_overlay_and_source_pixels(self):
        ct = np.array([[-1000, -160, 0], [40, 240, 1000]], dtype=np.int16)[:, :, None]
        mask = np.array([[0, 1, -1], [1, 0, 0]], dtype=np.int16)[:, :, None]
        ct.flags.writeable = mask.flags.writeable = False
        gray = np.array([[255, 102], [255, 0], [127, 0]], dtype=np.uint8)
        expected = np.repeat(gray[:, :, None], 3, axis=2)
        for overlay in ('none', 'mask'):
            if overlay == 'mask':
                expected[0, 1], expected[1, 1], expected[2, 0] = (42, 182, 179), (0, 139, 136), (53, 192, 189)
            png = volume.render([ct, mask], ('mask',), 'axial', 0, 400, 40, overlay, (1, 1, 1))
            with Image.open(BytesIO(png)) as image:
                self.assertEqual(image.mode, 'RGB')
                np.testing.assert_array_equal(np.asarray(image), expected)


if __name__ == '__main__':
    unittest.main()
