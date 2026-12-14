# Kanban API

REST API для управления задачами команды (kanban-доска) — итоговый проект
по дисциплине «Язык Python для разработчиков».

Пользователи регистрируются и входят в систему, создают доски, приглашают
коллег, ведут задачи с приоритетами и дедлайнами, двигают их по канбану
(todo → in progress → done) и обсуждают в комментариях.

## Технологии

| Компонент    | Решение                                           |
|--------------|---------------------------------------------------|
| Язык         | Python 3.12, полностью асинхронный API            |
| Фреймворк    | FastAPI + Uvicorn (ASGI)                          |
| Валидация    | Pydantic v2                                       |
| ORM          | SQLAlchemy 2.0 (async)                            |
| База данных  | PostgreSQL (SQLite для локального запуска и тестов) |
| Миграции     | Alembic                                           |
| Авторизация  | JWT bearer-токены, пароли — bcrypt                |
| Тесты        | PyTest + pytest-cov (покрытие 99%), E2E-сценарий  |
| Развёртывание| Docker + Docker Compose                           |

## Быстрый старт (Docker Compose)

База данных создаётся и наполняется схемой автоматически при первом запуске —
перед стартом приложения применяются миграции Alembic:

```bash
docker compose up --build
```

После запуска:

- API: http://localhost:8000
- Интерактивная документация (Swagger UI): http://localhost:8000/docs

## Проверка работы через Swagger UI

1. Откройте http://localhost:8000/docs
2. Зарегистрируйте пользователя через `POST /auth/register`, затем получите
   токены через `POST /auth/login` — access-токен вернётся в поле
   `access_token` (refresh-токен — в `refresh_token`, им обновляют пару через
   `POST /auth/refresh`).
3. Нажмите кнопку **Authorize** справа сверху и вставьте этот токен в
   единственное поле (префикс `Bearer ` можно не писать).
4. Дальше любой запрос вызывается кликом: `Try it out` → параметры → `Execute`.

Минимальный сценарий в терминале (то же самое можно сделать через Swagger):

```bash
# Регистрация
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","first_name":"Alice","last_name":"Example","password":"Str0ngPass!"}'

# Вход, токены — в полях access_token и refresh_token ответа
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"alice@example.com","password":"Str0ngPass!"}'

# Создание доски (токен в заголовке Authorization)
curl -X POST http://localhost:8000/boards \
  -H "Authorization: Bearer <access_token>" \
  -H "Content-Type: application/json" \
  -d '{"title":"Release 1.0"}'
```

## Локальный запуск без Docker

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt

# По умолчанию используется SQLite, дополнительная настройка не нужна:
export DATABASE_URL="sqlite+aiosqlite:///./kanban.db"

alembic upgrade head          # создать схему базы данных
uvicorn app.main:app --reload
```

## Переменные окружения

Полный список с комментариями — в `env.example`: `DATABASE_URL`,
`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `JWT_SECRET`,
`JWT_EXPIRE_MINUTES`.

`JWT_SECRET` для реального использования обязателен. Если он не задан,
сервис пишет в лог ошибку и использует случайный одноразовый секрет, чтобы
демо-запуск работал из коробки (токены при этом не переживают рестарт).

## Запуск тестов

```bash
pip install -r requirements-dev.txt
pytest --cov=app --cov-report=term
```

Тесты покрывают все эндпоинты (валидация, бизнес-правила, граничные случаи).
Сквозной сценарий — в `examples/test_e2e_full_workflow.py`: регистрация →
вход → доска → участники → задачи → смены статусов → комментарии →
статистика.

## Обзор API

Все эндпоинты, кроме регистрации и входа, требуют bearer-токен
(`Authorization: Bearer <token>`).

| Метод и путь                                 | Описание                                       |
|----------------------------------------------|------------------------------------------------|
| `POST /auth/register`                        | Регистрация пользователя                       |
| `POST /auth/login`                           | Вход, выдача пары access/refresh-токенов       |
| `POST /auth/refresh`                         | Обновление пары токенов по refresh-токену      |
| `GET /users/me`                              | Профиль текущего пользователя                  |
| `PUT /users/me/password`                     | Смена пароля (с проверкой текущего)            |
| `GET /users/search?q=`                       | Поиск пользователей по email или имени         |
| `POST /boards`                               | Создать доску (создатель становится админом)   |
| `GET /boards`                                | Доски, в которых участвует пользователь        |
| `GET /boards/{id}`                           | Доска со списком участников                    |
| `PUT /boards/{id}`                           | Изменить доску (только админ)                  |
| `DELETE /boards/{id}`                        | Удалить доску с задачами (только админ)        |
| `POST /boards/{id}/members`                  | Добавить участника (только админ)              |
| `DELETE /boards/{id}/members/{user_id}`      | Удалить участника (только админ)               |
| `GET /boards/{id}/stats`                     | Счётчики задач по статусам и просроченные      |
| `POST /boards/{id}/tasks`                    | Создать задачу (участники доски)               |
| `GET /boards/{id}/tasks`                     | Список задач: фильтры, сортировка, пагинация   |
| `GET /boards/{id}/tasks/recommended`         | Рекомендации задач для текущего пользователя   |
| `GET /boards/{id}/tasks/{task_id}`           | Задача по id                                   |
| `PUT /boards/{id}/tasks/{task_id}`           | Изменить атрибуты задачи                       |
| `PATCH /boards/{id}/tasks/{task_id}/status`  | Перевести задачу по канбан-сценарию            |
| `DELETE /boards/{id}/tasks/{task_id}`        | Удалить задачу с комментариями                 |
| `POST /boards/{id}/tasks/{task_id}/comments` | Добавить комментарий                           |
| `GET /boards/{id}/tasks/{task_id}/comments`  | Список комментариев                            |
| `DELETE .../comments/{comment_id}`           | Удалить комментарий (автор или админ доски)    |
| `GET /notifications`                         | Уведомления пользователя (фильтр непрочитанных)|
| `PATCH /notifications/{id}/read`             | Отметить уведомление прочитанным               |

Основные бизнес-правила:

- Доску и её задачи видят только участники; несуществующая доска — `404`,
  чужая — `403`.
- Типичный сценарий добавления участника: клиент ищет пользователя через
  `GET /users/search?q=` и передаёт его `id` в `POST /boards/{id}/members`.
- Исполнитель задачи должен быть участником доски.
- Переходы статусов валидируются: задача проходит через *in progress* перед
  *done*, переоткрытие — через *in progress*; недопустимый переход — `400`.
- Комментарий может удалить только его автор или админ доски.
- Список задач фильтруется по статусу, приоритету, исполнителю, автору
  (`reporter_id`) и диапазону дедлайна (`due_before`, `due_after`).
- Рекомендации (`GET /boards/{id}/tasks/recommended`) подбирают открытые
  задачи по смысловому пересечению с уже решёнными пользователем задачами
  доски; без истории — неназначенный бэклог по приоритету.
- Уведомления создаются при назначении задачи, смене статуса, смене
  исполнителя и новых комментариях; свои действия автору не приходят.

## Структура проекта

```
app/
  api/        # роутеры FastAPI и общие зависимости (сессия БД, текущий пользователь)
  core/       # конфигурация (pydantic-settings), хэширование паролей, JWT
  db/         # декларативная база, async engine и фабрика сессий
  models/     # ORM-модели SQLAlchemy
  schemas/    # Pydantic-схемы запросов и ответов
  services/   # бизнес-логика, отвязанная от HTTP-слоя
  main.py     # фабрика приложения
alembic/      # миграции базы данных
tests/        # тесты эндпоинтов (PyTest)
examples/     # E2E-тест сквозного сценария
```
