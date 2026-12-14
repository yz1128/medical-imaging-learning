import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'

const source = readFileSync(new URL('../../dist/learning.js', import.meta.url), 'utf8')
const key = 'medical-imaging-course-progress'

function makeDom(url = 'http://example.com/', beforeEval = () => {}, body = `
    <div class="lesson-progress" data-course-progress data-course-id="1.1">
      <span class="lesson-progress-status">未标记</span>
      <button type="button" data-progress-status="in_progress">学习中</button>
      <button type="button" data-progress-status="completed">已完成</button>
      <button type="button" data-progress-status="not_started">清除</button>
    </div>
    <span data-course-progress-badge="1.1">未标记</span>`) {
  const dom = new JSDOM(`<!doctype html><header></header><main>${body}</main>`,
    { url, runScripts: 'outside-only', pretendToBeVisual: true })
  beforeEval(dom.window)
  dom.window.eval(source)
  return dom
}

const tick = () => new Promise(resolve => setTimeout(resolve, 20))

test('progress falls back to localStorage when the local service is absent', async () => {
  const dom = makeDom()
  const { document } = dom.window
  document.querySelector('[data-progress-status="completed"]').click()
  await tick()
  assert.equal(document.querySelector('.lesson-progress-status').textContent, '学习进度：已完成')
  assert.equal(document.querySelector('[data-course-progress-badge]').textContent, '已完成')
  assert.equal(JSON.parse(dom.window.localStorage.getItem(key))['1.1'], 'completed')

  document.querySelector('[data-progress-status="not_started"]').click()
  await tick()
  assert.equal(document.querySelector('.lesson-progress-status').textContent, '学习进度：未标记')
  assert.equal(JSON.parse(dom.window.localStorage.getItem(key))['1.1'], undefined)
})

test('course map continues at the first unfinished lesson', async () => {
  const body = `
    <section data-continue-learning>
      <p data-continue-copy>按课程顺序继续。</p>
      <a data-continue-link href="direction-segmentation-1-1.html">从 1.1 开始</a>
    </section>
    <a data-course-link data-course-id="1.1" data-course-title="全身分割"
       href="direction-segmentation-1-1.html">1.1 全身分割</a>
    <a data-course-link data-course-id="1.2" data-course-title="病灶分割"
       href="direction-segmentation-1-2.html">1.2 病灶分割</a>
    <a data-course-link data-course-id="2.1" data-course-title="分类基础"
       href="direction-classification-2-1.html">2.1 分类基础</a>`
  const dom = makeDom('http://example.com/', window => {
    window.localStorage.setItem(key, JSON.stringify({ '1.1': 'completed' }))
  }, body)
  await tick()
  const { document } = dom.window
  const link = document.querySelector('[data-continue-link]')
  assert.equal(link.getAttribute('href'), 'direction-segmentation-1-2.html')
  assert.match(link.textContent, /继续学习 1\.2 病灶分割/)
  assert.match(document.querySelector('[data-continue-copy]').textContent, /第一门尚未标记完成/)
})

test('an in-progress course takes precedence in the continue card', async () => {
  const body = `
    <section data-continue-learning>
      <p data-continue-copy>按课程顺序继续。</p>
      <a data-continue-link href="direction-segmentation-1-1.html">从 1.1 开始</a>
    </section>
    <a data-course-link data-course-id="1.1" data-course-title="全身分割"
       href="direction-segmentation-1-1.html">1.1 全身分割</a>
    <a data-course-link data-course-id="1.2" data-course-title="病灶分割"
       href="direction-segmentation-1-2.html">1.2 病灶分割</a>`
  const dom = makeDom('http://example.com/', window => {
    window.localStorage.setItem(key, JSON.stringify({ '1.2': 'in_progress' }))
  }, body)
  await tick()
  const { document } = dom.window
  const link = document.querySelector('[data-continue-link]')
  assert.equal(link.getAttribute('href'), 'direction-segmentation-1-2.html')
  assert.match(document.querySelector('[data-continue-copy]').textContent, /学习中/)
})

test('progress reads and writes the server API when running locally', async () => {
  const calls = []
  let serverStatus = 'in_progress'
  const dom = makeDom('http://127.0.0.1:8766/direction-segmentation-1-1.html', window => {
    window.fetch = async (url, options = {}) => {
      calls.push({ url, options })
      if (url === '/api/published') return {
        ok: true, headers: { get: () => 'application/json' }, json: async () => ({ articles: [] }),
      }
      if (String(url).endsWith('/api/progress') && (!options.method || options.method === 'GET')) {
        return {
          ok: true,
          headers: { get: () => 'application/json' },
          json: async () => ({ progress: [{ course_id: '1.1', status: serverStatus }] }),
        }
      }
      serverStatus = JSON.parse(options.body).status
      return {
        ok: true,
        headers: { get: () => 'application/json' },
        json: async () => ({ course_id: '1.1', status: serverStatus }),
      }
    }
  })
  await tick()
  assert.equal(dom.window.document.querySelector('.lesson-progress-status').textContent, '学习进度：学习中')
  dom.window.document.querySelector('[data-progress-status="completed"]').click()
  await tick()
  const post = calls.find(call => call.options.method === 'POST')
  assert.equal(post.url, '/api/progress/1.1')
  assert.equal(JSON.parse(post.options.body).status, 'completed')
  assert.equal(dom.window.document.querySelector('.lesson-progress-status').textContent, '学习进度：已完成')
  assert.equal(calls.filter(call => call.url === '/api/progress').length, 1)
  dom.window.close()
})

test('an older progress snapshot keeps other courses without undoing a save or clear', async t => {
  for (const status of ['completed', 'not_started']) {
    let resolveSnapshot
    const snapshot = new Promise(resolve => { resolveSnapshot = resolve })
    const dom = makeDom('http://localhost:8766/', window => {
      window.fetch = async (url, options = {}) => ({
        ok: true,
        headers: { get: () => 'application/json' },
        json: async () => {
          if (url === '/api/published') return { articles: [] }
          if (options.method === 'POST') return { course_id: '1.1', status: JSON.parse(options.body).status }
          return snapshot
        },
      })
    })
    t.after(() => dom.window.close())
    const { document, localStorage } = dom.window
    const button = document.querySelector(`[data-progress-status="${status}"]`)
    button.click()
    await tick()
    assert.equal(button.disabled, false)
    resolveSnapshot({ progress: [
      { course_id: '1.1', status: 'in_progress' },
      { course_id: '1.2', status: 'completed' },
    ] })
    await tick()
    assert.equal(button.getAttribute('aria-pressed'), 'true')
    const cache = JSON.parse(localStorage.getItem(key))
    assert.equal(cache['1.1'], status === 'not_started' ? undefined : status)
    assert.equal(cache['1.2'], 'completed')
  }
})

test('the completed map uses the actual course count and links to the project', async t => {
  const body = readFileSync(new URL('../../dist/direction-courses.html', import.meta.url), 'utf8')
  const dom = makeDom('https://example.org/', window => {
    const links = [...window.document.querySelectorAll('[data-course-link]')]
    window.localStorage.setItem(key, JSON.stringify(Object.fromEntries(
      links.map(link => [link.dataset.courseId, 'completed'])
    )))
  }, body)
  t.after(() => dom.window.close())
  await tick()
  const { document } = dom.window
  const count = document.querySelectorAll('[data-course-link]').length
  assert.ok(count > 0)
  assert.ok(document.querySelector('[data-continue-copy]').textContent.includes(String(count)))
  assert.equal(document.querySelector('[data-continue-link]').getAttribute('href'), 'roadmap.html#first-project')
})
