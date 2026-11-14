import math
import time

from collections import defaultdict, deque
from threading import Lock

from fastapi import Request
from fastapi.responses import JSONResponse


LIMIT = 10
WINDOW = 60

# История запросов для каждого IP
requests_history = defaultdict(deque)

# Защита от одновременного изменения данных
lock = Lock()


async def rate_limit_middleware(request: Request, call_next):
    # Определяем IP клиента
    client_ip = request.client.host if request.client else "unknown"

    # Получаем текущее время
    now = time.monotonic()

    with lock:
        history = requests_history[client_ip]

        # Удаляем запросы старше 60 секунд
        while history and now - history[0] >= WINDOW:
            history.popleft()

        # Если лимит уже исчерпан
        if len(history) >= LIMIT:
            retry_after = max(
                1,
                math.ceil(WINDOW - (now - history[0]))
            )

            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Слишком много запросов. Попробуйте позже."
                },
                headers={
                    "X-Limit-Remaining": "0",
                    "Retry-After": str(retry_after)
                }
            )

        # Запоминаем новый запрос
        history.append(now)

        remaining = LIMIT - len(history)

    # Передаём запрос дальше в FastAPI
    response = await call_next(request)

    # Добавляем заголовок к ответу
    response.headers["X-Limit-Remaining"] = str(remaining)

    return response
