import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { JSDOM } from 'jsdom'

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
    window.eval(readFileSync(new URL('../../static/app.js', import.meta.url), 'utf8'))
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
