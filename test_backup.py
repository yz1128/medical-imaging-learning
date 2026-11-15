"""Tests for versioned learning-data snapshots, restore, and progress."""

from __future__ import annotations

import copy
import http.client
import json
import tempfile
import unittest
from pathlib import Path

import study_backup
from study_store import Store
from test_study import start_test_server, stop_test_server


class ProgressTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "learning.sqlite3"
        self.store = Store(self.path)

    def tearDown(self):
        self.temp.cleanup()

    def test_progress_requires_a_valid_course_and_status(self):
        self.assertEqual(self.store.progress(), [])
        saved = self.store.set_progress("1.1", "in_progress")
        self.assertEqual(saved["status"], "in_progress")
        self.store.set_progress("1.1", "completed")
        self.assertEqual(self.store.progress()[0]["status"], "completed")
        self.store.set_progress("1.1", "not_started")
        self.assertEqual(self.store.progress(), [])
        with self.assertRaises(ValueError):
            self.store.set_progress("1.10", "in_progress")
        with self.assertRaises(ValueError):
            self.store.set_progress("1.1", "done")

    def test_snapshot_contains_progress_but_no_ai_config(self):
        self.store.set_progress("2.3", "completed")
        snapshot = self.store.snapshot()
        self.assertEqual(snapshot["schema_version"], 2)
        self.assertEqual(snapshot["progress"], [
            {"course_id": "2.3", "status": "completed",
             "updated_at": snapshot["progress"][0]["updated_at"]},
        ])
        serialized = json.dumps(snapshot, ensure_ascii=False)
        self.assertNotIn("private-test-key", serialized)
        self.assertNotIn("ai_config", serialized)


class RestoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = Store(self.root / "source.sqlite3")
        note, _ = self.source.create({
            "kind": "confused", "text": "测试术语", "page": "panorama.html",
            "section": "case-segmentation", "context": "上下文",
        })
        self.source.update(note["id"], {
            "title": "测试词条", "content": "定义与例子",
            "sources": [{"title": "原始论文", "url": "https://arxiv.org/abs/1505.04597"}],
        }, True)
        self.source.set_progress("1.1", "completed")
        self.snapshot = self.source.snapshot()

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip_preserves_notes_articles_events_and_progress(self):
        target = self.root / "restored.sqlite3"
        Store.restore_snapshot(self.snapshot, target)
        restored = Store(target)
        self.assertEqual(len(restored.list()), 1)
        self.assertEqual(restored.list()[0]["content"], "定义与例子")
        self.assertEqual(len(restored.articles()), 1)
        self.assertEqual(restored.progress()[0]["course_id"], "1.1")
        self.assertEqual(restored.get(restored.list()[0]["id"])["history"][0]["action"], "created")

    def test_non_empty_target_is_rejected_without_force(self):
        target = self.root / "occupied.sqlite3"
        existing = Store(target)
        existing.create({"kind": "deep", "text": "原有内容", "page": "panorama.html"})
        with self.assertRaises(ValueError):
            Store.restore_snapshot(self.snapshot, target)
        self.assertEqual(len(Store(target).list()), 1)

    def test_force_restore_replaces_existing_data(self):
        target = self.root / "forced.sqlite3"
        existing = Store(target)
        existing.create({"kind": "deep", "text": "旧内容", "page": "panorama.html"})
        Store.restore_snapshot(self.snapshot, target, overwrite=True)
        restored = Store(target)
        self.assertEqual([note["text"] for note in restored.list()], ["测试术语"])

    def test_invalid_relation_rolls_back_existing_data(self):
        broken = copy.deepcopy(self.snapshot)
        broken["articles"][0]["note_id"] = 9999
        target = self.root / "rollback.sqlite3"
        existing = Store(target)
        existing.create({"kind": "deep", "text": "保留我", "page": "panorama.html"})
        with self.assertRaises(ValueError):
            Store.restore_snapshot(broken, target, overwrite=True)
        self.assertEqual([note["text"] for note in Store(target).list()], ["保留我"])

    def test_failed_restore_removes_a_new_target(self):
        broken = copy.deepcopy(self.snapshot)
        broken["events"][0]["note_id"] = 9999
        target = self.root / "new-failed.sqlite3"
        with self.assertRaises(ValueError):
            Store.restore_snapshot(broken, target)
        self.assertFalse(target.exists())

    def test_validate_rejects_missing_format_and_bad_schema(self):
        with self.assertRaises(ValueError):
            Store.validate_snapshot({"notes": [], "articles": [], "events": []})
        with self.assertRaises(ValueError):
            Store.validate_snapshot({"format": "medical-imaging-learning-backup",
                                     "schema_version": 99, "notes": [], "articles": [], "events": []})


class BackupCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.db = self.root / "source.sqlite3"
        store = Store(self.db)
        note, _ = store.create({"kind": "confused", "text": "备份术语", "page": "panorama.html"})
        store.set_progress("3.2", "in_progress")
        self.note_id = note["id"]
        self.out = self.root / "backup.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_export_verify_and_restore(self):
        exported = study_backup.export(self.db, self.out)
        self.assertEqual(exported["notes"], 1)
        self.assertEqual(exported["progress"], 1)
        self.assertEqual(study_backup.verify(self.out)["notes"], 1)
        target = self.root / "restored.sqlite3"
        restored = study_backup.restore(target, self.out, False)
        self.assertEqual(restored["notes"], 1)
        self.assertEqual(Store(target).progress()[0]["course_id"], "3.2")


class ProgressApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.db = Path(cls.temp.name) / "api.sqlite3"
        cls.httpd, cls.thread = start_test_server(cls.db, Path(cls.temp.name))

    @classmethod
    def tearDownClass(cls):
        stop_test_server(cls.httpd, cls.thread)
        cls.temp.cleanup()

    def request(self, method, path, payload=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.httpd.server_port)
        headers = {"X-Study-Client": "study-notes-v1"}
        body = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(payload)
        conn.request(method, path, body, headers)
        response = conn.getresponse()
        data = json.loads(response.read())
        conn.close()
        return response.status, data

    def test_progress_api_and_export(self):
        status, data = self.request("GET", "/api/progress")
        self.assertEqual(status, 200)
        self.assertEqual(data["progress"], [])
        status, data = self.request("POST", "/api/progress/1.1", {"status": "completed"})
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "completed")
        status, data = self.request("GET", "/api/progress")
        self.assertEqual(data["progress"][0]["course_id"], "1.1")
        status, data = self.request("GET", "/api/export")
        self.assertEqual(status, 200)
        self.assertEqual(data["progress"][0]["status"], "completed")

    def test_invalid_progress_is_rejected(self):
        status, data = self.request("POST", "/api/progress/1.1", {"status": "done"})
        self.assertEqual(status, 400)
        self.assertIn("进度状态", data["error"])
        status, _ = self.request("POST", "/api/progress/1.10", {"status": "completed"})
        self.assertEqual(status, 404)


if __name__ == "__main__":
    unittest.main()
