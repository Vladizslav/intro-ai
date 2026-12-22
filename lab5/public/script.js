// Клиентская часть: отправляет вопрос на сервер, показывает ответ, хранит историю.
const STORAGE_KEY = 'assistant-history';

const chat = document.getElementById('chat');
const form = document.getElementById('form');
const question = document.getElementById('question');
const sendButton = document.getElementById('send');
const clearButton = document.getElementById('clear');
const temperature = document.getElementById('temperature');
const temperatureValue = document.getElementById('temperature-value');
const maxTokens = document.getElementById('max-tokens');

let history = loadHistory(); // [{ role: 'user' | 'assistant', content: '...' }]

function loadHistory() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return Array.isArray(saved) ? saved : [];
  } catch {
    return []; // хранилище повреждено или недоступно — начинаем с пустой истории
  }
}

function saveHistory() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history));
  } catch (error) {
    console.warn('История не сохранена:', error);
  }
}

function addMessage(className, text) {
  const element = document.createElement('div');
  element.className = `message ${className}`;
  // textContent, а не innerHTML: разметка из ответа модели не выполнится как код
  element.textContent = text;
  chat.append(element);
  chat.scrollTop = chat.scrollHeight;
  return element;
}

async function ask(messages) {
  let response;
  try {
    response = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        messages,
        temperature: Number(temperature.value),
        maxTokens: Number(maxTokens.value),
      }),
    });
  } catch {
    throw new Error('Сервер приложения недоступен. Проверьте, что он запущен.');
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || 'Неизвестная ошибка.');
  return data.reply;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = question.value.trim();
  if (!text || sendButton.disabled) return;
  if (!maxTokens.reportValidity()) return;

  sendButton.disabled = clearButton.disabled = true;
  const userMessage = { role: 'user', content: text };
  addMessage('user', text);
  question.value = '';
  const pending = addMessage('assistant pending', 'Помощник думает…');

  try {
    // Сервер возьмёт из истории последние реплики; 20 с запасом хватает
    const reply = await ask([...history.slice(-20), userMessage]);
    history.push(userMessage, { role: 'assistant', content: reply });
    saveHistory();
    addMessage('assistant', reply);
  } catch (error) {
    // Неудачный вопрос не попадает в историю и возвращается в поле ввода
    addMessage('error', error.message);
    question.value = text;
  } finally {
    pending.remove();
    sendButton.disabled = clearButton.disabled = false;
    question.focus();
  }
});

// Enter отправляет вопрос, Shift+Enter переносит строку
question.addEventListener('keydown', (event) => {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

clearButton.addEventListener('click', () => {
  history = [];
  saveHistory();
  chat.replaceChildren();
});

temperature.addEventListener('input', () => {
  temperatureValue.value = temperature.value;
});

history.forEach(({ role, content }) => addMessage(role, content));
