// Тесты запускают настоящий server.js, а вместо языковой модели подставляют заглушку.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { createServer } from 'node:http';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

let llm;
let app;
let url;
let lastRequest;
let llmStatus = 200;
let llmBody = { choices: [{ message: { content: 'Привет!' } }] };

before(async () => {
  llm = createServer(async (req, res) => {
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    lastRequest = { path: req.url, auth: req.headers.authorization, body: JSON.parse(Buffer.concat(chunks)) };
    res.writeHead(llmStatus, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify(llmBody));
  }).listen(0, '127.0.0.1');
  await once(llm, 'listening');

  const probe = createServer().listen(0, '127.0.0.1');
  await once(probe, 'listening');
  const port = probe.address().port;
  probe.close();
  await once(probe, 'close');

  app = spawn(process.execPath, [fileURLToPath(new URL('server.js', import.meta.url))], {
    env: { ...process.env, PORT: port, LLM_BASE_URL: `http://127.0.0.1:${llm.address().port}/v1`, LLM_API_KEY: 'test-key', LLM_MODEL: 'test-model' },
    stdio: ['ignore', 'pipe', 'ignore'],
  });
  await once(app.stdout, 'data');
  url = `http://127.0.0.1:${port}`;
});

after(() => {
  app.kill();
  llm.close();
  llm.closeAllConnections();
});

const post = (body) =>
  fetch(`${url}/api/chat`, { method: 'POST', body: typeof body === 'string' ? body : JSON.stringify(body) });
const user = (content) => ({ role: 'user', content });

test('отдаёт страницу, но не исходный код сервера', async () => {
  assert.match(await (await fetch(url)).text(), /Интеллектуальный помощник/);
  assert.equal((await fetch(`${url}/server.js`)).status, 404);
  assert.equal((await fetch(`${url}/.env`)).status, 404);
});

test('передаёт модели вопрос, параметры и ключ', async () => {
  const response = await post({ messages: [user('Привет')], temperature: 0.2, maxTokens: 100 });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).reply, 'Привет!');
  assert.equal(lastRequest.path, '/v1/chat/completions');
  assert.equal(lastRequest.auth, 'Bearer test-key');
  assert.equal(lastRequest.body.model, 'test-model');
  assert.equal(lastRequest.body.temperature, 0.2);
  assert.equal(lastRequest.body.max_tokens, 100);
  assert.equal(lastRequest.body.messages[0].role, 'system');
  assert.deepEqual(lastRequest.body.messages.at(-1), user('Привет'));
});

test('ограничивает длину контекста', async () => {
  await post({ messages: Array.from({ length: 25 }, (_, i) => user(`вопрос ${i}`)) });
  assert.equal(lastRequest.body.messages.length, 11);
});

test('отклоняет некорректные запросы', async () => {
  const bad = ['{', {}, { messages: [] }, { messages: [user('  ')] }, { messages: [{ role: 'system', content: 'x' }] },
    { messages: [user('x')], temperature: 5 }, { messages: [user('x')], maxTokens: 1 }];
  for (const body of bad) assert.equal((await post(body)).status, 400, JSON.stringify(body));
  assert.equal((await post('x'.repeat(200_000))).status, 413);
});

test('понятно сообщает об ошибках модели', async () => {
  for (const [status, text] of [[404, /не найдена/], [401, /ключ/], [429, /лимит/], [500, /Ошибка/]]) {
    llmStatus = status;
    const response = await post({ messages: [user('x')] });
    assert.equal(response.status, 502);
    assert.match((await response.json()).error, text);
  }
  llmStatus = 200;
  llmBody = { choices: [] };
  assert.match((await (await post({ messages: [user('x')] })).json()).error, /пустой/);
});

test('сообщает, что модель недоступна', async () => {
  llm.close();
  llm.closeAllConnections();
  const response = await post({ messages: [user('x')] });
  assert.equal(response.status, 503);
  assert.match((await response.json()).error, /недоступна/);
});
