import { useState } from "react";
import { createGame } from "../api";

function emptyPlayer() {
  return { userId: "", score: "" };
}

export default function AddGame({ chatId }) {
  const [players, setPlayers] = useState([emptyPlayer(), emptyPlayer()]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const [success, setSuccess] = useState(null);

  function updatePlayer(index, field, value) {
    setPlayers((prev) =>
      prev.map((p, i) => (i === index ? { ...p, [field]: value } : p))
    );
  }

  function addPlayer() {
    setPlayers((prev) => [...prev, emptyPlayer()]);
  }

  function removePlayer(index) {
    setPlayers((prev) => prev.filter((_, i) => i !== index));
  }

  async function handleSubmit(e) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    const scores = {};
    for (const p of players) {
      const uid = p.userId.trim();
      const sc = parseFloat(p.score);
      if (!uid) {
        setError("Заполните все никнеймы");
        return;
      }
      if (isNaN(sc)) {
        setError(`Некорректный счёт для ${uid}`);
        return;
      }
      scores[uid] = sc;
    }

    if (Object.keys(scores).length < 2) {
      setError("Нужно минимум 2 игрока");
      return;
    }

    setSubmitting(true);
    try {
      const result = await createGame(chatId, scores);
      setSuccess(`Игра сохранена! (${result.game_id.slice(0, 8)}…)`);
      setPlayers([emptyPlayer(), emptyPlayer()]);
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  if (!chatId) {
    return (
      <div className="page">
        <p className="empty-state">Откройте приложение из чата Telegram.</p>
      </div>
    );
  }

  return (
    <div className="page">
      <h1 className="section-title">➕ Добавить игру</h1>

      <form onSubmit={handleSubmit}>
        <div className="form-group">
          <span className="form-label">Игроки и очки (по убыванию места)</span>

          {players.map((p, i) => (
            <div className="input-row" key={i}>
              <input
                type="text"
                placeholder={`@nickname${i + 1}`}
                value={p.userId}
                onChange={(e) => updatePlayer(i, "userId", e.target.value)}
                style={{ flex: 2 }}
              />
              <input
                type="number"
                placeholder="Очки"
                value={p.score}
                onChange={(e) => updatePlayer(i, "score", e.target.value)}
                style={{ flex: 1 }}
                min="0"
                step="any"
              />
              {players.length > 2 && (
                <button
                  type="button"
                  className="btn-danger"
                  onClick={() => removePlayer(i)}
                  title="Удалить"
                >
                  ×
                </button>
              )}
            </div>
          ))}
        </div>

        <button
          type="button"
          className="btn btn-secondary"
          style={{ marginBottom: 16, width: "100%" }}
          onClick={addPlayer}
        >
          + Добавить игрока
        </button>

        {error && <p className="error-msg">{error}</p>}
        {success && <p className="success-msg">✅ {success}</p>}

        <button type="submit" className="btn btn-primary" disabled={submitting}>
          {submitting ? "Сохраняем…" : "Сохранить игру"}
        </button>
      </form>
    </div>
  );
}
