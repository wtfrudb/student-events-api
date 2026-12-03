"""Run an integration demonstration against a *locally running* peer API.

Creates temporary test resources, exercises CRUD/idempotency and cleans up.
Outputs results.json with *observed* responses/statuses (never the API key).
"""

from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
from urllib.parse import urlparse

from client import (
    APIConnectionError, APIError, APIResponseError,
    TaskAPIClient, extract_items, paginate_locally,
)


def main() -> None:
    parser = argparse.ArgumentParser(description="Integration demo for peer task API")
    parser.add_argument("--url", default="http://127.0.0.1:8001")
    parser.add_argument("--version", choices=["v1", "v2"], default="v2")
    parser.add_argument("--page-size", type=int, default=2)
    parser.add_argument("--allow-remote", action="store_true", help="Allow destructive demo on non-localhost")
    parser.add_argument("--check-auth", action="store_true", help="Also test 401 with an intentionally wrong key")
    parser.add_argument("--check-conflict", action="store_true", help="Also test 409: reuse idempotency key with changed body")
    parser.add_argument("--check-rate-limit", action="store_true", help="Also test 429 by issuing up to 75 GET requests")
    args = parser.parse_args()

    host = urlparse(args.url).hostname
    if host not in {"localhost", "127.0.0.1", "::1"} and not args.allow_remote:
        parser.error("The demo creates/deletes records. Use localhost or pass --allow-remote.")

    api_key = os.getenv("PEER_API_KEY", "demo-secret-key")
    client = TaskAPIClient(base_url=args.url, api_key=api_key, version=args.version)
    observed: list[dict] = []
    project_id: int | None = None
    task_id: int | None = None
    extra_project_ids: list[int] = []

    def record(label: str, data: object) -> None:
        meta = client.last_response
        entry = {
            "step": label,
            "status": meta.status_code if meta else None,
            "remaining": meta.remaining if meta else None,
            "retry_after": meta.retry_after if meta else None,
            "idempotency_replayed": meta.idempotency_replayed if meta else None,
            "body": data,
        }
        observed.append(entry)
        print(f"\n{label} — HTTP {entry['status']}")
        print(json.dumps(data, ensure_ascii=False, indent=2, default=str)[:2500])

    def capture_error(label: str, exc: Exception) -> None:
        entry = {
            "step": label, "error": str(exc),
            "status": exc.status_code if isinstance(exc, APIError) else None,
        }
        observed.append(entry)
        print(f"\n{label}: {exc}")

    try:
        unique = datetime.now().strftime("%Y%m%d-%H%M%S")
        key = client.new_key()
        name = f"ЛР3 интеграционный тест {unique}"

        created = client.create_project(name, "Временный проект для проверки клиента", idempotency_key=key)
        record("Создание проекта POST", created)
        project_id = int(created["id"])

        repeated = client.create_project(name, "Временный проект для проверки клиента", idempotency_key=key)
        record("Повторный POST с тем же Idempotency-Key", repeated)
        print("Одинаковые ID при повторе:", repeated.get("id") == created.get("id"))

        if args.check_conflict:
            try:
                unexpected = client.create_project(
                    name + " другое название", "Изменённое тело запроса", idempotency_key=key
                )
                record("Проверка 409: тот же ключ, другое тело (неожиданный успех)", unexpected)
                if isinstance(unexpected, dict) and "id" in unexpected:
                    extra_id = int(unexpected["id"])
                    if extra_id != project_id:
                        extra_project_ids.append(extra_id)
            except APIError as exc:
                capture_error("Проверка 409: тот же ключ, другое тело", exc)

        if args.check_auth:
            bad_client = TaskAPIClient(
                args.url, "definitely-wrong-key-lab3", args.version, max_retries=0
            )
            try:
                unauthorized_result = bad_client.list_projects()
                observed.append({
                    "step": "Проверка 401 с неверным ключом",
                    "status": bad_client.last_response.status_code,
                    "body": unauthorized_result,
                    "note": "API разрешил запрос с неверным ключом — проверить контракт",
                })
            except APIError as exc:
                capture_error("Проверка 401 с неверным ключом", exc)

        projects = client.list_projects()
        record("Получение списка проектов GET", projects)
       
        server_page = client.list_projects(
            page=1,
            page_size=2,
            include="task_count"
        )

        record(
            "Серверная пагинация и include",
            server_page
        )

        local_page = paginate_locally(extract_items(projects), page=1, page_size=args.page_size)
        print("\nКлиентская пагинация (не серверная):")
        print(json.dumps(local_page, ensure_ascii=False, indent=2)[:2500])

        got_project = client.get_project(project_id)
        record("Получение проекта по ID GET", got_project)

        changed_project = client.update_project(project_id, name + " обновлён", "Обновлено через PUT")
        record("Изменение проекта PUT", changed_project)

        task = client.create_task(
            project_id, "Проверить интеграцию", "Тестовая задача",
            completed=False, priority="high",
        )
        record("Создание задачи POST", task)
        task_id = int(task["id"])

        tasks = client.list_tasks(project_id=project_id)
        record("Получение задач проекта GET", tasks)
        record("Получение задачи по ID GET", client.get_task(task_id))

        updated_task = client.update_task(
            task_id, project_id, "Проверить интеграцию", "Задача выполнена",
            completed=True, priority="normal",
        )
        record("Изменение задачи PUT", updated_task)

    except (APIError, APIConnectionError, APIResponseError, KeyError, TypeError, ValueError) as exc:
        capture_error("Ошибка выполнения демонстрации", exc)

    finally:
        # Clean up only the resources created by this run.
        if task_id is not None:
            try:
                record("Удаление тестовой задачи DELETE", client.delete_task(task_id))
                try:
                    client.get_task(task_id)
                    record("Проверка 404 после удаления", {"warning": "Unexpected success"})
                except APIError as exc:
                    capture_error("Проверка 404 после удаления", exc)
            except (APIError, APIConnectionError, APIResponseError) as exc:
                capture_error("Не удалось удалить тестовую задачу", exc)
        for extra_id in extra_project_ids:
            try:
                record("Очистка неожиданно созданного проекта", client.delete_project(extra_id))
            except (APIError, APIConnectionError, APIResponseError) as exc:
                capture_error("Не удалось очистить дополнительный проект", exc)
        if project_id is not None:
            try:
                record("Удаление тестового проекта DELETE", client.delete_project(project_id))
            except (APIError, APIConnectionError, APIResponseError) as exc:
                capture_error("Не удалось удалить тестовый проект", exc)

        if args.check_rate_limit:
            rate_client = TaskAPIClient(args.url, api_key, args.version, max_retries=0)
            found_429 = False
            for number in range(1, 76):
                try:
                    rate_client.list_projects()
                except APIError as exc:
                    if exc.status_code == 429:
                        found_429 = True
                        observed.append({
                            "step": "Проверка Rate Limiting (429)",
                            "status": 429,
                            "request_number": number,
                            "retry_after": rate_client.last_response.retry_after,
                            "remaining": rate_client.last_response.remaining,
                        })
                        print("Rate limiting подтверждён: HTTP 429; Retry-After =",
                              rate_client.last_response.retry_after)
                        break
                    capture_error("Ошибка при проверке лимита", exc)
                    break
                except APIConnectionError as exc:
                    capture_error("Сетевая ошибка при проверке лимита", exc)
                    break
            if not found_429:
                observed.append({"step": "Проверка Rate Limiting", "note": "429 не получен при проверке"})

        results_path = Path(__file__).with_name("results.json")
        results_path.write_text(json.dumps({
            "source": "https://gitverse.ru/marias0609/1lr_pir",
            "base_url": args.url,
            "version": args.version,
            "observations": observed,
        }, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"\nРезультаты сохранены: {results_path}")
        print("Не публикуйте results.json без проверки его содержимого.")


if __name__ == "__main__":
    main()
