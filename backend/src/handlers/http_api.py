"""Lambda handler for the HTTP API: GET /comments and POST /comments.

CORS is handled at the API Gateway HTTP API level (see infra `api_http`
module), not here, to avoid duplicated/conflicting headers.
"""

from __future__ import annotations

import dataclasses
import json
import os
from typing import Any

from domain.comment import CommentValidationError, new_comment
from infrastructure.comments_repository import CommentsRepository

_repository: CommentsRepository | None = None


def _get_repository() -> CommentsRepository:
    global _repository
    if _repository is None:
        table_name = os.environ["COMMENTS_TABLE_NAME"]
        _repository = CommentsRepository(table_name)
    return _repository


def _response(status_code: int, content_type: str, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": content_type},
        "body": json.dumps(body),
    }


def _json_response(status_code: int, body: dict[str, Any]) -> dict[str, Any]:
    return _response(status_code, "application/json", body)


def _problem_response(
    status_code: int, title: str, errors: list[str] | None = None
) -> dict[str, Any]:
    """RFC 7807 problem+json error response."""
    body: dict[str, Any] = {"type": "about:blank", "title": title, "status": status_code}
    if errors:
        body["errors"] = errors
    return _response(status_code, "application/problem+json", body)


def _comment_to_dict(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "comment_id": item["comment_id"],
        "name": item["name"],
        "stars": int(item["stars"]),
        "text": item["text"],
        "created_at": item["created_at"],
    }


def _handle_list() -> dict[str, Any]:
    repo = _get_repository()
    items = repo.list_all()
    return _json_response(200, {"comments": [_comment_to_dict(item) for item in items]})


def _handle_create(event: dict[str, Any]) -> dict[str, Any]:
    try:
        raw_body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _problem_response(400, "Request body must be valid JSON")

    if not isinstance(raw_body, dict):
        return _problem_response(400, "Request body must be a JSON object")

    try:
        comment = new_comment(raw_body.get("name"), raw_body.get("stars"), raw_body.get("text"))
    except CommentValidationError as exc:
        return _problem_response(422, "Comment validation failed", exc.errors)

    repo = _get_repository()
    repo.put(comment)

    return _json_response(201, dataclasses.asdict(comment))


def handler(event: dict[str, Any], _context: object) -> dict[str, Any]:
    method = event.get("requestContext", {}).get("http", {}).get("method", "")

    if method == "GET":
        return _handle_list()
    if method == "POST":
        return _handle_create(event)

    return _problem_response(405, f"Method {method} not allowed")
