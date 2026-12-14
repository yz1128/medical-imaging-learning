import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'

const app = readFileSync(new URL('../../static/app.js', import.meta.url), 'utf8')

function searchPage(t) {
  const dom = new JSDOM('<div class="nav-links"></div><main></main>', {
    url: 'file:///study/index.html', runScripts: 'outside-only'
  })
  const { window } = dom
  t.after(() => window.close())
  window.HTMLDialogElement.prototype.showModal = function () { this.open = true }
  window.HTMLDialogElement.prototype.close = function () { this.open = false }
  window.eval(app)
  return window
}

test('search loads once on demand and uses the latest input when the index arrives', t => {
  const window = searchPage(t)
  const { document } = window
  const scripts = () => document.querySelectorAll('script[src="search-index.js"]')
  assert.equal(scripts().length, 0)
  document.dispatchEvent(new window.KeyboardEvent('keydown', { key: '/' }))
  const input = document.querySelector('.search-dialog input')
  assert.equal(document.activeElement, input)
  assert.equal(scripts().length, 1)
  document.querySelector('.search-close').click()
  document.querySelector('.nav-search').click()
  for (const value of ['CT', 'Dice']) {
    input.value = value
    input.dispatchEvent(new window.Event('input'))
  }
  assert.equal(scripts().length, 1)
  window.eval(readFileSync(new URL('../../dist/search-index.js', import.meta.url), 'utf8'))
  scripts()[0].dispatchEvent(new window.Event('load'))
  assert.equal(document.querySelector('.search-result').getAttribute('href'), 'glossary.html#dice')
  document.querySelector('.search-close').click()
  document.querySelector('.nav-search').click()
  assert.equal(scripts().length, 1)
})

test('search retries a failed index load on reopening', t => {
  const window = searchPage(t)
  const { document } = window
  const open = document.querySelector('.nav-search')
  open.click()
  const failed = document.querySelector('script[src="search-index.js"]')
  failed.dispatchEvent(new window.Event('error'))
  assert.match(document.querySelector('.search-results').textContent, /重试/)
  document.querySelector('.search-close').click()
  open.click()
  const retry = document.querySelector('script[src="search-index.js"]')
  assert.ok(retry && retry !== failed)
})

test('search reports the full count and limits only the visible results', t => {
  const window = searchPage(t)
  const { document } = window
  window.SEARCH_INDEX = Array.from({ length: 32 }, (_, i) => ({
    title: 'CT ' + i, text: 'CT', url: 'index.html#' + i,
  }))
  const input = document.querySelector('.search-dialog input')
  input.value = 'ct'
  input.dispatchEvent(new window.Event('input'))
  assert.match(document.querySelector('.search-count').textContent, /32.*30/)
  assert.equal(document.querySelectorAll('.search-result').length, 30)
})

test('saved terms keep publication priority and stay searchable before or after index loading', async t => {
  const window = searchPage(t)
  const { document } = window
  const main = document.querySelector('main')
  main.innerHTML = '<ul><li><p>影像分割 Dice DICEplus <code>Dice</code> <a href="index.html">Dice</a> <a class="term-link">Dice</a></p></li></ul>'
  const articles = ['分割', '影像分割', 'Dice', 'DICE'].map((term, index) => ({
    id: index + 1, kind: 'glossary', title: '已收录' + index, term, content: '测试', sources: [],
  }))
  const setup = window.eval('(' + readFileSync(new URL('../../templates/learning/articles.js', import.meta.url), 'utf8') + ')')
  let scans = 0
  const walk = document.createTreeWalker.bind(document)
  document.createTreeWalker = (...args) => { scans++; return walk(...args) }
  const ready = new Promise((resolve, reject) => {
    window.addEventListener('study-ready', resolve, { once: true })
    setup({ api: async () => ({ articles }), toast: reject })
  })
  await ready
  assert.equal(scans, 1)
  assert.deepEqual([...main.querySelectorAll('button')].map(b => b.textContent), ['分割', 'Dice', 'Dice'])
  assert.equal(main.querySelector('code').innerHTML, 'Dice')
  assert.equal(main.querySelector('a').innerHTML, 'Dice')
  window.fetch = async () => ({ ok: false })
  main.querySelectorAll('button')[1].click()
  assert.equal(document.querySelector('.term-tip-more').getAttribute('href'), 'glossary.html#saved-3')
  document.querySelector('.nav-search').click()
  const input = document.querySelector('.search-dialog input')
  input.value = '已收录2'
  window.SEARCH_INDEX = []
  document.querySelector('script[src="search-index.js"]').dispatchEvent(new window.Event('load'))
  assert.equal(document.querySelector('.search-result').getAttribute('href'), 'glossary.html#saved-3')
  input.value = '后来收录'
  input.dispatchEvent(new window.Event('input'))
  assert.equal(document.querySelector('.search-result'), null)
  window.studySearchEntries.push({ title: '后来收录', text: '新增', url: 'glossary.html#saved-9' })
  window.dispatchEvent(new window.Event('study-ready'))
  assert.equal(document.querySelector('.search-result').getAttribute('href'), 'glossary.html#saved-9')
})

test('graph requests share one response and a failed load can be retried', async t => {
  const window = searchPage(t)
  let calls = 0
  const graph = { nodes: [], edges: [] }
  window.fetch = async () => ({ ok: ++calls > 1, json: async () => graph })
  assert.equal(await window.glossaryGraph(), null)
  const pending = window.glossaryGraph()
  assert.equal(window.glossaryGraph(), pending)
  assert.equal(await pending, graph)
  assert.equal(await window.glossaryGraph(), graph)
  assert.equal(calls, 2)
})

test('exact aliases lead to their glossary entry without changing the definition', () => {
  const dom = new JSDOM('<div class="nav-links"></div><main></main>', {
    url: 'http://localhost/index.html', runScripts: 'outside-only'
  })
  const { window } = dom
  try {
    window.SEARCH_INDEX = [
      { title: '示例', text: '衰减值', url: 'index.html', page: '总览' },
      { title: 'CT 值', aliases: ['衰减值'], text: '词条正文', url: 'glossary.html#attenuation', page: '术语词典' }
    ]
    window.eval(app)
    const input = window.document.querySelector('.search-dialog input')
    input.value = '衰减值'
    input.dispatchEvent(new window.Event('input'))
    const first = window.document.querySelector('.search-result')
    assert.equal(first.getAttribute('href'), 'glossary.html#attenuation')
    assert.equal(first.querySelector('p').textContent, '词条正文')
  } finally {
    window.close()
  }
})
