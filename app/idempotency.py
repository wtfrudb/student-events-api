
import hashlib
import json

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from . import models


def create_idempotent(
    db: Session,
    model,
    data,
    key: str,
    path: str
):
    # Превращаем данные запроса в обычный словарь
    payload = jsonable_encoder(data)

    # Сортируем поля, чтобы их порядок не влиял на результат
    canonical_json = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False
    )

    # Вычисляем цифровой отпечаток запроса
    request_hash = hashlib.sha256(
        canonical_json.encode("utf-8")
    ).hexdigest()

    # Пытаемся создать запись с данным ключом
    statement = (
        insert(models.IdempotencyRecord)
        .values(
            method="POST",
            path=path,
            key=key,
            request_hash=request_hash,
            response_body={},
            status_code=201
        )
        .on_conflict_do_nothing(
            index_elements=["method", "path", "key"]
        )
    )

    try:
        result = db.execute(statement)

        # Если ключ уже существует
        if result.rowcount == 0:
            record = db.scalar(
                select(models.IdempotencyRecord).where(
                    models.IdempotencyRecord.method == "POST",
                    models.IdempotencyRecord.path == path,
                    models.IdempotencyRecord.key == key
                )
            )

            if record.request_hash != request_hash:
                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Этот Idempotency-Key уже использован "
                        "с другими данными"
                    )
                )

            response = record.response_body
            db.rollback()
            return response

        # Ключ новый — создаём объект
        obj = model(**data.model_dump())

        db.add(obj)
        db.flush()

        # Получаем результат с присвоенным ID
        response = jsonable_encoder(obj)

        # Сохраняем результат для будущих повторов
        record = db.scalar(
            select(models.IdempotencyRecord).where(
                models.IdempotencyRecord.method == "POST",
                models.IdempotencyRecord.path == path,
                models.IdempotencyRecord.key == key
            )
        )

        record.response_body = response

        # Сохраняем объект и ключ одной транзакцией
        db.commit()

        return response

    except Exception:
        db.rollback()
        raise
