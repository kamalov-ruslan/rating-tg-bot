import { useEffect, useState } from "react";
import { getRatings } from "../api";

const MEDAL = ["🥇", "🥈", "🥉"];

export default function Ratings({ chatId }) {
  const [ratings, setRatings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!chatId) return;
    setLoading(true);
    getRatings(chatId)
      .then((data) => {
        setRatings(data.ratings);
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
      <h1 className="section-title">🏆 Рейтинг</h1>

      {loading && <div className="spinner">⏳</div>}
      {error && <p className="error-msg">Ошибка: {error}</p>}

      {!loading && !error && ratings.length === 0 && (
        <p className="empty-state">Рейтинг пока пуст</p>
      )}

      {ratings.map((entry, i) => (
        <div className="card" key={entry.user_id}>
          <div className="rating-row">
            <span className={`rank rank-${i + 1}`}>
              {i < 3 ? MEDAL[i] : `${i + 1}`}
            </span>
            <span className="user-name">{entry.user_id}</span>
            <span className="rating-value">{Math.floor(entry.rating)}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
