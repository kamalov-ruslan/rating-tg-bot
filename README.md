# rating-tg-bot

## Команды

rating - Get rating leaderboard

score - Save game score

shuffle - /shuffle [mars] player1 player2 ... Shuffle players; "mars" adds a random Mars map. If used as a reply to a poll, shuffles those who voted "✅ Да".

poll - Create participation poll (default question or custom title); options: ✅ Да, ❌ Нет, 👀 Посмотреть результаты

revert - Revert last rating change in this chat

## Запуск в фоне (без демонизации)

Требования:
- Создано виртуальное окружение `.venv-rating` и установлены зависимости:
  ```bash
  python3 -m venv .venv-rating
  source .venv-rating/bin/activate
  pip install -r requirements.txt
  ```
- Файл `config.ini` настроен

Запуск:
```bash
cd /path/to/rating-tg-bot
. .venv-rating/bin/activate
PYTHONPATH=$(pwd) nohup python -m src.main > rating-bot.log 2>&1 &
echo $! > rating-bot.pid
```

Проверка:
```bash
tail -f rating-bot.log
```

Остановка:
```bash
kill $(cat rating-bot.pid)
```

Перезапуск:
```bash
kill $(cat rating-bot.pid) || true
sleep 1
PYTHONPATH=$(pwd) nohup python -m src.main > rating-bot.log 2>&1 &
echo $! > rating-bot.pid
```

Тесты:
```bash
source .venv-test/bin/activate && PYTHONPATH=. pytest
```
