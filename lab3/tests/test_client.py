import json
import unittest
from unittest.mock import Mock, patch

import requests

from client import APIError, TaskAPIClient, extract_items, paginate_locally


def fake_response(code: int, body=None, headers=None):
    response = requests.Response()
    response.status_code = code
    response.headers.update(headers or {})
    response._content = (json.dumps(body).encode("utf-8") if body is not None else b"")
    response.url = "http://127.0.0.1:8001/api/v2/projects"
    return response


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.api = TaskAPIClient("http://127.0.0.1:8001", "testing-key", session=self.session)

    def test_api_key_sent(self):
        self.session.request.return_value = fake_response(200, [])
        self.assertEqual(self.api.list_projects(), [])
        self.assertEqual(self.session.request.call_args.kwargs["headers"]["X-API-Key"], "testing-key")

    def test_idempotency_key_reused(self):
        self.session.request.side_effect = [
            fake_response(201, {"id": 5, "name": "A"}),
            fake_response(201, {"id": 5, "name": "A"}, {"Idempotency-Replayed": "true"}),
        ]
        self.api.create_project("A", idempotency_key="same-key")
        self.api.create_project("A", idempotency_key="same-key")
        calls = self.session.request.call_args_list
        self.assertEqual(calls[0].kwargs["headers"]["Idempotency-Key"], "same-key")
        self.assertEqual(calls[1].kwargs["headers"]["Idempotency-Key"], "same-key")
        self.assertEqual(self.api.last_response.idempotency_replayed, "true")

    def test_http_401_is_exposed(self):
        self.session.request.return_value = fake_response(401, {"detail": "Unauthorized"})
        with self.assertRaises(APIError) as error:
            self.api.list_projects()
        self.assertEqual(error.exception.status_code, 401)

    def test_http_429_retry_after(self):
        self.session.request.side_effect = [
            fake_response(429, {"detail": "Rate limit"}, {"Retry-After": "1"}),
            fake_response(200, [{"id": 1}], {"X-Limit-Remaining": "4"}),
        ]
        with patch("client.time.sleep") as sleep:
            self.assertEqual(self.api.list_projects(), [{"id": 1}])
        sleep.assert_called_once_with(1.0)
        self.assertEqual(self.api.last_response.remaining, "4")

    def test_http_429_long_wait_reported(self):
        self.session.request.return_value = fake_response(429, {"detail": "Rate limit"}, {"Retry-After": "50"})
        with self.assertRaises(APIError) as error:
            self.api.list_projects()
        self.assertEqual(error.exception.status_code, 429)

    def test_local_pagination(self):
        items = [{"id": i} for i in range(1, 6)]
        self.assertEqual(paginate_locally(items, 2, 2)["items"], [{"id": 3}, {"id": 4}])
        self.assertEqual(paginate_locally(items, 2, 2)["pages"], 3)

    def test_list_response_compatibility(self):
        self.assertEqual(extract_items([1, 2]), [1, 2])
        self.assertEqual(extract_items({"items": [1]}), [1])

    def test_v1_task_does_not_send_priority(self):
        v1 = TaskAPIClient("http://127.0.0.1:8001", "testing-key", "v1", session=self.session)
        self.session.request.return_value = fake_response(201, {"id": 1})
        v1.create_task(1, "A")
        self.assertNotIn("priority", self.session.request.call_args.kwargs["json"])


if __name__ == "__main__":
    unittest.main()
