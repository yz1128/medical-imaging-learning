import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'

const read = file => readFileSync(new URL('../../' + file, import.meta.url), 'utf8')

function openLesson(t) {
  const { window } = new JSDOM(read('pages/index.html'), {
    url: 'http://localhost:8766/index.html', runScripts: 'outside-only',
  })
  t.after(() => window.close())
  window.eval(read('static/app.js'))
  window.eval(read('static/first-lesson.js'))
  return window.document
}

test('the four-cell exercise recalculates overlap and supports a fresh start', t => {
  const doc = openLesson(t)
  const cells = doc.querySelectorAll('.dice-board button')
  const score = () => doc.querySelector('.dice-score').textContent
  const count = state => doc.querySelectorAll('.dice-board [data-state="' + state + '"]').length
  assert.equal(cells.length, 24)
  assert.equal(count('hit'), 3)
  assert.equal(count('extra'), 1)
  assert.equal(count('missed'), 1)
  assert.equal(score(), 'Dice = 0.75')
  assert.equal(cells[16].getAttribute('aria-pressed'), 'true')
  assert.match(cells[16].getAttribute('aria-label'), /多圈/)
  cells[16].click()
  assert.equal(cells[16].getAttribute('aria-pressed'), 'false')
  assert.equal(score(), 'Dice ≈ 0.86')
  assert.match(doc.querySelector('.dice-math').textContent, /2 × 3 ÷ \(4 ＋ 3\)/)
  assert.match(cells[15].getAttribute('aria-label'), /漏圈/)
  cells[15].click()
  assert.equal(score(), 'Dice = 1.00')
  assert.equal(count('hit'), 4)
  cells[16].click()
  assert.equal(score(), 'Dice ≈ 0.89')
  doc.querySelectorAll('.dice-board [aria-pressed="true"]').forEach(cell => cell.click())
  assert.equal(score(), 'Dice = 0.00')
  assert.match(doc.querySelector('.dice-counts').textContent, /预测 0 格，重合 0 格/)
  doc.querySelector('[data-dice-reset]').click()
  assert.equal(score(), 'Dice = 0.75')
  assert.equal(cells[16].dataset.state, 'extra')
  assert.equal(cells[15].dataset.state, 'missed')
})

test('knowledge map syncs deep links, related topics, and the mobile menu', t => {
  const { window } = new JSDOM(read('dist/index.html'), {
    url: 'http://localhost:8766/index.html#map-1-1', runScripts: 'outside-only',
  })
  t.after(() => window.close())
  const { document } = window
  window.eval(read('static/knowledge-map.js'))
  const shown = () => document.querySelector('[data-preview]:not([hidden])')
  const picker = document.querySelector('.map-picker')
  assert.equal(shown().id, 'map-1-1')
  shown().querySelector('[data-map-related]').click()
  assert.equal(shown().id, 'map-3-2')
  assert.equal(picker.value, '#map-3-2')
  assert.equal(document.querySelector('[data-branch][aria-current]').dataset.branch, 'radiomics')
  document.querySelector('[data-branch="prognosis"]').click()
  picker.value = '#map-4-4'
  picker.dispatchEvent(new window.Event('change'))
  assert.equal(window.location.hash, '#map-4-4')
  assert.equal(shown().querySelector('.map-read').getAttribute('href'), 'direction-prognosis-4-4.html')
  window.history.replaceState(null, '', '#map-image')
  window.dispatchEvent(new window.PopStateEvent('popstate'))
  assert.equal(shown().id, 'map-image')
  assert.equal(picker.options.length, 9)
  assert.equal(document.querySelectorAll('[data-preview]:not([hidden])').length, 1)
})
