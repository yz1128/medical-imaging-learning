"""Local AI provider configuration and glossary draft generation."""
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
import json
import os

from study_store import Store


SYSTEM_PROMPT = """角色：给计算机专业大二学生解释医学影像术语，读者零医学基础。
输入：选中文字 text / 所在页面 page / 小节 section / 上下文 context。
只输出 JSON：{"title":"","definition":"","why":"","where":"","analogy":"","numbers":[{"value":"","source_url":""}],"unverified":[""],"sources":[{"title":"","url":""}]}。
definition ≤ 40 字；why 说清不学它会在哪一步卡住；where 只能写本站真实存在的页面路径，不确定就留空；analogy 用日常物件，不用医学类比医学。
每个数值必须带 source_url；查不到就写“待核”，禁止估算、禁止生成年份、奖项、榜单分数、比例。
sources 至少一条、不得编造标题；宁缺勿造。只输出 JSON，不要解释、不要 Markdown 围栏。"""
PAGES = {'index.html', 'panorama.html', 'evolution.html', 'roadmap.html', 'glossary.html', 'library.html', 'direction-segmentation.html', 'direction-classification.html', 'direction-radiomics.html', 'direction-prognosis.html', 'direction-domain-generalization.html'}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def provider_url(value):
    if not isinstance(value, str) or len(value) > 1000:
        raise ValueError('接口地址无效')
    parsed = urlsplit(value.strip().rstrip('/'))
    if parsed.username or parsed.password or parsed.query or parsed.fragment or not parsed.hostname:
        raise ValueError('接口地址无效')
    if parsed.scheme != 'https' and not (parsed.scheme == 'http' and parsed.hostname in ('localhost', '127.0.0.1')):
        raise ValueError('接口地址须为 HTTPS，或本机 HTTP')
    return value.strip().rstrip('/')


def config_view(config):
    return {key: config.get(key, '') for key in ('name', 'base_url', 'model')} | {'has_key': bool(config.get('key'))}


def read_config(path):
    path = Path(path)
    if not path.exists():
        return {}
    with path.open(encoding='utf-8') as file:
        return json.load(file)


def save_config(path, data):
    path = Path(path)
    old = read_config(path)
    name = Store.string(data.get('name', ''), 100, True)
    base_url = provider_url(data.get('base_url', ''))
    model = Store.string(data.get('model', ''), 200, True)
    key = Store.string(data.get('key', '') or old.get('key', ''), 2000, True)
    config = {'name': name, 'base_url': base_url, 'model': model, 'key': key}
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + '.tmp')
    with temp.open('w', encoding='utf-8') as file:
        json.dump(config, file, ensure_ascii=False)
    if os.name != 'nt':
        os.chmod(temp, 0o600)
    os.replace(temp, path)
    return config_view(config)


def _string(value, name, limit=1000):
    if not isinstance(value, str) or len(value) > limit:
        raise ValueError(f'AI 返回的 {name} 格式无效')
    return value.strip()


def format_draft(payload, config):
    if not isinstance(payload, dict):
        raise ValueError('AI 返回内容不是 JSON 对象')
    title = _string(payload.get('title'), 'title', 300)
    definition = _string(payload.get('definition'), 'definition', 40)
    why = _string(payload.get('why'), 'why', 4000)
    where = _string(payload.get('where'), 'where', 200)
    analogy = _string(payload.get('analogy'), 'analogy', 4000)
    if not title or not definition or not why or not analogy or (where and where.split('#', 1)[0] not in PAGES):
        raise ValueError('AI 返回词条字段不完整或页面路径无效')
    numbers = payload.get('numbers', [])
    unverified = payload.get('unverified', [])
    if not isinstance(numbers, list) or not isinstance(unverified, list) or len(numbers) > 20 or len(unverified) > 20:
        raise ValueError('AI 返回数值字段格式无效')
    number_parts = []
    for item in numbers:
        if not isinstance(item, dict):
            raise ValueError('AI 返回数值字段格式无效')
        value = _string(item.get('value'), '数值', 200)
        url = Store.sources([{'title': '数值来源', 'url': item.get('source_url', '')}])[0]['url']
        number_parts.append(f'{value}（{url}）')
    unverified = [_string(item, '待核项', 200) for item in unverified]
    raw_sources = payload.get('sources')
    if not isinstance(raw_sources, list) or not raw_sources or any(not isinstance(item, dict) or not _string(item.get('title'), '来源标题', 500) for item in raw_sources):
        raise ValueError('AI 未返回有效来源，请手动核对和编写')
    for index, item in enumerate(raw_sources, 1):
        if not isinstance(item.get("url"), str) or not item["url"].strip():
            raise ValueError(f"第 {index} 条来源缺少 URL")
    sources = Store.sources(raw_sources)
    content = (f'**一句话定义**：{definition}\n\n**为什么重要**：{why}\n\n'
               f'**在哪用到**：{where}\n\n**生活化对照**：{analogy}\n\n'
               f'**数值**：{"｜".join(number_parts)}｜待核项：{"，".join(unverified)}')
    if len(content) > 30000:
        raise ValueError('AI 草稿过长')
    return {'title': title, 'content': content, 'sources': sources}


def generate(config, note):
    if not config.get('key'):
        raise ValueError('未配置 AI 供应商')
    endpoint = provider_url(config['base_url']) + '/chat/completions'
    body = json.dumps({'model': config['model'], 'temperature': 0,
                       'messages': [{'role': 'system', 'content': SYSTEM_PROMPT},
                                    {'role': 'user', 'content': json.dumps({key: note[key] for key in ('text', 'page', 'section', 'context')}, ensure_ascii=False)}]}, ensure_ascii=False).encode()
    request = Request(endpoint, data=body, headers={'Authorization': 'Bearer ' + config['key'], 'Content-Type': 'application/json', 'Accept': 'application/json'}, method='POST')
    try:
        with build_opener(NoRedirect).open(request, timeout=60) as response:
            raw = response.read(100_001)
        if len(raw) > 100_000:
            raise ValueError('AI 响应过大')
        result = json.loads(raw)
        content = result['choices'][0]['message']['content']
        return format_draft(json.loads(content), config)
    except (HTTPError, URLError, TimeoutError, KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
        raise ValueError('AI 服务未返回有效草稿，请检查配置或稍后重试') from error
