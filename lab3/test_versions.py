
import json
import os
from uuid import uuid4

from client import TaskAPIClient

base_url = "http://127.0.0.1:8001"
api_key = os.getenv("PEER_API_KEY", "demo-secret-key")

v1 = TaskAPIClient(base_url, api_key, version="v1")
v2 = TaskAPIClient(base_url, api_key, version="v2")

project_id = None
task_ids = []


def show(label, data):
    print(f"\n{label}")
    print(json.dumps(data, ensure_ascii=False, indent=2))


try:
    project = v1.create_project(
        name=f"LAB3 version test {uuid4().hex[:8]}",
        description="Проверка совместимости API"
    )
    project_id = project["id"]

    # Создаем задачу через v1
    task_v1 = v1.create_task(
        project_id=project_id,
        title="Задача первой версии",
        description="Создана через API v1"
    )
    task_ids.append(task_v1["id"])
    show("Создание задачи через v1:", task_v1)

    # Создаем задачу через v2
    task_v2 = v2.create_task(
        project_id=project_id,
        title="Задача второй версии",
        description="Создана через API v2",
        priority="high"
    )
    task_ids.append(task_v2["id"])
    show("Создание задачи через v2:", task_v2)

    # Читаем одну и ту же задачу через обе версии
    result_v1 = v1.get_task(task_v2["id"])
    result_v2 = v2.get_task(task_v2["id"])

    show("Чтение задачи через v1:", result_v1)
    show("Чтение задачи через v2:", result_v2)

    if "priority" not in result_v1 and result_v2.get("priority") == "high":
        print("\nSUCCESS: v1 и v2 работают согласно ожидаемому контракту")
    else:
        print("\nNOTICE: поведение версий отличается от ожидаемого")
        print("Это необходимо описать в отчете")

finally:
    for task_id in task_ids:
        try:
            v2.delete_task(task_id)
        except Exception as exc:
            print(f"Не удалось удалить задачу {task_id}: {exc}")

    if project_id is not None:
        try:
            v1.delete_project(project_id)
        except Exception as exc:
            print(f"Не удалось удалить проект {project_id}: {exc}")

    print("\nПроверка завершена")