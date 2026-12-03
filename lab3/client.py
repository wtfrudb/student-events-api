"""HTTP client for the external Project/Task API (marias0609/1lr_pir).

The API contract is based on the external project's README; runtime
compatibility must be checked against a locally running copy of that API.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Any
from urllib.parse import urlparse
from uuid import uuid4

import requests


@dataclass(frozen=True)
class ResponseInfo:
    status_code: int
    remaining: str | None
    retry_after: str | None
    idempotency_replayed: str | None


class APIError(RuntimeError):
    def __init__(self, status_code: int, method: str, url: str, detail: Any):
        self.status_code = status_code
        self.method = method
        self.url = url
        self.detail = detail
        super().__init__(f"HTTP {status_code} for {method} {url}: {detail}")


class APIConnectionError(RuntimeError):
    pass


class APIResponseError(RuntimeError):
    pass


class TaskAPIClient:
    """Client for v1/v2 projects and tasks (CRUD, authentication, retries)."""

    def __init__(
        self,
        base_url: str,
        api_key: str,
        version: str = "v2",
        timeout: float = 10,
        max_retries: int = 2,
        max_auto_wait: float = 5,
        session: requests.Session | None = None,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("base_url must be a full http(s) URL")
        if not api_key:
            raise ValueError("API key is required")
        if version not in {"v1", "v2"}:
            raise ValueError("The external README documents only v1 and v2")
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.version = version
        self.timeout = timeout
        self.max_retries = max_retries
        self.max_auto_wait = max_auto_wait
        self.session = session or requests.Session()
        self.last_response: ResponseInfo | None = None

    @staticmethod
    def new_key() -> str:
        return f"lab3-{uuid4().hex}"

    def _request(
        self,
        method: str,
        resource: str,
        *,
        payload: dict[str, Any] | None = None,
        params: dict[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Any:
        method = method.upper()
        url = f"{self.base_url}/api/{self.version}/{resource.lstrip('/')}"
        headers = {"X-API-Key": self.api_key, "Accept": "application/json"}
        if idempotency_key is not None:
            headers["Idempotency-Key"] = idempotency_key

        # GET is safe to retry. POST is retried only when replay-protected.
        safe_to_retry = method == "GET" or (method == "POST" and idempotency_key is not None)

        for attempt in range(self.max_retries + 1):
            try:
                response = self.session.request(
                    method,
                    url,
                    headers=headers,
                    params=params,
                    json=payload,
                    timeout=self.timeout,
                )
            except requests.RequestException as exc:
                if safe_to_retry and attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, self.max_auto_wait))
                    continue
                raise APIConnectionError(f"Network error contacting {url}: {exc}") from exc

            self.last_response = ResponseInfo(
                status_code=response.status_code,
                remaining=response.headers.get("X-Limit-Remaining"),
                retry_after=response.headers.get("Retry-After"),
                idempotency_replayed=response.headers.get("Idempotency-Replayed"),
            )

            if response.status_code == 429 and safe_to_retry and attempt < self.max_retries:
                raw_delay = response.headers.get("Retry-After", "1")
                try:
                    delay = max(0.0, float(raw_delay))
                except ValueError:
                    delay = 1.0
                if delay <= self.max_auto_wait:
                    time.sleep(delay)
                    continue
                # Long waits are not automatic: expose the 429 to the caller.

            if not 200 <= response.status_code < 300:
                try:
                    detail = response.json()
                except ValueError:
                    detail = response.text[:500]
                raise APIError(response.status_code, method, url, detail)

            if response.status_code == 204 or not response.content:
                return None
            try:
                return response.json()
            except ValueError as exc:
                raise APIResponseError(f"Expected JSON from {url}, got non-JSON response") from exc

        raise AssertionError("Unreachable retry state")

    
    def list_projects(
        self,
        page: int | None = None,
        page_size: int | None = None,
        include: str | None = None
    ) -> Any:
        params = {
            "page": page,
            "page_size": page_size,
            "include": include
        }

        params = {
            key: value
            for key, value in params.items()
            if value is not None
        }

        return self._request(
            "GET",
            "projects",
            params=params or None
        )


    def get_project(self, project_id: int) -> Any:
        return self._request("GET", f"projects/{project_id}")

    def create_project(
        self, name: str, description: str = "", *, idempotency_key: str | None = None
    ) -> Any:
        return self._request(
            "POST", "projects", payload={"name": name, "description": description},
            idempotency_key=idempotency_key or self.new_key(),
        )

    def update_project(self, project_id: int, name: str, description: str) -> Any:
        return self._request(
            "PUT", f"projects/{project_id}", payload={"name": name, "description": description}
        )

    def delete_project(self, project_id: int) -> Any:
        return self._request("DELETE", f"projects/{project_id}")

    def list_tasks(self, project_id: int | None = None) -> Any:
        params = {"project_id": project_id} if project_id is not None else None
        return self._request("GET", "tasks", params=params)

    def get_task(self, task_id: int) -> Any:
        return self._request("GET", f"tasks/{task_id}")

    def create_task(
        self,
        project_id: int,
        title: str,
        description: str = "",
        completed: bool = False,
        priority: str = "normal",
        *,
        idempotency_key: str | None = None,
    ) -> Any:
        payload: dict[str, Any] = {
            "project_id": project_id, "title": title,
            "description": description, "completed": completed,
        }
        if self.version == "v2":
            if priority not in {"low", "normal", "high"}:
                raise ValueError("priority must be low, normal or high")
            payload["priority"] = priority
        return self._request(
            "POST", "tasks", payload=payload,
            idempotency_key=idempotency_key or self.new_key(),
        )

    def update_task(
        self,
        task_id: int,
        project_id: int,
        title: str,
        description: str = "",
        completed: bool = False,
        priority: str = "normal",
    ) -> Any:
        payload: dict[str, Any] = {
            "project_id": project_id, "title": title,
            "description": description, "completed": completed,
        }
        if self.version == "v2":
            if priority not in {"low", "normal", "high"}:
                raise ValueError("priority must be low, normal or high")
            payload["priority"] = priority
        return self._request("PUT", f"tasks/{task_id}", payload=payload)

    def delete_task(self, task_id: int) -> Any:
        return self._request("DELETE", f"tasks/{task_id}")


def extract_items(response: Any) -> list[Any]:
    """Accept a plain list or common paginated wrappers, without assuming them."""
    if isinstance(response, list):
        return response
    if isinstance(response, dict):
        for field in ("items", "data", "results"):
            if isinstance(response.get(field), list):
                return response[field]
    raise APIResponseError("Expected an array or an object containing items/data/results")


def paginate_locally(items: list[Any], page: int = 1, page_size: int = 10) -> dict[str, Any]:
    """Client-side fallback if the external API has no documented pagination."""
    if page < 1 or page_size < 1:
        raise ValueError("page and page_size must be positive")
    total = len(items)
    pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    return {
        "items": items[start:start + page_size],
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": pages,
    }
