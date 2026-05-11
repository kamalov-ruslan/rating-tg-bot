import { useEffect, useState } from "react";
import { getGames } from "../api";

function formatDate(iso) {
  const d = new Date(iso);
  return d.toLocaleString("ru-RU", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export default function History({ chatId }) {
  const [games, setGames] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!chatId) return;
    setLoading(true);
    getGames(chatId)
      .then((data) => {
        setGames(data.games);
        setError(null);
      })
      .catch((e) => setError(e.message))
      .finally(() => setLoading(false));
  }, [chatId]);

  if (!chatId) {
    return (
      <div className="page">
        <p className="empty-state">Откройте приложение из чата Telegram.</p>
      </div>
    );
  }

  return (
    <div className="page">
      <h1 className="section-title">📜 История игр</h1>

      {loading && <div className="spinner">⏳</div>}
      {error && <p className="error-msg">Ошибка: {error}</p>}

      {!loading && !error && games.length === 0 && (
        <p className="empty-state">Игры ещё не сыграны</p>
      )}

      {games.map((game) => (
        <div className="card" key={game.game_id}>
          <p className="game-date">{formatDate(game.created_at)}</p>
          {game.participants.map((p, i) => (
            <div className="participant-row" key={p.user_id}>
              <span>
                {i + 1}. {p.user_id}
              </span>
              <span className="score-badge">{p.score}</span>
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}
