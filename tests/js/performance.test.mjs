import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'
import { boot, makeNote, setup } from './editor-harness.mjs'

test('library refresh inserts all 300 notes in one DOM update', async t => {
  const env = setup()
  t.after(() => env.window.close())
  const list = env.window.document.getElementById('note-list')
  const updates = []
  const observer = new env.window.MutationObserver(records => updates.push(...records))
  observer.observe(list, { childList: true })
  await boot(env, Array.from({ length: 300 }, (_, i) => makeNote(i + 1)))
  observer.disconnect()
  assert.equal(updates.length, 1)
  assert.equal(updates[0].addedNodes.length, 300)
  assert.equal(list.querySelectorAll('.note-row').length, 300)
})

test('viewer requests the last slider position once per frame and switches axes immediately', async t => {
  const read = file => readFileSync(new URL('../../' + file, import.meta.url), 'utf8')
  const { window } = new JSDOM(read('pages/viewer.html'), {
    url: 'http://localhost:8766/viewer.html', runScripts: 'outside-only',
  })
  t.after(() => window.close())
  const frames = new Map()
  let id = 0
  window.requestAnimationFrame = fn => { frames.set(++id, fn); return id }
  window.cancelAnimationFrame = token => frames.delete(token)
  const meta = {
    case: 'test', label: 'test', synthetic: false, rois: [],
    shape: [30, 40, 50], axes: { axial: 2, coronal: 1, sagittal: 0 },
    axcodes: ['R', 'A', 'S'], spacing: [1, 1, 1],
  }
  window.fetch = async url => ({
    ok: true,
    json: async () => url.endsWith('/cases') ? { cases: [{ id: 'test', label: 'test' }] } : meta,
  })
  window.eval(read('static/viewer.js'))
  await new Promise(resolve => setImmediate(resolve))
  const { document } = window
  const width = document.getElementById('window-width')
  const image = document.getElementById('slice-image')
  const initial = image.src
  for (let i = 500; i < 525; i++) {
    width.value = i
    width.dispatchEvent(new window.Event('input'))
  }
  assert.equal(image.src, initial)
  assert.equal(frames.size, 1)
  const draw = frames.get(id)
  frames.clear()
  draw()
  assert.equal(new URL(image.src).searchParams.get('ww'), '524')
  width.dispatchEvent(new window.Event('input'))
  document.querySelector('[value="coronal"]').click()
  assert.equal(frames.size, 0)
  const params = new URL(image.src).searchParams
  assert.equal(params.get('axis'), 'coronal')
  assert.equal(params.get('index'), '19')
})
