const BASE_URL = import.meta.env.VITE_API_URL || "";

function getInitData() {
  try {
    return window.Telegram?.WebApp?.initData || "";
  } catch {
    return "";
  }
}

async function request(path, options = {}) {
  const initData = getInitData();
  const headers = {
    "Content-Type": "application/json",
    ...(initData ? { "X-Init-Data": initData } : {}),
    ...(options.headers || {}),
  };

  const res = await fetch(`${BASE_URL}${path}`, { ...options, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `HTTP ${res.status}`);
  }
  return res.json();
}

export function getRatings(chatId) {
  return request(`/api/chats/${chatId}/ratings`);
}

export function getGames(chatId, limit = 50) {
  return request(`/api/chats/${chatId}/games?limit=${limit}`);
}

export function createGame(chatId, scores) {
  return request(`/api/chats/${chatId}/games`, {
    method: "POST",
    body: JSON.stringify({ scores }),
  });
}
