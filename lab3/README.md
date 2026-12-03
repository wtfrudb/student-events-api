# Лабораторная работа №3 — клиент стороннего REST API

Python-клиент для интеграции с **чужим REST API управления проектами и задачами**.

**Исходный сервер одногруппницы:** https://gitverse.ru/marias0609/1lr_pir  
**Дисциплина:** Проектирование интеграционных решений  
**Принцип работы:** клиент отправляет HTTP-запросы к серверу другого автора; исходный код чужого API не меняется.

## Возможности клиента

- Поддержка двух версий API: `v1` и `v2`.
- Авторизация заголовком `X-API-Key`.
- CRUD проектов и задач через `GET`, `POST`, `PUT`, `DELETE`.
- Идемпотентные POST-запросы с `Idempotency-Key`.
- Обработка ошибок HTTP (`401`, `404`, `409`, `422`, `429`), таймаутов и отсутствия соединения.
- Учёт `X-Limit-Remaining` и `Retry-After`, ограниченные безопасные повторы запросов.
- **Серверная пагинация** проектов (`page`, `page_size`) и дополнительное поле `include=task_count`.
- Резервная пагинация на стороне клиента (`paginate_locally`), если приходится работать с полным списком.
- Демонстрация работы, отдельные интеграционные проверки и модульные тесты.

## Что выяснилось при изучении чужого API

| Возможность | Наблюдение |
|---|---|
| `Project` | `id`, `name`, `description` |
| `Task` в v1 | `id`, `project_id`, `title`, `description`, `completed` |
| `Task` в v2 | Те же поля + `priority` (`low`, `normal`, `high`) |
| Аутентификация | `X-API-Key` |
| Идемпотентность | Повторный POST с тем же ключом возвращает тот же ID |
| Ограничение запросов | 60 запросов за 60 секунд, при превышении HTTP 429 |
| Пагинация | Поддерживается сервером для проектов: `page`, `page_size` |
| `include` | `include=task_count` **добавляет** число задач в записи проекта |
| Формат списка | Обычный JSON-массив, без `total` и `pages` |

Пагинация и `include` были обнаружены в Swagger и проверены на реально запущенном сервере. Они не были подробно представлены в первоначально изученном README автора.

## Используемые маршруты

| Метод | URL (вместо `v2` доступна `v1`) | Действие |
|---|---|---|
| GET | `/api/v2/projects` | Получить проекты |
| POST | `/api/v2/projects` | Создать проект |
| GET | `/api/v2/projects/{id}` | Получить проект по ID |
| PUT | `/api/v2/projects/{id}` | Обновить проект |
| DELETE | `/api/v2/projects/{id}` | Удалить проект |
| GET | `/api/v2/tasks?project_id=1` | Получить задачи проекта |
| POST | `/api/v2/tasks` | Создать задачу |
| GET | `/api/v2/tasks/{id}` | Получить задачу по ID |
| PUT | `/api/v2/tasks/{id}` | Обновить задачу |
| DELETE | `/api/v2/tasks/{id}` | Удалить задачу |

## Структура папки

```text
lab3/
├── client.py               # HTTP-клиент, заголовки, ошибки и повторные запросы
├── demo.py                 # Основная демонстрация CRUD, идемпотентности и лимитов
├── test_pagination.py      # Интеграционный тест пагинации на трёх проектах
├── test_versions.py        # Сравнение задач в API v1 и v2
├── tests/
│   └── test_client.py     # Модульные тесты с имитацией HTTP-ответов
├── requirements.txt       # requests
├── README.md              # Инструкция для клиента
└── REPORT.md              # Отчёт и фактические результаты
```

## Установка и запуск

Нужны **два терминала**: один для стороннего сервера, другой для нашего клиента.

### 1. Запуск сервера одногруппницы (отдельная папка)

```powershell
cd "C:\Users\Tania\Desktop\уник\7 семестр\ПИР"
git clone https://gitverse.ru/marias0609/1lr_pir.git peer-task-api
cd peer-task-api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
$env:API_KEY="demo-secret-key"
python -m uvicorn app.main:app --reload --port 8001
```

Если сервер уже скачан, `git clone` повторять не нужно. Если указан другой ключ, клиенту нужно передать **тот же самый ключ**.

Документация чужого сервера после запуска:

- Swagger UI: http://127.0.0.1:8001/docs
- OpenAPI JSON: http://127.0.0.1:8001/openapi.json

### 2. Запуск нашего клиента (второй терминал)

```powershell
cd "C:\Users\Tania\Desktop\уник\7 семестр\ПИР\student-events-api\lab3"
python -m pip install -r requirements.txt
$env:PEER_API_KEY="demo-secret-key"
python demo.py --version v2 --check-auth --check-conflict
```

`demo.py` создаёт временные записи, тестирует операции и пытается удалить тестовые данные при завершении. Поэтому запускать его следует **на локальной копии API**, а не на чужом рабочем сервере без разрешения.

Проверка лимита отдельно:

```powershell
python demo.py --version v2 --check-rate-limit
```

Команда отправляет серию GET-запросов до появления `429`. Если сервер вернул `Retry-After: 60`, клиент сообщает об этом, но не ждёт минуту автоматически.

### 3. Дополнительные интеграционные проверки

```powershell
python test_pagination.py
python test_versions.py
```

Проверка недоступного сервера: создать `TaskAPIClient` с URL `http://127.0.0.1:8999` и убедиться, что возникает перехватываемая ошибка `APIConnectionError` (см. отчёт).

Модульные тесты клиента без настоящего сервера:

```powershell
python -m unittest discover -s tests -v
```

При проверке 04.12.2026 успешно прошли 8 тестов.

## Примеры использования

```python
from client import TaskAPIClient, extract_items, paginate_locally

api = TaskAPIClient("http://127.0.0.1:8001", "demo-secret-key", version="v2")

# Получение первой серверной страницы и количества задач в проекте
projects = api.list_projects(page=1, page_size=2, include="task_count")
print(projects)

# Создание проекта и безопасная повторная отправка того же POST
key = api.new_key()
project = api.create_project("Учебный проект", "Интеграционная проверка", idempotency_key=key)
repeated = api.create_project("Учебный проект", "Интеграционная проверка", idempotency_key=key)
assert project["id"] == repeated["id"]

# При необходимости — клиентское разбиение полного списка
all_projects = extract_items(api.list_projects())
local_page = paginate_locally(all_projects, page=1, page_size=5)

api.delete_project(project["id"])
```

### Пример фактического ответа на POST проекта

Запрос:

```http
POST /api/v2/projects
X-API-Key: demo-secret-key
Idempotency-Key: <уникальный ключ запроса>
Content-Type: application/json
```

Ответ HTTP `201` (из выполненного интеграционного теста):

```json
{
  "id": 1,
  "name": "ЛР3 интеграционный тест 20261204-011441",
  "description": "Временный проект для проверки клиента"
}
```

Повторный POST с теми же данными вернул **тот же `id: 1`**, а в заголовке `Idempotency-Replayed` было значение `true`.

### Серверная пагинация и включение поля

Запрос:

```http
GET /api/v1/projects?page=1&page_size=2&include=task_count
```

Фактический ответ:

```json
[
  {
    "name": "ЛР3 интеграционный тест 20261204-012002",
    "description": "Временный проект для проверки клиента",
    "id": 3,
    "task_count": 0
  }
]
```

Позже пагинация проверена отдельно на трёх проектах: на первой странице получены ID `5, 6`, на второй — ID `7`.

### Реакция на ошибки

| Ошибка | Действие клиента |
|---|---|
| `401` — неверный API-ключ | Вызывает `APIError`, выводит сообщение сервера |
| `404` — объект не найден | Вызывает `APIError` с деталями |
| `409` — конфликт Idempotency-Key | Сообщает о конфликте и не создаёт дубликат |
| `422` — ошибки валидации | Предусмотрена обработка `APIError`; отдельно на сервере не проверялась |
| `429` — лимит запросов | Считывает `Retry-After`; при длинной задержке сообщает об ошибке |
| Сервер недоступен | Перехватываемое исключение `APIConnectionError` |

## Результаты и отчёт

См. [REPORT.md](REPORT.md) — описание клиента, реальные статусы/JSON, обнаруженные особенности API, способы решения проблем и предложения по улучшению.

`results.json` формируется при запуске `demo.py` и исключён из Git. **Перед публикацией любых журналов необходимо проверить, что в них нет секретов или персональных данных.**
