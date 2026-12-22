// Серверная часть «Интеллектуального помощника» (Node.js 20.12+, без зависимостей).
// Браузер -> этот сервер -> API языковой модели -> этот сервер -> браузер.
// Посредник нужен, чтобы ключ API не попадал в код страницы, где его увидит любой.
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';

// Настройки берутся из файла .env (если он есть) или из переменных окружения
try {
  process.loadEnvFile(fileURLToPath(new URL('.env', import.meta.url)));
} catch {
  // Файла .env нет: используем значения по умолчанию для локальной Ollama
}

// Ollama и YandexGPT поддерживают один и тот же формат OpenAI Chat Completions,
// поэтому для смены модели достаточно поменять адрес, ключ и имя модели.
const BASE_URL = process.env.LLM_BASE_URL || 'http://localhost:11434/v1';
const API_KEY = process.env.LLM_API_KEY || 'ollama'; // Ollama ключ не проверяет
const MODEL = process.env.LLM_MODEL || 'gemma3:4b';
const TIMEOUT_MS = Number(process.env.LLM_TIMEOUT_MS) || 120_000;
const PORT = Number(process.env.PORT) || 3000;

const SYSTEM_PROMPT =
  'Ты — интеллектуальный помощник. Отвечай на русском языке, кратко и по существу. ' +
  'Если не знаешь ответа, честно скажи об этом.';

const MAX_BODY_BYTES = 100_000;
const MAX_CONTEXT_MESSAGES = 10; // сколько последних реплик отправлять модели

// Белый список файлов: ничего другого с диска сервер не отдаёт
const STATIC_FILES = {
  '/': ['index.html', 'text/html'],
  '/style.css': ['style.css', 'text/css'],
  '/script.js': ['script.js', 'text/javascript'],
};

/** Ошибка, текст которой можно показать пользователю. */
class UserError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function sendJson(res, status, data) {
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8' });
  res.end(JSON.stringify(data));
}

async function readJson(req) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    // Лишнее дочитываем, но не храним: обрыв чтения сломал бы соединение с браузером
    if (size <= MAX_BODY_BYTES) chunks.push(chunk);
  }
  if (size > MAX_BODY_BYTES) throw new UserError(413, 'Слишком длинный запрос.');
  try {
    return JSON.parse(Buffer.concat(chunks).toString('utf8'));
  } catch {
    throw new UserError(400, 'Некорректный JSON.');
  }
}

/** Проверяет данные от браузера: доверять им нельзя. */
function validate(body) {
  const { messages, temperature = 0.7, maxTokens = 512 } = body ?? {};
  const validMessages =
    Array.isArray(messages) &&
    messages.length > 0 &&
    messages.every(
      (m) => ['user', 'assistant'].includes(m?.role) && typeof m.content === 'string' && m.content.trim(),
    ) &&
    messages.at(-1).role === 'user';
  if (!validMessages) throw new UserError(400, 'Введите вопрос.');
  if (typeof temperature !== 'number' || temperature < 0 || temperature > 1) {
    throw new UserError(400, 'Температура должна быть от 0 до 1.');
  }
  if (!Number.isInteger(maxTokens) || maxTokens < 16 || maxTokens > 4096) {
    throw new UserError(400, 'Длина ответа должна быть от 16 до 4096 токенов.');
  }
  return { messages, temperature, maxTokens };
}

/** Отправляет диалог языковой модели и возвращает текст ответа. */
async function askLLM({ messages, temperature, maxTokens }) {
  let response;
  try {
    response = await fetch(`${BASE_URL}/chat/completions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${API_KEY}` },
      body: JSON.stringify({
        model: MODEL,
        // Модель не помнит прошлые запросы, поэтому историю передаём каждый раз
        messages: [
          { role: 'system', content: SYSTEM_PROMPT },
          ...messages.slice(-MAX_CONTEXT_MESSAGES).map(({ role, content }) => ({ role, content })),
        ],
        temperature, // 0 — предсказуемые ответы, 1 — более разнообразные
        max_tokens: maxTokens, // ограничение длины ответа
      }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch (error) {
    console.error('Нет связи с LLM:', error.message);
    if (error.name === 'TimeoutError') throw new UserError(504, 'Модель не ответила вовремя. Попробуйте ещё раз.');
    throw new UserError(503, 'Языковая модель недоступна. Проверьте, что Ollama запущена.');
  }

  if (!response.ok) {
    // Подробности — в журнал сервера, пользователю — понятное сообщение
    console.error(`LLM вернула ${response.status}:`, await response.text());
    if (response.status === 404) throw new UserError(502, `Модель «${MODEL}» не найдена. Выполните: ollama pull ${MODEL}`);
    if ([401, 403].includes(response.status)) throw new UserError(502, 'Нет доступа к API. Проверьте ключ в файле .env.');
    if (response.status === 429) throw new UserError(502, 'Превышен лимит запросов. Попробуйте позже.');
    throw new UserError(502, 'Ошибка на стороне языковой модели.');
  }

  const data = await response.json().catch(() => null);
  const reply = data?.choices?.[0]?.message?.content?.trim();
  if (!reply) throw new UserError(502, 'Модель вернула пустой ответ.');
  return reply;
}

const server = createServer(async (req, res) => {
  try {
    const { pathname } = new URL(req.url, 'http://localhost');
    if (pathname === '/api/chat') {
      if (req.method !== 'POST') throw new UserError(405, 'Используйте метод POST.');
      const reply = await askLLM(validate(await readJson(req)));
      return sendJson(res, 200, { reply, model: MODEL });
    }
    const file = Object.hasOwn(STATIC_FILES, pathname) && STATIC_FILES[pathname];
    if (req.method !== 'GET' || !file) throw new UserError(404, 'Не найдено.');
    const content = await readFile(new URL(`public/${file[0]}`, import.meta.url));
    res.writeHead(200, { 'Content-Type': `${file[1]}; charset=utf-8` });
    res.end(content);
  } catch (error) {
    if (!(error instanceof UserError)) console.error(error);
    sendJson(res, error.status ?? 500, {
      error: error instanceof UserError ? error.message : 'Внутренняя ошибка сервера.',
    });
  }
});

// 127.0.0.1 — приложение доступно только с этого компьютера
server.listen(PORT, '127.0.0.1', () => {
  console.log(`Откройте http://127.0.0.1:${PORT}  (модель: ${MODEL})`);
});
