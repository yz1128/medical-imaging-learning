import test from 'node:test';
import assert from 'node:assert/strict';

import {
  boot, clickEdit, closeEditor, editButton, flush, makeNote, pending,
  resolveCall, resolveList, resolveNote, setup, type,
} from './editor-harness.mjs';

async function open(env, id) {
  clickEdit(env, id);
  await resolveNote(env, id, env.notes.find((note) => note.id === id));
}

test('late save response does not overwrite text typed during the request', async () => {
  const env = setup();
  const note = makeNote(1, { content: '原始正文' });
  env.notes = [note];
  await boot(env, env.notes);
  await open(env, 1);

  type(env, 'edit-content', '保存时提交的正文');
  env.window.document.getElementById('save-draft').click();
  await flush(env);
  const patch = pending(env, (call) => call.path === 'notes/1' && call.options.method === 'PATCH');
  assert.ok(patch, 'PATCH request should be pending');

  type(env, 'edit-content', '保存期间继续输入的内容');
  patch.settled = true;
  patch.resolve({ ...note, content: '保存时提交的正文', status: 'researching' });
  await flush(env);
  await resolveList(env, env.notes);
  await flush(env);

  assert.equal(env.window.document.getElementById('edit-content').value, '保存期间继续输入的内容');
  assert.match(env.window.document.getElementById('editor-message').textContent, /已保存/);
});

test('a late open response cannot replace a newer note selection', async () => {
  const env = setup();
  const first = makeNote(1, { title: '第一条', content: '第一条正文' });
  const second = makeNote(2, { title: '第二条', content: '第二条正文' });
  env.notes = [first, second];
  await boot(env, env.notes);

  clickEdit(env, 1);
  clickEdit(env, 2);
  await flush(env);
  await resolveNote(env, 2, second);
  await resolveNote(env, 1, first);
  await flush(env);

  assert.match(env.window.document.getElementById('edit-heading').textContent, /#2/);
  assert.equal(env.window.document.getElementById('edit-content').value, '第二条正文');
});

test('an AI result from a closed session cannot overwrite a reopened note', async () => {
  const env = setup();
  const note = makeNote(1, { content: '当前正文' });
  env.notes = [note];
  await boot(env, env.notes, { name: 'test', base_url: 'https://example.com/v1', model: 'm', has_key: true });
  await open(env, 1);

  const aiButton = env.window.document.getElementById('ai-draft');
  assert.equal(aiButton.hidden, false);
  aiButton.click();
  await flush(env);
  const aiCall = pending(env, (call) => call.path === 'ai-draft');
  assert.ok(aiCall, 'AI request should be pending');

  closeEditor(env);
  await open(env, 1);
  aiCall.settled = true;
  aiCall.resolve({ title: '旧会话标题', content: '旧会话正文', sources: [] });
  await flush(env);

  assert.equal(env.window.document.getElementById('edit-content').value, '当前正文');
});

test('typing during an AI request keeps the current text and offers the draft explicitly', async () => {
  const env = setup();
  const note = makeNote(1, { content: '原始正文' });
  env.notes = [note];
  await boot(env, env.notes, { name: 'test', base_url: 'https://example.com/v1', model: 'm', has_key: true });
  await open(env, 1);

  env.window.document.getElementById('ai-draft').click();
  await flush(env);
  const aiCall = pending(env, (call) => call.path === 'ai-draft');
  assert.ok(aiCall, 'AI request should be pending');

  type(env, 'edit-content', '等待期间手写的正文');
  aiCall.settled = true;
  aiCall.resolve({ title: 'AI 标题', content: 'AI 正文', sources: [] });
  await flush(env);

  assert.equal(env.window.document.getElementById('edit-content').value, '等待期间手写的正文');
  const apply = env.window.document.getElementById('apply-ai-draft');
  assert.equal(apply.hidden, false);

  apply.click();
  await flush(env);
  assert.equal(env.window.document.getElementById('edit-content').value, 'AI 正文');
  assert.equal(apply.hidden, true);
});

test('source input is part of dirty state and does not leak to the next note', async () => {
  const env = setup();
  const first = makeNote(1);
  const second = makeNote(2);
  env.notes = [first, second];
  await boot(env, env.notes);
  await open(env, 1);

  type(env, 'source-url', 'https://example.com/leak');
  const confirmCount = env.confirmMessages.length;
  clickEdit(env, 2);
  await flush(env);
  assert.equal(env.confirmMessages.length, confirmCount + 1, 'switching should confirm unsaved source input');
  await resolveNote(env, 2, second);
  await flush(env);

  assert.equal(env.window.document.getElementById('source-url').value, '');
  assert.equal(env.window.document.getElementById('source-title').value, '');
});

test('save requests are coalesced while one is in flight', async () => {
  const env = setup();
  const note = makeNote(1);
  env.notes = [note];
  await boot(env, env.notes);
  await open(env, 1);

  const save = env.window.document.getElementById('save-draft');
  save.click();
  save.click();
  await flush(env);
  const patches = env.calls.filter((call) => call.path === 'notes/1' && call.options.method === 'PATCH');
  assert.equal(patches.length, 1);

  patches[0].settled = true;
  patches[0].resolve({ ...note, status: 'researching' });
  await flush(env);
  await resolveList(env, env.notes);
  await flush(env);
});
