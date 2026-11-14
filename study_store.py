"""Persistent learning notes and reviewed articles; no third-party dependencies."""
import sqlite3
import json
import re
from contextlib import contextmanager
from datetime import datetime, timezone

def now():
    return datetime.now(timezone.utc).isoformat()

class Store:
    def __init__(self, path):
        self.path = str(path)
        with self.connect() as db:
            db.executescript('''
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS notes (
                  id INTEGER PRIMARY KEY, kind TEXT NOT NULL CHECK(kind IN ('confused','deep')),
                  text TEXT NOT NULL, page TEXT NOT NULL, section TEXT NOT NULL DEFAULT '',
                  context TEXT NOT NULL DEFAULT '', remark TEXT NOT NULL DEFAULT '',
                  status TEXT NOT NULL DEFAULT 'pending', title TEXT NOT NULL DEFAULT '',
                  content TEXT NOT NULL DEFAULT '', sources TEXT NOT NULL DEFAULT '[]',
                  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, published_at TEXT,
                  UNIQUE(kind,text,page,section));
                CREATE TABLE IF NOT EXISTS articles (
                  id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL UNIQUE REFERENCES notes(id),
                  kind TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL, sources TEXT NOT NULL,
                  created_at TEXT NOT NULL, updated_at TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS events (
                  id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL REFERENCES notes(id),
                  action TEXT NOT NULL, created_at TEXT NOT NULL);
            ''')
            if 'blocker' not in {row['name'] for row in db.execute('PRAGMA table_info(notes)')}:
                db.execute("ALTER TABLE notes ADD COLUMN blocker TEXT CHECK(blocker IN ('concept','formula','code'))")

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=15)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        try:
            with db:
                yield db
        finally:
            db.close()

    @staticmethod
    def decode(row):
        if row is None: return None
        result = dict(row)
        result['sources'] = json.loads(result['sources'])
        return result

    @staticmethod
    def string(value, limit, required=False):
        if not isinstance(value, str): raise ValueError('文字字段格式不正确')
        value = value.strip()
        if len(value) > limit: raise ValueError(f'文字不能超过 {limit} 字符')
        if required and not value: raise ValueError('请填写必要的文字内容')
        return value

    @classmethod
    def sources(cls, value):
        from urllib.parse import urlsplit
        if not isinstance(value, list) or len(value) > 20: raise ValueError('最多保存 20 条来源')
        sources = []
        for source in value:
            if not isinstance(source, dict): raise ValueError('来源格式不正确')
            url = cls.string(source.get('url', ''), 2000, True)
            parsed = urlsplit(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
                raise ValueError('来源必须是有效的 http/https 链接')
            sources.append({'title': cls.string(source.get('title', url), 500), 'url': url})
        return sources

    def create(self, data):
        kind = data.get('kind')
        if kind not in ('confused', 'deep'): raise ValueError('请选择不懂或深入')
        blocker = data.get('blocker')
        if blocker not in (None, 'concept', 'formula', 'code'):
            raise ValueError('blocker 只允许 concept、formula、code 或 null')
        text = self.string(data.get('text', ''), 2000, True)
        page = self.string(data.get('page', ''), 200)
        if page not in ('index.html','panorama.html','evolution.html','roadmap.html','glossary.html','library.html') and not re.fullmatch(r'direction-[a-z0-9-]+\.html', page):
            raise ValueError('未知来源页面')
        section = self.string(data.get('section', ''), 200)
        context = self.string(data.get('context', ''), 4000)
        stamp = now()
        with self.connect() as db:
            existing = db.execute('SELECT * FROM notes WHERE kind=? AND text=? AND page=? AND section=?', (kind,text,page,section)).fetchone()
            if existing: return self.decode(existing), True
            cursor = db.execute('INSERT INTO notes(kind,text,page,section,context,blocker,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?)', (kind,text,page,section,context,blocker,stamp,stamp))
            db.execute('INSERT INTO events(note_id,action,created_at) VALUES(?,?,?)',(cursor.lastrowid,'created',stamp))
            return self.decode(db.execute('SELECT * FROM notes WHERE id=?',(cursor.lastrowid,)).fetchone()), False

    def list(self, q='', kind='', status=''):
        query = 'SELECT n.*, a.id AS article_id FROM notes n LEFT JOIN articles a ON a.note_id=n.id WHERE 1=1'
        params = []
        if q:
            query += ' AND (instr(lower(n.text),lower(?))>0 OR instr(lower(n.title),lower(?))>0 OR instr(lower(n.content),lower(?))>0 OR instr(lower(n.remark),lower(?))>0)'
            params.extend([q]*4)
        if kind: query += ' AND n.kind=?'; params.append(kind)
        if status: query += ' AND n.status=?'; params.append(status)
        with self.connect() as db:
            return [self.decode(row) for row in db.execute(query+' ORDER BY n.updated_at DESC,n.id DESC',params)]

    def get(self, id):
        with self.connect() as db:
            row = db.execute('SELECT n.*,a.id AS article_id FROM notes n LEFT JOIN articles a ON a.note_id=n.id WHERE n.id=?',(id,)).fetchone()
            if not row: raise KeyError('记录不存在')
            result = self.decode(row)
            result['history'] = [dict(r) for r in db.execute('SELECT action,created_at FROM events WHERE note_id=? ORDER BY id',(id,))]
            return result

    def update(self, id, data, publish=False):
        stamp = now()
        with self.connect() as db:
            row = db.execute('SELECT * FROM notes WHERE id=?',(id,)).fetchone()
            if not row: raise KeyError('记录不存在')
            old = self.decode(row)
            title = self.string(data.get('title',old['title']),300,publish)
            content = self.string(data.get('content',old['content']),30000,publish)
            remark = self.string(data.get('remark',old['remark']),4000)
            sources = self.sources(data.get('sources',old['sources']))
            if publish and not sources: raise ValueError('收录前请至少添加一条已核对的来源')
            if not publish and old['status'] == 'published': raise ValueError('已收录内容请使用“更新收录”同步保存，避免词典与记录不一致')
            status = 'published' if publish else data.get('status','researching')
            if status not in ('pending','researching','published') or (not publish and status=='published'): raise ValueError('状态无效')
            serialized = json.dumps(sources,ensure_ascii=False)
            db.execute('UPDATE notes SET title=?,content=?,remark=?,sources=?,status=?,updated_at=?,published_at=? WHERE id=?',(title,content,remark,serialized,status,stamp,stamp if publish else old['published_at'],id))
            if publish:
                db.execute('INSERT INTO articles(note_id,kind,title,content,sources,created_at,updated_at) VALUES(?,?,?,?,?,?,?) ON CONFLICT(note_id) DO UPDATE SET title=excluded.title,content=excluded.content,sources=excluded.sources,updated_at=excluded.updated_at',(id,'glossary' if old['kind']=='confused' else 'deep',title,content,serialized,stamp,stamp))
            db.execute('INSERT INTO events(note_id,action,created_at) VALUES(?,?,?)',(id,'published' if publish else status,stamp))
        return self.get(id)

    def delete(self, id):
        with self.connect() as db:
            if not db.execute('SELECT 1 FROM notes WHERE id=?',(id,)).fetchone():
                raise KeyError('记录不存在')
            db.execute('DELETE FROM articles WHERE note_id=?',(id,))
            db.execute('DELETE FROM events WHERE note_id=?',(id,))
            db.execute('DELETE FROM notes WHERE id=?',(id,))

    def articles(self):
        with self.connect() as db:
            return [self.decode(r) for r in db.execute('SELECT a.*,n.text AS term,n.page,n.section FROM articles a JOIN notes n ON n.id=a.note_id ORDER BY a.updated_at DESC,a.id DESC')]
