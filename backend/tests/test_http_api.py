"""Integration tests for the HTTP API Lambda handler (GET/POST /comments).

Uses moto to fake DynamoDB, the only external I/O boundary. No mocking of
domain objects or the repository itself.
"""

import json
from typing import Any

import boto3
import pytest
from moto import mock_aws

TABLE_NAME = "comments-http-test"


def _http_event(method: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "requestContext": {"http": {"method": method}},
        "body": json.dumps(body) if body is not None else None,
    }


@pytest.fixture
def handler_module(monkeypatch):
    """Fresh handler module per test, backed by a clean in-memory DynamoDB table."""
    with mock_aws():
        monkeypatch.setenv("COMMENTS_TABLE_NAME", TABLE_NAME)
        monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
        dynamodb = boto3.resource("dynamodb", region_name="us-east-1")
        dynamodb.create_table(
            TableName=TABLE_NAME,
            KeySchema=[{"AttributeName": "comment_id", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "comment_id", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        # Import fresh so the module-level repository singleton is rebuilt
        # against this test's mocked DynamoDB table, not a previous test's.
        import importlib

        from handlers import http_api

        importlib.reload(http_api)
        yield http_api


class TestHandlerGetComments:
    def test_given_no_comments_when_get_then_returns_empty_list(self, handler_module) -> None:
        response = handler_module.handler(_http_event("GET"), None)

        assert response["statusCode"] == 200
        assert json.loads(response["body"]) == {"comments": []}

    def test_given_existing_comment_when_get_then_returned(self, handler_module) -> None:
        handler_module.handler(
            _http_event("POST", {"name": "Ana", "stars": 5, "text": "Muito bom!"}), None
        )

        response = handler_module.handler(_http_event("GET"), None)

        body = json.loads(response["body"])
        assert len(body["comments"]) == 1
        assert body["comments"][0]["name"] == "Ana"
        assert body["comments"][0]["stars"] == 5


class TestHandlerPostComments:
    def test_given_valid_input_when_post_then_returns_201_with_created_comment(
        self, handler_module
    ) -> None:
        response = handler_module.handler(
            _http_event("POST", {"name": "Ana", "stars": 5, "text": "Muito bom!"}), None
        )

        assert response["statusCode"] == 201
        body = json.loads(response["body"])
        assert body["name"] == "Ana"
        assert body["stars"] == 5
        assert body["text"] == "Muito bom!"
        assert body["comment_id"]
        assert response["headers"]["Content-Type"] == "application/json"

    def test_given_invalid_input_when_post_then_returns_422_problem_json(
        self, handler_module
    ) -> None:
        response = handler_module.handler(
            _http_event("POST", {"name": "", "stars": 0, "text": ""}), None
        )

        assert response["statusCode"] == 422
        assert response["headers"]["Content-Type"] == "application/problem+json"
        body = json.loads(response["body"])
        assert body["status"] == 422
        assert len(body["errors"]) == 3

    def test_given_malformed_json_body_when_post_then_returns_400(self, handler_module) -> None:
        event = {"requestContext": {"http": {"method": "POST"}}, "body": "not-json"}

        response = handler_module.handler(event, None)

        assert response["statusCode"] == 400

    def test_given_json_array_body_when_post_then_returns_400(self, handler_module) -> None:
        event = {"requestContext": {"http": {"method": "POST"}}, "body": "[1, 2, 3]"}

        response = handler_module.handler(event, None)

        assert response["statusCode"] == 400


class TestHandlerUnsupportedMethod:
    def test_given_unsupported_method_when_called_then_returns_405(self, handler_module) -> None:
        response = handler_module.handler(_http_event("DELETE"), None)

        assert response["statusCode"] == 405
