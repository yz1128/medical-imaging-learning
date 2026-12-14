import { JSDOM } from 'jsdom';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '../..');
const html = fs.readFileSync(path.join(root, 'pages', 'library.html'), 'utf8')
  .replace(/<script[\s\S]*?<\/script>/gi, '');
const libraryJs = fs.readFileSync(path.join(root, 'static', 'library.js'), 'utf8');

export function makeNote(id, overrides = {}) {
  return {
    id,
    kind: 'confused',
    text: `术语 ${id}`,
    page: 'panorama.html',
    section: 'case-segmentation',
    context: `上下文 ${id}`,
    remark: '',
    status: 'pending',
    title: `标题 ${id}`,
    content: `正文 ${id}`,
    sources: [],
    created_at: '2026-11-14T00:00:00+00:00',
    updated_at: '2026-11-14T00:00:00+00:00',
    published_at: null,
    blocker: null,
    article_id: null,
    history: [],
    ...overrides,
  };
}

export function setup() {
  const dom = new JSDOM(html, {
    url: 'http://127.0.0.1:8766/library.html',
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  });
  const { window } = dom;
  window.HTMLDialogElement.prototype.showModal = function showModal() { this.open = true; };
  window.HTMLDialogElement.prototype.close = function close() {
    this.open = false;
    this.dispatchEvent(new window.Event('close'));
  };
  const calls = [];
  const confirmMessages = [];
  window.confirm = (message) => { confirmMessages.push(message); return true; };
  window.studyAPI = (requestPath, options = {}) => {
    let resolve;
    let reject;
    const promise = new Promise((res, rej) => { resolve = res; reject = rej; });
    const call = { path: requestPath, options, resolve, reject, promise, settled: false };
    calls.push(call);
    return promise;
  };
  window.eval(libraryJs);
  return { dom, window, calls, confirmMessages };
}

export async function flush(env, rounds = 8) {
  for (let i = 0; i < rounds; i += 1) {
    await new Promise((resolve) => setTimeout(resolve, 0));
  }
}

export function pending(env, predicate) {
  return env.calls.find((call) => !call.settled && predicate(call));
}

export async function resolveCall(env, predicate, value) {
  const call = pending(env, predicate);
  if (!call) throw new Error('pending API call not found');
  call.settled = true;
  call.resolve(value);
  await flush(env);
  return call;
}

export async function boot(env, notes, aiConfig = {
  name: '', base_url: '', model: '', has_key: false,
}) {
  await resolveCall(env, (call) => call.path === 'ai-config', aiConfig);
  await resolveCall(env, (call) => call.path.startsWith('notes?'), { notes });
  await flush(env);
}

export function editButton(env, id) {
  return [...env.window.document.querySelectorAll('.note-actions button')]
    .find((button) => button.textContent === '编辑'
      && button.closest('.note-row')?.textContent.includes(`#${id}`));
}

export function clickEdit(env, id) {
  const button = editButton(env, id);
  if (!button) throw new Error(`edit button for note ${id} not found`);
  button.click();
}

export async function resolveNote(env, id, note) {
  await resolveCall(env, (call) => call.path === `notes/${id}` && call.options.method === undefined, note);
}

export async function resolveList(env, notes) {
  await resolveCall(env, (call) => call.path.startsWith('notes?'), { notes });
}

export function type(env, id, value, eventName = 'input') {
  const element = env.window.document.getElementById(id);
  element.value = value;
  element.dispatchEvent(new env.window.Event(eventName, { bubbles: true }));
}

export function closeEditor(env) {
  env.window.document.getElementById('close-editor').click();
}
