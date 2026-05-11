# rating-tg-bot

Telegram-бот для рейтинга игроков в Terraforming Mars

---

## Команды бота

| Команда | Описание |
|---------|----------|
| `/rating` | Таблица рейтингов |
| `/score @nick1 score1 @nick2 score2 …` | Записать результаты игры |
| `/shuffle [mars] @nick1 @nick2 …` | Перемешать игроков; `mars` добавляет случайную карту. Если ответить на опрос — берёт принявших |
| `/poll [название]` | Создать опрос участия |
| `/revert` | Откатить последнюю игру |
| `/end_season` | Завершить сезон (только для администраторов) |
| `/season [номер]` | Итоги сезона |
| `/app` | Открыть Web App |

---

## Архитектура

```
src/
  main.py              — Telegram-бот (python-telegram-bot)
  config.py            — Конфигурация через config.ini
  constants.py         — Константы
  services/
    games.py           — Бизнес-логика создания игры
  api/
    app.py             — FastAPI-приложение
    routes.py          — Эндпоинты REST API
    schemas.py         — Pydantic-схемы
    auth.py            — Валидация Telegram WebApp initData
  repository/
    db.py              — Слой доступа к БД (psycopg2)
    sql/               — SQL-файлы
  rating_systems/
    multielo.py        — Расчёт ELO-рейтинга

webapp/                — React + Vite фронтенд (Telegram Mini App)
migrations/            — SQL-миграции (Flyway-style)
tests/                 — Тесты pytest
```

---

## Локальный запуск

### 1. PostgreSQL через Docker

```bash
docker run -d \
  --name rating-pg \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=rating \
  -p 5432:5432 \
  postgres:16-alpine
```

### 2. Python-окружение

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 3. Применение миграций

```bash
# Все файлы migrations/V*.sql применяются по порядку
for f in migrations/V*.sql; do
  psql postgresql://postgres:postgres@localhost:5432/rating -f "$f"
done
```

Или через [Flyway](https://flywaydb.org/):

```bash
flyway -url=jdbc:postgresql://localhost:5432/rating \
       -user=postgres -password=postgres \
       -locations=filesystem:migrations migrate
```

### 4. Конфигурация бота

Создайте файл `config.ini`:

```ini
[telegram]
token=YOUR_BOT_TOKEN
admin_usernames=yourusername

[rating_db]
host=localhost
port=5432
database=rating
user=postgres
password=postgres
```

### 5. Запуск FastAPI

```bash
export DB_USER=postgres
export DB_PASSWORD=postgres
export DB_HOST=localhost
export DB_PORT=5432
export DB_NAME=rating
export WEBAPP_AUTH_DISABLED=true      # отключить проверку initData локально
export TELEGRAM_BOT_TOKEN=YOUR_TOKEN  # нужен при WEBAPP_AUTH_DISABLED=false

PYTHONPATH=$(pwd) uvicorn src.api.app:app --reload --port 8000
```

API-документация: http://localhost:8000/docs

### 6. Запуск webapp (dev)

```bash
cd webapp
npm install
npm run dev
```

Откройте http://localhost:5173?chat_id=YOUR_CHAT_ID

### 7. Запуск бота (dev)

```bash
export WEBAPP_URL=https://YOUR_NGROK_URL   # см. ниже
PYTHONPATH=$(pwd) python -m src.main
```

### 8. Туннель через ngrok

Чтобы Telegram мог обращаться к вашему локальному Web App, нужен публичный HTTPS-адрес.

```bash
# Установите ngrok: https://ngrok.com/download
ngrok http 5173
```

Скопируйте Forwarding URL (например, `https://abc123.ngrok.io`) и задайте:

```bash
export WEBAPP_URL=https://abc123.ngrok.io
```

### 9. Настройка BotFather

1. Откройте [@BotFather](https://t.me/BotFather) → `/mybots` → выберите своего бота.
2. **Bot Settings → Menu Button** → задайте URL вашего Web App.
3. Команда `/app` в боте отправит кнопку с `WebAppInfo` с адресом из `WEBAPP_URL`.

> **Важно:** Telegram Web App работает только по HTTPS. В режиме разработки используйте ngrok.

---

## Переменные окружения

| Переменная | Описание | Обязательна |
|------------|----------|-------------|
| `DB_USER` | Пользователь PostgreSQL | для API |
| `DB_PASSWORD` | Пароль PostgreSQL | для API |
| `DB_HOST` | Хост PostgreSQL (по умолчанию `localhost`) | нет |
| `DB_PORT` | Порт PostgreSQL (по умолчанию `5432`) | нет |
| `DB_NAME` | Имя БД (по умолчанию `postgres`) | нет |
| `TELEGRAM_BOT_TOKEN` | Токен бота | для проверки auth |
| `WEBAPP_URL` | URL развёрнутого Web App | для команды `/app` |
| `WEBAPP_AUTH_DISABLED` | `true` — отключить валидацию initData | нет |

---

## REST API

| Метод | Путь | Описание |
|-------|------|----------|
| `GET` | `/health` | Проверка работоспособности |
| `GET` | `/api/chats/{chat_id}/ratings` | Список рейтингов чата |
| `GET` | `/api/chats/{chat_id}/games` | История игр |
| `POST` | `/api/chats/{chat_id}/games` | Добавить игру |

Все `/api/*` эндпоинты требуют заголовок `X-Init-Data` с Telegram WebApp `initData`  
(кроме режима `WEBAPP_AUTH_DISABLED=true`).

Пример запроса:

```bash
curl -X POST http://localhost:8000/api/chats/-100/games \
  -H "Content-Type: application/json" \
  -H "X-Init-Data: " \
  -d '{"scores": {"@alice": 42, "@bob": 30}}'
```

---

## Тесты

```bash
source .venv/bin/activate
PYTHONPATH=. pytest
```

Интеграционные тесты сезонов требуют Docker (поднимают PostgreSQL-контейнер автоматически).

---

## Фоновый запуск бота (production)

```bash
PYTHONPATH=$(pwd) WEBAPP_URL=https://your-app.com \
  nohup python -m src.main > rating-bot.log 2>&1 &
echo $! > rating-bot.pid
```

Остановка:

```bash
kill $(cat rating-bot.pid)
```
