import os
import secrets

from dotenv import load_dotenv
from fastapi import HTTPException, Security
from fastapi.security import APIKeyHeader

load_dotenv()

API_KEY = os.getenv("API_KEY")

if not API_KEY:
    raise RuntimeError("API_KEY не задан в файле .env")

api_key_header = APIKeyHeader(
    name="X-API-Key",
    auto_error=False
)


def verify_api_key(
    api_key: str | None = Security(api_key_header)
):
    if api_key is None or not secrets.compare_digest(
        api_key,
        API_KEY
    ):
        raise HTTPException(
            status_code=401,
            detail="Неверный или отсутствующий API-ключ",
            headers={"WWW-Authenticate": "APIKey"}
        )

    return api_key
