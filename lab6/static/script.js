const chat = document.getElementById('chat');
const form = document.getElementById('form');
const input = document.getElementById('message');
const sendButton = document.getElementById('send');
const clearButton = document.getElementById('clear');

function addMessage(className, text) {
  const element = document.createElement('div');
  element.className = `message ${className}`;
  element.textContent = text; // не innerHTML: защита от выполнения чужой разметки
  chat.append(element);
  chat.scrollTop = chat.scrollHeight;
  return element;
}

async function post(url, body) {
  let response;
  try {
    response = await fetch(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
  } catch {
    throw new Error('Сервер приложения недоступен.');
  }
  const data = response.status === 204 ? {} : await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || 'Неизвестная ошибка.');
  return data;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = input.value.trim();
  if (!text || sendButton.disabled) return;

  sendButton.disabled = clearButton.disabled = true;
  addMessage('user', text);
  input.value = '';
  const pending = addMessage('llm pending', 'Модель думает…');
  try {
    const { reply } = await post('/chat', { message: text });
    addMessage('llm', reply);
  } catch (error) {
    addMessage('error', error.message);
    input.value = text; // чтобы не набирать вопрос заново
  } finally {
    pending.remove();
    sendButton.disabled = clearButton.disabled = false;
    input.focus();
  }
});

clearButton.addEventListener('click', async () => {
  try {
    await post('/clear', {});
    chat.replaceChildren();
  } catch (error) {
    addMessage('error', error.message);
  }
});

chat.scrollTop = chat.scrollHeight;
