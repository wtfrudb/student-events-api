
import os
from uuid import uuid4

from client import TaskAPIClient

client = TaskAPIClient(
    base_url="http://127.0.0.1:8001",
    api_key=os.getenv("PEER_API_KEY", "demo-secret-key"),
    version="v1",
    max_retries=0
)

created_ids = []

try:
    # Create three temporary projects
    for i in range(3):
        project = client.create_project(
            name=f"LAB3 pagination {uuid4().hex[:8]}",
            description=f"Test project {i + 1}"
        )
        created_ids.append(project["id"])

    # Request two pages from the server
    page1 = client.list_projects(page=1, page_size=2)
    page2 = client.list_projects(page=2, page_size=2)

    print("Page 1:", page1)
    print("Page 2:", page2)

    ids1 = {project["id"] for project in page1}
    ids2 = {project["id"] for project in page2}

    assert len(page1) == 2, "Page 1 must contain 2 projects"
    assert len(page2) >= 1, "Page 2 must not be empty"
    assert ids1.isdisjoint(ids2), "Pages contain duplicate IDs"

    print("SUCCESS: server pagination works correctly")

finally:
    # Delete only projects created by this test
    for project_id in created_ids:
        try:
            client.delete_project(project_id)
        except Exception as exc:
            print(f"Cleanup failed for project {project_id}: {exc}")
