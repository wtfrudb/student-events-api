import os
import secrets

from dotenv import load_dotenv
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

load_dotenv()

INTERNAL_API_KEY = os.getenv("INTERNAL_API_KEY")
PUBLIC_API_KEY = os.getenv("API_KEY")

internal_key_header = APIKeyHeader(
    name="X-Internal-Key",
    scheme_name="InternalAPIKey",
    description="Отдельный ключ для внутренних сервисов",
    auto_error=False
)


def verify_internal_key(
    key: str | None = Security(internal_key_header)
):
    if (
        not INTERNAL_API_KEY
        or not key
        or not secrets.compare_digest(key, INTERNAL_API_KEY)
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный или отсутствующий внутренний API-ключ"
        )

    return key


def validate_internal_key_configuration():
    if not INTERNAL_API_KEY:
        raise RuntimeError(
            "INTERNAL_API_KEY не задан в файле .env"
        )

    if PUBLIC_API_KEY and secrets.compare_digest(
        INTERNAL_API_KEY, PUBLIC_API_KEY
    ):
        raise RuntimeError(
            "INTERNAL_API_KEY должен отличаться от API_KEY"
        )
